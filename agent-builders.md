# Agent and workflow builders: Dify, Flowise (end of life, keep closed until you move), Langflow, LibreChat

Dify, Flowise, Langflow and LibreChat are tools for building AI chatbots, agents and workflows whose flows can run code and call other services. This guide helps your AI assistant configure each securely, including private binds behind TLS, default secrets replaced, MFA from OIDC or a fronting proxy, and contained flows. Flowise is at end of life and is covered only to keep a running instance closed until you have moved (section 4).

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/agent-builders.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against Dify plugin daemon 0.6.17, Flowise account minimum v3.0.1, Langflow settings source v1.14.1 and v1.12.6, LibreChat release source v0.8.9, Dify release 1.14.0 and 1.21.1, Flowise Compose flowise@3.1.4, Docker Compose go.mod v2.24.3, and Docker Compose release source v2.24.4, plus 4 more recorded bases; 5 further sources are pinned to a commit and 5 carry no recorded version. Metadata reviewed 2026-12-28; documentation checked September 2026. The guide records 97 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

**Flowise is no longer maintained.** Its maintainers set its end of life for 31 August 2026 and archived the repository. Its last release, 3.1.4, has published security faults with no fixed version. Do not start new use of it. If you still run it, keep it unreachable from outside, keep SSO sign-in off and plan your move to another tool (section 4). If it was reachable from outside, replace its secrets (section 4).

Each of these tools stores your provider API keys (OpenAI, Anthropic, and the rest) and exposes both an editor UI and callable APIs, so an open instance is a secrets vault plus free compute for whoever finds it. All four ship with login of some kind; the exposure comes from skipping the first-run setup, leaving default secrets in place, and publishing the container port on every interface over plain HTTP. And because each one runs user-authored flows with custom-code and HTTP-request/tool nodes, the editor is effectively code-execution and server-side-request authority on the host, so authentication decides who gets in but does not contain what a flow can then run or reach (section 8, [egress-metadata.md](egress-metadata.md)). Only LibreChat documents a native second factor that it can enforce, for its local and LDAP accounts (section 6). Elsewhere MFA comes from an OIDC provider (where the tool supports OIDC) or from the fronting layer ([mfa.md](mfa.md)). Flowise is the exception: keep its SSO sign-in off and do not publish it (section 4).

## 1. Bind privately

