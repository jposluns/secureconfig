# Docker and Compose: exposure, TLS, and authentication

Docker runs apps in containers, packages bundling an app with what it needs, and Compose starts several containers from one file. This guide helps your AI assistant configure a deployment securely, including only the TLS proxy public, every other port kept private, and secrets kept out of images.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/docker.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against Docker Engine minimum boundary 28.0, Moby Docker service unit v28.3.3, Docker firewalld reload fix 28.3.3, systemd unit ordering v262, Git ignore rules v2.49.0, PostgreSQL 17, Caddy v2.11.9, and nginx authentication source release-1.26.3, plus 3 more recorded bases; 8 further sources are pinned to a commit and 8 carry no recorded version. Metadata reviewed 2026-12-01; documentation checked September 2026. The guide records 27 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

Containers are where accidental exposure happens most. Two Docker behaviours cause it:

1. `ports: - "3000:3000"` (or `-p 3000:3000`) publishes on every host address, `0.0.0.0` and `[::]`, at the time of writing.
2. On Linux, Docker programs iptables/nftables directly, so published ports are reachable **even when UFW or firewalld says the port is blocked**. A `ufw deny 3000` rule does not protect a published container port.

## 1. Publish nothing except the TLS proxy

Bind anything that must be reachable from the host to loopback, and give everything else no `ports:` entry at all; containers on the same Compose network reach each other by service name without published ports.

```yaml
services:
  app:
    build: .
    # no ports: entry; only the proxy is published
  db:
    image: postgres:17
    # no ports: entry; the app reaches it at db:5432 on the internal network
```

Where a host-published port is genuinely needed for local access:

```yaml
    ports:
      - "127.0.0.1:3000:3000"
```

That host-IP restriction requires Docker Engine 28.0 or later, with the firewalld-reload caveat below. Before 28.0, under the default bridge configuration, a neighbour on the same layer-2 segment could reach a port mapped to a loopback address, a remote host could reach a container on a published port despite the host-IP binding, and an unpublished container port was reachable by routing directly to the container if the host's forwarding policy allowed it; 28.0 fixed all three. Check the running Engine version (`docker version --format '{{.Server.Version}}'`, not the client's). The instruction for an older engine is to treat the address in a publish string as a convenience, not a boundary, and to restrict the port in the `DOCKER-USER` chain below or upstream of the host (a cloud security group or a network ACL), since a host firewall like UFW or firewalld does not reach a published port (see the top of this guide).

On Linux, when Docker Engine runs in the host's network namespace with firewalld running, Engine 28.2.x and 28.3.0 through 28.3.2 failed to restore container-address filtering rules after a firewalld reload. A remote host with a route to the bridge network could then reach published ports at container addresses, including loopback-only publications; unpublished ports remained filtered. Where firewalld is used, run Engine 28.3.3 or later, which fixes this regression (CVE-2025-54388, GHSA-x4rx-4gw3-53p4). Rootless Mode and Docker Desktop are unaffected by this regression.

As this guide's assessment, where a port must be published on a routable interface, because other hosts need it but the whole internet does not, the most reliable restriction is upstream of the host, in a cloud security group or a network ACL: it does not depend on Docker's firewall backend, its userland proxy, or the host's boot order. See [cloud-firewalls.md](cloud-firewalls.md) for sourced AWS security-group, Google Cloud VPC firewall and Azure NSG rules; network-ACL configuration is not directly sourced here. On the host itself, filter it in the `DOCKER-USER` iptables chain (Docker's iptables backend only; its nftables backend has no such chain), whose rules Docker evaluates before its own accept rules. Match only new connections, so the rule does not also drop the replies to connections your own containers open, which arrive on the same interface and would otherwise lose their outbound access:

```bash
# IPv4, run as root; replace ext_if with your external interface and the subnet with your own
iptables -I DOCKER-USER -i ext_if -m conntrack --ctstate NEW ! -s 192.0.2.0/24 -j DROP
```

This runs after destination NAT, so an ordinary destination match sees a container's internal IP and port, not the published host IP or port; it also covers every published port arriving on that interface, so scope it to one service with conntrack's `--ctorigdstport` and `--ctdir ORIGINAL` if you need to. As this guide's reasoning, `iptables` covers IPv4 only. Cover native IPv6 forwarding with an equivalent `ip6tables` `DOCKER-USER` rule, but note a second path: publishing without a host IP on an IPv4-only bridge with `--userland-proxy=true` (the default) also makes the port answer on the host's IPv6 addresses through Docker's userland proxy (it maps IPv6 to the container's IPv4). As this guide's reasoning, that connection terminates on a host process, so it traverses the host `INPUT` chain, not `FORWARD`, and a `DOCKER-USER` rule (which lives in `FORWARD`) never sees it. Close that path by publishing to a specific address (`-p 127.0.0.1:3000:3000` or a chosen IPv4), disabling the userland proxy, or restricting the host's IPv6 `INPUT`. Probe IPv4 and IPv6 separately, each from an allowed and a disallowed source. Confirm with `sudo iptables -nvL DOCKER-USER`, watching its counters, and by probing the port from a host outside the allowed subnet, expecting a timeout, and one inside it, expecting a connection. As this guide's assessment, the rule does not survive a reboot and is not in place while the host boots; persist just the DOCKER-USER rules with a startup unit ordered after the Docker service, not a blanket `iptables-persistent` save (which, as this guide's assessment, also captures Docker's own dynamic chains and can break container networking on the next boot). The instruction where the boot-time window matters is to rely on the upstream control.

## 2. Terminate TLS in one proxy container

Caddy is the least configuration ([caddy.md](caddy.md)); nginx ([nginx.md](nginx.md)) and Traefik ([traefik.md](traefik.md)) work the same way. A complete pattern:

```yaml
services:
  app:
    build: .

  caddy:
    image: caddy:2
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./Caddyfile:/etc/caddy/Caddyfile:ro
      - caddy_data:/data
      - caddy_config:/config

volumes:
  caddy_data:
  caddy_config:
```

`Caddyfile`:

```caddyfile
app.example.com {
    reverse_proxy app:3000
}
```

Caddy obtains and renews the certificate automatically ([free-certificates.md](free-certificates.md) explains the ACME requirements). As this guide's recommendation, hosts with no inbound ports but a domain you can put on Cloudflare should use [cloudflare.md](cloudflare.md); run the `cloudflared` connector as a container on the app's Compose network and point it at `http://app:3000`. As this guide's recommendation, hosts with no domain at all should use [tailscale.md](tailscale.md) (Serve for private tailnet access or Funnel for public access), or [self-signed.md](self-signed.md) for internal use. Docker documents service-name lookup on the shared Compose network; the `http://app:3000` origin is this guide's inference from that lookup and [cloudflare.md](cloudflare.md)'s HTTP origin example, while the cited Cloudflare origin parameters show an HTTPS service URL rather than this literal HTTP value. This guide does not show the tunnel-token setup; [cloudflare.md](cloudflare.md) gives the protected `--token-file` path.

## 3. Authentication and secrets

