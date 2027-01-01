# Full-stack JS frameworks: SvelteKit, Nuxt, Vite

SvelteKit and Nuxt are JavaScript frameworks for web apps with server code; Vite is a build tool. This guide helps your AI assistant deploy them securely, including SvelteKit's loopback bind and proxy trust, no secrets in public config, auth on every server entry point, and no Vite server in production.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/frontend-frameworks.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against SvelteKit adapter-node @sveltejs/adapter-node@6.0.8 and @sveltejs/adapter-node@5.5.8, SvelteKit documentation and source @sveltejs/kit@3.7.0 and @sveltejs/kit@2.70.4, SvelteKit 3.0.0 changelog @sveltejs/kit@3.0.0, Nuxt manifest and lockfile v4.7.1, Nuxt documentation 4.x, and Nuxt output source v4.7.1, plus 6 more recorded bases; 5 further sources carry no recorded version. Metadata reviewed 2026-12-26; documentation checked September 2026. The guide records 50 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

SvelteKit, Nuxt, and Vite-based apps built by AI assistants inherit the same traps as [nextjs.md](nextjs.md): a server bind that can default wide open, a proxy that has to be explicitly trusted before secure cookies and correct origins work, and a public-env prefix that ships anything given it straight to the browser. Each framework also has more than one server entry point (endpoints, server routes, load functions), and a check placed in only one of them leaves the others open, exactly as with Next.js layouts versus Server Actions. The server-bind defaults are that SvelteKit's Node adapter binds `0.0.0.0` in adapter-node 6.0.8 and 5.5.8, Nuxt's Nitro `node-server` sets no listen host by default (read at nitropack 2.14.0) so Node listens on all interfaces, and Vite's dev server defaults to `localhost` as of Vite 8.4.6.

SvelteKit statements here cover `@sveltejs/kit@3.7.0` with adapter-node 6.0.8, and the last releases of the previous majors, `@sveltejs/kit@2.70.4` with adapter-node 5.5.8. Where the two differ, the text says so.

## SvelteKit (`adapter-node`)

The built server "will accept connections on `0.0.0.0` using port 3000" by default (host and port in adapter-node 6.0.8 and 5.5.8; the port default applies only when `SOCKET_PATH` is unset or empty, and none of this applies when systemd socket activation hands the process a socket); override with `HOST` and `PORT`:

```bash
HOST=127.0.0.1 PORT=3000 node build
```

Behind a reverse proxy, set `ORIGIN` (for example `ORIGIN=https://app.example.com`) so SvelteKit computes the correct origin for redirects and cookies. SvelteKit 3 adds a `paths.origin` configuration option, fixed at build time. When it is set, adapter-node 6.0.8 ignores `ORIGIN` and prints a warning. adapter-node 6.0.0 removed the `ORIGIN` variable and 6.0.2 brought it back for apps that do not set `paths.origin`. Guide advice: on adapter-node 6.0.0 or 6.0.1 set `paths.origin` or upgrade, because `ORIGIN` alone does nothing there. `PROTOCOL_HEADER` and `HOST_HEADER` (for example `x-forwarded-proto` and `x-forwarded-host`) let it read the real scheme and host from the proxy; the docs caution to set these only behind a trusted reverse proxy, since an untrusted client could otherwise spoof them. `ADDRESS_HEADER` and `XFF_DEPTH` do the same for the client's real IP. Guide advice: terminate TLS at that reverse proxy ([nginx.md](nginx.md), [caddy.md](caddy.md)) and keep the Node server on loopback behind it.

A fixed, trusted origin also limits a server-side request forgery (SSRF) advisory, GHSA-prjg-x2qj-wj3g. It covers `@sveltejs/kit` 2.70.3 and earlier and lists 2.70.4 as patched, and the 2.70.4 source and changelog carry the fix (its text also says "Fixed in version 3.0.0"). SvelteKit's own server-side fetches followed redirects, so an attacker who could influence the request origin could reach an internal service. The advisory names adapter-node with unvalidated `Host` or forwarded headers as an example. It says the fix "does not validate or restrict the origin of the initial request", so set the origin on a patched release too.

**Several advisories list no fixed 2.x release** of `@sveltejs/kit`. Without the experimental remote functions flag: GHSA-x35v-76jc-m8f5 (denial of service in route matching), GHSA-4f37-qxr7-j52m (cache poisoning) and GHSA-pfhg-q3qv-9q6r (open redirect through `use:enhance`). With remote functions: GHSA-59wf-wmcq-r5j8, GHSA-c35j-4mwc-3m4j, GHSA-5r92-qw5m-rwrr, GHSA-3r8g-jcqq-3p5j (high), GHSA-6cf5-gc4q-fm3x and GHSA-p442-5rpj-jqg7. In the CSRF check: GHSA-mqj6-p822-rq2j. The advisories give workarounds: for GHSA-mqj6-p822-rq2j, reject cross-origin state-changing requests by checking `Origin` in `handle` or in the endpoint; for GHSA-p442-5rpj-jqg7, do not iterate private `query.live` functions with identical arguments in one request. Exporting them is the other workaround, but an exported function gets a public HTTP endpoint: check authorization and validate the argument inside it first. Guide advice: move to `@sveltejs/kit` 3.4.1 or later, the lowest 3.x release that holds all of these fixes. The GHSA-x35v-76jc-m8f5 fix does not cover every route shape; keep at most 1 parameter in each directory of a route and at most 1 rest parameter (`[...name]`) in the whole route.

CSRF: in production, SvelteKit checks the `Origin` header of a POST, PUT, PATCH, or DELETE request whose `Content-Type` is `application/x-www-form-urlencoded`, `multipart/form-data`, or `text/plain`. It answers 403 unless the header matches the server's origin or an allowed one. The pinned `@sveltejs/kit@3.7.0` source also checks a request with no `Content-Type` or with `text/ping`; 2.70.4 checks those three and `application/x-sveltekit-formdata`, which 3.7.0 checks too. GHSA-mqj6-p822-rq2j says some browser-generated requests to `+server` endpoints missed this check up to 3.4.0, is fixed in 3.4.1 and lists no fixed 2.x release. The check does not cover a JSON body or any other content type, so give those requests their own origin or session check.

`csrf.trustedOrigins` is an allowlist (default empty) of specific origins permitted to submit forms cross site; only `'*'` trusts every origin, and the pinned type documentation calls that generally not recommended. The older switch `csrf.checkOrigin` (default `true`) is deprecated in `@sveltejs/kit@2.70.4` and was removed in `@sveltejs/kit@3.0.0`, whose changelog lists the removal in favor of `trustedOrigins`. A remote function request other than GET with a foreign `Origin` is refused in both, and 3.7.0's source says `trustedOrigins` is not honored there.