This guide's advice: Publish the container on loopback and let a proxy or tunnel be the only public listener ([docker.md](docker.md)). For Flowise, add no public listener at all (section 4). This belongs in the service's own Compose file. If you put it in an override file beside a vendor Compose file instead, it will not replace what that file publishes: an override `ports` list merges with the base list under the [pinned merge rule](https://github.com/docker/docs/blob/31d174d090fd7111ca2199ed54a3978e0d4ac74d/content/reference/compose-file/merge.md#L103-L115), so use the `!reset` form shown for Dify below ([pinned reset rule](https://github.com/docker/docs/blob/31d174d090fd7111ca2199ed54a3978e0d4ac74d/content/reference/compose-file/merge.md#L142-L151)).

```yaml
ports:
  - "127.0.0.1:3000:3000"    # Flowise (PORT defaults to 3000)
  - "127.0.0.1:7860:7860"    # Langflow (LANGFLOW_PORT defaults to 7860 in 1.14.1 settings)
  - "127.0.0.1:3080:3080"    # LibreChat (PORT defaults to 3080)
```

Those three also ship an official Compose file that publishes the app port on all interfaces by default (`${PORT}:${PORT}` for Flowise and LibreChat, `7860:7860` for Langflow), and LibreChat's is meant to be extended through a `docker-compose.override.yaml` rather than edited; LibreChat's file also publishes an `admin-panel` on `${ADMIN_PANEL_PORT:-3000}:3000`, so treat that mapping the same way. An override `ports` list merges with the base list. A loopback entry added beside a base `${PORT}:${PORT}` therefore leaves the base publication in place; move a port to loopback by replacing the list with `ports: !override ["127.0.0.1:3000:3000"]` (using the tool's own port), which supersedes the base (this guide's version assessment: require Docker Compose 2.24.4 or newer for both tags; check `docker compose version`. The pinned [v2.24.3 go.mod](https://github.com/docker/compose/blob/v2.24.3/go.mod#L9) uses compose-go rc.2, whose [loader](https://github.com/compose-spec/compose-go/blob/v2.0.0-rc.2/loader/null.go#L41-L46) handles `!reset`; the pinned [v2.24.4 go.mod](https://github.com/docker/compose/blob/v2.24.4/go.mod#L9) uses rc.3, whose [loader](https://github.com/compose-spec/compose-go/blob/v2.0.0-rc.3/loader/reset.go#L41-L50) handles both `!reset` and `!override`. The [v2.24.4 release note](https://github.com/docker/compose/releases/tag/v2.24.4) calls the rc.3 bump a fix for multiple-file merge issues. These files show what each tag's pinned loader handles, not that all later releases behave identically; the [pinned merge page](https://github.com/docker/docs/blob/31d174d090fd7111ca2199ed54a3978e0d4ac74d/content/reference/compose-file/merge.md#L184-L220) documents replacement with `!override`). The `!reset []` form used for Dify below does a different job: it clears a publication a service should not have at all, rather than moving one to loopback. Langflow's example Compose also publishes PostgreSQL on `5432:5432` beside the app; leave that backing store unpublished on the Compose network or loopback-scope it, as shown in [ai-infra-services.md](ai-infra-services.md).

Dify is different: its Compose file publishes nginx on `EXPOSE_NGINX_PORT` (default 80) and `EXPOSE_NGINX_SSL_PORT` (default 443), plus the plugin daemon's `EXPOSE_PLUGIN_DEBUGGING_PORT` (default 5003), each on every host address. Optional vector store profiles publish more. At Dify 1.21.1 these defaults sit in the Compose file; the short `docker/.env.example` names none of them, and a value in `docker/.env` wins. Do not hide a published port with the host firewall: Docker's NAT rules divert the traffic before it reaches the chains UFW uses, so a UFW deny on a published port does nothing ([docker.md](docker.md)). The plugin daemon's debugging port is only needed for remote plugin debugging. The Compose file at Dify 1.21.1 pins `langgenius/dify-plugin-daemon:0.6.17-local` and unconditionally publishes `${EXPOSE_PLUGIN_DEBUGGING_PORT:-5003}:${PLUGIN_DEBUGGING_PORT:-5003}`, with no host address by default, so Docker publishes port 5003 on every host interface. `EXPOSE_PLUGIN_DEBUGGING_HOST=localhost` does not restrict that bind; it only tells the plugin client where to connect. Remove the publication with an override file, which the block in section 3 writes. Leave the backend services unpublished on the Compose network, and make Dify's nginx the only service with a public port: either as the TLS edge (section 2) or on loopback behind your own proxy. The block in section 3 sets loopback first, with `EXPOSE_NGINX_PORT=127.0.0.1:80` and `EXPOSE_NGINX_SSL_PORT=127.0.0.1:443`. The Compose file publishes both unconditionally, so both need the host address. Turning `NGINX_HTTPS_ENABLED` off does not help: it stops nginx serving TLS, it does not remove Docker's publication, which is the same trap as the plugin daemon's port above. The same shape appears in other AI-infrastructure deployments, where an authenticated front door sits beside a published backing store; [ai-infra-services.md](ai-infra-services.md) documents it.

At daemon 0.6.17, this is a plain TCP channel carrying newline-delimited JSON, with no TLS. Dify maps `PLUGIN_DEBUGGING_HOST` (default `0.0.0.0`) and `PLUGIN_DEBUGGING_PORT` (default `5003`) to the daemon's `PLUGIN_REMOTE_INSTALLING_HOST` and `PLUGIN_REMOTE_INSTALLING_PORT`; these control the listener inside the container. Its handshake authenticates a per-tenant debugging key, generated with `uuid.New().String()` and stored in Redis as tenant-to-key and key-to-tenant mappings. Both mappings expire after two hours; retrieving an existing key returns the same key and refreshes both expiries, rather than rotating it. Expiry does not disconnect an already authenticated runtime. A wrong key gets `handshake failed, invalid key` and the connection closes. The key is checked by Redis lookup, not a constant-time secret comparison, and this TCP path has no rate limiter for key guesses. Before a successful handshake, daemon 0.6.17 refuses every other registration message and closes the connection.

Daemon 0.6.10 did not: there `onMessage` handled such messages without a handshake, so an unauthenticated connection could have plugin declarations parsed and stored in its runtime, and asset chunks buffered. The releases between the two were not read, so treat an older daemon as open in this way. The per-connection asset check, the same in both, rejects buffered decoded bytes plus the incoming chunk's base64 string length above `50 * 1024 * 1024` bytes (50 MiB); accepted chunks add their decoded length to the counter. An exposed port 5003 still lets anyone try keys at 0.6.17, and at 0.6.10 it is not inert to a keyless client.

A key holder can register a remote plugin runtime into the key's tenant by supplying its declarations and assets. When Dify invokes that runtime, it receives the tool parameters or model prompts and any credentials included in those requests, and supplies the results. Treat the key as authority to supply remotely executed plugin code to the tenant's workflows; the plugin code runs at the connector, and this channel alone does not demonstrate shell execution on the Dify host. Keep the channel private even though its handshake uses a key.

Who can obtain a key: after instance setup, any initialized member with an active workspace and a valid console session can retrieve the current workspace's key, with the debugging host and port, through `GET /console/api/workspaces/current/plugin/debugging-key` at Dify 1.21.1 under the defaults below. Enterprise RBAC (`RBAC_ENABLED`) defaults to false, which skips its check. For debugging, the plugin-permission check then allows every member when the workspace has no plugin-permission record, and refuses only when the workspace's debug permission is set to nobody, or to admins for an account that is neither admin nor owner. The model's default `debug_permission` is `noone`, but it applies only once a row exists; with no row, everyone may debug, while 1.21.1 lets only admins and owners install. By default, therefore, a member meeting those session and workspace prerequisites can retrieve the key and register a remote runtime. Where plugin debugging is needed, an admin or owner can set `debug_permission` to `admins` through the API `POST /console/api/workspaces/current/plugin/permission/change`, sending the current `install_permission` as well. Leaving it out sets it to `everyone`, which is wider than the 1.21.1 default of `admins`. The server change endpoint requires `is_admin_or_owner`; the account model returns true for this property when `RBAC_ENABLED` is enabled, otherwise it requires a privileged role (admin or owner). The rest of this paragraph reads the console at the older Dify commit `d39d9ddb7430522e0c828c6953afdf773ba6e675`, where the UI code carries this remedy too: `usePluginPermissionSettings` GETs `/workspaces/current/plugin/permission/fetch` typed as `Permissions`, which declares `install_permission` and `debug_permission`. This compile-time type does not prove the runtime fields. The console service layer writes both permissions through the same permission-change endpoint, with a payload type that requires `install_permission` and `debug_permission` together and allows `everyone`, `admins` or `noone` for each. The plugin settings-access hook returns the mutation without conditioning it on `canSetPermissions`; that flag and the others it returns are client-side UI flags, not server enforcement. Its `canSetPermissions` flag requires enterprise RBAC off plus the `plugin.plugin_preferences` workspace permission key. The same hook exposes `canSetPluginPreferences` from that key check without the RBAC-off condition. With enterprise RBAC enabled, the console UI's `canDebugPlugin` flag checks `plugin.debug`; with it disabled, it uses the legacy `debug_permission` path. With RBAC explicitly false, the legacy helper permits `PermissionType.everyone`, permits `PermissionType.admin` only when the hook's manager-or-owner flag is true, and otherwise refuses, including when the UI permission value is missing. A missing UI value is distinct from a missing database row: the permission-fetch endpoint returns `everyone` for both permissions when no row exists. The permission-key list labels `plugin.plugin_preferences` as "Configure auto updates"; it does not assign that key to roles. At the same Dify commit, the fallback workspace permission lists and role mapping in `rbac_service.py` include `plugin.plugin_preferences` for owner and admin, but not editor, normal or dataset_operator; `MyPermissions.get` uses the legacy snapshots when external RBAC is disabled (`RBAC_ENABLED=false`). In `category-marketplace-panel.tsx`, `CategoryMarketplacePanel` imports `usePluginSettingsAccess` and reads `canInstallPlugin`; when the panel is expanded and neither loading nor showing an installed-ID error, it renders `List` with `showInstallButton={canInstallPlugin}`. This establishes the install-button prop wiring, not a plugin-permission or plugin-preferences editor.

**What Dify 1.21.1 changes.** The next paragraph reads the console at that older commit; where the two differ, this one holds for 1.21.1. Seven of the web files it rests on are gone at 1.21.1, so do not look for its hook names there. The plugin detail header takes `canUpdate` from a new hook, `usePluginAccess`, whose own file was not read. `ToolProviderList` now accepts only the `api` and `workflow` categories, so it has no built-in tab.

On the 1.21.1 server, the default-model save, the model save and delete, and the model enable and disable routes check `RBACPermission.PLUGIN_MODEL_CONFIG`. With RBAC off they all require an admin or owner, so a plain member can no longer switch a model on or off. Twelve trigger-provider routes check `PLUGIN_PREFERENCES`: eight admit owners, admins and editors, and four, the subscription delete and the three OAuth-client routes, admit owners and admins. The auto-upgrade change route still refuses an account that is neither admin nor owner. The exclude route still has no role check of its own in `plugin.py` with RBAC off.

From source reading at commit `d39d9ddb7430522e0c828c6953afdf773ba6e675`, the console's plugin-permission editor is `PermissionQuickPanel`, which offers the `everyone`, `admins` and `noone` permission values for `install_permission` and `debug_permission`. `IntegrationSidebarUtilityActions` renders it in a popover only when `showPermissionQuickPanel` and the fetched permission are both set, and `useIntegrationPermissions` sets that flag to `canSetPermissions && !!permission`; because `canSetPermissions` requires enterprise RBAC off, this code does not render the permission editor with enterprise RBAC enabled. `IntegrationsPage` renders `IntegrationSidebarUtilityActions` when `canDebugger` or `showPermissionQuickPanel` is true, passing a change handler that copies the fetched permissions and replaces only the edited key. The plugin auto-update preferences control is `UpdateSettingDialog`, the plugin auto-update settings dialog, which reads the auto-upgrade settings and, from its Save button's handler, saves through a mutation that posts to `/workspaces/current/plugin/auto-upgrade/change`. `DataSourcePage` and `ModelProviderPage` render it only when `canSetPluginPreferences` is true. `IntegrationsPage` builds it as the plugin-category toolbar action only when `showPluginCategorySetting && pluginSettingCategory` is truthy. That condition rests on `useIntegrationPermissions`, which sets `showPluginCategorySetting` on the `builtin`, `trigger`, `agent-strategy` and `extension` sections with `canSetPluginPreferences` true, and `getPluginCategoryBySection` returns a category for those same four sections. `IntegrationsPage` passes that action to `IntegrationSectionRenderer` as `pluginCategoryToolbarAction` in both of its layouts, and `ProviderList`, which the renderer uses for the `mcp`, `custom-tool` and `workflow-tool` sections, declares no such prop. From source reading of `section-renderer.tsx`, the renderer passes the action on only to `PluginCategoryPage`, which it renders for the same four sections, and `PluginCategoryPage` hands it to `PluginsPanel`, which places it in its toolbar as `FilterManagement`'s right-hand slot, shown when the action is set. On the `builtin` section the action's wrapper carries the step-by-step tour's update-settings target, and the tour's `step-by-step-tour/mount.tsx` uses `plugin.plugin_preferences` only to drop guide steps aimed at that target when the key is absent. A second hook, `useWorkspacePluginInstallPermission` in `install-plugin/hooks/use-workspace-plugin-install-permission.ts`, also computes `canSetPluginPreferences` from that key with no RBAC-off condition; the consumer search below found that none of its 11 non-test consumers reads that flag. `ToolProviderToolbar` renders its own `UpdateSettingDialog` only when passed no toolbar action and `showToolsUpdateSetting`, which `ProviderList` sets for the built-in tab with `canSetPluginPreferences` true, but `IntegrationSectionRenderer` renders `ProviderList` only for the `mcp`, `custom-tool` and `workflow-tool` sections, so no route reaching that built-in tab was found there. The same hook flag also gates `ModelProviderPage`'s system model selector, which renders nothing without it, and provider cards gate their show-models buttons, model-list query and expanded model list on a local `canSetPluginPreferences` computed from the same `plugin.plugin_preferences` key. `ModelProviderPage` also passes that flag as `enabled` to its five default-model queries and requires it for its not-configured warning. This guide's assessment: without the key, these gates hide the workspace's default models and each provider's model list, which are reads. From source reading, the gated components also write: `SystemModelSelector` saves all five default models by posting to `/workspaces/current/default-model`, and `ModelList`'s rows switch a model on or off through the provider's `models/enable` and `models/disable` routes. Both also check the `plugin.model_config` key: without it the selector's Save button is disabled, and `ModelList` hides its custom-model actions and, on rows for models that are not deprecated, the switch and load-balancing control. In this guide's assessment both therefore count as plugin-preferences controls, since the server checks the default-model, enable and disable routes against `PLUGIN_PREFERENCES` (below). On the server, the `api` search below finds checks naming `RBACPermission.PLUGIN_PREFERENCES` on the auto-upgrade change and exclude routes in `plugin.py` and also on routes in `models.py` and `trigger_providers.py`. From source reading, `rbac_permission_required` is defined in `controllers/common/wraps.py`, which the Sources cite for the debugging-key route, and `controllers.console.wraps` imports and re-exports it; it calls the view directly when `RBAC_ENABLED` is false and otherwise enforces the checks. With RBAC off, the `models.py` default-model save and model save and delete routes also require `is_admin_or_owner_required` (owner or admin), and its model enable and disable routes have no role decorator or body check. In `trigger_providers.py`, seven of its `PLUGIN_PREFERENCES` routes also require `edit_permission_required` (owner, admin or editor) and four, the subscription delete and the three OAuth-client routes, `is_admin_or_owner_required`. From source reading of `plugin.py` at the same commit, both routes apply `rbac_permission_required` with that permission after the setup, login and account-initialization decorators, and the change handler then raises `Forbidden` when `RBAC_ENABLED` is false and the account is neither admin nor owner. The exclude handler has no check in its body, so, in this guide's assessment, with RBAC off nothing in `plugin.py` limits that route to admins or owners, and with RBAC enabled the decorator is the only permission check that `plugin.py` applies to either route. `plugin.py` imports that decorator from `controllers.console.wraps`, so, in this guide's assessment, with RBAC off the exclude route admits any account that passes the setup, login and account-initialization decorators, as do the model enable and disable routes unless the model service, which was not read, refuses. The search `git grep -n -E "update-setting-dialog'|permission-quick-panel'" -- web ':!*__tests__*' ':!*.spec.*'`, run on a clean checkout of the pinned commit, found lines that contain those import-path patterns and name `UpdateSettingDialog` only in `IntegrationsPage`, `ToolProviderToolbar`, `DataSourcePage` and `ModelProviderPage`, and `PermissionQuickPanel` only in `sidebar-actions.tsx`. That search's other two hits name only the type `PermissionSettingKey`, in `sidebar-actions.tsx` and `useIntegrationPermissions`. That search excludes `__tests__` directories and `.spec.` files and does not cover other spellings or constructed module paths, other access forms such as re-exports or dynamic imports, code outside this repository, or other releases. The search `git grep -n -E "setPluginPermissionSettings|setReferenceSettings" -- web ':!*__tests__*' ':!*.spec.*'` on the same checkout found, outside the hooks that define them, only `useIntegrationPermissions` using the settings-access hook's `setPluginPermissionSettings` and no use of `useReferenceSetting`'s `setReferenceSettings`. That search excludes the same test files and does not cover uses that never spell either name, such as passing a hook's whole returned object on, code outside this repository, or other releases. A search of the pinned source archive's `web` tree with the authoring environment's ripgrep-based search tool, for the pattern `useWorkspacePluginInstallPermission|use-workspace-plugin-install-permission`, found 11 non-test files importing that hook, each destructuring only some of `canInstallPlugin`, `canUpdatePlugin` and `currentDifyVersion` from it. Hits in `__tests__` directories and `.spec.` files were set aside; the search was not a `git grep` of a checkout and does not cover other spellings, constructed module paths, re-exports, hidden paths, files the tool's ignore rules may skip, code outside this repository or other releases. From source reading of `update-plugin/from-market-place.tsx`, the exclude-and-download handler awaits the exclude mutation only when the dialog has a `pluginId`. Inference: it reaches the confirm handler when no `pluginId` is supplied or the awaited mutation resolves; rejection prevents that call, which starts the update if it has not started. The dialog passes that handler only to `DowngradeWarningModal`, as `onExcludeAndDowngrade`, and renders that modal only while `isShowDowngradeWarningModal` is set and the update has not started; the dialog reads no permission flag. `DowngradeWarningModal` shows that handler as its exclude button, beside cancel and plain-downgrade buttons. Of the dialog's two non-test importers in the pinned tree, `UpdatePlugin` passes neither a `pluginId` nor the warning flag, and the plugin detail header's `HeaderModals` passes the plugin's ID and sets the flag to `isDowngrade && isAutoUpgradeEnabled`, so, within that search, only the detail header offers the action. There `isAutoUpgradeEnabled` requires an enabled marketplace, a marketplace plugin and an auto-upgrade strategy that is not disabled and covers the plugin, and the header's update handler first requires `canUpdatePlugin`. On the server, the exclude service adds the plugin to its category's exclude list, removes it from the include list, or switches an update-all strategy to exclude only it, creating a fix-only exclude strategy if none exists, so it writes the same auto-upgrade strategy record as the change route. This guide's assessment is that the exclude action is a plugin-preferences change, since it edits that record and the server checks its exclude route against the same `PLUGIN_PREFERENCES` permission as the auto-upgrade change route. With `RBAC_ENABLED` true, `MyPermissions.get` requests `/rbac/my-permissions` through `EnterpriseRequest.send_inner_rbac_request`, which targets `ENTERPRISE_RBAC_API_URL` (falling back to `ENTERPRISE_API_URL`) with an `Enterprise-Api-Secret-Key` header and which the code says calls dify-enterprise, and the workspace permission keys come from that response. In the same file, `Roles.list` reads enterprise role definitions, each with its `permission_keys`, from `/rbac/roles` through the same inner call, and only the legacy owner and admin lists assign `plugin.plugin_preferences`; in this guide's assessment, enterprise role assignments for the key are therefore held outside this repository. The search `git grep -n -e plugin_preferences -e PLUGIN_PREFERENCES -- api ':!api/tests'` on the same checkout found 21 hits: the `RBACPermission.PLUGIN_PREFERENCES` enum member, 18 route checks (5 in `models.py`, 2 in `plugin.py` and 11 in `trigger_providers.py`) and the legacy owner and admin fallback lists, and no other role list assigning the key. That search excludes `api/tests` and does not cover other spellings or constructed keys, other access forms such as iterating the enum, role data outside this repository (such as langgenius/rbac or dify-enterprise), or other releases. A source comment above those lists says to keep them aligned with langgenius/rbac's built-in workspace roles, which does not establish which roles hold the key under enterprise RBAC. This guide's assessment: these cited files do not establish role assignments under external or enterprise RBAC, which plugin-permission or plugin-preferences controls a given role sees in a running console, or any other rendering location beyond the reported import search; the rendering conditions above are client-side conditions read from source, not observed in a running console. This guide's advice remains to make the permission change through the API call when debugging is needed. Otherwise disable the listener as described below.

Set `PLUGIN_REMOTE_INSTALLING_ENABLED=false` in the `plugin_daemon` container environment when debugging is unused. This setting defaults to `true`; `false` prevents the TCP debugging server from starting and removes the daemon's debugging-key API route. It does not remove Docker's port publication. The override below does both. The block in section 3 writes it for a new deployment; on an existing one, add it yourself.

```yaml
# docker-compose.override.yaml, in dify/docker beside docker-compose.yaml; plain `docker compose up -d` picks it up
services:
  plugin_daemon:
    environment:
      PLUGIN_REMOTE_INSTALLING_ENABLED: "false"
    ports: !reset []   # an ordinary ports list would merge with the base file's list, not replace it
```

**REASONED for the listener:** no connection to port 5003 was tried. On a runner, `docker compose config` of Dify 1.21.1 showed port 5003 and no switch entry without the override, and no port and `"false"` with it (2026-12-27). Confirm the result against the merged model with `docker compose config`: without the override, expect the base host publication on port 5003 and no `PLUGIN_REMOTE_INSTALLING_ENABLED` entry (the daemon defaults it to `true`); with the override, expect `PLUGIN_REMOTE_INSTALLING_ENABLED: "false"` and no published port for `plugin_daemon`. Recreate the service with `docker compose up -d --force-recreate plugin_daemon`: the default starts the TCP listener, whereas `false` prevents its startup and removes the daemon debugging-key route. The switch alone leaves the Compose publication in place. These expectations follow the pinned Compose file, daemon startup and route conditions, and Docker [reset semantics](https://docs.docker.com/reference/compose-file/merge/#reset-value), cited in Sources.

## 2. TLS

Flowise is at end of life, so do not publish it (section 4): reach it over loopback, an SSH tunnel or a private network, for example with `tailscale serve`, not funnel ([tailscale.md](tailscale.md)), never through a public proxy or a public tunnel. LibreChat documents no TLS of its own; its deployment guide puts nginx with certbot in front (`proxy_pass http://localhost:3080`). For LibreChat, use [caddy.md](caddy.md) or [nginx.md](nginx.md) with a certificate from [free-certificates.md](free-certificates.md), or [cloudflare.md](cloudflare.md) / [tailscale.md](tailscale.md) with no public port at all. For LibreChat, set `TRUST_PROXY` (default `1`) to the number of proxy hops so rate limiting sees client addresses.

Langflow 1.14.1 settings define `LANGFLOW_SSL_CERT_FILE` and `LANGFLOW_SSL_KEY_FILE`, which its server passes to Gunicorn on Linux and other platforms, and to Uvicorn on Windows and macOS for native TLS; a fronting proxy remains the simpler place to add login and MFA (this guide's assessment). Behind HTTPS, also set `LANGFLOW_ACCESS_SECURE=true` and `LANGFLOW_REFRESH_SECURE=true`: both default to `false` in 1.14.1, so the access and refresh session cookies are issued without the `Secure` flag until you do.

Dify's bundled nginx can terminate TLS. In `docker/.env`, per the certbot README in the Dify repository: set `NGINX_ENABLE_CERTBOT_CHALLENGE=true`, `CERTBOT_DOMAIN`, `CERTBOT_EMAIL`, `NGINX_SSL_CERT_FILENAME=fullchain.pem`, `NGINX_SSL_CERT_KEY_FILENAME=privkey.pem`. The Dify certbot README then gives the next steps with `--profile certbot`. Do not use that flag here: it replaces the `COMPOSE_PROFILES` line of `docker/.env`, and at 1.21.1 the database and Weaviate drop out of the list of services. Add `,certbot` to the end of that line instead. Then stop Dify with the two `stop` commands in step 5 of "An existing Dify deployment" (section 3), run `docker compose up --force-recreate -d` and `docker compose exec -it certbot /bin/sh /update-cert.sh`; then, in `docker/.env`, set `NGINX_HTTPS_ENABLED=true` (default `false`) and recreate nginx with `docker compose up -d --no-deps --force-recreate nginx`. `NGINX_SSL_PROTOCOLS` defaults to `TLSv1.2 TLSv1.3`. Set `CONSOLE_API_URL`, `CONSOLE_WEB_URL`, `APP_WEB_URL`, `TRIGGER_URL` to the public `https://` URLs, and `NEXT_PUBLIC_SOCKET_URL` to the public name with `wss://`; per Dify's Environment Variables page, cookies are marked secure only when both `CONSOLE_API_URL` and `CONSOLE_WEB_URL` start with `https://`.

The block in section 3 binds Dify's nginx to 127.0.0.1, so a public name needs one more step. Claim `/install` through the tunnel first. Then choose one, change `docker/.env`, and restart as step 5 of "An existing Dify deployment" (section 3) says:

- **Your own proxy on the same server**: it needs ports 80 and 443 itself, so move Dify with `EXPOSE_NGINX_PORT=127.0.0.1:8080` and `EXPOSE_NGINX_SSL_PORT=127.0.0.1:8443`. Let the proxy forward to `http://127.0.0.1:8080`.
- **Dify's nginx as the TLS edge**: set `EXPOSE_NGINX_PORT=80` and `EXPOSE_NGINX_SSL_PORT=443` before the certbot steps above. Dify's nginx templates hold no redirect to HTTPS, so port 80 goes on serving the console unencrypted. Set `EXPOSE_NGINX_PORT` back to `127.0.0.1:80` once you have the certificate, and open it again only to renew, with `docker compose exec -it certbot /bin/sh /update-cert.sh` and `docker compose exec nginx nginx -s reload`. Nothing schedules this.

## 3. Dify

**Already running Dify, set up with or without this guide?** Its first-start passwords and keys are published. Go to [an existing deployment](#an-existing-dify-deployment).

**A new deployment.** Dify 1.21.1 is the release tried. Its `docker/.env.example` holds no service credentials. Working defaults for them sit in `docker/envs/**/*.defaults`, are public, and apply to every name that `docker/.env` leaves out. Weaviate runs by default and lets anyone on the Compose network in without a key.

```bash
cd dify/docker && { [ -e .env ] || cp .env.example .env; }
```

Then run this block in the same folder, before the first start. It replaces those defaults, sets `INIT_PASSWORD` and `SECRET_KEY`, turns the plugin debugging port off and binds nginx to 127.0.0.1.

```bash
( set -eu
  umask 077
  stop() { echo "Stop: $1 Nothing was changed." >&2; exit 2; }
  if [ ! -f docker-compose.yaml ] || [ ! -d envs ] || [ ! -f .env ] || [ -L .env ]; then stop "run this in dify/docker, after cp .env.example .env."; fi
  v=$(docker compose version --short) || stop "docker compose did not answer."
  v=${v#v}; major=${v%%.*}; minor=${v#*.}; minor=${minor%%.*}
  case "$major:$minor" in :*|*:|*[!0123456789:]*) stop "the Docker Compose version could not be read." ;; esac
  if [ "$major" -lt 2 ] || { [ "$major" -eq 2 ] && [ "$minor" -lt 35 ]; }; then stop "Docker Compose 2.35.0 or later is needed."; fi
  for p in volumes/db/data volumes/mysql/data volumes/redis/data volumes/weaviate docker-compose.override.yml compose.override.yaml compose.override.yml; do
    if [ -e "$p" ] || [ -L "$p" ]; then stop "$p is already here."; fi
  done
  old=$(docker compose ps --all --quiet) || stop "docker compose could not list the containers."
  [ -z "$old" ] || stop "this Compose project already has containers."
  for n in INIT_PASSWORD SECRET_KEY DB_PASSWORD REDIS_PASSWORD CELERY_BROKER_URL CODE_EXECUTION_API_KEY SANDBOX_API_KEY PLUGIN_DAEMON_KEY PLUGIN_DIFY_INNER_API_KEY \
    DIFY_AGENT_API_TOKEN DIFY_AGENT_SERVER_SECRET_KEY DIFY_AGENT_LOCAL_SANDBOX_AUTH_TOKEN WEAVIATE_API_KEY WEAVIATE_AUTHENTICATION_APIKEY_ALLOWED_KEYS WEAVIATE_AUTHENTICATION_ANONYMOUS_ACCESS_ENABLED EXPOSE_NGINX_PORT EXPOSE_NGINX_SSL_PORT; do
    if grep -Eq "^[[:space:]]*(export[[:space:]]+)?${n}[[:space:]]*=[[:space:]]*[^[:space:]]" .env; then stop ".env already sets $n."; fi
    grep -rqw -e "$n" envs docker-compose.yaml || stop "the files of this Dify release do not name $n."
  done
  grep -q '^  plugin_daemon:' docker-compose.yaml || stop "this Dify release has no plugin_daemon service."
  override='services:
  plugin_daemon:
    environment:
      PLUGIN_REMOTE_INSTALLING_ENABLED: "false"
    ports: !reset []'
  if [ -L docker-compose.override.yaml ]; then stop "docker-compose.override.yaml is a link."; fi
  if [ -e docker-compose.override.yaml ] && [ "$(cat docker-compose.override.yaml)" != "$override" ]; then stop "docker-compose.override.yaml holds other settings."; fi
  hex() { openssl rand -hex "$1" || stop "openssl failed."; }
  init=$(hex 15); secret=$(hex 32); db=$(hex 32); redis=$(hex 32); sandbox=$(hex 32); daemon=$(hex 32)
  inner=$(hex 32); token=$(hex 32); shell=$(hex 32); weaviate=$(hex 32)
  server=$(openssl rand -base64 32 | tr '+/' '-_' | tr -d '=\n')
  case "${#init}:${#secret}:${#db}:${#redis}:${#sandbox}:${#daemon}:${#inner}:${#token}:${#shell}:${#weaviate}:${#server}" in
    30:64:64:64:64:64:64:64:64:64:43) ;;
    *) stop "openssl gave no usable value." ;;
  esac
  # From here on files change. .env comes last and in one step.
  trap 'rm -f .env.new docker-compose.override.yaml.new; echo "Broken off: .env holds none of the new values. Run this block again." >&2' EXIT
  rm -f .env.new docker-compose.override.yaml.new
  chmod 600 .env
  printf '%s\n' "$override" > docker-compose.override.yaml.new
  {
    cat .env
    printf '\n'
    printf '%s=%s\n' INIT_PASSWORD "$init" SECRET_KEY "$secret" DB_PASSWORD "$db" REDIS_PASSWORD "$redis"
    # guard-conventions: allow printf is a shell builtin, so the value is in no process argument list
    printf 'CELERY_BROKER_URL=redis://:%s@redis:6379/1\n' "$redis"
    printf '%s=%s\n' CODE_EXECUTION_API_KEY "$sandbox" SANDBOX_API_KEY "$sandbox" PLUGIN_DAEMON_KEY "$daemon"
    printf '%s=%s\n' PLUGIN_DIFY_INNER_API_KEY "$inner" DIFY_AGENT_API_TOKEN "$token"
    printf '%s=%s\n' DIFY_AGENT_SERVER_SECRET_KEY "$server" DIFY_AGENT_LOCAL_SANDBOX_AUTH_TOKEN "$shell"
    printf '%s=%s\n' WEAVIATE_API_KEY "$weaviate" WEAVIATE_AUTHENTICATION_APIKEY_ALLOWED_KEYS "$weaviate"
    printf '%s\n' WEAVIATE_AUTHENTICATION_ANONYMOUS_ACCESS_ENABLED=false
    printf '%s\n' EXPOSE_NGINX_PORT=127.0.0.1:80 EXPOSE_NGINX_SSL_PORT=127.0.0.1:443
  } > .env.new
  mv -f docker-compose.override.yaml.new docker-compose.override.yaml
  mv -f .env.new .env
  trap - EXIT
  echo "Written. INIT_PASSWORD, which the setup page asks for, is in .env." )
```

It needs Docker Compose 2.35.0 or later, which `.env.example` asks for; `!reset` alone needs less (section 1). It stops, with nothing changed, where it finds data folders, containers of this Compose project, stopped ones too, or other override files. It also stops at a name that this Dify release's own files do not know. If it breaks off later, `.env` holds none of the new values: run it again. If it then says that `.env` already sets a name, the earlier run had finished.

**Check before and after the start.** This check compares what Dify would use with the published defaults, which it reads from `envs/` each time. It does not judge a value that you chose by hand, and it prints no value. It needs the file layout of Dify 1.19.0 or later; on an older release it says that nothing was checked. A missing or empty `SECRET_KEY` passes, because from 1.14.1 Dify then makes its own key and keeps it in its storage folder.

```bash
python3 -I - before <<'PY'
import glob, hashlib, json, re, subprocess, sys

# SHA-256 of the SECRET_KEY that Dify's Docker files shipped from 0.2.1 to 1.14.0
OLD_KEY = "0f44b34c6311bcb547867d393c1c56e6564e03d905fdd023637f549358bf3670"

def leave(code, text):
    print(text)
    sys.exit(code)

def run(*cmd):   # never prints what a command said, since that can hold a value
    try:
        done = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        leave(2, "NOT CHECKED: %s could not run" % " ".join(cmd[:3]))
    if done.returncode:
        leave(2, "NOT CHECKED: %s ended with status %d" % (" ".join(cmd[:3]), done.returncode))
    return done.stdout

def local(address):
    return re.fullmatch(r"127\.[0123456789.]+(%\w+)?|\[?::1\]?", address) is not None

mode = sys.argv[1] if len(sys.argv) == 2 else ""
if mode not in ("before", "after"):
    leave(2, "NOT CHECKED: the first line needs the word before or after")
secret = re.compile(r"PASSWORD|SECRET|TOKEN|_KEY$|_KEYS$|CREDENTIALS$")
wider = re.compile(r"PASS|SECRET|TOKEN|KEY|AUTH|CREDENTIAL|_UR[IL]$")
published = set()
for name in glob.glob("envs/**/*.defaults", recursive=True):
    for line in open(name, encoding="utf-8"):
        m = re.match(r"([ABCDEFGHIJKLMNOPQRSTUVWXYZ][ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_]*)=(.*)", line.strip())
        if m and secret.search(m[1]):
            value = m[2].strip().strip("\"'")
            inner = re.findall(r":?-([^${}]+)\}+$", value)
            value = inner[-1] if inner else value
            if value and "$" not in value and not re.fullmatch(r"[0123456789]+|true|false|.*\.(key|pem|crt)", value):
                published.add(value)
try:
    wanted = json.loads(run("docker", "compose", "config", "--format", "json")).get("services") or {}
    found = []   # service, its environment, its published ports as (address, port)
    bad, wait = [], []
    if mode == "before":
        for service, spec in wanted.items():
            ports = [(p.get("host_ip") or "every address", str(p.get("published"))) for p in spec.get("ports") or []]
            found.append((service, spec.get("environment") or {}, ports))
    else:
        ids = run("docker", "compose", "ps", "--all", "--quiet").split()
        boxes = json.loads(run("docker", "inspect", *ids)) if ids else []
        up = set()
        for box in boxes:
            service = box["Config"]["Labels"]["com.docker.compose.service"]
            state = box["State"]
            once = box["HostConfig"]["RestartPolicy"]["Name"] in ("", "no")
            health = (state.get("Health") or {}).get("Status", "healthy")
            if state["Status"] == "running" or (once and state["Status"] == "exited" and state["ExitCode"] == 0):
                up.add(service)
            else:
                bad.append("%s: its container is %s" % (service, state["Status"]))
            if state["Status"] == "running" and health != "healthy":
                wait.append("%s: its health is %s" % (service, health))
            ports = [(b["HostIp"] or "every address", b["HostPort"]) for v in (box["NetworkSettings"]["Ports"] or {}).values() for b in v or []]
            found.append((service, dict(e.split("=", 1) for e in box["Config"]["Env"] or [] if "=" in e), ports))
        bad += ["%s: no running container" % s for s in sorted(set(wanted).difference(up))]
        numbers = {port for _, _, ports in found for _, port in ports} | {"5003"}
        for line in run("ss", "-H", "-tln").splitlines():
            address, _, port = line.split()[3].rpartition(":")
            if port in numbers and not local(address):
                bad.append("ss: port %s listens on %s" % (port, address))
except (ValueError, KeyError, TypeError, IndexError, AttributeError):
    leave(2, "NOT CHECKED: a Docker or ss answer had another shape than expected")
if not published or not wanted:
    leave(2, "NOT CHECKED: no published default or no service was read; run this in dify/docker")
need = {"INIT_PASSWORD", "DB_PASSWORD", "REDIS_PASSWORD", "SHELLCTL_AUTH_TOKEN", "DIFY_AGENT_LOCAL_SANDBOX_AUTH_TOKEN"}
seen = set()
for service, env, ports in found:
    for key, value in env.items():
        value = str(value or "")
        seen.add(key)
        if key == "SECRET_KEY" and hashlib.sha256(value.encode()).hexdigest() == OLD_KEY:
            bad.append("%s: SECRET_KEY is the key Dify published up to 1.14.0" % service)
        if wider.search(key) and (any(part.strip() in published for part in value.split(",")) or any(":%s@" % p in value for p in published)):
            bad.append("%s: %s holds a published default" % (service, key))
        if key in need and not value:
            bad.append("%s: %s is empty" % (service, key))
        if key.endswith("AUTHENTICATION_ANONYMOUS_ACCESS_ENABLED") and value.lower() != "false":
            bad.append("%s: %s is not false" % (service, key))
    bad += ["%s: port %s is published on %s" % (service, port, address) for address, port in ports if not local(address)]
bad += ["%s is set in no service" % key for key in sorted(need.difference(seen))]
for text in sorted(set(bad)):
    print("FAIL " + text)
for text in sorted(set(wait)):
    print("WAIT " + text)
if bad:
    sys.exit(1)
if wait:
    leave(3, "NOT SETTLED: look again in a few minutes")
print("OK (%s): %d services, %d published defaults compared, none in use; every published port is on loopback" % (mode, len(wanted), len(published)))
PY
```

Run it now, then start Dify with `docker compose up -d`. Then run it again with `after` in place of `before` in its first line. That second look reads the running containers and `ss`, and fails where an expected service is missing or stopped. Status 0 means nothing was found, 1 a finding, 2 that nothing was checked, and 3 that a service is not healthy yet: look again in a few minutes.

The block for a new deployment and the check ran on a real Dify 1.21.1 on GitHub-hosted Ubuntu computers on 2026-12-27 and 2026-12-28 (UTC). In one run, steps 1 to 6 of the list repaired an install with the old signing key in `.env`: the check gave 0, sign-in, the app, its API key and a stored tool credential gave the same results, and ports 80, 443 and 5003 were closed from another address. In another run of steps 1 to 5, a search over 100 test vectors gave the same results. On another install without that key, the database and Redis then refused the published passwords, and Weaviate and the plugin daemon the published keys. Putting the copy back brought the old sign-in and data back. In a later run, data was made after a copy, the block that goes back ran twice in a row, steps 2, 3, 5 and 6 of the list followed, and the check gave 0. Sign-in, the app, its API key and the stored credential then worked, and the data made after the copy was gone. In another run, the block left alone a named volume that the copy does not hold, and stopped, renaming nothing, while Dify ran and on a volume copy it could not read. With Qdrant in place of Weaviate, the block stopped until `weaviate` was taken out, and after `QDRANT_API_KEY` was set by hand the check gave 0 and sign-in and the app worked. On 1.14.0, the path for older releases closed the ports and kept sign-in, the app and its API key with a new `SECRET_KEY`. On a 1.14.0 install with no `SECRET_KEY` line, a token made with the published key was accepted, and was refused after a key of its own was set; the repair block stopped and changed nothing there. No upgrade from an older release was run, and nothing with MySQL or an outside database, Redis or Weaviate.

The check needs `python3` on the host. Without it, install it, or compare `docker compose config` with the `.defaults` files by eye; that output holds your secrets, so do not share it. Run the check again after each upgrade, since a new service can bring a new published default. With Dify's nginx as the TLS edge (section 2), its lines about nginx ports 80 and 443 are expected, and no others.

**Reach it from your computer.** On a server, 127.0.0.1 is out of reach from outside. Do not open the ports to all addresses for that. Run `ssh -L 8080:127.0.0.1:80 YOUR_USER@YOUR_SERVER` on your computer, open `http://127.0.0.1:8080/install` at once, and give the `INIT_PASSWORD` from `.env`. For a public name, go on with section 2.

- Dify limits `INIT_PASSWORD` to 30 characters, and the block makes 30. It guards only `/install`: once setup is complete, Dify no longer asks for it. Leave it in `.env`, since a new, empty database would ask again.
- `SECRET_KEY` signs login tokens and file links and encrypts system-level OAuth client credentials. Changing it later breaks tokens and links signed with the old key. In this guide's assessment, losing it also makes those stored credentials unreadable. Left empty, Dify makes one in its storage folder. `api`, `api_websocket` and `worker` read the same key file. `worker_beat` does not mount that folder and made a key file of its own.
- Keep `.env` out of git, and put it in a safe backup with the override file, `docker/volumes/` and the named volumes of `local_sandbox`.

### An existing Dify deployment

This is for any Dify that already runs, set up from an earlier version of this guide or without a guide. Do not use the block for a new deployment.

**Check for Dify's old signing key first.** Up to release 1.14.0, Dify's Docker files set one `SECRET_KEY` for everybody. Dify's 1.14.1 release notes say that Docker deployments "no longer rely on a public default key". An upgrade keeps what your `.env` holds. If yours holds that key, it is public: whoever has it and knows an account's ID can sign in as that account without a password. On 0.6.13 to 1.14.0, a missing or empty `SECRET_KEY` line means the published key too, because Dify's Compose file fills it in. Replace it (step 4).

**Did you create the first account yourself?** If not, someone else may have. Do not repair such a deployment: start again with empty volumes and new secrets (step 0).

**Older than 1.19.0?** The list and the block further down ran on 1.21.1 only, and they need the file layout of 1.19.0 or later. On an older release, do this much:

- Copy, as in step 1; leave `envs` out where there is no such folder.
- Close the web ports, as in step 2, without the override file below 1.0.0. `docker compose ps` must then show `127.0.0.1`.
- Below 0.6.12 the key stands in `docker-compose.yaml` itself, so compare and change it there, and close the ports wherever your files set them.
- Replace `SECRET_KEY`, as step 4 does, if it is the old one: it equals the `SECRET_KEY` line of the 1.14.0 `.env.example` (Sources), or it is missing or empty on 0.6.13 to 1.14.0. When in doubt, replace it. Then restart as step 5 says.

Upgrading is Dify's own procedure: read the [notes](https://github.com/langgenius/dify/releases) of every release in between. Coming from below 1.17.1 with the bundled Weaviate, do the staged upgrade in the [1.17.1 notes](https://github.com/langgenius/dify/releases/tag/1.17.1) first; they warn that pulling and restarting can silently and permanently break vector search. Coming from below 1.0.0, add the override file from section 1 before the first start of any release from 1.0.0 on. After the upgrade, follow the list from step 1.

0. **Nothing in it that you need?** Then start again, in `dify/docker`: `docker compose down -v`, `sudo rm -rf volumes/db/data volumes/mysql/data volumes/redis/data volumes/weaviate volumes/app/storage volumes/plugin_daemon`, delete `.env` and your override file, on an older release check out 1.21.1, and use the block for a new deployment. This deletes every app, account and document.
1. **Copy first.** Stop Dify with the two `stop` commands of step 5, without the `up`. Use other names if copies are already there. Then run `( umask 077; sudo tar -czf - .env volumes envs > ~/dify-copy.tgz )`, and add any override file to that command. Where `docker volume ls` shows volumes of this project, copy them too: `( umask 077; sudo tar -czf - -C /var/lib/docker/volumes $(docker volume ls -q --filter label=com.docker.compose.project=docker) > ~/dify-named-volumes.tgz )`. The copies hold your secrets.

   To go back: stop the same way, run `docker compose down` and check out the release the copy was made on. Below 1.0.0, take `docker-compose.override.yaml` out first. Files under `envs` and an override file are replaced by the copy's, so save any that you changed since. Then paste this block in `dify/docker`. It saves `.env` under a name with the time on it, renames `volumes` the same way and unpacks the copy. Where the named-volume copy exists, it does the same with the `_data` of each volume that copy holds; other volumes stay as they are. It needs room for a second set of the data, and after a stopped try for more. It deletes no stored data: what it renamed carries the time it printed. If it stops after printing the time, remove the cause and paste it again; if `volumes` is then missing, first rename `volumes.` of that time back to `volumes`. After more than one try, what you had before is, for `.env.`, for `volumes.` and for each `_data.`, the one with the earliest time from these tries. Keep them all until Dify runs again and you have looked.

```bash
( set -euo pipefail
  [ -n "${BASH_VERSION:-}" ] || { echo "Stop: run this in bash." >&2; exit 2; }
  files=~/dify-copy.tgz named=~/dify-named-volumes.tgz   # your names, if you used others
  stop() { echo "Stop: $1" >&2; exit 2; }
  if [ ! -f docker-compose.yaml ] || [ ! -f .env ] || [ ! -d volumes ]; then stop "run this in dify/docker."; fi
  left=$(docker compose ps -aq) || stop "docker compose did not answer."
  [ -z "$left" ] || stop "run docker compose down first."
  tar -tzf "$files" | grep '^volumes/' > /dev/null || stop "the copy cannot be read or holds no volumes folder."
  vols=""
  if [ -f "$named" ]; then vols=$(tar -tzf "$named" | cut -d/ -f1 | sort -u) || stop "the volume copy cannot be read."; fi
  if [ -z "$vols" ]; then echo "No volume copy at $named: the named volumes stay as they are."; fi
  s=$(date +%Y%m%d%H%M%S)
  [ -n "$s" ] || stop "no time to name things with."
  if [ -e "volumes.$s" ] || [ -e ".env.$s" ]; then stop "run it again."; fi
  echo "This way back renames to: $s"
  cp -p .env ".env.$s"
  sudo mv volumes "volumes.$s"
  sudo tar -xzf "$files"
  for v in $vols; do
    d="/var/lib/docker/volumes/$v"
    if sudo test -d "$d/_data"; then sudo mv "$d/_data" "$d/_data.$s"
    else sudo test ! -e "$d/_data" || stop "could not look at $d/_data."; fi
  done
  if [ -n "$vols" ]; then sudo tar -xzf "$named" -C /var/lib/docker/volumes; fi
  echo "Unpacked." )
```

No stored data is deleted. After one try, the data you had lies in the `volumes.`, `_data.` and `.env.` names that end in the time it printed; after several, take the earliest of each, as above. Put them back together: that `.env.` belongs to that data. What was written after the copy is not visible until you do. The way back brings the old values back too, so start with step 2.

2. **Close it.** Set `EXPOSE_NGINX_PORT=127.0.0.1:80` and `EXPOSE_NGINX_SSL_PORT=127.0.0.1:443` in `.env`; with port numbers of your own, keep them and put `127.0.0.1:` before each. Note the old values if the site is public on purpose. Add the override file from section 1, then restart as step 5 says.
3. **Replace the published values.** The block assumes the bundled Postgres, Redis and Weaviate and the `postgres` database user, and it replaces values you chose yourself too, except an `INIT_PASSWORD`. With another vector store in place of Weaviate, take the word `weaviate` out of the block's `for s in` line, so that it reads `for s in db_postgres redis; do`, before you paste it. Give that store a new password by its own means and set it in `.env` by hand (Qdrant: `QDRANT_API_KEY`). The block is not for an outside Weaviate: it writes a `WEAVIATE_API_KEY` that store does not hold. For that, MySQL, or an outside database or Redis, this guide has no tested steps: keep the ports closed, and change those passwords by the service's own means and in `.env`. Paste the block in `dify/docker`. It changes the database password on the running server first, then writes all new values to `.env`, keeps the first old file as `.env.before-repair` and leaves `SECRET_KEY` alone. If it stops after the database step, run it again.

```bash
( set -eu
  umask 077
  stop() { echo "Stop: $1" >&2; exit 2; }
  if [ ! -f docker-compose.yaml ] || [ ! -f .env ]; then stop "run this in dify/docker."; fi
  [ -f envs/core-services/api.defaults ] || stop "this Dify is older than 1.19.0: upgrade first, as the guide says for older releases. Nothing was changed."
  up=$(docker compose ps --status running --services) || stop "docker compose did not answer."
  for s in db_postgres redis weaviate; do
    grep -qx "$s" <<< "$up" || stop "no service named $s is running; this block is for the bundled one. Nothing was changed."
  done
  hex() { openssl rand -hex "$1" || stop "openssl failed."; }
  init=$(hex 15); db=$(hex 32); redis=$(hex 32); sandbox=$(hex 32); daemon=$(hex 32)
  inner=$(hex 32); token=$(hex 32); shell=$(hex 32); weaviate=$(hex 32)
  server=$(openssl rand -base64 32 | tr '+/' '-_' | tr -d '=\n')
  case "${#init}:${#db}:${#redis}:${#sandbox}:${#daemon}:${#inner}:${#token}:${#shell}:${#weaviate}:${#server}" in
    30:64:64:64:64:64:64:64:64:43) ;;
    *) stop "openssl gave no usable value." ;;
  esac
  if grep -q '^INIT_PASSWORD=.' .env; then own=yes; else own=no; fi
  chmod 600 .env
  if [ ! -e .env.before-repair ]; then cp -p .env .env.before-repair; fi
  printf '%s\n%s\n' "$db" "$db" | docker compose exec -T db_postgres psql -U postgres -v ON_ERROR_STOP=1 -c '\password postgres' > /dev/null || stop "the database password was not changed."
  {
    printf '\n'
    printf '%s=%s\n' DB_PASSWORD "$db" REDIS_PASSWORD "$redis"
    # guard-conventions: allow printf is a shell builtin, so the value is in no process argument list
    printf 'CELERY_BROKER_URL=redis://:%s@redis:6379/1\n' "$redis"
    printf '%s=%s\n' CODE_EXECUTION_API_KEY "$sandbox" SANDBOX_API_KEY "$sandbox" PLUGIN_DAEMON_KEY "$daemon"
    printf '%s=%s\n' PLUGIN_DIFY_INNER_API_KEY "$inner" DIFY_AGENT_API_TOKEN "$token"
    printf '%s=%s\n' DIFY_AGENT_SERVER_SECRET_KEY "$server" DIFY_AGENT_LOCAL_SANDBOX_AUTH_TOKEN "$shell"
    printf '%s=%s\n' WEAVIATE_API_KEY "$weaviate" WEAVIATE_AUTHENTICATION_APIKEY_ALLOWED_KEYS "$weaviate"
    printf '%s\n' WEAVIATE_AUTHENTICATION_ANONYMOUS_ACCESS_ENABLED=false
    if [ "$own" = no ]; then printf 'INIT_PASSWORD=%s\n' "$init"; fi
  } >> .env
  echo "Written. Go on with step 4." )
```

4. **Only if your `SECRET_KEY` is the old published one**, or missing or empty on 0.6.13 to 1.14.0, replace it: `printf '\nSECRET_KEY=%s\n' "$(openssl rand -base64 42)" >> .env`. Signed-in sessions, personal access tokens and file links stop working, so sign in again. Dify says that stored system-level OAuth client credentials cannot be read after a change. Any other key you keep.
5. **Restart**, at least a minute after a start: `docker compose stop -t -1 weaviate`, then `docker compose stop` and `docker compose up -d`. Stopped within seconds of a start, Weaviate ended with exit code 2 in our runs.
6. **Check.** Run the check above with `after` until it gives 0. A file carried over from an older release also sets passwords for stores you do not run, and the check names them. Delete such a line only when no service of yours uses that store; otherwise give the store a new password. Then restart as step 5 says and run the check again. If you noted public port values, put them back and restart once more. Then sign in and open your apps.

If others could reach it while it held published values, treat what it holds as read and changed. Look for members, apps, plugins and API keys you do not know, make new app API keys, and change your model provider keys and every other credential stored in Dify.

For both:

- Console self-registration is off by default (`ALLOW_REGISTER=false`); leave it false for an invite-only console and add members by invitation. This governs ordinary self-registration AFTER setup: workspace invitations and the `/install` setup wizard always work regardless, so the protection for an unclaimed install is still `INIT_PASSWORD` plus claiming `/install` privately (above), not this switch.
- App API keys are created inside each app and sent as `Authorization: Bearer <key>` to the service API. They are not console accounts, so tightening console login does nothing for a leaked key. Dify's guidance: call the API from your backend only; a key in frontend code can be extracted.

## 4. Flowise

**Flowise reached end of life on 31 August 2026; its active feature development ceased on 29 July.** The maintainers' [announcement](https://github.com/FlowiseAI/Flowise/discussions/6727) of 13 August 2026 gives a code freeze on 29 July, the archive of the repository on 13 August and end of life on 31 August. It says that the npm packages and Docker images will be marked deprecated. The [repository README](https://github.com/FlowiseAI/Flowise#readme) says "Flowise has been archived". The last release is [3.1.4](https://github.com/FlowiseAI/Flowise/releases/tag/flowise@3.1.4), of 29 July 2026.

These advisories, published on 10 September 2026, give `<= 3.1.4` as affected and name no fixed version. Each title is quoted as published.

- critical, [GHSA-cffm-583c-vffr](https://github.com/FlowiseAI/Flowise/security/advisories/GHSA-cffm-583c-vffr): "Cross-IdP account takeover via email-only SSO matching"
- critical, [GHSA-vf3j-89vf-r697](https://github.com/FlowiseAI/Flowise/security/advisories/GHSA-vf3j-89vf-r697): "INVITED users auto-promoted via SSO email match (invite-token bypass)"
- high, [GHSA-rpcc-gw54-mfgx](https://github.com/FlowiseAI/Flowise/security/advisories/GHSA-rpcc-gw54-mfgx): "BullMQ dashboard `/admin/queues` is auth-only (no RBAC), exposing cross-tenant job payloads to every authenticated user"
- high, [GHSA-27w2-26m5-x82c](https://github.com/FlowiseAI/Flowise/security/advisories/GHSA-27w2-26m5-x82c): "Cross-Workspace Credential IDOR"
- high, [GHSA-jvx3-mjpw-r4gh](https://github.com/FlowiseAI/Flowise/security/advisories/GHSA-jvx3-mjpw-r4gh): "Missing authorization on Flowise upsert-history endpoints allows authenticated users and API keys to read and delete arbitrary document-store upsert history across workspaces"
- high, [GHSA-ppmg-4cx6-95hh](https://github.com/FlowiseAI/Flowise/security/advisories/GHSA-ppmg-4cx6-95hh): "Missing authorization on Flowise chat message routes allows low-privileged API keys to read and delete chat history"

Older advisories without a fixed version exist too, critical ones among them; we did not check whether a later release fixed them ([advisory list](https://github.com/FlowiseAI/Flowise/security/advisories)).

Do not start new use of Flowise. If you still run it:

- Do not let it be reached from outside. Bind it to loopback or to a private network that you control (section 1).
- Keep SSO sign-in off; the Organization Admin sees it under **SSO Config**.
- A chat widget on a public website reaches your instance from the visitor's browser, at the address given as `apiHost` ([embed page](https://github.com/FlowiseAI/FlowiseDocs/blob/32d7f0cc7929bbd9e592cbc8e7a69bb82625f418/en/using-flowise/embed.md)). Keeping Flowise private switches such a widget off; do not keep a port open for it, and remove `CORS_ORIGINS=*` and `IFRAME_ORIGINS=*` if you set them for it.
- Give accounts and API keys only to people you would trust with everything stored in it, and remove the rest.
- While you move, run 3.1.4 and nothing older: advisories of 31 August 2026, critical ones among them, give 3.1.3 and earlier as affected and 3.1.4 as the fix.
- Plan your move to another tool.

If it could be reached from outside, treat it as broken into. Take it off the network and look through its logs, accounts and flows for what you did not do. Put no new secret into it. Replace every secret that it held or could reach: at each provider for model keys, databases, mail and storage, and account passwords wherever else they are used. If you must go on using it until you have moved, set it up anew on a clean host from a clean image, with new secrets of its own.

At the end of your move, export what you need, revoke its API keys, stop the server, replace every credential stored in it, and then delete the old data.

If you run it already:

- From v3.0.1 onwards Flowise uses email-and-password accounts with JWTs in HTTP-only cookies. `FLOWISE_USERNAME` / `FLOWISE_PASSWORD` are documented as deprecated; the docs use them only to migrate an older instance into a new admin account. Register the admin account before anyone else can reach it.
- Set random values for `JWT_AUTH_TOKEN_SECRET`, `JWT_REFRESH_TOKEN_SECRET`, `EXPRESS_SESSION_SECRET` (default `flowise`), and `TOKEN_HASH_SECRET`; set `APP_URL` to the URL that your users open (default `http://localhost:3000`). `FLOWISE_SECRETKEY_OVERWRITE` sets the key that encrypts stored credentials; without it the key lives in a file under `SECRETKEY_PATH`.
- Prediction endpoints: a chatflow with no API key assigned is public to anyone who knows the chatflow ID. Create keys under **API Keys** (a `DefaultKey` is pre-created), assign one per chatflow, and give a key only to a backend that you control, which sends `Authorization: Bearer <key>`; the prediction API answers `401` without it.

## 5. Langflow

```
LANGFLOW_AUTO_LOGIN=false
LANGFLOW_SUPERUSER=REPLACE_WITH_ADMIN_USERNAME
LANGFLOW_SUPERUSER_PASSWORD=REPLACE_WITH_LONG_RANDOM_VALUE
LANGFLOW_SECRET_KEY=REPLACE_WITH_LONG_RANDOM_VALUE
```

- `LANGFLOW_AUTO_LOGIN` defaults to `False` in the Langflow 1.14.1 settings source, and the pinned official image Dockerfiles also set it to `false`. Langflow 1.12.6 defaulted it to `True`; the v1.13.0 release notes list `fix: disable automatic login by default` (PR 14993) and `docs: auto_login is false by default` (PR 15135). The 1.14.1 setting description says development branches enable it by default and official release packages and tags default to `False`; Langflow's authentication page says the same of release packages, source archives and Docker images; no published package was opened here. Auto-login bypasses authentication, so set it to `false` explicitly. The superuser password defaults to empty and is then required; set it to a long random value other than the rejected legacy default `langflow`. The username defaults to `langflow`.
- Upgrading an install that used auto-login: first set a strong password on its existing account. Then keep the same database, configuration directory and encryption key, set `LANGFLOW_SUPERUSER` to that account's name, and set `LANGFLOW_SUPERUSER_PASSWORD` to that password. Startup needs the variable, but does not overwrite a password you already set.
- Generate the key with `python3 -c "from secrets import token_urlsafe; print(f'LANGFLOW_SECRET_KEY={token_urlsafe(32)}')"`. An auto-generated key is documented as unsuitable for production.
- `LANGFLOW_NEW_USER_IS_ACTIVE` defaults to `False`, so a new account waits for superuser activation, but public signup is still OPEN by default (`ENABLE_SIGNUP` is `True`), letting inactive accounts accumulate; set `LANGFLOW_ENABLE_SIGNUP=false` to close registration outright and keep `LANGFLOW_NEW_USER_IS_ACTIVE=False` as the backstop.
- With auto-login off, API calls (`POST /api/v1/run/<flow-id>`) need a Langflow API key in the `x-api-key` header; create it under **Settings > Langflow API Keys**. Do not rely on the `langflow api-key` command here: in Langflow 1.14.1 it creates a key only when auto-login is on, and otherwise prints "Auto login is disabled. API keys cannot be created through the CLI." and stops. `LANGFLOW_SKIP_AUTH_AUTO_LOGIN` (default `false`) only applies when auto-login is on and is slated for removal; leave it alone.
- `LANGFLOW_HOST` defaults to `localhost`, which is right only when Langflow runs directly on the host behind a same-host proxy; INSIDE a bridged Docker container `localhost` binds the container's own loopback, so a host proxy hitting the published port reaches nothing. In a container set `LANGFLOW_HOST=0.0.0.0` and publish to host loopback (`127.0.0.1:7860:7860`, section 1). These `LANGFLOW_*` settings must also be injected into the container through Compose (`env_file:` or `environment:`), not merely written to a `.env` the app never reads. Version note: checked against Langflow 1.14.1 settings source; the container and Compose instructions are this guide's assessment, and the rolling documentation remains unversioned.

## 6. LibreChat

- The first registered account becomes the admin. Register it, then set `ALLOW_REGISTRATION=false` so nobody else can create an email account. For SSO-only operation, also set `ALLOW_EMAIL_LOGIN=false` and enable `ALLOW_SOCIAL_REGISTRATION=true` deliberately, with the provider's allowlist deciding who may exist.
- `ALLOW_SOCIAL_LOGIN=true` enables the OAuth2 providers (Apple, Discord, Facebook, GitHub, Google) and OIDC through `OPENID_ISSUER`, `OPENID_CLIENT_ID`, `OPENID_CLIENT_SECRET`, `OPENID_SESSION_SECRET`, `OPENID_SCOPE="openid profile email"`, `OPENID_CALLBACK_URL=/oauth/openid/callback`, optionally `OPENID_REQUIRED_ROLE`. The docs cover Keycloak, Authentik, Authelia, Auth0, Cognito, and Entra; with OIDC in place, set `ALLOW_EMAIL_LOGIN=false` and enforce MFA at the provider ([identity-providers.md](identity-providers.md), [oidc-integration.md](oidc-integration.md)).
- `CREDS_KEY` is a 32-byte key (64 hexadecimal characters) and `CREDS_IV` a 16-byte IV (32 hexadecimal characters); `JWT_SECRET` and `JWT_REFRESH_SECRET` are unique random values of at least 32 bytes each. The docs point to the Credentials Generator. The current `.env.example` leaves these blank (a missing value makes LibreChat bootstrap a random key, persisted only if it can write and keep its credentials file, otherwise process-local and lost on restart). LibreChat refuses to start if you paste a retired published `JWT_SECRET`/`JWT_REFRESH_SECRET` default. A retired `CREDS_KEY` or `CREDS_IV` only logs a warning, so check those yourself. Set your own permanent production values so the secrets are known, backed up, and stable across restarts.
- Set `DOMAIN_CLIENT` and `DOMAIN_SERVER` to the public `https://` URL. TLS comes from the fronting proxy (section 2).
- Set `ENFORCE_TWO_FACTOR_AUTHENTICATION=true` in `.env` (default `false`; LibreChat v0.8.9) to require two-factor authentication for every local and LDAP account. A user who has not enrolled then gets no session until they do. It does not cover OpenID, SAML or social sign-in, so enforce MFA at the provider for those. It is an environment variable, not a `librechat.yaml` key; give every replica the same value.

## 7. MFA and stored secrets

Only LibreChat documents instance-wide MFA enforcement, for local and LDAP accounts (section 6); for its OIDC and social sign-in, enforce MFA at the provider. For Dify and Langflow put the editor behind Cloudflare Access or an identity layer per [mfa.md](mfa.md). For Flowise, a fronting layer does not replace keeping it private (section 4). Langflow documents external JWT/JWKS identity integration, but on Langflow's open-source edition the fronting layer is the dependable path. Keep Flowise SSO sign-in off (section 4); its native SSO is for the Enterprise plan only. Every provider key pasted into these tools is a secret held by the tool; rotate any key that lived on an instance that was ever open ([secrets.md](secrets.md)); for Flowise, section 4 says which.

## 8. Contain what the builder can execute and reach

Authentication decides who gets in; it does not limit what a flow does once inside. All four run
custom code and outbound HTTP from the flow itself, so treat the editor as code-execution and SSRF
authority and contain it at the infrastructure layer, not with login alone:

- **Isolate the runtime**: one container or VM per builder, a non-root user, a read-only root
  filesystem where the tool supports it, and no host mount it does not need ([docker.md](docker.md)).
- **Default-deny egress**: permit only DNS and the provider APIs the flows actually call, and block
  the cloud metadata address so a flow cannot mint the instance's cloud credentials
  ([egress-metadata.md](egress-metadata.md)).
- **Keep each tool's own guards on**: Flowise's `HTTP_SECURITY_CHECK` and `CUSTOM_MCP_SECURITY_CHECK`
  (the docs warn that disabling the MCP check "allows arbitrary command execution"); LibreChat
  Actions' domain allowlist, which you must CONFIGURE (`actions.allowedDomains` in `librechat.yaml`); Dify's
  SSRF proxy in front of the code-sandbox and HTTP-request nodes. LibreChat Actions with
  `actions.allowedDomains` left unset block private targets through built-in SSRF checks but allow
  every other domain, and only once you set the allowlist are unlisted domains denied (listing a private
  destination needs an `allowedAddresses` entry with its exact host and port as well). Langflow's
  `LANGFLOW_ALLOW_CUSTOM_COMPONENTS=false` blocks user-written component code and registered built-in
  code components; set it where flow authors need neither. An HTTP allowlist is not containment
  of an arbitrary local tool, so pair it with the egress and isolation controls above.

## Verify

REASONED: following block; listener inventory, Dify publication and TCP reachability, editor/setup state, proxy transport and application authentication follow the cited Compose/daemon sources, Dify setup and API-key documentation, Flowise app/chatflow authentication, Langflow authentication and LibreChat authentication references. No container runtime, isolated network namespace, deployed editors, application keys or test identities are available. **REASONED Dify publication and port 5003 checks, not demonstrated:** the authoring host forbids opening listeners without an isolated network namespace, and has none; Docker is unavailable. With the default listener enabled and published, expect a successful outside TCP connection; after the section 1 override and recreation, expect no host publication and a refusal or timeout, with a successful same-host positive control as described below. These outcomes follow the pinned Compose publication and daemon startup condition, Docker [reset semantics](https://docs.docker.com/reference/compose-file/merge/#reset-value), and the [Publishers fields](https://docs.docker.com/reference/cli/docker/compose/ps/). The port 5003 probe tests TCP reachability, not debugging-key authentication. A successful connection proves exposure even if a later handshake would reject a key. Disabling the listener alone also cannot prove that Docker's publication was removed; check the merged Compose model and Publishers entries as well. The builder transport-reachability curl takes the builder's host name on a guarded `set --` line and refuses example.com, example.net, example.org and their subdomains; no live builder has answered it. The checks are now four fences, each ending with its own exit status: the host inventory (which refuses with status 2 when `ss` is not installed, and that refusal stops the whole fence, so its `docker compose ps` Compose listing does not run either), the outside TCP check of port 5003 with a positive control on a port you name, the builder transport note and the Dify key pair. The gate suite's bash -n and ShellCheck 0.11.0 passes cover their current form. Stub runs, with no network reached, in which each guard refusal exited 2, cover the host inventory, the Dify key pair, whose later changes are comment lines and its port, now 80, and the outside TCP check in its form before its non-ASCII refusal; for the builder transport note those runs covered its earlier form, which lowercased the host with `tr` before refusing reserved names. Those runs covered the host inventory before the comment on its `ss` refusal line, its only later change; the refusal message, commands and statuses are unchanged. The current outside TCP check also refuses an address that holds a non-ASCII character with status 2 before any request; no run of it is recorded here. The transport note's form that matches reserved names in any letter case through bash's `nocasematch` option instead of `tr`, before its non-ASCII refusal, is covered by stub runs on 2026-10-31 with curl stubs and no network. Those runs refused example.com, example.net, example.org and their subdomains in lower, upper and mixed case, each with no curl call, also with `tr` absent from PATH and under an inherited `nocasematch`, `readonly`, `declare -i` or `set -e`, and did not refuse a host name outside those domains. Under dash, which lacks bash's `shopt`, stub runs of that form refused reserved and other host names alike with status 2 and its message that the block needs bash, with no curl call. The current form also refuses a host name that holds a non-ASCII character with status 2 before any request; no run of it is recorded here.

```bash
(                                               # the whole block in one subshell, so one exit status covers every part of it
  command -v ss >/dev/null || { echo "ss is not installed here; not listing sockets"; exit 2; }   # the ruled message; this exit stops the whole block, so the docker compose ps listing below does not run either
  set -- 0                                      # the block's status so far: 3 (a command failed, inconclusive) outranks 0
  ss -tlnp ||                                   # read the whole list: app ports on 127.0.0.1; 80/443
                                                # public only where Dify's own nginx is the TLS edge.
                                                # A container port published by DNAT need not appear
                                                # here at all, so this list cannot clear 5003 by itself
    { echo "ss -tlnp exit $?: the listener inventory failed; inconclusive"; set -- 3; }
  # REASONED Dify publication check: the authoring host forbids opening listeners without an isolated
  # network namespace, and has none; Docker is unavailable. Base: expect PublishedPort 5003 on
  # plugin_daemon; after !reset and recreation: no host mapping. See the Compose and ps sources.
  docker compose ps --format json ||            # run in dify/docker: no Publishers entry on the
                                                # plugin_daemon service may map it to a host port.
                                                # Read the entries rather than the array's length:
                                                # a merely exposed container port can appear too. A grep for
                                                # "published" cannot say which service published it
    { echo "docker compose ps exit $?: the Compose service list failed (run it in dify/docker); inconclusive"; set -- 3; }
  echo "block exit $1; unclassified observation: read every listener and every Publishers entry above yourself, because this block classifies neither"
  exit "$1"
)
```

```bash
# REASONED: Dify TCP check: the authoring host forbids opening listeners without an isolated network
# namespace, and has none; Docker is unavailable. Default enabled/published: expect connection success;
# section 1 override and recreation: refusal/timeout with the positive control succeeding.
# See the pinned Compose publication and daemon startup sources.
# Run this block from an outside network. Give it your address and a port you know is open there, such as 443
# where your TLS edge is this address. It exits 1 if port 5003 accepts a connection, 3 if that positive control
# fails or nc fails on 5003 with no output, and otherwise 0, leaving nc's 5003 line to you.
(                                               # a subshell, so your own script arguments are untouched
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_PUBLIC_IP' 'REPLACE_WITH_AN_OPEN_PORT'   # your address, then a port you know is open on it: replace inside the quotes, keeping them
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 2 ] || { echo "the set -- line needs exactly 2 values; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the address holds a non-ASCII character: give an ASCII IP address or the host's punycode (xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    *REPLACE_WITH_*|*YOUR_PUBLIC_IP*|"") echo "substitute your own address on the set -- line above; not probing"; exit 2 ;;
  esac
  case "$2" in
    ""|*[!0123456789]*) echo "substitute a port you know is open on your address, in digits, as the second value on the set -- line above; not probing"; exit 2 ;;
  esac
  set -- "$1" "$2" "$(if nc -vz -w 3 "$1" 5003 2>&1; then printf '\n0'; else printf '\n%s' "$?"; fi)"   # from an outside network, and the authority here:
                                                # EXPOSE_PLUGIN_DEBUGGING_PORT can move it, so the ps output above is the authority on which port to probe
  set -- "$1" "$2" "${3##*$'\n'}" "${3%$'\n'*}" # your address, the control port, nc's exit status, then what it printed
  printf '%s' "$4"
  # a refusal or timeout from YOUR address is the pass ONLY if your packets reach the host at all: as a
  # positive control, this block runs nc -vz -w 3 against the same address on the port you named as open
  # (443 only where your TLS edge is this address), which must succeed. If the control also times out the path is filtered and the 5003 result is
  # inconclusive (the port could still be open from another network). A local error, an unsupported
  # option (BusyBox netcat rejects -v), or exit 1 with no output is inconclusive: nothing reached the network
  set -- "$1" "$2" "$3" "$4" "$(if nc -vz -w 3 "$1" "$2" 2>&1; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "$3" "$4" "${5##*$'\n'}" "${5%$'\n'*}"   # then the positive control's exit status and what it printed
  printf '%s' "$6"
  case "$3:$5" in
    0:*) echo "FINDING: port 5003 accepted a TCP connection from here, which proves exposure; block exit 1"; exit 1 ;;
    *:0) ;;
    *) echo "nc exit $5 on the port $2 positive control, so the path may be filtered and the 5003 result is inconclusive; block exit 3"; exit 3 ;;
  esac
  if [ -n "$4" ]; then
    echo "block exit 0; the 5003 line above passes only if it reports a refusal or timeout reaching your address, so read it yourself"
    exit 0
  fi
  echo "nc exit $3 with no output for 5003: nothing reached the network; inconclusive; block exit 3"
  exit 3
)
```

REASONED: Flowise is at end of life and should have no public host name at all (section 4): for it, any answer from outside is a finding, whatever exit status the block below gives. Also try `http://HOST:3000/` (or the PORT you set) from another network; an answer there is a finding too.

```bash
# REASONED: builder transport reachability follows the cited Dify setup, Flowise, Langflow and LibreChat
# authentication references; no deployed editors are available here.
# The curls below observe TRANSPORT and status; they cannot by themselves prove APPLICATION auth,
# because a reverse proxy in front of the app can return the same codes (or forward to an
# unauthenticated backend once its own check passes), and curl follows HTTP redirects but does not run a
# SPA's client-side login routing. Attribute an app-layer result by probing the BACKEND directly on its
# loopback address (section 1; the separate fronting proxy is out of the path, but see the Dify nginx caveat below) and confirm the editor/setup state in a browser.
# Each curl disables client proxies (--noproxy '*'), is bounded, -g-guards substituted values, and
# prints the exit code. Run each before and after locking down.
#
# Editor/console and Dify /install: confirm in a FRESH, UNAUTHENTICATED BROWSER SESSION, not by status
# code - all four are SPAs serving the same 200 + HTML shell logged in or not, so a curl of / cannot
# tell an open editor from a login page and it discards the /install form you must read. In the browser,
# an unauthenticated editor visit must land on a login route, and /install on your Dify host must
# show "already set up" or redirect to login, NEVER an open create-admin form (an open form means the
# first visitor owns the instance). The curl below is only a transport-reachability note, so this
# block exits 3 if it fails and otherwise 0:
(                                       # a subshell, so your own script arguments are untouched
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_BUILDER_HOST'   # the builder's public host name, no scheme, user name, port, path, query, fragment, percent sign or trailing dot: replace inside the quotes, keeping them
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
  if curl -q -g -sS -L --proto-redir '=https' --noproxy '*' --connect-timeout 5 --max-time 15 \
    -o /dev/null -w 'builder final=%{http_code} url=%{url_effective} exit=%{exitcode}\n' "https://$1/"; then
    echo "block exit 0; unclassified observation: the final code and URL are a transport note only, so judge the editor and /install in a fresh, unauthenticated browser session yourself"
    exit 0
  else
    echo "curl exit $?: the builder did not answer over HTTPS; inconclusive; block exit 3"
    exit 3
  fi
)
```

```bash
# REASONED: application API authentication follows the cited Dify API-key, Flowise and Langflow
# authentication references; no deployed apps or application keys are available here.
# App API auth, tested against the app on its LOOPBACK address so your fronting reverse proxy (section 2)
# is out of the path, one MATCHED pair per app: WITHOUT the key expect that app's OWN rejection, WITH a
# valid key expect a 2xx returning real output (the positive control). Note for Dify: 127.0.0.1:80 is
# Dify's OWN bundled nginx (section 3; change the port in both curls if you moved it), which forwards /v1 to the api service - part of Dify, not a separate fronting
# proxy, but to attribute a result strictly to the api service, probe it on the Compose network instead
# (docker compose exec api curl http://localhost:5001/v1/parameters ...). The pair below shows the body
# so you can read the evidence, and the guard refuses while a placeholder remains. WITHOUT the key Dify
# returns 401 with a message like "Authorization header must be provided and start with 'Bearer'"; a 400
# app_unavailable instead means the app is unavailable or misconfigured (the token identifies the app),
# not that the endpoint is open. WITH a valid app key, 200 returning the app's parameters JSON.
# This block exits 1 for a 2xx without the key, 0 for a 401 without the key and a 2xx with it, and
# otherwise 3.
(
  trap - DEBUG RETURN ERR  # assumes a clean shell (CONTRIBUTING rule 7): no inherited DEBUG trap, extdebug, function or alias
  # The app key you substitute on the set -- line enters shell history.
  # Use a short-lived key or clear that history line afterward.
  # Stdin closes the argv channel only: it does not hide the key from set -x
  # tracing or your own account's view of the process.
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_DIFY_APP_KEY'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "the set -- line needs exactly 1 value; not probing"; exit 2; }
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the Dify app key, value 1, a token that its own case checks for the placeholder, emptiness and control characters and that reaches curl only on stdin as an Authorization header through -H @-, never in a host name or URL
  case "$1" in *REPLACE_WITH_*|""|*[[:cntrl:]]*) echo "substitute the Dify app key on the set -- line above; not probing"; exit 2 ;; esac
  set -- "$1" "$(if curl -q -g -sS -w '\ndify no-key=%{http_code} exit=%{exitcode}\n' --noproxy '*' --connect-timeout 5 --max-time 15 http://127.0.0.1:80/v1/parameters; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "${2##*$'\n'}" "${2%$'\n'*}"          # the key, curl's exit status, then the body and its no-key= line
  printf '%s' "$3"
  set -- "$1" "$2" "${3##*no-key=}"                 # the key, curl's exit status, then the text after no-key=
  set -- "$1" "$2" "${3%% *}"                       # the key, curl's exit status, then the HTTP code
  set -- "$1" "$2" "$3" "$(if printf 'Authorization: Bearer %s\n' "$1" | curl -q -g -sS -w '\ndify with-key=%{http_code} exit=%{exitcode}\n' --noproxy '*' --connect-timeout 5 --max-time 15 -H @- http://127.0.0.1:80/v1/parameters; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "$3" "${4##*$'\n'}" "${4%$'\n'*}"   # then curl's exit status with the key, and the body and its with-key= line
  printf '%s' "$5"
  set -- "$1" "$2" "$3" "$4" "${5##*with-key=}"
  set -- "$1" "$2" "$3" "$4" "${5%% *}"             # the key, then the exit status and HTTP code without the key and with it
  case "$2:$3" in
    0:2??) echo "FINDING: /v1/parameters answered $3 without the key, so the endpoint is open; block exit 1; read the two bodies above yourself"; exit 1 ;;
  esac
  case "$2:$3:$4:$5" in
    0:401:0:2??) echo "block exit 0; Dify refused the request without the key and answered it with the key, so read the two bodies above yourself"; exit 0 ;;
  esac
  case "$2:$3" in
    0:400) echo "HTTP 400 without the key, which with app_unavailable means the app is unavailable or misconfigured, not that the endpoint is open; inconclusive" ;;
    0:401) ;;
    0:*) echo "HTTP $3 without the key is neither Dify's 401 nor a 2xx finding; inconclusive" ;;
    *) echo "curl exit $2: the request without the key failed; inconclusive" ;;
  esac
  case "$4:$5" in
    0:2??) ;;
    0:*) echo "HTTP $5 with the key, so the positive control failed; inconclusive" ;;
    *) echo "curl exit $4: the request with the key failed, so the positive control failed; inconclusive" ;;
  esac
  echo "block exit 3; read the two bodies above yourself"
  exit 3
)
# Repeat the same guarded, paired pattern for Flowise (POST http://127.0.0.1:3000/api/v1/prediction/<id>
# on a chatflow you ASSIGNED a key to - a keyless chatflow is public by design - key in an
# 'Authorization: Bearer' header) and Langflow (POST http://127.0.0.1:7860/api/v1/run/<id>, key in the
# 'x-api-key' header), each with a JSON body, expecting the app's own rejection without the key and a
# real 2xx with it. A transport error (exit != 0), a validation error, or a redirect is inconclusive,
# never a pass.
```

## Common mistakes

- Starting Dify without `INIT_PASSWORD` on a reachable host: the first visitor to `/install` owns the instance.
- Starting Dify with the short `.env.example` alone: every published service default is then live.
- Running Langflow with `LANGFLOW_AUTO_LOGIN=True`, which bypasses authentication: Langflow 1.12.6 defaulted to it, while the 1.14.1 settings source defaults it to `False` and the pinned official image Dockerfiles set it to `false`.
- A Flowise chatflow with no API key assigned: the prediction API is public to anyone with the ID.
- Leaving LibreChat registration open after the admin exists, or running with unset or placeholder `CREDS_KEY`/`JWT_SECRET` instead of your own permanent values.

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- Dify 1.14.1 release notes, on the public default `SECRET_KEY` (checked December 2026): https://github.com/langgenius/dify/releases/tag/1.14.1
- Dify 1.17.1 release notes, on the staged upgrade of the bundled Weaviate and on stopping it (checked December 2026): https://github.com/langgenius/dify/releases/tag/1.17.1
- Dify 1.14.0 environment example, the last release that shipped a fixed `SECRET_KEY` (checked December 2026): https://github.com/langgenius/dify/blob/1.14.0/docker/.env.example#L101-L104
- Dify Docker Compose deployment (setup at `/install`): https://docs.dify.ai/en/self-host/deploy/quick-start/docker-compose
- Dify environment variables (`SECRET_KEY`, `INIT_PASSWORD`, `CONSOLE_API_URL`, `CONSOLE_WEB_URL`, `APP_WEB_URL`): https://docs.dify.ai/en/self-host/deploy/configuration/environments
- Dify 1.21.1, tag commit 08a0c35ed107b59bcab589e9bef4e2e77f081825, environment files (short `.env.example`, published defaults, `INIT_PASSWORD` and `SECRET_KEY`; checked December 2026). Dify 1.21.1 environment sources (1 of 8): https://github.com/langgenius/dify/blob/1.21.1/docker/envs/core-services/api.defaults#L85-L86 ; https://github.com/langgenius/dify/blob/1.21.1/docker/envs/core-services/plugin-daemon.defaults#L72 ; https://github.com/langgenius/dify/blob/1.21.1/docker/envs/infrastructure/nginx.defaults#L7. Dify 1.21.1 environment sources (2 of 8): https://github.com/langgenius/dify/blob/1.21.1/docker/envs/infrastructure/nginx.defaults#L12 ; https://github.com/langgenius/dify/blob/1.21.1/docker/.env.example#L1-L15 ; https://github.com/langgenius/dify/blob/1.21.1/docker/.env.example#L1-L6 ; https://github.com/langgenius/dify/blob/1.21.1/docker/envs/security.env.example#L42. Dify 1.21.1 environment sources (3 of 8): https://github.com/langgenius/dify/blob/1.21.1/docker/envs/security.env.example#L39-L40 ; https://github.com/langgenius/dify/blob/1.21.1/docker/envs/core-services/api-worker.defaults#L57 ; https://github.com/langgenius/dify/blob/1.21.1/docker/envs/databases/db-postgres.defaults#L8. Dify 1.21.1 environment sources (4 of 8): https://github.com/langgenius/dify/blob/1.21.1/docker/envs/databases/redis.defaults#L8 ; https://github.com/langgenius/dify/blob/1.21.1/docker/envs/core-services/api.defaults#L58 ; https://github.com/langgenius/dify/blob/1.21.1/docker/envs/security.env.example#L25. Dify 1.21.1 environment sources (5 of 8): https://github.com/langgenius/dify/blob/1.21.1/docker/envs/core-services/sandbox.defaults#L11 ; https://github.com/langgenius/dify/blob/1.21.1/docker/envs/core-services/plugin-daemon.defaults#L69 ; https://github.com/langgenius/dify/blob/1.21.1/docker/envs/core-services/plugin-daemon.defaults#L81. Dify 1.21.1 environment sources (6 of 8): https://github.com/langgenius/dify/blob/1.21.1/docker/envs/core-services/dify-agent.defaults#L9 ; https://github.com/langgenius/dify/blob/1.21.1/docker/envs/core-services/dify-agent.defaults#L144 ; https://github.com/langgenius/dify/blob/1.21.1/docker/.env.example#L13-L15. Dify 1.21.1 environment sources (7 of 8): https://github.com/langgenius/dify/blob/1.21.1/docker/.env.example#L11 ; https://github.com/langgenius/dify/blob/1.21.1/docker/envs/vectorstores/weaviate.defaults#L7-L12 ; https://github.com/langgenius/dify/blob/1.21.1/docker/envs/vectorstores/weaviate.defaults#L24. Dify 1.21.1 environment sources (8 of 8): https://github.com/langgenius/dify/blob/1.21.1/docker/envs/core-services/api-worker.defaults#L466-L467 ; https://github.com/langgenius/dify/blob/1.21.1/docker/envs/core-services/sandbox.defaults#L5-L6
- Docker packet filtering and firewalls (published ports bypass UFW): https://docs.docker.com/engine/network/packet-filtering-firewalls/
- Dify 1.21.1 certbot README and nginx templates (HTTPS steps, no redirect; checked December 2026). Dify 1.21.1 TLS sources: https://github.com/langgenius/dify/blob/1.21.1/docker/certbot/README.md#L7-L34 ; https://github.com/langgenius/dify/blob/1.21.1/docker/nginx/conf.d/default.conf.template ; https://github.com/langgenius/dify/blob/1.21.1/docker/nginx/https.conf.template
- Dify API keys (Bearer, backend-only): https://docs.dify.ai/en/api-reference/guides/get-started
- Flowise end of life, the maintainers' announcement (discussion, checked December 2026): https://github.com/FlowiseAI/Flowise/discussions/6727
- Flowise README of the archived repository (default branch, checked December 2026): https://github.com/FlowiseAI/Flowise#readme
- Flowise advisory list, read against flowise@3.1.4 (checked December 2026): https://github.com/FlowiseAI/Flowise/security/advisories
- Flowise release 3.1.4, the last (checked December 2026): https://github.com/FlowiseAI/Flowise/releases/tag/flowise@3.1.4
- Flowise advisory GHSA-vcwp-f9rq-3887 (31 August 2026, fixed in flowise@3.1.4; checked December 2026): https://github.com/FlowiseAI/Flowise/security/advisories/GHSA-vcwp-f9rq-3887
- Flowise advisory GHSA-x7x8-95gh-42xm (31 August 2026, fixed in flowise@3.1.4; checked December 2026): https://github.com/FlowiseAI/Flowise/security/advisories/GHSA-x7x8-95gh-42xm
- Flowise advisory GHSA-pwfj-wh95-7mwp (31 August 2026, fixed in flowise@3.1.4; checked December 2026): https://github.com/FlowiseAI/Flowise/security/advisories/GHSA-pwfj-wh95-7mwp
- Flowise advisory GHSA-hx55-h48h-7rw9 (31 August 2026, fixed in flowise@3.1.4; checked December 2026): https://github.com/FlowiseAI/Flowise/security/advisories/GHSA-hx55-h48h-7rw9
- Flowise advisory GHSA-cffm-583c-vffr (for flowise@3.1.4; checked December 2026): https://github.com/FlowiseAI/Flowise/security/advisories/GHSA-cffm-583c-vffr
- Flowise advisory GHSA-vf3j-89vf-r697 (for flowise@3.1.4; checked December 2026): https://github.com/FlowiseAI/Flowise/security/advisories/GHSA-vf3j-89vf-r697
- Flowise advisory GHSA-rpcc-gw54-mfgx (for flowise@3.1.4; checked December 2026): https://github.com/FlowiseAI/Flowise/security/advisories/GHSA-rpcc-gw54-mfgx
- Flowise advisory GHSA-27w2-26m5-x82c (for flowise@3.1.4; checked December 2026): https://github.com/FlowiseAI/Flowise/security/advisories/GHSA-27w2-26m5-x82c
- Flowise advisory GHSA-jvx3-mjpw-r4gh (for flowise@3.1.4; checked December 2026): https://github.com/FlowiseAI/Flowise/security/advisories/GHSA-jvx3-mjpw-r4gh
- Flowise advisory GHSA-ppmg-4cx6-95hh (for flowise@3.1.4; checked December 2026): https://github.com/FlowiseAI/Flowise/security/advisories/GHSA-ppmg-4cx6-95hh
- Flowise app-level authentication (v3.0.1 accounts, deprecated username/password, JWT secrets; at commit 32d7f0cc; checked December 2026): https://github.com/FlowiseAI/FlowiseDocs/blob/32d7f0cc7929bbd9e592cbc8e7a69bb82625f418/en/configuration/authorization/app-level.md
- Flowise chatflow-level API keys (at commit 32d7f0cc; checked December 2026): https://github.com/FlowiseAI/FlowiseDocs/blob/32d7f0cc7929bbd9e592cbc8e7a69bb82625f418/en/configuration/authorization/chatflow-level.md
- Flowise environment variables (`PORT`, `FLOWISE_SECRETKEY_OVERWRITE`; at commit 32d7f0cc; checked December 2026): https://github.com/FlowiseAI/FlowiseDocs/blob/32d7f0cc7929bbd9e592cbc8e7a69bb82625f418/en/configuration/environment-variables.md
- Flowise chat widget, its `apiHost` (at commit 32d7f0cc; checked December 2026): https://github.com/FlowiseAI/FlowiseDocs/blob/32d7f0cc7929bbd9e592cbc8e7a69bb82625f418/en/using-flowise/embed.md
- Flowise SSO (Enterprise-plan only; at commit 32d7f0cc; checked December 2026): https://github.com/FlowiseAI/FlowiseDocs/blob/32d7f0cc7929bbd9e592cbc8e7a69bb82625f418/en/configuration/sso.md
- Flowise prediction API key check at flowise@3.1.4 (401 without key): https://github.com/FlowiseAI/Flowise/blob/flowise@3.1.4/packages/server/src/utils/validateKey.ts#L12-L23 ; https://github.com/FlowiseAI/Flowise/blob/flowise@3.1.4/packages/server/src/utils/buildChatflow.ts#L1029-L1035
- Flowise Compose at flowise@3.1.4 (publishes `${PORT}:${PORT}`; checked December 2026): https://github.com/FlowiseAI/Flowise/blob/flowise@3.1.4/docker/docker-compose.yml#L154-L155
- Langflow example Compose (publishes `7860:7860` and PostgreSQL `5432:5432`): https://github.com/langflow-ai/langflow/blob/c6dbca308dc85526d5cecb31211821ec4f5e1d05/docker_example/docker-compose.yml
- LibreChat v0.8.9 Compose (publishes `${PORT}:${PORT}` and the admin panel; extended via a docker-compose.override.yaml; checked December 2026). LibreChat v0.8.9 Compose sources: https://github.com/LibreChat-AI/LibreChat/blob/v0.8.9/docker-compose.yml#L7-L8 ; https://github.com/LibreChat-AI/LibreChat/blob/v0.8.9/docker-compose.yml#L43-L44
- Langflow API keys and authentication: https://docs.langflow.org/api-keys-and-authentication
- Langflow environment variables (`LANGFLOW_HOST`, `LANGFLOW_PORT`, SSL files): https://docs.langflow.org/environment-variables
- Langflow 1.14.1 server defaults (checked December 2026): https://github.com/langflow-ai/langflow/blob/v1.14.1/src/lfx/src/lfx/services/settings/groups/server.py#L21-L24
- Langflow 1.14.1 server tls (checked December 2026): https://github.com/langflow-ai/langflow/blob/v1.14.1/src/lfx/src/lfx/services/settings/groups/server.py#L45-L48
- Langflow 1.14.1 auth auto (checked December 2026): https://github.com/langflow-ai/langflow/blob/v1.14.1/src/lfx/src/lfx/services/settings/auth.py#L97-L108
- Langflow 1.14.1 auth cookies (checked December 2026): https://github.com/langflow-ai/langflow/blob/v1.14.1/src/lfx/src/lfx/services/settings/auth.py#L137-L150
- Langflow 1.14.1 constants (checked December 2026): https://github.com/langflow-ai/langflow/blob/v1.14.1/src/lfx/src/lfx/services/settings/constants.py#L3-L6
- Langflow 1.14.1 image (checked December 2026): https://github.com/langflow-ai/langflow/blob/v1.14.1/docker/build_and_push.Dockerfile#L240-L241
- Langflow 1.14.1 backend image (checked December 2026): https://github.com/langflow-ai/langflow/blob/v1.14.1/docker/build_and_push_backend.Dockerfile#L143-L147
- Langflow 1.14.1 ep image (checked December 2026): https://github.com/langflow-ai/langflow/blob/v1.14.1/docker/build_and_push_ep.Dockerfile#L169-L174
- Langflow 1.14.1 prefix (checked December 2026): https://github.com/langflow-ai/langflow/blob/v1.14.1/src/lfx/src/lfx/services/settings/base.py#L90-L119
- Langflow 1.14.1 tls wiring (checked December 2026): <https://github.com/langflow-ai/langflow/blob/v1.14.1/src/backend/base/langflow/__main__.py#L608-L611>
- Langflow 1.14.1 tls uvicorn (checked December 2026): <https://github.com/langflow-ai/langflow/blob/v1.14.1/src/backend/base/langflow/__main__.py#L280-L300>
- Langflow 1.14.1 tls gunicorn (checked December 2026): <https://github.com/langflow-ai/langflow/blob/v1.14.1/src/backend/base/langflow/__main__.py#L727-L747>
- Langflow 1.14.1 password (checked December 2026): https://github.com/langflow-ai/langflow/blob/v1.14.1/src/backend/base/langflow/services/utils.py#L244-L263
- Langflow 1.14.1 auth prefix (checked December 2026): https://github.com/langflow-ai/langflow/blob/v1.14.1/src/lfx/src/lfx/services/settings/auth.py#L353
- Langflow 1.14.1 auth settings class (checked December 2026): https://github.com/langflow-ai/langflow/blob/v1.14.1/src/lfx/src/lfx/services/settings/auth.py#L49
- Langflow 1.14.1 platform (checked December 2026): <https://github.com/langflow-ai/langflow/blob/v1.14.1/src/backend/base/langflow/__main__.py#L228-L233>
- Langflow 1.14.1 uvicorn branch (checked December 2026): <https://github.com/langflow-ai/langflow/blob/v1.14.1/src/backend/base/langflow/__main__.py#L676-L726>
- Langflow 1.14.1 auto-login branch (checked December 2026): https://github.com/langflow-ai/langflow/blob/v1.14.1/src/backend/base/langflow/services/utils.py#L164-L238
- Langflow 1.14.1 `api-key` command refusal with auto-login off (checked December 2026): <https://github.com/langflow-ai/langflow/blob/v1.14.1/src/backend/base/langflow/__main__.py#L2074-L2077>
- Langflow 1.12.6 auth auto, the earlier `AUTO_LOGIN` default `True` (checked December 2026): https://github.com/langflow-ai/langflow/blob/v1.12.6/src/lfx/src/lfx/services/settings/auth.py#L96-L104
- Langflow v1.13.0 release notes (`fix: disable automatic login by default`, PR 14993; `docs: auto_login is false by default`, PR 15135; checked December 2026): https://github.com/langflow-ai/langflow/releases/tag/v1.13.0
- Langflow production best practices (`LANGFLOW_SECRET_KEY` preflight): https://docs.langflow.org/deployment-prod-best-practices
- Langflow security model (the editor runs arbitrary Python with host/filesystem/network access): https://docs.langflow.org/security
- Langflow authentication overview (external identity, JWT/JWKS validation): https://docs.langflow.org/authentication-overview
- LibreChat `.env` reference: https://www.librechat.ai/docs/configuration/dotenv
- LibreChat authentication system (two-factor enforcement for local and LDAP accounts; checked December 2026): https://www.librechat.ai/docs/configuration/authentication
- LibreChat OAuth2 and OIDC overview: https://www.librechat.ai/docs/configuration/authentication/OAuth2-OIDC
- LibreChat Keycloak setup (`OPENID_*` variables): https://www.librechat.ai/docs/configuration/authentication/OAuth2-OIDC/keycloak
- LibreChat Docker install (port 3080, first account is admin): https://www.librechat.ai/docs/local/docker
- LibreChat nginx and TLS: https://www.librechat.ai/docs/remote/nginx
- LibreChat Actions (domain allowlist, built-in SSRF checks): https://www.librechat.ai/docs/configuration/librechat_yaml/object_structure/actions
- LibreChat v0.8.9 `.env.example` (`ENFORCE_TWO_FACTOR_AUTHENTICATION`; checked December 2026): https://github.com/LibreChat-AI/LibreChat/blob/v0.8.9/.env.example#L994-L998
- Docker Compose merge rules (sequences merge rather than replace; the `!reset` tag): https://docs.docker.com/reference/compose-file/merge/
- Docker Compose pinned merge source (ports list merge; checked October 2026): https://github.com/docker/docs/blob/31d174d090fd7111ca2199ed54a3978e0d4ac74d/content/reference/compose-file/merge.md#L103-L115
- Docker Compose pinned merge source (`!reset`; checked October 2026): https://github.com/docker/docs/blob/31d174d090fd7111ca2199ed54a3978e0d4ac74d/content/reference/compose-file/merge.md#L142-L151
- Docker Compose pinned merge source (`!override`; checked October 2026): https://github.com/docker/docs/blob/31d174d090fd7111ca2199ed54a3978e0d4ac74d/content/reference/compose-file/merge.md#L184-L220
- Docker Compose v2.24.3 go.mod (compose-go rc.2; checked October 2026): https://github.com/docker/compose/blob/v2.24.3/go.mod#L9
- Docker Compose v2.24.4 go.mod (compose-go rc.3; checked October 2026): https://github.com/docker/compose/blob/v2.24.4/go.mod#L9
- Docker Compose v2.24.4 release note (compose-go bump for merge issues; checked October 2026): https://github.com/docker/compose/releases/tag/v2.24.4
- compose-go v2.0.0-rc.2 loader (`!reset`; checked October 2026): https://github.com/compose-spec/compose-go/blob/v2.0.0-rc.2/loader/null.go#L41-L46
- compose-go v2.0.0-rc.3 loader (`!reset` and `!override`; checked October 2026): https://github.com/compose-spec/compose-go/blob/v2.0.0-rc.3/loader/reset.go#L41-L50
- Dify 1.21.1 Compose file (which services publish ports, daemon image, data folders, SSRF proxy; checked December 2026). Dify 1.21.1 Compose sources (1 of 3): https://github.com/langgenius/dify/blob/1.21.1/docker/docker-compose.yaml#L747-L749 ; https://github.com/langgenius/dify/blob/1.21.1/docker/docker-compose.yaml#L600-L602 ; https://github.com/langgenius/dify/blob/1.21.1/docker/docker-compose.yaml#L787 ; https://github.com/langgenius/dify/blob/1.21.1/docker/docker-compose.yaml#L577-L602. Dify 1.21.1 Compose sources (2 of 3): https://github.com/langgenius/dify/blob/1.21.1/docker/docker-compose.yaml#L467 ; https://github.com/langgenius/dify/blob/1.21.1/docker/docker-compose.yaml#L496 ; https://github.com/langgenius/dify/blob/1.21.1/docker/docker-compose.yaml#L513 ; https://github.com/langgenius/dify/blob/1.21.1/docker/docker-compose.yaml#L765. Dify 1.21.1 Compose sources (3 of 3): https://github.com/langgenius/dify/blob/1.21.1/docker/docker-compose.yaml#L675-L694
- Dify plugin daemon 0.6.17 (TCP listener and newline framing). Dify plugin daemon 0.6.17 TCP listener and newline framing sources: https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/internal/core/debugging_runtime/server.go#L109-L134 ; https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/internal/core/debugging_runtime/codec.go#L14-L49. Dify plugin daemon 0.6.17 source for each decoded line passed to the message handler: https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/internal/core/debugging_runtime/hooks.go#L132-L153 ; the asset check: https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/internal/core/debugging_runtime/runtime_intialization_handlers.go#L44-L75
- Dify plugin daemon 0.6.17 (handshake lookup, invalid-key rejection and connection handling). Dify plugin daemon 0.6.17 sources (1 of 2): https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/internal/core/debugging_runtime/runtime_intialization_handlers.go#L18-L42 ; https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/internal/core/debugging_runtime/hooks.go#L51-L90. Dify plugin daemon 0.6.17 sources (2 of 2): https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/internal/core/debugging_runtime/hooks.go#L158-L248. Dify plugin daemon 0.6.17 source for the refusal before the handshake: https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/internal/core/debugging_runtime/hooks.go#L181-L187
- Dify plugin daemon 0.6.10 (pre-handshake dispatch, declaration storage and exact asset accounting). Dify plugin daemon 0.6.10 sources (1 of 2): https://github.com/langgenius/dify-plugin-daemon/blob/1310a18b2f6bc6f18768a0a6265484830891433c/internal/core/debugging_runtime/hooks.go#L158-L237 ; https://github.com/langgenius/dify-plugin-daemon/blob/1310a18b2f6bc6f18768a0a6265484830891433c/internal/core/debugging_runtime/runtime_intialization_handlers.go#L44-L75. Dify plugin daemon 0.6.10 sources (2 of 2): https://github.com/langgenius/dify-plugin-daemon/blob/1310a18b2f6bc6f18768a0a6265484830891433c/internal/core/debugging_runtime/runtime_intialization_handlers.go#L139-L183
- Dify plugin daemon 0.6.17 (key generation, Redis mappings, expiry refresh and lookup): https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/internal/service/debugging_service/connection_key.go#L23-L123 ; https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/pkg/utils/cache/redis.go#L209-L231
- Dify plugin daemon 0.6.17 (remote installation, invocation transport and request data). Dify plugin daemon 0.6.17 sources (1 of 2): https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/internal/service/install_service/controlpanel.go#L50-L85 ; https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/internal/core/debugging_runtime/io.go#L18-L68 ; https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/pkg/entities/requests/tool.go#L27-L36. Dify plugin daemon 0.6.17 sources (2 of 2): https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/pkg/entities/requests/model.go#L9-L35
- Dify plugin daemon 0.6.17 (enable switch, startup and debugging-key route): https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/internal/types/app/config.go#L102-L107 ; https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/internal/core/control_panel/watch_dog.go#L32-L46 ; https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/internal/server/http_server.go#L132-L136
- Dify 1.21.1 server code (debugging-key route and its checks, permission defaults and change, setup and login checks, `INIT_PASSWORD` limit, model, trigger and auto-upgrade routes; checked December 2026). Dify 1.21.1 server sources (1 of 12): https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/plugin.py#L590-L609 ; https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/wraps.py#L400-L413 ; https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/wraps.py#L118-L130. Dify 1.21.1 server sources (2 of 12): https://github.com/langgenius/dify/blob/1.21.1/api/libs/login.py#L57-L69 ; https://github.com/langgenius/dify/blob/1.21.1/api/libs/login.py#L162-L179 ; <https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/__init__.py#L14-L49>. Dify 1.21.1 server sources (3 of 12): https://github.com/langgenius/dify/blob/1.21.1/api/services/plugin/plugin_permission_service.py#L17-L31 ; https://github.com/langgenius/dify/blob/1.21.1/api/controllers/common/wraps.py#L13-L35 ; <https://github.com/langgenius/dify/blob/1.21.1/api/configs/enterprise/__init__.py#L38-L41>. Dify 1.21.1 server sources (4 of 12): https://github.com/langgenius/dify/blob/1.21.1/api/models/account.py#L322-L326 ; https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/plugin.py#L1134-L1155 ; https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/plugin.py#L193-L195. Dify 1.21.1 server sources (5 of 12): https://github.com/langgenius/dify/blob/1.21.1/api/services/plugin/plugin_permission_service.py#L39-L61 ; https://github.com/langgenius/dify/blob/1.21.1/api/models/account.py#L116-L119 ; https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/models.py#L227-L249. Dify 1.21.1 server sources (6 of 12): https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/models.py#L278-L343 ; https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/models.py#L531-L572 ; https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/wraps.py#L516-L527. Dify 1.21.1 server sources (7 of 12): https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/plugin.py#L1237-L1267 ; https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/plugin.py#L1299-L1319 ; https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/trigger_providers.py#L233-L234. Dify 1.21.1 server sources (8 of 12): https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/trigger_providers.py#L265-L266 ; https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/trigger_providers.py#L300-L301 ; https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/trigger_providers.py#L411-L412. Dify 1.21.1 server sources (9 of 12): https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/trigger_providers.py#L444-L445 ; https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/trigger_providers.py#L495-L496 ; https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/trigger_providers.py#L526-L527. Dify 1.21.1 server sources (10 of 12): https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/trigger_providers.py#L551-L552 ; https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/trigger_providers.py#L635-L636 ; https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/trigger_providers.py#L666-L667. Dify 1.21.1 server sources (11 of 12): https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/trigger_providers.py#L689-L690 ; https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/trigger_providers.py#L715-L716 ; https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/init_validate.py#L15. Dify 1.21.1 server sources (12 of 12): https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/wraps.py#L406-L409
- Dify 1.21.1 console code (update gate of the plugin detail header; categories of the tool provider list; checked December 2026). Dify 1.21.1 console sources (1 of 2): https://github.com/langgenius/dify/blob/1.21.1/web/app/components/plugins/plugin-detail-panel/detail-header/hooks/use-plugin-operations.ts#L38 ; https://github.com/langgenius/dify/blob/1.21.1/web/app/components/plugins/plugin-detail-panel/detail-header/hooks/use-plugin-operations.ts#L59. Dify 1.21.1 console sources (2 of 2): https://github.com/langgenius/dify/blob/1.21.1/web/app/components/integrations/tool-provider-list.tsx#L31-L34
- Dify server code at d39d9ddb7430522e0c828c6953afdf773ba6e675 that the older console reading rests on (checked October 2026). Older Dify server sources (1 of 3): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/common/wraps.py#L11-L32 ; <https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/configs/enterprise/__init__.py#L38-L41>. Older Dify server sources (2 of 3): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/plugin.py#L1086-L1106 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/models/account.py#L192-L195. Older Dify server sources (3 of 3): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/models/account.py#L40-L44
- Dify console UI at d39d9ddb7430522e0c828c6953afdf773ba6e675 (permission type and choices; UI read and write of both plugin permissions; client-side settings flags and unconditional mutation return; permission-fetch endpoint defaults to everyone with no row; checked October 2026). Dify console UI sources (1 of 3): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/types.ts#L267-L276 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/service/use-plugins.ts#L1151-L1156. Dify console UI sources (2 of 3): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/service/use-plugins.ts#L1178-L1188 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/use-reference-setting.ts#L28-L43. Dify console UI sources (3 of 3): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/use-reference-setting.ts#L60-L100 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/plugin.py#L1109-L1131
- Dify console client-side UI flags at d39d9ddb7430522e0c828c6953afdf773ba6e675 (RBAC-enabled plugin.debug check and legacy debug_permission path; legacy helper refuses a missing UI value with RBAC off; permission-key labels, not role assignments; checked October 2026). Dify console client-side UI flags sources (1 of 2): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/use-reference-setting.ts#L69-L88 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-permissions.ts#L9-L23. Dify console client-side UI flags sources (2 of 2): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/i18n/locales/en-US/permission-keys.json#L59-L63
- Dify legacy fallback workspace permissions at d39d9ddb7430522e0c828c6953afdf773ba6e675 (complete owner, admin, editor, normal and dataset_operator lists; role mapping; snapshot construction; external-RBAC-disabled selection; checked October 2026). Dify legacy fallback workspace permissions sources (1 of 2): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/services/enterprise/rbac_service.py#L428-L538 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/services/enterprise/rbac_service.py#L673-L703. Dify legacy fallback workspace permissions sources (2 of 2): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/services/enterprise/rbac_service.py#L745-L772 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/services/enterprise/rbac_service.py#L2272-L2302
- Dify console hook consumer at d39d9ddb7430522e0c828c6953afdf773ba6e675 (CategoryMarketplacePanel imports and calls usePluginSettingsAccess; conditional List rendering with the canInstallPlugin prop, not a permission or preferences editor; checked October 2026). Dify console hook consumer sources (1 of 2): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/category-marketplace-panel.tsx#L17 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/category-marketplace-panel.tsx#L36. Dify console hook consumer sources (2 of 2): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/category-marketplace-panel.tsx#L134-L144 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/category-marketplace-panel.tsx#L118
- Dify console plugin-permission and plugin-preferences editors at d39d9ddb7430522e0c828c6953afdf773ba6e675 (checked October 2026). Cited parts of the Dify console plugin-permission and plugin-preferences editors (1 of 2): PermissionQuickPanel choices, rendering and change wiring; popover render condition; integration flags and change handler; plugin-category sections; plugin-category mapping; IntegrationsPage hook use and sidebar render; plugin-category toolbar action. Cited parts of the Dify console plugin-permission and plugin-preferences editors (2 of 2): ProviderList flag and toolbar props; ToolProviderToolbar render; data-source and model-provider flag and render; auto-update dialog hooks, save handler and Save button; change request; update-from-marketplace exclude call. Dify console plugin-permission and plugin-preferences editor sources (1 of 11): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/permission-quick-panel.tsx#L12-L86 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/sidebar-actions.tsx#L166-L186. Dify console plugin-permission and plugin-preferences editor sources (2 of 11): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/hooks/use-integration-permissions.ts#L29-L39 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/hooks/use-integration-permissions.ts#L6-L13. Dify console plugin-permission and plugin-preferences editor sources (3 of 11): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/hooks/use-integration-nav.ts#L13-L18 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/index.tsx#L133-L148. Dify console plugin-permission and plugin-preferences editor sources (4 of 11): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/index.tsx#L339-L346 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/index.tsx#L181-L191. Dify console plugin-permission and plugin-preferences editor sources (5 of 11): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/tool-provider-list.tsx#L55-L65 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/tool-provider-list.tsx#L154-L175. Dify console plugin-permission and plugin-preferences editor sources (6 of 11): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/tool-provider-toolbar.tsx#L70-L73 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/data-source-page-new/index.tsx#L60. Dify console plugin-permission and plugin-preferences editor sources (7 of 11): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/data-source-page-new/index.tsx#L119 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/index.tsx#L58. Dify console plugin-permission and plugin-preferences editor sources (8 of 11): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/index.tsx#L249 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/update-setting-dialog.tsx#L51-L63. Dify console plugin-permission and plugin-preferences editor sources (9 of 11): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/update-setting-dialog.tsx#L204-L210. Dify console plugin-permission and plugin-preferences editor sources (10 of 11): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/update-setting-dialog.tsx#L316-L323 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/service/use-plugins.ts#L1211-L1228. Dify console plugin-permission and plugin-preferences editor sources (11 of 11): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/update-plugin/from-market-place.tsx#L134-L142 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/service/use-plugins.ts#L1357-L1363
- Dify enterprise RBAC request path at d39d9ddb7430522e0c828c6953afdf773ba6e675 (MyPermissionsResponse workspace keys; inner RBAC prefix and call wrapper; EnterpriseRequest base URLs, secret-key header attachment and inner RBAC request to dify-enterprise; checked October 2026). Dify enterprise RBAC request path sources (1 of 2): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/services/enterprise/rbac_service.py#L397-L418 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/services/enterprise/rbac_service.py#L875-L915. Dify enterprise RBAC request path sources (2 of 2): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/services/enterprise/base.py#L156-L217
- Dify console controls also gated on the plugin.plugin_preferences key at d39d9ddb7430522e0c828c6953afdf773ba6e675 (ModelProviderPage system model selector and its gate; provider-card local flag from the same key, model-list query and collapsed-section condition; grid and list show-models buttons and expanded model lists; checked October 2026). Dify console gated-control sources (1 of 3): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/index.tsx#L163-L185 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/provider-added-card/index.tsx#L71-L90. Dify console gated-control sources (2 of 3): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/provider-added-card/index.tsx#L192-L240. Dify console gated-control sources (3 of 3): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/provider-added-card/index.tsx#L275-L313
- Dify git grep hit lines at d39d9ddb7430522e0c828c6953afdf773ba6e675 (checked October 2026). Dify git grep hit lines from the web import search: the UpdateSettingDialog and PermissionQuickPanel imports and the two type-only PermissionSettingKey imports. Dify git grep hit lines from the api search: the RBACPermission.PLUGIN_PREFERENCES enum member and the route checks, including the auto-upgrade change and exclude routes, with the fallback-list hits inside the legacy lists cited above. Dify git grep hit-line sources (1 of 13): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/sidebar-actions.tsx#L19 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/sidebar-actions.tsx#L4. Dify git grep hit-line sources (2 of 13): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/hooks/use-integration-permissions.ts#L1 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/index.tsx#L17. Dify git grep hit-line sources (3 of 13): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/tool-provider-toolbar.tsx#L8 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/data-source-page-new/index.tsx#L16. Dify git grep hit-line sources (4 of 13): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/index.tsx#L17 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/core/rbac/entities.py#L87. Dify git grep hit-line sources (5 of 13): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/models.py#L230 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/models.py#L279. Dify git grep hit-line sources (6 of 13): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/models.py#L328 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/models.py#L529. Dify git grep hit-line sources (7 of 13): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/models.py#L551 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/plugin.py#L1197-L1204. Dify git grep hit-line sources (8 of 13): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/plugin.py#L1252-L1259 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L202. Dify git grep hit-line sources (9 of 13): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L238 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L274. Dify git grep hit-line sources (10 of 13): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L392 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L423. Dify git grep hit-line sources (11 of 13): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L467 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L527. Dify git grep hit-line sources (12 of 13): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L719 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L766. Dify git grep hit-line sources (13 of 13): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L795 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L829
- Dify setter-search git grep hit lines at d39d9ddb7430522e0c828c6953afdf773ba6e675 (setter search: the settings-access hook's setPluginPermissionSettings mutation binding and return entry, useReferenceSetting's setReferenceSettings return entry, and useIntegrationPermissions' destructuring and call of setPluginPermissionSettings; checked October 2026). Dify setter-search hit-line sources (1 of 3): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/use-reference-setting.ts#L63 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/use-reference-setting.ts#L92. Dify setter-search hit-line sources (2 of 3): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/use-reference-setting.ts#L136 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/hooks/use-integration-permissions.ts#L26. Dify setter-search hit-line sources (3 of 3): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/hooks/use-integration-permissions.ts#L35
- Dify plugin-preferences server routes at d39d9ddb7430522e0c828c6953afdf773ba6e675 (decorator import from controllers.console.wraps; auto-upgrade change route with its RBAC-off admin-or-owner check; exclude route with no check in its body; p181a source reading, nothing run; checked October 2026). Dify plugin-preferences server route sources (1 of 2): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/plugin.py#L23-L33 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/plugin.py#L1197-L1226. Dify plugin-preferences server route sources (2 of 2): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/plugin.py#L1252-L1271
- Dify enterprise RBAC role definitions at d39d9ddb7430522e0c828c6953afdf773ba6e675 (RBACRole permission keys; Roles.list reading /rbac/roles through the inner RBAC call; p181a source reading, nothing run; checked October 2026). Dify enterprise RBAC role definition sources: https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/services/enterprise/rbac_service.py#L103-L112 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/services/enterprise/rbac_service.py#L1313-L1338
- Dify console plugin-preferences rendering at d39d9ddb7430522e0c828c6953afdf773ba6e675 (IntegrationsPage toolbar-action prop in both layouts; ProviderList props; update-from-marketplace confirm handler and downgrade-warning branch; ModelProviderPage default-model queries; tour filter and four call sites; second permission hook; p181a source reading, nothing run; checked October 2026). Dify console plugin-preferences rendering sources (1 of 6): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/index.tsx#L349-L388 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/tool-provider-list.tsx#L42-L46. Dify console plugin-preferences rendering sources (2 of 6): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/update-plugin/from-market-place.tsx#L82-L123 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/update-plugin/from-market-place.tsx#L144-L170. Dify console plugin-preferences rendering sources (3 of 6): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/index.tsx#L58-L73 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/step-by-step-tour/mount.tsx#L97-L98. Dify console plugin-preferences rendering sources (4 of 6): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/step-by-step-tour/mount.tsx#L198-L201 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/step-by-step-tour/mount.tsx#L239-L244. Dify console plugin-preferences rendering sources (5 of 6): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/step-by-step-tour/mount.tsx#L539-L545 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/step-by-step-tour/mount.tsx#L554-L560. Dify console plugin-preferences rendering sources (6 of 6): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/step-by-step-tour/mount.tsx#L693-L696 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/install-plugin/hooks/use-workspace-plugin-install-permission.ts#L31-L33
- Dify plugin-preferences server checks at d39d9ddb7430522e0c828c6953afdf773ba6e675 (console re-export of the common decorator; RBAC-off role decorators; model routes; trigger-provider role decorators; account editing role and edit permission; auto-upgrade strategy write and exclude service; p192a source reading, nothing run; checked October 2026). Dify plugin-preferences server check sources (1 of 11): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/wraps.py#L15 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/wraps.py#L36-L38. Dify plugin-preferences server check sources (2 of 11): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/wraps.py#L402-L431 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/models.py#L225-L256. Dify plugin-preferences server check sources (3 of 11): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/models.py#L274-L339 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/models.py#L519-L560. Dify plugin-preferences server check sources (4 of 11): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L201 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L237. Dify plugin-preferences server check sources (5 of 11): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L273 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L391. Dify plugin-preferences server check sources (6 of 11): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L422 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L466. Dify plugin-preferences server check sources (7 of 11): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L526 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L718. Dify plugin-preferences server check sources (8 of 11): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L765 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L794. Dify plugin-preferences server check sources (9 of 11): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L828 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/models/account.py#L64-L67. Dify plugin-preferences server check sources (10 of 11): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/models/account.py#L218-L228 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/services/plugin/plugin_auto_upgrade_service.py#L264-L292. Dify plugin-preferences server check sources (11 of 11): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/services/plugin/plugin_auto_upgrade_service.py#L320-L374
- Dify console preferences placement and model controls at d39d9ddb7430522e0c828c6953afdf773ba6e675 (renderer sections; category page, panel, filter-slot and header toolbar; system model selector permission, save and Save button; model calls; model list, row controls; downgrade buttons; update-dialog importers; auto-upgrade coverage; update gate; p192a reading, nothing run; checked October 2026). Dify console preferences placement and model control sources (1 of 16): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/section-renderer.tsx#L79-L90 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/section-renderer.tsx#L114-L142. Dify console preferences placement and model control sources (2 of 16): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/plugin-category-page.tsx#L77-L86 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/plugins-panel.tsx#L240-L245. Dify console preferences placement and model control sources (3 of 16): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/plugins-panel.tsx#L313-L316 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/filter-management/index.tsx#L29. Dify console preferences placement and model control sources (4 of 16): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/filter-management/index.tsx#L52 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/page-header.tsx#L22. Dify console preferences placement and model control sources (5 of 16): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/page-header.tsx#L47 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/system-model-selector/index.tsx#L75. Dify console preferences placement and model control sources (6 of 16): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/system-model-selector/index.tsx#L152-L172. Dify console preferences placement and model control sources (7 of 16): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/system-model-selector/index.tsx#L357-L364 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/service/common.ts#L159-L181. Dify console preferences placement and model control sources (8 of 16): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/provider-added-card/model-list.tsx#L72-L73. Dify console preferences placement and model control sources (9 of 16): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/provider-added-card/model-list.tsx#L144-L148. Dify console preferences placement and model control sources (10 of 16): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/provider-added-card/model-list-item.tsx#L54. Dify console preferences placement and model control sources (11 of 16): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/provider-added-card/model-list-item.tsx#L66-L86. Dify console preferences placement and model control sources (12 of 16): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/provider-added-card/model-list-item.tsx#L138-L177. Dify console preferences placement and model control sources (13 of 16): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/update-plugin/downgrade-warning.tsx#L11-L37 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/update-plugin/index.tsx#L19. Dify console preferences placement and model control sources (14 of 16): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-detail-panel/detail-header/components/header-modals.tsx#L98-L116. Dify console preferences placement and model control sources (15 of 16): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-detail-panel/detail-header/hooks/use-detail-header-state.ts#L85-L100. Dify console preferences placement and model control sources (16 of 16): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-detail-panel/detail-header/hooks/use-plugin-operations.ts#L59-L67
- Dify second permission hook consumers at d39d9ddb7430522e0c828c6953afdf773ba6e675 (the 11 non-test destructuring lines the p192a search found; nothing run; checked October 2026). Dify second permission hook consumer sources (1 of 6): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/workflow/block-selector/rag-tool-recommendations/uninstalled-item.tsx#L26 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/workflow/block-selector/marketplace-plugin/item.tsx#L27. Dify second permission hook consumer sources (2 of 6): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/workflow/block-selector/featured-triggers.tsx#L261 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/workflow/block-selector/featured-tools.tsx#L260. Dify second permission hook consumer sources (3 of 6): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/workflow/hooks/use-node-plugin-installation.ts#L206 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/provider-added-card/quota-panel.tsx#L117-L118. Dify second permission hook consumer sources (4 of 6): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/model-selector/popup.tsx#L109. Dify second permission hook consumer sources (5 of 6): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/plugin-tasks/components/error-plugin-item.tsx#L30 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/goto-anything/index.tsx#L244. Dify second permission hook consumer sources (6 of 6): https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/workflow/nodes/_base/components/switch-plugin-version.tsx#L36 ; https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/workflow/nodes/_base/components/install-plugin-button.tsx#L21
- `docker compose ps` output fields (`Service`, `Publishers`, `PublishedPort`): https://docs.docker.com/reference/cli/docker/compose/ps/


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- daemon: Dify plugin daemon (0.6.17)
- flowise-auth: Flowise account minimum (v3.0.1)
- langflow-1141: Langflow settings source (v1.14.1)
- langflow-1126: Langflow settings source (v1.12.6)
- librechat-mfa: LibreChat release source (v0.8.9)
- dify: Dify documentation (unknown)
- dify-1140: Dify release (1.14.0)
- dify-1211: Dify release (1.21.1)
- dify-console: Dify console/config source (d39d9ddb7430522e0c828c6953afdf773ba6e675)
- daemon-source: Dify plugin daemon source (1310a18b2f6bc6f18768a0a6265484830891433c)
- flowise: Flowise documentation (32d7f0cc7929bbd9e592cbc8e7a69bb82625f418)
- flowise-compose: Flowise Compose (flowise@3.1.4)
- langflow-compose: Langflow Compose (c6dbca308dc85526d5cecb31211821ec4f5e1d05)
- langflow: Langflow documentation (unknown)
- librechat: LibreChat documentation (unknown)
- docker: Docker (unknown)
- docker-merge: Docker Compose merge source (31d174d090fd7111ca2199ed54a3978e0d4ac74d)
- compose-243: Docker Compose go.mod (v2.24.3)
- compose-244: Docker Compose release source (v2.24.4)
- compose-go-rc2: compose-go loader (v2.0.0-rc.2)
- compose-go-rc3: compose-go reset loader (v2.0.0-rc.3)
- langflow-1130: Langflow release notes (v1.13.0)
- flowise-release: Flowise release (flowise@3.1.4)
- flowise-announcement: Flowise announcement and README (unknown)

Claims (full source mapping in the JSON block below):

- flowise-port (REASONED; flowise, flowise-compose): Flowise PORT defaults 3000; Compose publishes ${PORT}:${PORT}. Guide advice: replace with host-loopback mapping.
- langflow-port (REASONED; langflow, langflow-compose, langflow-1141): Langflow 1.14.1 settings default port 7860; example Compose publishes 7860:7860 and Postgres 5432:5432. Guide advice: keep database unpublished or private.
- librechat-port (REASONED; librechat, librechat-mfa): LibreChat defaults 3080; Compose publishes ${PORT}:${PORT} and admin-panel ${ADMIN_PANEL_PORT:-3000}:3000. Guide advice: restrict both.
- compose-merge (REASONED; docker, docker-merge, compose-243, compose-244, compose-go-rc2, compose-go-rc3): Override ports lists merge; !override replaces and !reset clears. Guide assessment: require Docker Compose 2.24.4+ for both; pinned v2.24.3 uses compose-go rc.2, whose loader handles !reset, while pinned v2.24.4 uses rc.3 with both tags. Later-release behaviour is not established by these pins.
- docker-firewall (REASONED; docker): Docker published traffic can bypass UFW; removing or narrowing publications is required.
- dify-ports (REASONED; dify-1211): Dify 1.21.1 Compose publishes nginx 80/443 and plugin debugging 5003 on every host address by default, with more vector-profile ports; EXPOSE_NGINX_SSL_PORT remains published when HTTPS serving is off.
- dify-debug-bind (REASONED; dify-1211): Dify 1.21.1 Compose pins daemon 0.6.17-local and publishes 5003 on all host interfaces; EXPOSE_PLUGIN_DEBUGGING_HOST is client destination, not bind control.
- daemon-listener (REASONED; dify-1211, daemon): Daemon 0.6.17 uses plaintext newline-delimited JSON TCP; PLUGIN_DEBUGGING_HOST/PORT map to remote-installing listener, default 0.0.0.0:5003.
- daemon-key (REASONED; daemon): Per-tenant UUID debugging key has Redis bidirectional mappings with two-hour expiry; retrieval refreshes expiry, not key, and expiry leaves authenticated runtime connected.
- daemon-rejection (REASONED; daemon): Wrong key yields handshake failed, invalid key and closes; lookup is Redis-based and TCP key guessing has no rate limiter.
- daemon-handshake (REASONED; daemon): Daemon 0.6.17 refuses every registration message other than the handshake before the handshake has succeeded, and closes the connection.
- daemon-preauth (REASONED; daemon-source): At daemon 0.6.10, non-handshake messages could parse/store declarations and buffer assets before authentication; the releases between 0.6.10 and 0.6.17 were not read.
- daemon-assets (REASONED; daemon-source, daemon): Asset limit compares decoded buffered bytes plus incoming base64 string length against 50 MiB; accepted chunks increment decoded length. Read at 0.6.10; the same lines stand at 0.6.17.
- daemon-authority (REASONED; daemon): Key holder registers tenant runtime receiving invocation parameters/prompts/credentials and returning results; this alone does not demonstrate host shell execution.
- debug-key-access (REASONED; dify-1211): At Dify 1.21.1, an initialized authenticated member with active workspace after setup can GET current workspace debugging-key under documented default permissions.
- rbac-default (REASONED; dify-1211): RBAC_ENABLED defaults false and skips enterprise RBAC checks.
- plugin-permission (REASONED; dify-1211): At Dify 1.21.1, no plugin-permission row allows every member to debug and only admin/owner to install; existing row default noone differs, and admins permits only admin/owner.
- debug-remedy (REASONED; dify-1211): If debugging is needed, this guide advises an admin or owner to POST /console/api/workspaces/current/plugin/permission/change with debug_permission=admins and the current install_permission (omitting it sets everyone, wider than the 1.21.1 default). The server requires is_admin_or_owner, which returns true with RBAC enabled and otherwise requires admin or owner.
- debug-1211-ui (REASONED; dify-1211): At Dify 1.21.1 seven web files behind the older console reading are gone, the plugin detail header takes canUpdate from usePluginAccess, whose file was not read, and ToolProviderList accepts only the api and workflow categories, so it has no built-in tab.
- debug-1211-models (REASONED; dify-1211): At Dify 1.21.1 the default-model save, model save and delete, and model enable and disable routes check PLUGIN_MODEL_CONFIG and, with RBAC off, require admin or owner.
- debug-1211-routes (REASONED; dify-1211): At Dify 1.21.1 eight trigger-provider routes checking PLUGIN_PREFERENCES admit owner, admin or editor and four only owner or admin; the auto-upgrade change route refuses non-admins with RBAC off, and the exclude route has no role check of its own.
- debug-permission-read (REASONED; dify-console): At the pinned Dify commit, usePluginPermissionSettings GETs /workspaces/current/plugin/permission/fetch typed as Permissions, which declares install_permission and debug_permission. This compile-time type does not prove the runtime fields.
- debug-ui-flags (REASONED; dify-console): Dify's console canSetPermissions requires enterprise RBAC off and plugin.plugin_preferences (labelled "Configure auto updates"); canSetPluginPreferences checks that key without the RBAC-off condition. These are client-side UI flags, not server enforcement; the settings-access hook returns the mutation unconditionally.
- debug-ui-debug (REASONED; dify-console): Dify's client-side console UI flag canDebugPlugin checks plugin.debug with enterprise RBAC enabled; otherwise it uses debug_permission. With RBAC explicitly false, the legacy helper permits the everyone value, permits admins only for a manager or owner, and otherwise refuses, including a missing UI value; permission fetch returns everyone when no row exists.
- debug-fallback-roles (REASONED; dify-console): At the pinned Dify commit, fallback workspace lists and their role mapping include plugin.plugin_preferences for owner and admin, but not editor, normal or dataset_operator. MyPermissions.get uses those legacy snapshots when external RBAC is disabled (RBAC_ENABLED=false).
- debug-ui-render (REASONED; dify-console): At the pinned Dify commit, CategoryMarketplacePanel imports usePluginSettingsAccess and reads canInstallPlugin. When the panel is expanded and neither loading nor showing an installed-ID error, it renders List with showInstallButton={canInstallPlugin}; this establishes that prop wiring, not a permission or preferences editor.
- debug-ui-permission-editor (REASONED; dify-console): From source reading at the pinned Dify commit, PermissionQuickPanel is the console's plugin-permission editor, offering everyone, admins and noone for install_permission and debug_permission. IntegrationSidebarUtilityActions renders it in a popover only when showPermissionQuickPanel and the fetched permission are set; useIntegrationPermissions sets that flag to canSetPermissions &amp;&amp; !!permission.
- debug-ui-permission-page (REASONED; dify-console): From source reading at the pinned Dify commit, IntegrationsPage renders IntegrationSidebarUtilityActions when canDebugger or showPermissionQuickPanel is true, passing a change handler that copies the fetched permissions and replaces only the edited key. As canSetPermissions requires enterprise RBAC off, this code does not render PermissionQuickPanel with enterprise RBAC enabled.
- debug-ui-preferences (REASONED; dify-console): From source reading at the pinned Dify commit, UpdateSettingDialog is the plugin auto-update preferences dialog: it reads the auto-upgrade settings and, from its Save button's handler, saves through a mutation posting to /workspaces/current/plugin/auto-upgrade/change. DataSourcePage and ModelProviderPage render it only when canSetPluginPreferences is true.
- debug-ui-preferences-render (REASONED; dify-console): From source reading at the pinned Dify commit, IntegrationsPage builds UpdateSettingDialog as the plugin-category toolbar action only when showPluginCategorySetting &amp;&amp; pluginSettingCategory is truthy, which holds only with canSetPluginPreferences true on the builtin, trigger, agent-strategy or extension section. The section renderer hands it via PluginCategoryPage to PluginsPanel's toolbar.
- debug-ui-preferences-toolbar (REASONED; dify-console): From source reading at the pinned Dify commit, ToolProviderToolbar renders its own UpdateSettingDialog only when passed no toolbar action and showToolsUpdateSetting, which ProviderList sets for the built-in tab with canSetPluginPreferences true.
- debug-ui-preferences-scope (REASONED; dify-console): From pinned Dify source, plugin.plugin_preferences gates ModelProviderPage's system model selector, warning and default-model queries, and provider cards' show-models buttons, model-list query and expanded list. SystemModelSelector saves default models and ModelList enables or disables models, both also checking plugin.model_config; this guide's assessment: both are plugin-preferences controls.
- debug-ui-preferences-hooks (REASONED; dify-console): From source reading at the pinned Dify commit, the step-by-step tour in mount.tsx uses plugin.plugin_preferences only to drop guide steps aimed at the builtin toolbar action's update-settings target. The hook useWorkspacePluginInstallPermission also computes canSetPluginPreferences without an RBAC-off condition; a bounded search found 11 non-test consumers, none reading it.
- debug-ui-search (REASONED; dify-console): This guide's assessment: a git grep of the pinned Dify web tree, tests excluded, for the import-path pattern update-setting-dialog' found lines naming UpdateSettingDialog only in IntegrationsPage, ToolProviderToolbar, DataSourcePage and ModelProviderPage. Other spellings, constructed paths, other access forms, out-of-repo code and other releases are not covered; no running console was observed.
- debug-ui-search-panel (REASONED; dify-console): This guide's assessment: a git grep of the pinned Dify web tree, tests excluded, for the import-path pattern permission-quick-panel' found lines naming PermissionQuickPanel only in sidebar-actions.tsx; the rest name only the PermissionSettingKey type. Other spellings, constructed paths, other access forms, out-of-repo code and other releases are not covered; no running console was observed.
- debug-ui-search-setters (REASONED; dify-console): This guide's assessment: a git grep of the pinned Dify web tree, tests excluded, for setPluginPermissionSettings and setReferenceSettings found, outside the hooks that define them, only useIntegrationPermissions using setPluginPermissionSettings and no use of setReferenceSettings. Uses that never spell either name, out-of-repo code and other releases are not covered.
- debug-ui-exclude (REASONED; dify-console): From source reading at the pinned Dify commit, the marketplace update dialog's exclude handler posts to /workspaces/current/plugin/auto-upgrade/exclude given a pluginId, from DowngradeWarningModal's exclude button. Of two non-test importers only HeaderModals supplies a pluginId and shows that modal, for a downgrade under auto-upgrade; the server removes the plugin from automatic updates.
- debug-preferences-routes (REASONED; dify-console): From pinned Dify source, plugin.py's auto-upgrade change and exclude routes apply rbac_permission_required with PLUGIN_PREFERENCES; common/wraps.py defines it, console wraps re-exports it, and it calls the view directly with RBAC_ENABLED false. With RBAC_ENABLED false the change handler then raises Forbidden for an account neither admin nor owner, and the exclude handler has no body check.
- debug-preferences-model-routes (REASONED; dify-console): From pinned Dify source, with RBAC_ENABLED false, models.py's default-model save and model save and delete routes require admin or owner, its model enable and disable routes have no role decorator, and trigger_providers.py's PLUGIN_PREFERENCES routes require owner, admin or editor for seven and admin or owner for four.
- debug-rbac-source (REASONED; dify-console): From source reading at the pinned Dify commit, with RBAC_ENABLED true MyPermissions.get requests /rbac/my-permissions through EnterpriseRequest.send_inner_rbac_request. That method targets ENTERPRISE_RBAC_API_URL (falling back to ENTERPRISE_API_URL) with an Enterprise-Api-Secret-Key header, and the code says that method calls dify-enterprise; the workspace permission keys come from its response.
- debug-rbac-roles (REASONED; dify-console): From source reading at the pinned Dify commit, rbac_service.py's Roles.list reads enterprise role definitions, each with permission_keys, from /rbac/roles through the inner RBAC call, and only its legacy owner and admin lists assign plugin.plugin_preferences. This guide's assessment: enterprise role assignments for that key are held outside this repository.
- debug-rbac-search (REASONED; dify-console): This guide's assessment from a git grep of the pinned Dify api tree, tests excluded, for plugin_preferences and PLUGIN_PREFERENCES: hits are the permission enum, route checks and the legacy owner and admin fallback lists. Other spellings, constructed keys, other access forms, role data outside this repository (such as langgenius/rbac or dify-enterprise) and other releases are not covered.
- debug-rbac-comment (REASONED; dify-console): This guide's assessment: at the pinned Dify commit, a source comment above the legacy owner and admin fallback lists says to keep them aligned with langgenius/rbac's built-in workspace roles; that comment does not establish which roles hold plugin.plugin_preferences under enterprise RBAC.
- debug-ui-limits (REASONED; dify-console): This guide's assessment: the cited Dify files do not establish plugin.plugin_preferences role assignments under external or enterprise RBAC, or which permission or preferences controls a given role sees in a running console; the render conditions are client-side source readings. This guide still advises using the permission-change API when debugging is needed, or disabling the listener otherwise.
- debug-disable (REASONED; daemon, docker): PLUGIN_REMOTE_INSTALLING_ENABLED defaults true; false prevents TCP startup and removes debugging-key route, while ports: !reset [] separately removes publication.
- verify-debug-config (REASONED; dify-1211, daemon, docker): Merged Compose changes from published 5003/default-enabled to no publication and explicit false with the override, seen with docker compose config on a runner; the listener itself was not tried.
- flowise-tls (REASONED; flowise-announcement, flowise-release): Guide advice: reach Flowise over loopback, an SSH tunnel or a private network, never through a public proxy or a public tunnel.
- librechat-tls (REASONED; librechat): LibreChat documented TLS uses nginx upstream localhost:3080; TRUST_PROXY defaults 1 and must match proxy hops.
- langflow-tls (REASONED; langflow, langflow-1141): Langflow 1.14.1 LANGFLOW_SSL_CERT_FILE/KEY_FILE settings feed native TLS; guide assessment: a proxy remains a place for login/MFA.
- langflow-cookies (REASONED; langflow, langflow-1141): Langflow 1.14.1 LANGFLOW_ACCESS_SECURE and LANGFLOW_REFRESH_SECURE default false. Guide advice: set both true behind HTTPS.
- dify-tls (REASONED; dify-1211): Certbot challenge/domain/email and fullchain.pem/privkey.pem precede certificate update; as the Dify certbot README directs, enable HTTPS and recreate nginx; default HTTPS false, protocols TLSv1.2 TLSv1.3. Guide advice: add certbot to COMPOSE_PROFILES instead of passing --profile certbot, which drops the database and Weaviate from the service list (16, 14 and 17 services on a runner).
- dify-urls (REASONED; dify): Guide advice: set CONSOLE_API_URL, CONSOLE_WEB_URL and APP_WEB_URL to public HTTPS. Secure cookies need both CONSOLE_API_URL and CONSOLE_WEB_URL to start with https.
- dify-public (REASONED; dify-1211): Guide advice: claim /install through a tunnel first, then publish nginx for TLS or move it to other loopback ports behind your own proxy. Dify 1.21.1's nginx templates hold no redirect to HTTPS, so port 80 serves plain HTTP while it is open.
- dify-block (REASONED; dify-1211): Guide advice: before the first start of Dify 1.21.1, run the block. It needs Docker Compose 2.35.0, as .env.example asks, refuses existing data, containers and unknown names, and writes .env last.
- dify-check (REASONED; dify-1211, docker): Guide advice: check configuration before the start and running containers after it, and again after each upgrade. The check compares with the defaults published in envs and does not judge a value chosen by hand.
- dify-bootstrap (REASONED; dify, dify-1211): INIT_PASSWORD defaults empty and holds at most 30 characters; set it before first up to gate /install and claim admin privately. It has no effect once setup is complete.
- dify-secret (REASONED; dify, dify-1211): SECRET_KEY signs tokens and file URLs and encrypts system-level OAuth client credentials; left empty, Dify generates one in storage. Changing it breaks what the old key signed; guide assessment: stored OAuth client credentials then cannot be read.
- dify-registration (REASONED; dify-1211): ALLOW_REGISTER=false default closes ordinary self-registration, but not invitations or /install bootstrap.
- dify-db-redis (REASONED; dify-1211): Replace DB_PASSWORD and REDIS_PASSWORD defaults, published in Dify 1.21.1 envs; a CELERY_BROKER_URL of your own must carry the same Redis password.
- dify-existing (REASONED; dify, dify-1140): On an existing deployment change the database password on the server first, then DB_PASSWORD. Keep SECRET_KEY, unless it is the one Dify's Docker files published from 0.2.1 to 1.14.0; then replace it.
- dify-sandbox (REASONED; dify-1211): Replace CODE_EXECUTION_API_KEY/SANDBOX_API_KEY published default together.
- dify-plugin-keys (REASONED; dify, dify-1211): Replace PLUGIN_DAEMON_KEY and PLUGIN_DIFY_INNER_API_KEY published defaults; Dify says to keep working values when upgrading.
- dify-agent-keys (REASONED; dify, dify-1211): Guide advice: replace the published DIFY_AGENT_API_TOKEN and DIFY_AGENT_SERVER_SECRET_KEY defaults, and set the empty DIFY_AGENT_LOCAL_SANDBOX_AUTH_TOKEN. Signing key needs unpadded base64url of 32 random bytes.
- dify-weaviate (REASONED; dify-1211): Weaviate runs by default at Dify 1.21.1 with anonymous access on and a published key. Guide advice: replace WEAVIATE_API_KEY and matching allowed keys; disable anonymous access.
- dify-api (REASONED; dify): App Bearer keys are separate from console accounts; as the Dify API documentation advises, create per app and keep calls/keys on the backend.
- flowise-accounts (REASONED; flowise-auth): From v3.0.1, email/password accounts use JWT HTTP-only cookies; old FLOWISE_USERNAME/PASSWORD are deprecated migration settings; claim admin privately.
- flowise-secrets (REASONED; flowise-auth, flowise): Randomize JWT_AUTH_TOKEN_SECRET, JWT_REFRESH_TOKEN_SECRET, EXPRESS_SESSION_SECRET default flowise, and TOKEN_HASH_SECRET; APP_URL defaults localhost:3000.
- flowise-encryption (REASONED; flowise): FLOWISE_SECRETKEY_OVERWRITE supplies stored-credential encryption key; otherwise it lives under SECRETKEY_PATH.
- flowise-prediction (REASONED; flowise, flowise-release): Chatflow without assigned key is public by ID; assign per-chatflow API key (DefaultKey is precreated), Bearer requests reject missing key with 401.
- langflow-auto (REASONED; langflow, langflow-1141, langflow-1126, langflow-1130): Langflow 1.14.1 settings source AUTO_LOGIN defaults False (1.12.6 defaulted True; v1.13.0 release notes list the change); pinned official image Dockerfiles set false; explicitly disable it and set a superuser password other than legacy langflow; username defaults langflow and password defaults empty.
- langflow-upgrade (REASONED; langflow): Before moving an auto-login install to a release that disables auto-login, set a strong password on the existing account, keep database, configuration directory and encryption key, and set LANGFLOW_SUPERUSER and LANGFLOW_SUPERUSER_PASSWORD to it; startup does not overwrite a non-legacy password.
- langflow-secret (REASONED; langflow): Guide advice: set permanent random LANGFLOW_SECRET_KEY. Documented auto-generated key is unsuitable for production. Langflow's prod-profile preflight checks require LANGFLOW_SECRET_KEY from the environment as a usable Fernet key.
- langflow-signup (REASONED; langflow): NEW_USER_IS_ACTIVE defaults False but ENABLE_SIGNUP True. Guide advice: disable signup and keep activation requirement.
- langflow-api (REASONED; langflow, langflow-1141): With auto-login off, POST /api/v1/run/&lt;flow-id&gt; needs x-api-key; create it in settings, since the Langflow 1.14.1 api-key CLI refuses without auto-login. SKIP_AUTH_AUTO_LOGIN defaults false, applies only with auto-login and is slated for removal.
- langflow-host (REASONED; langflow, langflow-compose, langflow-1141): Langflow 1.14.1 settings default HOST localhost; guide assessment: bridged containers need 0.0.0.0 plus host-loopback publication and injected env_file/environment; rolling docs remain unversioned.
- librechat-bootstrap (REASONED; librechat): First registered user becomes admin. Guide advice: close ALLOW_REGISTRATION after claiming it.
- librechat-sso (REASONED; librechat): Guide advice: for SSO-only, disable email login and deliberately enable social registration/login; configure OPENID_* and optional required role with provider allowlist and MFA.
- librechat-secrets (REASONED; librechat): CREDS_KEY is 32 bytes, CREDS_IV 16; JWT secrets at least 32 bytes. Blank values bootstrap keys with persistence caveats; retired JWT defaults are refused.
- librechat-urls (REASONED; librechat): DOMAIN_CLIENT and DOMAIN_SERVER must use public HTTPS URL.
- mfa (REASONED; flowise, langflow, librechat): Only LibreChat documents instance-wide native MFA enforcement, for local and LDAP accounts. Guide advice: elsewhere use provider or fronting MFA, except that Flowise stays private with SSO off. Flowise SSO is Enterprise; Langflow offers external JWT/JWKS.
- librechat-mfa (REASONED; librechat-mfa, librechat): At v0.8.9 ENFORCE_TWO_FACTOR_AUTHENTICATION=true, default false, requires two-factor authentication for local and LDAP accounts, not for OpenID, SAML or social sign-in; an account without it gets no session until enrolled.
- containment (REASONED; langflow, flowise, librechat, dify-1211): Guide advice: treat editor as code/SSRF authority; isolate runtime, limit mounts/privileges and default-deny egress including metadata; rotate exposed provider keys. For local development where untrusted or LLM-generated code may run, Langflow's security page says to consider an isolated, containerized environment; for third-party deployments it advises network-level isolation.
- flowise-guards (REASONED; flowise): Guide advice: keep HTTP_SECURITY_CHECK and CUSTOM_MCP_SECURITY_CHECK enabled. Flowise's recommended production settings set both to true. Disabling MCP check permits arbitrary command execution.
- langflow-guards (REASONED; langflow): LANGFLOW_ALLOW_CUSTOM_COMPONENTS=false blocks user-authored component code and registered built-in code-execution components. Langflow's page calls such flags authorization controls, not an isolation boundary.
- librechat-actions (REASONED; librechat): Unset actions.allowedDomains allows public domains with private-target SSRF checks; configured allowlist denies others, and a private destination also needs an allowedAddresses entry.
- dify-ssrf (REASONED; dify-1211): Guide advice: keep Dify SSRF proxy for sandbox and HTTP-request nodes. HTTP allowlists do not contain arbitrary local tools.
- verify-network (REASONED; dify-1211, daemon, docker): Guide advice: inventory all listeners and actual Publishers. Direct TCP 5003 success proves exposure, refusal/timeout needs same-host reachable control and merged-model evidence.
- verify-editor (REASONED; dify, flowise-auth, langflow, librechat): Curl checks transport only; fresh unauthenticated browser must show login, and /install must be already claimed rather than open admin setup. For Flowise, which is at end of life, any answer from outside is a finding.
- verify-dify (REASONED; dify): Direct /v1/parameters matched pair expects missing-Bearer 401 and valid-key parameters 200; app_unavailable 400 is inconclusive; bundled nginx is not strict api-service attribution.
- verify-flowise (REASONED; flowise, flowise-release): Assigned-key chatflow prediction must reject missing key and return real output with valid Bearer key; keyless flow is public.
- verify-langflow (REASONED; langflow): Run API must reject absent x-api-key and return real output with valid key; routing, transport or validation errors are inconclusive.
- flowise-eol (REASONED; flowise-release, flowise-announcement): Flowise reached end of life on 31 August 2026 and its repository is archived; 3.1.4 is the last release. Guide advice: no new use; keep a running instance unreachable from outside and plan a move.
- flowise-advisories (REASONED; flowise-release): Six advisories of 10 September 2026, two critical and four high, give 3.1.4 and earlier as affected and name no fixed version. Guide advice: keep SSO sign-in off, and give accounts and API keys only to trusted people.
- flowise-compromise (REASONED; flowise-release, flowise-auth, flowise): Guide advice: treat a Flowise that was reachable from outside as broken into; take it off the network, check it, put no new secret into it and replace every secret it held or could reach. To go on using it, set it up anew on a clean host from a clean image.
- flowise-widget (REASONED; flowise): The chat widget is a script on a web page that is given the instance's address as apiHost. Guide advice: a private instance has no public widget; keep no port open for it. Remove CORS_ORIGINS=* and IFRAME_ORIGINS=* if they were set for it.
- flowise-314 (REASONED; flowise-release): Advisories of 31 August 2026, critical ones among them, give 3.1.3 and earlier as affected and 3.1.4 as the fix. Guide advice: while moving, run 3.1.4 and nothing older.
- flowise-older (REASONED; flowise-release): Older advisories without a fixed version exist too, critical ones among them; whether a later release fixed them was not checked.

````json
{
  "schema": 1,
  "checked": "2026-12-28",
  "documentation_checked": "2026-09",
  "body_sha256": "15bef7fbede2786c68b0fc5423693fe4ce594b2eb19040726244d27b736e5b04",
  "components": {
    "daemon": {
      "name": "Dify plugin daemon",
      "basis": "0.6.17",
      "sources": {
        "s1665da45cb40": "https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/internal/core/debugging_runtime/server.go#L109-L134",
        "s4525b4fdb037": "https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/internal/core/debugging_runtime/codec.go#L14-L49",
        "sdf4a42dc75d4": "https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/internal/core/debugging_runtime/runtime_intialization_handlers.go#L18-L42",
        "s267fbadf975d": "https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/internal/core/debugging_runtime/hooks.go#L51-L90",
        "s023aca47e4d7": "https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/internal/core/debugging_runtime/hooks.go#L158-L248",
        "sa7cfd4257fdf": "https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/internal/service/debugging_service/connection_key.go#L23-L123",
        "s7c76c20668fd": "https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/pkg/utils/cache/redis.go#L209-L231",
        "s3a9508d32685": "https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/internal/service/install_service/controlpanel.go#L50-L85",
        "sb8a2e117bf01": "https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/internal/core/debugging_runtime/io.go#L18-L68",
        "s46e9bc98cc0a": "https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/pkg/entities/requests/tool.go#L27-L36",
        "sc65c24169e66": "https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/pkg/entities/requests/model.go#L9-L35",
        "s218fdd5f96d6": "https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/internal/types/app/config.go#L102-L107",
        "s253f1f55b8a8": "https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/internal/core/control_panel/watch_dog.go#L32-L46",
        "s4353cc7cf1c1": "https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/internal/server/http_server.go#L132-L136",
        "s00d209e40cd4": "https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/internal/core/debugging_runtime/hooks.go#L132-L153",
        "s403b618cf2bc": "https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/internal/core/debugging_runtime/hooks.go#L181-L187",
        "sdaf12ea76624": "https://github.com/langgenius/dify-plugin-daemon/blob/0.6.17/internal/core/debugging_runtime/runtime_intialization_handlers.go#L44-L75"
      }
    },
    "flowise-auth": {
      "name": "Flowise account minimum",
      "basis": "v3.0.1",
      "sources": {
        "s5dbe0bf437da": "https://github.com/FlowiseAI/FlowiseDocs/blob/32d7f0cc7929bbd9e592cbc8e7a69bb82625f418/en/configuration/authorization/app-level.md"
      }
    },
    "langflow-1141": {
      "name": "Langflow settings source",
      "basis": "v1.14.1",
      "sources": {
        "s0ff336331b5e": "https://github.com/langflow-ai/langflow/blob/v1.14.1/src/lfx/src/lfx/services/settings/groups/server.py#L21-L24",
        "sa958040ea6ad": "https://github.com/langflow-ai/langflow/blob/v1.14.1/src/lfx/src/lfx/services/settings/groups/server.py#L45-L48",
        "s44e5541a33ae": "https://github.com/langflow-ai/langflow/blob/v1.14.1/src/lfx/src/lfx/services/settings/auth.py#L97-L108",
        "sa7972641da37": "https://github.com/langflow-ai/langflow/blob/v1.14.1/src/lfx/src/lfx/services/settings/auth.py#L137-L150",
        "s5100c81ff36f": "https://github.com/langflow-ai/langflow/blob/v1.14.1/src/lfx/src/lfx/services/settings/constants.py#L3-L6",
        "s1a30a53f257c": "https://github.com/langflow-ai/langflow/blob/v1.14.1/docker/build_and_push.Dockerfile#L240-L241",
        "sf20d2526876d": "https://github.com/langflow-ai/langflow/blob/v1.14.1/docker/build_and_push_backend.Dockerfile#L143-L147",
        "s700d52d272b0": "https://github.com/langflow-ai/langflow/blob/v1.14.1/docker/build_and_push_ep.Dockerfile#L169-L174",
        "s0946956e8300": "https://github.com/langflow-ai/langflow/blob/v1.14.1/src/lfx/src/lfx/services/settings/base.py#L90-L119",
        "s65c5fa594a7e": "https://github.com/langflow-ai/langflow/blob/v1.14.1/src/backend/base/langflow/__main__.py#L608-L611",
        "s846be602e1ec": "https://github.com/langflow-ai/langflow/blob/v1.14.1/src/backend/base/langflow/__main__.py#L280-L300",
        "s5eb647479fe4": "https://github.com/langflow-ai/langflow/blob/v1.14.1/src/backend/base/langflow/__main__.py#L727-L747",
        "s430636d3000f": "https://github.com/langflow-ai/langflow/blob/v1.14.1/src/backend/base/langflow/services/utils.py#L244-L263",
        "sd16d4e603160": "https://github.com/langflow-ai/langflow/blob/v1.14.1/src/lfx/src/lfx/services/settings/auth.py#L353",
        "s78b41f086a88": "https://github.com/langflow-ai/langflow/blob/v1.14.1/src/lfx/src/lfx/services/settings/auth.py#L49",
        "scdc0606b6180": "https://github.com/langflow-ai/langflow/blob/v1.14.1/src/backend/base/langflow/__main__.py#L228-L233",
        "s2f92c7e1a2bf": "https://github.com/langflow-ai/langflow/blob/v1.14.1/src/backend/base/langflow/__main__.py#L676-L726",
        "s8045717a6c21": "https://github.com/langflow-ai/langflow/blob/v1.14.1/src/backend/base/langflow/services/utils.py#L164-L238",
        "sc4fccade3237": "https://github.com/langflow-ai/langflow/blob/v1.14.1/src/backend/base/langflow/__main__.py#L2074-L2077"
      }
    },
    "langflow-1126": {
      "name": "Langflow settings source",
      "basis": "v1.12.6",
      "sources": {
        "sd7fd176a7394": "https://github.com/langflow-ai/langflow/blob/v1.12.6/src/lfx/src/lfx/services/settings/auth.py#L96-L104"
      }
    },
    "librechat-mfa": {
      "name": "LibreChat release source",
      "basis": "v0.8.9",
      "sources": {
        "sd3491c11f9d8": "https://github.com/LibreChat-AI/LibreChat/blob/v0.8.9/.env.example#L994-L998",
        "s8096433ea47a": "https://github.com/LibreChat-AI/LibreChat/blob/v0.8.9/docker-compose.yml#L7-L8",
        "sdc09127323cb": "https://github.com/LibreChat-AI/LibreChat/blob/v0.8.9/docker-compose.yml#L43-L44"
      }
    },
    "dify": {
      "name": "Dify documentation",
      "basis": "unknown",
      "sources": {
        "sc63a91c72255": "https://docs.dify.ai/en/self-host/deploy/quick-start/docker-compose",
        "s144cc3f563a1": "https://docs.dify.ai/en/self-host/deploy/configuration/environments",
        "sd5ae6b9492f0": "https://docs.dify.ai/en/api-reference/guides/get-started"
      }
    },
    "dify-1140": {
      "name": "Dify release",
      "basis": "1.14.0",
      "sources": {
        "s4c804288455b": "https://github.com/langgenius/dify/blob/1.14.0/docker/.env.example#L101-L104"
      }
    },
    "dify-1211": {
      "name": "Dify release",
      "basis": "1.21.1",
      "sources": {
        "s507863393601": "https://github.com/langgenius/dify/blob/1.21.1/docker/docker-compose.yaml#L747-L749",
        "saa9c4e46f384": "https://github.com/langgenius/dify/blob/1.21.1/docker/docker-compose.yaml#L600-L602",
        "se01850793a08": "https://github.com/langgenius/dify/blob/1.21.1/docker/docker-compose.yaml#L787",
        "s4d32cc3c051f": "https://github.com/langgenius/dify/blob/1.21.1/docker/docker-compose.yaml#L577-L602",
        "sfbd37ee6c431": "https://github.com/langgenius/dify/blob/1.21.1/docker/envs/core-services/api.defaults#L85-L86",
        "se3019c04c7df": "https://github.com/langgenius/dify/blob/1.21.1/docker/envs/core-services/plugin-daemon.defaults#L72",
        "s3e60077ea2c8": "https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/plugin.py#L590-L609",
        "s9a89d8ef73a1": "https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/wraps.py#L400-L413",
        "s44738ecde4cf": "https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/wraps.py#L118-L130",
        "sd104b35caf20": "https://github.com/langgenius/dify/blob/1.21.1/api/libs/login.py#L57-L69",
        "s485b021cf53f": "https://github.com/langgenius/dify/blob/1.21.1/api/libs/login.py#L162-L179",
        "s25d9e2b79da1": "https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/__init__.py#L14-L49",
        "s46ba481058f0": "https://github.com/langgenius/dify/blob/1.21.1/api/services/plugin/plugin_permission_service.py#L17-L31",
        "s1bf656ea18cf": "https://github.com/langgenius/dify/blob/1.21.1/api/controllers/common/wraps.py#L13-L35",
        "sf380a02d3f99": "https://github.com/langgenius/dify/blob/1.21.1/api/configs/enterprise/__init__.py#L38-L41",
        "s406037aed067": "https://github.com/langgenius/dify/blob/1.21.1/api/models/account.py#L322-L326",
        "s6139f1ef9a69": "https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/plugin.py#L1134-L1155",
        "s20803d2968a7": "https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/plugin.py#L193-L195",
        "s2e54843a1fed": "https://github.com/langgenius/dify/blob/1.21.1/api/services/plugin/plugin_permission_service.py#L39-L61",
        "s55c881b627c0": "https://github.com/langgenius/dify/blob/1.21.1/api/models/account.py#L116-L119",
        "sc40bd4fbd944": "https://github.com/langgenius/dify/blob/1.21.1/web/app/components/plugins/plugin-detail-panel/detail-header/hooks/use-plugin-operations.ts#L38",
        "sf9fe816f69da": "https://github.com/langgenius/dify/blob/1.21.1/web/app/components/plugins/plugin-detail-panel/detail-header/hooks/use-plugin-operations.ts#L59",
        "s35a48af2a094": "https://github.com/langgenius/dify/blob/1.21.1/web/app/components/integrations/tool-provider-list.tsx#L31-L34",
        "s83e25a2c76b2": "https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/models.py#L227-L249",
        "sd9fc424aab74": "https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/models.py#L278-L343",
        "s762c4dd8b927": "https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/models.py#L531-L572",
        "s19e2dfd36007": "https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/wraps.py#L516-L527",
        "s531957f15731": "https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/plugin.py#L1237-L1267",
        "sa1f18c41e5b0": "https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/plugin.py#L1299-L1319",
        "s7213417ea245": "https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/trigger_providers.py#L233-L234",
        "s9e18a75510cf": "https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/trigger_providers.py#L265-L266",
        "s658aebd091c5": "https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/trigger_providers.py#L300-L301",
        "s935eb9efa0d9": "https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/trigger_providers.py#L411-L412",
        "s27ec5850ba5a": "https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/trigger_providers.py#L444-L445",
        "sd6381ffddbf5": "https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/trigger_providers.py#L495-L496",
        "s544279eba58b": "https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/trigger_providers.py#L526-L527",
        "sc72bc8ab9555": "https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/trigger_providers.py#L551-L552",
        "s4b4db6e2e1d6": "https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/trigger_providers.py#L635-L636",
        "s2f3b8df86a4b": "https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/trigger_providers.py#L666-L667",
        "sda742e159344": "https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/trigger_providers.py#L689-L690",
        "scc30c723d8d5": "https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/workspace/trigger_providers.py#L715-L716",
        "sd63a9b64335f": "https://github.com/langgenius/dify/blob/1.21.1/docker/certbot/README.md#L7-L34",
        "s32bf6c8b8a0a": "https://github.com/langgenius/dify/blob/1.21.1/docker/envs/infrastructure/nginx.defaults#L7",
        "s215ee81ef02f": "https://github.com/langgenius/dify/blob/1.21.1/docker/envs/infrastructure/nginx.defaults#L12",
        "s35a06240167c": "https://github.com/langgenius/dify/blob/1.21.1/docker/nginx/conf.d/default.conf.template",
        "s08e81fe63025": "https://github.com/langgenius/dify/blob/1.21.1/docker/nginx/https.conf.template",
        "sd333edca1980": "https://github.com/langgenius/dify/blob/1.21.1/docker/.env.example#L1-L15",
        "se2c825fb4677": "https://github.com/langgenius/dify/blob/1.21.1/docker/docker-compose.yaml#L467",
        "s86371ba988f1": "https://github.com/langgenius/dify/blob/1.21.1/docker/docker-compose.yaml#L496",
        "s5b0584fbbaf0": "https://github.com/langgenius/dify/blob/1.21.1/docker/docker-compose.yaml#L513",
        "sbfd88c43a502": "https://github.com/langgenius/dify/blob/1.21.1/docker/docker-compose.yaml#L765",
        "s6532d850310c": "https://github.com/langgenius/dify/blob/1.21.1/docker/.env.example#L1-L6",
        "sfc5907b778f7": "https://github.com/langgenius/dify/blob/1.21.1/docker/envs/security.env.example#L42",
        "sc857d0b793f5": "https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/init_validate.py#L15",
        "s9477179550ab": "https://github.com/langgenius/dify/blob/1.21.1/api/controllers/console/wraps.py#L406-L409",
        "s4a5310556341": "https://github.com/langgenius/dify/blob/1.21.1/docker/envs/security.env.example#L39-L40",
        "sba88decfe0e5": "https://github.com/langgenius/dify/blob/1.21.1/docker/envs/core-services/api-worker.defaults#L57",
        "s78da56fa1cfc": "https://github.com/langgenius/dify/blob/1.21.1/docker/envs/databases/db-postgres.defaults#L8",
        "se3c31e858a8a": "https://github.com/langgenius/dify/blob/1.21.1/docker/envs/databases/redis.defaults#L8",
        "s463c79f37b88": "https://github.com/langgenius/dify/blob/1.21.1/docker/envs/core-services/api.defaults#L58",
        "sadc0a436774c": "https://github.com/langgenius/dify/blob/1.21.1/docker/envs/security.env.example#L25",
        "s3fcce538cb65": "https://github.com/langgenius/dify/blob/1.21.1/docker/envs/core-services/sandbox.defaults#L11",
        "s12ab09ac1efc": "https://github.com/langgenius/dify/blob/1.21.1/docker/envs/core-services/plugin-daemon.defaults#L69",
        "s30372ac2f3a1": "https://github.com/langgenius/dify/blob/1.21.1/docker/envs/core-services/plugin-daemon.defaults#L81",
        "s067949389c54": "https://github.com/langgenius/dify/blob/1.21.1/docker/envs/core-services/dify-agent.defaults#L9",
        "s784026dec4f5": "https://github.com/langgenius/dify/blob/1.21.1/docker/envs/core-services/dify-agent.defaults#L144",
        "s5eaa3f91aa04": "https://github.com/langgenius/dify/blob/1.21.1/docker/.env.example#L13-L15",
        "s2936c27c9108": "https://github.com/langgenius/dify/blob/1.21.1/docker/.env.example#L11",
        "sd26e1f461f6e": "https://github.com/langgenius/dify/blob/1.21.1/docker/envs/vectorstores/weaviate.defaults#L7-L12",
        "se339b0f3302b": "https://github.com/langgenius/dify/blob/1.21.1/docker/envs/vectorstores/weaviate.defaults#L24",
        "sa720be6e901f": "https://github.com/langgenius/dify/blob/1.21.1/docker/envs/core-services/api-worker.defaults#L466-L467",
        "s3ee84f4f52ce": "https://github.com/langgenius/dify/blob/1.21.1/docker/envs/core-services/sandbox.defaults#L5-L6",
        "s9f3b0e7b9b44": "https://github.com/langgenius/dify/blob/1.21.1/docker/docker-compose.yaml#L675-L694"
      }
    },
    "dify-console": {
      "name": "Dify console/config source",
      "basis": "d39d9ddb7430522e0c828c6953afdf773ba6e675",
      "sources": {
        "s3998f01569b8": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/common/wraps.py#L11-L32",
        "s39e0b615af71": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/configs/enterprise/__init__.py#L38-L41",
        "s09ea6abe9b9c": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/plugin.py#L1086-L1106",
        "s19d7f56161fe": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/types.ts#L267-L276",
        "s2a08cae5a24f": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/service/use-plugins.ts#L1151-L1156",
        "s951644d96965": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/use-reference-setting.ts#L28-L43",
        "s6bd02c94df1a": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/use-reference-setting.ts#L60-L100",
        "s044852759e49": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/plugin.py#L1109-L1131",
        "s76d59859d714": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/use-reference-setting.ts#L69-L88",
        "sa048a543f4e6": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-permissions.ts#L9-L23",
        "scc3b84b78c0d": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/i18n/locales/en-US/permission-keys.json#L59-L63",
        "s399ff5d5aeda": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/models/account.py#L192-L195",
        "s77b47ac9fa00": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/models/account.py#L40-L44",
        "s208c1c06d22a": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/services/enterprise/rbac_service.py#L428-L538",
        "s518259c2480c": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/services/enterprise/rbac_service.py#L673-L703",
        "s3e6f88e1a57a": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/services/enterprise/rbac_service.py#L745-L772",
        "sb23bb894ddfc": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/services/enterprise/rbac_service.py#L2272-L2302",
        "s9cd485b828ea": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/category-marketplace-panel.tsx#L17",
        "sb3bc0d1425d8": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/category-marketplace-panel.tsx#L36",
        "sb90e0fb1e302": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/category-marketplace-panel.tsx#L134-L144",
        "sc795f9b2ed97": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/category-marketplace-panel.tsx#L118",
        "s575627ec8c3e": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/permission-quick-panel.tsx#L12-L86",
        "s7dc13aef5fad": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/sidebar-actions.tsx#L166-L186",
        "s779d35e1fc6a": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/hooks/use-integration-permissions.ts#L29-L39",
        "sb17d290f2d56": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/index.tsx#L133-L148",
        "se02bce2f6852": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/index.tsx#L339-L346",
        "sd2d90d42f30e": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/index.tsx#L181-L191",
        "sbd1ca72bd374": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/tool-provider-list.tsx#L55-L65",
        "sf5c86e049d2e": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/tool-provider-list.tsx#L154-L175",
        "s06ba07d7da66": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/tool-provider-toolbar.tsx#L70-L73",
        "sbc685dcf7003": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/data-source-page-new/index.tsx#L60",
        "sb8f86bc4f4bb": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/data-source-page-new/index.tsx#L119",
        "s05472aad90f4": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/index.tsx#L58",
        "se2de0855cb5c": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/index.tsx#L249",
        "s0f3d19e35818": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/update-setting-dialog.tsx#L51-L63",
        "sf9038e18b7b7": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/service/use-plugins.ts#L1211-L1228",
        "s1c0e372be589": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/update-plugin/from-market-place.tsx#L134-L142",
        "s7829fba7e674": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/service/use-plugins.ts#L1357-L1363",
        "sd883fffdf223": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/services/enterprise/rbac_service.py#L397-L418",
        "s014e4df1afa1": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/services/enterprise/rbac_service.py#L875-L915",
        "sb7ca3bb6fae0": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/services/enterprise/base.py#L156-L217",
        "sd3fa73d1027a": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/update-setting-dialog.tsx#L204-L210",
        "s876dfc473a9a": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/update-setting-dialog.tsx#L316-L323",
        "s2112b388c56f": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/hooks/use-integration-permissions.ts#L6-L13",
        "sbe901a6a7f0f": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/hooks/use-integration-nav.ts#L13-L18",
        "sbda13d664203": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/index.tsx#L163-L185",
        "scac289555b3a": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/provider-added-card/index.tsx#L71-L90",
        "sfc9de05a028a": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/provider-added-card/index.tsx#L192-L240",
        "s28cfb7bf00e7": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/provider-added-card/index.tsx#L275-L313",
        "s94cb731c0870": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/sidebar-actions.tsx#L4",
        "s639011087db7": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/sidebar-actions.tsx#L19",
        "s105343711203": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/hooks/use-integration-permissions.ts#L1",
        "sad9867601cae": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/index.tsx#L17",
        "sd1ccd5c1f14e": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/tool-provider-toolbar.tsx#L8",
        "s8150a2c00c24": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/data-source-page-new/index.tsx#L16",
        "sd57be73324f5": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/index.tsx#L17",
        "sda012ab5d7e9": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/core/rbac/entities.py#L87",
        "s2af89a7038dc": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/models.py#L230",
        "sa2918cacd1a3": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/models.py#L279",
        "s1673e386a765": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/models.py#L328",
        "s8d5f79d0ec26": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/models.py#L529",
        "s4bb0a0eeb2a0": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/models.py#L551",
        "sb51b1499f921": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/plugin.py#L1197-L1204",
        "sbfcbae529e29": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/plugin.py#L1252-L1259",
        "s6c476bf132ca": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L202",
        "s94b83b2d3cee": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L238",
        "s7fc640d4ccb9": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L274",
        "s367962f4d79c": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L392",
        "s6da4c319106d": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L423",
        "se3b28934c4ab": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L467",
        "sec2d764f91e7": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L527",
        "s8da45f9dd494": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L719",
        "sd10985ef9729": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L766",
        "s85a542e32b74": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L795",
        "s327574b2d9cb": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L829",
        "sc5e7961007dd": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/use-reference-setting.ts#L63",
        "sa87241614900": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/use-reference-setting.ts#L92",
        "sc9b72b868ecf": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/use-reference-setting.ts#L136",
        "s8d2f67ff9555": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/hooks/use-integration-permissions.ts#L26",
        "s3bf45f5a91a3": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/hooks/use-integration-permissions.ts#L35",
        "sc62bdba064a2": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/plugin.py#L23-L33",
        "s68d054d9ebf4": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/plugin.py#L1197-L1226",
        "s450bad47112a": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/plugin.py#L1252-L1271",
        "s1862570b347e": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/services/enterprise/rbac_service.py#L103-L112",
        "s7e29bbf50ff2": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/services/enterprise/rbac_service.py#L1313-L1338",
        "s0e9483720cd2": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/index.tsx#L349-L388",
        "s8e2e80d03eee": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/tool-provider-list.tsx#L42-L46",
        "s29b9cc634e1d": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/update-plugin/from-market-place.tsx#L82-L123",
        "sfc379be2c044": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/update-plugin/from-market-place.tsx#L144-L170",
        "sfa219026ee75": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/index.tsx#L58-L73",
        "scf5e33e1e95c": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/step-by-step-tour/mount.tsx#L97-L98",
        "s8ae5919f70b4": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/step-by-step-tour/mount.tsx#L198-L201",
        "sf0fc667b31e6": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/step-by-step-tour/mount.tsx#L239-L244",
        "s94389798da1c": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/step-by-step-tour/mount.tsx#L539-L545",
        "sca5961dbc1aa": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/step-by-step-tour/mount.tsx#L554-L560",
        "s8d763bacab74": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/step-by-step-tour/mount.tsx#L693-L696",
        "s5c694d22de03": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/install-plugin/hooks/use-workspace-plugin-install-permission.ts#L31-L33",
        "s1a5a437e0484": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/wraps.py#L15",
        "sf9bd8659a8cd": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/wraps.py#L36-L38",
        "sf2ae29ee5c47": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/wraps.py#L402-L431",
        "s439984655581": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/models.py#L225-L256",
        "s307a2371e4e8": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/models.py#L274-L339",
        "s3cdacfb1771f": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/models.py#L519-L560",
        "s86b35372c7f6": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L201",
        "s7603cedbcb3f": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L237",
        "s4b59b4de9402": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L273",
        "sdb790150ee3c": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L391",
        "sc2b4709eac12": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L422",
        "s92e997729f73": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L466",
        "s222726205b90": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L526",
        "s86efe3a26494": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L718",
        "s96b8fa35f541": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L765",
        "sdccd2c887736": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L794",
        "s4a30b77c1d1d": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/controllers/console/workspace/trigger_providers.py#L828",
        "s680d91cba5e7": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/models/account.py#L64-L67",
        "s7b99e6c596aa": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/models/account.py#L218-L228",
        "sf54cd6706956": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/services/plugin/plugin_auto_upgrade_service.py#L264-L292",
        "sac4ac0700c45": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/api/services/plugin/plugin_auto_upgrade_service.py#L320-L374",
        "sd829381c4cc8": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/section-renderer.tsx#L79-L90",
        "s1be3b28bced1": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/section-renderer.tsx#L114-L142",
        "sbeb1dfd9dc22": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/plugin-category-page.tsx#L77-L86",
        "s8deb661dd291": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/plugins-panel.tsx#L240-L245",
        "sb21d74d5242e": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/plugins-panel.tsx#L313-L316",
        "s9120eb67bf27": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/filter-management/index.tsx#L29",
        "sf3053982deb5": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/filter-management/index.tsx#L52",
        "s583fe8e50483": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/page-header.tsx#L22",
        "se5da68cbe3ed": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/integrations/page-header.tsx#L47",
        "s91c1c3f70a6b": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/system-model-selector/index.tsx#L75",
        "scf7ab1e5f2bd": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/system-model-selector/index.tsx#L152-L172",
        "s36b585b52065": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/system-model-selector/index.tsx#L357-L364",
        "s6a7a838cdd95": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/service/common.ts#L159-L181",
        "s57a75b737921": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/provider-added-card/model-list.tsx#L72-L73",
        "s014eb452b618": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/provider-added-card/model-list.tsx#L144-L148",
        "sc3f1d34092e9": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/provider-added-card/model-list-item.tsx#L54",
        "sb249d98e9f38": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/provider-added-card/model-list-item.tsx#L66-L86",
        "s07afe941f336": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/provider-added-card/model-list-item.tsx#L138-L177",
        "s813074684a55": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/update-plugin/downgrade-warning.tsx#L11-L37",
        "s77f103a8f405": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/update-plugin/index.tsx#L19",
        "sc62845327ce8": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-detail-panel/detail-header/components/header-modals.tsx#L98-L116",
        "saa9feed8fad1": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-detail-panel/detail-header/hooks/use-detail-header-state.ts#L85-L100",
        "seb5dd87245cd": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-detail-panel/detail-header/hooks/use-plugin-operations.ts#L59-L67",
        "sc7329c1e6a78": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/workflow/block-selector/rag-tool-recommendations/uninstalled-item.tsx#L26",
        "sa25c3c12a7f1": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/workflow/block-selector/marketplace-plugin/item.tsx#L27",
        "s464c875d758a": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/workflow/block-selector/featured-triggers.tsx#L261",
        "s0c4f29c820b8": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/workflow/block-selector/featured-tools.tsx#L260",
        "sfed383e68a69": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/workflow/hooks/use-node-plugin-installation.ts#L206",
        "sb0179b200196": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/provider-added-card/quota-panel.tsx#L117-L118",
        "s0b0659a01890": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/header/account-setting/model-provider-page/model-selector/popup.tsx#L109",
        "s2e0bdffe3847": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/plugins/plugin-page/plugin-tasks/components/error-plugin-item.tsx#L30",
        "sefcd2a70d853": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/goto-anything/index.tsx#L244",
        "se9f48a8f0648": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/workflow/nodes/_base/components/switch-plugin-version.tsx#L36",
        "s63e59e6829fc": "https://github.com/langgenius/dify/blob/d39d9ddb7430522e0c828c6953afdf773ba6e675/web/app/components/workflow/nodes/_base/components/install-plugin-button.tsx#L21"
      }
    },
    "daemon-source": {
      "name": "Dify plugin daemon source",
      "basis": "1310a18b2f6bc6f18768a0a6265484830891433c",
      "sources": {
        "s629f3bfbae72": "https://github.com/langgenius/dify-plugin-daemon/blob/1310a18b2f6bc6f18768a0a6265484830891433c/internal/core/debugging_runtime/hooks.go#L158-L237",
        "s07045a0003da": "https://github.com/langgenius/dify-plugin-daemon/blob/1310a18b2f6bc6f18768a0a6265484830891433c/internal/core/debugging_runtime/runtime_intialization_handlers.go#L44-L75",
        "s2b36558b0078": "https://github.com/langgenius/dify-plugin-daemon/blob/1310a18b2f6bc6f18768a0a6265484830891433c/internal/core/debugging_runtime/runtime_intialization_handlers.go#L139-L183"
      }
    },
    "flowise": {
      "name": "Flowise documentation",
      "basis": "32d7f0cc7929bbd9e592cbc8e7a69bb82625f418",
      "sources": {
        "s6b48ea0e011f": "https://github.com/FlowiseAI/FlowiseDocs/blob/32d7f0cc7929bbd9e592cbc8e7a69bb82625f418/en/configuration/authorization/chatflow-level.md",
        "s1d0e2bdf3d31": "https://github.com/FlowiseAI/FlowiseDocs/blob/32d7f0cc7929bbd9e592cbc8e7a69bb82625f418/en/configuration/environment-variables.md",
        "s0d0ee2b98309": "https://github.com/FlowiseAI/FlowiseDocs/blob/32d7f0cc7929bbd9e592cbc8e7a69bb82625f418/en/configuration/sso.md",
        "s0b6eca9d60bd": "https://github.com/FlowiseAI/FlowiseDocs/blob/32d7f0cc7929bbd9e592cbc8e7a69bb82625f418/en/using-flowise/embed.md"
      }
    },
    "flowise-compose": {
      "name": "Flowise Compose",
      "basis": "flowise@3.1.4",
      "sources": {
        "sf143ef0db649": "https://github.com/FlowiseAI/Flowise/blob/flowise@3.1.4/docker/docker-compose.yml#L154-L155"
      }
    },
    "langflow-compose": {
      "name": "Langflow Compose",
      "basis": "c6dbca308dc85526d5cecb31211821ec4f5e1d05",
      "sources": {
        "s7f4564c949cb": "https://github.com/langflow-ai/langflow/blob/c6dbca308dc85526d5cecb31211821ec4f5e1d05/docker_example/docker-compose.yml"
      }
    },
    "langflow": {
      "name": "Langflow documentation",
      "basis": "unknown",
      "sources": {
        "s5cfeeba4d9b3": "https://docs.langflow.org/api-keys-and-authentication",
        "s885461210e4e": "https://docs.langflow.org/environment-variables",
        "s5a55bdef1f33": "https://docs.langflow.org/deployment-prod-best-practices",
        "sca4ee617805d": "https://docs.langflow.org/security",
        "sec83eaf2b841": "https://docs.langflow.org/authentication-overview"
      }
    },
    "librechat": {
      "name": "LibreChat documentation",
      "basis": "unknown",
      "sources": {
        "s41811a0d442f": "https://www.librechat.ai/docs/configuration/dotenv",
        "s70ac8e7c9504": "https://www.librechat.ai/docs/configuration/authentication",
        "s7896961bc713": "https://www.librechat.ai/docs/configuration/authentication/OAuth2-OIDC",
        "s43fbe74e3c42": "https://www.librechat.ai/docs/configuration/authentication/OAuth2-OIDC/keycloak",
        "s3f1c594392bc": "https://www.librechat.ai/docs/local/docker",
        "s432d72870381": "https://www.librechat.ai/docs/remote/nginx",
        "s9f9e35619ce7": "https://www.librechat.ai/docs/configuration/librechat_yaml/object_structure/actions"
      }
    },
    "docker": {
      "name": "Docker",
      "basis": "unknown",
      "sources": {
        "s351180c6678f": "https://docs.docker.com/engine/network/packet-filtering-firewalls/",
        "se716ad33db1f": "https://docs.docker.com/reference/compose-file/merge/",
        "s3e97c2c250b6": "https://docs.docker.com/reference/cli/docker/compose/ps/"
      }
    },
    "docker-merge": {
      "name": "Docker Compose merge source",
      "basis": "31d174d090fd7111ca2199ed54a3978e0d4ac74d",
      "sources": {
        "s72ea21230137": "https://github.com/docker/docs/blob/31d174d090fd7111ca2199ed54a3978e0d4ac74d/content/reference/compose-file/merge.md#L103-L115",
        "sc9bb17bb3323": "https://github.com/docker/docs/blob/31d174d090fd7111ca2199ed54a3978e0d4ac74d/content/reference/compose-file/merge.md#L142-L151",
        "s9d483ca7e4f4": "https://github.com/docker/docs/blob/31d174d090fd7111ca2199ed54a3978e0d4ac74d/content/reference/compose-file/merge.md#L184-L220"
      }
    },
    "compose-243": {
      "name": "Docker Compose go.mod",
      "basis": "v2.24.3",
      "sources": {
        "s025e0d398762": "https://github.com/docker/compose/blob/v2.24.3/go.mod#L9"
      }
    },
    "compose-244": {
      "name": "Docker Compose release source",
      "basis": "v2.24.4",
      "sources": {
        "s31edecddf3be": "https://github.com/docker/compose/blob/v2.24.4/go.mod#L9",
        "s6fc4eeeedfbd": "https://github.com/docker/compose/releases/tag/v2.24.4"
      }
    },
    "compose-go-rc2": {
      "name": "compose-go loader",
      "basis": "v2.0.0-rc.2",
      "sources": {
        "sc2bf2c1e7297": "https://github.com/compose-spec/compose-go/blob/v2.0.0-rc.2/loader/null.go#L41-L46"
      }
    },
    "compose-go-rc3": {
      "name": "compose-go reset loader",
      "basis": "v2.0.0-rc.3",
      "sources": {
        "s8d6dab78abf1": "https://github.com/compose-spec/compose-go/blob/v2.0.0-rc.3/loader/reset.go#L41-L50"
      }
    },
    "langflow-1130": {
      "name": "Langflow release notes",
      "basis": "v1.13.0",
      "sources": {
        "s23c8ff2e798d": "https://github.com/langflow-ai/langflow/releases/tag/v1.13.0"
      }
    },
    "flowise-release": {
      "name": "Flowise release",
      "basis": "flowise@3.1.4",
      "sources": {
        "scfc8c811f330": "https://github.com/FlowiseAI/Flowise/releases/tag/flowise@3.1.4",
        "s55f4fa5541b2": "https://github.com/FlowiseAI/Flowise/blob/flowise@3.1.4/packages/server/src/utils/validateKey.ts#L12-L23",
        "sb6a3707934cd": "https://github.com/FlowiseAI/Flowise/blob/flowise@3.1.4/packages/server/src/utils/buildChatflow.ts#L1029-L1035",
        "sc303a473662c": "https://github.com/FlowiseAI/Flowise/security/advisories/GHSA-cffm-583c-vffr",
        "s63b94a7a0c97": "https://github.com/FlowiseAI/Flowise/security/advisories/GHSA-vf3j-89vf-r697",
        "s10303d5e82f6": "https://github.com/FlowiseAI/Flowise/security/advisories/GHSA-rpcc-gw54-mfgx",
        "s066f3ae1fcd9": "https://github.com/FlowiseAI/Flowise/security/advisories/GHSA-27w2-26m5-x82c",
        "s088617aa036a": "https://github.com/FlowiseAI/Flowise/security/advisories/GHSA-jvx3-mjpw-r4gh",
        "s65d781470197": "https://github.com/FlowiseAI/Flowise/security/advisories/GHSA-ppmg-4cx6-95hh",
        "sedb0f0a75293": "https://github.com/FlowiseAI/Flowise/security/advisories/GHSA-vcwp-f9rq-3887",
        "s25e1454c4358": "https://github.com/FlowiseAI/Flowise/security/advisories/GHSA-x7x8-95gh-42xm",
        "s3797377155ed": "https://github.com/FlowiseAI/Flowise/security/advisories/GHSA-pwfj-wh95-7mwp",
        "s07f4fcbed383": "https://github.com/FlowiseAI/Flowise/security/advisories/GHSA-hx55-h48h-7rw9",
        "sd507941d6c7f": "https://github.com/FlowiseAI/Flowise/security/advisories"
      }
    },
    "flowise-announcement": {
      "name": "Flowise announcement and README",
      "basis": "unknown",
      "sources": {
        "sd668aa884ce8": "https://github.com/FlowiseAI/Flowise/discussions/6727",
        "s8658b69389c5": "https://github.com/FlowiseAI/Flowise#readme"
      }
    }
  },
  "claims": {
    "flowise-port": {"text": "Flowise PORT defaults 3000; Compose publishes ${PORT}:${PORT}. Guide advice: replace with host-loopback mapping.", "components": ["flowise", "flowise-compose"], "sources": ["flowise:s1d0e2bdf3d31", "flowise-compose:sf143ef0db649"], "status": "REASONED"},
    "langflow-port": {"text": "Langflow 1.14.1 settings default port 7860; example Compose publishes 7860:7860 and Postgres 5432:5432. Guide advice: keep database unpublished or private.", "components": ["langflow", "langflow-compose", "langflow-1141"], "sources": ["langflow:s885461210e4e", "langflow-compose:s7f4564c949cb", "langflow-1141:s0ff336331b5e", "langflow-1141:s0946956e8300"], "status": "REASONED"},
    "librechat-port": {"text": "LibreChat defaults 3080; Compose publishes ${PORT}:${PORT} and admin-panel ${ADMIN_PANEL_PORT:-3000}:3000. Guide advice: restrict both.", "components": ["librechat", "librechat-mfa"], "sources": ["librechat:s3f1c594392bc", "librechat-mfa:s8096433ea47a", "librechat-mfa:sdc09127323cb"], "status": "REASONED"},
    "compose-merge": {"text": "Override ports lists merge; !override replaces and !reset clears. Guide assessment: require Docker Compose 2.24.4+ for both; pinned v2.24.3 uses compose-go rc.2, whose loader handles !reset, while pinned v2.24.4 uses rc.3 with both tags. Later-release behaviour is not established by these pins.", "components": ["docker", "docker-merge", "compose-243", "compose-244", "compose-go-rc2", "compose-go-rc3"], "sources": ["docker:se716ad33db1f", "docker-merge:s72ea21230137", "docker-merge:sc9bb17bb3323", "docker-merge:s9d483ca7e4f4", "compose-243:s025e0d398762", "compose-244:s31edecddf3be", "compose-244:s6fc4eeeedfbd", "compose-go-rc2:sc2bf2c1e7297", "compose-go-rc3:s8d6dab78abf1"], "status": "REASONED"},
    "docker-firewall": {"text": "Docker published traffic can bypass UFW; removing or narrowing publications is required.", "components": ["docker"], "sources": ["docker:s351180c6678f"], "status": "REASONED"},
    "dify-ports": {"text": "Dify 1.21.1 Compose publishes nginx 80/443 and plugin debugging 5003 on every host address by default, with more vector-profile ports; EXPOSE_NGINX_SSL_PORT remains published when HTTPS serving is off.", "components": ["dify-1211"], "sources": ["dify-1211:s507863393601", "dify-1211:saa9c4e46f384", "dify-1211:se01850793a08"], "status": "REASONED"},
    "dify-debug-bind": {"text": "Dify 1.21.1 Compose pins daemon 0.6.17-local and publishes 5003 on all host interfaces; EXPOSE_PLUGIN_DEBUGGING_HOST is client destination, not bind control.", "components": ["dify-1211"], "sources": ["dify-1211:s4d32cc3c051f", "dify-1211:sfbd37ee6c431"], "status": "REASONED"},
    "daemon-listener": {"text": "Daemon 0.6.17 uses plaintext newline-delimited JSON TCP; PLUGIN_DEBUGGING_HOST/PORT map to remote-installing listener, default 0.0.0.0:5003.", "components": ["dify-1211", "daemon"], "sources": ["dify-1211:saa9c4e46f384", "dify-1211:se3019c04c7df", "daemon:s1665da45cb40", "daemon:s4525b4fdb037", "daemon:s023aca47e4d7", "daemon:s00d209e40cd4"], "status": "REASONED"},
    "daemon-key": {"text": "Per-tenant UUID debugging key has Redis bidirectional mappings with two-hour expiry; retrieval refreshes expiry, not key, and expiry leaves authenticated runtime connected.", "components": ["daemon"], "sources": ["daemon:sa7cfd4257fdf", "daemon:s7c76c20668fd", "daemon:s267fbadf975d"], "status": "REASONED"},
    "daemon-rejection": {"text": "Wrong key yields handshake failed, invalid key and closes; lookup is Redis-based and TCP key guessing has no rate limiter.", "components": ["daemon"], "sources": ["daemon:sdf4a42dc75d4", "daemon:s267fbadf975d", "daemon:s023aca47e4d7"], "status": "REASONED"},
    "daemon-handshake": {"text": "Daemon 0.6.17 refuses every registration message other than the handshake before the handshake has succeeded, and closes the connection.", "components": ["daemon"], "sources": ["daemon:s403b618cf2bc"], "status": "REASONED"},
    "daemon-preauth": {"text": "At daemon 0.6.10, non-handshake messages could parse/store declarations and buffer assets before authentication; the releases between 0.6.10 and 0.6.17 were not read.", "components": ["daemon-source"], "sources": ["daemon-source:s629f3bfbae72", "daemon-source:s07045a0003da", "daemon-source:s2b36558b0078"], "status": "REASONED"},
    "daemon-assets": {"text": "Asset limit compares decoded buffered bytes plus incoming base64 string length against 50 MiB; accepted chunks increment decoded length. Read at 0.6.10; the same lines stand at 0.6.17.", "components": ["daemon-source", "daemon"], "sources": ["daemon-source:s07045a0003da", "daemon:sdaf12ea76624"], "status": "REASONED"},
    "daemon-authority": {"text": "Key holder registers tenant runtime receiving invocation parameters/prompts/credentials and returning results; this alone does not demonstrate host shell execution.", "components": ["daemon"], "sources": ["daemon:s3a9508d32685", "daemon:sb8a2e117bf01", "daemon:s46e9bc98cc0a", "daemon:sc65c24169e66"], "status": "REASONED"},
    "debug-key-access": {"text": "At Dify 1.21.1, an initialized authenticated member with active workspace after setup can GET current workspace debugging-key under documented default permissions.", "components": ["dify-1211"], "sources": ["dify-1211:s3e60077ea2c8", "dify-1211:s9a89d8ef73a1", "dify-1211:s44738ecde4cf", "dify-1211:sd104b35caf20", "dify-1211:s485b021cf53f", "dify-1211:s25d9e2b79da1", "dify-1211:s46ba481058f0", "dify-1211:s1bf656ea18cf", "dify-1211:sf380a02d3f99"], "status": "REASONED"},
    "rbac-default": {"text": "RBAC_ENABLED defaults false and skips enterprise RBAC checks.", "components": ["dify-1211"], "sources": ["dify-1211:s1bf656ea18cf", "dify-1211:sf380a02d3f99"], "status": "REASONED"},
    "plugin-permission": {"text": "At Dify 1.21.1, no plugin-permission row allows every member to debug and only admin/owner to install; existing row default noone differs, and admins permits only admin/owner.", "components": ["dify-1211"], "sources": ["dify-1211:s25d9e2b79da1", "dify-1211:s46ba481058f0", "dify-1211:s406037aed067"], "status": "REASONED"},
    "debug-remedy": {"text": "If debugging is needed, this guide advises an admin or owner to POST /console/api/workspaces/current/plugin/permission/change with debug_permission=admins and the current install_permission (omitting it sets everyone, wider than the 1.21.1 default). The server requires is_admin_or_owner, which returns true with RBAC enabled and otherwise requires admin or owner.", "components": ["dify-1211"], "sources": ["dify-1211:s6139f1ef9a69", "dify-1211:s20803d2968a7", "dify-1211:s2e54843a1fed", "dify-1211:s55c881b627c0"], "status": "REASONED"},
    "debug-1211-ui": {"text": "At Dify 1.21.1 seven web files behind the older console reading are gone, the plugin detail header takes canUpdate from usePluginAccess, whose file was not read, and ToolProviderList accepts only the api and workflow categories, so it has no built-in tab.", "components": ["dify-1211"], "sources": ["dify-1211:sc40bd4fbd944", "dify-1211:sf9fe816f69da", "dify-1211:s35a48af2a094"], "status": "REASONED"},
    "debug-1211-models": {"text": "At Dify 1.21.1 the default-model save, model save and delete, and model enable and disable routes check PLUGIN_MODEL_CONFIG and, with RBAC off, require admin or owner.", "components": ["dify-1211"], "sources": ["dify-1211:s83e25a2c76b2", "dify-1211:sd9fc424aab74", "dify-1211:s762c4dd8b927", "dify-1211:s19e2dfd36007"], "status": "REASONED"},
    "debug-1211-routes": {"text": "At Dify 1.21.1 eight trigger-provider routes checking PLUGIN_PREFERENCES admit owner, admin or editor and four only owner or admin; the auto-upgrade change route refuses non-admins with RBAC off, and the exclude route has no role check of its own.", "components": ["dify-1211"], "sources": ["dify-1211:s531957f15731", "dify-1211:sa1f18c41e5b0", "dify-1211:s7213417ea245", "dify-1211:s9e18a75510cf", "dify-1211:s658aebd091c5", "dify-1211:s935eb9efa0d9", "dify-1211:s27ec5850ba5a", "dify-1211:sd6381ffddbf5", "dify-1211:s544279eba58b", "dify-1211:sc72bc8ab9555", "dify-1211:s4b4db6e2e1d6", "dify-1211:s2f3b8df86a4b", "dify-1211:sda742e159344", "dify-1211:scc30c723d8d5"], "status": "REASONED"},
    "debug-permission-read": {"text": "At the pinned Dify commit, usePluginPermissionSettings GETs /workspaces/current/plugin/permission/fetch typed as Permissions, which declares install_permission and debug_permission. This compile-time type does not prove the runtime fields.", "components": ["dify-console"], "sources": ["dify-console:s2a08cae5a24f", "dify-console:s19d7f56161fe"], "status": "REASONED"},
    "debug-ui-flags": {"text": "Dify's console canSetPermissions requires enterprise RBAC off and plugin.plugin_preferences (labelled \"Configure auto updates\"); canSetPluginPreferences checks that key without the RBAC-off condition. These are client-side UI flags, not server enforcement; the settings-access hook returns the mutation unconditionally.", "components": ["dify-console"], "sources": ["dify-console:s951644d96965", "dify-console:s6bd02c94df1a", "dify-console:scc3b84b78c0d"], "status": "REASONED"},
    "debug-ui-debug": {"text": "Dify's client-side console UI flag canDebugPlugin checks plugin.debug with enterprise RBAC enabled; otherwise it uses debug_permission. With RBAC explicitly false, the legacy helper permits the everyone value, permits admins only for a manager or owner, and otherwise refuses, including a missing UI value; permission fetch returns everyone when no row exists.", "components": ["dify-console"], "sources": ["dify-console:s76d59859d714", "dify-console:sa048a543f4e6", "dify-console:s044852759e49"], "status": "REASONED"},
    "debug-fallback-roles": {"text": "At the pinned Dify commit, fallback workspace lists and their role mapping include plugin.plugin_preferences for owner and admin, but not editor, normal or dataset_operator. MyPermissions.get uses those legacy snapshots when external RBAC is disabled (RBAC_ENABLED=false).", "components": ["dify-console"], "sources": ["dify-console:s208c1c06d22a", "dify-console:s518259c2480c", "dify-console:s3e6f88e1a57a", "dify-console:sb23bb894ddfc"], "status": "REASONED"},
    "debug-ui-render": {"text": "At the pinned Dify commit, CategoryMarketplacePanel imports usePluginSettingsAccess and reads canInstallPlugin. When the panel is expanded and neither loading nor showing an installed-ID error, it renders List with showInstallButton={canInstallPlugin}; this establishes that prop wiring, not a permission or preferences editor.", "components": ["dify-console"], "sources": ["dify-console:s9cd485b828ea", "dify-console:sb3bc0d1425d8", "dify-console:sb90e0fb1e302", "dify-console:sc795f9b2ed97"], "status": "REASONED"},
    "debug-ui-permission-editor": {"text": "From source reading at the pinned Dify commit, PermissionQuickPanel is the console's plugin-permission editor, offering everyone, admins and noone for install_permission and debug_permission. IntegrationSidebarUtilityActions renders it in a popover only when showPermissionQuickPanel and the fetched permission are set; useIntegrationPermissions sets that flag to canSetPermissions && !!permission.", "components": ["dify-console"], "sources": ["dify-console:s575627ec8c3e", "dify-console:s19d7f56161fe", "dify-console:s7dc13aef5fad", "dify-console:s779d35e1fc6a"], "status": "REASONED"},
    "debug-ui-permission-page": {"text": "From source reading at the pinned Dify commit, IntegrationsPage renders IntegrationSidebarUtilityActions when canDebugger or showPermissionQuickPanel is true, passing a change handler that copies the fetched permissions and replaces only the edited key. As canSetPermissions requires enterprise RBAC off, this code does not render PermissionQuickPanel with enterprise RBAC enabled.", "components": ["dify-console"], "sources": ["dify-console:sb17d290f2d56", "dify-console:se02bce2f6852", "dify-console:s779d35e1fc6a", "dify-console:s951644d96965"], "status": "REASONED"},
    "debug-ui-preferences": {"text": "From source reading at the pinned Dify commit, UpdateSettingDialog is the plugin auto-update preferences dialog: it reads the auto-upgrade settings and, from its Save button's handler, saves through a mutation posting to /workspaces/current/plugin/auto-upgrade/change. DataSourcePage and ModelProviderPage render it only when canSetPluginPreferences is true.", "components": ["dify-console"], "sources": ["dify-console:s0f3d19e35818", "dify-console:sd3fa73d1027a", "dify-console:s876dfc473a9a", "dify-console:sf9038e18b7b7", "dify-console:sbc685dcf7003", "dify-console:sb8f86bc4f4bb", "dify-console:s05472aad90f4", "dify-console:se2de0855cb5c"], "status": "REASONED"},
    "debug-ui-preferences-render": {"text": "From source reading at the pinned Dify commit, IntegrationsPage builds UpdateSettingDialog as the plugin-category toolbar action only when showPluginCategorySetting && pluginSettingCategory is truthy, which holds only with canSetPluginPreferences true on the builtin, trigger, agent-strategy or extension section. The section renderer hands it via PluginCategoryPage to PluginsPanel's toolbar.", "components": ["dify-console"], "sources": ["dify-console:sd2d90d42f30e", "dify-console:s779d35e1fc6a", "dify-console:s2112b388c56f", "dify-console:sbe901a6a7f0f", "dify-console:s0e9483720cd2", "dify-console:s8e2e80d03eee", "dify-console:sd829381c4cc8", "dify-console:s1be3b28bced1", "dify-console:sbeb1dfd9dc22", "dify-console:s8deb661dd291", "dify-console:sb21d74d5242e", "dify-console:s9120eb67bf27", "dify-console:sf3053982deb5", "dify-console:s583fe8e50483", "dify-console:se5da68cbe3ed"], "status": "REASONED"},
    "debug-ui-preferences-toolbar": {"text": "From source reading at the pinned Dify commit, ToolProviderToolbar renders its own UpdateSettingDialog only when passed no toolbar action and showToolsUpdateSetting, which ProviderList sets for the built-in tab with canSetPluginPreferences true.", "components": ["dify-console"], "sources": ["dify-console:sbd1ca72bd374", "dify-console:sf5c86e049d2e", "dify-console:s06ba07d7da66"], "status": "REASONED"},
    "debug-ui-preferences-scope": {"text": "From pinned Dify source, plugin.plugin_preferences gates ModelProviderPage's system model selector, warning and default-model queries, and provider cards' show-models buttons, model-list query and expanded list. SystemModelSelector saves default models and ModelList enables or disables models, both also checking plugin.model_config; this guide's assessment: both are plugin-preferences controls.", "components": ["dify-console"], "sources": ["dify-console:s951644d96965", "dify-console:s6bd02c94df1a", "dify-console:s05472aad90f4", "dify-console:sbda13d664203", "dify-console:scac289555b3a", "dify-console:sfc9de05a028a", "dify-console:s28cfb7bf00e7", "dify-console:sfa219026ee75", "dify-console:s91c1c3f70a6b", "dify-console:scf7ab1e5f2bd", "dify-console:s36b585b52065", "dify-console:s6a7a838cdd95", "dify-console:s57a75b737921", "dify-console:s014eb452b618", "dify-console:sc3f1d34092e9", "dify-console:sb249d98e9f38", "dify-console:s07afe941f336", "dify-console:s439984655581", "dify-console:s3cdacfb1771f"], "status": "REASONED"},
    "debug-ui-preferences-hooks": {"text": "From source reading at the pinned Dify commit, the step-by-step tour in mount.tsx uses plugin.plugin_preferences only to drop guide steps aimed at the builtin toolbar action's update-settings target. The hook useWorkspacePluginInstallPermission also computes canSetPluginPreferences without an RBAC-off condition; a bounded search found 11 non-test consumers, none reading it.", "components": ["dify-console"], "sources": ["dify-console:sd2d90d42f30e", "dify-console:scf5e33e1e95c", "dify-console:s8ae5919f70b4", "dify-console:sf0fc667b31e6", "dify-console:s94389798da1c", "dify-console:sca5961dbc1aa", "dify-console:s8d763bacab74", "dify-console:s5c694d22de03", "dify-console:sc7329c1e6a78", "dify-console:sa25c3c12a7f1", "dify-console:s464c875d758a", "dify-console:s0c4f29c820b8", "dify-console:sfed383e68a69", "dify-console:sb0179b200196", "dify-console:s0b0659a01890", "dify-console:s2e0bdffe3847", "dify-console:sefcd2a70d853", "dify-console:se9f48a8f0648", "dify-console:s63e59e6829fc"], "status": "REASONED"},
    "debug-ui-search": {"text": "This guide's assessment: a git grep of the pinned Dify web tree, tests excluded, for the import-path pattern update-setting-dialog' found lines naming UpdateSettingDialog only in IntegrationsPage, ToolProviderToolbar, DataSourcePage and ModelProviderPage. Other spellings, constructed paths, other access forms, out-of-repo code and other releases are not covered; no running console was observed.", "components": ["dify-console"], "sources": ["dify-console:sad9867601cae", "dify-console:sd1ccd5c1f14e", "dify-console:s8150a2c00c24", "dify-console:sd57be73324f5"], "status": "REASONED"},
    "debug-ui-search-panel": {"text": "This guide's assessment: a git grep of the pinned Dify web tree, tests excluded, for the import-path pattern permission-quick-panel' found lines naming PermissionQuickPanel only in sidebar-actions.tsx; the rest name only the PermissionSettingKey type. Other spellings, constructed paths, other access forms, out-of-repo code and other releases are not covered; no running console was observed.", "components": ["dify-console"], "sources": ["dify-console:s639011087db7", "dify-console:s94cb731c0870", "dify-console:s105343711203"], "status": "REASONED"},
    "debug-ui-search-setters": {"text": "This guide's assessment: a git grep of the pinned Dify web tree, tests excluded, for setPluginPermissionSettings and setReferenceSettings found, outside the hooks that define them, only useIntegrationPermissions using setPluginPermissionSettings and no use of setReferenceSettings. Uses that never spell either name, out-of-repo code and other releases are not covered.", "components": ["dify-console"], "sources": ["dify-console:sc5e7961007dd", "dify-console:sa87241614900", "dify-console:sc9b72b868ecf", "dify-console:s8d2f67ff9555", "dify-console:s3bf45f5a91a3"], "status": "REASONED"},
    "debug-ui-exclude": {"text": "From source reading at the pinned Dify commit, the marketplace update dialog's exclude handler posts to /workspaces/current/plugin/auto-upgrade/exclude given a pluginId, from DowngradeWarningModal's exclude button. Of two non-test importers only HeaderModals supplies a pluginId and shows that modal, for a downgrade under auto-upgrade; the server removes the plugin from automatic updates.", "components": ["dify-console"], "sources": ["dify-console:s1c0e372be589", "dify-console:s7829fba7e674", "dify-console:s29b9cc634e1d", "dify-console:sfc379be2c044", "dify-console:s813074684a55", "dify-console:s77f103a8f405", "dify-console:sc62845327ce8", "dify-console:saa9feed8fad1", "dify-console:seb5dd87245cd", "dify-console:sf54cd6706956", "dify-console:sac4ac0700c45"], "status": "REASONED"},
    "debug-preferences-routes": {"text": "From pinned Dify source, plugin.py's auto-upgrade change and exclude routes apply rbac_permission_required with PLUGIN_PREFERENCES; common/wraps.py defines it, console wraps re-exports it, and it calls the view directly with RBAC_ENABLED false. With RBAC_ENABLED false the change handler then raises Forbidden for an account neither admin nor owner, and the exclude handler has no body check.", "components": ["dify-console"], "sources": ["dify-console:sc62bdba064a2", "dify-console:s68d054d9ebf4", "dify-console:s450bad47112a", "dify-console:s1a5a437e0484", "dify-console:sf9bd8659a8cd", "dify-console:s3998f01569b8"], "status": "REASONED"},
    "debug-preferences-model-routes": {"text": "From pinned Dify source, with RBAC_ENABLED false, models.py's default-model save and model save and delete routes require admin or owner, its model enable and disable routes have no role decorator, and trigger_providers.py's PLUGIN_PREFERENCES routes require owner, admin or editor for seven and admin or owner for four.", "components": ["dify-console"], "sources": ["dify-console:sf2ae29ee5c47", "dify-console:s439984655581", "dify-console:s307a2371e4e8", "dify-console:s3cdacfb1771f", "dify-console:s86b35372c7f6", "dify-console:s7603cedbcb3f", "dify-console:s4b59b4de9402", "dify-console:sdb790150ee3c", "dify-console:sc2b4709eac12", "dify-console:s92e997729f73", "dify-console:s222726205b90", "dify-console:s86efe3a26494", "dify-console:s96b8fa35f541", "dify-console:sdccd2c887736", "dify-console:s4a30b77c1d1d", "dify-console:s680d91cba5e7", "dify-console:s7b99e6c596aa", "dify-console:s399ff5d5aeda", "dify-console:s77b47ac9fa00", "dify-console:s3998f01569b8"], "status": "REASONED"},
    "debug-rbac-source": {"text": "From source reading at the pinned Dify commit, with RBAC_ENABLED true MyPermissions.get requests /rbac/my-permissions through EnterpriseRequest.send_inner_rbac_request. That method targets ENTERPRISE_RBAC_API_URL (falling back to ENTERPRISE_API_URL) with an Enterprise-Api-Secret-Key header, and the code says that method calls dify-enterprise; the workspace permission keys come from its response.", "components": ["dify-console"], "sources": ["dify-console:sb23bb894ddfc", "dify-console:sd883fffdf223", "dify-console:s014e4df1afa1", "dify-console:sb7ca3bb6fae0", "dify-console:s39e0b615af71"], "status": "REASONED"},
    "debug-rbac-roles": {"text": "From source reading at the pinned Dify commit, rbac_service.py's Roles.list reads enterprise role definitions, each with permission_keys, from /rbac/roles through the inner RBAC call, and only its legacy owner and admin lists assign plugin.plugin_preferences. This guide's assessment: enterprise role assignments for that key are held outside this repository.", "components": ["dify-console"], "sources": ["dify-console:s1862570b347e", "dify-console:s7e29bbf50ff2", "dify-console:s014e4df1afa1", "dify-console:s208c1c06d22a"], "status": "REASONED"},
    "debug-rbac-search": {"text": "This guide's assessment from a git grep of the pinned Dify api tree, tests excluded, for plugin_preferences and PLUGIN_PREFERENCES: hits are the permission enum, route checks and the legacy owner and admin fallback lists. Other spellings, constructed keys, other access forms, role data outside this repository (such as langgenius/rbac or dify-enterprise) and other releases are not covered.", "components": ["dify-console"], "sources": ["dify-console:sda012ab5d7e9", "dify-console:s2af89a7038dc", "dify-console:sa2918cacd1a3", "dify-console:s1673e386a765", "dify-console:s8d5f79d0ec26", "dify-console:s4bb0a0eeb2a0", "dify-console:sb51b1499f921", "dify-console:sbfcbae529e29", "dify-console:s6c476bf132ca", "dify-console:s94b83b2d3cee", "dify-console:s7fc640d4ccb9", "dify-console:s367962f4d79c", "dify-console:s6da4c319106d", "dify-console:se3b28934c4ab", "dify-console:sec2d764f91e7", "dify-console:s8da45f9dd494", "dify-console:sd10985ef9729", "dify-console:s85a542e32b74", "dify-console:s327574b2d9cb", "dify-console:s208c1c06d22a"], "status": "REASONED"},
    "debug-rbac-comment": {"text": "This guide's assessment: at the pinned Dify commit, a source comment above the legacy owner and admin fallback lists says to keep them aligned with langgenius/rbac's built-in workspace roles; that comment does not establish which roles hold plugin.plugin_preferences under enterprise RBAC.", "components": ["dify-console"], "sources": ["dify-console:s208c1c06d22a"], "status": "REASONED"},
    "debug-ui-limits": {"text": "This guide's assessment: the cited Dify files do not establish plugin.plugin_preferences role assignments under external or enterprise RBAC, or which permission or preferences controls a given role sees in a running console; the render conditions are client-side source readings. This guide still advises using the permission-change API when debugging is needed, or disabling the listener otherwise.", "components": ["dify-console"], "sources": ["dify-console:sb23bb894ddfc", "dify-console:s9cd485b828ea", "dify-console:sb3bc0d1425d8", "dify-console:sb90e0fb1e302", "dify-console:s09ea6abe9b9c", "dify-console:s7dc13aef5fad", "dify-console:sb7ca3bb6fae0"], "status": "REASONED"},
    "debug-disable": {"text": "PLUGIN_REMOTE_INSTALLING_ENABLED defaults true; false prevents TCP startup and removes debugging-key route, while ports: !reset [] separately removes publication.", "components": ["daemon", "docker"], "sources": ["daemon:s218fdd5f96d6", "daemon:s253f1f55b8a8", "daemon:s4353cc7cf1c1", "docker:se716ad33db1f"], "status": "REASONED"},
    "verify-debug-config": {"text": "Merged Compose changes from published 5003/default-enabled to no publication and explicit false with the override, seen with docker compose config on a runner; the listener itself was not tried.", "components": ["dify-1211", "daemon", "docker"], "sources": ["dify-1211:s4d32cc3c051f", "daemon:s218fdd5f96d6", "daemon:s253f1f55b8a8", "daemon:s4353cc7cf1c1", "docker:se716ad33db1f"], "status": "REASONED"},
    "flowise-tls": {"text": "Guide advice: reach Flowise over loopback, an SSH tunnel or a private network, never through a public proxy or a public tunnel.", "components": ["flowise-announcement", "flowise-release"], "sources": ["flowise-announcement:sd668aa884ce8", "flowise-announcement:s8658b69389c5", "flowise-release:sc303a473662c", "flowise-release:s63b94a7a0c97", "flowise-release:s10303d5e82f6", "flowise-release:s066f3ae1fcd9", "flowise-release:s088617aa036a", "flowise-release:s65d781470197"], "status": "REASONED"},
    "librechat-tls": {"text": "LibreChat documented TLS uses nginx upstream localhost:3080; TRUST_PROXY defaults 1 and must match proxy hops.", "components": ["librechat"], "sources": ["librechat:s432d72870381", "librechat:s41811a0d442f"], "status": "REASONED"},
    "langflow-tls": {"text": "Langflow 1.14.1 LANGFLOW_SSL_CERT_FILE/KEY_FILE settings feed native TLS; guide assessment: a proxy remains a place for login/MFA.", "components": ["langflow", "langflow-1141"], "sources": ["langflow:s885461210e4e", "langflow-1141:sa958040ea6ad", "langflow-1141:s0946956e8300", "langflow-1141:s65c5fa594a7e", "langflow-1141:s846be602e1ec", "langflow-1141:s5eb647479fe4", "langflow-1141:scdc0606b6180", "langflow-1141:s2f92c7e1a2bf"], "status": "REASONED"},
    "langflow-cookies": {"text": "Langflow 1.14.1 LANGFLOW_ACCESS_SECURE and LANGFLOW_REFRESH_SECURE default false. Guide advice: set both true behind HTTPS.", "components": ["langflow", "langflow-1141"], "sources": ["langflow:s885461210e4e", "langflow-1141:sa7972641da37", "langflow-1141:sd16d4e603160", "langflow-1141:s78b41f086a88"], "status": "REASONED"},
    "dify-tls": {"text": "Certbot challenge/domain/email and fullchain.pem/privkey.pem precede certificate update; as the Dify certbot README directs, enable HTTPS and recreate nginx; default HTTPS false, protocols TLSv1.2 TLSv1.3. Guide advice: add certbot to COMPOSE_PROFILES instead of passing --profile certbot, which drops the database and Weaviate from the service list (16, 14 and 17 services on a runner).", "components": ["dify-1211"], "sources": ["dify-1211:sd63a9b64335f", "dify-1211:s32bf6c8b8a0a", "dify-1211:s215ee81ef02f"], "status": "REASONED"},
    "dify-urls": {"text": "Guide advice: set CONSOLE_API_URL, CONSOLE_WEB_URL and APP_WEB_URL to public HTTPS. Secure cookies need both CONSOLE_API_URL and CONSOLE_WEB_URL to start with https.", "components": ["dify"], "sources": ["dify:sc63a91c72255", "dify:s144cc3f563a1"], "status": "REASONED"},
    "dify-public": {"text": "Guide advice: claim /install through a tunnel first, then publish nginx for TLS or move it to other loopback ports behind your own proxy. Dify 1.21.1's nginx templates hold no redirect to HTTPS, so port 80 serves plain HTTP while it is open.", "components": ["dify-1211"], "sources": ["dify-1211:s35a06240167c", "dify-1211:s08e81fe63025", "dify-1211:s507863393601"], "status": "REASONED"},
    "dify-block": {"text": "Guide advice: before the first start of Dify 1.21.1, run the block. It needs Docker Compose 2.35.0, as .env.example asks, refuses existing data, containers and unknown names, and writes .env last.", "components": ["dify-1211"], "sources": ["dify-1211:sd333edca1980", "dify-1211:se2c825fb4677", "dify-1211:s86371ba988f1", "dify-1211:s5b0584fbbaf0", "dify-1211:sbfd88c43a502"], "status": "REASONED"},
    "dify-check": {"text": "Guide advice: check configuration before the start and running containers after it, and again after each upgrade. The check compares with the defaults published in envs and does not judge a value chosen by hand.", "components": ["dify-1211", "docker"], "sources": ["dify-1211:s6532d850310c", "docker:s3e97c2c250b6"], "status": "REASONED"},
    "dify-bootstrap": {"text": "INIT_PASSWORD defaults empty and holds at most 30 characters; set it before first up to gate /install and claim admin privately. It has no effect once setup is complete.", "components": ["dify", "dify-1211"], "sources": ["dify:sc63a91c72255", "dify:s144cc3f563a1", "dify-1211:sfc5907b778f7", "dify-1211:sc857d0b793f5", "dify-1211:s9477179550ab"], "status": "REASONED"},
    "dify-secret": {"text": "SECRET_KEY signs tokens and file URLs and encrypts system-level OAuth client credentials; left empty, Dify generates one in storage. Changing it breaks what the old key signed; guide assessment: stored OAuth client credentials then cannot be read.", "components": ["dify", "dify-1211"], "sources": ["dify:sc63a91c72255", "dify:s144cc3f563a1", "dify-1211:s4a5310556341"], "status": "REASONED"},
    "dify-registration": {"text": "ALLOW_REGISTER=false default closes ordinary self-registration, but not invitations or /install bootstrap.", "components": ["dify-1211"], "sources": ["dify-1211:sba88decfe0e5"], "status": "REASONED"},
    "dify-db-redis": {"text": "Replace DB_PASSWORD and REDIS_PASSWORD defaults, published in Dify 1.21.1 envs; a CELERY_BROKER_URL of your own must carry the same Redis password.", "components": ["dify-1211"], "sources": ["dify-1211:s78da56fa1cfc", "dify-1211:se3c31e858a8a", "dify-1211:s463c79f37b88"], "status": "REASONED"},
    "dify-existing": {"text": "On an existing deployment change the database password on the server first, then DB_PASSWORD. Keep SECRET_KEY, unless it is the one Dify's Docker files published from 0.2.1 to 1.14.0; then replace it.", "components": ["dify", "dify-1140"], "sources": ["dify-1140:s4c804288455b", "dify:sc63a91c72255", "dify:s144cc3f563a1"], "status": "REASONED"},
    "dify-sandbox": {"text": "Replace CODE_EXECUTION_API_KEY/SANDBOX_API_KEY published default together.", "components": ["dify-1211"], "sources": ["dify-1211:sadc0a436774c", "dify-1211:s3fcce538cb65"], "status": "REASONED"},
    "dify-plugin-keys": {"text": "Replace PLUGIN_DAEMON_KEY and PLUGIN_DIFY_INNER_API_KEY published defaults; Dify says to keep working values when upgrading.", "components": ["dify", "dify-1211"], "sources": ["dify:sc63a91c72255", "dify:s144cc3f563a1", "dify-1211:s12ab09ac1efc", "dify-1211:s30372ac2f3a1"], "status": "REASONED"},
    "dify-agent-keys": {"text": "Guide advice: replace the published DIFY_AGENT_API_TOKEN and DIFY_AGENT_SERVER_SECRET_KEY defaults, and set the empty DIFY_AGENT_LOCAL_SANDBOX_AUTH_TOKEN. Signing key needs unpadded base64url of 32 random bytes.", "components": ["dify", "dify-1211"], "sources": ["dify:sc63a91c72255", "dify-1211:s067949389c54", "dify-1211:s784026dec4f5", "dify-1211:s5eaa3f91aa04"], "status": "REASONED"},
    "dify-weaviate": {"text": "Weaviate runs by default at Dify 1.21.1 with anonymous access on and a published key. Guide advice: replace WEAVIATE_API_KEY and matching allowed keys; disable anonymous access.", "components": ["dify-1211"], "sources": ["dify-1211:s2936c27c9108", "dify-1211:sd26e1f461f6e", "dify-1211:se339b0f3302b"], "status": "REASONED"},
    "dify-api": {"text": "App Bearer keys are separate from console accounts; as the Dify API documentation advises, create per app and keep calls/keys on the backend.", "components": ["dify"], "sources": ["dify:sd5ae6b9492f0"], "status": "REASONED"},
    "flowise-accounts": {"text": "From v3.0.1, email/password accounts use JWT HTTP-only cookies; old FLOWISE_USERNAME/PASSWORD are deprecated migration settings; claim admin privately.", "components": ["flowise-auth"], "sources": ["flowise-auth:s5dbe0bf437da"], "status": "REASONED"},
    "flowise-secrets": {"text": "Randomize JWT_AUTH_TOKEN_SECRET, JWT_REFRESH_TOKEN_SECRET, EXPRESS_SESSION_SECRET default flowise, and TOKEN_HASH_SECRET; APP_URL defaults localhost:3000.", "components": ["flowise-auth", "flowise"], "sources": ["flowise-auth:s5dbe0bf437da", "flowise:s1d0e2bdf3d31"], "status": "REASONED"},
    "flowise-encryption": {"text": "FLOWISE_SECRETKEY_OVERWRITE supplies stored-credential encryption key; otherwise it lives under SECRETKEY_PATH.", "components": ["flowise"], "sources": ["flowise:s1d0e2bdf3d31"], "status": "REASONED"},
    "flowise-prediction": {"text": "Chatflow without assigned key is public by ID; assign per-chatflow API key (DefaultKey is precreated), Bearer requests reject missing key with 401.", "components": ["flowise", "flowise-release"], "sources": ["flowise:s6b48ea0e011f", "flowise-release:s55f4fa5541b2", "flowise-release:sb6a3707934cd"], "status": "REASONED"},
    "langflow-auto": {"text": "Langflow 1.14.1 settings source AUTO_LOGIN defaults False (1.12.6 defaulted True; v1.13.0 release notes list the change); pinned official image Dockerfiles set false; explicitly disable it and set a superuser password other than legacy langflow; username defaults langflow and password defaults empty.", "components": ["langflow", "langflow-1141", "langflow-1126", "langflow-1130"], "sources": ["langflow:s5cfeeba4d9b3", "langflow:s885461210e4e", "langflow-1141:s44e5541a33ae", "langflow-1141:s5100c81ff36f", "langflow-1141:s1a30a53f257c", "langflow-1141:s700d52d272b0", "langflow-1141:sf20d2526876d", "langflow-1141:s430636d3000f", "langflow-1141:s8045717a6c21", "langflow-1141:sd16d4e603160", "langflow-1141:s78b41f086a88", "langflow-1126:sd7fd176a7394", "langflow-1130:s23c8ff2e798d"], "status": "REASONED"},
    "langflow-upgrade": {"text": "Before moving an auto-login install to a release that disables auto-login, set a strong password on the existing account, keep database, configuration directory and encryption key, and set LANGFLOW_SUPERUSER and LANGFLOW_SUPERUSER_PASSWORD to it; startup does not overwrite a non-legacy password.", "components": ["langflow"], "sources": ["langflow:s5cfeeba4d9b3"], "status": "REASONED"},
    "langflow-secret": {"text": "Guide advice: set permanent random LANGFLOW_SECRET_KEY. Documented auto-generated key is unsuitable for production. Langflow's prod-profile preflight checks require LANGFLOW_SECRET_KEY from the environment as a usable Fernet key.", "components": ["langflow"], "sources": ["langflow:s5a55bdef1f33"], "status": "REASONED"},
    "langflow-signup": {"text": "NEW_USER_IS_ACTIVE defaults False but ENABLE_SIGNUP True. Guide advice: disable signup and keep activation requirement.", "components": ["langflow"], "sources": ["langflow:s885461210e4e"], "status": "REASONED"},
    "langflow-api": {"text": "With auto-login off, POST /api/v1/run/<flow-id> needs x-api-key; create it in settings, since the Langflow 1.14.1 api-key CLI refuses without auto-login. SKIP_AUTH_AUTO_LOGIN defaults false, applies only with auto-login and is slated for removal.", "components": ["langflow", "langflow-1141"], "sources": ["langflow:s5cfeeba4d9b3", "langflow:s885461210e4e", "langflow-1141:sc4fccade3237"], "status": "REASONED"},
    "langflow-host": {"text": "Langflow 1.14.1 settings default HOST localhost; guide assessment: bridged containers need 0.0.0.0 plus host-loopback publication and injected env_file/environment; rolling docs remain unversioned.", "components": ["langflow", "langflow-compose", "langflow-1141"], "sources": ["langflow:s885461210e4e", "langflow-compose:s7f4564c949cb", "langflow-1141:s0ff336331b5e", "langflow-1141:s0946956e8300"], "status": "REASONED"},
    "librechat-bootstrap": {"text": "First registered user becomes admin. Guide advice: close ALLOW_REGISTRATION after claiming it.", "components": ["librechat"], "sources": ["librechat:s3f1c594392bc", "librechat:s41811a0d442f"], "status": "REASONED"},
    "librechat-sso": {"text": "Guide advice: for SSO-only, disable email login and deliberately enable social registration/login; configure OPENID_* and optional required role with provider allowlist and MFA.", "components": ["librechat"], "sources": ["librechat:s41811a0d442f", "librechat:s70ac8e7c9504", "librechat:s7896961bc713", "librechat:s43fbe74e3c42"], "status": "REASONED"},
    "librechat-secrets": {"text": "CREDS_KEY is 32 bytes, CREDS_IV 16; JWT secrets at least 32 bytes. Blank values bootstrap keys with persistence caveats; retired JWT defaults are refused.", "components": ["librechat"], "sources": ["librechat:s41811a0d442f"], "status": "REASONED"},
    "librechat-urls": {"text": "DOMAIN_CLIENT and DOMAIN_SERVER must use public HTTPS URL.", "components": ["librechat"], "sources": ["librechat:s41811a0d442f", "librechat:s432d72870381"], "status": "REASONED"},
    "mfa": {"text": "Only LibreChat documents instance-wide native MFA enforcement, for local and LDAP accounts. Guide advice: elsewhere use provider or fronting MFA, except that Flowise stays private with SSO off. Flowise SSO is Enterprise; Langflow offers external JWT/JWKS.", "components": ["flowise", "langflow", "librechat"], "sources": ["flowise:s0d0ee2b98309", "langflow:sec83eaf2b841", "librechat:s70ac8e7c9504"], "status": "REASONED"},
    "librechat-mfa": {"text": "At v0.8.9 ENFORCE_TWO_FACTOR_AUTHENTICATION=true, default false, requires two-factor authentication for local and LDAP accounts, not for OpenID, SAML or social sign-in; an account without it gets no session until enrolled.", "components": ["librechat-mfa", "librechat"], "sources": ["librechat-mfa:sd3491c11f9d8", "librechat:s70ac8e7c9504"], "status": "REASONED"},
    "containment": {"text": "Guide advice: treat editor as code/SSRF authority; isolate runtime, limit mounts/privileges and default-deny egress including metadata; rotate exposed provider keys. For local development where untrusted or LLM-generated code may run, Langflow's security page says to consider an isolated, containerized environment; for third-party deployments it advises network-level isolation.", "components": ["langflow", "flowise", "librechat", "dify-1211"], "sources": ["langflow:sca4ee617805d", "flowise:s1d0e2bdf3d31", "librechat:s9f9e35619ce7", "dify-1211:sa720be6e901f"], "status": "REASONED"},
    "flowise-guards": {"text": "Guide advice: keep HTTP_SECURITY_CHECK and CUSTOM_MCP_SECURITY_CHECK enabled. Flowise's recommended production settings set both to true. Disabling MCP check permits arbitrary command execution.", "components": ["flowise"], "sources": ["flowise:s1d0e2bdf3d31"], "status": "REASONED"},
    "langflow-guards": {"text": "LANGFLOW_ALLOW_CUSTOM_COMPONENTS=false blocks user-authored component code and registered built-in code-execution components. Langflow's page calls such flags authorization controls, not an isolation boundary.", "components": ["langflow"], "sources": ["langflow:s5cfeeba4d9b3"], "status": "REASONED"},
    "librechat-actions": {"text": "Unset actions.allowedDomains allows public domains with private-target SSRF checks; configured allowlist denies others, and a private destination also needs an allowedAddresses entry.", "components": ["librechat"], "sources": ["librechat:s9f9e35619ce7"], "status": "REASONED"},
    "dify-ssrf": {"text": "Guide advice: keep Dify SSRF proxy for sandbox and HTTP-request nodes. HTTP allowlists do not contain arbitrary local tools.", "components": ["dify-1211"], "sources": ["dify-1211:sa720be6e901f", "dify-1211:s3ee84f4f52ce", "dify-1211:s9f3b0e7b9b44"], "status": "REASONED"},
    "verify-network": {"text": "Guide advice: inventory all listeners and actual Publishers. Direct TCP 5003 success proves exposure, refusal/timeout needs same-host reachable control and merged-model evidence.", "components": ["dify-1211", "daemon", "docker"], "sources": ["dify-1211:s4d32cc3c051f", "daemon:s253f1f55b8a8", "docker:s3e97c2c250b6", "docker:s351180c6678f"], "status": "REASONED", "verify": [1, 2]},
    "verify-editor": {"text": "Curl checks transport only; fresh unauthenticated browser must show login, and /install must be already claimed rather than open admin setup. For Flowise, which is at end of life, any answer from outside is a finding.", "components": ["dify", "flowise-auth", "langflow", "librechat"], "sources": ["dify:sc63a91c72255", "flowise-auth:s5dbe0bf437da", "langflow:s5cfeeba4d9b3", "librechat:s70ac8e7c9504"], "status": "REASONED", "verify": [3]},
    "verify-dify": {"text": "Direct /v1/parameters matched pair expects missing-Bearer 401 and valid-key parameters 200; app_unavailable 400 is inconclusive; bundled nginx is not strict api-service attribution.", "components": ["dify"], "sources": ["dify:sd5ae6b9492f0"], "status": "REASONED", "verify": [4]},
    "verify-flowise": {"text": "Assigned-key chatflow prediction must reject missing key and return real output with valid Bearer key; keyless flow is public.", "components": ["flowise", "flowise-release"], "sources": ["flowise:s6b48ea0e011f", "flowise-release:s55f4fa5541b2", "flowise-release:sb6a3707934cd"], "status": "REASONED", "verify": [4]},
    "verify-langflow": {"text": "Run API must reject absent x-api-key and return real output with valid key; routing, transport or validation errors are inconclusive.", "components": ["langflow"], "sources": ["langflow:s5cfeeba4d9b3"], "status": "REASONED", "verify": [4]},
    "flowise-eol": {"text": "Flowise reached end of life on 31 August 2026 and its repository is archived; 3.1.4 is the last release. Guide advice: no new use; keep a running instance unreachable from outside and plan a move.", "components": ["flowise-release", "flowise-announcement"], "sources": ["flowise-announcement:sd668aa884ce8", "flowise-announcement:s8658b69389c5", "flowise-release:scfc8c811f330"], "status": "REASONED"},
    "flowise-advisories": {"text": "Six advisories of 10 September 2026, two critical and four high, give 3.1.4 and earlier as affected and name no fixed version. Guide advice: keep SSO sign-in off, and give accounts and API keys only to trusted people.", "components": ["flowise-release"], "sources": ["flowise-release:sc303a473662c", "flowise-release:s63b94a7a0c97", "flowise-release:s10303d5e82f6", "flowise-release:s066f3ae1fcd9", "flowise-release:s088617aa036a", "flowise-release:s65d781470197"], "status": "REASONED"},
    "flowise-compromise": {"text": "Guide advice: treat a Flowise that was reachable from outside as broken into; take it off the network, check it, put no new secret into it and replace every secret it held or could reach. To go on using it, set it up anew on a clean host from a clean image.", "components": ["flowise-release", "flowise-auth", "flowise"], "sources": ["flowise-release:sc303a473662c", "flowise-release:s63b94a7a0c97", "flowise-release:s10303d5e82f6", "flowise-release:s066f3ae1fcd9", "flowise-release:s088617aa036a", "flowise-release:s65d781470197", "flowise-auth:s5dbe0bf437da", "flowise:s1d0e2bdf3d31", "flowise-release:sd507941d6c7f"], "status": "REASONED"},
    "flowise-widget": {"text": "The chat widget is a script on a web page that is given the instance's address as apiHost. Guide advice: a private instance has no public widget; keep no port open for it. Remove CORS_ORIGINS=* and IFRAME_ORIGINS=* if they were set for it.", "components": ["flowise"], "sources": ["flowise:s0b6eca9d60bd"], "status": "REASONED"},
    "flowise-314": {"text": "Advisories of 31 August 2026, critical ones among them, give 3.1.3 and earlier as affected and 3.1.4 as the fix. Guide advice: while moving, run 3.1.4 and nothing older.", "components": ["flowise-release"], "sources": ["flowise-release:sedb0f0a75293", "flowise-release:s25e1454c4358", "flowise-release:s3797377155ed", "flowise-release:s07f4fcbed383"], "status": "REASONED"},
    "flowise-older": {"text": "Older advisories without a fixed version exist too, critical ones among them; whether a later release fixed them was not checked.", "components": ["flowise-release"], "sources": ["flowise-release:sd507941d6c7f"], "status": "REASONED"}
  }
}
````
<!-- version-basis:end -->