- As this guide's assessment, the proxy is the natural place for a first authentication gate (basic auth per the proxy guides, or Cloudflare Access); the application still needs its own login for anything multi-user ([authentication.md](authentication.md)). The proxy is also where MFA attaches for human-facing services ([mfa.md](mfa.md)): Cloudflare Access policies can require a second factor, and an Authelia portal can handle authentication behind Caddy `forward_auth`, nginx `auth_request` or Traefik `forwardAuth`. Require MFA in the governing policy or portal; as this guide's assessment, basic auth alone is single-factor.
- As this guide's advice, pass secrets at runtime through environment files or Docker/Compose secrets. Docker's Compose documentation advises against using environment variables to pass sensitive information such as passwords into containers and recommends secrets instead, noting that environment variables are often available to all processes, that access to them can be hard to track, and that they can be printed in logs when debugging errors. The same page's `env_file` section also describes a separate environment file as a more organized and secure way to manage sensitive information, because the file need not sit in the project root. As this guide's assessment, environment files are the weaker of the two runtime methods named here. Compose mounts each secret as a file under `/run/secrets/`, named after the secret, supports secrets on Linux containers only, and grants access per service. Docker Swarm secrets are available only to swarm services, not to standalone containers; Docker documents them as encrypted in transit and at rest in the swarm, accessible only to services granted explicit access while their tasks run, and, in Linux containers, mounted decrypted in an in-memory filesystem, by default under `/run/secrets/`. Docker also documents that a container's environment is not set until the service configuration has an explicit entry for it, such as the `environment` or `env_file` attribute. Docker also documents that the `.env` file in the project directory, the default method for setting variables, defines variables for interpolation in the Compose file, which an `environment` entry such as `DEBUG=${DEBUG}` can then pass into the container. As this guide's reasoning about Compose configuration, defining a value in `.env` does not by itself put it in the container's environment. The cited examples pass values through an `environment` entry or load an environment file through an `env_file` entry; interpolation can also place values elsewhere in the Compose file, such as an image tag. Never bake secrets into the image. Never put secrets in Dockerfile `ENV` or `ARG`: Docker documents that both are exposed in the final image; `ENV` also persists in containers from the image, and build arguments may persist in image metadata, provenance attestations and image history. As this guide's assessment, baking a key into an image ships it to every registry the image touches. `docker image history` shows the image's history, including creation commands; as this guide's assessment, the cited reference does not establish that every argument value is shown. For build-time secrets, use a temporary secret mount for the build instruction and do not copy or print the secret into the image.
- As this guide's advice, keep `.env` in `.gitignore` and untrack it if already tracked (Git ignores matching untracked files, while already tracked files are unaffected), and run containers as a non-root user (`USER` in the Dockerfile); as this guide's assessment, this means a compromised app is not root in the container. As this guide's advice, non-root is the start, not the whole of workload hardening: dropping capabilities (`cap_drop`), `--security-opt no-new-privileges` (or Compose `security_opt`), a read-only root filesystem (Compose `read_only`), and never mounting the Docker socket are in [container-hardening.md](container-hardening.md). Docker documents these option names, that only trusted users should control the daemon, and that Unix permissions can limit access to its control socket; the linked guide's hardening consequences, including the mounted-socket path, remain this guide's assessment. Git v2.49.0 documents that `git rm --cached` removes paths only from the index and leaves working tree files alone. As this guide's advice, rotate any secret that was ever committed; as this guide's reasoning, untracking does not remove the file from earlier commits. The cited Git lines describe index and working tree behaviour and do not discuss earlier commits or secret rotation.
- Databases in containers still need their own TLS and authentication when anything outside the Compose network connects: see [postgresql.md](postgresql.md), [mysql.md](mysql.md), [mongodb.md](mongodb.md), and [redis.md](redis.md).

## 4. Verify