Public env, SvelteKit 3: the pinned `@sveltejs/kit@3.7.0` documentation has you declare variables in `src/env.ts`. Every variable there is private by default, and `public: true` exposes it to the browser through `$app/env/public`. Never set `public: true` on a secret; a `PUBLIC_` name is not what decides it there (this guide's reading). The `$env/*` modules are deprecated in SvelteKit 3 and are to be removed in SvelteKit 4.

Public env, SvelteKit 2: the pinned `@sveltejs/kit@2.70.4` type documentation describes `env.publicPrefix` (default `PUBLIC_`) as the prefix that signals an environment variable is safe to expose to client-side code, and points to `$env/static/public` and `$env/dynamic/public`. Treat every variable with that prefix as public and never give a secret that prefix.

Keep secrets in modules SvelteKit treats as server-only ([secrets.md](secrets.md)). SvelteKit statically traces import chains and errors if client code imports one, even through a dynamic `import()`. The two majors differ in what counts:

- SvelteKit 3.7.0: `$app/env/private`, a `server` segment in the filename such as `secrets.server.ts`, or a `server` directory anywhere in the project except inside `src/routes` or the `static` directory.
- SvelteKit 2.70.4: `$env/static/private`, `$env/dynamic/private`, a `.server` filename such as `secrets.server.js`, or anything under `$lib/server/`. A `server` directory outside `src/lib` is not protected there.

GHSA-m9j8-jcmv-hp69 (high) says this import guard could fail in `@sveltejs/kit` 3.0.0 to 3.1.0 for server-only imports made through `src/params.js`, "potentially exposing secrets"; 3.1.1 fixes it. Guide advice: if you built with one of those releases and `src/params.js` imported a server-only module, upgrade, rebuild and rotate the secrets it could reach.

None of this gates a request for you by default. The pinned SvelteKit load documentation and server/client source show layout and page `load` functions run concurrently unless a child calls `await parent()`, and a layout `load` does not run on every request. A `+layout.server.js` guard therefore cannot be relied on to protect a sibling `+page.server.js` load function before it uses protected data; the routing documentation says `+layout` has no effect on `+server.js`, and the form-actions documentation says actions are exported from `+page.server.js`. SvelteKit page dispatch calls form actions before page loads, so a layout guard cannot be relied on to protect a form action. Guide advice: check the session before protected work in each page load, form action and `+server.js` endpoint, the same pattern as the Next.js Data Access Layer in [nextjs.md](nextjs.md). The pinned hooks documentation describes `handle` in `hooks.server.js` for server requests, including prerendering, and returning a `Response` before `resolve` renders the route. The runtime invokes `handle` after checks that can return first, including cross-origin remote and form requests, hash-routing rejections and rerouted prerendered resources; it therefore does not run for every request received by the SvelteKit server. The 3.7.0 auth page advises matching on `event.route.id` in `handle`, because a check on `event.url.pathname` for `/admin` can be bypassed with the encoded `/%61dmin`. In adapter-node 6.0.8 and 5.5.8, client assets and already prerendered pages are served before SSR and do not reach `handle` through that adapter. Guide advice: use `handle` to check the session and block unauthorized SvelteKit requests that reach it; a hook that only redirects unauthenticated page navigation or only attaches identity to `event.locals` leaves directly reached `+server.js` endpoints and form actions open unless they check it. For a client-initiated remote function request, the runtime can take the page path and search from request headers and resolve `event.url`, `route` and `params` in `handle` from that path; the pinned hooks documentation describes these as calling-page fields rather than the generated endpoint. The pinned remote-functions documentation says the same about these `RequestEvent` properties inside remote functions. In 3.7.0 that holds for `form` and `command` functions: reading them inside a `query` function throws an error. SvelteKit's own client sends no page headers for a query, but a crafted request can, so `handle` must not trust `event.url`, `event.route` or `event.params` of any remote request. In 2.70.4 it holds for every remote function. Both majors warn never to use these fields to authorize data access because request values can be manipulated. The 3.7.0 documentation says you must run authentication checks directly inside each remote function that needs them. GHSA-p442-5rpj-jqg7 says a private `query.live` function's own authorization logic could be skipped in 2.61.0 to 3.4.0, with the experimental remote functions flag on; 3.4.1 fixes it, and no fixed 2.x release is listed. Guide advice: do not rely on those fields alone to decide what is authorized; check the session and enforce authorization for the specific resource where it is served, since a session check alone does not authorize access to that resource. Wire real authentication with an identity provider or library per [oidc-integration.md](oidc-integration.md), not a client-side redirect alone. The pinned SvelteKit auth page says auth cookies can be checked inside server hooks and the user information stored in `locals`, and it points to setting up Better Auth through the Svelte CLI, or to a guide for building your own (Pilcrow's Auth Book in 3.7.0, the Lucia guide in 2.70.4); it names no built-in sign-in or MFA feature (this guide's reading). Guide advice: get MFA from the identity provider wired per [oidc-integration.md](oidc-integration.md) ([mfa.md](mfa.md)), or from a login proxy in front of the app per [fronting-auth.md](fronting-auth.md).

## Nuxt (Nitro server routes)

Files under `server/api/`, `server/routes/`, and `server/middleware/` are auto-registered Nitro handlers exported with `defineEventHandler()`, and a handler in `server/middleware/` runs before every other server route. Nuxt ships no built-in authentication, and the cited Nuxt server directory page names no MFA setting (this guide's reading). Guide advice: get sign-in and MFA from an identity provider per [oidc-integration.md](oidc-integration.md) ([mfa.md](mfa.md)), or from a login proxy in front of the app per [fronting-auth.md](fronting-auth.md). A middleware handler can enforce access if it throws (for example `createError` with a 401 or 403); the Nuxt server directory page says middleware should not return anything or close or respond to the request; in this guide's reading, a response therefore belongs in a route handler. A middleware that only attaches `event.context.auth` for other handlers to read has not enforced anything, and every handler that reads it still has to check it itself:

```ts
// server/api/admin.ts: the route checks for itself; the middleware only sets event.context.auth
export default defineEventHandler((event) => {
  if (!event.context.auth?.user) {
    event.node.res.statusCode = 401
    return { message: 'Not authenticated' }
  }
})
```

This snippet has no import line: it calls `defineEventHandler` without one. This guide reads that as Nuxt's auto imports, which the [Nuxt v4.7.1 README](https://github.com/nuxt/nuxt/blob/v4.7.1/README.md) lists for components, composables and utils without naming `defineEventHandler`, so the snippet needs only the Nuxt project and no install line of its own. In v4.7.1 the `experimental.nitroAutoImports` option controls the server-side auto imports; it is on by default and off by default from compatibility version 5. With it off, this guide expects the snippet to need an import line. That README creates a project with `npm create nuxt@latest <my-project>`, a create command rather than a package install line, and this guide's Nuxt basis is v4.7.1.

Guide advice: run Nuxt 4.7.0 or later, and keep the check inside each handler and page data source. Do not let a `routeRules` entry or a path match in `server/middleware/` be the only gate. The advisories below say how such a gate was bypassed; each names 4.x ranges that this guide read in December 2026:

- GHSA-vrh2-cfcx-c3fg: a repeated or leading encoded slash bypasses route rules on catch-all page routes (with nitropack 2, on catch-all server handlers too), 4.0.0 up to but not including 4.7.0, fixed in 4.7.0.
- GHSA-jxc9-w3j6-pwp2: route rules for a page are not applied to its `_payload.json` when a broader cache rule covers that URL, 4.0.0 up to but not including 4.7.0, fixed in 4.7.0.
- GHSA-r99w-jh2x-3mg9: a leading `//` in the path bypasses `server/middleware` path checks on page routes, 4.6.0 to 4.6.3, fixed in 4.6.4.
- GHSA-9473-5f9j-94wq (high): remote code execution through server island props, 4.0.0 up to but not including 4.5.1, fixed in 4.5.1. It needs a server island whose props reach Vue's dynamic component resolution, also by attribute fallthrough: an island whose root is a `@nuxt/ui` or `reka-ui` component is enough; the advisories tie this to `vue.runtimeCompiler` (off by default); upgrade even with it off. GHSA-48hr-524c-v5w3 (medium) needs no compiler on the same islands: it renders a chosen globally registered component or HTML element, not code, in 3.1.0 to 3.21.9 and 4.0.0 to 4.5.0, fixed in 3.21.10 and 4.5.1. The fix rejects only a top-level `as` prop. So in every version, also after the upgrade: declare the props an island accepts or set `inheritAttrs: false` on it, do not pass an island prop into `<component :is>`, `resolveDynamicComponent` or `h()`, or into a component prop that chooses what to render, such as `as`, and choose by a fixed list of imported components instead. Also avoid registering sensitive components globally.

Nuxt 3 has reached end of life and gets no fix for five of the advisories in this section: GHSA-vrh2-cfcx-c3fg, GHSA-jxc9-w3j6-pwp2, GHSA-96x6-fvhx-49hg, GHSA-648h-gw55-m2g7 and GHSA-h5xj-x893-p5f7. GHSA-9473-5f9j-94wq also affects Nuxt 3 from 3.4.0, and 3.21.10 fixes it.

Nuxt's production server is Nitro's `node-server` preset (the fallback when no preset is named). It reads the listen host from `NITRO_HOST` or `HOST` with no default (nitropack 2.14.0, which Nuxt v4.7.1 locks), so with neither set Node listens on all interfaces. Confirm the bind with the listener check under Verify. Bind it to loopback behind your reverse proxy, which terminates TLS per [nginx.md](nginx.md) or [caddy.md](caddy.md), with `NITRO_HOST=127.0.0.1`, and set `NITRO_PORT`:

```bash
NITRO_HOST=127.0.0.1 NITRO_PORT=3000 node .output/server/index.mjs
```

`runtimeConfig` splits the same way as Next's env prefix: keys directly on `runtimeConfig` are "only available within server-side"; keys under `runtimeConfig.public` are "also exposed to the client-side". Environment variables override both, using an uppercase `NUXT_` prefix with underscores between key segments: private keys just need `NUXT_` (for example `NUXT_API_SECRET`), public keys need `NUXT_PUBLIC_` (for example `NUXT_PUBLIC_API_BASE`). The docs warn not to "expose runtime config keys to the client-side by either rendering them or passing them to `useState`" even when they are private on the server.

Private `runtimeConfig` values can also leak in these ways, by Nuxt's advisories. The first two need a dev server that others can reach, for example with `--host`:

- GHSA-648h-gw55-m2g7: the dev server serves the Nitro development bundle, which holds private values resolved at build time, 4.0.0 up to but not including 4.6.3, fixed in 4.6.3.
- GHSA-h5xj-x893-p5f7: it also serves the output of an earlier `nuxt build` or `nuxt generate`, 4.0.0 up to but not including 4.7.0, fixed in 4.7.0. Output written to other locations is not covered by that fix.
- GHSA-96x6-fvhx-49hg: in production, the message and data of an unhandled server rendering error reach the client, including a failed request's URL and any token in it, 4.0.0 up to but not including 4.6.4, fixed in 4.6.4.

Both dev server advisories say values left empty in `nuxt.config` and supplied through `NUXT_*` variables are not exposed that way. Guide advice: supply every secret that way, keep the dev server on localhost, and rotate a secret that an affected release may have exposed.

## Vite (dev and preview servers)

Both are development tooling, not a production server: the `vite preview` docs say plainly "do not use this as a production server as it's not designed for it." Deploy the built `dist/` behind a real server, CDN, or your platform's hosting per [paas.md](paas.md) instead. Guide advice: TLS, authentication and MFA belong to whatever serves the built `dist/`, or to a login proxy in front of it per [fronting-auth.md](fronting-auth.md), not to the Vite dev or preview server.

`server.host` defaults to `'localhost'` (as of Vite 8.4.6); setting it to `true` or `0.0.0.0` makes the dev server listen on all addresses, including the LAN, which is fine for testing from a phone on a trusted network but should not be left on elsewhere. `server.allowedHosts` defaults to `[]`, which still auto-permits localhost, `.localhost`, and IP addresses; setting it to `true` disables the check entirely, and the docs warn this "allows any website to send requests to your dev server through DNS rebinding attacks, allowing them to download your source code and content." Prefer an explicit hostname allowlist over `true`.

A dev server exposed with `--host` or `server.host` has these published holes, and a release in the range needs an upgrade before any such use:

- GHSA-p4f5-76q4-ffq7 (critical): an HTTP request can run code on the machine that runs the dev server. It affects 8.3.0 to 8.3.6, 8.2.0 to 8.2.4, 8.0.0 to 8.1.6, 7.0.0 to 7.3.7 and 4.0.0 to 6.4.5. The fixes are 8.3.7, 8.2.5, 8.1.7, 7.3.8 and 6.4.6.
- GHSA-rq7h-c2jc-7f22 and GHSA-vfpm-58rq-9qcg: file content outside `server.fs` can be read, under the conditions each advisory lists. Both affect 8.3.0 to 8.3.2 and are fixed in 8.3.3; see each advisory for older lines.

Guide advice: Vite 8.4.6 is outside these ranges, but still keep the dev server on localhost.

Public env: the pinned Vite 8.4.6 env guide says variables prefixed with `VITE_` are exposed in client-side source code after bundling, that their values are bundled into your source code at build time, and that they should not contain sensitive information such as API keys. `envPrefix` customizes that prefix and defaults to `VITE_` in the pinned source, and Vite 8.4.6 throws an error when `envPrefix` contains an empty string, which it says could lead to unexpected exposure of sensitive information. The pinned `loadEnv` also takes prefixed variables already set in the process environment, not only those in `.env` files, so a `VITE_` variable that a CI job sets is exposed too (this guide's reading of the pinned source). Guide advice: never give a secret the `VITE_` prefix or any custom `envPrefix` value, and keep secrets on a backend server ([secrets.md](secrets.md)).

## Verify

REASONED: output-path coverage per the cited SvelteKit adapter-node, Nitro and Vite pinned sources; no framework application or production build is available in the authoring environment, so the paths were checked against those sources rather than a built tree. Run from the project root after a production build. The paths below cover default SvelteKit adapter-node output (`build/client` plus the separate `build/prerendered`), Nuxt/Nitro public output (`.output/public`, including copied public assets and prerendered pages), and a plain Vite client build (`dist`, including copied public assets). They exclude adapter-node server output and Nitro `.output/server`.

REASONED: scan coverage and the dist/server classification per the design of the block itself and the cited output-path sources; no real framework production build is available in the authoring environment, so none was scanned. The scan's fixture, syntax and stub checks, none of them on a real build, are listed under Verification record at the end of this section. Before running, adjust the scan block's directory list for your actual adapter, Nitro preset or configured output directories. The block always scans all of `dist`, following symlinks, so it never misses a browser-served file. In a Vite SSR layout, where `dist/server` holds the server build, a result whose matches are all under `dist/server/` is reported as server output rather than as a client leak, and any other result is a FINDING, with its `dist/server/` matches labelled as server output. Confirm that `dist/server` is server-only in your deployment before treating a server-output result as clean. Include any separately deployed static assets and prerendered HTML, and, apart from `dist` (scanned whole, as described above), never select a parent containing server-only output. This file scan does not inspect dynamically rendered HTML or API responses.

REASONED: following block; private-route denial and Host handling, with the proxy cookie and redirect checks in the prose after the next block; the client-secret scan is the next block. No deployed framework application or run outcome is recorded here; expectations are reasoned from the guide and its cited framework documentation. The private-route and spoofed-Host requests take the application's host name once, on a guarded `set --` line that refuses example.com, example.net, example.org and their subdomains. The block exits 1 if `/api/private` answers a 2xx without a session cookie, 3 if it answers anything else but 401 or if either request fails, and otherwise 0; a curl exit 52 on the spoofed-Host request, where the server closes without a response as nginx's `return 444` does, is not a failure. That request pins HTTP/1.1 with `--http1.1`, because exit 52 is curl's HTTP/1.1 reading of that close, and curl may otherwise negotiate HTTP/2 with a listener that sets `http2 on`, as the HTTPS server block in [nginx.md](nginx.md) does. The spoofed-Host result stays for you to judge. It has not been run against a deployment; its syntax and curl-stub checks are listed under Verification record below.

```bash
(                                       # a subshell, so your own script arguments are untouched
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_APP_HOST'   # the deployed application's public host name, no scheme, user name, port, path, query, fragment, percent sign or trailing dot: replace inside the quotes, keeping them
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
  set +e                                # errexit off here, so a request that fails is recorded below instead of ending the block
  set -- "$1" 0                         # the 2nd value is the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 0
  set -- "$1" "$2" "$(if curl -q -g -si -w '\n%{http_code}' "https://$1/api/private"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "${3##*$'\n'}" "${3%$'\n'*}"               # curl's exit status, then the response and its HTTP code
  set -- "$1" "$2" "$3" "${4%$'\n'*}" "${4##*$'\n'}"          # curl's exit status, the response, then the HTTP code
  if [ -n "$4" ]; then printf '%s\n' "${4%%$'\n'*}"; fi      # the status line: 401 with no session cookie, on all three frameworks
  case "$3:$5" in
    0:401) ;;
    0:2??) echo "FINDING: /api/private answered $5 with no session cookie"; set -- "$1" 1 ;;
    0:*) echo "HTTP $5 from /api/private is neither the 401 pass nor a 2xx finding; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
    *) echo "curl exit $3: the /api/private request failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
  esac
  # The spoofed Host header evil.example.com is a deliberately foreign value, so it stays as written.
  set -- "$1" "$2" "$(if curl -q -g -si --http1.1 "https://$1/" -H "Host: evil.example.com"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "${3##*$'\n'}" "${3%$'\n'*}"               # curl's exit status, then the response
  if [ -n "$4" ]; then printf '%s\n' "${4%%$'\n'*}"; fi      # the deployed application must not trust a spoofed Host
  case "$3" in
    0|52) ;;                            # a status line, or none when the server closes without a response (nginx's return 444 gives curl exit 52 over the HTTP/1.1 that --http1.1 pins above)
    *) echo "curl exit $3: the spoofed-Host request failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
  esac
  echo "block exit $2; the spoofed-Host status line, or its absence, is not classified, so judge it as the Host paragraph below the next block says"
  exit "$2"
)
```

```bash
# The browser-served paths are the four directory checks at the top of the block; adapt them for custom output or SSR before running.
# Search client assets and prerendered pages for the literal secret with a fixed-string match. The secret is prompted
# (input hidden) and reaches grep on stdin (-f - reads the patterns from stdin), never grep's argv; -l prints only
# file names, so a finding does not echo the secret. -R follows symlinks, so a linked asset is searched too; -D skip
# skips FIFOs, sockets and devices, so a linked pipe cannot stall the scan. Only the listed directories that exist
# are searched; adapter-node can produce two. The block refuses when none exists. grep's exit status is read
# separately, so an inherited `set -e` cannot abort on a clean result: 0 is a finding, 1 is clean, anything else is
# an error, with grep's own diagnostics left visible. A file grep lists alongside an error is classified as with 0,
# so a match outside dist/server/ is still a finding, and the error makes any other result inconclusive. Paste this
# subshell by itself: without bracketed paste, a line pasted after its closing ) becomes the search value instead,
# and its clean result then means nothing.
# The block exits 1 for a finding, 3 if the hidden prompt, ls or grep fails, 2 if a check refuses (no listed
# directory, a readonly name or IFS, or an empty secret), and 0 for a clean or server-output-only result.
(
  trap - DEBUG RETURN ERR  # assumes a clean shell (CONTRIBUTING rule 7): no inherited DEBUG trap, extdebug, function or alias
  set +x +a +e
  set --                                # the directories to search, kept in the positional parameters rather than a named variable
  if [ -d build/client ]; then set -- "$@" build/client; fi
  if [ -d build/prerendered ]; then set -- "$@" build/prerendered; fi
  if [ -d .output/public ]; then set -- "$@" .output/public; fi
  if [ -d dist ]; then set -- "$@" dist; fi
  [ "$#" -gt 0 ] || { echo 'no listed browser-served output directory here; build first and check the paths; not scanning'; exit 2; }
  { unset -n client_secret && unset -v client_secret; } 2>/dev/null ||
    { echo 'cannot initialize secret input; not scanning'; exit 2; }
  { unset -n IFS; } 2>/dev/null || { echo 'a readonly IFS is set in this shell; not scanning'; exit 2; }
  if IFS= read -r -s -p 'Secret value to search for (input hidden), then Enter: ' client_secret < /dev/tty; then
    printf '\n'
  else
    printf '\n'; echo 'secret input failed; not scanning'; exit 3   # every check above passed, so the failed prompt is inconclusive
  fi
  case "$client_secret" in
    ''|*[[:cntrl:]]*) echo 'the full secret value is required; not scanning'; exit 2 ;;
  esac
  set -- 0 "$@"                         # the block's status so far (1, a finding, outranks 3, inconclusive, which outranks 0), then the directories
  ls -d -- "${@:2}" || { echo "ls exit $?: the output directories could not be listed; inconclusive"; set -- 3 "${@:2}"; }   # confirm browser-served output paths
  # File names are not secret: capture them so matches under dist/server/ (a Vite SSR server build) are reported apart.
  set -- "$1" "$(if printf '%s\n' "$client_secret" | grep -RlF -D skip -f - -- "${@:2}"; then printf '\n0'; else printf '\n%s' "$?"; fi)" "${@:2}"
  set -- "$1" "${2##*$'\n'}" "${2%$'\n'*}" "${@:3}"         # status, grep's exit status, the matching file names, then the directories searched
  case "$2:$3" in
    0:*|*:?*)                           # grep's 0, or any status with files listed: grep exits 2 on a read error even after listing a match
      # FINDING is the default; only a positively classified all-dist/server/ result is reported as server output.
      printf '%s' "$3"
      if printf '%s' "$3" | grep -aq '^dist/server/' && ! printf '%s' "$3" | grep -aqv '^dist/server/'; then
        echo "server output only: every match is under dist/server/, which a Vite SSR build does not serve to browsers; confirm dist/server is server-only in your deployment before treating this as clean"
      else
        echo "FINDING: the secret is in the built client output"
        if printf '%s' "$3" | grep -aq '^dist/server/'; then echo "(of the files listed, those under dist/server/ are server output)"; fi
        set -- 1 "${@:2}"
      fi
      if [ "$2" != 0 ]; then echo "grep also exited $2, so some files were not searched; a FINDING above stands, and any other result is inconclusive"; [ "$1" = 1 ] || set -- 3 "${@:2}"; fi
      ;;
    1:*) echo "clean: secret not found in ${*:4}" ;;
    *) echo "error: grep exited $2, result inconclusive"; [ "$1" = 1 ] || set -- 3 "${@:2}" ;;
  esac
  echo "block exit $1; a server-output-only or clean result is not proof, so judge it as the paragraph after this block says"
  exit "$1"
)
```

REASONED: preceding block; the output-path listing and the client-secret scan, per the cited framework documentation and GNU grep manual entries; the private-route and spoofed-Host requests are in the block before it. Its fixture, tracing, shell-history, syntax and stub checks are listed under Verification record below; none of them ran against a real build or a service. The account-owner and transformation limits stated in this paragraph are documented, not demonstrated. The secret reaches grep on stdin, never argv; the hidden prompt keeps it out of shell history and the block's `set +x` keeps it out of `set -x` tracing, but this does not hide it from the account owner or root. Paste the secret alone at the hidden prompt: a multi-line paste leaves every line after the first for your shell to run. A clean grep result here is evidence, not proof: it means the literal value did not match in the directories searched, not that the secret cannot be present in some other form. A bundler could split, encode, or otherwise transform it, so check the exit code and confirm the directory actually exists rather than reading silence alone as clean.

REASONED: Host, proxy cookie, redirect and trusted-proxy checks per the cited SvelteKit adapter-node and core source, Vite server-options documentation, Nuxt runtime config documentation, the pinned Nuxt 4.7.1 package manifest and lockfile, nitropack 2.14.0 and h3 1.15.11 sources, and Node v22.22.1 HTTP documentation. No reverse proxy or deployed adapter is available in the authoring environment, so the outcomes of the Host, proxy cookie, redirect and trusted-proxy checks were not observed. The deployed application must not trust a spoofed Host. The supplied Vite allowlist reference covers its dev server. Guide assessment: for this probe, exposed means the application responds to the spoofed Host, so curl prints its first response line. Fixed means a fronting proxy or server refuses the unknown Host before the application; apply the default-server refusal pattern in [nginx.md](nginx.md) to the probed HTTPS listener. With a refusal response, curl prints its status line; with nginx return 444 closing without a response, curl prints no status line. Neither a status line nor silence alone proves which layer handled the request or whether the application builds URLs or redirects from Host. Correlate proxy and application logs with the probe and a working allowed-host control; inspect response headers and generated URLs separately to judge Host use. Adapter-node 6.0.8 uses `paths.origin`, else `ORIGIN`, else configured/request headers for the request origin; 5.5.8 has no `paths.origin` step. With neither set and no `PROTOCOL_HEADER`, both default the protocol to `https` and use the request `Host` header unless `HOST_HEADER` supplies one. Behind a reverse proxy, confirm cookies still carry `Secure` and redirects use an `https://` `Location` once `ORIGIN` or `paths.origin` (SvelteKit) is set. `NUXT_PUBLIC_...` is the public runtime-config prefix, exposed straight to the client bundle; it is not a trusted-proxy or secure-cookie setting and does nothing for this check. Nuxt 4.7.1 locks nitropack 2.14.0 and h3 1.15.11. In nitropack 2.14.0, for a non-static production build with no preset named or matched, nitropack falls back to `node-server`, whose entry runtime passes the h3 app through h3's `toNodeListener` to a Node HTTP or HTTPS server. In the traced adapter-node 6.0.8 and 5.5.8 handlers and SvelteKit Node request conversion, the configured origin or configured/request headers form the request URL without a Host allowlist. In the traced nitropack 2.14.0 node-server and app construction, the h3 app reaches Node HTTP or HTTPS without a Host allowlist. Nuxt v4.7.1 resolves h3 1.15.11: its traced request utilities read `Host` or optionally `x-forwarded-host` and construct a URL without an allowlist; the tagged source exports `toNodeListener`, which creates an event and calls `app.handler`, matching the adapter Nitro imports. Node v22.22.1 documents default rejection of an HTTP/1.1 request missing `Host`; that is not an allowed-host list. Guide assessment: these source paths do not establish a universal Host rejection outcome, how the hosting platform treats Host and forwarded headers, or a deployed cookie and redirect outcome. Guide assessment: Nuxt's own trusted-proxy and origin handling come from its deployment preset and hosting platform rather than one documented app-level variable. Guide advice: verify the equivalent behaviour against the deployed Nuxt preset and hosting platform, or whichever adapter you deploy with.

REASONED: following block; the production-server listener bind, with the loopback-bind controls set per the SvelteKit, Nuxt/Nitro and Vite sections above. No isolated (loopback-only) network namespace was available in the authoring environment, so no Nuxt (Nitro), SvelteKit adapter-node production server or Vite preview server was stood up without one. Their bind outcomes are reasoned from the cited defaults and were not observed, the block has not been run against a deployment, and its runs against bare Node listeners are listed under Verification record below. After starting the built server with the guide's loopback bind set (SvelteKit `HOST=127.0.0.1`, Nuxt `NITRO_HOST=127.0.0.1`, or Vite's `localhost` default), run `ss -Hltn 'sport = :3000'` on the server host. Exposed: a listener's Local Address is `0.0.0.0:3000`, `[::]:3000` or `*:3000`, an all-interface bind. The unset bind defaults differ: adapter-node defaults to `0.0.0.0`, per the cited adapter-node source; Nitro node-server has no default host, per the cited nitropack source, so Node listens on `::` when IPv6 is available, which in most operating systems may also accept IPv4, or on `0.0.0.0` otherwise, per the cited Node net documentation; Vite defaults to `localhost`, per the cited Vite source. Per the cited iproute2 source, ss prints an IPv6 wildcard listener as `[::]` when it is IPv6-only and as `*` otherwise. Fixed: every listener is `127.0.0.1:3000` or `[::1]:3000`, loopback only. The block compares the whole Local Address column, so `10.0.0.0:3000` is not read as `0.0.0.0:3000` and `[::1]:3000` is not read as `[::]:3000`. It exits 2 if ss is absent and 3 if ss fails or nothing listens. Otherwise an all-interface listener exits 1 even beside other addresses; failing that, it exits 0 when every listener is `127.0.0.1:3000` or `[::1]:3000`. Failing both, it exits 3 when any listener is on another address (a specific address, another loopback form such as `127.0.0.2:3000`, or one that ss shows with a `%` interface suffix, `addr%ifname` per the cited iproute2 `sock_addr_print` source), which it prints for you to judge.

```bash
# After starting the built server with the guide's loopback bind set
# (SvelteKit HOST=127.0.0.1, Nuxt NITRO_HOST=127.0.0.1, or Vite's localhost
# default), inventory the listener on its port. Adjust the port below if you
# did not use 3000. ss is from iproute2; on a host without it, substitute
# `netstat -ltn` and read the same Local Address column.
(
  trap - DEBUG RETURN ERR   # assumes a clean shell (CONTRIBUTING rule 7)
  set +x +a +e
  command -v ss >/dev/null 2>&1 || { echo "ss (iproute2) is not on PATH; run this on the server host or use netstat -ltn; not probing"; exit 2; }
  listeners="$(ss -Hltn 'sport = :3000')" || { echo "ss exit $?: the listeners could not be read; inconclusive"; exit 3; }
  if [ -z "$listeners" ]; then echo "nothing is listening on port 3000; start the built server first, or adjust the port; inconclusive"; exit 3; fi
  printf '%s\n' "$listeners"   # the Local Address:Port column shows where the server listens
  # awk takes the Local Address:Port column (the 4th) and grep -x compares it whole, so 10.0.0.0:3000
  # is not read as 0.0.0.0:3000. All interfaces: 0.0.0.0 (IPv4), [::] (IPv6 only) or * (IPv6 and IPv4).
  if printf '%s\n' "$listeners" | awk '{print $4}' | grep -Fxq -e '0.0.0.0:3000' -e '[::]:3000' -e '*:3000'; then
    echo "FINDING: the server listens on all interfaces on port 3000 (0.0.0.0, [::] or *); set the loopback bind variable and restart"; exit 1
  fi
  set -- "$(printf '%s\n' "$listeners" | grep -c '')" "$(printf '%s\n' "$listeners" | awk '{print $4}' | grep -Fxc -e '127.0.0.1:3000' -e '[::1]:3000')"   # all listeners, then loopback ones
  if [ -n "$1" ] && [ "$2" = "$1" ]; then
    echo "loopback only: every listener on port 3000 is on 127.0.0.1 or [::1]; a fronting proxy must reach it there"; exit 0
  fi
  echo "a listener above is on neither all interfaces nor exactly 127.0.0.1 or ::1 (a specific address, another loopback form such as 127.0.0.2, or one ss shows with a %interface suffix); judge the printed address; inconclusive"; exit 3
)
```

### Verification record

REASONED: what was run on the three blocks above, and on what. None of it was run against a framework production build, a reverse proxy or a deployment: bash -n and ShellCheck are syntax checks, and the stub, fixture, tracing and bare-listener runs test the blocks' own guards, classification and secret handling, not a framework's behaviour. No block or claim in this guide is demonstrated; the earlier-form runs below were not repeated on the current forms.

REASONED: the private-route and spoofed-Host block, the first above, is covered in its current form, which also refuses a host name holding a non-ASCII character with 2 before either request, only by bash -n and ShellCheck 0.11.0 syntax checks; the curl-stub runs made while it was written covered its form before that refusal, and it has not been run against a deployment.

REASONED: the client-secret scan block, the second above, was run in an earlier form, whose FINDING and error arms ended with status 0, against local fixture trees: a secret planted under dist/assets was reported as a FINDING, a tree without it reported clean, and a plant only under dist/server was reported as server output. The same fixture run showed that, with no listed directory, the block refused as inconclusive, and that, with dist/assets a symlink to an external fixture directory holding the planted value, the scan followed the link and reported dist/assets/x.js as a FINDING. On 2026-10-13 (UTC), with Bash 5.3.9 and a dummy secret typed at a pty's hidden prompt, the scan subshell traced two lines under `bash -x` (`trap -` and `set +x +a +e`), neither holding the dummy, where the same subshell with `set +x` removed traced 32 lines, one of them holding the dummy; an interactive Bash given the subshell wrote a history file holding the block's lines and not the dummy. None of these fixture, `bash -x` and history runs was re-run on the current form, whose FINDING arm exits 1 and whose error arm exits 3. The current form, which also lists its directories itself, holds its captures in positional parameters and exits 3 when the hidden prompt fails, is covered only by bash -n and ShellCheck 0.11.0 syntax checks and by stub runs, with real grep on fixture trees, made while it was written.

REASONED: the listener-inventory block, the third above, was run in its current form on 2026-11-12 (UTC) with Node v22.22.1, iproute2 ss 6.19.0, Bash 5.3.9 and ShellCheck 0.11.0: it passed bash -n and ShellCheck and was run against bare Node `net` listeners on port 3000 of one host, one `net.createServer().listen(...)` per listener, not a framework production build or a deployment. With no host given (ss showed `*:3000`), with `::` IPv6-only (`[::]:3000`) and with `0.0.0.0` it exited 1; with `127.0.0.1`, `::1`, or both it exited 0; with `127.0.0.1` beside `[::]:3000` it exited 1; with `127.0.0.1` beside a LAN address it exited 3; with nothing listening it exited 3; and with a stub ss printing `127.0.0.2:3000` it exited 3.

## Common mistakes

- Treating a SvelteKit `handle` hook that only redirects an unauthenticated page navigation, or a Nuxt `server/middleware/` that only attaches `event.context.auth`, as if it already enforced access, while the `+server.js` endpoint, form action, or `server/api/` route trusts that it happened and skips its own check.
- Leaving `server.allowedHosts` at `true`, or `server.host` wide open, past a local demo.
- Naming a secret `PUBLIC_...` (SvelteKit 2), `NUXT_PUBLIC_...` or `VITE_...`, or giving it `public: true` in SvelteKit 3's `src/env.ts`, out of habit from a genuinely public value.

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- SvelteKit adapter-node origin configuration: `paths.origin` first, then `ORIGIN`, and the proxy header variables (pinned tag @sveltejs/adapter-node@6.0.8; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%406.0.8/packages/adapter-node/src/handler.js#L23-L37
- SvelteKit adapter-node request origin passed to getRequest (pinned tag @sveltejs/adapter-node@6.0.8; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%406.0.8/packages/adapter-node/src/handler.js#L59-L88
- SvelteKit adapter-node protocol, Host and port header fallback (pinned tag @sveltejs/adapter-node@6.0.8; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%406.0.8/packages/adapter-node/src/handler.js#L147-L178
- SvelteKit adapter-node 6.0.2 changelog: `ORIGIN` supported again when `paths.origin` is not set (pinned tag @sveltejs/adapter-node@6.0.8; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%406.0.8/packages/adapter-node/CHANGELOG.md#L68
- SvelteKit adapter-node 6.0.0 changelog: `paths.origin` added and the `ORIGIN` variable removed (pinned tag @sveltejs/adapter-node@6.0.8; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%406.0.8/packages/adapter-node/CHANGELOG.md#L90
- SvelteKit adapter-node output default and client and prerendered writes (pinned tag @sveltejs/adapter-node@6.0.8; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%406.0.8/packages/adapter-node/index.js#L14-L24
- SvelteKit adapter-node copies the server to build/server (pinned tag @sveltejs/adapter-node@6.0.8; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%406.0.8/packages/adapter-node/index.js#L56
- SvelteKit adapter-node file map of client files and prerendered pages (pinned tag @sveltejs/adapter-node@6.0.8; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%406.0.8/packages/adapter-node/src/static.js#L94-L118
- SvelteKit adapter-node serves that file map before SSR (pinned tag @sveltejs/adapter-node@6.0.8; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%406.0.8/packages/adapter-node/src/handler.js#L180-L192
- SvelteKit adapter-node 6 `host = env('HOST', '0.0.0.0')` and `port = env('PORT', !path && '3000')`, with `path = env('SOCKET_PATH', false)` (pinned tag @sveltejs/adapter-node@6.0.8; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%406.0.8/packages/adapter-node/src/index.js#L9-L11
- SvelteKit adapter-node 6 `env()` returns a variable's value whenever it is present, even empty (pinned tag @sveltejs/adapter-node@6.0.8; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%406.0.8/packages/adapter-node/src/env.js#L40-L44
- SvelteKit adapter-node 6 socket-activation branch that listens on the passed descriptor instead (pinned tag @sveltejs/adapter-node@6.0.8; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%406.0.8/packages/adapter-node/src/index.js#L76-L79
- SvelteKit adapter-node 5 origin configuration and proxy header variables (pinned tag @sveltejs/adapter-node@5.5.8; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%405.5.8/packages/adapter-node/src/handler.js#L17-L24
- SvelteKit adapter-node 5 request origin passed to getRequest (pinned tag @sveltejs/adapter-node@5.5.8; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%405.5.8/packages/adapter-node/src/handler.js#L95-L105
- SvelteKit adapter-node 5 protocol, Host and port header fallback (pinned tag @sveltejs/adapter-node@5.5.8; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%405.5.8/packages/adapter-node/src/handler.js#L211-L241
- SvelteKit adapter-node 5 output defaults and client and prerendered writes (pinned tag @sveltejs/adapter-node@5.5.8; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%405.5.8/packages/adapter-node/index.js#L24-L38
- SvelteKit adapter-node 5 server chunks under build/server (pinned tag @sveltejs/adapter-node@5.5.8; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%405.5.8/packages/adapter-node/index.js#L118
- SvelteKit adapter-node 5 serves the separate prerendered directory (pinned tag @sveltejs/adapter-node@5.5.8; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%405.5.8/packages/adapter-node/src/handler.js#L69
- SvelteKit adapter-node 5 serves client files and prerendered pages before SSR (pinned tag @sveltejs/adapter-node@5.5.8; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%405.5.8/packages/adapter-node/src/handler.js#L245
- SvelteKit adapter-node 5 `HOST`, `PORT` and `SOCKET_PATH` defaults (pinned tag @sveltejs/adapter-node@5.5.8; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%405.5.8/packages/adapter-node/src/index.js#L10-L12
- SvelteKit adapter-node 5 `env()` lookup (pinned tag @sveltejs/adapter-node@5.5.8; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%405.5.8/packages/adapter-node/src/env.js#L46-L50
- SvelteKit adapter-node 5 socket-activation branch (pinned tag @sveltejs/adapter-node@5.5.8; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%405.5.8/packages/adapter-node/src/index.js#L57-L60
- SvelteKit pinned routing: +layout has no effect on +server.js (pinned tag @sveltejs/kit@3.7.0; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/documentation/docs/20-core-concepts/10-routing.md#L295-L330
- SvelteKit pinned load: layout/page concurrency and auth implications (pinned tag @sveltejs/kit@3.7.0; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/documentation/docs/20-core-concepts/20-load.md#L701-L713
- SvelteKit pinned form actions in +page.server.js (pinned tag @sveltejs/kit@3.7.0; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/documentation/docs/20-core-concepts/30-form-actions.md#L1-L6
- SvelteKit pinned handle scope and remote-function request metadata (pinned tag @sveltejs/kit@3.7.0; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/documentation/docs/30-advanced/20-hooks.md#L16-L47
- SvelteKit pinned remote-function RequestEvent metadata and authentication checks (pinned tag @sveltejs/kit@3.7.0; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/documentation/docs/20-core-concepts/60-remote-functions.md#L1348-L1356
- SvelteKit page action dispatch before load (pinned tag @sveltejs/kit@3.7.0; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/packages/kit/src/runtime/server/page/index.js#L63-L82
- SvelteKit parallel server and universal load scheduling (pinned tag @sveltejs/kit@3.7.0; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/packages/kit/src/runtime/server/page/index.js#L164-L234
- SvelteKit invalidated server load nodes (pinned tag @sveltejs/kit@3.7.0; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/packages/kit/src/runtime/server/data/index.js#L38-L84
- SvelteKit client load invalidation (pinned tag @sveltejs/kit@3.7.0; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/packages/kit/src/runtime/client/client.js#L1407-L1430
- SvelteKit checks before handle (pinned tag @sveltejs/kit@3.7.0; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/packages/kit/src/runtime/server/respond.js#L101-L139
- SvelteKit remote request page URL from headers, and the reserved query parameter check (pinned tag @sveltejs/kit@3.7.0; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/packages/kit/src/runtime/server/respond.js#L166-L182
- SvelteKit route and params from resolved path (pinned tag @sveltejs/kit@3.7.0; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/packages/kit/src/runtime/server/respond.js#L373-L388
- SvelteKit handle invocation (pinned tag @sveltejs/kit@3.7.0; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/packages/kit/src/runtime/server/respond.js#L473-L506
- SvelteKit rerouted prerendered resource branch, which does not follow redirects (pinned tag @sveltejs/kit@3.7.0; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/packages/kit/src/runtime/server/respond.js#L312-L345
- SvelteKit Node request conversion (pinned tag @sveltejs/kit@3.7.0; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/packages/kit/src/exports/node/index.js#L134-L177
- SvelteKit CSRF content types, including a missing `Content-Type` and `text/ping`, and the origin comparison (pinned tag @sveltejs/kit@3.7.0; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/packages/kit/src/runtime/server/csrf.js#L10-L60
- SvelteKit remote function origin check, where `trustedOrigins` is not honored (pinned tag @sveltejs/kit@3.7.0; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/packages/kit/src/runtime/server/csrf.js#L62-L81
- SvelteKit `csrf.checkOrigin` (removed in 3.0) and `csrf.trustedOrigins` (default empty; `'*'` trusts every origin and is generally not recommended) configuration types (pinned tag @sveltejs/kit@3.7.0; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/packages/kit/src/exports/vite/public.d.ts#L97-L124
- SvelteKit `paths.origin` configuration type (pinned tag @sveltejs/kit@3.7.0; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/packages/kit/src/exports/vite/public.d.ts#L319-L331
- SvelteKit environment variables: `src/env.ts`, private by default, `public: true`, and the deprecated `$env/*` modules (pinned tag @sveltejs/kit@3.7.0; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/documentation/docs/20-core-concepts/70-environment-variables.md#L20-L78
- SvelteKit pinned server-only modules, with the note on SvelteKit 2 `server` directories (pinned tag @sveltejs/kit@3.7.0; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/documentation/docs/30-advanced/50-server-only-modules.md#L7-L68
- SvelteKit pinned auth best practices: auth cookies checked in `handle`, the user in `locals`, matching on `event.route.id`, and Better Auth or Pilcrow's Auth Book for sign-in (pinned tag @sveltejs/kit@3.7.0; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/documentation/docs/40-best-practices/03-auth.md#L15-L99
- SvelteKit 2 `csrf.checkOrigin` (default `true`, deprecated) and `csrf.trustedOrigins` configuration types (pinned tag @sveltejs/kit@2.70.4; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%402.70.4/packages/kit/src/exports/public.d.ts#L423-L450
- SvelteKit 2 `env.publicPrefix` (default `PUBLIC_`) configuration type (pinned tag @sveltejs/kit@2.70.4; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%402.70.4/packages/kit/src/exports/public.d.ts#L466-L470
- SvelteKit 2 checks before handle, with the three form content types (pinned tag @sveltejs/kit@2.70.4; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%402.70.4/packages/kit/src/runtime/server/respond.js#L73-L106
- SvelteKit 2 remote request page URL from headers (pinned tag @sveltejs/kit@2.70.4; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%402.70.4/packages/kit/src/runtime/server/respond.js#L111-L130
- SvelteKit 2 rerouted prerendered resource branch, which does not follow redirects (pinned tag @sveltejs/kit@2.70.4; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%402.70.4/packages/kit/src/runtime/server/respond.js#L279-L312
- SvelteKit 2 remote-function RequestEvent metadata (pinned tag @sveltejs/kit@2.70.4; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%402.70.4/documentation/docs/20-core-concepts/60-remote-functions.md#L1300-L1303
- SvelteKit 2 server-only modules (pinned tag @sveltejs/kit@2.70.4; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%402.70.4/documentation/docs/30-advanced/50-server-only-modules.md#L9-L61
- SvelteKit 2 auth best practices, with the Lucia guide (pinned tag @sveltejs/kit@2.70.4; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%402.70.4/documentation/docs/40-best-practices/03-auth.md#L15-L25
- Nuxt README: auto imports of components, composables and utils, and the `npm create nuxt@latest <my-project>` create command (pinned tag v4.7.1; checked December 2026): https://github.com/nuxt/nuxt/blob/v4.7.1/README.md
- Nuxt `experimental.nitroAutoImports`, on by default below compatibility version 5 (pinned tag v4.7.1; checked December 2026): https://github.com/nuxt/nuxt/blob/v4.7.1/packages/nuxt/src/config/resolve/experimental.ts#L92
- Nuxt nitro-server nitropack dependency range (pinned tag v4.7.1; checked December 2026): https://github.com/nuxt/nuxt/blob/v4.7.1/packages/nitro-server/package.json#L59
- Nuxt lockfile h3 1.15.11 for nitro-server (pinned tag v4.7.1; checked December 2026): https://github.com/nuxt/nuxt/blob/v4.7.1/pnpm-lock.yaml#L1211-L1213
- Nuxt lockfile nitropack 2.14.0 for nitro-server (pinned tag v4.7.1; checked December 2026): https://github.com/nuxt/nuxt/blob/v4.7.1/pnpm-lock.yaml#L1229-L1231
- Nuxt public build assets passed to Nitro (pinned tag v4.7.1; checked December 2026): https://github.com/nuxt/nuxt/blob/v4.7.1/packages/nitro-server/src/index.ts#L434-L443
- Nuxt copies public assets after prerender and links the static dist alias to Nitro public output (pinned tag v4.7.1; checked December 2026): https://github.com/nuxt/nuxt/blob/v4.7.1/packages/nitro-server/src/index.ts#L1187-L1199
- Nuxt `linkStaticDist` creates the dist link (pinned tag v4.7.1; checked December 2026): https://github.com/nuxt/nuxt/blob/v4.7.1/packages/nitro-server/src/utils.ts#L15-L23
- Vite default build.outDir 'dist' (pinned tag v8.4.6; checked December 2026): https://github.com/vitejs/vite/blob/v8.4.6/packages/vite/src/node/build.ts#L395
- Vite public assets copied to build output (pinned tag v8.4.6; checked December 2026): https://github.com/vitejs/vite/blob/v8.4.6/packages/vite/src/node/config.ts#L392-L400
- Vite resolves an unset `server.host` to `'localhost'` (pinned tag v8.4.6; checked December 2026): https://github.com/vitejs/vite/blob/v8.4.6/packages/vite/src/node/utils.ts#L1248-L1260
- Vite env guide: `VITE_`-prefixed variables are exposed in client-side source code and must not hold secrets, and `envPrefix` customizes the prefix (pinned tag v8.4.6; checked December 2026): https://github.com/vitejs/vite/blob/v8.4.6/docs/guide/env-and-mode.md#L36-L58
- Vite `resolveEnvPrefix`: `envPrefix` defaults to `VITE_`, and an empty-string prefix throws an error (pinned tag v8.4.6; checked December 2026): https://github.com/vitejs/vite/blob/v8.4.6/packages/vite/src/node/env.ts#L109-L117
- Vite `loadEnv` also takes prefixed variables from the process environment (pinned tag v8.4.6; checked December 2026): https://github.com/vitejs/vite/blob/v8.4.6/packages/vite/src/node/env.ts#L96-L102
- SvelteKit advisory GHSA-prjg-x2qj-wj3g, medium, SSRF via redirects in server-side self-fetch fallbacks, `@sveltejs/kit` 2.70.3 and earlier, patched in 2.70.4 (checked December 2026): https://github.com/sveltejs/kit/security/advisories/GHSA-prjg-x2qj-wj3g
- SvelteKit advisory GHSA-m9j8-jcmv-hp69, high, the server-only import guard could fail, `@sveltejs/kit` 3.0.0 to 3.1.0, patched in 3.1.1 (checked December 2026): https://github.com/sveltejs/kit/security/advisories/GHSA-m9j8-jcmv-hp69
- SvelteKit advisory GHSA-mqj6-p822-rq2j, low, the CSRF origin check missed some browser-generated requests, `@sveltejs/kit` 3.4.0 and earlier, patched in 3.4.1, no fixed 2.x release (checked December 2026): https://github.com/sveltejs/kit/security/advisories/GHSA-mqj6-p822-rq2j
- SvelteKit advisory GHSA-p442-5rpj-jqg7, medium, private `query.live` functions could collide, `@sveltejs/kit` 2.61.0 to 3.4.0, patched in 3.4.1, no fixed 2.x release (checked December 2026): https://github.com/sveltejs/kit/security/advisories/GHSA-p442-5rpj-jqg7
- SvelteKit remote functions at @sveltejs/kit@2.70.4: an exported remote function is called over a generated HTTP endpoint (pinned tag; checked December 2026): https://github.com/sveltejs/kit/blob/%40sveltejs%2Fkit%402.70.4/documentation/docs/20-core-concepts/60-remote-functions.md
- SvelteKit advisory GHSA-x35v-76jc-m8f5, medium, denial of service in route matching, no fixed 2.x release (checked December 2026): https://github.com/sveltejs/kit/security/advisories/GHSA-x35v-76jc-m8f5
- SvelteKit advisory GHSA-4f37-qxr7-j52m, medium, cache poisoning on routes with a page and a `GET` endpoint, no fixed 2.x release (checked December 2026): https://github.com/sveltejs/kit/security/advisories/GHSA-4f37-qxr7-j52m
- SvelteKit advisory GHSA-pfhg-q3qv-9q6r, low, open redirect through `use:enhance`, no fixed 2.x release (checked December 2026): https://github.com/sveltejs/kit/security/advisories/GHSA-pfhg-q3qv-9q6r
- SvelteKit advisory GHSA-59wf-wmcq-r5j8, medium, memory exhaustion through a remote `form`, no fixed 2.x release (checked December 2026): https://github.com/sveltejs/kit/security/advisories/GHSA-59wf-wmcq-r5j8
- SvelteKit advisory GHSA-c35j-4mwc-3m4j, medium, CPU exhaustion through a remote `form`, no fixed 2.x release (checked December 2026): https://github.com/sveltejs/kit/security/advisories/GHSA-c35j-4mwc-3m4j
- SvelteKit advisory GHSA-5r92-qw5m-rwrr, medium, unbounded array lengths in remote `form` data, no fixed 2.x release (checked December 2026): https://github.com/sveltejs/kit/security/advisories/GHSA-5r92-qw5m-rwrr
- SvelteKit advisory GHSA-3r8g-jcqq-3p5j, high, denial of service while parsing remote `form` data, no fixed 2.x release (checked December 2026): https://github.com/sveltejs/kit/security/advisories/GHSA-3r8g-jcqq-3p5j
- SvelteKit advisory GHSA-6cf5-gc4q-fm3x, medium, private `query.batch` functions could collide, no fixed 2.x release (checked December 2026): https://github.com/sveltejs/kit/security/advisories/GHSA-6cf5-gc4q-fm3x
- Nuxt advisory GHSA-vrh2-cfcx-c3fg, medium, repeated or encoded slashes bypass route rules, patched in 4.7.0 (checked December 2026): https://github.com/nuxt/nuxt/security/advisories/GHSA-vrh2-cfcx-c3fg
- Nuxt advisory GHSA-jxc9-w3j6-pwp2, medium, route rules not applied to `_payload.json`, patched in 4.7.0 (checked December 2026): https://github.com/nuxt/nuxt/security/advisories/GHSA-jxc9-w3j6-pwp2
- Nuxt advisory GHSA-r99w-jh2x-3mg9, medium, a leading `//` bypasses `server/middleware` path checks, patched in 4.6.4 (checked December 2026): https://github.com/nuxt/nuxt/security/advisories/GHSA-r99w-jh2x-3mg9
- Nuxt advisory GHSA-9473-5f9j-94wq, high, remote code execution through server island props, patched in 4.5.1 (checked December 2026): https://github.com/nuxt/nuxt/security/advisories/GHSA-9473-5f9j-94wq
- Nuxt advisory GHSA-48hr-524c-v5w3, medium, component instantiation through server island props, patched in 3.21.10 and 4.5.1 (checked December 2026): https://github.com/nuxt/nuxt/security/advisories/GHSA-48hr-524c-v5w3
- Nuxt advisory GHSA-648h-gw55-m2g7, medium, the dev server exposes private runtime config through the Nitro dev bundle, patched in 4.6.3 (checked December 2026): https://github.com/nuxt/nuxt/security/advisories/GHSA-648h-gw55-m2g7
- Nuxt advisory GHSA-h5xj-x893-p5f7, low, the dev server exposes private runtime config through earlier build output, patched in 4.7.0 (checked December 2026): https://github.com/nuxt/nuxt/security/advisories/GHSA-h5xj-x893-p5f7
- Nuxt advisory GHSA-96x6-fvhx-49hg, medium, message and data of unhandled server rendering errors exposed, patched in 4.6.4 (checked December 2026): https://github.com/nuxt/nuxt/security/advisories/GHSA-96x6-fvhx-49hg
- Vite advisory GHSA-p4f5-76q4-ffq7, critical, remote code execution on an exposed dev server, patched in 8.3.7, 8.2.5, 8.1.7, 7.3.8 and 6.4.6 (checked December 2026): https://github.com/vitejs/vite/security/advisories/GHSA-p4f5-76q4-ffq7
- Vite advisory GHSA-rq7h-c2jc-7f22, medium, files outside `server.fs.allow` could be served, patched in 8.3.3 (checked December 2026): https://github.com/vitejs/vite/security/advisories/GHSA-rq7h-c2jc-7f22
- Vite advisory GHSA-vfpm-58rq-9qcg, medium, the first 4 bytes of files outside `server.fs` exposed, patched in 8.3.3 (checked December 2026): https://github.com/vitejs/vite/security/advisories/GHSA-vfpm-58rq-9qcg
- nitropack 2.14.0 non-static production node-server fallback when no preset is named or matched, lines 49 to 51 (published package; checked December 2026): https://cdn.jsdelivr.net/npm/nitropack@2.14.0/dist/presets/_resolve.mjs
- nitropack 2.14.0 production preset resolution for a build with no preset named, lines 759 to 764; output defaults .output, .output/server and .output/public, lines 63 to 65 (published package; checked December 2026): https://cdn.jsdelivr.net/npm/nitropack@2.14.0/dist/core/index.mjs
- nitropack 2.14.0 h3 dependency range, line 111 (published package; checked December 2026): https://cdn.jsdelivr.net/npm/nitropack@2.14.0/package.json
- nitropack 2.14.0 node-server preset entry, lines 14 to 27 (published package; checked December 2026): https://cdn.jsdelivr.net/npm/nitropack@2.14.0/dist/presets/node/preset.mjs
- nitropack 2.14.0 node-server: h3 toNodeListener to a Node HTTP or HTTPS server (lines 1 to 16), and listen host from NITRO_HOST or HOST with no default (lines 17 to 25) (published package; checked December 2026): https://cdn.jsdelivr.net/npm/nitropack@2.14.0/dist/presets/node/runtime/node-server.mjs
- nitropack 2.14.0 h3 app construction and request hook, lines 42 to 96 (published package; checked December 2026): https://cdn.jsdelivr.net/npm/nitropack@2.14.0/dist/runtime/internal/app.mjs
- h3 request Host lookup and optional forwarded Host (1.15.11 tag commit; checked December 2026): https://github.com/h3js/h3/blob/7b9f41fda6038d26a367c2a26a07ed83ee1dbaac/src/utils/request.ts#L275-L289
- h3 request URL and optional forwarded Host (1.15.11 tag commit; checked December 2026): https://github.com/h3js/h3/blob/7b9f41fda6038d26a367c2a26a07ed83ee1dbaac/src/utils/request.ts#L336-L347
- h3 toNodeListener Node adapter (1.15.11 tag commit; checked December 2026): https://github.com/h3js/h3/blob/7b9f41fda6038d26a367c2a26a07ed83ee1dbaac/src/adapters/node.ts#L55-L89
- Node HTTP missing Host option (pinned tag v22.22.1; checked October 2026): https://github.com/nodejs/node/blob/v22.22.1/doc/api/http.md#L3653-L3657
- Node net server.listen with host omitted listens on the unspecified IPv6 address (::) when IPv6 is available, which in most operating systems may also accept IPv4, or on 0.0.0.0 otherwise (pinned tag v22.22.1; checked November 2026): https://github.com/nodejs/node/blob/v22.22.1/doc/api/net.md#L638-L644
- Nitro output defaults and prerender destination (rolling documentation, checked September 2026): https://nitro.build/config
- Nitro public assets copied to production public output (rolling documentation, checked September 2026): https://nitro.build/docs/assets
- Vite build output directory and public-copy defaults (rolling documentation, checked November 2026): https://vite.dev/config/build-options
- Vite SSR uses separate client and server builds (rolling documentation, checked November 2026): https://vite.dev/guide/ssr
- SvelteKit adapter-node (rolling documentation, checked November 2026): https://svelte.dev/docs/kit/adapter-node
- SvelteKit server-only modules (rolling documentation, now describing SvelteKit 3, checked November 2026): https://svelte.dev/docs/kit/server-only-modules
- SvelteKit current `$env/static/public` reference, which now says the module was deprecated in SvelteKit 3 (rolling documentation, checked October 2026): https://svelte.dev/docs/kit/$env-static-public
- SvelteKit current `@sveltejs/kit/vite` reference, which marks `csrf.checkOrigin` deprecated and removed in 3.0 (rolling documentation, checked November 2026): https://svelte.dev/docs/kit/@sveltejs-kit-vite
- SvelteKit 3.0.0 changelog: the deprecated CSRF `checkOrigin` option removed in favor of `trustedOrigins` (pinned tag @sveltejs/kit@3.0.0; checked November 2026): https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.0.0/packages/kit/CHANGELOG.md#L57
- Nuxt runtime config (rolling documentation, checked November 2026): https://nuxt.com/docs/4.x/guide/going-further/runtime-config
- Nuxt server directory structure (rolling documentation, checked November 2026): https://nuxt.com/docs/4.x/directory-structure/server
- Vite server options (`server.host`, `server.allowedHosts`) (rolling documentation, checked November 2026): https://vite.dev/config/server-options
- Vite CLI (`vite preview`) (rolling documentation, checked November 2026): https://vite.dev/guide/cli
- GNU grep `-f -` ("When file is '-', read patterns from standard input"), `-l` ("print the name of each input file from which output would normally have been printed") and its exit status (0 if a line is selected, 1 if none, 2 on error). GNU grep manual sources: https://www.gnu.org/software/grep/manual/html_node/Matching-Control.html , https://www.gnu.org/software/grep/manual/html_node/General-Output-Control.html and https://www.gnu.org/software/grep/manual/html_node/Exit-Status.html
- iproute2 `ss` address printing: a numeric IPv6 address in brackets, and an IPv6 wildcard listener that is not IPv6-only as `*` (pinned tag v6.19.0): https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/misc/ss.c?h=v6.19.0#n1722
- iproute2 `ss` `sock_addr_print`: an address given an interface name is printed with a `%` interface suffix (`addr%ifname`) (pinned tag v6.19.0): https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/misc/ss.c?h=v6.19.0#n1484


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- adapter: SvelteKit adapter-node (@sveltejs/adapter-node@6.0.8)
- adapter-5: SvelteKit adapter-node (@sveltejs/adapter-node@5.5.8)
- svelte-kit-pin: SvelteKit documentation and source (@sveltejs/kit@3.7.0)
- svelte-kit-2: SvelteKit documentation and source (@sveltejs/kit@2.70.4)
- svelte-kit-3: SvelteKit 3.0.0 changelog (@sveltejs/kit@3.0.0)
- nuxt-lock: Nuxt manifest and lockfile (v4.7.1)
- nuxt: Nuxt documentation (4.x)
- nuxt-output: Nuxt output source (v4.7.1)
- vite-pin: Vite bind source (v8.4.6)
- svelte: SvelteKit documentation (unknown)
- vite: Vite documentation (unknown)
- h3-pin: h3 request and Node adapter source at tag commit (1.15.11)
- node-http: Node HTTP documentation (v22.22.1)
- nitro-output: Nitro output defaults (2.14.0)
- nitro-node: nitropack 2.14.0 published package (2.14.0)
- nitro-output-docs: Nitro documentation (rolling) (unknown)
- grep: GNU grep (unknown)
- iproute2-ss: iproute2 ss source (v6.19.0)
- advisories: SvelteKit, Nuxt and Vite security advisories (unknown)

Claims (full source mapping in the JSON block below):

- adapter-bind (REASONED; adapter, adapter-5, svelte): adapter-node 6.0.8 and 5.5.8 default to 0.0.0.0:3000 only with SOCKET_PATH unset/empty and no systemd socket; set HOST=127.0.0.1 PORT=3000.
- adapter-origin (REASONED; adapter, svelte-kit-pin, svelte): Set ORIGIN, or paths.origin in SvelteKit 3, to the external HTTPS origin; adapter-node 6.0.8 ignores ORIGIN when paths.origin is set. adapter-node 6.0.0 removed ORIGIN and 6.0.2 restored it. Trust PROTOCOL_HEADER/HOST_HEADER only behind a trusted proxy.
- adapter-ip (REASONED; svelte): ADDRESS_HEADER and XFF_DEPTH configure proxy-derived client IP and require trusted proxy handling.
- svelte-ssrf (REASONED; svelte-kit-pin, svelte-kit-2, advisories): GHSA-prjg-x2qj-wj3g: SvelteKit self-fetches in 2.70.3 and earlier followed redirects, so an attacker who influences the request origin could cause SSRF; 2.70.4 is patched (listed, and in its source); the text says 3.0.0. The fix does not validate the origin. Guide advice: set a fixed trusted origin on patched releases too.
- csrf-check (REASONED; svelte-kit-pin, svelte-kit-2, svelte-kit-3, svelte, advisories): SvelteKit checks Origin on POST/PUT/PATCH/DELETE with a form content type; 2.70.4 counts four form types; 3.7.0 also checks a missing Content-Type and text/ping. csrf.checkOrigin (default true) is deprecated in 2.70.4, gone in 3.0.0. GHSA-mqj6-p822-rq2j: some requests missed the check up to 3.4.0, fixed in 3.4.1, no fixed 2.x release. Guide advice: give JSON/other content origin/session checks.
- svelte-kit-2-unfixed (REASONED; advisories): No fixed 2.x @sveltejs/kit release is listed for GHSA-x35v, 4f37, pfhg (no flag), 59wf, c35j, 5r92, 3r8g, 6cf5, p442 (remote functions) or mqj6 (CSRF). Guide advice: run 3.4.1 or later; the x35v fix is partial: at most 1 parameter per directory and 1 rest parameter per route.
- csrf-trust (REASONED; svelte-kit-pin, svelte-kit-2, svelte): csrf.trustedOrigins defaults empty; list specific form origins, with wildcard trust discouraged. In 3.7.0 it is not honored for remote function requests.
- svelte-public (REASONED; svelte-kit-pin, svelte-kit-2): SvelteKit 3.7.0 docs: variables declared in src/env.ts are private unless public: true exposes them to the browser. SvelteKit 2.70.4 types: env.publicPrefix (default PUBLIC_) marks env variables safe to expose to client-side code. Guide advice: keep secrets out of both.
- svelte-private (REASONED; svelte-kit-pin, svelte-kit-2, svelte): Private env modules and server filenames are server-only. SvelteKit 3.7.0 adds server directories anywhere except src/routes and the static directory; 2.70.4 covers $lib/server. SvelteKit errors on client import chains, including dynamic imports.
- svelte-import-guard (REASONED; advisories): GHSA-m9j8-jcmv-hp69 (high): in @sveltejs/kit 3.0.0 to 3.1.0 the server-only import guard could fail for imports made through src/params.js, potentially exposing secrets; fixed in 3.1.1. Guide advice: upgrade, rebuild and rotate secrets that such an import could reach.
- svelte-routes (REASONED; svelte-kit-pin): Pinned docs and source show layout `load` does not run on every request, layout/page `load` run concurrently unless a child calls `await parent()`, `+layout` has no effect on `+server.js`, and form actions run before page loads. Guide advice: do not rely on a layout guard to protect a sibling page load, form action or directly reached endpoint; check the session before protected work in each.
- svelte-handle (REASONED; svelte-kit-pin): Pinned hooks docs describe `handle` for SvelteKit server requests, including prerendering; runtime source calls it after checks that can reject requests before the hook and lets it return before `resolve`. The 3.7.0 auth page advises matching on `event.route.id`, since a pathname check can be bypassed with encoding.
- svelte-handle-adapter (REASONED; adapter, adapter-5): In adapter-node 6.0.8 and 5.5.8, client assets and already prerendered pages are served before SSR, so they do not reach `handle` through that adapter.
- svelte-handle-remote (REASONED; svelte-kit-pin, svelte-kit-2): For client remote function requests the runtime can take the calling-page path from request headers. In 3.7.0 `query` code cannot read these fields, but a crafted query request can set what `handle` sees, so never trust url, route or params of a remote request. In 2.70.4 it holds for all remote functions. Both majors' docs say never to use them to authorize data access.
- nuxt-island-component (REASONED; advisories): GHSA-48hr-524c-v5w3: server island props can render a chosen globally registered component or HTML element without vue.runtimeCompiler, not run code; Nuxt 3.1.0 to 3.21.9 and 4.0.0 to 4.5.0, fixed in 3.21.10 and 4.5.1.
- nuxt-island-explicit (REASONED; advisories): The GHSA-48hr-524c-v5w3 fix rejects only a top-level `as` prop; an island that forwards an untrusted value into dynamic component resolution, or takes it under another prop name, stays exposed in every version.
- nuxt-island-workaround (REASONED; advisories): Vendor workaround for GHSA-48hr-524c-v5w3, in every version: declare an island's props or set inheritAttrs: false, pass no island prop to a dynamic component (:is), resolveDynamicComponent, h() or a rendering prop such as as, and choose from a fixed list of imports. Also avoid registering sensitive components globally.
- svelte-remote-live (REASONED; advisories, svelte-kit-2): GHSA-p442-5rpj-jqg7 (experimental flag): private query.live functions could collide so one's authorization did not run, @sveltejs/kit 2.61.0 to 3.4.0; fixed in 3.4.1, no fixed 2.x. Workaround: no iteration with identical arguments in one request; exporting also works but publishes an endpoint, so check authorization and validate input first.
- svelte-handle-advice (REASONED; adapter, svelte-kit-pin): Guide advice: use `handle` to block unauthorized SvelteKit requests that reach it; a redirect-only or `event.locals`-only hook leaves directly reached endpoints and form actions open unless they check the session; do not rely on calling-page fields alone, and authorize each specific resource where served because a session check alone does not authorize it.
- svelte-mfa (REASONED; svelte-kit-pin, svelte-kit-2): The pinned auth pages say auth cookies can be checked in server hooks with the user in locals, and point to Better Auth or a guide (Pilcrow's Auth Book in 3.7.0, Lucia in 2.70.4); they name no built-in sign-in or MFA (inference). Guide advice: get MFA from the identity provider per oidc-integration.md or a fronting login proxy per fronting-auth.md.
- proxy-tls (REASONED; svelte, nitro-node): Guide advice: terminate TLS at the reverse proxy in front of the SvelteKit adapter-node or Nitro node-server process (nginx.md, caddy.md) and keep that process bound to loopback.
- nuxt-handlers (REASONED; nuxt): Nuxt auto-registers server/api, server/routes and middleware; middleware runs first, but context.auth alone enforces nothing. The Nuxt page says middleware should not return anything or close or respond to the request, and only inspect or extend the request context or throw an error. Guide advice: respond from route handlers, or check each handler.
- nuxt-auth (REASONED; nuxt): Nuxt ships no built-in authentication. Guide advice: enforce access server-side, not with client redirects.
- nuxt-mfa (REASONED; nuxt): The cited Nuxt server page names no MFA setting (inference from that page). Guide advice: get sign-in and MFA from an identity provider per oidc-integration.md or a fronting login proxy per fronting-auth.md.
- nuxt-gates (REASONED; advisories): Nuxt advisories: route rules bypassed by repeated or encoded slashes and on _payload.json (4.0.0 up to 4.7.0, fixed in 4.7.0), server/middleware path checks bypassed by a leading // (4.6.0 to 4.6.3, fixed in 4.6.4), and remote code execution through server island props (fixed in 4.5.1). Guide advice: run 4.7.0 or later and check access in each handler and data source.
- nuxt-three (REASONED; advisories): Nuxt 3 is end of life with no fix for GHSA-vrh2, jxc9, 96x6, 648h and h5xj. GHSA-9473 also affects Nuxt 3 from 3.4.0, fixed in 3.21.10.
- nuxt-imports (REASONED; nuxt-output): In Nuxt v4.7.1 experimental.nitroAutoImports is on by default below compatibility version 5. With it off, the guide expects its handler snippet to need an import line (inference).
- nuxt-private (REASONED; nuxt): Direct runtimeConfig keys are server-only with NUXT_ overrides; rendering or passing to useState can disclose them.
- nuxt-public (REASONED; nuxt): runtimeConfig.public is client-exposed with NUXT_PUBLIC_ overrides, not proxy/cookie configuration.
- nuxt-secrets (REASONED; advisories): Nuxt advisories: an exposed dev server served private runtimeConfig resolved at build time (fixed in 4.6.3) and from earlier build output (fixed in 4.7.0), and unhandled server rendering errors sent their message and data to clients (fixed in 4.6.4). Guide advice: leave secrets empty in nuxt.config and supply them through NUXT_ variables.
- nuxt-bind (REASONED; nuxt-lock, nitro-node): nitropack 2.14.0 node-server reads the listen host from NITRO_HOST or HOST with no default, so with neither set Node listens on all interfaces. Nuxt v4.7.1 locks that version. Guide advice: set NITRO_HOST=127.0.0.1 and NITRO_PORT to bind loopback, and check the listener.
- vite-production (REASONED; vite): Vite dev/preview is development tooling; deploy dist through a production server, CDN or platform, and put TLS, authentication and MFA there or in a fronting login proxy (guide advice).
- vite-bind (REASONED; vite-pin, vite): Vite 8.4.6 server.host defaults localhost; true/0.0.0.0 exposes all addresses and should not remain beyond trusted-network tests.
- vite-hosts (REASONED; vite): server.allowedHosts defaults empty with localhost, .localhost and IPs allowed; true disables protection and permits DNS rebinding. Prefer explicit names.
- vite-exposed (REASONED; advisories): Vite advisories for a dev server exposed with --host or server.host: remote code execution (GHSA-p4f5-76q4-ffq7, critical, fixed in 8.3.7, 8.2.5, 8.1.7, 7.3.8 and 6.4.6), and file content read outside server.fs (GHSA-rq7h-c2jc-7f22 and GHSA-vfpm-58rq-9qcg, fixed in 8.3.3). Guide advice: upgrade and keep the dev server on localhost.
- vite-env-prefix (REASONED; vite-pin): Pinned Vite 8.4.6: VITE_-prefixed variables, from .env files or the process environment, are exposed in client-side code and bundled at build time; envPrefix (default VITE_) changes the prefix and an empty-string value throws. Guide advice: never give a secret the prefix; keep secrets server-side.
- verify-bind (REASONED; adapter, adapter-5, vite-pin, node-http, nitro-node, iproute2-ss): After setting the loopback bind, run `ss -Hltn 'sport = :3000'` on the production host. A Local Address of `0.0.0.0:3000`, `[::]:3000` or `*:3000` (all interfaces; adapter-node and Nitro default) exits 1 even beside others; else every listener on `127.0.0.1:3000` or `[::1]:3000` exits 0; any other address exits 3. Seen on bare Node listeners; defaults reasoned from sources; no deployment run.
- verify-private (REASONED; nuxt): Guide expects anonymous /api/private 401; enforcement needs app/server handlers, not client redirects.
- verify-secret (REASONED; adapter, adapter-5, nuxt-output, vite-pin, vite, nitro-output, nitro-output-docs, grep): Guide advice: scan browser-served output: adapter-node build/client and build/prerendered, Nuxt .output/public, Vite dist, scanned whole following symlinks; only a result with every match under dist/server/ is reported as server output, else FINDING with dist/server/ matches labelled. Guide advice: adjust paths for custom layouts/SSR; reject absence.
- verify-secret-grep (REASONED; adapter, nuxt-output, vite-pin, vite, nitro-output, nitro-output-docs, grep): Prompt full literal secret; grep stdin: 0 finding, 1 no match, others errors. Clean cannot rule out transformed secrets or runtime responses; hidden input and set +x keep the secret from argv, history and tracing, not the account owner or root.
- verify-host (REASONED; adapter, svelte-kit-pin, nuxt-lock, vite, h3-pin, node-http, nitro-node): The deployed application must not trust a spoofed Host. The supplied Vite allowlist reference covers its dev server. Guide assessment: for this probe, exposed means the application responds to the spoofed Host, so curl prints its first response line.
- verify-host-fixed (REASONED; adapter, svelte-kit-pin, nuxt-lock, vite, h3-pin, node-http, nitro-node): Guide assessment: fixed means a fronting proxy or server refuses the unknown Host before the application; apply the default-server refusal pattern in [nginx.md](nginx.md) to the probed HTTPS listener. With a refusal response, curl prints its status line; with nginx return 444 closing without a response, curl prints no status line.
- verify-host-judge (REASONED; adapter, svelte-kit-pin, nuxt-lock, vite, h3-pin, node-http, nitro-node): Neither a status line nor silence alone proves which layer handled the request or whether the application builds URLs or redirects from Host. Correlate proxy and application logs with the probe and a working allowed-host control; inspect response headers and generated URLs separately to judge Host use.
- verify-host-adapter (REASONED; adapter, adapter-5, svelte-kit-pin): In the traced adapter-node 6.0.8 and 5.5.8 and SvelteKit Node request conversion, the configured origin (paths.origin in 6.0.8, or ORIGIN) or configured/request headers form the request URL; these files do not apply a Host allowlist.
- verify-host-nitro (REASONED; nuxt-lock, h3-pin, nitro-node): In the traced nitropack 2.14.0 node-server and app construction, the h3 app is passed to Node HTTP or HTTPS without a Host allowlist. Nuxt v4.7.1 resolves h3 1.15.11; its traced request utilities read Host or optionally forwarded Host and construct a URL without an allowlist; the tagged source exports toNodeListener, which creates an event and calls app.handler, matching the adapter Nitro imports.
- verify-host-scope (REASONED; adapter, svelte-kit-pin, nuxt-lock, vite, h3-pin, node-http, nitro-node): Node v22.22.1 documents a default missing-Host rejection for HTTP/1.1, not an allowed-host list. Guide assessment: these source paths do not establish a universal Host rejection outcome or how the hosting platform treats Host and forwarded headers.
- verify-proxy (REASONED; adapter, adapter-5, nuxt-lock, nuxt, svelte, nitro-node): The mapped Verify block checks only the anonymous /api/private status and the spoofed-Host request; no block checks cookies or redirects behind the proxy. With the SvelteKit origin set, hand-check Secure cookies and HTTPS redirect Locations. Nuxt: check preset and platform, not NUXT_PUBLIC_.
- verify-proxy-origin (REASONED; adapter, adapter-5, nuxt-lock, nuxt, svelte, nitro-node): Without a set origin, adapter-node 6.0.8 and 5.5.8 use https unless PROTOCOL_HEADER is set and Host unless HOST_HEADER is.
- verify-proxy-nitro (REASONED; nuxt-lock, nitro-node): Nuxt 4.7.1 locks nitropack 2.14.0, which falls back to its node-server preset for a non-static production build with no preset named or matched; that preset passes the h3 app through toNodeListener to a Node HTTP or HTTPS server.
- verify-proxy-scope (REASONED; adapter, nuxt-lock, nuxt, svelte, nitro-node): Guide assessment: Nuxt's own trusted-proxy and origin handling come from its deployment preset and hosting platform rather than one documented app-level variable; the cited lines do not establish how h3 1.x or the hosting platform treats Host and forwarded headers or a deployed cookie and redirect outcome.

````json
{
  "schema": 1,
  "checked": "2026-12-26",
  "documentation_checked": "2026-09",
  "body_sha256": "8ce63f190ac959b02d7e3e23717a8d677878d15c304ab89cb630ba7f695c62bb",
  "components": {
    "adapter": {
      "name": "SvelteKit adapter-node",
      "basis": "@sveltejs/adapter-node@6.0.8",
      "sources": {
        "s35a757e6bd0f": "https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%406.0.8/packages/adapter-node/src/handler.js#L23-L37",
        "s52fe41e9757f": "https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%406.0.8/packages/adapter-node/src/handler.js#L59-L88",
        "sdfee2a8528ed": "https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%406.0.8/packages/adapter-node/src/handler.js#L147-L178",
        "sb77511965881": "https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%406.0.8/packages/adapter-node/CHANGELOG.md#L68",
        "s304a4ee67c40": "https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%406.0.8/packages/adapter-node/CHANGELOG.md#L90",
        "s86dd4ea1187c": "https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%406.0.8/packages/adapter-node/index.js#L14-L24",
        "sdebbd86d2411": "https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%406.0.8/packages/adapter-node/index.js#L56",
        "s26e01ceba1a1": "https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%406.0.8/packages/adapter-node/src/static.js#L94-L118",
        "sdb2dc2c77e7d": "https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%406.0.8/packages/adapter-node/src/handler.js#L180-L192",
        "s96e1ed65f4f5": "https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%406.0.8/packages/adapter-node/src/index.js#L9-L11",
        "s51ab891f34f1": "https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%406.0.8/packages/adapter-node/src/env.js#L40-L44",
        "s0270263ef899": "https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%406.0.8/packages/adapter-node/src/index.js#L76-L79"
      }
    },
    "adapter-5": {
      "name": "SvelteKit adapter-node",
      "basis": "@sveltejs/adapter-node@5.5.8",
      "sources": {
        "s650a1bba5c39": "https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%405.5.8/packages/adapter-node/src/handler.js#L17-L24",
        "seddbc61d992a": "https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%405.5.8/packages/adapter-node/src/handler.js#L95-L105",
        "sb8d9953e2c26": "https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%405.5.8/packages/adapter-node/src/handler.js#L211-L241",
        "s767a92fbc191": "https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%405.5.8/packages/adapter-node/index.js#L24-L38",
        "s3dbbbdc5224a": "https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%405.5.8/packages/adapter-node/index.js#L118",
        "sb695404abcb6": "https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%405.5.8/packages/adapter-node/src/handler.js#L69",
        "s9883176ada80": "https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%405.5.8/packages/adapter-node/src/handler.js#L245",
        "s46cbd2112a90": "https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%405.5.8/packages/adapter-node/src/index.js#L10-L12",
        "s7df67f2db1e0": "https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%405.5.8/packages/adapter-node/src/env.js#L46-L50",
        "s94f2eba521bc": "https://github.com/sveltejs/kit/blob/%40sveltejs/adapter-node%405.5.8/packages/adapter-node/src/index.js#L57-L60"
      }
    },
    "svelte-kit-pin": {
      "name": "SvelteKit documentation and source",
      "basis": "@sveltejs/kit@3.7.0",
      "sources": {
        "s9003fe9c36ac": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/documentation/docs/20-core-concepts/10-routing.md#L295-L330",
        "sb1f9de08f157": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/documentation/docs/20-core-concepts/20-load.md#L701-L713",
        "sd7e37c941d4f": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/documentation/docs/20-core-concepts/30-form-actions.md#L1-L6",
        "s28f5b97e4768": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/documentation/docs/30-advanced/20-hooks.md#L16-L47",
        "s6243f3b9ca38": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/documentation/docs/20-core-concepts/60-remote-functions.md#L1348-L1356",
        "s02251b9ed947": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/packages/kit/src/runtime/server/page/index.js#L63-L82",
        "s2fc8e3564062": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/packages/kit/src/runtime/server/page/index.js#L164-L234",
        "s2f9a13764a7b": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/packages/kit/src/runtime/server/data/index.js#L38-L84",
        "se9e5dd2d8e8a": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/packages/kit/src/runtime/client/client.js#L1407-L1430",
        "s7190cececb7c": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/packages/kit/src/runtime/server/respond.js#L101-L139",
        "s266cad357590": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/packages/kit/src/runtime/server/respond.js#L166-L182",
        "s84f07955847b": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/packages/kit/src/runtime/server/respond.js#L373-L388",
        "se5af74d1ce6c": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/packages/kit/src/runtime/server/respond.js#L473-L506",
        "s0f3aaaac524c": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/packages/kit/src/runtime/server/respond.js#L312-L345",
        "sa80a3b8f14f1": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/packages/kit/src/exports/node/index.js#L134-L177",
        "sb85291155586": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/packages/kit/src/runtime/server/csrf.js#L10-L60",
        "s07df37ceda35": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/packages/kit/src/runtime/server/csrf.js#L62-L81",
        "s8e6620c9491c": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/packages/kit/src/exports/vite/public.d.ts#L97-L124",
        "sa8c38f65c599": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/packages/kit/src/exports/vite/public.d.ts#L319-L331",
        "sc0fd57ec8d59": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/documentation/docs/20-core-concepts/70-environment-variables.md#L20-L78",
        "sd34a2ab54aef": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/documentation/docs/30-advanced/50-server-only-modules.md#L7-L68",
        "s481866c868c1": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.7.0/documentation/docs/40-best-practices/03-auth.md#L15-L99"
      }
    },
    "svelte-kit-2": {
      "name": "SvelteKit documentation and source",
      "basis": "@sveltejs/kit@2.70.4",
      "sources": {
        "s8857df5dea2e": "https://github.com/sveltejs/kit/blob/%40sveltejs%2Fkit%402.70.4/documentation/docs/20-core-concepts/60-remote-functions.md",
        "sca6bb43ee50c": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%402.70.4/packages/kit/src/exports/public.d.ts#L423-L450",
        "s92236483d761": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%402.70.4/packages/kit/src/exports/public.d.ts#L466-L470",
        "s54070d61d680": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%402.70.4/packages/kit/src/runtime/server/respond.js#L73-L106",
        "sc653457ca500": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%402.70.4/packages/kit/src/runtime/server/respond.js#L111-L130",
        "s71d3dc93cc94": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%402.70.4/packages/kit/src/runtime/server/respond.js#L279-L312",
        "sfca2a03cb072": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%402.70.4/documentation/docs/20-core-concepts/60-remote-functions.md#L1300-L1303",
        "s75722aeca465": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%402.70.4/documentation/docs/30-advanced/50-server-only-modules.md#L9-L61",
        "s0ca5ee3ae2c2": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%402.70.4/documentation/docs/40-best-practices/03-auth.md#L15-L25"
      }
    },
    "svelte-kit-3": {
      "name": "SvelteKit 3.0.0 changelog",
      "basis": "@sveltejs/kit@3.0.0",
      "sources": {
        "s4f76ac707c1c": "https://github.com/sveltejs/kit/blob/%40sveltejs/kit%403.0.0/packages/kit/CHANGELOG.md#L57"
      }
    },
    "nuxt-lock": {
      "name": "Nuxt manifest and lockfile",
      "basis": "v4.7.1",
      "sources": {
        "s0f41ce0c0c8b": "https://github.com/nuxt/nuxt/blob/v4.7.1/packages/nitro-server/package.json#L59",
        "sfb8e9916eb2d": "https://github.com/nuxt/nuxt/blob/v4.7.1/pnpm-lock.yaml#L1211-L1213",
        "s9550115e9f52": "https://github.com/nuxt/nuxt/blob/v4.7.1/pnpm-lock.yaml#L1229-L1231"
      }
    },
    "nuxt": {
      "name": "Nuxt documentation",
      "basis": "4.x",
      "sources": {
        "se2d1e4a2e433": "https://nuxt.com/docs/4.x/directory-structure/server",
        "s32e447cb5ef4": "https://nuxt.com/docs/4.x/guide/going-further/runtime-config"
      }
    },
    "nuxt-output": {
      "name": "Nuxt output source",
      "basis": "v4.7.1",
      "sources": {
        "s022515ade904": "https://github.com/nuxt/nuxt/blob/v4.7.1/packages/nuxt/src/config/resolve/experimental.ts#L92",
        "s05dcb8f1ee8d": "https://github.com/nuxt/nuxt/blob/v4.7.1/packages/nitro-server/src/index.ts#L434-L443",
        "s0db35efcf57b": "https://github.com/nuxt/nuxt/blob/v4.7.1/packages/nitro-server/src/index.ts#L1187-L1199",
        "s7c35fdfee0ec": "https://github.com/nuxt/nuxt/blob/v4.7.1/packages/nitro-server/src/utils.ts#L15-L23"
      }
    },
    "vite-pin": {
      "name": "Vite bind source",
      "basis": "v8.4.6",
      "sources": {
        "scdd74ed821d0": "https://github.com/vitejs/vite/blob/v8.4.6/packages/vite/src/node/build.ts#L395",
        "sb22ad65605c3": "https://github.com/vitejs/vite/blob/v8.4.6/packages/vite/src/node/config.ts#L392-L400",
        "sf3db1cae1d2a": "https://github.com/vitejs/vite/blob/v8.4.6/packages/vite/src/node/utils.ts#L1248-L1260",
        "s09b77fd40086": "https://github.com/vitejs/vite/blob/v8.4.6/docs/guide/env-and-mode.md#L36-L58",
        "sc5dc3e890f64": "https://github.com/vitejs/vite/blob/v8.4.6/packages/vite/src/node/env.ts#L109-L117",
        "s2aba3b2b6c59": "https://github.com/vitejs/vite/blob/v8.4.6/packages/vite/src/node/env.ts#L96-L102"
      }
    },
    "svelte": {
      "name": "SvelteKit documentation",
      "basis": "unknown",
      "sources": {
        "s59abf03bae6a": "https://svelte.dev/docs/kit/adapter-node",
        "s23f255e94668": "https://svelte.dev/docs/kit/@sveltejs-kit-vite",
        "se2fdc4fd5885": "https://svelte.dev/docs/kit/server-only-modules"
      }
    },
    "vite": {
      "name": "Vite documentation",
      "basis": "unknown",
      "sources": {
        "sae9dd90908fc": "https://vite.dev/config/server-options",
        "s16927b810cff": "https://vite.dev/guide/cli",
        "s7c70a12e43ed": "https://vite.dev/config/build-options",
        "sba6dbfdd7590": "https://vite.dev/guide/ssr"
      }
    },
    "h3-pin": {
      "name": "h3 request and Node adapter source at tag commit",
      "basis": "1.15.11",
      "sources": {
        "sc57f23a564cb": "https://github.com/h3js/h3/blob/7b9f41fda6038d26a367c2a26a07ed83ee1dbaac/src/utils/request.ts#L275-L289",
        "scc55a088d6cb": "https://github.com/h3js/h3/blob/7b9f41fda6038d26a367c2a26a07ed83ee1dbaac/src/utils/request.ts#L336-L347",
        "se128416d875b": "https://github.com/h3js/h3/blob/7b9f41fda6038d26a367c2a26a07ed83ee1dbaac/src/adapters/node.ts#L55-L89"
      }
    },
    "node-http": {
      "name": "Node HTTP documentation",
      "basis": "v22.22.1",
      "sources": {
        "sdc846082a7e3": "https://github.com/nodejs/node/blob/v22.22.1/doc/api/http.md#L3653-L3657",
        "sac6de1c6e048": "https://github.com/nodejs/node/blob/v22.22.1/doc/api/net.md#L638-L644"
      }
    },
    "nitro-output": {
      "name": "Nitro output defaults",
      "basis": "2.14.0",
      "sources": {
        "se8650ea5babc": "https://cdn.jsdelivr.net/npm/nitropack@2.14.0/dist/core/index.mjs"
      }
    },
    "nitro-node": {
      "name": "nitropack 2.14.0 published package",
      "basis": "2.14.0",
      "sources": {
        "s071a2f08923e": "https://cdn.jsdelivr.net/npm/nitropack@2.14.0/dist/presets/_resolve.mjs",
        "sf8d36d455560": "https://cdn.jsdelivr.net/npm/nitropack@2.14.0/dist/presets/node/preset.mjs",
        "sb4a77a49e598": "https://cdn.jsdelivr.net/npm/nitropack@2.14.0/dist/presets/node/runtime/node-server.mjs",
        "s955c2d15e449": "https://cdn.jsdelivr.net/npm/nitropack@2.14.0/dist/runtime/internal/app.mjs",
        "se8650ea5babc": "https://cdn.jsdelivr.net/npm/nitropack@2.14.0/dist/core/index.mjs",
        "sc64f0379070c": "https://cdn.jsdelivr.net/npm/nitropack@2.14.0/package.json"
      }
    },
    "nitro-output-docs": {
      "name": "Nitro documentation (rolling)",
      "basis": "unknown",
      "sources": {
        "s47fff9b24fba": "https://nitro.build/config",
        "s51e38e411bfa": "https://nitro.build/docs/assets"
      }
    },
    "grep": {
      "name": "GNU grep",
      "basis": "unknown",
      "sources": {
        "sea43e82b0753": "https://www.gnu.org/software/grep/manual/html_node/Exit-Status.html",
        "s2c1251092e66": "https://www.gnu.org/software/grep/manual/html_node/General-Output-Control.html",
        "sd00017f70dae": "https://www.gnu.org/software/grep/manual/html_node/Matching-Control.html"
      }
    },
    "iproute2-ss": {
      "name": "iproute2 ss source",
      "basis": "v6.19.0",
      "sources": {
        "sde20173b1cdf": "https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/misc/ss.c?h=v6.19.0#n1722",
        "scf8e779f9031": "https://git.kernel.org/pub/scm/network/iproute2/iproute2.git/tree/misc/ss.c?h=v6.19.0#n1484"
      }
    },
    "advisories": {
      "name": "SvelteKit, Nuxt and Vite security advisories",
      "basis": "unknown",
      "sources": {
        "sa5a0aca2d544": "https://github.com/nuxt/nuxt/security/advisories/GHSA-48hr-524c-v5w3",
        "sff2146065bb8": "https://github.com/sveltejs/kit/security/advisories/GHSA-prjg-x2qj-wj3g",
        "s93af6512597a": "https://github.com/sveltejs/kit/security/advisories/GHSA-m9j8-jcmv-hp69",
        "s1ee66386849f": "https://github.com/sveltejs/kit/security/advisories/GHSA-mqj6-p822-rq2j",
        "s134734be46cc": "https://github.com/sveltejs/kit/security/advisories/GHSA-p442-5rpj-jqg7",
        "s06c999c9f9e5": "https://github.com/nuxt/nuxt/security/advisories/GHSA-vrh2-cfcx-c3fg",
        "sd35439ac9e46": "https://github.com/nuxt/nuxt/security/advisories/GHSA-jxc9-w3j6-pwp2",
        "sc9fd55ed73c1": "https://github.com/nuxt/nuxt/security/advisories/GHSA-r99w-jh2x-3mg9",
        "sd3829564ee37": "https://github.com/nuxt/nuxt/security/advisories/GHSA-9473-5f9j-94wq",
        "s97c63f97cbc4": "https://github.com/nuxt/nuxt/security/advisories/GHSA-648h-gw55-m2g7",
        "se1037c735a96": "https://github.com/nuxt/nuxt/security/advisories/GHSA-h5xj-x893-p5f7",
        "sd03c4f792c37": "https://github.com/nuxt/nuxt/security/advisories/GHSA-96x6-fvhx-49hg",
        "sacd563c7f7a6": "https://github.com/vitejs/vite/security/advisories/GHSA-p4f5-76q4-ffq7",
        "s1904b1df6f0b": "https://github.com/vitejs/vite/security/advisories/GHSA-rq7h-c2jc-7f22",
        "sa89448863a6c": "https://github.com/vitejs/vite/security/advisories/GHSA-vfpm-58rq-9qcg",
        "s9196a6892f7b": "https://github.com/sveltejs/kit/security/advisories/GHSA-x35v-76jc-m8f5",
        "sa7d845a77f09": "https://github.com/sveltejs/kit/security/advisories/GHSA-4f37-qxr7-j52m",
        "s55a1612c8a57": "https://github.com/sveltejs/kit/security/advisories/GHSA-pfhg-q3qv-9q6r",
        "s425fc264622d": "https://github.com/sveltejs/kit/security/advisories/GHSA-59wf-wmcq-r5j8",
        "s6655dd88eca3": "https://github.com/sveltejs/kit/security/advisories/GHSA-c35j-4mwc-3m4j",
        "s8f3267257cd6": "https://github.com/sveltejs/kit/security/advisories/GHSA-5r92-qw5m-rwrr",
        "s9c43326ed6b7": "https://github.com/sveltejs/kit/security/advisories/GHSA-3r8g-jcqq-3p5j",
        "s8cb772826b9b": "https://github.com/sveltejs/kit/security/advisories/GHSA-6cf5-gc4q-fm3x"
      }
    }
  },
  "claims": {
    "adapter-bind": {"text": "adapter-node 6.0.8 and 5.5.8 default to 0.0.0.0:3000 only with SOCKET_PATH unset/empty and no systemd socket; set HOST=127.0.0.1 PORT=3000.", "components": ["adapter", "adapter-5", "svelte"], "sources": ["adapter:s51ab891f34f1", "adapter:s96e1ed65f4f5", "adapter:s0270263ef899", "adapter-5:s7df67f2db1e0", "adapter-5:s46cbd2112a90", "adapter-5:s94f2eba521bc", "svelte:s59abf03bae6a"], "status": "REASONED"},
    "adapter-origin": {"text": "Set ORIGIN, or paths.origin in SvelteKit 3, to the external HTTPS origin; adapter-node 6.0.8 ignores ORIGIN when paths.origin is set. adapter-node 6.0.0 removed ORIGIN and 6.0.2 restored it. Trust PROTOCOL_HEADER/HOST_HEADER only behind a trusted proxy.", "components": ["adapter", "svelte-kit-pin", "svelte"], "sources": ["svelte:s59abf03bae6a", "adapter:s35a757e6bd0f", "adapter:sb77511965881", "adapter:s304a4ee67c40", "svelte-kit-pin:sa8c38f65c599"], "status": "REASONED"},
    "adapter-ip": {"text": "ADDRESS_HEADER and XFF_DEPTH configure proxy-derived client IP and require trusted proxy handling.", "components": ["svelte"], "sources": ["svelte:s59abf03bae6a"], "status": "REASONED"},
    "svelte-ssrf": {"text": "GHSA-prjg-x2qj-wj3g: SvelteKit self-fetches in 2.70.3 and earlier followed redirects, so an attacker who influences the request origin could cause SSRF; 2.70.4 is patched (listed, and in its source); the text says 3.0.0. The fix does not validate the origin. Guide advice: set a fixed trusted origin on patched releases too.", "components": ["svelte-kit-pin", "svelte-kit-2", "advisories"], "sources": ["advisories:sff2146065bb8", "svelte-kit-pin:s0f3aaaac524c", "svelte-kit-2:s71d3dc93cc94"], "status": "REASONED"},
    "csrf-check": {"text": "SvelteKit checks Origin on POST/PUT/PATCH/DELETE with a form content type; 2.70.4 counts four form types; 3.7.0 also checks a missing Content-Type and text/ping. csrf.checkOrigin (default true) is deprecated in 2.70.4, gone in 3.0.0. GHSA-mqj6-p822-rq2j: some requests missed the check up to 3.4.0, fixed in 3.4.1, no fixed 2.x release. Guide advice: give JSON/other content origin/session checks.", "components": ["svelte-kit-pin", "svelte-kit-2", "svelte-kit-3", "svelte", "advisories"], "sources": ["svelte:s23f255e94668", "svelte-kit-pin:sb85291155586", "svelte-kit-pin:s7190cececb7c", "svelte-kit-pin:s8e6620c9491c", "svelte-kit-2:sca6bb43ee50c", "svelte-kit-2:s54070d61d680", "svelte-kit-3:s4f76ac707c1c", "advisories:s1ee66386849f"], "status": "REASONED"},
    "svelte-kit-2-unfixed": {"text": "No fixed 2.x @sveltejs/kit release is listed for GHSA-x35v, 4f37, pfhg (no flag), 59wf, c35j, 5r92, 3r8g, 6cf5, p442 (remote functions) or mqj6 (CSRF). Guide advice: run 3.4.1 or later; the x35v fix is partial: at most 1 parameter per directory and 1 rest parameter per route.", "components": ["advisories"], "sources": ["advisories:s9196a6892f7b", "advisories:sa7d845a77f09", "advisories:s55a1612c8a57", "advisories:s425fc264622d", "advisories:s6655dd88eca3", "advisories:s8f3267257cd6", "advisories:s9c43326ed6b7", "advisories:s8cb772826b9b", "advisories:s134734be46cc", "advisories:s1ee66386849f"], "status": "REASONED"},
    "csrf-trust": {"text": "csrf.trustedOrigins defaults empty; list specific form origins, with wildcard trust discouraged. In 3.7.0 it is not honored for remote function requests.", "components": ["svelte-kit-pin", "svelte-kit-2", "svelte"], "sources": ["svelte:s23f255e94668", "svelte-kit-pin:s8e6620c9491c", "svelte-kit-pin:s07df37ceda35", "svelte-kit-2:sca6bb43ee50c"], "status": "REASONED"},
    "svelte-public": {"text": "SvelteKit 3.7.0 docs: variables declared in src/env.ts are private unless public: true exposes them to the browser. SvelteKit 2.70.4 types: env.publicPrefix (default PUBLIC_) marks env variables safe to expose to client-side code. Guide advice: keep secrets out of both.", "components": ["svelte-kit-pin", "svelte-kit-2"], "sources": ["svelte-kit-pin:sc0fd57ec8d59", "svelte-kit-2:s92236483d761"], "status": "REASONED"},
    "svelte-private": {"text": "Private env modules and server filenames are server-only. SvelteKit 3.7.0 adds server directories anywhere except src/routes and the static directory; 2.70.4 covers $lib/server. SvelteKit errors on client import chains, including dynamic imports.", "components": ["svelte-kit-pin", "svelte-kit-2", "svelte"], "sources": ["svelte:se2fdc4fd5885", "svelte-kit-pin:sd34a2ab54aef", "svelte-kit-2:s75722aeca465"], "status": "REASONED"},
    "svelte-import-guard": {"text": "GHSA-m9j8-jcmv-hp69 (high): in @sveltejs/kit 3.0.0 to 3.1.0 the server-only import guard could fail for imports made through src/params.js, potentially exposing secrets; fixed in 3.1.1. Guide advice: upgrade, rebuild and rotate secrets that such an import could reach.", "components": ["advisories"], "sources": ["advisories:s93af6512597a"], "status": "REASONED"},
    "svelte-routes": {"text": "Pinned docs and source show layout `load` does not run on every request, layout/page `load` run concurrently unless a child calls `await parent()`, `+layout` has no effect on `+server.js`, and form actions run before page loads. Guide advice: do not rely on a layout guard to protect a sibling page load, form action or directly reached endpoint; check the session before protected work in each.", "components": ["svelte-kit-pin"], "sources": ["svelte-kit-pin:s9003fe9c36ac", "svelte-kit-pin:sb1f9de08f157", "svelte-kit-pin:sd7e37c941d4f", "svelte-kit-pin:se9e5dd2d8e8a", "svelte-kit-pin:s2f9a13764a7b", "svelte-kit-pin:s2fc8e3564062", "svelte-kit-pin:s02251b9ed947"], "status": "REASONED"},
    "svelte-handle": {"text": "Pinned hooks docs describe `handle` for SvelteKit server requests, including prerendering; runtime source calls it after checks that can reject requests before the hook and lets it return before `resolve`. The 3.7.0 auth page advises matching on `event.route.id`, since a pathname check can be bypassed with encoding.", "components": ["svelte-kit-pin"], "sources": ["svelte-kit-pin:s28f5b97e4768", "svelte-kit-pin:s6243f3b9ca38", "svelte-kit-pin:s7190cececb7c", "svelte-kit-pin:s266cad357590", "svelte-kit-pin:s84f07955847b", "svelte-kit-pin:se5af74d1ce6c", "svelte-kit-pin:s0f3aaaac524c", "svelte-kit-pin:s481866c868c1"], "status": "REASONED"},
    "svelte-handle-adapter": {"text": "In adapter-node 6.0.8 and 5.5.8, client assets and already prerendered pages are served before SSR, so they do not reach `handle` through that adapter.", "components": ["adapter", "adapter-5"], "sources": ["adapter:s26e01ceba1a1", "adapter:sdb2dc2c77e7d", "adapter-5:sb695404abcb6", "adapter-5:s9883176ada80"], "status": "REASONED"},
    "svelte-handle-remote": {"text": "For client remote function requests the runtime can take the calling-page path from request headers. In 3.7.0 `query` code cannot read these fields, but a crafted query request can set what `handle` sees, so never trust url, route or params of a remote request. In 2.70.4 it holds for all remote functions. Both majors' docs say never to use them to authorize data access.", "components": ["svelte-kit-pin", "svelte-kit-2"], "sources": ["svelte-kit-pin:s28f5b97e4768", "svelte-kit-pin:s6243f3b9ca38", "svelte-kit-pin:s266cad357590", "svelte-kit-pin:s84f07955847b", "svelte-kit-pin:se5af74d1ce6c", "svelte-kit-2:sfca2a03cb072", "svelte-kit-2:sc653457ca500"], "status": "REASONED"},
    "nuxt-island-component": {"text": "GHSA-48hr-524c-v5w3: server island props can render a chosen globally registered component or HTML element without vue.runtimeCompiler, not run code; Nuxt 3.1.0 to 3.21.9 and 4.0.0 to 4.5.0, fixed in 3.21.10 and 4.5.1.", "components": ["advisories"], "sources": ["advisories:sa5a0aca2d544"], "status": "REASONED"},
    "nuxt-island-explicit": {"text": "The GHSA-48hr-524c-v5w3 fix rejects only a top-level `as` prop; an island that forwards an untrusted value into dynamic component resolution, or takes it under another prop name, stays exposed in every version.", "components": ["advisories"], "sources": ["advisories:sa5a0aca2d544"], "status": "REASONED"},
    "nuxt-island-workaround": {"text": "Vendor workaround for GHSA-48hr-524c-v5w3, in every version: declare an island's props or set inheritAttrs: false, pass no island prop to a dynamic component (:is), resolveDynamicComponent, h() or a rendering prop such as as, and choose from a fixed list of imports. Also avoid registering sensitive components globally.", "components": ["advisories"], "sources": ["advisories:sa5a0aca2d544"], "status": "REASONED"},
    "svelte-remote-live": {"text": "GHSA-p442-5rpj-jqg7 (experimental flag): private query.live functions could collide so one's authorization did not run, @sveltejs/kit 2.61.0 to 3.4.0; fixed in 3.4.1, no fixed 2.x. Workaround: no iteration with identical arguments in one request; exporting also works but publishes an endpoint, so check authorization and validate input first.", "components": ["advisories", "svelte-kit-2"], "sources": ["advisories:s134734be46cc", "svelte-kit-2:s8857df5dea2e"], "status": "REASONED"},
    "svelte-handle-advice": {"text": "Guide advice: use `handle` to block unauthorized SvelteKit requests that reach it; a redirect-only or `event.locals`-only hook leaves directly reached endpoints and form actions open unless they check the session; do not rely on calling-page fields alone, and authorize each specific resource where served because a session check alone does not authorize it.", "components": ["adapter", "svelte-kit-pin"], "sources": ["svelte-kit-pin:s28f5b97e4768", "svelte-kit-pin:s6243f3b9ca38", "svelte-kit-pin:s7190cececb7c", "svelte-kit-pin:s266cad357590", "svelte-kit-pin:s84f07955847b", "svelte-kit-pin:se5af74d1ce6c", "svelte-kit-pin:s0f3aaaac524c", "adapter:s26e01ceba1a1", "adapter:sdb2dc2c77e7d"], "status": "REASONED"},
    "svelte-mfa": {"text": "The pinned auth pages say auth cookies can be checked in server hooks with the user in locals, and point to Better Auth or a guide (Pilcrow's Auth Book in 3.7.0, Lucia in 2.70.4); they name no built-in sign-in or MFA (inference). Guide advice: get MFA from the identity provider per oidc-integration.md or a fronting login proxy per fronting-auth.md.", "components": ["svelte-kit-pin", "svelte-kit-2"], "sources": ["svelte-kit-pin:s481866c868c1", "svelte-kit-2:s0ca5ee3ae2c2"], "status": "REASONED"},
    "proxy-tls": {"text": "Guide advice: terminate TLS at the reverse proxy in front of the SvelteKit adapter-node or Nitro node-server process (nginx.md, caddy.md) and keep that process bound to loopback.", "components": ["svelte", "nitro-node"], "sources": ["svelte:s59abf03bae6a", "nitro-node:sb4a77a49e598"], "status": "REASONED"},
    "nuxt-handlers": {"text": "Nuxt auto-registers server/api, server/routes and middleware; middleware runs first, but context.auth alone enforces nothing. The Nuxt page says middleware should not return anything or close or respond to the request, and only inspect or extend the request context or throw an error. Guide advice: respond from route handlers, or check each handler.", "components": ["nuxt"], "sources": ["nuxt:se2d1e4a2e433"], "status": "REASONED"},
    "nuxt-auth": {"text": "Nuxt ships no built-in authentication. Guide advice: enforce access server-side, not with client redirects.", "components": ["nuxt"], "sources": ["nuxt:se2d1e4a2e433"], "status": "REASONED"},
    "nuxt-mfa": {"text": "The cited Nuxt server page names no MFA setting (inference from that page). Guide advice: get sign-in and MFA from an identity provider per oidc-integration.md or a fronting login proxy per fronting-auth.md.", "components": ["nuxt"], "sources": ["nuxt:se2d1e4a2e433"], "status": "REASONED"},
    "nuxt-gates": {"text": "Nuxt advisories: route rules bypassed by repeated or encoded slashes and on _payload.json (4.0.0 up to 4.7.0, fixed in 4.7.0), server/middleware path checks bypassed by a leading // (4.6.0 to 4.6.3, fixed in 4.6.4), and remote code execution through server island props (fixed in 4.5.1). Guide advice: run 4.7.0 or later and check access in each handler and data source.", "components": ["advisories"], "sources": ["advisories:s06c999c9f9e5", "advisories:sd35439ac9e46", "advisories:sc9fd55ed73c1", "advisories:sd3829564ee37"], "status": "REASONED"},
    "nuxt-three": {"text": "Nuxt 3 is end of life with no fix for GHSA-vrh2, jxc9, 96x6, 648h and h5xj. GHSA-9473 also affects Nuxt 3 from 3.4.0, fixed in 3.21.10.", "components": ["advisories"], "sources": ["advisories:s06c999c9f9e5", "advisories:sd35439ac9e46", "advisories:sd03c4f792c37", "advisories:s97c63f97cbc4", "advisories:se1037c735a96", "advisories:sd3829564ee37"], "status": "REASONED"},
    "nuxt-imports": {"text": "In Nuxt v4.7.1 experimental.nitroAutoImports is on by default below compatibility version 5. With it off, the guide expects its handler snippet to need an import line (inference).", "components": ["nuxt-output"], "sources": ["nuxt-output:s022515ade904"], "status": "REASONED"},
    "nuxt-private": {"text": "Direct runtimeConfig keys are server-only with NUXT_ overrides; rendering or passing to useState can disclose them.", "components": ["nuxt"], "sources": ["nuxt:s32e447cb5ef4"], "status": "REASONED"},
    "nuxt-public": {"text": "runtimeConfig.public is client-exposed with NUXT_PUBLIC_ overrides, not proxy/cookie configuration.", "components": ["nuxt"], "sources": ["nuxt:s32e447cb5ef4"], "status": "REASONED"},
    "nuxt-secrets": {"text": "Nuxt advisories: an exposed dev server served private runtimeConfig resolved at build time (fixed in 4.6.3) and from earlier build output (fixed in 4.7.0), and unhandled server rendering errors sent their message and data to clients (fixed in 4.6.4). Guide advice: leave secrets empty in nuxt.config and supply them through NUXT_ variables.", "components": ["advisories"], "sources": ["advisories:s97c63f97cbc4", "advisories:se1037c735a96", "advisories:sd03c4f792c37"], "status": "REASONED"},
    "nuxt-bind": {"text": "nitropack 2.14.0 node-server reads the listen host from NITRO_HOST or HOST with no default, so with neither set Node listens on all interfaces. Nuxt v4.7.1 locks that version. Guide advice: set NITRO_HOST=127.0.0.1 and NITRO_PORT to bind loopback, and check the listener.", "components": ["nuxt-lock", "nitro-node"], "sources": ["nitro-node:sb4a77a49e598", "nuxt-lock:s0f41ce0c0c8b", "nuxt-lock:s9550115e9f52"], "status": "REASONED"},
    "vite-production": {"text": "Vite dev/preview is development tooling; deploy dist through a production server, CDN or platform, and put TLS, authentication and MFA there or in a fronting login proxy (guide advice).", "components": ["vite"], "sources": ["vite:s16927b810cff"], "status": "REASONED"},
    "vite-bind": {"text": "Vite 8.4.6 server.host defaults localhost; true/0.0.0.0 exposes all addresses and should not remain beyond trusted-network tests.", "components": ["vite-pin", "vite"], "sources": ["vite-pin:sf3db1cae1d2a", "vite:sae9dd90908fc"], "status": "REASONED"},
    "vite-hosts": {"text": "server.allowedHosts defaults empty with localhost, .localhost and IPs allowed; true disables protection and permits DNS rebinding. Prefer explicit names.", "components": ["vite"], "sources": ["vite:sae9dd90908fc"], "status": "REASONED"},
    "vite-exposed": {"text": "Vite advisories for a dev server exposed with --host or server.host: remote code execution (GHSA-p4f5-76q4-ffq7, critical, fixed in 8.3.7, 8.2.5, 8.1.7, 7.3.8 and 6.4.6), and file content read outside server.fs (GHSA-rq7h-c2jc-7f22 and GHSA-vfpm-58rq-9qcg, fixed in 8.3.3). Guide advice: upgrade and keep the dev server on localhost.", "components": ["advisories"], "sources": ["advisories:sacd563c7f7a6", "advisories:s1904b1df6f0b", "advisories:sa89448863a6c"], "status": "REASONED"},
    "vite-env-prefix": {"text": "Pinned Vite 8.4.6: VITE_-prefixed variables, from .env files or the process environment, are exposed in client-side code and bundled at build time; envPrefix (default VITE_) changes the prefix and an empty-string value throws. Guide advice: never give a secret the prefix; keep secrets server-side.", "components": ["vite-pin"], "sources": ["vite-pin:s09b77fd40086", "vite-pin:sc5dc3e890f64", "vite-pin:s2aba3b2b6c59"], "status": "REASONED"},
    "verify-bind": {"text": "After setting the loopback bind, run `ss -Hltn 'sport = :3000'` on the production host. A Local Address of `0.0.0.0:3000`, `[::]:3000` or `*:3000` (all interfaces; adapter-node and Nitro default) exits 1 even beside others; else every listener on `127.0.0.1:3000` or `[::1]:3000` exits 0; any other address exits 3. Seen on bare Node listeners; defaults reasoned from sources; no deployment run.", "components": ["adapter", "adapter-5", "vite-pin", "node-http", "nitro-node", "iproute2-ss"], "sources": ["adapter:s96e1ed65f4f5", "nitro-node:sb4a77a49e598", "vite-pin:sf3db1cae1d2a", "iproute2-ss:sde20173b1cdf", "iproute2-ss:scf8e779f9031", "node-http:sac6de1c6e048", "adapter-5:s46cbd2112a90"], "status": "REASONED", "verify": [3]},
    "verify-private": {"text": "Guide expects anonymous /api/private 401; enforcement needs app/server handlers, not client redirects.", "components": ["nuxt"], "sources": ["nuxt:se2d1e4a2e433"], "status": "REASONED", "verify": [1]},
    "verify-secret": {"text": "Guide advice: scan browser-served output: adapter-node build/client and build/prerendered, Nuxt .output/public, Vite dist, scanned whole following symlinks; only a result with every match under dist/server/ is reported as server output, else FINDING with dist/server/ matches labelled. Guide advice: adjust paths for custom layouts/SSR; reject absence.", "components": ["adapter", "adapter-5", "nuxt-output", "vite-pin", "vite", "nitro-output", "nitro-output-docs", "grep"], "sources": ["grep:sea43e82b0753", "grep:s2c1251092e66", "grep:sd00017f70dae", "adapter:s86dd4ea1187c", "adapter:sdebbd86d2411", "adapter:s26e01ceba1a1", "adapter:sdb2dc2c77e7d", "nuxt-output:s05dcb8f1ee8d", "nuxt-output:s0db35efcf57b", "nuxt-output:s7c35fdfee0ec", "nitro-output:se8650ea5babc", "nitro-output-docs:s47fff9b24fba", "nitro-output-docs:s51e38e411bfa", "vite-pin:sb22ad65605c3", "vite-pin:scdd74ed821d0", "vite:s7c70a12e43ed", "vite:sba6dbfdd7590", "adapter-5:s767a92fbc191", "adapter-5:s3dbbbdc5224a"], "status": "REASONED", "verify": [2]},
    "verify-secret-grep": {"text": "Prompt full literal secret; grep stdin: 0 finding, 1 no match, others errors. Clean cannot rule out transformed secrets or runtime responses; hidden input and set +x keep the secret from argv, history and tracing, not the account owner or root.", "components": ["adapter", "nuxt-output", "vite-pin", "vite", "nitro-output", "nitro-output-docs", "grep"], "sources": ["grep:sea43e82b0753", "grep:s2c1251092e66", "grep:sd00017f70dae", "adapter:s86dd4ea1187c", "adapter:sdebbd86d2411", "adapter:s26e01ceba1a1", "adapter:sdb2dc2c77e7d", "nuxt-output:s05dcb8f1ee8d", "nuxt-output:s0db35efcf57b", "nuxt-output:s7c35fdfee0ec", "nitro-output:se8650ea5babc", "nitro-output-docs:s47fff9b24fba", "nitro-output-docs:s51e38e411bfa", "vite-pin:sb22ad65605c3", "vite-pin:scdd74ed821d0", "vite:s7c70a12e43ed", "vite:sba6dbfdd7590"], "status": "REASONED", "verify": [2]},
    "verify-host": {"text": "The deployed application must not trust a spoofed Host. The supplied Vite allowlist reference covers its dev server. Guide assessment: for this probe, exposed means the application responds to the spoofed Host, so curl prints its first response line.", "components": ["adapter", "svelte-kit-pin", "nuxt-lock", "vite", "h3-pin", "node-http", "nitro-node"], "sources": ["vite:sae9dd90908fc", "adapter:s35a757e6bd0f", "adapter:s52fe41e9757f", "adapter:sdfee2a8528ed", "nitro-node:s071a2f08923e", "nitro-node:sf8d36d455560", "nitro-node:sb4a77a49e598", "nitro-node:sc64f0379070c", "svelte-kit-pin:sa80a3b8f14f1", "h3-pin:sc57f23a564cb", "h3-pin:scc55a088d6cb", "h3-pin:se128416d875b", "node-http:sdc846082a7e3", "nuxt-lock:sfb8e9916eb2d"], "status": "REASONED", "verify": [1]},
    "verify-host-fixed": {"text": "Guide assessment: fixed means a fronting proxy or server refuses the unknown Host before the application; apply the default-server refusal pattern in [nginx.md](nginx.md) to the probed HTTPS listener. With a refusal response, curl prints its status line; with nginx return 444 closing without a response, curl prints no status line.", "components": ["adapter", "svelte-kit-pin", "nuxt-lock", "vite", "h3-pin", "node-http", "nitro-node"], "sources": ["vite:sae9dd90908fc", "adapter:s35a757e6bd0f", "adapter:s52fe41e9757f", "adapter:sdfee2a8528ed", "nitro-node:s071a2f08923e", "nitro-node:sf8d36d455560", "nitro-node:sb4a77a49e598", "nitro-node:sc64f0379070c", "svelte-kit-pin:sa80a3b8f14f1", "h3-pin:sc57f23a564cb", "h3-pin:scc55a088d6cb", "h3-pin:se128416d875b", "node-http:sdc846082a7e3", "nuxt-lock:sfb8e9916eb2d"], "status": "REASONED", "verify": [1]},
    "verify-host-judge": {"text": "Neither a status line nor silence alone proves which layer handled the request or whether the application builds URLs or redirects from Host. Correlate proxy and application logs with the probe and a working allowed-host control; inspect response headers and generated URLs separately to judge Host use.", "components": ["adapter", "svelte-kit-pin", "nuxt-lock", "vite", "h3-pin", "node-http", "nitro-node"], "sources": ["vite:sae9dd90908fc", "adapter:s35a757e6bd0f", "adapter:s52fe41e9757f", "adapter:sdfee2a8528ed", "nitro-node:s071a2f08923e", "nitro-node:sf8d36d455560", "nitro-node:sb4a77a49e598", "nitro-node:sc64f0379070c", "svelte-kit-pin:sa80a3b8f14f1", "h3-pin:sc57f23a564cb", "h3-pin:scc55a088d6cb", "h3-pin:se128416d875b", "node-http:sdc846082a7e3", "nuxt-lock:sfb8e9916eb2d"], "status": "REASONED", "verify": [1]},
    "verify-host-adapter": {"text": "In the traced adapter-node 6.0.8 and 5.5.8 and SvelteKit Node request conversion, the configured origin (paths.origin in 6.0.8, or ORIGIN) or configured/request headers form the request URL; these files do not apply a Host allowlist.", "components": ["adapter", "adapter-5", "svelte-kit-pin"], "sources": ["adapter:s35a757e6bd0f", "adapter:s52fe41e9757f", "adapter:sdfee2a8528ed", "svelte-kit-pin:sa80a3b8f14f1", "adapter-5:s650a1bba5c39", "adapter-5:seddbc61d992a", "adapter-5:sb8d9953e2c26"], "status": "REASONED", "verify": [1]},
    "verify-host-nitro": {"text": "In the traced nitropack 2.14.0 node-server and app construction, the h3 app is passed to Node HTTP or HTTPS without a Host allowlist. Nuxt v4.7.1 resolves h3 1.15.11; its traced request utilities read Host or optionally forwarded Host and construct a URL without an allowlist; the tagged source exports toNodeListener, which creates an event and calls app.handler, matching the adapter Nitro imports.", "components": ["nuxt-lock", "h3-pin", "nitro-node"], "sources": ["nitro-node:s071a2f08923e", "nitro-node:sf8d36d455560", "nitro-node:sb4a77a49e598", "nitro-node:sc64f0379070c", "h3-pin:sc57f23a564cb", "h3-pin:scc55a088d6cb", "h3-pin:se128416d875b", "nuxt-lock:sfb8e9916eb2d", "nitro-node:s955c2d15e449"], "status": "REASONED", "verify": [1]},
    "verify-host-scope": {"text": "Node v22.22.1 documents a default missing-Host rejection for HTTP/1.1, not an allowed-host list. Guide assessment: these source paths do not establish a universal Host rejection outcome or how the hosting platform treats Host and forwarded headers.", "components": ["adapter", "svelte-kit-pin", "nuxt-lock", "vite", "h3-pin", "node-http", "nitro-node"], "sources": ["vite:sae9dd90908fc", "adapter:s35a757e6bd0f", "adapter:s52fe41e9757f", "adapter:sdfee2a8528ed", "nitro-node:s071a2f08923e", "nitro-node:sf8d36d455560", "nitro-node:sb4a77a49e598", "nitro-node:sc64f0379070c", "svelte-kit-pin:sa80a3b8f14f1", "h3-pin:sc57f23a564cb", "h3-pin:scc55a088d6cb", "h3-pin:se128416d875b", "node-http:sdc846082a7e3", "nuxt-lock:sfb8e9916eb2d"], "status": "REASONED", "verify": [1]},
    "verify-proxy": {"text": "The mapped Verify block checks only the anonymous /api/private status and the spoofed-Host request; no block checks cookies or redirects behind the proxy. With the SvelteKit origin set, hand-check Secure cookies and HTTPS redirect Locations. Nuxt: check preset and platform, not NUXT_PUBLIC_.", "components": ["adapter", "adapter-5", "nuxt-lock", "nuxt", "svelte", "nitro-node"], "sources": ["svelte:s59abf03bae6a", "nuxt:s32e447cb5ef4", "adapter:s35a757e6bd0f", "adapter:s52fe41e9757f", "adapter:sdfee2a8528ed", "nuxt-lock:s9550115e9f52", "nitro-node:s071a2f08923e", "nitro-node:sf8d36d455560", "nitro-node:sb4a77a49e598", "nitro-node:s955c2d15e449", "nitro-node:se8650ea5babc", "nitro-node:sc64f0379070c", "adapter-5:s650a1bba5c39", "adapter-5:seddbc61d992a", "adapter-5:sb8d9953e2c26"], "status": "REASONED", "verify": [1]},
    "verify-proxy-origin": {"text": "Without a set origin, adapter-node 6.0.8 and 5.5.8 use https unless PROTOCOL_HEADER is set and Host unless HOST_HEADER is.", "components": ["adapter", "adapter-5", "nuxt-lock", "nuxt", "svelte", "nitro-node"], "sources": ["svelte:s59abf03bae6a", "nuxt:s32e447cb5ef4", "adapter:s35a757e6bd0f", "adapter:s52fe41e9757f", "adapter:sdfee2a8528ed", "nuxt-lock:s9550115e9f52", "nitro-node:s071a2f08923e", "nitro-node:sf8d36d455560", "nitro-node:sb4a77a49e598", "nitro-node:s955c2d15e449", "nitro-node:se8650ea5babc", "nitro-node:sc64f0379070c", "adapter-5:s650a1bba5c39", "adapter-5:seddbc61d992a", "adapter-5:sb8d9953e2c26"], "status": "REASONED"},
    "verify-proxy-nitro": {"text": "Nuxt 4.7.1 locks nitropack 2.14.0, which falls back to its node-server preset for a non-static production build with no preset named or matched; that preset passes the h3 app through toNodeListener to a Node HTTP or HTTPS server.", "components": ["nuxt-lock", "nitro-node"], "sources": ["nuxt-lock:s9550115e9f52", "nitro-node:s071a2f08923e", "nitro-node:sf8d36d455560", "nitro-node:sb4a77a49e598", "nitro-node:s955c2d15e449", "nitro-node:se8650ea5babc", "nitro-node:sc64f0379070c"], "status": "REASONED", "verify": [1]},
    "verify-proxy-scope": {"text": "Guide assessment: Nuxt's own trusted-proxy and origin handling come from its deployment preset and hosting platform rather than one documented app-level variable; the cited lines do not establish how h3 1.x or the hosting platform treats Host and forwarded headers or a deployed cookie and redirect outcome.", "components": ["adapter", "nuxt-lock", "nuxt", "svelte", "nitro-node"], "sources": ["svelte:s59abf03bae6a", "nuxt:s32e447cb5ef4", "adapter:s35a757e6bd0f", "adapter:s52fe41e9757f", "adapter:sdfee2a8528ed", "nuxt-lock:s9550115e9f52", "nitro-node:s071a2f08923e", "nitro-node:sf8d36d455560", "nitro-node:sb4a77a49e598", "nitro-node:s955c2d15e449", "nitro-node:se8650ea5babc", "nitro-node:sc64f0379070c"], "status": "REASONED", "verify": [1]}
  }
}
````
<!-- version-basis:end -->
