# Open WebUI: signup control, TLS, and MFA

Open WebUI is a chat website you host yourself for talking to local or cloud-hosted language models. This guide helps your AI assistant configure it securely, including controlled registration, a private bind with TLS in front, authentication kept on, and restricted tools and code execution.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/open-webui.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against Open WebUI (pinned to a commit), Docker Engine localhost boundary 28.0.0, and Open WebUI post-basis release sources v0.13.5; 1 further source is pinned to a commit and 1 carries no recorded version. Metadata reviewed 2026-09-27; documentation checked September 2026. The guide records 64 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach Maintainer Prime as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

Open WebUI has account-based authentication built in; the risks are open signup on an exposed instance and running it on plain HTTP. It provides no TLS of its own, so encryption comes from a fronting layer.

At the time of writing, the pinned source identifies release **v0.11.3** at commit `0a7c15832fb30b1903753e83f81dc7d27e5b0944`; the environment reference labels itself current through **v0.11.1**. The controls below were checked against that commit and the linked vendor documentation in September 2026. Introduction versions are unverified unless stated. See the [release version](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/package.json) and [environment reference](https://docs.openwebui.com/reference/env-configuration/).

**Did you use a settings block from release 1.1.4 or earlier of this guide?** If `docker run --env-file` or systemd `EnvironmentFile=` loaded it, check now: with `--env-file` the login was off, and an administrator `admin@localhost` with the password `admin` could be left behind. Docker Compose as run stripped the comments. See [how to check and repair](#if-you-used-an-earlier-settings-block-of-this-guide).

## 1. Control who can register

Environment variables (defaults per the Open WebUI reference):

Keep each comment on its own line: some readers, such as `docker run --env-file` and systemd `EnvironmentFile=`, take a comment written after a value as part of the value.

```
# default true; disable once your accounts exist (persisted, see below)
ENABLE_SIGNUP=false
# the default; new accounts wait for admin approval
# other values: user, admin
DEFAULT_USER_ROLE=pending
```

`ENABLE_SIGNUP` is a persisted setting: the reference marks it a `ConfigVar`, which means the value is written to the database on first launch and on later starts the stored value wins over the environment, unless `ENABLE_PERSISTENT_CONFIG=false` (default `true`). On an instance that has already started, change signup in the Admin panel rather than in the environment, then confirm the change took effect (Verify below).

With signup left on, keep `DEFAULT_USER_ROLE=pending` so a stranger who registers gets no access until approved. An admin account can also be created at startup by setting `WEBUI_ADMIN_EMAIL` together with `WEBUI_ADMIN_PASSWORD` (supply the password via the environment, not a compose file in git; see [secrets.md](secrets.md)).

With normal persisted configuration, the first normal registration automatically disables signup; successful environment-based admin creation does too. On an existing installation, "signup left on" means signup has been explicitly re-enabled. `DEFAULT_USER_ROLE=user` automatically approves subsequent registrations; `admin` gives those registrations administrative privileges. Keep `pending`. See [registration and bootstrap behavior](https://docs.openwebui.com/getting-started/advanced-topics/hardening/).

The first account created becomes the administrator, whatever `DEFAULT_USER_ROLE` is set to; that role governs only the accounts that follow. Claim the admin account yourself while the instance is still bound to loopback, before anyone else can reach it, or preset it with `WEBUI_ADMIN_EMAIL` and `WEBUI_ADMIN_PASSWORD`. On an exposed instance with signup on, whoever registers first is the administrator.

**An empty database is exposed even with `ENABLE_SIGNUP=false` when the login form is enabled.** `/api/v1/auths/signup` does not apply that switch to the first account. `ENABLE_LOGIN_FORM` defaults to `true`. With the form disabled, `ENABLE_INITIAL_ADMIN_SIGNUP=true` permits first-admin bootstrap; its default is `false`, and it should remain off outside private bootstrap. See the [signup handler](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/auths.py).

For SSO, the reference documents OAuth/OIDC settings plus `ENABLE_PASSWORD_AUTH=false` to turn off password login once SSO works; this guide's advice is then to enforce MFA at the identity provider ([mfa.md](mfa.md)), since neither pinned configuration file, [config.py](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/config.py) or [env.py](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/env.py), defines an MFA setting. Built-in two-factor sign-in (`ENABLE_MFA`) arrived in v0.12.0, after this guide's pin, so recheck this advice on a later release; see the [v0.12.0 changelog entry](https://github.com/open-webui/open-webui/blob/v0.13.5/CHANGELOG.md#L920-L926).

That recommendation applies to **OAuth/OIDC-only login**. `/signin` checks `ENABLE_PASSWORD_AUTH` before trusted-header authentication, so setting it to `false` also blocks trusted-header signin. Ordinary signup refusal does not close OAuth or trusted-header provisioning; configure those separately in step 4. See the [signin handler](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/auths.py).

The database-over-environment rule also matters for the other `ConfigVar` settings below. On an existing installation, inspect and change their effective values in the Admin panel, or deliberately manage configuration through the environment with persistence disabled. Restarting with a different environment value alone is not proof that a persisted control changed.

## 2. Bind privately and add TLS in front

```bash
docker run -d -p 127.0.0.1:3000:8080 \
  -v open-webui:/app/backend/data \
  ghcr.io/open-webui/open-webui:main
```

The `-v open-webui:/app/backend/data` volume holds the accounts and the persisted config; the vendor requires it. Reuse the same volume whenever you replace the container (an upgrade starts a fresh one), or the database resets and, by the first-account rule above, the next account to register becomes the administrator. When you do start on an empty database, keep the public proxy route disabled until your admin account exists and signup is confirmed off.

Publish it through [caddy.md](caddy.md)/[nginx.md](nginx.md) with a certificate from [free-certificates.md](free-certificates.md), through a [Cloudflare Tunnel with Access](cloudflare.md) in front, or over a [tailnet with Tailscale Serve](tailscale.md) (restricted by tailnet policy). Tailscale Funnel is public and adds no login of its own, so keep Open WebUI's own authentication on behind it. Never expose port 8080 directly: login forms over plain HTTP send passwords in cleartext.

Before publishing over HTTPS, set both `WEBUI_SESSION_COOKIE_SECURE=true` and `WEBUI_AUTH_COOKIE_SECURE=true` in the Open WebUI environment and restart. At this pin, the session setting defaults to `false`; the auth setting inherits it unless explicitly overridden. TLS termination alone does not set the cookies' `Secure` attribute, so an HTTP request can send a cookie before a redirect. See the [cookie defaults](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/env.py) and [signin cookie creation](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/auths.py).

The command above establishes the original private binding and data mount. Before publishing, inject the authentication, secret, and applicable controls below through the deployment configuration. For repeatable deployments, replace the mutable `:main` image reference with the release or digest you have tested.

## 3. Keep authentication on and persist the signing key

```
# default true
WEBUI_AUTH=true
# example shorter lifetime; default 4w
JWT_EXPIRES_IN=24h
```

Generate a strong `WEBUI_SECRET_KEY` with `openssl rand -hex 32`, store it in your secret manager, and inject the same persistent value into every replica. Do not commit it or put its value in command arguments. See [secrets.md](secrets.md), the [authentication defaults](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/env.py), and [token lifetime configuration](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/config.py).

The container launcher otherwise generates `.webui_secret_key` **once when the file is absent**, then reads it on subsequent starts. It does not generate a new key on every restart. Its default location is `/app/backend/.webui_secret_key`, outside `/app/backend/data`, so replacing the container can lose it despite retaining the data volume. See the [launcher](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/start.sh) and [container working directory](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/Dockerfile).

`WEBUI_SECRET_KEY` signs HS256 login tokens. Disclosure enables token forgery for existing users, including administrators. Without Redis, signout clears the browser session but does not revoke a copied JWT; it remains usable until expiry. Choose a finite lifetime suited to the deployment and use shared Redis when revocation must propagate across workers and replicas. See the [token signing and revocation implementation](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/utils/auth.py).

Direct backend startup rejects an empty signing key when authentication is enabled. Do not work around that refusal by disabling authentication. `WEBUI_JWT_SECRET_KEY` is the deprecated alias; use `WEBUI_SECRET_KEY`. Plan rotation deliberately: at this pin `WEBUI_SECRET_KEY` is the default for `OAUTH_CLIENT_INFO_ENCRYPTION_KEY` and `OAUTH_SESSION_TOKEN_ENCRYPTION_KEY`. At release v0.13.5 the same key signs and verifies login tokens, so after a change, tokens issued before it fail verification; this guide has not checked that against its pinned commit. See the [startup requirement and OAuth key defaults](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/env.py), the [secret-key reference](https://docs.openwebui.com/reference/env-configuration/), [OAuth key configuration](https://docs.openwebui.com/features/authentication-access/auth/sso/), the [v0.13.5 signing secret](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/utils/auth.py#L47) and the [v0.13.5 token signing and verification](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/utils/auth.py#L235-L244).

### If you used an earlier settings block of this guide

Affected: a file in the earlier form loaded by `docker run --env-file` or by systemd `EnvironmentFile=`, both of which kept the comment as part of the value. Seen on v0.13.5 and v0.14.3 with `--env-file`: on a data volume with no accounts, the login was off, and the first empty sign-in created the administrator `admin@localhost` with the password `admin`. By its source the web page sends that sign-in itself; no browser was driven. The account stays in the data volume after the file is corrected, and whoever reached it could have changed its password and added accounts and API keys. With all the earlier blocks in one file, both releases did not start at all (`ValueError` on a `RAG_FILE_MAX_` line). Under systemd only the variable was seen, not Open WebUI running. Docker Compose as run (`env_file:` and a `.env` file) stripped the comments.

With an account already present, both releases refused every sign-in while the old block was loaded, the owner's too, and made no `admin@localhost`.

To see whether a container is affected, run this. It prints only the names of the variables whose value begins with `#` or holds a blank and a `#`, never a value. Exit status 1 means affected, 0 means none found, and 2 means it was not checked. A value you meant to look like that is listed too.

```bash
( c=REPLACE_WITH_CONTAINER_NAME
  env=$(docker container inspect -f '{{range .Config.Env}}{{printf "%q\n" .}}{{end}}' "$c") || { echo "NOT CHECKED: docker container inspect failed" >&2; exit 2; }
  printf '%s\n' "$env" | awk '{ i = index($0, "="); v = substr($0, i + 1); if (i && (substr(v, 1, 1) == "#" || index(v, " #") || index(v, "\\t#"))) { print substr($0, 2, i - 2); found = 1 } } END { exit found }' )
```

For a systemd unit, this reads the environment of its running main process in the same way.

```bash
( u=REPLACE_WITH_UNIT_NAME
  pid=$(systemctl show -p MainPID --value "$u") || pid=0
  [ "${pid:-0}" -gt 0 ] || { echo "NOT CHECKED: no running process for $u" >&2; exit 2; }
  env=$(sudo cat "/proc/$pid/environ" | tr '\n\0' ' \n') && [ "${env#*=}" != "$env" ] || { echo "NOT CHECKED: the environment could not be read" >&2; exit 2; }
  printf '%s\n' "$env" | awk '{ i = index($0, "="); v = substr($0, i + 1); if (i && (substr(v, 1, 1) == "#" || index(v, " #") || index(v, "\t#"))) { print substr($0, 1, i - 1); found = 1 } } END { exit found }' )
```

If it is affected, or ever was:

1. Take it off the network: stop the container or unit. A container started with `--rm` is gone once it stops: close its routes, `docker pause` it and copy both the data and the key first.
2. Before anything starts again, keep it closed to others, container or unit: publish or bind it on `127.0.0.1` only, and close every proxy or tunnel route to it. If you never set `WEBUI_SECRET_KEY`, save the key the container made before you remove it: `docker cp REPLACE_WITH_CONTAINER_NAME:/app/backend/.webui_secret_key .`, `chmod 600 .webui_secret_key`, and set its text as `WEBUI_SECRET_KEY` in the corrected file. A new container makes a new key otherwise. Correct the file. With no volume, copy the data out (`docker cp REPLACE_WITH_CONTAINER_NAME:/app/backend/data ./open-webui-data`) and keep the stopped container, set to `docker update --restart=no REPLACE_WITH_CONTAINER_NAME`. A new one, under another name and with a volume this time, starts empty, so create your account before it is reachable; putting the data back was not run. With a volume, create the container again with the same data volume, removing the old one only if it had that volume. `docker restart` keeps the old values: on a runner, restarted containers behaved as before. For a unit, correct the file and restart the unit, since systemd reads the file at each start.
3. Always look for the account itself, whatever the sign-ins answer. Use the user list in the Admin Panel, or without a working sign-in read the database. With no volume, give the full path of `./open-webui-data` in place of the volume name. This is for the default SQLite database; for a unit, run the same query on `webui.db` in its data directory:

```bash
docker run --rm -v REPLACE_WITH_VOLUME_NAME:/data alpine sh -c 'apk add -q sqlite && sqlite3 -readonly /data/webui.db "SELECT email, role FROM user;"'
```

4. Then try the two sign-ins, with your own port if it is not 3000. `000` means nothing was checked:

```bash
for body in '{"email":"","password":""}' '{"email":"admin@localhost","password":"admin"}'; do
  curl -q -sS --noproxy '*' -m 10 -o /dev/null -w '%{http_code}\n' -H 'Content-Type: application/json' -d "$body" http://127.0.0.1:3000/api/v1/auths/signin
done
```

The empty one must be refused with 400. If `admin@localhost` / `admin` answers 200 and every administrator in the list is yours, sign in as it and change its password on the account settings page (that page was not driven; the request it sends was, and afterwards the old password and an earlier token were refused). It is the first account and cannot be deleted (403).

5. Any administrator you do not know, or `admin@localhost` with a password you did not set, means the instance was taken over. The way is a new, empty data volume and new secrets: keep the old volume aside, never put it back into service, and create your account before anyone else can reach the new one. If you must have the data, copy the volume first, reset the password as the vendor's page on a [forgotten admin password](https://docs.openwebui.com/troubleshooting/sign-in/#reset-the-admin-password) describes, and do all of these too: reset every administrator you keep, delete every account you do not know, give every kept user a new password, delete all API keys (table `api_key`) and set a new `WEBUI_SECRET_KEY`. Keep a copy of the data and the old key first: stored OAuth and MCP tokens become unreadable, and with MFA on, stored MFA secrets and no `MFA_ENCRYPTION_KEY` set before, the program does not start until the old key is back ([tokens](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/env.py#L892-L894), [MFA](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/utils/mfa.py#L400-L420)). The MFA case was run on v0.13.5 and v0.14.3: the program did not start, and did with the old key. The token case was not run. A database reset like this was run only on v0.13.5 and v0.14.3: afterwards the stranger's password, second administrator and API key were refused. Other ways in were not tried, and settings the stranger changed stay, so look at every setting.
6. Set right what stays stored with the old text even after the file is corrected, seen on both releases:
   - the session lifetime: save `24h` for it in the Admin Panel (v0.13.5 names it JWT Expiration, and the old text gave 29 days there);
   - API key endpoint restrictions, if you enabled keys with the earlier block: they stay off, so turn API Key Endpoint Restrictions on there. A key reached a route outside the list until then;
   - the default user role: set it back to `pending` in the Admin Panel;
   - the Ollama connection address, if you use one: it can stay `/ollama`, so check it in the Admin Panel.

   The requests behind the first two were run; the Admin Panel pages were not driven.
7. If it was taken over or reachable, delete every account you do not know, give every kept user a new password, delete all API keys, and look at signup, Functions and Tools (they run code in the server) and connections; chats and files may have been read. Change the provider keys and `WEBUI_SECRET_KEY` (read step 5 first), then create the container anew or restart the unit again.
8. Only then make it reachable again.

## 4. Close alternative registration paths and protect trusted headers

For OAuth deployments that should not provision new users:

```
# default false
ENABLE_OAUTH_SIGNUP=false
# example approved email domain; default *
OAUTH_ALLOWED_DOMAINS=example.com
# default false
OAUTH_MERGE_ACCOUNTS_BY_EMAIL=false
# default false
ENABLE_OAUTH_ROLE_MANAGEMENT=false
```

Replace `example.com` with your approved email domain or comma-separated domains. OAuth account creation checks its own `ENABLE_OAUTH_SIGNUP` switch, independently of `ENABLE_SIGNUP`. Keep email-based account merging off unless the provider's verified-email guarantees have been established, and leave role management off unless you have deliberately reviewed the claims that assign user and admin roles. See [OAuth configuration](https://docs.openwebui.com/features/authentication-access/auth/sso/) and the [pinned defaults](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/config.py).

`ENABLE_OAUTH_PERSISTENT_CONFIG` defaults to `false`: OAuth settings remain environment-authoritative, unlike ordinary persisted settings. With that default, the OAuth Admin panel is read-only. Enabling OAuth persistence allows database values to take precedence when general persistence is enabled. See [OAuth persistence](https://docs.openwebui.com/features/authentication-access/auth/sso/).

Leave `WEBUI_AUTH_TRUSTED_EMAIL_HEADER` unset unless a trusted authentication proxy supplies identity. If configured, the proxy **must strip client-supplied identity headers**, inject only authenticated values, and be the only route to the backend. Apply the same rule to configured name, role, and group headers. A forged email header can impersonate an existing administrator; trusted-header signin can also provision accounts independently of ordinary signup. See [trusted-header authentication](https://docs.openwebui.com/features/authentication-access/auth/sso/) and the [signin implementation](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/auths.py).

For trusted-header deployments, retain `ENABLE_PASSWORD_AUTH=true` because of the `/signin` ordering described in step 1. Enforce MFA and admission at the authenticating proxy, and prevent direct backend access.

## 5. Restrict Tools, Functions, and code execution

If server-side Python plugins are unused:

```
# default true
ENABLE_PLUGINS=false
# default false
USER_PERMISSIONS_WORKSPACE_TOOLS_ACCESS=false
# default false
USER_PERMISSIONS_WORKSPACE_TOOLS_IMPORT=false
# default true
ENABLE_CODE_EXECUTION=false
# default true
ENABLE_CODE_INTERPRETER=false
```

Creating or importing Tools and Functions loads submitted Python through `exec`. Top-level code runs during loading, with the Open WebUI process's access to secrets, files, database, and network. Treat permission to submit that code as server access, not as an ordinary chat feature. Function creation is administrative; workspace Tool creation is controlled by `workspace.tools`. See the [v0.13.5 plugin loader](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/utils/plugin.py#L208-L300) (`exec` at lines 241 and 289) and the vendor's [plugin page](https://docs.openwebui.com/reference/plugins/) (plugins run inside the server process with full access).

`ENABLE_PLUGINS=false` is not a blanket authorization switch for every plugin-management endpoint, and what else it turns off depends on the release. At the pinned commit it stops uploaded plugins loading and running, but it does **not** disable built-in tools, MCP/OpenAPI connections, or terminals. From release v0.12.0 it is a master switch: at v0.13.5 it forces `ENABLE_TOOLS`, `ENABLE_FUNCTIONS` and `ENABLE_TOOL_SERVERS` off, which the v0.12.0 changelog entry says turns off uploaded Tools and Functions, and the v0.13.5 code turns off OpenAPI and MCP tool servers and Open Terminal servers, which it calls machines. The v0.12.0 changelog entry says it also turns off personal direct connections, and the v0.13.4 entry says Tether replaces Direct Connections and its tool servers and terminals need `ENABLE_TOOL_SERVERS`. Built-in tools stay available at v0.13.5: in the built-in tool list only the `create_tool` built-in checks `ENABLE_TOOLS`, and the others depend on their own feature switches, permissions and per-model settings. At v0.13.5 the Tool create and update handlers and the Function create, sync and update handlers call the module loader without checking these switches themselves. The v0.13.5 plugin loader does check `ENABLE_TOOLS` and `ENABLE_FUNCTIONS`; keep `workspace.tools`, `workspace.tools_import`, Tool write grants and administrator access restricted even with plugins off. The valves schema and update endpoints also fetch stored modules through a cache helper without checking these switches, among them the [Tool user-valves schema endpoint](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/routers/tools.py#L1067-L1097), open to Tool read grants, and the [Function user-valves schema endpoint](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/routers/functions.py#L571-L583), open to any verified user for an active Function. The cited sources do not show whether that helper loads stored code with plugins off, so review Tool read grants too. On releases before v0.12.0, and whenever `ENABLE_TOOL_SERVERS` stays on, review MCP/OpenAPI connections, terminals and their access separately. This guide's advice: on v0.12.0 or later, to keep OpenAPI, MCP and Open Terminal servers while switching off uploaded Python, set `ENABLE_TOOLS=false` and `ENABLE_FUNCTIONS=false`, leave `ENABLE_PLUGINS` at its default, and restart, as the changelog entry says all four switches need a restart. See the [v0.13.5 switch definitions](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/env.py#L1183-L1187), the [v0.12.0 master-switch entry](https://github.com/open-webui/open-webui/blob/v0.13.5/CHANGELOG.md#L1266) and the [v0.12.0 separate-switches entry](https://github.com/open-webui/open-webui/blob/v0.13.5/CHANGELOG.md#L953). For v0.13.5 behavior, see the [tool-server checks](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/utils/tools.py#L1378-L1401), the [MCP check](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/utils/tools.py#L206-L218), the [machine check](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/utils/tools.py#L1596-L1610), the [built-in tool list](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/utils/tools.py#L669-L1036) and the [Tether entry](https://github.com/open-webui/open-webui/blob/v0.13.5/CHANGELOG.md#L158). The handlers' loader calls are in the [Tool create handler](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/routers/tools.py#L546-L590), the [Tool update handler](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/routers/tools.py#L717-L725), the [Function sync handler](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/routers/functions.py#L157-L172), the [Function create handler](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/routers/functions.py#L197-L218) and the [Function update handler](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/routers/functions.py#L365-L381). The two code-execution switches are separate controls; their engines default to `pyodide`, and the code-execution reference describes the legacy execution path. Browser Pyodide execution is distinct from server-side Python plugins. See [plugin and code-execution controls](https://docs.openwebui.com/reference/env-configuration/).

Audit **every group**, including all memberships of each ordinary user. Group permissions are additive: a false default or a false permission in one group cannot cancel a true grant from another group. Remove unintended Tools Access and Import grants as well as setting the defaults above. Apply this audit to model-workspace access and API-key permissions too. See [group permission merging](https://docs.openwebui.com/features/authentication-access/rbac/groups/) and the [permission defaults](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/config.py).

## 6. Constrain models, connections, and administrative data access

```
# default false
BYPASS_MODEL_ACCESS_CONTROL=false
# default false
USER_PERMISSIONS_WORKSPACE_MODELS_ACCESS=false
# default false
ENABLE_DIRECT_CONNECTIONS=false
# default true
ENABLE_ADMIN_CHAT_ACCESS=false
# default true
ENABLE_ADMIN_EXPORT=false
# default true
ENABLE_COMMUNITY_SHARING=false
# backend default dev; official Docker default prod
ENV=prod
```

Set each restricted model's **Access Control to Private**, then grant only the intended users or groups access. Workspace Models Access governs creation and editing, not which existing models a user may invoke. Inspect existing grants after changing visibility. At this pin the model create and update form takes `access_grants` and drops unknown top-level fields, so a top-level `access_control` field sent to it is discarded rather than applied. Separately, startup migrates legacy `access_control` values stored in tool-server connection and arena-model settings to `access_grants`, so there they are converted, not ignored; use `access_grants`, not an older `access_control` example, in new requests and configuration. See [resource access](https://docs.openwebui.com/features/authentication-access/rbac/groups/), [workspace permissions](https://docs.openwebui.com/features/authentication-access/rbac/permissions/), the [access-grant schema](https://docs.openwebui.com/reference/database-schema/), the [pinned model form](https://github.com/open-webui/open-webui/blob/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/models/models.py#L175-L184), and the [startup migration](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/main.py).

Ollama pull, create, copy, and delete routes already require an administrator. There is no `ENABLE_MODEL_*` switch for those operations: the boundary is the caller's role. Restrict admin membership and keep the Ollama service itself private so callers cannot bypass Open WebUI. See the [Ollama route dependencies](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/ollama.py).

Pin the intended backend destinations in **Settings > Admin > Connections**. The initial OpenAI-compatible destination defaults to `https://api.openai.com/v1`; inspect every configured connection on an existing installation. These URLs specify where Open WebUI sends requests; they are **not an egress firewall**. Independently restrict outbound destinations, including metadata services and unintended internal networks, as described in [egress-metadata.md](egress-metadata.md). See [connection configuration](https://docs.openwebui.com/getting-started/quick-start/connect-a-provider/starting-with-openai-compatible/) and the [URL defaults](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/config.py).

Direct Connections and `ENABLE_DIRECT_CONNECTIONS` are gone from v0.13.4, where the Tether desktop app takes their place ([changelog](https://github.com/open-webui/open-webui/blob/v0.13.5/CHANGELOG.md#L297)). On an earlier release keep it disabled unless required: it sends inference requests **from the browser to the provider** ([v0.13.3 code](https://github.com/open-webui/open-webui/blob/v0.13.3/src/routes/%2Blayout.svelte#L708-L735)), bypassing the backend inference proxy, and is not a server-side SSRF defense.

For chat confidentiality, disable **both** administrative chat access and administrative export, then restart. Otherwise export can expose conversations through a second surface. These controls restrict the application's admin features; they do not conceal data from an operator with database or deployment access. See the [admin control reference](https://docs.openwebui.com/reference/env-configuration/) and [chat-list and export enforcement](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/chats.py).

`ENABLE_COMMUNITY_SHARING=false` removes community sharing buttons and discovery UI. It does not disable every local sharing or export operation. Review the separate sharing permissions and existing shares where confidentiality requires them. See the [community-sharing reference](https://docs.openwebui.com/reference/env-configuration/).

Interactive API documentation is controlled by `ENV`: `/docs` and `/openapi.json` are registered only in `dev`. The backend defaults to `dev`; the official Docker image sets `prod`. Keep `ENV=prod` in production rather than relying on an unverified `ENABLE_SWAGGER_UI` variable. This removes documentation, not the APIs. See [application initialization](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/main.py), [backend defaults](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/env.py), and the [Dockerfile](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/Dockerfile).

## 7. Keep API keys off unless needed

```
# default false
ENABLE_API_KEYS=false
# default false
USER_PERMISSIONS_FEATURES_API_KEYS=false
```

If API clients are required, enable the global switch and grant `features.api_keys` only to selected groups under **Admin Panel > Users > Groups**. Keep the default permission false. Administrators can create keys whenever the global switch is enabled; ordinary users need the feature permission too. Keys inherit the owner's authority, so use an ordinary account for an ordinary application. See [API-key setup and permissions](https://docs.openwebui.com/features/authentication-access/api-keys/).

For an enabled deployment, restrict the routes:

```
ENABLE_API_KEYS=true
# default false
ENABLE_API_KEYS_ENDPOINT_RESTRICTIONS=true
API_KEYS_ALLOWED_ENDPOINTS=/api/chat/completions,/api/models
```

The endpoint list is an example for inference and model discovery; remove anything the client does not need. It matches an exact path **and its slash-separated descendants**, not HTTP methods. For example, allowing `/api/models` also allows `/api/models/anything` through this particular check. Enforce narrower path-and-method rules at the proxy when required. The restrictions apply to API keys across the instance, not separately per key. See [API-key configuration](https://docs.openwebui.com/features/authentication-access/api-keys/) and [endpoint matching](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/utils/auth.py).

Disabling the global switch rejects existing API keys as well as preventing creation; it does not delete those keys, and it does **not** disable JWT-authenticated APIs. See the [separate API-key and JWT authentication paths](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/utils/auth.py).

`ENABLE_API_KEY`, `ENABLE_API_KEY_ENDPOINT_RESTRICTIONS`, and `API_KEY_ALLOWED_ENDPOINTS` are deprecated names. Use the plural names shown above; do not assume every deprecated name is still honored by every release. See the [environment reference](https://docs.openwebui.com/reference/env-configuration/).

## 8. Bound retrieval, network access, and resource use

```
# default false
ENABLE_LOCAL_WEB_FETCH=false
# default false
AIOHTTP_CLIENT_ALLOW_REDIRECTS=false
WEB_FETCH_FILTER_LIST=docs.example.com,!internal.example.com
# default false; keep off if unused
ENABLE_WEB_SEARCH=false
# example limit in MB; default unset
RAG_FILE_MAX_SIZE=10
# example file count; default unset
RAG_FILE_MAX_COUNT=5
# default true
USER_PERMISSIONS_CHAT_FILE_UPLOAD=false
# default true
USER_PERMISSIONS_CHAT_WEB_UPLOAD=false
# default true
USER_PERMISSIONS_FEATURES_WEB_SEARCH=false
```

Replace the filter domains with your intended policy. `WEB_FETCH_FILTER_LIST` is comma-separated: entries without `!` form an allowlist, while `!` entries deny destinations. Custom entries extend the built-in blocklist. Keep local fetch and redirects disabled to reduce SSRF paths into private networks and cloud metadata services; enforce network egress separately. `ENABLE_RAG_LOCAL_WEB_FETCH` is the deprecated alias of `ENABLE_LOCAL_WEB_FETCH`. See [web-fetch configuration](https://docs.openwebui.com/reference/env-configuration/), the [filter and alias definitions](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/config.py), and the [redirect default](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/env.py).

Choose finite positive file limits for the available storage and processing capacity. They are not an aggregate storage quota or a general request quota. In the upload handler, the size check occurs after the storage upload has read the file, so also bound request bodies at the proxy. See the [upload handler](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/files.py).

**The feature permissions above are not sufficient to prohibit direct ingestion requests.** `POST /api/v1/files/` and `POST /api/v1/retrieval/process/web` require a verified user, but their handlers do not check the corresponding file-upload or web-upload feature permission. A verified user means an authenticated `user` or `admin`, not a pending account. If uploads must be unavailable, deny `/api/v1/files/` and applicable ingestion routes at the proxy. If URL ingestion must be unavailable, deny `/api/v1/retrieval/process/web`, `/api/v1/retrieval/process/youtube` (the same handler), and `/api/v1/retrieval/process/url` (which fetches URLs and can invoke web processing or file ingestion). Audit group grants and prevent access around the proxy. See [file uploads](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/files.py), [URL ingestion](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/retrieval.py), and [verified-user roles](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/utils/auth.py).

The native password-signin limiter is **15 attempts per 180 seconds per email address**. It is not an inference quota. Add proxy rate and concurrency limits, plus provider or gateway spend limits, for authenticated requests as well as anonymous traffic. See the [signin limiter](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/auths.py), [nginx.md](nginx.md), and [litellm.md](litellm.md).

## 9. Verify

**REASONED:** whole Verify section; every service comparison below rests on the Sources entries cited at that comparison. During marking review (October 2026), the three then-current bash blocks ran from files under Bash 5.3.9(1)-release with a Python 3.14.4 harness and scratch-confined command stubs; each passed `bash -n` and ShellCheck 0.11.0 with exit 0 and no output. The refusal and substituted-input results are recorded at each block's declaration. Earlier declarations elsewhere in this section describe historical authoring runs, which were not independently reproduced in this review. No live Open WebUI, TLS ingress, second-host fixture, identity provider or provider test credentials were supplied for this review. No service response was observed, and the exposed and fixed service comparisons remain REASONED from the pinned source and linked vendor documentation. During marking review (2026-10-14), the block 2 and 3 stub cases were repeated after adding credential refusals; those results are recorded at their declarations. During marking review (2026-10-14), all three then-current Verify bash blocks were extracted to files and each passed Bash 5.3.9(1)-release `bash -n` and ShellCheck 0.11.0 with exit 0 and no output. These syntax and lint checks did not execute the blocks or repeat the stub cases. Every marking-review and historical authoring run of bash -n, ShellCheck or stubs that this section records covered the three Verify bash blocks in an earlier form, whose guard refusals exited with status 1. Those runs also predate the change that makes each of the three blocks report its result in its exit status (1 for a finding, 2 for a guard refusal, 3 for a failed or inconclusive check, 0 for a pass or a named unclassified observation), so none of them covered the current form. They also predate block 1's listener-read refusal, which prints `ss is not installed here; not listing sockets` and makes block 1 exit 2 when `ss` is missing and no other part found something or was inconclusive. The local checks for the current block 1 are recorded at its declaration.

**REASONED:** operating guidance for every comparison below; no live Open WebUI or ordinary and administrator test accounts in the authoring environment. The operating guidance carries no command of its own, so nothing in it ran locally. The operating guidance rests on the verified-user roles in the guide's cited Open WebUI authentication helpers entry and the additive grants in the guide's cited Open WebUI groups entry: an administrator can pass a check that an ordinary user must fail, so an administrator's success alone cannot separate the exposed state from the fixed one. Run exposed comparisons only on a private, disposable installation. Keep production bootstrap private. Use ordinary users as well as administrators: an administrator's successful request does not demonstrate an ordinary user's boundary.

### Private binding, TLS, and ordinary signup

**REASONED:** This needs a deployed container, TLS ingress, and a second LAN/VPC host, unavailable here. The original listener, TLS, feature-flag, and browser checks are retained below with guarded URL substitution. Substitute your actual HTTPS origin inside the quotes on the `set --` line. Paste the whole block; do not put credentials in URLs. Values containing a literal apostrophe require proper shell quoting rather than direct substitution. This declaration covers the following block's listener read, certificate-validated HTTPS request, `/api/config` signup flag and browser registration attempt. No live Open WebUI, TLS ingress or second LAN/VPC host was supplied for marking review; publication expectations rest on the cited Docker port publishing entry and signup expectations on the cited Open WebUI auth routes and configuration defaults. During marking review (October 2026), the then-current block ran from files under Bash 5.3.9(1)-release with stub ss and curl: the written placeholder, empty value, literal LF and angle-bracket value printed the substitution refusal; zero or two values printed the exactly-one-origin refusal; omitting the initial `set --` line with a caller argument printed the whole-block refusal. The same October 2026 run printed the HTTPS-without-credentials refusal for HTTP, the three userinfo forms `https://user:pw@chat.internal`, `https://user@chat.internal` and `https://@chat.internal`, and an @ in a path, query or fragment. Each substitution, exactly-one-origin, whole-block and HTTPS-without-credentials refusal case in that October 2026 run exited 1 without calling a stub. Valid `https://chat.internal`, its trailing-slash form, an explicit port and a bracketed IPv6 origin reached `ss -tlnp` and both curl stubs and exited 0; the valid origin also exited 0 under `bash -u`. These October 2026 marking-review stub runs covered the following block in an earlier form, whose guard refusals exited with status 1. The recorded gate checks covered the earlier block that printed response headers and content. On 2026-10-31, an earlier form of the block, which printed the HTTPS response headers, curl error text and the `/api/config` response body, ran whole with scratch-confined ss and curl stubs in a plain shell and under inherited readonly and integer variables and an inherited `set -e`, with the same exit status in each. The fixed state exited 0, a failing ss 3, and a missing ss 2 with `ss is not installed here; not listing sockets` printed once. A port 3000 listener on 0.0.0.0, or `enable_signup: true` with ss missing or failing, exited 1. A failed HTTPS request with ss missing exited 3, and the unsubstituted placeholder exited 2 without calling a stub. In December 2026, the author reports that an earlier output-suppressing form of block 1 ran whole from a file under Bash 5.3.9(1)-release with scratch-confined ss and curl stubs in plain Bash, under `bash -e -u -o pipefail` and under `bash --posix` with inherited `SHELLOPTS=errexit:nounset:pipefail`, with the same exit status in each. Those December 2026 runs printed the stubbed listener table and none of the stubbed header, body or curl error text, and they accepted a stubbed HTTP 401 with curl exit 0. The December author matrix omitted the inherited readonly and integer variable states from the October 31 runs. On 2026-12-06, the current block 1 passed `bash -n` with Bash 5.3.9(1)-release and ShellCheck 0.11.0 on the exact extract. The unmodified placeholder exited 2 without invoking the stubs in all four modes. With only the documented HTTPS origin substitution, 44 local cases per mode passed in plain Bash, `bash -e -u -o pipefail`, `bash --posix` with inherited `SHELLOPTS=errexit:nounset:pipefail`, and `bash -x`. These 176 runs used ss and curl stubs, Python 3.14.4 for parsing, and GNU awk 5.3.2 for the no-Python fallback. The cases confirmed that /api/config findings require curl success and HTTP 200, and that the Python path rejects nonfinite JSON constants and duplicate members and requires JSON booleans for the flags it reads. Onboarding true, features.auth false and open signup each produced a finding. Without Python, the text match still reported open signup after a successful HTTP 200 response. No header, body or curl error sentinel appeared in stdout or stderr. A failing fallback awk and a failing Python shim each triggered the generic strict UTF-8 JSON diagnostic and exit 3, so that diagnostic alone cannot establish a parse error. Static reasoning: an HTTPS authority containing userinfo has a literal @ and matches the refusal arm, whereas a valid HTTPS origin has no @. Inputs with a path, query or fragment are URLs rather than origins. The guard is not a complete origin validator. No live listener, TLS, feature-flag or browser result was observed. Expected exposed signup reports `features.enable_signup: true` and admits pending registration; fixed signup reports `false` and refuses registration. At commit 926f826 (changelog through v0.13.5), an anonymous `/api/config` request [reports `onboarding: true` while no user exists, and reports `features.auth` from `WEBUI_AUTH`](https://github.com/open-webui/open-webui/blob/926f826eaef6179c092a936eede6c7363e425975/backend/open_webui/main.py#L2384-L2522), so the block also exits 1 when the top-level `onboarding` is `true` or `features.auth` is `false`. The block classifies `/api/config` only after curl succeeds and the server answers HTTP 200. Python 3 reads strict UTF-8 JSON, rejecting NaN, Infinity and repeated members anywhere in the document. The signup flag must be a JSON boolean, and the onboarding and auth flags must be JSON booleans when present. Missing signup or a nonboolean flag makes the check inconclusive unless a finding takes precedence. If Python 3 is missing, the block can still report `enable_signup: true` using the published text match after HTTP 200. That fallback checks only the signup text and otherwise exits 3 unless another check gives a finding. The block prints fixed diagnostics and findings while suppressing response headers, bodies and curl error text. Expected exposed publication is reachable externally or lacks working certificate-validated HTTPS; the fixed deployment serves HTTPS and publishes only the intended loopback mapping. A certificate error, local socket error or DNS failure does not prove private ingress. See [Docker port publishing](https://docs.docker.com/engine/network/port-publishing/).

```bash
(
  set +x                                # keep response content out of Bash traces
  set +e                                # errexit off here, so a command that ends nonzero is recorded below instead of ending the block
  set -- PASTE_WHOLE_BLOCK 'https://chat.example.com'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block; not probing"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "provide exactly one HTTPS origin; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the origin holds a non-ASCII character: give its host's ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|""|*[[:cntrl:]]*)
      echo "substitute your HTTPS origin inside the quotes; not probing"; exit 2 ;;
    https://*@*)
      echo "use an HTTPS origin without credentials; not probing"; exit 2 ;;
    https://*)
      set -- "$1" 0                     # the 2nd value is the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 2 (a part refused to run), which outranks 0
      if command -v ss >/dev/null; then
        set -- "$1" "$2" "$(if ss -tlnp; then printf '\n0'; else printf '\n%s' "$?"; fi)"
        set -- "$1" "$2" "${3%$'\n'*}" "${3##*$'\n'}"   # the listener table, then ss's exit status
        printf '%s' "$3"   # read every listener; the published mapping should be 127.0.0.1:3000 only, never 0.0.0.0 or ::.
                           # ss shows host listeners, not Docker's NAT: use Docker Engine 28.0+ for loopback publishing
                           # (older engines let a same-L2 host reach a localhost-published port), confirm the mapping is
                           # 127.0.0.1:3000->8080/tcp, and from another LAN/VPC host confirm nothing answers on port 3000.
                           # The check below also counts any 127.x.x.x, [::1] or [::ffff:127.x.x.x] address as loopback.
        [ "$4" = 0 ] || { echo "ss -tlnp failed; inconclusive"; set -- "$1" 3 "$3" "$4"; }
        if printf '%s' "$3" | awk 'NR > 1 && $4 ~ /:3000$/ && $4 !~ /^127\./ && index($4, "[::1]") != 1 && index($4, "::ffff:127.") != 2 { found = 1 } END { exit !found }'; then
          echo "FINDING: a listener on port 3000 is bound to a non-loopback address"; set -- "$1" 1 "$3" "$4"
        else
          case "$?" in 1) ;; *) echo "awk could not read the listener list; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 "$3" "$4" ;; esac
        fi
      else
        echo "ss is not installed here; not listing sockets"
        case "$2" in 0) set -- "$1" 2 ;; esac
      fi
      curl -q -g -sI -o /dev/null --noproxy '*' --connect-timeout 5 --max-time 20 \
        -w '\nhttp=%{http_code} exit=%{exitcode}\n' "${1%/}/" 2>/dev/null
                                           # serves over TLS without -k; --noproxy so a client proxy cannot answer
      case "$?" in 0) ;; *) echo "the HTTPS request failed, and a certificate error, local socket error or DNS failure does not prove private ingress; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;; esac
      # Signup state, programmatically: Open WebUI serves its feature flags at /api/config.
      set -- "$1" "$2" "$(
        curl -q -g -s --noproxy '*' --connect-timeout 5 --max-time 20 -w '\n%{http_code}' "${1%/}/api/config" 2>/dev/null |
          {
            if command -v python3 >/dev/null; then
              python3 -I - 3<&0 <<'PY_CONFIG'
if True:
                import json, sys
                def unique(pairs):
                    result = {}
                    for key, value in pairs:
                        if key in result:
                            raise ValueError("repeated member")
                        result.setdefault(key, value)
                    return result
                def refuse(name):
                    raise ValueError("not JSON: " + name)
                with open(3, "rb") as response:
                    body, _, status = response.read().rpartition(b"\n")
                if status != b"200":
                    sys.stdout.write("http")
                    sys.exit()
                config = json.loads(body.decode("utf-8"), object_pairs_hook=unique, parse_constant=refuse)
                if not isinstance(config, dict):
                    raise ValueError("expected a JSON object")
                features = config.get("features")
                if not isinstance(features, dict):
                    features = {}
                onboarding = config.get("onboarding")
                auth = features.get("auth")
                signup = features.get("enable_signup")
                flags = list()
                if onboarding is True:
                    flags.append("onboarding")
                if auth is False:
                    flags.append("no-auth")
                if signup is True:
                    flags.append("signup-on")
                if (not isinstance(signup, bool)
                    or ("onboarding" in config and not isinstance(onboarding, bool))
                    or ("auth" in features and not isinstance(auth, bool))):
                    flags.append("other")
                sys.stdout.write(" ".join(flags))
PY_CONFIG
            else
              printf 'fallback '
              # Check the body with the published text match, reserving the last line for curl's HTTP code.
              awk 'NR > 1 && previous ~ /"enable_signup" *: *true/ { found = 1 }
                   { previous = $0 }
                   END { printf "%s", previous != "200" ? "http" : found ? "signup-on" : "other" }'
            fi
          } 2>/dev/null
        printf '\n%s\n%s' "${PIPESTATUS[1]}" "${PIPESTATUS[0]}"
      )"
      set -- "$1" "$2" "${3##*$'\n'}" "${3%$'\n'*}"
      set -- "$1" "$2" "$3" " ${4%$'\n'*} " "${4##*$'\n'}"
      case "$4" in
        *" fallback "*) echo "python3 is not installed here; onboarding and auth flags not read; inconclusive" ;;
      esac
      if [ "$3" != 0 ]; then
        echo "curl exit $3: the /api/config request failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3
      elif [ "$5" != 0 ]; then
        echo "the /api/config response could not be read as strict UTF-8 JSON; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3
      elif [[ "$4" == *" http "* ]]; then
        echo "/api/config did not answer HTTP 200; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3
      else
        case "$4" in
          *" onboarding "*) echo "FINDING: /api/config reports onboarding true, so the next account to register becomes the administrator"; set -- "$1" 1 "$3" "$4" "$5" ;;
        esac
        case "$4" in
          *" no-auth "*) echo "FINDING: /api/config reports auth false, so Open WebUI runs without sign-in"; set -- "$1" 1 "$3" "$4" "$5" ;;
        esac
        case "$4" in
          *" signup-on "*) echo "FINDING: /api/config reports enable_signup true, so ordinary signup is open"; set -- "$1" 1 "$3" "$4" "$5" ;;
        esac
        case "$4" in
          *" other "*)
            if [[ "$4" != *" fallback "* ]]; then
              echo "/api/config needs boolean features.enable_signup and boolean onboarding and features.auth when present; inconclusive"
            fi
            [ "$2" = 1 ] || set -- "$1" 3
            ;;
        esac
      fi
      # In a private browser window, AFTER your admin account exists: the sign-up option is absent AND an actual
      # registration attempt is REFUSED (a missing button alone is not proof). With signup on, registering a new
      # account yields a pending/unapproved user, not access.
      echo "block exit $2; listeners other than a non-loopback port 3000, the Docker mapping, the HTTPS status code printed above and the browser registration attempt are not classified, so judge them yourself"
      exit "$2"
      ;;
    *) echo "use an HTTPS origin without credentials; not probing"; exit 2 ;;
  esac
)
```

**REASONED:** following block; from the separate LAN/VPC host, probe the actual Open WebUI host address, per the cited Docker port publishing entry. This second host is unavailable here. During marking review (October 2026), the then-current block ran from files under Bash 5.3.9(1)-release with a curl stub: the written placeholder, empty value, literal LF and angle-bracket value printed the substitution refusal, zero or two host values printed the exactly-one-host refusal, and omitting the initial `set --` line with a caller argument printed the whole-block refusal. Each of those refusal cases exited 1 without calling curl. The addresses `127.0.0.1` and `[::1]` in the same October 2026 run each reached only the curl stub with the corresponding HTTP URL on port 3000 and exited 0. These runs observed no network boundary. For IPv6, put the literal address in square brackets inside the quotes. A privately isolated exposed fixture should answer on port 3000; the fixed publication must not. Confirm that the intended HTTPS service still works and inspect the reported error before attributing a failure to the network boundary. During marking review (2026-10-14), the updated block ran from a file under Bash 5.3.9(1)-release with a scratch-confined curl stub: all cases recorded above repeated with the same messages and exit statuses; `user:pw@host`, `user@host`, `@host`, `host/path@tail`, `host?q=@tail` and `host#@tail` each printed "use a host address without credentials; not probing", exited 1 and called no stub. No network boundary was observed. Both sets of stub runs covered the following block in an earlier form, whose guard refusals exited with status 1; neither was re-run on the current form, whose guard refusals exit with status 2.

```bash
(
  set +e                                # errexit off here, so a failed request is reported below instead of ending the block
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_OPENWEBUI_HOST_IP'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block; not probing"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "provide exactly one host address; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the address holds a non-ASCII character: give an ASCII IP address or the host's punycode (xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|""|*[[:cntrl:]]*)
      echo "substitute the actual host address inside the quotes; not probing"; exit 2 ;;
    *@*)
      echo "use a host address without credentials; not probing"; exit 2 ;;
    *)
      set -- "$1" "$(if curl -q -g -sS -o /dev/null --noproxy '*' --connect-timeout 5 --max-time 20 \
        -w 'http=%{http_code} exit=%{exitcode} err=%{errormsg}\n%{time_connect}' "http://$1:3000/"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
      set -- "$1" "${2##*$'\n'}" "${2%$'\n'*}"   # curl's exit status, then its output
      printf '%s\n' "${3%$'\n'*}"         # the http= line
      case "$2:${3##*$'\n'}" in
        0:*) echo "FINDING: port 3000 answered over HTTP from this host"; exit 1 ;;
        7:0.000000|28:0.000000) echo "block exit 0, an unclassified observation: nothing answered on port 3000, as the fixed publication requires, but a local error gives the same exit status, so read the err= text above and confirm the intended HTTPS service still works before attributing this to the network boundary"; exit 0 ;;
        *) echo "curl exit $2 is neither an answer nor a refused or timed-out connection; inconclusive"; exit 3 ;;
      esac
      ;;
  esac
)
```

### Protected requests for the comparisons below

**REASONED:** preparation for the protected request block below. The Bearer header and API-key use rest on the Sources entries [Open WebUI API endpoints: model discovery, chat requests, ingestion, and development documentation (rolling documentation, checked December 2026)](https://docs.openwebui.com/reference/api/) and [Open WebUI API keys: global enablement, group permissions, and inherited authority (rolling documentation, checked September 2026)](https://docs.openwebui.com/features/authentication-access/api-keys/). The authoring environment had no live Open WebUI or test identity, so only the file handling ran locally: a mode-0600 header file in a mode-0700 directory, an empty header file and an empty body file were created. The block, with `curl` stubbed in that local run, accepted the empty header file as an anonymous request and passed each file to curl only as an `@` path (`-H`, `--data-binary`, or `-F file=` for `UPLOAD`), so no file content reached the command line. That stub run covered the protected request block in an earlier form, whose guard refusals exited with status 1; it was not re-run on the current form, whose guard refusals exit with status 2. Prepare a mode-0600 header file in a private directory containing `Authorization: Bearer ` followed by the disposable test JWT or API key. Use an empty file for anonymous requests. Put JSON request bodies, including signup passwords, in a separate protected file; use an empty body file for GET. For `UPLOAD`, the body file is the harmless file to upload.

**REASONED:** endpoint and response guidance for the protected request block below. Signin, signup and API-key responses rest on the Sources entry [Open WebUI auth routes: first-admin signup, auto-disable, password-auth ordering, trusted-header provisioning, signin limiter, and API-key creation](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/auths.py), and export responses on [Open WebUI chat router: administrative chat access and export checks](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/chats.py). The authoring environment had no live Open WebUI, so only the guard and response directory ran locally, against a stub `curl`: the block accepted `https://chat.internal/api/models` and `http://127.0.0.1:3000/docs`, and refused `http://chat.internal/api/models` and `http://127.0.0.1:8080/api/models` with "use HTTPS or the loopback backend; not probing". The block, in the same local run against the stub `curl`, refused an unsubstituted `REPLACE_WITH_TEST_USER_ID` path with "substitute every placeholder inside the quotes; not probing", and created each private response directory with mode 0700. Those stub runs covered the protected request block in an earlier form, whose guard refusals exited with status 1; none was re-run on the current form, whose guard refusals exit with status 2. No response content was observed. Use the actual HTTPS endpoint, or `http://127.0.0.1:3000/...` on the backend host. Replace placeholders inside the quoted arguments. Responses are captured privately because signin, signup, API-key, and export responses can contain credentials or private data.

**REASONED:** following block; protected requests support the comparisons below from the cited Open WebUI handlers; no live deployment or test identities are available.

```bash
(
  set +e                                # errexit off here, so a failed request is reported below instead of ending the block
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_ENDPOINT_URL' 'GET' 'REPLACE_WITH_HEADER_FILE' 'REPLACE_WITH_BODY_FILE'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block; not probing"; exit 2; }
  shift
  [ "$#" -eq 4 ] || { echo "provide endpoint, method, header file and body file; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the URL holds a non-ASCII character: give its host's ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the request method, value 2, which must be GET, POST, DELETE or UPLOAD and only selects the curl branch below
  case "$2" in
    *REPLACE_WITH_*)
      echo "substitute every placeholder inside the quotes; not probing"; exit 2 ;;
  esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the header file, value 3, a local path that curl reads only as the -H @file header source
  case "$3" in
    *REPLACE_WITH_*)
      echo "substitute every placeholder inside the quotes; not probing"; exit 2 ;;
  esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the body file, value 4, a local path that curl reads only as the --data-binary @file body or the -F file=@ upload
  case "$4" in
    *REPLACE_WITH_*)
      echo "substitute every placeholder inside the quotes; not probing"; exit 2 ;;
  esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: this case checks all four values joined; the endpoint URL, value 1, passes the non-ASCII guard above, and the method, header file and body file, values 2 to 4, are waived above
  case "|$1|$2|$3|$4|" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|*'||'*|*[[:cntrl:]]*)
      echo "substitute every placeholder inside the quotes; not probing"; exit 2 ;;
  esac
  case "$1" in
    https://*@*|http://127.0.0.1:3000/*@*)
      echo "use an endpoint without credentials; not probing"; exit 2 ;;
    https://*|http://127.0.0.1:3000/*)
      [ -r "$3" ] || { echo "header file is unreadable"; exit 2; }
      [ -r "$4" ] || { echo "body file is unreadable"; exit 2; }
      case "$2" in
        GET|POST|DELETE|UPLOAD) ;;
        *) echo "use GET, POST, DELETE or UPLOAD; not probing"; exit 2 ;;
      esac
      umask 077
      set -- "$@" "$(mktemp -d)"         # empty if mktemp fails, which the next line catches
      [ -d "$5" ] || { echo "cannot create private results directory"; exit 3; }
      printf 'Private response directory: %s\n' "$5"
      case "$2" in
        GET)
          curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 60 \
            -H "@$3" -o "$5/body" -D "$5/headers" \
            -w 'http=%{http_code} exit=%{exitcode} err=%{errormsg}\n' "$1"
          ;;
        POST)
          curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 60 \
            -H "@$3" -H 'Content-Type: application/json' --data-binary "@$4" \
            -o "$5/body" -D "$5/headers" \
            -w 'http=%{http_code} exit=%{exitcode} err=%{errormsg}\n' "$1"
          ;;
        DELETE)
          curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 60 \
            --request DELETE \
            -H "@$3" -H 'Content-Type: application/json' --data-binary "@$4" \
            -o "$5/body" -D "$5/headers" \
            -w 'http=%{http_code} exit=%{exitcode} err=%{errormsg}\n' "$1"
          ;;
        UPLOAD)
          curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 60 \
            -H "@$3" -F "file=@$4" -o "$5/body" -D "$5/headers" \
            -w 'http=%{http_code} exit=%{exitcode} err=%{errormsg}\n' "$1"
          ;;
      esac
      set -- "$1" "$2" "$3" "$4" "$5" "$?"   # curl's exit status
      case "$6" in
        0) echo "block exit 0, an unclassified observation: a completed request is not a pass on its own, so compare the http= line above and the response in $5 with the comparison you are running"; exit 0 ;;
        *) echo "curl exit $6: the request failed; inconclusive"; exit 3 ;;
      esac
      ;;
    *) echo "use HTTPS or the loopback backend; not probing"; exit 2 ;;
  esac
)
```

**REASONED:** preceding block; covers its guard and all four request modes. No live Open WebUI or test identities were supplied for marking review; each service comparison states its expected exposed and fixed outcomes where it uses the block, per the Sources entries cited there. During marking review (October 2026), the then-current block ran from files under Bash 5.3.9(1)-release with scratch-confined curl and mktemp stubs: the written placeholders and a placeholder, empty value or literal LF in each of the four argument positions printed the substitution refusal; three or five values printed the four-argument refusal. The same October 2026 run produced further refusals: omitting the initial `set --` line with a caller argument printed the whole-block refusal; `http://chat.internal/api/models` and `http://127.0.0.1:8080/api/models` printed the HTTPS-or-loopback refusal. The same October 2026 run printed the corresponding unreadable-file message separately for nonexistent header and body paths, and printed the supported-method refusal for PATCH. Each substitution, four-argument, whole-block, HTTPS-or-loopback, unreadable-file and supported-method case in that October 2026 run exited 1 without calling curl or mktemp or creating a results directory. GET, POST, DELETE and UPLOAD at `https://chat.internal/api/models`, and GET at `http://127.0.0.1:3000/docs`, each exited 0 with empty readable header and body fixtures, called the mktemp stub's scratch-only directory helper, created one mode-0700 results directory and reached the curl stub. Each passed the header file as an `@` path; POST and DELETE supplied JSON content type and body-file `@` paths, DELETE added `--request DELETE`, and UPLOAD supplied `file=@` with the body-file path. Static reasoning: the outer method case admits only these four methods and the intervening `set --` appends a directory without changing the method, so no inner default arm is needed. No response content was observed. The guard checks arguments, not file contents. Inspect request files before sending them, especially registration bodies and requests captured from administrative actions. Do not use a production credential for an exposed comparison. Remove test accounts, keys, uploads, and private response files after recording redacted evidence. During marking review (2026-10-14), the updated block ran from a file under Bash 5.3.9(1)-release with scratch-confined curl and mktemp stubs: all cases recorded above repeated with the same messages and exit statuses; an embedded `REPLACE_WITH_TEST_USER_ID` endpoint also printed the substitution refusal and exited 1 without calling a stub. HTTPS endpoints with `user:pw@`, `user@` or empty userinfo, and HTTPS or allowed loopback endpoints containing @ in a path, query or fragment, each printed "use an endpoint without credentials; not probing", exited 1 and called neither stub nor created a results directory. Accepted runs again created mode-0700 response directories and passed request files as @ paths. No service response was observed. Both sets of stub runs covered the preceding block in an earlier form, whose guard refusals exited with status 1; neither was re-run on the current form, whose guard refusals exit with status 2.

### Authentication and provisioning

**REASONED:** Cookie attributes need a running Open WebUI, HTTPS ingress, disposable login, and configured OAuth provider; no container runtime or live fixture is available here. With password signin enabled on the private fixture, use the protected helper to POST `/api/v1/auths/signin` with valid `email` and `password` fields; inspect the saved `headers` file for the `token` cookie. In a fresh browser, visit `/oauth/REPLACE_WITH_CONFIGURED_PROVIDER/login` with the provider substituted, complete login, and inspect `Set-Cookie` headers throughout the flow for `owui-session`. With both Secure settings false and no proxy cookie rewriting, issued cookies should lack `Secure`. After setting both true and restarting, repeat through public HTTPS: require `Secure` and `HttpOnly` on both cookies and check `SameSite` against the intended configuration (`lax` by default). A response that issues no relevant cookie is inconclusive; record unused flows as not applicable. Redact cookie values. See [auth cookie creation](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/auths.py), [session middleware](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/main.py), and [cookie defaults](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/env.py).

**REASONED:** These comparisons require a running disposable Open WebUI, controlled accounts, a trusted proxy, an identity provider, and optional shared Redis, unavailable here. Use the protected request block and the specified browser flows.

| Control | Concrete comparison and expected outcomes |
| --- | --- |
| Ordinary signup and first-admin exception | **REASONED:** whole row; no container runtime or live Open WebUI with an empty and a bootstrapped database in the authoring environment, per the guide's cited Open WebUI auth routes and Open WebUI configuration defaults entries. Locally, the protected request block in POST mode for `https://chat.internal/api/v1/auths/signup`, with an empty header file and a JSON body that jq parsed, reached only a stub curl with those arguments. The stub runs recorded in this row covered the protected request block in an earlier form, whose guard refusals exited with status 1; none was re-run on the current form, whose guard refusals exit with status 2. Expected: on an empty database with the login form enabled, signup bootstraps an administrator even with `ENABLE_SIGNUP=false`; after bootstrap, explicitly enabled signup admits a pending account (exposed) and disabled signup returns 403 (fixed). POST `/api/v1/auths/signup` anonymously with valid `name`, `email`, and `password` fields in the protected body. On an empty fixture with the login form enabled, even `ENABLE_SIGNUP=false` permits bootstrap. After bootstrap, explicitly enabled signup admits a pending account; disabled signup returns 403. See the [signup handler](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/auths.py). |
| OAuth provisioning | **REASONED:** whole row; no identity provider, browser session or live Open WebUI in the authoring environment, per the guide's cited Open WebUI SSO and Open WebUI configuration defaults entries. The row is a browser flow with no command or literal configuration, so nothing in it ran locally. Expected: with OAuth signup enabled a new approved-domain identity is provisioned despite ordinary signup being off (exposed); with it disabled the new identity is not provisioned while an already-linked permitted account still signs in (fixed). In a fresh browser, visit `/oauth/REPLACE_WITH_CONFIGURED_PROVIDER/login`, substituting the configured provider, and complete login with a new approved-domain identity. With OAuth signup enabled, provisioning can occur despite ordinary signup being off; with it disabled, the new identity must not be provisioned. An already-linked permitted account should still sign in. Separately try an excluded domain. See [OAuth signup and domain controls](https://docs.openwebui.com/features/authentication-access/auth/sso/). |
| Trusted identity and password-auth ordering | **REASONED:** whole row; no trusted proxy, controlled accounts or live Open WebUI in the authoring environment, per the guide's cited Open WebUI auth routes and Open WebUI SSO entries. Locally, the protected request block in POST mode for `http://127.0.0.1:3000/api/v1/auths/signin`, with a header file holding a forged identity header and a signin body that jq parsed, reached only a stub curl, which received the header file as an `@` path. The stub runs recorded in this row covered the protected request block in an earlier form, whose guard refusals exited with status 1; none was re-run on the current form, whose guard refusals exit with status 2. Expected: an unstripped forged administrator header impersonates that administrator (exposed); fixed ingress rejects it or replaces it with the authenticated identity (fixed); with `ENABLE_PASSWORD_AUTH=false`, `/signin` returns 403. POST `/api/v1/auths/signin` with the fixture's configured identity header in the protected header file and a valid signin-shaped JSON body. An unstripped forged admin header can impersonate that admin; fixed ingress must reject it or replace it with the authenticated identity. Separately, `ENABLE_PASSWORD_AUTH=false` makes `/signin` return 403 before trusted-header handling. See the [signin handler](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/auths.py). |
| Key persistence and token lifecycle | **REASONED:** whole row; no container runtime, replicas, shared Redis or live Open WebUI in the authoring environment, per the guide's cited Open WebUI authentication helpers, Open WebUI v0.13.5 authentication helpers, Open WebUI launcher and Open WebUI environment defaults entries. Locally, the protected request block in GET mode for `https://chat.internal/api/models` and in POST mode for `https://chat.internal/api/v1/auths/signout` with an empty body reached only a stub curl. The stub runs recorded in this row covered the protected request block in an earlier form, whose guard refusals exited with status 1; none was re-run on the current form, whose guard refusals exit with status 2. Expected: with the same injected key the unexpired token keeps working across recreation and replicas, and at v0.13.5 a changed key rejects it, unchecked at the pin; after signout the token stays usable until expiry without Redis (exposed) and is refused on every worker with working shared revocation (fixed). Sign in and save the JWT privately. GET `/api/models` before and after recreating the disposable container with the same data volume and injected key, then against each replica: the unexpired token should continue working. At v0.13.5 a changed signing key rejects it; this guide has not checked that against its pinned commit. POST `/api/v1/auths/signout`, then repeat GET using the saved token: without Redis it remains usable until expiry; with working shared revocation it is refused on every worker. Check expiry separately. See [token signing and revocation](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/utils/auth.py) and the [v0.13.5 token signing and verification](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/utils/auth.py#L235-L244). |

### Execution, models, connections, and data

**REASONED:** These comparisons need a running UI, disposable users and groups, reviewed harmless plugins, a working model backend, and controlled connection targets, unavailable here. Save any browser-generated request used for replay into protected files; do not put its credentials in command arguments.

| Control | Concrete comparison and expected outcomes |
| --- | --- |
| Plugin execution | **REASONED:** whole row; no live Open WebUI, model backend or reviewed canary plugin in the authoring environment, per the guide's cited Open WebUI plugin loader and Open WebUI environment configuration reference entries. Locally, the protected request block in GET mode for `https://chat.internal/api/v1/functions/` and `https://chat.internal/api/v1/tools/` reached only a stub curl. The stub runs recorded in this row covered the protected request block in an earlier form, whose guard refusals exited with status 1; none was re-run on the current form, whose guard refusals exit with status 2. Expected: the canary marker appears with plugins enabled (exposed) and the plugin no longer executes after disabling and restarting (fixed), when local plugins also disappear from both lists; external tool servers may remain at the pinned commit but also disappear at v0.13.5. With a reviewed canary Tool or Function enabled on the private fixture, submit a chat that invokes it and record its harmless marker. Disable plugins, restart, and repeat the same chat request: the plugin must no longer execute. GET `/api/v1/functions/` and `/api/v1/tools/` too; local plugins disappear, while external tool servers may remain at the pinned commit and should also disappear at v0.13.5. A management request being accepted does not by itself mean execution is enabled. See [plugin loading](https://docs.openwebui.com/reference/plugins/) and [the switch's scope](https://docs.openwebui.com/reference/env-configuration/). |
| Additive group permissions | **REASONED:** whole row; no live Open WebUI, test users or groups in the authoring environment, per the guide's cited Open WebUI groups entry. The creation request is replayed from the browser through the protected request block, whose POST mode, run with other endpoints, reached only a stub curl locally; nothing else in the row can run here. The stub runs recorded in this row covered the protected request block in an earlier form, whose guard refusals exited with status 1; none was re-run on the current form, whose guard refusals exit with status 2. Expected: with a group Tools Access grant the ordinary user saves the reviewed Tool (exposed); with the grant removed from every membership the same valid request is refused (fixed), and a false grant in a second group is not a deny. With plugins enabled only on the private fixture, give a test user a group Tools Access grant while the default remains false. Save a reviewed harmless Tool through the workspace. Remove the grant from every membership and repeat the same valid creation request: ordinary-user authorization must refuse it. A false grant in a second group must not be mistaken for a deny. See [permission merging](https://docs.openwebui.com/features/authentication-access/rbac/groups/). |
| Code execution | **REASONED:** whole row; no live Open WebUI or configured code-execution engine in the authoring environment, per the guide's cited Open WebUI hardening and Open WebUI configuration defaults entries. Locally, the harmless payload ran under the authoring Python 3: `print(1 + 1)` printed `2`, the marker an enabled execution path should show. Expected: the chat code block and the code-interpreter request execute before their switches are disabled (exposed) and those paths are unavailable afterwards (fixed). On the private fixture, compare execution of a harmless `print(1 + 1)` chat code block and a code-interpreter request before and after disabling their respective switches. Record browser and configured-engine activity separately; after disabling, those execution paths should be unavailable. This does not test terminals or server-side plugins. See [code-execution controls](https://docs.openwebui.com/getting-started/advanced-topics/hardening/). |
| Model access | **REASONED:** whole row; no live Open WebUI, configured test model or test users in the authoring environment, per the guide's cited Open WebUI groups and Open WebUI API endpoints entries. Locally, the protected request block in GET mode for `https://chat.internal/api/models` and in POST mode for `https://chat.internal/api/chat/completions` with a chat body that jq parsed reached only a stub curl. The stub runs recorded in this row covered the protected request block in an earlier form, whose guard refusals exited with status 1; none was re-run on the current form, whose guard refusals exit with status 2. Expected: an excluded user who can still invoke the model is the exposed outcome; after the model is made Private the user with a read grant still obtains a completion while the excluded user cannot invoke it or create workspace models (fixed). GET `/api/models`, then POST a minimal valid chat to `/api/chat/completions` using a configured test model. Compare a user with a read grant and one without it after making the model Private. The authorized user must still obtain a completion; the excluded user must not invoke that model. Also confirm the excluded user cannot create workspace models. See [model access grants](https://docs.openwebui.com/features/authentication-access/rbac/groups/) and [API request examples](https://docs.openwebui.com/reference/api/). |
| Ollama administration | **REASONED:** whole row; no isolated Ollama backend, test administrator and ordinary accounts or live Open WebUI in the authoring environment, per the guide's cited Open WebUI Ollama router entry. Locally, the protected request block in DELETE mode for `https://chat.internal/ollama/api/delete` and `http://127.0.0.1:3000/ollama/api/delete/0`, with a body holding a `model` field that jq parsed, reached only a stub curl as `--request DELETE` with the JSON content type and the body file. The stub runs recorded in this row covered the protected request block in an earlier form, whose guard refusals exited with status 1; none was re-run on the current form, whose guard refusals exit with status 2. Expected: an ordinary user completing the operation is the exposed outcome; ordinary users receive authorization refusal before the backend operation while the matched administrator request succeeds (fixed). On an isolated backend, capture valid pull, create, copy, and delete requests for disposable model resources. Use `DELETE /ollama/api/delete` for deletion (or `/ollama/api/delete/{url_idx}` with the actual backend index), selecting `DELETE` in the protected helper and putting the disposable model's `model` field in the protected JSON body. Replay each with an ordinary user's JWT, then an administrator's JWT. Ordinary users must receive authorization refusal before the backend operation; matched admin requests establish that the payload and backend work. Never test deletion against a production model. See [Ollama administrative routes](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/ollama.py). |
| Connection destinations | **REASONED:** whole row; no approved backend connection, controlled excluded destination, egress records or live Open WebUI in the authoring environment, per the guide's cited Open WebUI OpenAI-compatible connections and Open WebUI v0.13.4 changelog and v0.13.3 browser code entries; the exclusion itself is the network policy from egress-metadata.md, not an Open WebUI control. A canary chat can use the protected request block, whose POST mode for `https://chat.internal/api/chat/completions` reached only a stub curl locally; the egress and browser records cannot be produced here. The stub runs recorded in this row covered the protected request block in an earlier form, whose guard refusals exited with status 1; none was re-run on the current form, whose guard refusals exit with status 2. Expected: a request reaching the excluded destination is the exposed outcome; the approved destination works while the excluded one receives no request (fixed); before v0.13.4, browser-to-provider inference appears with Direct Connections enabled and is absent when disabled. Send a canary chat through each approved backend connection and inspect backend egress records. In a private fixture with disposable credentials, compare an approved destination with a controlled destination excluded by the network policy. The latter must receive no request while the approved destination works. If testing Direct Connections before v0.13.4, browser network records should show browser-to-provider inference when enabled and its absence when disabled. See the [v0.13.4 changelog entry](https://github.com/open-webui/open-webui/blob/v0.13.5/CHANGELOG.md#L297) and [egress-metadata.md](egress-metadata.md). |
| Administrative chat access and export | **REASONED:** whole row; no live Open WebUI, test administrator and user accounts or canary chats in the authoring environment, per the guide's cited Open WebUI chat router and Open WebUI environment defaults entries. Locally, the protected request block refused the unsubstituted `REPLACE_WITH_TEST_USER_ID` path with "substitute every placeholder inside the quotes; not probing", and in GET mode with a substituted ID and for `/api/v1/chats/all/db` reached only a stub curl. The stub runs recorded in this row covered the protected request block in an earlier form, whose guard refusals exited with status 1; none was re-run on the current form, whose guard refusals exit with status 2. Expected: with the controls enabled both requests expose the canary chats (exposed); after disabling both and restarting both are refused while the chat owner keeps normal access (fixed). As an admin, GET `/api/v1/chats/list/user/REPLACE_WITH_TEST_USER_ID` and `/api/v1/chats/all/db`, substituting the test user ID. With the controls enabled, the fixture exposes its canary chats. After disabling both controls and restarting, both requests must be refused; the chat owner must retain normal access. See [chat-list and export enforcement](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/chats.py). |
| Documentation and community UI | **REASONED:** whole row; no isolated `ENV=dev` and `ENV=prod` fixtures or live Open WebUI in the authoring environment, per the guide's cited Open WebUI application initialization, Open WebUI environment defaults and Open WebUI environment configuration reference entries. Locally, the protected request block in GET mode for `http://127.0.0.1:3000/docs` and `https://chat.internal/openapi.json` with an empty header file reached only a stub curl. The stub runs recorded in this row covered the protected request block in an earlier form, whose guard refusals exited with status 1; none was re-run on the current form, whose guard refusals exit with status 2. Expected: Swagger and the OpenAPI schema are served under `ENV=dev` (exposed) and disappear under `ENV=prod` (fixed); with community sharing disabled the discovery sections and share buttons disappear. GET `/docs` and `/openapi.json` on the backend and public origin. Compare an isolated `ENV=dev` fixture with `ENV=prod`: Swagger and the OpenAPI schema must disappear. Inspect content, since a 200 response containing the application shell is not API documentation. With community sharing disabled, inspect the workspace discovery sections and community-share buttons; their disappearance does not demonstrate that local export or sharing is disabled. See [documentation registration](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/main.py) and [community UI scope](https://docs.openwebui.com/reference/env-configuration/). |

### API keys, ingestion, and resource limits

**REASONED:** These comparisons require a live deployment, disposable API keys, controlled web destinations, proxy logs, and an approved bounded provider allowance, unavailable here.

| Control | Concrete comparison and expected outcomes |
| --- | --- |
| API-key enablement and scope | **REASONED:** whole row; no live Open WebUI, ordinary-user API key or JWT in the authoring environment, per the guide's cited Open WebUI API keys and Open WebUI authentication helpers entries. Locally, the protected request block in GET mode for `https://chat.internal/api/models` and `https://chat.internal/api/v1/auths/` with a dummy key header file reached only a stub curl. The stub runs recorded in this row covered the protected request block in an earlier form, whose guard refusals exited with status 1; none was re-run on the current form, whose guard refusals exit with status 2. Expected: an existing key that still works after the global switch is disabled is the exposed outcome; disabled, the key is refused while a valid JWT works; with the step 7 allowlist `/api/models` is permitted and `/api/v1/auths/` refused for the key; with the API-key permission removed from every group the permitted request fails (fixed). With a selected ordinary user's working key, GET `/api/models`. Disable the global key switch and repeat: the existing key must be refused while a valid JWT still works. Re-enable keys with the step 7 allowlist: `/api/models` remains permitted, while GET `/api/v1/auths/` is refused for the key. Remove the user's API-key permission from every group and repeat the permitted request: it must now fail. Use real existing routes when testing descendants and methods; a nonexistent route's 404 proves no scope boundary. See [key permissions](https://docs.openwebui.com/features/authentication-access/api-keys/) and [endpoint enforcement](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/utils/auth.py). |
| Upload permission limitation and body limits | **REASONED:** whole row; no live Open WebUI, verified ordinary user or restricting proxy in the authoring environment, per the guide's cited Open WebUI file router entry. Locally, the protected request block in UPLOAD mode for `https://chat.internal/api/v1/files/` reached only a stub curl, which received the harmless file as `file=`. The stub runs recorded in this row covered the protected request block in an earlier form, whose guard refusals exited with status 1; none was re-run on the current form, whose guard refusals exit with status 2. Expected: with the UI feature permission false and no proxy route block the handler still accepts the upload (exposed); with the proxy restriction it is refused (fixed); where uploads are allowed, the smaller file works and the larger one is refused. Use `UPLOAD` with `/api/v1/files/` and a small harmless document as a verified ordinary user. With the UI feature permission false but no proxy route block, the direct handler can still accept it. With the intended proxy restriction, it must be refused. Where uploads are allowed, compare files just below and above the chosen size limit, including multipart overhead in the proxy limit. Confirm the smaller upload works. Test the configured file count separately; it does not establish an aggregate quota. See [upload enforcement](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/files.py). |
| URL ingestion and SSRF | **REASONED:** whole row; no live Open WebUI, controlled test pages, proxy or egress logs in the authoring environment, per the guide's cited Open WebUI retrieval router, Open WebUI hardening, Open WebUI configuration defaults and Open WebUI environment defaults entries. Locally, the protected request block in POST mode for each of the three routes with `?process=false`, and a body holding `url` that jq parsed, reached only a stub curl with the query string intact. The stub runs recorded in this row covered the protected request block in an earlier form, whose guard refusals exited with status 1; none was re-run on the current form, whose guard refusals exit with status 2. Expected: without proxy denial each route can fetch the page despite the disabled UI permission (exposed); with proxy denial each is refused before its handler with no destination contact, and fixed controls prevent forbidden contact while the allowed page succeeds (fixed). POST `/api/v1/retrieval/process/web?process=false` with a JSON body containing `url` set to your controlled test page. Compare an allowed public destination, a controlled private destination, a filter-denied destination, and a redirect to the controlled private destination. Inspect destination and egress logs. Fixed controls must prevent forbidden contact while the allowed page succeeds. Where URL ingestion is prohibited, directly POST to each of `/api/v1/retrieval/process/web?process=false`, `/api/v1/retrieval/process/youtube?process=false`, and `/api/v1/retrieval/process/url?process=false` using a verified ordinary user's JWT and the protected JSON body containing the controlled public page's `url`. On the private fixture without proxy denial, establish that each request can fetch the page despite the disabled UI permission. With proxy denial, each must be refused before reaching its handler, with no destination contact; confirm this in proxy and destination logs. A malformed request or failed fetch does not demonstrate prohibition. Never probe real metadata services. See [URL ingestion](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/retrieval.py) and [outbound fetch protections](https://docs.openwebui.com/getting-started/advanced-topics/hardening/). |
| Search, rate, and spend | **REASONED:** whole row; no live Open WebUI, controlled search provider, proxy rate limit or bounded provider allowance in the authoring environment, per the guide's cited Open WebUI hardening and Open WebUI configuration defaults entries. Locally, the protected request block in POST mode for `https://chat.internal/api/chat/completions` reached only a stub curl; no series was sent. The stub runs recorded in this row covered the protected request block in an earlier form, whose guard refusals exited with status 1; none was re-run on the current form, whose guard refusals exit with status 2. Expected: excess requests that still reach the provider are the exposed outcome; under-limit requests work and excess requests are refused by the configured limiting layer without further provider work (fixed); disabling web search stops calls to the controlled search provider. Compare a harmless search-enabled chat on the private fixture before and after disabling web search; check the controlled search provider for calls. Separately submit a bounded series of valid `/api/chat/completions` requests across the chosen proxy rate threshold and provider/gateway spend threshold. Under-limit controls must work; excess requests must be refused by the configured limiting layer without further provider work. The signin limiter is not evidence for either result. See [network-layer limits](https://docs.openwebui.com/getting-started/advanced-topics/hardening/), [nginx.md](nginx.md), and [litellm.md](litellm.md). |

### Verification scope

**REASONED:** whole Verify section, summarizing the units above; no container runtime, network access or live Open WebUI in the authoring environment, per the Sources entries cited at each comparison; the only local runs are the shell, guard, stub, jq and Python checks recorded at the start of this section and at the units above that record them, which observed no service response. The marking-review and historical authoring shell, guard and stub runs covered the three Verify bash blocks in an earlier form, whose guard refusals exited with status 1. The local checks for the current block 1 are recorded at its declaration. The original probes and the new controls are REASONED from the pinned source and linked vendor documentation. Configuration inspection alone does not demonstrate service behavior. Deployment checks must explicitly record the DELETE model comparison, individual proxy refusal for all three URL-ingestion routes, and exposed/fixed authentication and session `Set-Cookie` attributes.

| Check scope | Deployment comparison and prerequisites | Status |
| --- | --- | --- |
| Service comparisons | Demonstrate every REASONED comparison above on a recorded Open WebUI release and image digest, with disposable data, a second-host IPv4/IPv6 ingress fixture, controlled users/groups, OAuth and trusted-header fixtures, shared Redis and multiple workers, reviewed canary plugins, an Ollama test backend, controlled web destinations, and bounded provider credentials. Include (1 of 2): first-admin signup with an empty database and signup disabled; bootstrap with the login form disabled; signup auto-disable and persistence; password-auth ordering; forged-header rejection; OAuth signup/domain boundaries; signing-key persistence across recreation and replicas; expiry and signout revocation; additive permissions. The items to include (2 of 2): plugin and code-execution separation; model access and administrative operations; destination controls; admin chat/export refusal; documentation and community UI scope; API-key disablement and endpoint matching; direct ingestion despite UI permissions; file limits, SSRF and redirects; and proxy/provider rate and spend enforcement. Record commands, response content, positive controls, versions, propagation timing, costs, and cleanup. | **REASONED:** every comparison listed in this row; none ran, because the authoring environment has no container runtime, network access or live Open WebUI and none of the fixtures listed, per the Sources entries cited at each comparison above. The only checks that ran were the local shell, guard, stub, jq and Python checks recorded at the start of this section and at the units above that record them, and each comparison above states its expected exposed and fixed outcomes. The marking-review and historical authoring shell, guard and stub runs recorded there covered the three Verify bash blocks in an earlier form, whose guard refusals exited with status 1. The local checks for the current block 1 are recorded at its declaration. REASONED from the pinned source and linked vendor documentation; service behavior is not demonstrated. |

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- [Open WebUI v0.13.5 token encryption keys default to WEBUI_SECRET_KEY (checked December 2026)](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/env.py#L892-L894).
- [Open WebUI v0.13.5 MFA key and startup check (checked December 2026)](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/utils/mfa.py#L400-L420).
- Open WebUI environment configuration reference (rolling documentation, checked September 2026): https://docs.openwebui.com/reference/env-configuration/
- Open WebUI FAQ (the first account created becomes the administrator): https://docs.openwebui.com/faq/
- Open WebUI repository (the Docker Quick Start `-v open-webui:/app/backend/data` data volume): https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/README.md
- Docker port publishing (localhost publishing; releases older than 28.0.0 let a same-L2 host reach a localhost-published port): https://docs.docker.com/engine/network/port-publishing/
- [Open WebUI pinned release version](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/package.json).
- [Open WebUI configuration defaults: signup, permissions, OAuth, code execution, API keys, connections, retrieval limits, and web-fetch filters](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/config.py).
- [Open WebUI environment defaults: authentication, signing-key requirement, trusted headers, plugins, model bypass, admin chat access, redirects, and ENV](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/env.py).
- [Open WebUI launcher: persistent key-file generation and loading](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/start.sh).
- [Open WebUI Dockerfile: backend working directory and production environment](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/Dockerfile).
- [Open WebUI auth routes: first-admin signup, auto-disable, password-auth ordering, trusted-header provisioning, signin limiter, and API-key creation](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/auths.py).
- [Open WebUI authentication helpers: HS256 signing, Redis revocation, API-key enforcement, path matching, and verified-user roles](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/utils/auth.py).
- [Open WebUI application initialization: environment-based admin creation, API documentation, OAuth routes, and tool and terminal server startup not gated by ENABLE_PLUGINS](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/main.py).
- [Open WebUI Ollama router: model access and administrator-only management operations](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/ollama.py).
- [Open WebUI chat router: administrative chat access and export checks](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/chats.py).
- [Open WebUI file router: verified-user upload dependency and size enforcement](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/files.py).
- [Open WebUI retrieval router: web and URL ingestion handlers](https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/retrieval.py).
- [Open WebUI model form at the pin: access_grants field and ignored extra fields](https://github.com/open-webui/open-webui/blob/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/models/models.py#L175-L184).
- [Open WebUI v0.13.5 environment switches: ENABLE_PLUGINS=false forces ENABLE_TOOLS, ENABLE_FUNCTIONS and ENABLE_TOOL_SERVERS off (checked November 2026)](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/env.py#L1183-L1187).
- [Open WebUI v0.13.5 changelog, v0.12.0 entry: ENABLE_PLUGINS as master switch over Tools, Functions, OpenAPI, MCP and Open Terminal servers and personal direct connections, with a restart for all four switches (checked November 2026)](https://github.com/open-webui/open-webui/blob/v0.13.5/CHANGELOG.md#L1266).
- [Open WebUI v0.13.5 changelog, v0.12.0 entry: separate ENABLE_TOOLS, ENABLE_FUNCTIONS and ENABLE_TOOL_SERVERS switches, so in-process plugins can be off while OpenAPI, MCP and Open Terminal servers keep working (checked November 2026)](https://github.com/open-webui/open-webui/blob/v0.13.5/CHANGELOG.md#L953).
- [Open WebUI v0.13.5 tool helpers: OpenAPI tool-server loading and listing return nothing when ENABLE_TOOL_SERVERS is off (checked December 2026)](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/utils/tools.py#L1378-L1401).
- [Open WebUI v0.13.5 tool helpers: MCP server resolution is skipped when ENABLE_TOOL_SERVERS is off (checked December 2026)](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/utils/tools.py#L206-L218).
- [Open WebUI v0.13.5 tool helpers: terminal server (machine) tools return nothing when ENABLE_TOOL_SERVERS is off (checked December 2026)](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/utils/tools.py#L1596-L1610).
- [Open WebUI v0.13.5 built-in tool list: only the create_tool built-in checks ENABLE_TOOLS (checked December 2026)](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/utils/tools.py#L669-L1036).
- [Open WebUI v0.13.5 changelog, v0.13.4 entry: Tether replaces Direct Connections, and its tool servers and terminals need ENABLE_TOOL_SERVERS (checked December 2026)](https://github.com/open-webui/open-webui/blob/v0.13.5/CHANGELOG.md#L158).
- [Open WebUI v0.13.5 Tool create handler: module loading with no switch check of its own (checked December 2026)](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/routers/tools.py#L546-L590).
- [Open WebUI v0.13.5 Tool update handler: module loading with no switch check of its own (checked December 2026)](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/routers/tools.py#L717-L725).
- [Open WebUI v0.13.5 Function sync handler: module loading with no switch check of its own (checked December 2026)](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/routers/functions.py#L157-L172).
- [Open WebUI v0.13.5 Function create handler: module loading with no switch check of its own (checked December 2026)](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/routers/functions.py#L197-L218).
- [Open WebUI v0.13.5 Function update handler: module loading with no switch check of its own (checked December 2026)](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/routers/functions.py#L365-L381).
- [Open WebUI v0.13.5 Tool user-valves schema endpoint: stored module obtained through the cache helper for Tool read grants, with no switch check of its own (checked December 2026)](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/routers/tools.py#L1067-L1097).
- [Open WebUI v0.13.5 Function user-valves schema endpoint: stored module obtained through the cache helper for any verified user when the Function is active, with no switch check of its own (checked December 2026)](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/routers/functions.py#L571-L583).
- [Open WebUI changelog at v0.13.5: the 0.12.0 entry adding two-factor sign-in (checked November 2026)](https://github.com/open-webui/open-webui/blob/v0.13.5/CHANGELOG.md#L920-L926).
- [Open WebUI v0.13.5 authentication helpers: the token signing secret is WEBUI_SECRET_KEY (checked December 2026)](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/utils/auth.py#L47).
- [Open WebUI v0.13.5 authentication helpers: login tokens are signed and verified with that one secret, and a token that fails verification decodes to nothing (checked December 2026)](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/utils/auth.py#L235-L244).
- [Open WebUI /api/config at commit 926f826, whose changelog opens with v0.13.5: onboarding for an anonymous caller when no user exists, and features.auth from WEBUI_AUTH (checked December 2026)](https://github.com/open-webui/open-webui/blob/926f826eaef6179c092a936eede6c7363e425975/backend/open_webui/main.py#L2384-L2522).
- [Open WebUI hardening: registration lifecycle, execution controls, network limits, and outbound protections (rolling documentation, checked September 2026)](https://docs.openwebui.com/getting-started/advanced-topics/hardening/).
- [Open WebUI SSO: OAuth/OIDC, trusted headers, and OAuth persistence (rolling documentation, checked September 2026)](https://docs.openwebui.com/features/authentication-access/auth/sso/).
- [Open WebUI v0.13.5 plugin loader: `exec` of tool and function code (checked December 2026)](https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/utils/plugin.py#L208-L300).
- [Open WebUI plugins: they run inside the server process with full access (rolling documentation, checked December 2026)](https://docs.openwebui.com/reference/plugins/).
- [Open WebUI groups: additive permissions and private resource grants (rolling documentation, checked September 2026)](https://docs.openwebui.com/features/authentication-access/rbac/groups/).
- [Open WebUI permissions: workspace and sharing controls (rolling documentation, checked September 2026)](https://docs.openwebui.com/features/authentication-access/rbac/permissions/).
- [Open WebUI database schema: normalized access grants (rolling documentation, checked September 2026)](https://docs.openwebui.com/reference/database-schema/).
- [Open WebUI API keys: global enablement, group permissions, and inherited authority (rolling documentation, checked September 2026)](https://docs.openwebui.com/features/authentication-access/api-keys/).
- [Open WebUI v0.13.5 changelog, v0.13.4 entry: Direct Connections and ENABLE_DIRECT_CONNECTIONS removed (checked December 2026)](https://github.com/open-webui/open-webui/blob/v0.13.5/CHANGELOG.md#L297).
- [Open WebUI v0.13.3 browser code for direct connections, the release before the removal, read beside v0.13.5 (checked December 2026)](https://github.com/open-webui/open-webui/blob/v0.13.3/src/routes/%2Blayout.svelte#L708-L735).
- [Open WebUI OpenAI-compatible connections: administrative provider configuration (rolling documentation, checked September 2026)](https://docs.openwebui.com/getting-started/quick-start/connect-a-provider/starting-with-openai-compatible/).
- [Open WebUI API endpoints: model discovery, chat requests, ingestion, and development documentation (rolling documentation, checked December 2026)](https://docs.openwebui.com/reference/api/).
- Open WebUI, resetting a forgotten admin password: https://docs.openwebui.com/troubleshooting/sign-in/#reset-the-admin-password


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- webui: Open WebUI (0a7c15832fb30b1903753e83f81dc7d27e5b0944)
- webui-docs: Open WebUI documentation (rolling) (unknown)
- docker: Docker Engine localhost boundary (28.0.0)
- webui-switches: Open WebUI post-basis release sources (v0.13.5)
- webui-config: Open WebUI public config source (926f826eaef6179c092a936eede6c7363e425975)

Claims (full source mapping in the JSON block below):

- signup (REASONED; webui): ENABLE_SIGNUP defaults true. Guide advice: disable ordinary registration after accounts exist.
- persistence (REASONED; webui, webui-docs): ConfigVar database values override environment after first launch unless ENABLE_PERSISTENT_CONFIG=false; default is true.
- roles (REASONED; webui): DEFAULT_USER_ROLE defaults pending; user auto-approves and admin grants administrative privileges to later registrations.
- first-admin (REASONED; webui): First account is admin regardless of DEFAULT_USER_ROLE; bootstrap privately or preset admin email/password.
- signup-auto-disable (REASONED; webui, webui-docs): First normal registration and successful environment admin creation disable signup under normal persisted configuration.
- bootstrap-exception (REASONED; webui): Empty-database signup bypasses ENABLE_SIGNUP with ENABLE_LOGIN_FORM=true, its default; disabled-form bootstrap needs ENABLE_INITIAL_ADMIN_SIGNUP=true, default false.
- password-auth (REASONED; webui): ENABLE_PASSWORD_AUTH=false blocks password and trusted-header signin because its check runs first. Guide advice: use for OAuth/OIDC-only login.
- sso-mfa (REASONED; webui, webui-docs, webui-switches): Enforcing OAuth/OIDC MFA at the identity provider is this guide's advice for its pin, whose config files define no MFA setting; built-in two-factor sign-in (ENABLE_MFA) arrived in v0.12.0, after the pin, and current documentation describes it. Ordinary signup refusal does not close alternative provisioning.
- publication (REASONED; webui, docker): Publish host 127.0.0.1:3000 to container 8080 with Engine 28.0+; inspect NAT and external reachability as well as ss.
- data-volume (REASONED; webui): Retain /app/backend/data for accounts/config, as the Open WebUI README advises; lost data reopens first-admin bootstrap. Guide advice: keep ingress closed until claimed.
- transport (REASONED; webui-docs): Open WebUI has no native TLS; use a TLS fronting layer, as the Open WebUI hardening guide advises. Guide advice: keep authentication enabled behind public access paths.
- session-cookie (REASONED; webui): Set WEBUI_SESSION_COOKIE_SECURE=true before HTTPS publication; default is false.
- auth-cookie (REASONED; webui): WEBUI_AUTH_COOKIE_SECURE inherits the session setting unless overridden; set it true explicitly, since TLS termination alone does not set Secure.
- cookie-test (REASONED; webui): Issued token and owui-session cookies need Secure/HttpOnly and intended SameSite, lax by default; no issued cookie is inconclusive.
- auth (REASONED; webui): WEBUI_AUTH defaults true; do not disable it to bypass empty signing-key startup refusal.
- jwt-lifetime (REASONED; webui): JWT_EXPIRES_IN defaults 4w; 24h is an example finite lifetime.
- signing-key (REASONED; webui): Inject the same persistent WEBUI_SECRET_KEY into every replica; HS256 signing-key disclosure permits existing-user impersonation.
- key-file (REASONED; webui): Launcher generates .webui_secret_key only when absent; default /app/backend location is outside the data volume and can be lost on replacement.
- revocation (REASONED; webui): Without Redis signout does not revoke a copied JWT before expiry; shared revocation needs Redis across workers.
- rotation (REASONED; webui, webui-docs, webui-switches): WEBUI_JWT_SECRET_KEY is deprecated; at the pin the signing key is the default for both OAuth encryption keys. At v0.13.5 it signs and verifies login tokens, so a change fails earlier tokens; the pin is unchecked for that.
- key-persistence-test (REASONED; webui, webui-switches): Unexpired JWT should survive recreation with retained key/data and work across replicas; at v0.13.5 a changed key rejects it, unchecked at the pin.
- oauth-signup (REASONED; webui, webui-docs): ENABLE_OAUTH_SIGNUP defaults false and independently controls OAuth provisioning. Guide advice: test new and already-linked identities.
- oauth-domains (REASONED; webui, webui-docs): OAUTH_ALLOWED_DOMAINS defaults *. Guide advice: set approved domains and test excluded-domain refusal.
- oauth-merge (REASONED; webui, webui-docs): OAUTH_MERGE_ACCOUNTS_BY_EMAIL defaults false; retain it absent verified-email guarantees.
- oauth-roles (REASONED; webui, webui-docs): ENABLE_OAUTH_ROLE_MANAGEMENT defaults false. Guide advice: enable only after reviewing role claims.
- oauth-persistence (REASONED; webui-docs): ENABLE_OAUTH_PERSISTENT_CONFIG defaults false with environment authority/read-only admin UI; enabling persistence permits stored precedence.
- trusted-headers (REASONED; webui, webui-docs): Leave identity headers unset unless a sole trusted proxy strips client values and supplies authenticated identity; forged headers can impersonate/provision users.
- plugins (REASONED; webui, webui-docs, webui-switches): ENABLE_PLUGINS defaults true; uploaded Tools/Functions execute server-side Python, including top-level code at load.
- plugin-scope (REASONED; webui-docs, webui, webui-switches): At the pinned commit, disabling plugins blocks loading/execution, not every management endpoint, built-in tool, MCP/OpenAPI connection or terminal; from v0.12.0 it also turns off direct connections, and at v0.13.5 it forces ENABLE_TOOLS, ENABLE_FUNCTIONS and ENABLE_TOOL_SERVERS off, ending tool servers, MCP and terminals, not built-ins beyond create_tool; code-saving handlers lack own checks.
- tool-server-split (REASONED; webui-switches): Guide advice: on v0.12.0 or later, set ENABLE_TOOLS=false and ENABLE_FUNCTIONS=false with ENABLE_PLUGINS at its default, then restart, to keep OpenAPI/MCP/Open Terminal servers without uploaded Python.
- tools-access (REASONED; webui, webui-docs): USER_PERMISSIONS_WORKSPACE_TOOLS_ACCESS defaults false; ordinary Tool creation depends on workspace.tools, Function creation is administrative.
- tools-import (REASONED; webui, webui-docs): USER_PERMISSIONS_WORKSPACE_TOOLS_IMPORT defaults false. Guide advice: remove unintended import grants from every group.
- code-execution (REASONED; webui, webui-docs): ENABLE_CODE_EXECUTION defaults true with pyodide engine. Guide advice: disable unused legacy execution independently of server plugins.
- code-interpreter (REASONED; webui, webui-docs): ENABLE_CODE_INTERPRETER defaults true with pyodide engine. Guide advice: test its own request path separately.
- groups (REASONED; webui-docs): Group permissions add grants; a false default or another false membership cannot cancel a true grant.
- model-bypass (REASONED; webui): BYPASS_MODEL_ACCESS_CONTROL defaults false. Guide advice: keep bypass disabled.
- model-workspace (REASONED; webui, webui-docs): USER_PERMISSIONS_WORKSPACE_MODELS_ACCESS defaults false and controls creation/editing, not invocation of existing models.
- model-grants (REASONED; webui, webui-docs): Private models need user/group grants; the pinned model form takes access_grants and drops unknown top-level fields such as access_control, while startup migrates stored legacy access_control in tool-server and arena-model settings; permitted completion is the positive control for excluded-user refusal.
- ollama-admin (REASONED; webui): Pull/create/copy/delete require admin role, not ENABLE_MODEL_* switches; test ordinary-user refusal, including DELETE /ollama/api/delete, against valid admin controls.
- connections (REASONED; webui, webui-docs): Guide advice: pin every backend. Initial OpenAI destination is https://api.openai.com/v1, and connection URLs do not enforce network egress.
- direct-connections (REASONED; webui, webui-switches): Before v0.13.4, ENABLE_DIRECT_CONNECTIONS defaults false and enabling it sends browser-to-provider inference, not server-side SSRF protection; v0.13.4 removes it.
- admin-chat (REASONED; webui): ENABLE_ADMIN_CHAT_ACCESS defaults true; disable/restart and test admin list-user refusal while owner access works.
- admin-export (REASONED; webui): ENABLE_ADMIN_EXPORT defaults true; disable separately and test /api/v1/chats/all/db refusal; operator/database access remains possible.
- community (REASONED; webui, webui-docs): ENABLE_COMMUNITY_SHARING defaults true; false removes community UI, not all local sharing/export.
- docs (REASONED; webui): ENV defaults dev in backend and prod in official image; prod removes docs/schema registration, not APIs. Guide advice: inspect content rather than HTTP 200 alone.
- api-keys (REASONED; webui, webui-docs): ENABLE_API_KEYS defaults false; disabling rejects existing keys without deleting them or disabling JWTs.
- key-permission (REASONED; webui, webui-docs): API-key permission defaults false; ordinary users need it and global enablement, admins need the global switch; keys inherit owner authority.
- key-routes (REASONED; webui, webui-docs): Endpoint restrictions default false; allowed exact paths also admit slash descendants and do not constrain methods or vary per key.
- local-fetch (REASONED; webui, webui-docs): ENABLE_LOCAL_WEB_FETCH defaults false; ENABLE_RAG_LOCAL_WEB_FETCH is its deprecated alias.
- redirects (REASONED; webui, webui-docs): AIOHTTP_CLIENT_ALLOW_REDIRECTS defaults false. The Open WebUI hardening guide advises keeping that default unless there is a specific need and other SSRF protections are in place. Guide advice: keep redirects disabled and enforce independent egress.
- fetch-filter (REASONED; webui, webui-docs): WEB_FETCH_FILTER_LIST uses comma-separated allow entries and ! deny entries extending the built-in blocklist.
- web-search (REASONED; webui, webui-docs): ENABLE_WEB_SEARCH defaults false; disabling should stop controlled search-provider calls.
- file-size (REASONED; webui): RAG_FILE_MAX_SIZE defaults unset; 10 MB is an example and handler checks after storage upload, so proxy body limits are also needed.
- file-count (REASONED; webui, webui-docs): RAG_FILE_MAX_COUNT defaults unset; five is an example count, not aggregate storage/request quota.
- file-permission (REASONED; webui): Chat file-upload permission defaults true; false alone does not block verified-user POST /api/v1/files/, requiring proxy denial when prohibited.
- web-permission (REASONED; webui): Chat web-upload permission defaults true; false alone does not block web/youtube/url handlers. Guide advice: test each proxy denial with a working fixture.
- search-permission (REASONED; webui, webui-docs): USER_PERMISSIONS_FEATURES_WEB_SEARCH defaults true. Guide advice: audit every group grant alongside global search disablement.
- signin-rate (REASONED; webui): Password signin is limited to 15 attempts per 180 seconds per email; this is not an inference quota.
- inference-limits (REASONED; webui-docs): Apply proxy rate/concurrency and provider/gateway spend limits; under-limit requests work while excess work is refused without provider calls.
- verify-signup (REASONED; webui, webui-config): After bootstrap require disabled feature flag, absent signup option and actual registration refusal; enabled signup should yield pending, not access. Block 1 also exits 1 when /api/config reports top-level onboarding true or features.auth false (at commit 926f826).
- verify-network (REASONED; docker): Actual host port 3000 must not answer from a second LAN/VPC host while trusted HTTPS works; DNS/local errors do not prove isolation.
- verify-ssrf (REASONED; webui, webui-docs): Guide advice: compare allowed public, controlled private, filter-denied and redirected destinations using contact/egress logs. Failed fetch alone proves no boundary.
- recorded-version (REASONED; webui, webui-docs): Pinned package identifies v0.11.3; the environment reference describes coverage through v0.11.1; introduction versions remain unverified.
- secret-key-change (REASONED; webui-switches): At v0.13.5 the token encryption keys default to WEBUI_SECRET_KEY, and with MFA on and no MFA_ENCRYPTION_KEY, startup fails on secrets it cannot decrypt.

````json
{
  "schema": 1,
  "checked": "2026-09-27",
  "documentation_checked": "2026-09",
  "body_sha256": "4d7c201193ad97f62070bb9add47d414808cb14fc362aa7b46703f67e0c28030",
  "components": {
    "webui": {
      "name": "Open WebUI",
      "basis": "0a7c15832fb30b1903753e83f81dc7d27e5b0944",
      "sources": {
        "s94d055784840": "https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/config.py",
        "s9d6f5fb157de": "https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/auths.py",
        "s8952330d0246": "https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/main.py",
        "s241050fbe377": "https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/README.md",
        "s7d025cba5af9": "https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/env.py",
        "seb3e13955745": "https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/utils/auth.py",
        "s4fed797e27ab": "https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/start.sh",
        "s0a3440b8f305": "https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/Dockerfile",
        "s0b1139eccad8": "https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/ollama.py",
        "s416fdb7c65df": "https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/chats.py",
        "s377a6a5e9f43": "https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/files.py",
        "sbd0096118f9c": "https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/routers/retrieval.py",
        "s26981e2dc6de": "https://raw.githubusercontent.com/open-webui/open-webui/0a7c15832fb30b1903753e83f81dc7d27e5b0944/package.json",
        "s3ef77f53526c": "https://github.com/open-webui/open-webui/blob/0a7c15832fb30b1903753e83f81dc7d27e5b0944/backend/open_webui/models/models.py#L175-L184"
      }
    },
    "webui-docs": {
      "name": "Open WebUI documentation (rolling)",
      "basis": "unknown",
      "sources": {
        "sb5ac55b056ab": "https://docs.openwebui.com/reference/env-configuration/",
        "s4618b483c060": "https://docs.openwebui.com/getting-started/advanced-topics/hardening/",
        "sddffd30a3b0f": "https://docs.openwebui.com/features/authentication-access/auth/sso/",
        "seec6b2b9c299": "https://docs.openwebui.com/features/authentication-access/rbac/groups/",
        "sab6706f74917": "https://docs.openwebui.com/features/authentication-access/rbac/permissions/",
        "s724ec4249003": "https://docs.openwebui.com/reference/database-schema/",
        "sf11ac1428acb": "https://docs.openwebui.com/getting-started/quick-start/connect-a-provider/starting-with-openai-compatible/",
        "sb28825887b54": "https://docs.openwebui.com/features/authentication-access/api-keys/",
        "sba64250c21c0": "https://docs.openwebui.com/reference/plugins/",
        "sf8861858f158": "https://docs.openwebui.com/reference/api/"
      }
    },
    "docker": {
      "name": "Docker Engine localhost boundary",
      "basis": "28.0.0",
      "sources": {
        "s1e53417c513d": "https://docs.docker.com/engine/network/port-publishing/"
      }
    },
    "webui-switches": {
      "name": "Open WebUI post-basis release sources",
      "basis": "v0.13.5",
      "sources": {
        "s02458c02ddaa": "https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/env.py#L1183-L1187",
        "s3506273f673a": "https://github.com/open-webui/open-webui/blob/v0.13.5/CHANGELOG.md#L1266",
        "se947a42f95e2": "https://github.com/open-webui/open-webui/blob/v0.13.5/CHANGELOG.md#L953",
        "s98f8d8188b8c": "https://github.com/open-webui/open-webui/blob/v0.13.5/CHANGELOG.md#L920-L926",
        "s68daea04eead": "https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/utils/auth.py#L47",
        "s05dbaee99fc3": "https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/utils/auth.py#L235-L244",
        "s2ab1a8f7ff2f": "https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/utils/tools.py#L1378-L1401",
        "s5d304fae475b": "https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/utils/tools.py#L206-L218",
        "s86c5202b0a18": "https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/utils/tools.py#L1596-L1610",
        "s2018e413844c": "https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/utils/tools.py#L669-L1036",
        "se58ca8e8d8ca": "https://github.com/open-webui/open-webui/blob/v0.13.5/CHANGELOG.md#L158",
        "s3c2eb5adf62d": "https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/routers/tools.py#L546-L590",
        "s8f9a08132507": "https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/routers/tools.py#L717-L725",
        "s27f7af0f972e": "https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/routers/functions.py#L157-L172",
        "sc2dc11c3667d": "https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/routers/functions.py#L197-L218",
        "s71957374ec50": "https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/routers/functions.py#L365-L381",
        "sd25a4e05b323": "https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/routers/tools.py#L1067-L1097",
        "s3e930cc103ed": "https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/routers/functions.py#L571-L583",
        "sc972dc185a8d": "https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/utils/plugin.py#L208-L300",
        "sa906e8b50aee": "https://github.com/open-webui/open-webui/blob/v0.13.5/CHANGELOG.md#L297",
        "sf0f6ccb519e4": "https://github.com/open-webui/open-webui/blob/v0.13.3/src/routes/%2Blayout.svelte#L708-L735",
        "sf12fd3080d14": "https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/env.py#L892-L894",
        "scae93a19baac": "https://github.com/open-webui/open-webui/blob/v0.13.5/backend/open_webui/utils/mfa.py#L400-L420"
      }
    },
    "webui-config": {
      "name": "Open WebUI public config source",
      "basis": "926f826eaef6179c092a936eede6c7363e425975",
      "sources": {
        "s8a9429003617": "https://github.com/open-webui/open-webui/blob/926f826eaef6179c092a936eede6c7363e425975/backend/open_webui/main.py#L2384-L2522"
      }
    }
  },
  "claims": {
    "signup": {"text": "ENABLE_SIGNUP defaults true. Guide advice: disable ordinary registration after accounts exist.", "components": ["webui"], "sources": ["webui:s94d055784840", "webui:s9d6f5fb157de"], "status": "REASONED", "verify": [1]},
    "persistence": {"text": "ConfigVar database values override environment after first launch unless ENABLE_PERSISTENT_CONFIG=false; default is true.", "components": ["webui", "webui-docs"], "sources": ["webui-docs:sb5ac55b056ab", "webui:s94d055784840"], "status": "REASONED"},
    "roles": {"text": "DEFAULT_USER_ROLE defaults pending; user auto-approves and admin grants administrative privileges to later registrations.", "components": ["webui"], "sources": ["webui:s94d055784840", "webui:s9d6f5fb157de"], "status": "REASONED"},
    "first-admin": {"text": "First account is admin regardless of DEFAULT_USER_ROLE; bootstrap privately or preset admin email/password.", "components": ["webui"], "sources": ["webui:s9d6f5fb157de", "webui:s8952330d0246"], "status": "REASONED"},
    "signup-auto-disable": {"text": "First normal registration and successful environment admin creation disable signup under normal persisted configuration.", "components": ["webui", "webui-docs"], "sources": ["webui:s9d6f5fb157de", "webui:s8952330d0246", "webui-docs:s4618b483c060"], "status": "REASONED"},
    "bootstrap-exception": {"text": "Empty-database signup bypasses ENABLE_SIGNUP with ENABLE_LOGIN_FORM=true, its default; disabled-form bootstrap needs ENABLE_INITIAL_ADMIN_SIGNUP=true, default false.", "components": ["webui"], "sources": ["webui:s9d6f5fb157de", "webui:s94d055784840"], "status": "REASONED", "verify": [3]},
    "password-auth": {"text": "ENABLE_PASSWORD_AUTH=false blocks password and trusted-header signin because its check runs first. Guide advice: use for OAuth/OIDC-only login.", "components": ["webui"], "sources": ["webui:s9d6f5fb157de"], "status": "REASONED", "verify": [3]},
    "sso-mfa": {"text": "Enforcing OAuth/OIDC MFA at the identity provider is this guide's advice for its pin, whose config files define no MFA setting; built-in two-factor sign-in (ENABLE_MFA) arrived in v0.12.0, after the pin, and current documentation describes it. Ordinary signup refusal does not close alternative provisioning.", "components": ["webui", "webui-docs", "webui-switches"], "sources": ["webui:s94d055784840", "webui:s7d025cba5af9", "webui-docs:sddffd30a3b0f", "webui-switches:s98f8d8188b8c"], "status": "REASONED"},
    "publication": {"text": "Publish host 127.0.0.1:3000 to container 8080 with Engine 28.0+; inspect NAT and external reachability as well as ss.", "components": ["webui", "docker"], "sources": ["webui:s241050fbe377", "docker:s1e53417c513d"], "status": "REASONED", "verify": [1, 2]},
    "data-volume": {"text": "Retain /app/backend/data for accounts/config, as the Open WebUI README advises; lost data reopens first-admin bootstrap. Guide advice: keep ingress closed until claimed.", "components": ["webui"], "sources": ["webui:s241050fbe377", "webui:s9d6f5fb157de"], "status": "REASONED"},
    "transport": {"text": "Open WebUI has no native TLS; use a TLS fronting layer, as the Open WebUI hardening guide advises. Guide advice: keep authentication enabled behind public access paths.", "components": ["webui-docs"], "sources": ["webui-docs:sb5ac55b056ab", "webui-docs:s4618b483c060"], "status": "REASONED"},
    "session-cookie": {"text": "Set WEBUI_SESSION_COOKIE_SECURE=true before HTTPS publication; default is false.", "components": ["webui"], "sources": ["webui:s7d025cba5af9"], "status": "REASONED", "verify": [3]},
    "auth-cookie": {"text": "WEBUI_AUTH_COOKIE_SECURE inherits the session setting unless overridden; set it true explicitly, since TLS termination alone does not set Secure.", "components": ["webui"], "sources": ["webui:s7d025cba5af9", "webui:s9d6f5fb157de"], "status": "REASONED", "verify": [3]},
    "cookie-test": {"text": "Issued token and owui-session cookies need Secure/HttpOnly and intended SameSite, lax by default; no issued cookie is inconclusive.", "components": ["webui"], "sources": ["webui:s7d025cba5af9", "webui:s9d6f5fb157de", "webui:s8952330d0246"], "status": "REASONED", "verify": [3]},
    "auth": {"text": "WEBUI_AUTH defaults true; do not disable it to bypass empty signing-key startup refusal.", "components": ["webui"], "sources": ["webui:s7d025cba5af9"], "status": "REASONED"},
    "jwt-lifetime": {"text": "JWT_EXPIRES_IN defaults 4w; 24h is an example finite lifetime.", "components": ["webui"], "sources": ["webui:s94d055784840"], "status": "REASONED"},
    "signing-key": {"text": "Inject the same persistent WEBUI_SECRET_KEY into every replica; HS256 signing-key disclosure permits existing-user impersonation.", "components": ["webui"], "sources": ["webui:s7d025cba5af9", "webui:seb3e13955745"], "status": "REASONED"},
    "key-file": {"text": "Launcher generates .webui_secret_key only when absent; default /app/backend location is outside the data volume and can be lost on replacement.", "components": ["webui"], "sources": ["webui:s4fed797e27ab", "webui:s0a3440b8f305"], "status": "REASONED"},
    "revocation": {"text": "Without Redis signout does not revoke a copied JWT before expiry; shared revocation needs Redis across workers.", "components": ["webui"], "sources": ["webui:seb3e13955745"], "status": "REASONED", "verify": [3]},
    "rotation": {"text": "WEBUI_JWT_SECRET_KEY is deprecated; at the pin the signing key is the default for both OAuth encryption keys. At v0.13.5 it signs and verifies login tokens, so a change fails earlier tokens; the pin is unchecked for that.", "components": ["webui", "webui-docs", "webui-switches"], "sources": ["webui:s7d025cba5af9", "webui-docs:sb5ac55b056ab", "webui-docs:sddffd30a3b0f", "webui-switches:s68daea04eead", "webui-switches:s05dbaee99fc3"], "status": "REASONED"},
    "key-persistence-test": {"text": "Unexpired JWT should survive recreation with retained key/data and work across replicas; at v0.13.5 a changed key rejects it, unchecked at the pin.", "components": ["webui", "webui-switches"], "sources": ["webui:seb3e13955745", "webui:s4fed797e27ab", "webui-switches:s68daea04eead", "webui-switches:s05dbaee99fc3"], "status": "REASONED", "verify": [3]},
    "oauth-signup": {"text": "ENABLE_OAUTH_SIGNUP defaults false and independently controls OAuth provisioning. Guide advice: test new and already-linked identities.", "components": ["webui", "webui-docs"], "sources": ["webui:s94d055784840", "webui-docs:sddffd30a3b0f"], "status": "REASONED", "verify": [3]},
    "oauth-domains": {"text": "OAUTH_ALLOWED_DOMAINS defaults *. Guide advice: set approved domains and test excluded-domain refusal.", "components": ["webui", "webui-docs"], "sources": ["webui:s94d055784840", "webui-docs:sddffd30a3b0f"], "status": "REASONED", "verify": [3]},
    "oauth-merge": {"text": "OAUTH_MERGE_ACCOUNTS_BY_EMAIL defaults false; retain it absent verified-email guarantees.", "components": ["webui", "webui-docs"], "sources": ["webui:s94d055784840", "webui-docs:sddffd30a3b0f"], "status": "REASONED"},
    "oauth-roles": {"text": "ENABLE_OAUTH_ROLE_MANAGEMENT defaults false. Guide advice: enable only after reviewing role claims.", "components": ["webui", "webui-docs"], "sources": ["webui:s94d055784840", "webui-docs:sddffd30a3b0f"], "status": "REASONED"},
    "oauth-persistence": {"text": "ENABLE_OAUTH_PERSISTENT_CONFIG defaults false with environment authority/read-only admin UI; enabling persistence permits stored precedence.", "components": ["webui-docs"], "sources": ["webui-docs:sddffd30a3b0f"], "status": "REASONED"},
    "trusted-headers": {"text": "Leave identity headers unset unless a sole trusted proxy strips client values and supplies authenticated identity; forged headers can impersonate/provision users.", "components": ["webui", "webui-docs"], "sources": ["webui:s7d025cba5af9", "webui:s9d6f5fb157de", "webui-docs:sddffd30a3b0f"], "status": "REASONED", "verify": [3]},
    "plugins": {"text": "ENABLE_PLUGINS defaults true; uploaded Tools/Functions execute server-side Python, including top-level code at load.", "components": ["webui", "webui-docs", "webui-switches"], "sources": ["webui:s7d025cba5af9", "webui-docs:sba64250c21c0", "webui-switches:sc972dc185a8d"], "status": "REASONED"},
    "plugin-scope": {"text": "At the pinned commit, disabling plugins blocks loading/execution, not every management endpoint, built-in tool, MCP/OpenAPI connection or terminal; from v0.12.0 it also turns off direct connections, and at v0.13.5 it forces ENABLE_TOOLS, ENABLE_FUNCTIONS and ENABLE_TOOL_SERVERS off, ending tool servers, MCP and terminals, not built-ins beyond create_tool; code-saving handlers lack own checks.", "components": ["webui-docs", "webui", "webui-switches"], "sources": ["webui-docs:sb5ac55b056ab", "webui-docs:sba64250c21c0", "webui:s7d025cba5af9", "webui:s8952330d0246", "webui-switches:s02458c02ddaa", "webui-switches:s3506273f673a", "webui-switches:s2ab1a8f7ff2f", "webui-switches:s5d304fae475b", "webui-switches:s86c5202b0a18", "webui-switches:s2018e413844c", "webui-switches:se58ca8e8d8ca", "webui-switches:s3c2eb5adf62d", "webui-switches:s8f9a08132507", "webui-switches:s27f7af0f972e", "webui-switches:sc2dc11c3667d", "webui-switches:s71957374ec50"], "status": "REASONED", "verify": [3]},
    "tool-server-split": {"text": "Guide advice: on v0.12.0 or later, set ENABLE_TOOLS=false and ENABLE_FUNCTIONS=false with ENABLE_PLUGINS at its default, then restart, to keep OpenAPI/MCP/Open Terminal servers without uploaded Python.", "components": ["webui-switches"], "sources": ["webui-switches:s02458c02ddaa", "webui-switches:se947a42f95e2", "webui-switches:s3506273f673a"], "status": "REASONED"},
    "tools-access": {"text": "USER_PERMISSIONS_WORKSPACE_TOOLS_ACCESS defaults false; ordinary Tool creation depends on workspace.tools, Function creation is administrative.", "components": ["webui", "webui-docs"], "sources": ["webui:s94d055784840", "webui-docs:sba64250c21c0"], "status": "REASONED", "verify": [3]},
    "tools-import": {"text": "USER_PERMISSIONS_WORKSPACE_TOOLS_IMPORT defaults false. Guide advice: remove unintended import grants from every group.", "components": ["webui", "webui-docs"], "sources": ["webui:s94d055784840", "webui-docs:seec6b2b9c299"], "status": "REASONED"},
    "code-execution": {"text": "ENABLE_CODE_EXECUTION defaults true with pyodide engine. Guide advice: disable unused legacy execution independently of server plugins.", "components": ["webui", "webui-docs"], "sources": ["webui:s94d055784840", "webui-docs:sb5ac55b056ab"], "status": "REASONED", "verify": [3]},
    "code-interpreter": {"text": "ENABLE_CODE_INTERPRETER defaults true with pyodide engine. Guide advice: test its own request path separately.", "components": ["webui", "webui-docs"], "sources": ["webui:s94d055784840", "webui-docs:sb5ac55b056ab"], "status": "REASONED", "verify": [3]},
    "groups": {"text": "Group permissions add grants; a false default or another false membership cannot cancel a true grant.", "components": ["webui-docs"], "sources": ["webui-docs:seec6b2b9c299"], "status": "REASONED", "verify": [3]},
    "model-bypass": {"text": "BYPASS_MODEL_ACCESS_CONTROL defaults false. Guide advice: keep bypass disabled.", "components": ["webui"], "sources": ["webui:s7d025cba5af9"], "status": "REASONED"},
    "model-workspace": {"text": "USER_PERMISSIONS_WORKSPACE_MODELS_ACCESS defaults false and controls creation/editing, not invocation of existing models.", "components": ["webui", "webui-docs"], "sources": ["webui:s94d055784840", "webui-docs:sab6706f74917"], "status": "REASONED", "verify": [3]},
    "model-grants": {"text": "Private models need user/group grants; the pinned model form takes access_grants and drops unknown top-level fields such as access_control, while startup migrates stored legacy access_control in tool-server and arena-model settings; permitted completion is the positive control for excluded-user refusal.", "components": ["webui", "webui-docs"], "sources": ["webui:s3ef77f53526c", "webui:s8952330d0246", "webui-docs:seec6b2b9c299", "webui-docs:s724ec4249003", "webui-docs:sf8861858f158"], "status": "REASONED", "verify": [3]},
    "ollama-admin": {"text": "Pull/create/copy/delete require admin role, not ENABLE_MODEL_* switches; test ordinary-user refusal, including DELETE /ollama/api/delete, against valid admin controls.", "components": ["webui"], "sources": ["webui:s0b1139eccad8"], "status": "REASONED", "verify": [3]},
    "connections": {"text": "Guide advice: pin every backend. Initial OpenAI destination is https://api.openai.com/v1, and connection URLs do not enforce network egress.", "components": ["webui", "webui-docs"], "sources": ["webui:s94d055784840", "webui-docs:sf11ac1428acb"], "status": "REASONED", "verify": [3]},
    "direct-connections": {"text": "Before v0.13.4, ENABLE_DIRECT_CONNECTIONS defaults false and enabling it sends browser-to-provider inference, not server-side SSRF protection; v0.13.4 removes it.", "components": ["webui", "webui-switches"], "sources": ["webui:s94d055784840", "webui-switches:sa906e8b50aee", "webui-switches:sf0f6ccb519e4"], "status": "REASONED", "verify": [3]},
    "admin-chat": {"text": "ENABLE_ADMIN_CHAT_ACCESS defaults true; disable/restart and test admin list-user refusal while owner access works.", "components": ["webui"], "sources": ["webui:s7d025cba5af9", "webui:s416fdb7c65df"], "status": "REASONED", "verify": [3]},
    "admin-export": {"text": "ENABLE_ADMIN_EXPORT defaults true; disable separately and test /api/v1/chats/all/db refusal; operator/database access remains possible.", "components": ["webui"], "sources": ["webui:s7d025cba5af9", "webui:s416fdb7c65df"], "status": "REASONED", "verify": [3]},
    "community": {"text": "ENABLE_COMMUNITY_SHARING defaults true; false removes community UI, not all local sharing/export.", "components": ["webui", "webui-docs"], "sources": ["webui:s94d055784840", "webui-docs:sb5ac55b056ab"], "status": "REASONED", "verify": [3]},
    "docs": {"text": "ENV defaults dev in backend and prod in official image; prod removes docs/schema registration, not APIs. Guide advice: inspect content rather than HTTP 200 alone.", "components": ["webui"], "sources": ["webui:s7d025cba5af9", "webui:s0a3440b8f305", "webui:s8952330d0246"], "status": "REASONED", "verify": [3]},
    "api-keys": {"text": "ENABLE_API_KEYS defaults false; disabling rejects existing keys without deleting them or disabling JWTs.", "components": ["webui", "webui-docs"], "sources": ["webui:s94d055784840", "webui:seb3e13955745", "webui-docs:sb28825887b54"], "status": "REASONED", "verify": [3]},
    "key-permission": {"text": "API-key permission defaults false; ordinary users need it and global enablement, admins need the global switch; keys inherit owner authority.", "components": ["webui", "webui-docs"], "sources": ["webui:s94d055784840", "webui:seb3e13955745", "webui-docs:sb28825887b54"], "status": "REASONED", "verify": [3]},
    "key-routes": {"text": "Endpoint restrictions default false; allowed exact paths also admit slash descendants and do not constrain methods or vary per key.", "components": ["webui", "webui-docs"], "sources": ["webui:s94d055784840", "webui:seb3e13955745", "webui-docs:sb28825887b54"], "status": "REASONED", "verify": [3]},
    "local-fetch": {"text": "ENABLE_LOCAL_WEB_FETCH defaults false; ENABLE_RAG_LOCAL_WEB_FETCH is its deprecated alias.", "components": ["webui", "webui-docs"], "sources": ["webui:s94d055784840", "webui-docs:sb5ac55b056ab"], "status": "REASONED"},
    "redirects": {"text": "AIOHTTP_CLIENT_ALLOW_REDIRECTS defaults false. The Open WebUI hardening guide advises keeping that default unless there is a specific need and other SSRF protections are in place. Guide advice: keep redirects disabled and enforce independent egress.", "components": ["webui", "webui-docs"], "sources": ["webui:s7d025cba5af9", "webui-docs:s4618b483c060"], "status": "REASONED"},
    "fetch-filter": {"text": "WEB_FETCH_FILTER_LIST uses comma-separated allow entries and ! deny entries extending the built-in blocklist.", "components": ["webui", "webui-docs"], "sources": ["webui:s94d055784840", "webui-docs:sb5ac55b056ab"], "status": "REASONED", "verify": [3]},
    "web-search": {"text": "ENABLE_WEB_SEARCH defaults false; disabling should stop controlled search-provider calls.", "components": ["webui", "webui-docs"], "sources": ["webui:s94d055784840", "webui-docs:s4618b483c060"], "status": "REASONED", "verify": [3]},
    "file-size": {"text": "RAG_FILE_MAX_SIZE defaults unset; 10 MB is an example and handler checks after storage upload, so proxy body limits are also needed.", "components": ["webui"], "sources": ["webui:s94d055784840", "webui:s377a6a5e9f43"], "status": "REASONED", "verify": [3]},
    "file-count": {"text": "RAG_FILE_MAX_COUNT defaults unset; five is an example count, not aggregate storage/request quota.", "components": ["webui", "webui-docs"], "sources": ["webui:s94d055784840", "webui-docs:sb5ac55b056ab"], "status": "REASONED", "verify": [3]},
    "file-permission": {"text": "Chat file-upload permission defaults true; false alone does not block verified-user POST /api/v1/files/, requiring proxy denial when prohibited.", "components": ["webui"], "sources": ["webui:s94d055784840", "webui:s377a6a5e9f43", "webui:seb3e13955745"], "status": "REASONED", "verify": [3]},
    "web-permission": {"text": "Chat web-upload permission defaults true; false alone does not block web/youtube/url handlers. Guide advice: test each proxy denial with a working fixture.", "components": ["webui"], "sources": ["webui:s94d055784840", "webui:sbd0096118f9c", "webui:seb3e13955745"], "status": "REASONED", "verify": [3]},
    "search-permission": {"text": "USER_PERMISSIONS_FEATURES_WEB_SEARCH defaults true. Guide advice: audit every group grant alongside global search disablement.", "components": ["webui", "webui-docs"], "sources": ["webui:s94d055784840", "webui-docs:seec6b2b9c299"], "status": "REASONED"},
    "signin-rate": {"text": "Password signin is limited to 15 attempts per 180 seconds per email; this is not an inference quota.", "components": ["webui"], "sources": ["webui:s9d6f5fb157de"], "status": "REASONED"},
    "inference-limits": {"text": "Apply proxy rate/concurrency and provider/gateway spend limits; under-limit requests work while excess work is refused without provider calls.", "components": ["webui-docs"], "sources": ["webui-docs:s4618b483c060"], "status": "REASONED", "verify": [3]},
    "verify-signup": {"text": "After bootstrap require disabled feature flag, absent signup option and actual registration refusal; enabled signup should yield pending, not access. Block 1 also exits 1 when /api/config reports top-level onboarding true or features.auth false (at commit 926f826).", "components": ["webui", "webui-config"], "sources": ["webui:s9d6f5fb157de", "webui:s94d055784840", "webui-config:s8a9429003617"], "status": "REASONED", "verify": [1]},
    "verify-network": {"text": "Actual host port 3000 must not answer from a second LAN/VPC host while trusted HTTPS works; DNS/local errors do not prove isolation.", "components": ["docker"], "sources": ["docker:s1e53417c513d"], "status": "REASONED", "verify": [2]},
    "verify-ssrf": {"text": "Guide advice: compare allowed public, controlled private, filter-denied and redirected destinations using contact/egress logs. Failed fetch alone proves no boundary.", "components": ["webui", "webui-docs"], "sources": ["webui:sbd0096118f9c", "webui-docs:s4618b483c060"], "status": "REASONED", "verify": [3]},
    "recorded-version": {"text": "Pinned package identifies v0.11.3; the environment reference describes coverage through v0.11.1; introduction versions remain unverified.", "components": ["webui", "webui-docs"], "sources": ["webui:s26981e2dc6de", "webui-docs:sb5ac55b056ab"], "status": "REASONED"},
    "secret-key-change": {"text": "At v0.13.5 the token encryption keys default to WEBUI_SECRET_KEY, and with MFA on and no MFA_ENCRYPTION_KEY, startup fails on secrets it cannot decrypt.", "components": ["webui-switches"], "sources": ["webui-switches:sf12fd3080d14", "webui-switches:scae93a19baac"], "status": "REASONED"}
  }
}
````
<!-- version-basis:end -->