REASONED: publication, redirect, authentication and external isolation checks; no exposed/fixed run is recorded in this guide. Expectations follow the cited Docker networking sources and linked proxy guides; the authoring environment has no authorized deployment or external probe hosts. For the unauthenticated API probe, expect 401 from Caddy or nginx basic auth; Caddy `forward_auth` admits auth-service 2xx, but its rejection status is not established by the cited lines. Expect 401/403 from nginx `auth_request`; the cited Authelia nginx configuration converts its 401 to a 302 login redirect. Traefik `forwardAuth` passes through its auth service's non-2xx status, including a login redirect, with two configuration-dependent exceptions: with a sign-in URL configured (`AuthSigninURL` in the cited code), it answers the auth service's 401 with a 302 redirect to that URL, and with `maxResponseBodySize` set, it answers 401 when the auth response body exceeds that limit. Traefik `basicAuth` calls `RequireAuth`, whose response the cited lines do not show, so 401 is this guide's expectation rather than a status established by the cited middleware. For Cloudflare Access, this guide expects a 302 login redirect in the configuration described in [cloudflare.md](cloudflare.md); the cited Cloudflare lines do not establish that status. A 3xx passes only when its printed location is the gate's own login portal (for Cloudflare Access, your team's `*.cloudflareaccess.com`), never the application's own login. The command fails on any 2xx; any status other than the gate's expected rejection or a 3xx to its portal is not a pass; and an authorized request must succeed separately. The redirect and unauthenticated API curls take the app's host name on a guarded `set --` line that refuses example.com, example.net, example.org and their subdomains; this guide records stub runs of earlier forms of the block that exercised that guard, later in this paragraph, but no result of the classification. The gate suite's bash -n and ShellCheck 0.11.0 passes cover the block's previous form, which had no `docker` or `curl` guard. Stub runs with stub commands and no network, including `ss` passing, failing and missing, in a clean shell and under an inherited `readonly`, `declare -i` and `set -e`, covered its earlier form, which lowercased the host with `tr` before refusing reserved names. The current form refuses a reserved name under bash's `nocasematch` option instead of through `tr`, and its host part refuses with 2, saying the block needs bash, when `shopt` fails, as it does in dash. In curl-stub runs of the previous form on 2026-11-01 with no network, bash refused example.com, example.net, example.org and their subdomains in lower, upper and mixed case with 2 and no curl call, also with `tr` absent from PATH or failing and under an inherited `nocasematch`, `readonly`, `declare -i` or `set -e`. In those runs a host name outside the reserved names reached both curl requests. Under dash, stub runs of the previous form refused every host name with 2 and the bash message before either curl request, after its container and socket listings ran, and the block exited 2. The current form adds a `command -v docker` guard to the container listing and a `command -v curl` guard to the host part, each of which refuses only its own part, with status 2, when its tool is not installed; none of those stub runs was repeated on it, and those guards were not run. The gate suite's shell-block gate (`tools/check_shell_blocks.py`) parses the block with bash -n and lints it with ShellCheck, and the `Checks` workflow runs that gate with ShellCheck 0.11.0 on every non-draft pull request that changes this guide and in its weekly and manual full runs. The block exits with one status: 1 for a finding, 3 when a part fails or is inconclusive, 2 when its guard refuses the host name or `docker`, `ss` or `curl` is not installed and no other part found something or was inconclusive, and otherwise 0, leaving the lists, the redirect headers and any non-2xx `/api` answer for you to judge.

### Exposure checks

```bash
(                                       # the whole block in one subshell, so one exit status covers every part of it
  set +e                                # errexit off here, so a part that ends nonzero is folded into the status below instead of ending the block
  set -- 0                              # the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 2 (a part refused its input, or docker, ss or curl is not installed), which outranks 0
  if command -v docker >/dev/null; then # a missing docker is a refusal, ranked as above
    docker compose ps                   # project-scoped: only the proxy shows a published (0.0.0.0/[::] or a host IP) binding; review every container on the host, IPv6 included
    case "$?" in 0) ;; *) echo "docker compose ps failed; inconclusive"; set -- 3 ;; esac
  else
    echo "docker is not installed here; not listing containers"
    case "$1" in 0) set -- 2 ;; esac
  fi
  if command -v ss >/dev/null; then     # a missing ss is a refusal, ranked as above
    ss -tulnp                           # host sockets (TCP and UDP); socket visibility varies by Docker version and config, so a socket listing alone does not prove reachability
    case "$?" in 0) ;; *) echo "ss -tulnp failed; inconclusive"; set -- 3 ;; esac
  else
    echo "ss is not installed here; not listing sockets"
    case "$1" in 0) set -- 2 ;; esac
  fi
  (                                     # a subshell, so your own script arguments are untouched
    set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_APP_HOST'   # the public host name your TLS proxy serves the app on, no scheme, user name, port, path, query, fragment, percent sign or trailing dot: replace inside the quotes, keeping them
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
    command -v curl >/dev/null || { echo "curl is not installed here; not probing"; exit 2; }
    set -- "$1" 0                       # the 2nd value is this part's status so far, ranked as above
    set -- "$1" "$2" "$(if curl -q -g -sI --noproxy '*' -w '\n%{http_code} %{redirect_url}' "http://$1/"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "$1" "$2" "${3##*$'\n'}" "${3%$'\n'*}"         # curl's exit status, then the headers, the HTTP code and the redirect URL
    set -- "$1" "$2" "$3" "${4%$'\n'*}" "${4##*$'\n'}"    # curl's exit status, the headers, then the HTTP code and the redirect URL
    printf '%s' "$4"                    # expect a redirect to https:// with Caddy automatic HTTPS, or after configuring nginx or Traefik to redirect
    case "$3:$5" in
      0:3??" https://"*) ;;
      0:*) echo "HTTP ${5%% *} with redirect URL '${5#* }' is not a redirect to https://; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
      *) echo "curl exit $3: the redirect request failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
    esac
    set -- "$1" "$2" "$(if curl -q -g -sS --noproxy '*' -o /dev/null -w 'http=%{http_code} loc=%{redirect_url}\n' "https://$1/api"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "$1" "$2" "${3##*$'\n'}" "${3%$'\n'*}"         # curl's exit status, then its http= and loc= line
    set -- "$1" "$2" "$3" "$4" "${4%% *}"                 # curl's exit status, the line, then its http= field
    printf '%s' "$4"                    # unauthenticated: inspect the gate's rejection and portal location; then confirm an authorized request succeeds
    case "$3:$5" in
      0:http=2*) echo "FAIL: unauthenticated /api returned ${5#http=}"; set -- "$1" 1 ;;
      0:*) ;;
      *) echo "curl exit $3: the unauthenticated /api request failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
    esac
    exit "$2"
  )
  case "$?:$1" in 0:*) ;; 1:*) set -- 1 ;; 2:0) set -- 2 ;; 2:*|*:1) ;; *) set -- 3 ;; esac   # fold that part's status into the block's, ranked as above
  echo "block exit $1; the container and socket lists, the redirect headers, and a non-2xx /api status with its location are not classified, so judge them yourself"
  exit "$1"
)
```

REASONED: preceding block; publication and socket inventory, HTTPS redirect, unauthenticated API rejection and authorized API success follow the cited Docker networking sources and linked proxy guides, as do the external isolation probes this paragraph describes; no Docker runtime or external probe hosts are available, and no exposed/fixed result is recorded. Test from a second machine on a different network where possible; the UFW bypass means testing the firewall from the host itself proves nothing about published ports. The `curl` checks above exercise the proxy's redirect and auth, not the backend, so also probe each restricted host address and published port directly (for example port 3000) from an allowed and a disallowed source, IPv4 and IPv6 separately: a loopback-bound or firewalled backend must show unreachable while the proxy stays reachable.

REASONED: this firewalld reload check follows the Impact section of GHSA-x4rx-4gw3-53p4 and the pinned v28.3.3 rule-restoration source. It has not been demonstrated here because the authoring environment has no Docker runtime, firewalld or external test host. For a loopback-published HTTP backend using default NAT bridge filtering, confirm that the backend answers locally. From a second host with a route through the Docker host to the bridge subnet, run `curl -q -g --noproxy '*' --connect-timeout 3 --max-time 5 -v http://172.17.0.2:3000/`, replacing the address and port with the actual container address and container port. Repeat with a fresh connection after running `sudo firewall-cmd --reload` on the Docker host. Without another control masking the regression, an affected host changes from blocked to connectable; a fixed host remains blocked. Any successful TCP connection, including an HTTP 401 or 403 response, demonstrates reachability. A failed probe alone does not establish that the Engine is patched: confirm the route, target and backend health. Repeat for configured IPv6 addresses and the restricted host-address publications, and confirm that the TLS proxy remains reachable.

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- Docker build variables (`ENV` persists in containers; build arguments may persist in metadata, provenance and history), at 4e9a5751518ed8223a8dcde53693badddd72604f: https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/build/building/variables.md#L17-L52
- Docker build secrets (temporary mounts for build instructions), at 4e9a5751518ed8223a8dcde53693badddd72604f: https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/build/building/secrets.md#L13-L22
- Docker image history command (image history and creation-command output), at 4e9a5751518ed8223a8dcde53693badddd72604f: https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/data/cli/engine/docker_image_history.yaml#L1-L118
- Docker Compose secrets (environment-variable risks, file under `/run/secrets/`, Linux containers only, per-service access), at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/compose/how-tos/use-secrets.md#L16-L28
- Docker Compose container environment (explicit entry required; advice against environment variables for sensitive information), at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/compose/how-tos/environment-variables/set-environment-variables.md#L11-L15
- Docker Compose `env_file` attribute and separate environment files, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/compose/how-tos/environment-variables/set-environment-variables.md#L61-L71
- Docker Compose interpolation into the Compose file (image-tag example), at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/compose/how-tos/environment-variables/variable-interpolation.md#L13-L38
- Docker Compose `.env` file for interpolation in the project directory, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/compose/how-tos/environment-variables/variable-interpolation.md#L78-L80
- Docker Compose `.env` variable referenced in the `environment` attribute, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/compose/how-tos/environment-variables/variable-interpolation.md#L105-L117
- Docker Swarm secrets (swarm services only, encrypted in transit and at rest, explicit access), at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/swarm/secrets.md#L11-L34
- Docker Swarm secret mount in Linux containers (in-memory filesystem, default path under `/run/secrets/`), at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/swarm/secrets.md#L87-L92
- Git v2.49.0 ignore rules for untracked and tracked files (checked October 2026): https://github.com/git/git/blob/v2.49.0/Documentation/gitignore.adoc#L15-L18
- Git v2.49.0 `git rm --cached` (index removal leaves working tree files alone; checked October 2026): https://github.com/git/git/blob/v2.49.0/Documentation/git-rm.adoc#L67-L70
- Docker Dockerfile `USER` instruction, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/_vendor/github.com/moby/buildkit/frontend/dockerfile/docs/reference.md#L2448-L2463
- Docker Compose `cap_drop` option, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/reference/compose-file/services.md#L224-L233
- Docker Compose `read_only` option, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/reference/compose-file/services.md#L1892-L1894
- Docker Compose `security_opt` and `no-new-privileges` spellings, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/reference/compose-file/services.md#L2008-L2021
- Docker run `--security-opt no-new-privileges`, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/data/cli/engine/docker_container_run.yaml#L2495-L2502
- Docker daemon control-socket access and host filesystem control, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/security/_index.md#L84-L112
- Docker iptables and ip6tables daemon options, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/firewall-iptables.md#L8-L15
- Docker iptables DOCKER-USER and FORWARD chains, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/firewall-iptables.md#L17-L42
- Docker IPv6-to-IPv4 userland-proxy mapping, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/port-publishing.md#L60-L62
- Docker port publishing with an explicit host address, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/port-publishing.md#L33-L38
- Docker firewall rules and warning against modifying Docker-created rules, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/packet-filtering-firewalls.md#L11-L15
- Moby Docker service unit, at v28.3.3 (checked October 2026): https://github.com/moby/moby/blob/v28.3.3/contrib/init/systemd/docker.service#L1-L9
- systemd After= unit ordering, at v262 (checked October 2026): https://github.com/systemd/systemd/blob/v262/man/systemd.unit.xml#L826-L838
- Docker packet filtering and firewalls: https://docs.docker.com/engine/network/packet-filtering-firewalls/
- Docker with iptables, for the `DOCKER-USER` chain (processed before Docker's own rules; matches container addresses after DNAT): https://docs.docker.com/engine/network/firewall-iptables/
- Docker Engine 28.0 release notes, for the published-port and loopback-mapping hardening: https://docs.docker.com/engine/release-notes/28/
- Docker Engine 28.3.3 security fix: https://docs.docker.com/engine/release-notes/28/#2833 and affected-version advisory (OSV copy of the July 2025 Moby advisory): https://osv.dev/vulnerability/GHSA-x4rx-4gw3-53p4
- Moby 28.3.3 (pinned tag v28.3.3), `reapplyPerPortIptables` restores endpoint rules after firewalld reload: https://raw.githubusercontent.com/moby/moby/v28.3.3/libnetwork/drivers/bridge/port_mapping_linux.go
- Compose networking: https://docs.docker.com/compose/how-tos/networking/
- Docker port publishing (with no host address, "the Docker daemon publishes ports to all host addresses (0.0.0.0 and [::])"): https://docs.docker.com/engine/network/port-publishing/
- PostgreSQL 17 connection settings and default TCP port (checked October 2026): https://www.postgresql.org/docs/17/runtime-config-connection.html
- Caddy image fba2853501d36e8a72f946ac8cb7ff64d07e48f2 data/config paths, exposed ports and Caddyfile command (checked October 2026). Item sources (checked October 2026): https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/alpine/Dockerfile#L44-L45, https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/alpine/Dockerfile#L56-L59, https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/alpine/Dockerfile#L63
- Caddy v2.11.9 automatic certificate management and reverse_proxy syntax (checked December 2026): https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/autohttps.go#L62-L67, https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/reverseproxy/caddyfile.go#L60
- Caddy v2.11.9 authentication handler and 401 rejection (checked December 2026): https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/caddyauth/caddyauth.go#L89-L173
- Caddy v2.11.9 basic-auth missing-credential path (checked December 2026): https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/caddyauth/basicauth.go#L143-L164
- Caddy v2.11.9 forward_auth accepted-response handler (checked December 2026): https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/reverseproxy/forwardauth/caddyfile.go#L178-L198
- Caddy v2.11.9 automatic redirect setup (checked December 2026): https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/autohttps.go#L234-L240
- Caddy v2.11.9 HTTPS redirect route (checked December 2026): https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/autohttps.go#L544-L575
- nginx release-1.26.3 missing basic-auth credentials (checked October 2026): https://github.com/nginx/nginx/blob/release-1.26.3/src/http/modules/ngx_http_auth_basic_module.c#L122-L129
- nginx release-1.26.3 basic-auth 401 challenge (checked October 2026): https://github.com/nginx/nginx/blob/release-1.26.3/src/http/modules/ngx_http_auth_basic_module.c#L317-L348
- nginx release-1.26.3 auth_request status handling (checked October 2026): https://github.com/nginx/nginx/blob/release-1.26.3/src/http/modules/ngx_http_auth_request_module.c#L135-L182
- Traefik v3.7.17 basicAuth failure path (checked December 2026): https://github.com/traefik/traefik/blob/v3.7.17/pkg/middlewares/auth/basic_auth.go#L82-L119
- Traefik v3.7.17 forwardAuth keeps the auth service redirect (checked December 2026): https://github.com/traefik/traefik/blob/v3.7.17/pkg/middlewares/auth/forward.go#L108-L114
- Traefik v3.7.17 forwardAuth rejection status passthrough (checked December 2026): https://github.com/traefik/traefik/blob/v3.7.17/pkg/middlewares/auth/forward.go#L298-L327
- Traefik v3.7.17 forwardAuth 302 to a configured sign-in URL for an auth service 401 (checked December 2026): https://github.com/traefik/traefik/blob/v3.7.17/pkg/middlewares/auth/forward.go#L289-L296
- Traefik v3.7.17 forwardAuth 401 for an auth response body over a set maxResponseBodySize (checked December 2026): https://github.com/traefik/traefik/blob/v3.7.17/pkg/middlewares/auth/forward.go#L258-L266, https://github.com/traefik/traefik/blob/v3.7.17/pkg/middlewares/auth/forward.go#L426-L443
- Cloudflare Access MFA policy enforcement (checked October 2026): https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/docs/cloudflare-one/access-controls/policies/mfa-requirements.mdx#L17-L85
- Cloudflare Access self-hosted application protection (checked October 2026): https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/docs/cloudflare-one/access-controls/applications/http-apps/self-hosted-public-app.mdx#L40-L54
- Authelia v4.39.28 supported proxy integration (checked October 2026): https://github.com/authelia/authelia/blob/v4.39.28/docs/content/integration/proxies/support.md#L24-L32
- Authelia v4.39.28 nginx portal redirect (checked October 2026): https://github.com/authelia/authelia/blob/v4.39.28/docs/content/integration/proxies/nginx.md#L537-L541
- AWS security-group rules (rolling reference reused from `cloud-firewalls.md`; not rechecked here): https://docs.aws.amazon.com/vpc/latest/userguide/security-group-rules.html
- Google Cloud VPC firewall rules (rolling reference reused from `cloud-firewalls.md`; not rechecked here): https://docs.cloud.google.com/firewall/docs/using-firewalls
- Azure NSG rule properties (rolling reference reused from `cloud-firewalls.md`; not rechecked here): https://learn.microsoft.com/en-us/rest/api/virtualnetwork/network-security-groups/get?view=rest-virtualnetwork-2026-01-01
- cloudflared 2026.9.3 tunnel daemon without firewall openings (checked October 2026): https://github.com/cloudflare/cloudflared/blob/2026.9.3/README.md#L1-L5
- cloudflared 2026.9.3 Docker image (checked October 2026): https://github.com/cloudflare/cloudflared/blob/2026.9.3/README.md#L26-L33
- cloudflared 2026.9.3 container entry point (checked October 2026): https://github.com/cloudflare/cloudflared/blob/2026.9.3/Dockerfile#L40-L42
- Cloudflare Tunnel origin service URL example at c896795b8e8bab68d05ae78d64c9cbcda1fdb104 (checked October 2026): https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/partials/cloudflare-one/tunnel/origin-parameters.mdx#L31-L49
- Cloudflare Tunnel published application domain prerequisite at c896795b8e8bab68d05ae78d64c9cbcda1fdb104 (checked October 2026): https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/docs/cloudflare-one/networks/connectors/cloudflare-tunnel/get-started/create-remote-tunnel.mdx#L27-L37
- Docker Compose service-name lookup at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/compose/how-tos/networking.md#L13-L17
- Tailscale Serve private tailnet entry (rolling reference reused from `tailscale.md`; not rechecked here): https://tailscale.com/docs/reference/tailscale-cli/serve
- Tailscale Funnel public entry (rolling reference reused from `tailscale.md`; not rechecked here): https://tailscale.com/docs/features/tailscale-funnel
- OpenSSL documentation index (rolling reference reused from `self-signed.md`; not rechecked here): https://docs.openssl.org/


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- boundary: Docker Engine minimum boundary (28.0)
- moby-unit: Moby Docker service unit (v28.3.3)
- reload: Docker firewalld reload fix (28.3.3)
- docker-build: Docker build and image history documentation (4e9a5751518ed8223a8dcde53693badddd72604f)
- docker-secrets: Docker runtime secrets and environment documentation (4e9a5751518ed8223a8dcde53693badddd72604f)
- engine: Docker Engine networking (unknown)
- engine-pinned: Docker Engine networking documentation (4e9a5751518ed8223a8dcde53693badddd72604f)
- compose: Compose networking (unknown)
- docker-workload: Docker workload documentation (4e9a5751518ed8223a8dcde53693badddd72604f)
- reload-advisory: Docker firewalld reload advisory (unknown)
- compose-pinned: Docker Compose networking documentation (4e9a5751518ed8223a8dcde53693badddd72604f)
- systemd-unit: systemd unit ordering (v262)
- git-ignore: Git ignore rules (v2.49.0)
- postgresql: PostgreSQL (17)
- caddy-image: Caddy image (fba2853501d36e8a72f946ac8cb7ff64d07e48f2)
- caddy: Caddy (v2.11.9)
- nginx-auth: nginx authentication source (release-1.26.3)
- traefik-auth: Traefik authentication source (v3.7.17)
- cloudflare-access: Cloudflare Access documentation (c896795b8e8bab68d05ae78d64c9cbcda1fdb104)
- authelia-proxy: Authelia proxy integration (v4.39.28)
- aws-firewall: AWS security group rules (unknown)
- gcp-firewall: Google Cloud VPC firewall rules (unknown)
- azure-firewall: Azure network security group rules (unknown)
- cloudflared-image: cloudflared container image (2026.9.3)
- cloudflare-tunnel: Cloudflare Tunnel documentation (c896795b8e8bab68d05ae78d64c9cbcda1fdb104)
- tailscale-entry: Tailscale entry documentation (unknown)
- self-signed-entry: OpenSSL documentation (rolling) (unknown)

Claims (full source mapping in the JSON block below):

- publish (REASONED; engine): Omitting the host address publishes 3000:3000 on 0.0.0.0 and [::].
- host-firewall (REASONED; engine): Docker programs firewall rules directly; UFW or firewalld blocking a host port does not establish published-port isolation.
- private-network (REASONED; compose, postgresql): Omit app/database ports; Compose peers use service names. The example uses postgres:17 at db:5432.
- loopback (REASONED; engine, boundary, reload, reload-advisory): Publish local access as 127.0.0.1:3000:3000; check the running server version. Engine 28.0 is the minimum boundary, with 28.3.3 or later required where firewalld is used.
- old-loopback (REASONED; boundary): Before 28.0, same-L2 neighbours could reach loopback publications under the default bridge configuration.
- old-host-bind (REASONED; boundary): Before 28.0, remote hosts could reach published container ports despite the host-IP binding.
- old-unpublished (REASONED; boundary): Before 28.0, direct routing could reach unpublished container ports; 28.0 fixed the stated default-bridge exposures.
- upstream (REASONED; engine, aws-firewall, gcp-firewall, azure-firewall): Use an upstream security group or network ACL for routable publications and boot-time protection. AWS security groups, Google Cloud VPC firewall rules and Azure NSGs have rolling sources; network-ACL configuration and boot-time independence remain this guide's assessment.
- docker-user (REASONED; engine): On the iptables backend, DOCKER-USER precedes Docker accepts; the nftables backend has no such chain. Match NEW traffic from outside the allowed subnet.
- dnat (REASONED; engine): DOCKER-USER sees post-DNAT container destinations; conntrack original destination port and ORIGINAL direction scope a published service.
- ipv6 (REASONED; engine, engine-pinned): As this guide's reasoning, native IPv6 forwarding needs ip6tables; Docker documents IPv6-to-IPv4 userland-proxy mapping when no host IP is given, the bridge is IPv4-only and `--userland-proxy=true` (the default), and places DOCKER-USER in FORWARD. As this guide's reasoning, the proxy path terminates on host INPUT and bypasses DOCKER-USER.
- proxy-path (REASONED; engine, engine-pinned): Close the userland-proxy path with an explicit publish address, disabled userland proxy or IPv6 INPUT restrictions; test both address families and sources. Docker documents the explicit-address option and conditional userland-proxy mapping; the INPUT restriction and probes are this guide's reasoning and advice.
- persistence (REASONED; engine, engine-pinned, moby-unit, systemd-unit): As this guide's advice, persist only DOCKER-USER rules after Docker startup, avoiding blanket dynamic-chain saves. Moby identifies docker.service and systemd documents After= ordering; as this guide's assessment, rule non-persistence, the boot-time gap, what iptables-persistent captures and its potential to break container networking have no direct source here.
- tls (REASONED; compose, caddy-image, caddy): Example caddy:2 publishes 80:80 and 443:443, mounts Caddyfile read-only and persists data/config, proxying app:3000 with automatic certificates.
- alternate-entry (REASONED; compose, cloudflared-image, cloudflare-tunnel, compose-pinned, tailscale-entry, self-signed-entry): As this guide's advice, hosts with no inbound ports and a domain they can put on Cloudflare use a cloudflared container, while hosts with no domain at all use Tailscale or internal self-signed TLS. Cloudflare documents a tunnel daemon that needs no firewall openings, a container image, an HTTPS origin service URL and a domain prerequisite; Docker documents Compose service-name lookup. The http://app:3000 origin target on a shared Compose network is this guide's inference, not shown literally by the cited Cloudflare lines. The tunnel-token setup is not shown here; the Tailscale and OpenSSL references are rolling, and the self-signed fallback remains this guide's advice.
- auth (REASONED; compose, caddy, nginx-auth, traefik-auth, cloudflare-access, authelia-proxy): As this guide's assessment, proxy auth and human MFA supplement application login. Caddy and nginx basic auth reject missing credentials; nginx auth_request returns 401/403; Traefik basicAuth calls RequireAuth; forwardAuth passes through non-2xx except a sign-in URL's 302 for 401 or a response limit's 401. Cloudflare Access can require MFA; Authelia can sit behind the proxy. Require MFA in the governing policy or portal; as this guide's assessment, basic auth alone is single-factor. These lines do not establish Caddy forward_auth rejection, exact Traefik basicAuth or anonymous Cloudflare Access statuses.
- secrets (REASONED; compose, docker-build, docker-secrets, git-ignore): Use runtime env files (guide advice; weaker: guide assessment), Compose secrets (Linux only) or Swarm secrets (swarm services only). Guide advice: keep .env in .gitignore (untracked files only); untrack if tracked. No Dockerfile ENV/ARG secrets; use temporary build secret mounts. Guide assessment: never bake/copy/print secrets into images; history source does not establish that every argument value is shown.
- env-git (REASONED; git-ignore): As this guide's advice, keep `.env` in `.gitignore` and untrack it if already tracked; Git ignores matching untracked files but not tracked files, and `git rm --cached` removes paths only from the index, leaving working tree files alone. As this guide's advice, rotate any secret ever committed; as this guide's reasoning, untracking does not remove it from earlier commits.
- workload (REASONED; compose, docker-workload): Guide advice: use non-root Dockerfile USER, drop capabilities, use no-new-privileges and a read-only root filesystem, never mount Docker's socket. Docker documents option names, that only trusted users should control the daemon and that Unix permissions can limit socket access; guide assessments: with non-root USER a compromised app is not container root; linked guide's hardening effects, mounted-socket path included.
- database (REASONED; compose): Database TLS and authentication remain necessary for connections from outside the Compose network; database vendor sources are in linked guides.
- verify-publish (REASONED; compose, engine): Compose ps is project-scoped; inventory every host container and TCP/UDP socket, including IPv6. Socket visibility alone does not prove reachability.
- verify-redirect (REASONED; compose, caddy): Verify that HTTP redirects to HTTPS: Caddy v2.11.9 configures an automatic HTTPS redirect; as this guide's configuration-dependent expectation, nginx and Traefik require a configured redirect. This is an expectation, not an observed deployment result.
- verify-auth (REASONED; compose, caddy, nginx-auth, traefik-auth, authelia-proxy, cloudflare-access): Verify unauthenticated HTTPS /api rejection with printed status and redirect location; the probe fails on any 2xx. A 3xx passes only for the gate's own login portal, never the app's login; verify authorized success separately. Caddy basic auth and nginx auth_basic expect 401; Caddy forward_auth admits auth-service 2xx; the cited lines do not establish its rejection status. nginx auth_request returns 401/403; the cited Authelia nginx config turns 401 into a portal 302. Traefik forwardAuth passes through a rejecting auth service's status, including a login redirect, except a sign-in URL's 302 for 401 or a response limit's 401; Traefik basicAuth's 401 is this guide's expectation because the cited code calls RequireAuth, whose response these lines do not show. Cloudflare Access's anonymous 302 login redirect is this guide's assessment per cloudflare.md, not established by the cited Cloudflare lines.
- verify-isolation (REASONED; engine): Guide advice: probe each restricted host address and publication from allowed/disallowed sources in both families; backend isolation must coexist with proxy reachability.
- firewalld-reload (REASONED; reload, reload-advisory): Engine 28.2.x and 28.3.0 through 28.3.2 fail to restore container-address filtering after firewalld reload; 28.3.3 fixes CVE-2025-54388 (GHSA-x4rx-4gw3-53p4).
- firewalld-scope (REASONED; reload, reload-advisory): The regression affects Linux Engine in the host network namespace with firewalld: routed remote hosts can reach published container ports, including loopback publications; unpublished ports stay filtered. Rootless Mode and Docker Desktop are unaffected.
- verify-firewalld-reload (REASONED; reload, reload-advisory): Confirm local backend health, then curl the container address from a second host with a bridge-subnet route before and after sudo firewall-cmd --reload. Without masking controls, affected hosts change from blocked to connectable; fixed hosts stay blocked. Any TCP connection, including HTTP 401/403, shows reachability; failure alone does not prove patching. Check route, target, IPv6, restricted host publications and continued proxy reachability.

````json
{
  "schema": 1,
  "checked": "2026-12-01",
  "documentation_checked": "2026-09",
  "body_sha256": "4bef5c73f7f3dae6cf110ec9493b2450581e02e1d5a4dd2b6700e0a802fee8bc",
  "components": {
    "boundary": {
      "name": "Docker Engine minimum boundary",
      "basis": "28.0",
      "sources": {
        "s50eb099eac95": "https://docs.docker.com/engine/release-notes/28/"
      }
    },
    "moby-unit": {
      "name": "Moby Docker service unit",
      "basis": "v28.3.3",
      "sources": {
        "s6aa0d2fb34cf": "https://github.com/moby/moby/blob/v28.3.3/contrib/init/systemd/docker.service#L1-L9"
      }
    },
    "reload": {
      "name": "Docker firewalld reload fix",
      "basis": "28.3.3",
      "sources": {
        "s567a65842b29": "https://docs.docker.com/engine/release-notes/28/#2833",
        "seaf4197aafaa": "https://raw.githubusercontent.com/moby/moby/v28.3.3/libnetwork/drivers/bridge/port_mapping_linux.go"
      }
    },
    "docker-build": {
      "name": "Docker build and image history documentation",
      "basis": "4e9a5751518ed8223a8dcde53693badddd72604f",
      "sources": {
        "sd8afa286c173": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/build/building/variables.md#L17-L52",
        "s07e00829f121": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/build/building/secrets.md#L13-L22",
        "s6283b172a5c6": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/data/cli/engine/docker_image_history.yaml#L1-L118"
      }
    },
    "docker-secrets": {
      "name": "Docker runtime secrets and environment documentation",
      "basis": "4e9a5751518ed8223a8dcde53693badddd72604f",
      "sources": {
        "s81d857265c7c": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/compose/how-tos/use-secrets.md#L16-L28",
        "sd9dc0a9c4c0d": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/compose/how-tos/environment-variables/set-environment-variables.md#L11-L15",
        "sb9dd4c26439c": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/compose/how-tos/environment-variables/set-environment-variables.md#L61-L71",
        "sb412f7379ceb": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/compose/how-tos/environment-variables/variable-interpolation.md#L13-L38",
        "s65e97e494341": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/compose/how-tos/environment-variables/variable-interpolation.md#L78-L80",
        "s04a382307f48": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/compose/how-tos/environment-variables/variable-interpolation.md#L105-L117",
        "s05ba8904bab4": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/swarm/secrets.md#L11-L34",
        "s9c3b613c7e5a": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/swarm/secrets.md#L87-L92"
      }
    },
    "engine": {
      "name": "Docker Engine networking",
      "basis": "unknown",
      "sources": {
        "s351180c6678f": "https://docs.docker.com/engine/network/packet-filtering-firewalls/",
        "s2fecb6db5480": "https://docs.docker.com/engine/network/firewall-iptables/",
        "s1e53417c513d": "https://docs.docker.com/engine/network/port-publishing/"
      }
    },
    "engine-pinned": {
      "name": "Docker Engine networking documentation",
      "basis": "4e9a5751518ed8223a8dcde53693badddd72604f",
      "sources": {
        "sd22373a822c3": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/firewall-iptables.md#L8-L15",
        "s024cfadb4bb8": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/firewall-iptables.md#L17-L42",
        "s1c82ff316a7e": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/port-publishing.md#L60-L62",
        "sb3dacfbaf7e1": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/port-publishing.md#L33-L38",
        "sc244607b20e4": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/packet-filtering-firewalls.md#L11-L15"
      }
    },
    "compose": {
      "name": "Compose networking",
      "basis": "unknown",
      "sources": {
        "sae565a19136c": "https://docs.docker.com/compose/how-tos/networking/"
      }
    },
    "docker-workload": {
      "name": "Docker workload documentation",
      "basis": "4e9a5751518ed8223a8dcde53693badddd72604f",
      "sources": {
        "s2fa3b3cd70e6": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/_vendor/github.com/moby/buildkit/frontend/dockerfile/docs/reference.md#L2448-L2463",
        "s8000f273883e": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/reference/compose-file/services.md#L224-L233",
        "sb94d21792cd4": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/reference/compose-file/services.md#L1892-L1894",
        "s28ce092b2589": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/reference/compose-file/services.md#L2008-L2021",
        "s738280652c95": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/data/cli/engine/docker_container_run.yaml#L2495-L2502",
        "secebea1a69ab": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/security/_index.md#L84-L112"
      }
    },
    "reload-advisory": {
      "name": "Docker firewalld reload advisory",
      "basis": "unknown",
      "sources": {
        "s424f3c4f8285": "https://osv.dev/vulnerability/GHSA-x4rx-4gw3-53p4"
      }
    },
    "compose-pinned": {
      "name": "Docker Compose networking documentation",
      "basis": "4e9a5751518ed8223a8dcde53693badddd72604f",
      "sources": {
        "seb7ab83ee20e": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/compose/how-tos/networking.md#L13-L17"
      }
    },
    "systemd-unit": {
      "name": "systemd unit ordering",
      "basis": "v262",
      "sources": {
        "s71dce3a476cd": "https://github.com/systemd/systemd/blob/v262/man/systemd.unit.xml#L826-L838"
      }
    },
    "git-ignore": {
      "name": "Git ignore rules",
      "basis": "v2.49.0",
      "sources": {
        "s5f377f0fdbd8": "https://github.com/git/git/blob/v2.49.0/Documentation/gitignore.adoc#L15-L18",
        "sa05912acacd1": "https://github.com/git/git/blob/v2.49.0/Documentation/git-rm.adoc#L67-L70"
      }
    },
    "postgresql": {
      "name": "PostgreSQL",
      "basis": "17",
      "sources": {
        "s44c2e898e585": "https://www.postgresql.org/docs/17/runtime-config-connection.html"
      }
    },
    "caddy-image": {
      "name": "Caddy image",
      "basis": "fba2853501d36e8a72f946ac8cb7ff64d07e48f2",
      "sources": {
        "sbbb7746f7545": "https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/alpine/Dockerfile#L44-L45",
        "sb126b380b9cf": "https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/alpine/Dockerfile#L56-L59",
        "seea3a2adc92a": "https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/alpine/Dockerfile#L63"
      }
    },
    "caddy": {
      "name": "Caddy",
      "basis": "v2.11.9",
      "sources": {
        "s6a658f442c21": "https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/autohttps.go#L62-L67",
        "s0759ec63fe38": "https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/reverseproxy/caddyfile.go#L60",
        "s304f78c9dab1": "https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/caddyauth/caddyauth.go#L89-L173",
        "s2b45e0b3bdd6": "https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/caddyauth/basicauth.go#L143-L164",
        "se17ed4755fe4": "https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/reverseproxy/forwardauth/caddyfile.go#L178-L198",
        "sc85f9bf48f33": "https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/autohttps.go#L234-L240",
        "s1fdd4c0b5054": "https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/autohttps.go#L544-L575"
      }
    },
    "nginx-auth": {
      "name": "nginx authentication source",
      "basis": "release-1.26.3",
      "sources": {
        "s44cecab17a23": "https://github.com/nginx/nginx/blob/release-1.26.3/src/http/modules/ngx_http_auth_basic_module.c#L122-L129",
        "s91b029555086": "https://github.com/nginx/nginx/blob/release-1.26.3/src/http/modules/ngx_http_auth_basic_module.c#L317-L348",
        "s3df6e64cd6a3": "https://github.com/nginx/nginx/blob/release-1.26.3/src/http/modules/ngx_http_auth_request_module.c#L135-L182"
      }
    },
    "traefik-auth": {
      "name": "Traefik authentication source",
      "basis": "v3.7.17",
      "sources": {
        "s47f86b3ccaea": "https://github.com/traefik/traefik/blob/v3.7.17/pkg/middlewares/auth/basic_auth.go#L82-L119",
        "sa53c96ea93cd": "https://github.com/traefik/traefik/blob/v3.7.17/pkg/middlewares/auth/forward.go#L108-L114",
        "s83036707d384": "https://github.com/traefik/traefik/blob/v3.7.17/pkg/middlewares/auth/forward.go#L298-L327",
        "s7890faa72136": "https://github.com/traefik/traefik/blob/v3.7.17/pkg/middlewares/auth/forward.go#L289-L296",
        "s7220cc64c07b": "https://github.com/traefik/traefik/blob/v3.7.17/pkg/middlewares/auth/forward.go#L258-L266",
        "s8ce0d4bbe3aa": "https://github.com/traefik/traefik/blob/v3.7.17/pkg/middlewares/auth/forward.go#L426-L443"
      }
    },
    "cloudflare-access": {
      "name": "Cloudflare Access documentation",
      "basis": "c896795b8e8bab68d05ae78d64c9cbcda1fdb104",
      "sources": {
        "s6f6104362214": "https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/docs/cloudflare-one/access-controls/policies/mfa-requirements.mdx#L17-L85",
        "s7cafe1b17afd": "https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/docs/cloudflare-one/access-controls/applications/http-apps/self-hosted-public-app.mdx#L40-L54"
      }
    },
    "authelia-proxy": {
      "name": "Authelia proxy integration",
      "basis": "v4.39.28",
      "sources": {
        "s5ca02c783843": "https://github.com/authelia/authelia/blob/v4.39.28/docs/content/integration/proxies/support.md#L24-L32",
        "s31a83fce2b6e": "https://github.com/authelia/authelia/blob/v4.39.28/docs/content/integration/proxies/nginx.md#L537-L541"
      }
    },
    "aws-firewall": {
      "name": "AWS security group rules",
      "basis": "unknown",
      "sources": {
        "s5594f61a25d6": "https://docs.aws.amazon.com/vpc/latest/userguide/security-group-rules.html"
      }
    },
    "gcp-firewall": {
      "name": "Google Cloud VPC firewall rules",
      "basis": "unknown",
      "sources": {
        "s1c06c98a99c9": "https://docs.cloud.google.com/firewall/docs/using-firewalls"
      }
    },
    "azure-firewall": {
      "name": "Azure network security group rules",
      "basis": "unknown",
      "sources": {
        "s3d55deda04f8": "https://learn.microsoft.com/en-us/rest/api/virtualnetwork/network-security-groups/get?view=rest-virtualnetwork-2026-01-01"
      }
    },
    "cloudflared-image": {
      "name": "cloudflared container image",
      "basis": "2026.9.3",
      "sources": {
        "se79f4a693e7a": "https://github.com/cloudflare/cloudflared/blob/2026.9.3/README.md#L1-L5",
        "s8b0cac0c9e3c": "https://github.com/cloudflare/cloudflared/blob/2026.9.3/README.md#L26-L33",
        "s5c722efb03b3": "https://github.com/cloudflare/cloudflared/blob/2026.9.3/Dockerfile#L40-L42"
      }
    },
    "cloudflare-tunnel": {
      "name": "Cloudflare Tunnel documentation",
      "basis": "c896795b8e8bab68d05ae78d64c9cbcda1fdb104",
      "sources": {
        "s253af0f0386c": "https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/partials/cloudflare-one/tunnel/origin-parameters.mdx#L31-L49",
        "sbd8e87e6c172": "https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/docs/cloudflare-one/networks/connectors/cloudflare-tunnel/get-started/create-remote-tunnel.mdx#L27-L37"
      }
    },
    "tailscale-entry": {
      "name": "Tailscale entry documentation",
      "basis": "unknown",
      "sources": {
        "s5b9a9b15ae80": "https://tailscale.com/docs/reference/tailscale-cli/serve",
        "s43c0c1d7112d": "https://tailscale.com/docs/features/tailscale-funnel"
      }
    },
    "self-signed-entry": {
      "name": "OpenSSL documentation (rolling)",
      "basis": "unknown",
      "sources": {
        "s211b1e6e4aa4": "https://docs.openssl.org/"
      }
    }
  },
  "claims": {
    "publish": {"text": "Omitting the host address publishes 3000:3000 on 0.0.0.0 and [::].", "components": ["engine"], "sources": ["engine:s1e53417c513d"], "status": "REASONED"},
    "host-firewall": {"text": "Docker programs firewall rules directly; UFW or firewalld blocking a host port does not establish published-port isolation.", "components": ["engine"], "sources": ["engine:s351180c6678f"], "status": "REASONED"},
    "private-network": {"text": "Omit app/database ports; Compose peers use service names. The example uses postgres:17 at db:5432.", "components": ["compose", "postgresql"], "sources": ["compose:sae565a19136c", "postgresql:s44c2e898e585"], "status": "REASONED"},
    "loopback": {"text": "Publish local access as 127.0.0.1:3000:3000; check the running server version. Engine 28.0 is the minimum boundary, with 28.3.3 or later required where firewalld is used.", "components": ["engine", "boundary", "reload", "reload-advisory"], "sources": ["engine:s1e53417c513d", "boundary:s50eb099eac95", "reload:s567a65842b29", "reload-advisory:s424f3c4f8285"], "status": "REASONED"},
    "old-loopback": {"text": "Before 28.0, same-L2 neighbours could reach loopback publications under the default bridge configuration.", "components": ["boundary"], "sources": ["boundary:s50eb099eac95"], "status": "REASONED"},
    "old-host-bind": {"text": "Before 28.0, remote hosts could reach published container ports despite the host-IP binding.", "components": ["boundary"], "sources": ["boundary:s50eb099eac95"], "status": "REASONED"},
    "old-unpublished": {"text": "Before 28.0, direct routing could reach unpublished container ports; 28.0 fixed the stated default-bridge exposures.", "components": ["boundary"], "sources": ["boundary:s50eb099eac95"], "status": "REASONED"},
    "upstream": {"text": "Use an upstream security group or network ACL for routable publications and boot-time protection. AWS security groups, Google Cloud VPC firewall rules and Azure NSGs have rolling sources; network-ACL configuration and boot-time independence remain this guide's assessment.", "components": ["engine", "aws-firewall", "gcp-firewall", "azure-firewall"], "sources": ["engine:s351180c6678f", "aws-firewall:s5594f61a25d6", "gcp-firewall:s1c06c98a99c9", "azure-firewall:s3d55deda04f8"], "status": "REASONED"},
    "docker-user": {"text": "On the iptables backend, DOCKER-USER precedes Docker accepts; the nftables backend has no such chain. Match NEW traffic from outside the allowed subnet.", "components": ["engine"], "sources": ["engine:s351180c6678f", "engine:s2fecb6db5480"], "status": "REASONED"},
    "dnat": {"text": "DOCKER-USER sees post-DNAT container destinations; conntrack original destination port and ORIGINAL direction scope a published service.", "components": ["engine"], "sources": ["engine:s2fecb6db5480"], "status": "REASONED"},
    "ipv6": {"text": "As this guide's reasoning, native IPv6 forwarding needs ip6tables; Docker documents IPv6-to-IPv4 userland-proxy mapping when no host IP is given, the bridge is IPv4-only and `--userland-proxy=true` (the default), and places DOCKER-USER in FORWARD. As this guide's reasoning, the proxy path terminates on host INPUT and bypasses DOCKER-USER.", "components": ["engine", "engine-pinned"], "sources": ["engine:s2fecb6db5480", "engine:s1e53417c513d", "engine-pinned:sd22373a822c3", "engine-pinned:s024cfadb4bb8", "engine-pinned:s1c82ff316a7e"], "status": "REASONED"},
    "proxy-path": {"text": "Close the userland-proxy path with an explicit publish address, disabled userland proxy or IPv6 INPUT restrictions; test both address families and sources. Docker documents the explicit-address option and conditional userland-proxy mapping; the INPUT restriction and probes are this guide's reasoning and advice.", "components": ["engine", "engine-pinned"], "sources": ["engine:s1e53417c513d", "engine:s2fecb6db5480", "engine-pinned:sb3dacfbaf7e1", "engine-pinned:s1c82ff316a7e", "engine-pinned:s024cfadb4bb8"], "status": "REASONED"},
    "persistence": {"text": "As this guide's advice, persist only DOCKER-USER rules after Docker startup, avoiding blanket dynamic-chain saves. Moby identifies docker.service and systemd documents After= ordering; as this guide's assessment, rule non-persistence, the boot-time gap, what iptables-persistent captures and its potential to break container networking have no direct source here.", "components": ["engine", "engine-pinned", "moby-unit", "systemd-unit"], "sources": ["engine:s351180c6678f", "engine:s2fecb6db5480", "engine-pinned:sc244607b20e4", "engine-pinned:s024cfadb4bb8", "moby-unit:s6aa0d2fb34cf", "systemd-unit:s71dce3a476cd"], "status": "REASONED"},
    "tls": {"text": "Example caddy:2 publishes 80:80 and 443:443, mounts Caddyfile read-only and persists data/config, proxying app:3000 with automatic certificates.", "components": ["compose", "caddy-image", "caddy"], "sources": ["compose:sae565a19136c", "caddy-image:sbbb7746f7545", "caddy-image:sb126b380b9cf", "caddy-image:seea3a2adc92a", "caddy:s6a658f442c21", "caddy:s0759ec63fe38"], "status": "REASONED"},
    "alternate-entry": {"text": "As this guide's advice, hosts with no inbound ports and a domain they can put on Cloudflare use a cloudflared container, while hosts with no domain at all use Tailscale or internal self-signed TLS. Cloudflare documents a tunnel daemon that needs no firewall openings, a container image, an HTTPS origin service URL and a domain prerequisite; Docker documents Compose service-name lookup. The http://app:3000 origin target on a shared Compose network is this guide's inference, not shown literally by the cited Cloudflare lines. The tunnel-token setup is not shown here; the Tailscale and OpenSSL references are rolling, and the self-signed fallback remains this guide's advice.", "components": ["compose", "cloudflared-image", "cloudflare-tunnel", "compose-pinned", "tailscale-entry", "self-signed-entry"], "sources": ["compose:sae565a19136c", "cloudflared-image:se79f4a693e7a", "cloudflared-image:s8b0cac0c9e3c", "cloudflared-image:s5c722efb03b3", "cloudflare-tunnel:s253af0f0386c", "cloudflare-tunnel:sbd8e87e6c172", "compose-pinned:seb7ab83ee20e", "tailscale-entry:s5b9a9b15ae80", "tailscale-entry:s43c0c1d7112d", "self-signed-entry:s211b1e6e4aa4"], "status": "REASONED"},
    "auth": {"text": "As this guide's assessment, proxy auth and human MFA supplement application login. Caddy and nginx basic auth reject missing credentials; nginx auth_request returns 401/403; Traefik basicAuth calls RequireAuth; forwardAuth passes through non-2xx except a sign-in URL's 302 for 401 or a response limit's 401. Cloudflare Access can require MFA; Authelia can sit behind the proxy. Require MFA in the governing policy or portal; as this guide's assessment, basic auth alone is single-factor. These lines do not establish Caddy forward_auth rejection, exact Traefik basicAuth or anonymous Cloudflare Access statuses.", "components": ["compose", "caddy", "nginx-auth", "traefik-auth", "cloudflare-access", "authelia-proxy"], "sources": ["compose:sae565a19136c", "caddy:s304f78c9dab1", "caddy:s2b45e0b3bdd6", "caddy:se17ed4755fe4", "nginx-auth:s44cecab17a23", "nginx-auth:s91b029555086", "nginx-auth:s3df6e64cd6a3", "traefik-auth:s47f86b3ccaea", "traefik-auth:sa53c96ea93cd", "traefik-auth:s83036707d384", "traefik-auth:s7890faa72136", "traefik-auth:s7220cc64c07b", "traefik-auth:s8ce0d4bbe3aa", "cloudflare-access:s6f6104362214", "cloudflare-access:s7cafe1b17afd", "authelia-proxy:s5ca02c783843"], "status": "REASONED"},
    "secrets": {"text": "Use runtime env files (guide advice; weaker: guide assessment), Compose secrets (Linux only) or Swarm secrets (swarm services only). Guide advice: keep .env in .gitignore (untracked files only); untrack if tracked. No Dockerfile ENV/ARG secrets; use temporary build secret mounts. Guide assessment: never bake/copy/print secrets into images; history source does not establish that every argument value is shown.", "components": ["compose", "docker-build", "docker-secrets", "git-ignore"], "sources": ["compose:sae565a19136c", "docker-build:sd8afa286c173", "docker-build:s07e00829f121", "docker-build:s6283b172a5c6", "docker-secrets:s81d857265c7c", "docker-secrets:sd9dc0a9c4c0d", "docker-secrets:sb9dd4c26439c", "docker-secrets:sb412f7379ceb", "docker-secrets:s65e97e494341", "docker-secrets:s04a382307f48", "docker-secrets:s05ba8904bab4", "docker-secrets:s9c3b613c7e5a", "git-ignore:s5f377f0fdbd8"], "status": "REASONED"},
    "env-git": {"text": "As this guide's advice, keep `.env` in `.gitignore` and untrack it if already tracked; Git ignores matching untracked files but not tracked files, and `git rm --cached` removes paths only from the index, leaving working tree files alone. As this guide's advice, rotate any secret ever committed; as this guide's reasoning, untracking does not remove it from earlier commits.", "components": ["git-ignore"], "sources": ["git-ignore:s5f377f0fdbd8", "git-ignore:sa05912acacd1"], "status": "REASONED"},
    "workload": {"text": "Guide advice: use non-root Dockerfile USER, drop capabilities, use no-new-privileges and a read-only root filesystem, never mount Docker's socket. Docker documents option names, that only trusted users should control the daemon and that Unix permissions can limit socket access; guide assessments: with non-root USER a compromised app is not container root; linked guide's hardening effects, mounted-socket path included.", "components": ["compose", "docker-workload"], "sources": ["compose:sae565a19136c", "docker-workload:s2fa3b3cd70e6", "docker-workload:s8000f273883e", "docker-workload:sb94d21792cd4", "docker-workload:s28ce092b2589", "docker-workload:s738280652c95", "docker-workload:secebea1a69ab"], "status": "REASONED"},
    "database": {"text": "Database TLS and authentication remain necessary for connections from outside the Compose network; database vendor sources are in linked guides.", "components": ["compose"], "sources": ["compose:sae565a19136c"], "status": "REASONED"},
    "verify-publish": {"text": "Compose ps is project-scoped; inventory every host container and TCP/UDP socket, including IPv6. Socket visibility alone does not prove reachability.", "components": ["compose", "engine"], "sources": ["compose:sae565a19136c", "engine:s1e53417c513d"], "status": "REASONED", "verify": [1]},
    "verify-redirect": {"text": "Verify that HTTP redirects to HTTPS: Caddy v2.11.9 configures an automatic HTTPS redirect; as this guide's configuration-dependent expectation, nginx and Traefik require a configured redirect. This is an expectation, not an observed deployment result.", "components": ["compose", "caddy"], "sources": ["compose:sae565a19136c", "caddy:sc85f9bf48f33", "caddy:s1fdd4c0b5054"], "status": "REASONED", "verify": [1]},
    "verify-auth": {"text": "Verify unauthenticated HTTPS /api rejection with printed status and redirect location; the probe fails on any 2xx. A 3xx passes only for the gate's own login portal, never the app's login; verify authorized success separately. Caddy basic auth and nginx auth_basic expect 401; Caddy forward_auth admits auth-service 2xx; the cited lines do not establish its rejection status. nginx auth_request returns 401/403; the cited Authelia nginx config turns 401 into a portal 302. Traefik forwardAuth passes through a rejecting auth service's status, including a login redirect, except a sign-in URL's 302 for 401 or a response limit's 401; Traefik basicAuth's 401 is this guide's expectation because the cited code calls RequireAuth, whose response these lines do not show. Cloudflare Access's anonymous 302 login redirect is this guide's assessment per cloudflare.md, not established by the cited Cloudflare lines.", "components": ["compose", "caddy", "nginx-auth", "traefik-auth", "authelia-proxy", "cloudflare-access"], "sources": ["compose:sae565a19136c", "caddy:s304f78c9dab1", "caddy:s2b45e0b3bdd6", "caddy:se17ed4755fe4", "nginx-auth:s44cecab17a23", "nginx-auth:s91b029555086", "nginx-auth:s3df6e64cd6a3", "traefik-auth:s47f86b3ccaea", "traefik-auth:sa53c96ea93cd", "traefik-auth:s83036707d384", "traefik-auth:s7890faa72136", "traefik-auth:s7220cc64c07b", "traefik-auth:s8ce0d4bbe3aa", "authelia-proxy:s31a83fce2b6e", "cloudflare-access:s7cafe1b17afd"], "status": "REASONED", "verify": [1]},
    "verify-isolation": {"text": "Guide advice: probe each restricted host address and publication from allowed/disallowed sources in both families; backend isolation must coexist with proxy reachability.", "components": ["engine"], "sources": ["engine:s351180c6678f", "engine:s2fecb6db5480", "engine:s1e53417c513d"], "status": "REASONED", "verify": [1]},
    "firewalld-reload": {"text": "Engine 28.2.x and 28.3.0 through 28.3.2 fail to restore container-address filtering after firewalld reload; 28.3.3 fixes CVE-2025-54388 (GHSA-x4rx-4gw3-53p4).", "components": ["reload", "reload-advisory"], "sources": ["reload:s567a65842b29", "reload-advisory:s424f3c4f8285", "reload:seaf4197aafaa"], "status": "REASONED"},
    "firewalld-scope": {"text": "The regression affects Linux Engine in the host network namespace with firewalld: routed remote hosts can reach published container ports, including loopback publications; unpublished ports stay filtered. Rootless Mode and Docker Desktop are unaffected.", "components": ["reload", "reload-advisory"], "sources": ["reload:s567a65842b29", "reload-advisory:s424f3c4f8285"], "status": "REASONED"},
    "verify-firewalld-reload": {"text": "Confirm local backend health, then curl the container address from a second host with a bridge-subnet route before and after sudo firewall-cmd --reload. Without masking controls, affected hosts change from blocked to connectable; fixed hosts stay blocked. Any TCP connection, including HTTP 401/403, shows reachability; failure alone does not prove patching. Check route, target, IPv6, restricted host publications and continued proxy reachability.", "components": ["reload", "reload-advisory"], "sources": ["reload-advisory:s424f3c4f8285", "reload:seaf4197aafaa"], "status": "REASONED"}
  }
}
````
<!-- version-basis:end -->
