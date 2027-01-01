# GitOps controllers: Argo CD and Flux

Argo CD and Flux are GitOps tools: they watch a Git repository and keep a Kubernetes cluster matching it, using whatever permissions they are granted. This guide helps your AI assistant configure each securely, including guarded admin access, reviewed changes to the repositories they deploy, narrow credentials, and restricted egress.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/gitops-controllers.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against Redis source 8.10.1 and 8.2.3, go-grpc-middleware source v2.3.4 and v2.3.3, grpc-go v1.84.0 source v1.84.0, Flux OIDC introduction v2.9, Dex source v2.46.1 and v2.45.1, curl curl-8_14_1, and go-grpc-middleware providers/prometheus source v1.1.0; 8 further sources are pinned to a commit and 4 carry no recorded version. Metadata reviewed 2026-12-26; documentation checked September 2026. The guide records 85 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

Argo CD and Flux reconcile a git repository into a Kubernetes cluster, so both hold
cluster-admin-equivalent power: whoever can drive the controller, or change what it reconciles, can
deploy anything it can reach, across the clusters it is registered against and to the extent the controller's Kubernetes RBAC, its registered-cluster credentials, and project restrictions allow. Three exposures follow
from that and apply to both. The blast radius is the cluster (or clusters), so administrative access
deserves the same care as the Kubernetes API itself ([kubernetes.md](kubernetes.md)). Git is an
authorization boundary: whoever can merge to a reconciled repository, or redirect a source, exercises
the controller's permissions, so platform repositories need reviewed changes and separation from
tenant repositories. And the credentials the controllers hold (git deploy keys, cluster Secrets)
should be read-only and narrowly scoped where the work allows. Handle every credential class per
[secrets.md](secrets.md): bootstrap tokens, git and registry credentials (Flux `OCIRepository`/`HelmRepository`
`.spec.secretRef`), cluster credentials, webhook secrets, and decryption keys. Never commit plaintext
credentials or base64-only Secret manifests; encrypted SOPS files and SealedSecret resources may be
committed, but Sealed Secrets is a separate controller and SOPS/age decryption keys (Flux references them
from the Kustomization) must be protected and never committed. For Argo CD, prefer destination-cluster
secret operators, because config-management plugins can surface decrypted values through Redis and the
repo-server. The tools differ in one way that shapes
the rest: Argo CD runs a network-facing API and UI with its own accounts, while Flux has no standalone
management UI or user-login API of its own, and is driven through Kubernetes custom resources under the
API server's authentication and RBAC. Flux's controllers still expose in-cluster HTTP endpoints, and a
separately installed Flux dashboard brings its own login and exposure to harden. Control-plane exposure itself, the API server and etcd, stays in
[kubernetes.md](kubernetes.md). Egress is a surface too: both controllers fetch from Git, container and
chart registries, the Kubernetes API, identity/KMS, and notification targets, and Argo CD's repository
allowlist does not constrain remote bases or Helm chart dependencies while its webhook path has an SSRF
consideration. Two steps therefore follow: restrict controller egress to the destinations each deployment needs and apply the
metadata protections in [egress-metadata.md](egress-metadata.md), keeping only the metadata access the
identity mechanism requires (for Flux tenant reconciliation, `--no-remote-bases=true` where applicable).

## Argo CD

The install generates an initial `admin` password and stores it in cleartext in a Secret named
`argocd-initial-admin-secret`, in the `password` field. Rotate it and then delete the Secret:
`argocd account update-password` changes the password, and the vendor says the Secret "can safely be
deleted" afterward since it only holds the bootstrap value. Deleting the Secret does not by itself
rotate the credential, so change the password first. Give `argocd account update-password` the current
and new passwords at the tool's prompt, not as arguments: `--current-password` and `--new-password`
would put them in its argv. Sources has no reference for the command prompting (its Argo CD user
management entry is described as covering disabling admin and changing the password), so confirm
that it does before relying on it. A prompt keeps the passwords out of the command text, shell
history and shell tracing; the account owner and root can still read them in the `argocd` process
while it runs. `admin` is the only built-in user and a
superuser with unrestricted access; once you have configured SSO (OIDC or Dex) and granted named
roles, disable it with `admin.enabled: "false"` in the `argocd-cm` ConfigMap, and pair Argo CD logins
with your identity provider's MFA ([mfa.md](mfa.md)).

The quickstart does not expose the API and UI outside the cluster; `argocd-server` is a ClusterIP
Service, and reaching it is a deliberate act through a LoadBalancer, an Ingress, a Gateway route, or
`kubectl port-forward`. When you do route to it, give it real TLS. The server ships a self-signed
certificate, and its `--insecure` flag runs the server with no TLS of its own; that is meant for a
setup where an ingress terminates trusted TLS in front and reaches the backend over a protected
network, not for anything a client reaches directly. The client flag `argocd login --insecure` is a
separate setting that skips certificate verification on the client side, and is unsafe against any
real deployment. At Argo CD v3.6.7 (commit `803c55c4f03d8800ec228b9c24dd302c23df2ec1`), the server defaults to
`0.0.0.0:8080` in the pod (its Service maps `80` and `443` to it), with separate metrics on
`0.0.0.0:8083`; front it per [nginx.md](nginx.md), [caddy.md](caddy.md) and
[fronting-auth.md](fronting-auth.md). Keep `argocd-server` as a ClusterIP and do not publish the origin through a public LoadBalancer, NodePort, or alternate route; reach it only through a restricted, authenticated TLS ingress (or private administrative access), and protect the CLI/gRPC path as well as the browser/REST one, since the Service carries both on `443`. `server.insecure` in `argocd-cmd-params-cm` is the ConfigMap form of `--insecure` and defaults to `"false"`; it disables the backend's TLS, not authentication, so allow it only behind trusted TLS termination on a protected network.

The API server also serves its API documentation at `/swagger-ui`, which the vendor calls "unauthenticated by design" and free of
instance-specific data. At v3.6.7, `server.disable.swagger.ui: "true"` in `argocd-cmd-params-cm` turns it off; the default is `"false"`.
v3.5.13 registers the endpoint with no such switch, so block the path at the ingress there if you do not want it reachable.

Do not route to an older release. Every advisory in the Sources list names v3.5.13 or an earlier 3.5 release, and v3.6.7 or an earlier
3.6 release, as fixed, so run at least v3.5.13 on the 3.5 line or v3.6.7 on the 3.6 line.

Two critical advisories let two groups run commands on the repo-server: anyone with only `applications, get` on an existing Application,
and anyone who can commit to a repository that an Application builds with Kustomize. Both are fixed in v3.3.15, v3.4.10, v3.5.4 and
v3.6.0-rc2. GHSA-9v9p-x54c-58gc affects releases from v2.7.0 and needs no optional feature. GHSA-fw5c-w8rc-j7fx affects releases from
v2.1.0 and needs `--enable-helm`. Until you upgrade, give neither right to anyone you would not let run commands there. Restricting `get`
closes only one of the two routes.

The other advisories nearest to this guide's advice are:

- API server exposure, fixed in v3.5.9 and v3.6.3: "An unauthenticated attacker can crash the Argo CD API server (`argocd-server`) with a
  single small request", and the advisory says "There is no workaround besides upgrading".
- Local login, fixed in v3.5.4 and v3.6.0-rc2: concurrent requests for one username can pass the failed-login limit, `admin` included.
- Bitbucket Cloud webhooks, fixed in v3.5.9 and v3.6.3: with `webhook.bitbucket.uuid` set, a sender with no account who knows that UUID could forge an event that would send a stored repository
  credential to an attacker's server.
- Secrets, fixed in v3.5.9 and v3.6.3: a Helm release name could disclose the repo-server environment, `REDIS_PASSWORD` included (it needs
  create or update on an Application, or Git write access), and
  `/tmp/dex.yaml` was world-readable with the SSO secrets in it (reading it needs local access under another user ID). v3.5.13 and v3.6.7 write that file with mode `0600`.
- Stored credentials, fixed in v3.5.7 and v3.6.0: an ApplicationSet author could read cluster credentials from the last-applied annotation
  of a cluster Secret made with client-side `kubectl apply`. Fixed in v3.5.4 and v3.6.0-rc2: a Jsonnet import could read repo-server files (it needs `applications, get` on a directory Application,
  or Git write access).
- Repository settings, fixed in v3.5.9 and v3.6.3: a caller with only the `create` permission could overwrite an existing repository's
  credentials and proxy.
- Repo-server commands, fixed in v3.5.13 and v3.6.7: symbolic links into a clone's `.git`
  directory (`applications, get` plus a push to any branch; on the Helm and Source Hydrator routes a
  push alone), or a Kustomize Helm release name (`applications, get`, with `--enable-helm` and Helm 3),
  could run commands on the repo-server.
- Project limits, fixed in v3.5.4 and v3.6.0-rc2: delete hooks were created without the
  `AppProject` check (it needs a push to the source repository, then a deletion of the Application).
- Optional features, fixed in v3.5.13 and v3.6.7: an enabled status badge could serve an attacker's
  script on the Argo CD origin (it needs `applications, create`, and the victim must open the badge URL), and
  an enabled proxy extension could receive forged identity headers (it needs
  `applications, get` and `extensions, invoke`).

v3.5.3 is affected. On the way from it to v3.5.13, v3.5.4 stops honouring `helmGlobals.configHome` and
rejects OCI manifests over 4 MiB, and v3.5.9 fails an Application whose Helm release name is invalid or
uses template syntax.

An upgrade from v3.5.13 to v3.6.7 crosses breaking changes. In the source read for this guide, the settings it gives are the same
on both releases, except the Swagger UI switch above, `resource.selectors` below and the Harbor and Docker Hub webhook
secrets below, which the v3.5.13 webhook page does not name. The v3.6 upgrade notes list these changes:

- Since v3.6.6, Helm 4.3.3 fails a chart whose JSON schema has a `$ref` to an external URL, a `file://`
  reference or one in a subchart's schema included. Change the chart so that its schema holds the
  referenced definitions.
- `otlp.insecure: "true"`, the default, now always sends traces in plaintext, even when the `OTEL_EXPORTER_OTLP_*` certificate variables
  are set. Set `otlp.insecure: "false"` in
  `argocd-cmd-params-cm` for TLS to the collector. Trust a private collector CA first, and restart the
  components after adding the CA, after this key and after the Swagger UI switch. Config
  Management Plugin sidecars do not read that ConfigMap: set the `ARGOCD_CMP_SERVER_OTLP_*` environment variables on the sidecar container instead.
- The repo-server reads `ARGOCD_REPO_SERVER_OTLP_HEADERS`, not `ARGOCD_REPO_OTLP_HEADERS`. The v3.5.13 command already reads the new name.
- `resource.selectors` is new in the 3.6 line, and v3.5.13 does not have it. Since v3.6.4 a resource that no
  such rule matches is no longer applied, and an existing one is left in the cluster, not pruned.
- Trace sampling is now parent-based, and `argocd app diff --local --server-side-generate` includes `*.tpl` and `Chart.lock` by default.

ClusterIP is not a pod-network access control. The v3.6.7 component inventory also includes:

| Component | Listener and bind evidence | Base manifest exposure |
| --- | --- | --- |
| Repo-server | gRPC `0.0.0.0:8081`; HTTP metrics and health `0.0.0.0:8084` | Both container ports and Service ports |
| Application controller | Plain-HTTP metrics, health and file-gated pprof on `0.0.0.0:8082`; the host is hardcoded and only `--metrics-port` (default `8082`) sets the port | Container port and `argocd-metrics` Service |
| ApplicationSet controller | Webhook `:7000`, metrics `:8080`, health probes `:8081`; empty hosts are wildcard binds | Container and Service ports `7000` and `8080`; probe port `8081` has neither declaration |
| Notifications controller | HTTP metrics `0.0.0.0:9001` | Metrics Service and TCP liveness probe; no `containerPort` declaration |
| Dex | Generated `web.https` (or `web.http` with TLS disabled) `0.0.0.0:5556`, `grpc.addr` `0.0.0.0:5557` and telemetry `http` `0.0.0.0:5558` | All three container and Service ports; the wrapper starts Dex only with a nonempty generated configuration |
| Redis | Port `6379`; the Deployment has no bind override. v3.6.7 deploys the `redis:8.10.1-alpine` tag, which, taken as built from docker-library-redis 3b106543 (tag v8.10.1), has the same wildcard defaults and protected-mode patch; that it was built from that recipe is NOT ESTABLISHED. v3.5.13 deploys the `redis:8.2.3-alpine` tag, which, taken as built from docker-library-redis bcbc6921 (tag v8.2.3), uses Redis defaults of IPv4 wildcard (`*`) and optional IPv6 wildcard (`-::*`), with protected mode patched off. The described Redis wildcard bind defaults and protected-mode patch hold for the `public.ecr.aws/docker/library/redis:8.2.3-alpine` image only if that registry tag was built from that recipe (on 2026-10-24 it served Docker Hub's index, whose producer annotations name that recipe; build NOT ESTABLISHED) | Container port and Service |

Repo-server's metrics/health mux and notifications' metrics handler have no authentication wrapper
and use HTTP, so a reachable pod-network peer can request them without an Argo CD login. Repo-server
gRPC defaults to TLS (`--disable-tls=false`), but the command documents skipping mTLS when
`/app/config/reposerver/mtls/client-ca.crt` is absent. The base Deployment optionally mounts
`argocd-repo-server-mtls` for that client CA, separately from `argocd-repo-server-tls` for the serving
certificate. A serving certificate alone does not require a client identity. The server requires and verifies client certificates when a client CA is loaded; without that CA it uses TLS without client-certificate authentication. If either serving certificate file is missing or cannot be stat'ed, the helper generates a session self-signed certificate; a present but invalid pair fails loading. The gRPC interceptor chain shows logging, metrics, recovery and unary error sanitization, with no authorization interceptor. The registered repository service's struct has no authenticator or enforcer field, and its handlers read no caller identity: `ListRefs`, for example, discards its call context, and a search of the non-test `reposerver/` code finds no peer, incoming-metadata, `AuthInfo`, claims or `Enforce` reads, including in handlers such as `GenerateManifest` that pass the context on. So, from this source reading, any client that completes the transport handshake can call every method; its one `PermissionDenied` reports Helm repositories that the request's own project source list does not permit. The server also registers gRPC reflection, health and version services. Isolate repository operations and cached manifests
from unrelated pods.

Redis is not passwordless in these base manifests: the `secret-init` init container runs
`argocd admin redis-initial-password`, and Redis receives `--requirepass` from the `auth` key of the
`argocd-redis` Secret. This is an init container, not a separate Job. Holding the password in a
Secret does not keep it off the command line: as an argument, it is in the Redis process's argv from
its start until the process overwrites its arguments, if it does, readable through `ps` and
`/proc/<pid>/cmdline` by other local accounts on the node as well as by the same account and root, and command-line auditing on the node
can record it beyond that. Where a process overwrites its own arguments, they stay readable until
the overwrite runs. Argo CD v3.6.7 deploys Redis 8.10.1, and v3.5.3 and v3.5.13 deploy 8.2.3. At 8.10.1 the start-up order, the title setter and the `set-proc-title` default read the same as the 8.2.3 reading here. Redis 8.2.3 has no password-specific redaction of its start-up arguments. On Linux it copies its arguments to the heap at start-up and, with `set-proc-title` at its default `yes`, its first title update zeroes the original argument area and writes the process title there; that runs before Redis opens its listeners. From this source reading, the password stays in `/proc/<pid>/cmdline` until then and in the process's heap copies afterwards. This is not a live observation. Treat
every account that can read the node's processes as able to read the Redis password. The base
Deployment does pass the value through the `REDIS_PASSWORD` container environment variable, which the `--requirepass $(REDIS_PASSWORD)` argument references, so it is also readable through
`/proc/<pid>/environ` by the same account and root. From this source reading, Redis 8.2.3's title initialization extends the range that its first title update zeroes over any environment strings laid out contiguously after the argument strings. Redis 8.2.3's title initialization, in the same source reading, also rebuilds the environment before that update, through `setenv()` from the original strings (after `clearenv()` where glibc is detected, otherwise after pointing `environ` at a new empty array). The result, in this source reading, is that the `REDIS_PASSWORD` variable stays set in the process while an original `REDIS_PASSWORD=` string inside that range is zeroed with the arguments. Whether the environment strings lie directly after the arguments, and what `/proc/<pid>/environ` returns after the overwrite, are NOT ESTABLISHED; this is not a live observation. No Redis TLS
is configured by these manifests, and Argo CD's Redis client defaults to `--redis-use-tls=false`;
protect that traffic and Secret as well as the cached data. The initializer generates a 16-character random password, creates the Secret if absent, then checks that its password key exists. The base Redis kustomization renames the `redis` image to `public.ecr.aws/docker/library/redis`, keeping the tag, and the rendered `install.yaml` names `public.ecr.aws/docker/library/redis:8.10.1-alpine` at v3.6.7 and `public.ecr.aws/docker/library/redis:8.2.3-alpine` at v3.5.13. The recipe at docker-library-redis tag v8.10.1 (3b106543) patches protected mode off the same way, and its entrypoint script loads modules the same way. The pinned sources do not establish which build recipe the 8.2.3 registry tag comes from (NOT ESTABLISHED), so the reading that follows holds for that image only if the registry tag was built from docker-library-redis bcbc6921. Docker Official Images' `library/redis` file, at the official-images commit that added the tag, lists `8.2.3-alpine` with `GitRepo` redis/docker-library-redis, `GitCommit` bcbc6921, `GitFetch` `refs/tags/v8.2.3` and `Directory` `alpine`, and its last revision listing the tag keeps the same `GitCommit`. The official-images README says Bashbrew fetches each entry's `GitRepo` at its `GitCommit`, tags the built image with the library file's name, and also rebuilds listed tags when their base image is updated. That identifies the recipe for Docker Hub's `redis:8.2.3-alpine`, not a fixed image: the file records no digests, and a base-image rebuild keeps the tag. It does not establish that the ECR registry tag, or any pull of either tag, is that build (NOT ESTABLISHED). As registry data reading, ECR and Docker Hub served byte-identical `8.2.3-alpine` indexes, `sha256:08ad0b1d280850169a790dba1393ff7a90aef951fc19632cf4d3ce4f78e679ba`, on 2026-10-24, and each image entry's annotations name docker-library-redis commit bcbc6921, its `alpine` directory and version `8.2.3-alpine`. From those identical indexes, this guide's assessment is that the ECR tag was then Docker Hub's image. Those annotations are producer metadata and tags move, so, in this guide's assessment, they are consistent with that recipe without establishing that build or any later pull (NOT ESTABLISHED). The `redis:8.2.3-alpine` tag, taken as built from docker-library-redis bcbc6921 (tag v8.2.3), starts Redis without a config file; Redis 8.2.3 defines `CONFIG_DEFAULT_BINDADDR` as `*` and `-::*` and initializes its bind list from it. The `-` makes an unavailable IPv6 address optional, and the image build patches protected mode off. This is a source-derived default, not a live socket observation.

The same recipe's `alpine/docker-entrypoint.sh`, at docker-library-redis bcbc6921, also passes Redis modules on the command line. Whether the 8.2.3 image that v3.5.13 deploys is that build is NOT ESTABLISHED, as above, and the script in the v8.10.1 recipe is the same. Lines 151 to 181 of that script run only under line 150's `if [ "$IS_REDIS_SERVER" ] && ! [ "$IS_REDIS_SENTINEL" ]; then`, so only when the script has marked the start as a Redis server and not as Sentinel. They set `modules_dir="/usr/local/lib/redis/modules/"` and, when that directory exists and `ls -A` lists something in it, loop over `for module in "$modules_dir"/*.so;`. Each resulting path that is non-empty (`-s`), not a directory, readable (`-r`) and executable (`-x`) is appended with `set -- "$@" --loadmodule "$module"`, and the script skips each other path with a message. Line 184 then runs `exec "$@"`, so every path that loop yields and that passes those tests reaches Redis as a `--loadmodule` argument. This is a source reading of the pinned script, not a live observation. This guide's advice is that `/usr/local/lib/redis/modules/` must not be writable by, or mounted from, untrusted sources.

Dex's wrapper defaults to TLS for its HTTP endpoint. The generator replaces the `web`, `grpc` and
`telemetry` mappings, though v3.6.7 keeps the TLS minimum version, ciphers and curves you set under `web`: `web.https` uses `/tmp/tls.crt` and `/tmp/tls.key`, or `web.http` is used with
`--disable-tls`; `grpc` contains only `addr: 0.0.0.0:5557`, with no TLS or client-authentication
settings, and telemetry uses HTTP on `0.0.0.0:5558`. HTTP TLS does not secure the gRPC listener.
Argo CD v3.6.7 deploys `ghcr.io/dexidp/dex:v2.46.0`, and v3.5.13 deploys `ghcr.io/dexidp/dex:v2.45.1`. The v2.46.0 and v2.46.1 tags [differ only in the Dockerfile](https://github.com/dexidp/dex/compare/v2.46.0...v2.46.1), so the v2.46.1 source readings that follow hold for the v2.46.0 code too. Dex v2.46.1 source, like the v2.45.1 source from which this guide takes the `ghcr.io/dexidp/dex:v2.45.1` tag as built, has a `GRPC` struct that maps `TLSCert` to the `tlsCert` configuration key; its server creates gRPC transport credentials only when that field is set. Argo CD's generated `grpc` mapping contains only `addr`. Its gRPC options therefore show no TLS or authentication interceptor for this configuration. In Dex v2.46.1, those options add metrics interceptors only when `tlsCert` and `tlsClientCA` are both set. Dex v2.46.1 logs a startup warning when `grpc.tlsClientCA` is unset, and its source calls mutual TLS through that key the API's only built-in caller authentication; Argo CD's generated `grpc` mapping sets no such key. The wrapper runs `dex serve /tmp/dex.yaml` inside the deployed Dex container. Dex v2.46.1's release workflow, like v2.45.1's apart from action versions in the cited steps, runs on pushed tags matching `v[0-9]+.[0-9]+.[0-9]+` and builds the checked-out tree, tagging the alpine variant of `ghcr.io/` plus the repository name through a `type=semver,pattern={{raw}}` rule. Its release job calls that workflow with `publish: true`, under which the workflow pushes the image, signs `ghcr.io/` plus the repository name at the pushed digest with `cosign sign` using the GitHub OIDC token, and pushes a build provenance attestation for that digest; this gives a verification path. As registry data reading, on 2026-10-24 `ghcr.io` served `v2.45.1` as the index `sha256:8499afd690c437f52301efd2b05b2455da5bd2dfc20332cd697dc9937f808462`, and the `cosign` signature tag and referrers lookups for that digest returned 404, which does not establish that no signature exists elsewhere. As attestation data reading, GitHub's attestations API served one SLSA provenance statement for that digest, naming `.github/workflows/release.yaml` at `refs/tags/v2.45.1` and commit 11d2eeb5, which, by a `git ls-remote` reading of the same day, that tag names directly. As verification reading dated 2026-10-24, with gh 2.101.0, `gh attestation verify --owner dexidp` verified that statement's Sigstore bundle, and its certificate names the issuer `https://token.actions.githubusercontent.com`, the signer workflow `.github/workflows/artifacts.yaml` at `refs/tags/v2.45.1`, called from `release.yaml`, source repository dexidp/dex at commit 11d2eeb5 and run 22625708938. So, in this guide's assessment, the image at that digest came from that release run. The verification checks the bundle against the Sigstore public-good trust root and the `--owner dexidp` constraint, not the workflow file's content, which rests on the source reading above, and tags move, so it does not establish what a later pull of `v2.45.1` returns. In Dex v2.46.1, which moved the API handlers from `server/api.go` into `server/apiserver`, the code of the handlers in `clients.go`, `connectors.go`, `identities.go`, `mfa.go`, `passwords.go`, `refresh.go` and `sessions.go` reads no caller identity. `DeleteUserIdentity` and the session handlers also call session, refresh-token and back-channel helpers, whose code reads no caller identity either. There, as in v2.45.1, `GetClient` returns a client's secret and `CreateClient` stores a new client; `UpdateClient` and `DeleteClient` change or remove a stored client, and `ListClients` returns clients without their secrets. The connector handlers return an error unless the `api_connectors_crud` feature flag is enabled, and the identity and MFA handlers unless `api_sessions_identities_crud` is; `pkg/featureflags/set.go` declares both with the value `false`. When enabled, the connector handlers create, change, delete and list connectors with their configuration, and the identity and MFA handlers read or purge user identities and list, reset or delete their MFA devices. Dex v2.46.1 also has session handlers in `sessions.go`, an API that the v2.46.0 release notes add. They read, list and delete login sessions, which carry user IDs, IP addresses and user agents, and they end all sessions of a user or of a connector. Deleting or ending a session first calls the back-channel notifier, which Dex's server sets, then `RevokeAll` for that user's refresh tokens on that connector, then deletes the session. The notifier posts a signed logout token, in the background and without retries, to each client in the session that has a `backchannel_logout_uri`, under one 5-second limit. A client that cannot be loaded or has no such URI is skipped. A signing or delivery failure, or a non-2xx answer, is logged and dropped, so a relying party can keep its session. `RevokeAll` is best-effort and returns no error: it takes the token IDs from the user's offline session for that connector, then removes those references and deletes the tokens. A missing offline session ends it silently, and another failed read is logged, with no token revoked. A failed update or delete is logged and the call goes on, so a session can be ended while a refresh token stays stored. `sessions.go` also holds `RevokeConsent`, which removes a user's consent for a client. Each session handler, and `RevokeConsent`, returns an error unless `api_sessions_identities_crud` is enabled. Dex reads that flag from the `DEX_API_SESSIONS_IDENTITIES_CRUD` environment variable, so the session, consent, identity and MFA handlers stay off unless that variable turns it on. With it on, from this source reading, a caller reaching `5557` can end users' sessions, which also attempts to revoke their refresh tokens, remove their consents and read their session data. The handlers in `passwords.go` and `refresh.go` check no feature flag, and neither do their counterparts in v2.45.1's `server/api.go`. So, from this source reading, with no client certificate authentication, a caller reaching `5557` can create, change, delete and list stored local passwords, with no flag set. That caller can also test a password for an email address, and list a user's refresh tokens and revoke them client by client. `api.go` holds the two remaining handlers, `GetVersion` and `GetDiscovery`. Argo CD's generator adds its static client with the Dex OAuth2 client secret, and Dex serves static clients from the storage that API reads, so, from this source reading, any caller that reaches `5557` can read that secret and create clients. The Dex NetworkPolicy, which admits only the server to `5557`, is the remaining barrier where a CNI enforces it.

Server metrics on `8083` use a plain HTTP server whose `/metrics` handler is registered through
`promhttp` with no authentication wrapper. The socket binds to `server.ListenHost`, following
`--address` (default `0.0.0.0`), not the separate metrics host; setting `--metrics-address` does not
restrict this socket in v3.6.7. The same mux registers `/debug/pprof/`, `/debug/pprof/cmdline`,
`/debug/pprof/profile`, `/debug/pprof/symbol` and `/debug/pprof/trace`. Each returns `401` unless
the file selected by `ARGOCD_ENABLE_PROFILER_FILE_PATH` (default
`/home/argocd/params/profiler.enabled`) contains exactly `true`, with no newline. The base server
Deployment mounts the `server.profile.enabled` key from `argocd-cmd-params-cm` at that path;
`profiler.enabled` is the filename, not the ConfigMap key. When enabled, these pprof endpoints
require no caller authentication: anyone who can reach `8083` can use them. This is an enable
switch, not an identity check. Repo-server's `8084` mux also registers the same file-gated pprof
handlers. Keep profiling disabled except during controlled diagnostics, and restrict both metrics
listeners to authorized monitoring and diagnostic callers. API authentication protects neither.

The base kustomizations include NetworkPolicies. Repo-server gRPC admits the server, application
controller, notifications controller and ApplicationSet controller in the same namespace; Redis
admits the server, repo-server and application controller; Dex HTTP/gRPC admits the server. These
restrictions need an enforcing CNI. They are not a blanket isolation policy: the server policy
allows all ingress, while the other metrics policies admit pods from every namespace, and the
ApplicationSet policy also admits its webhook from every namespace. Replace or narrow those
allowances to the required ingress, component and monitoring callers, per [kubernetes.md](kubernetes.md).
NetworkPolicy allows are additive, so an additional restrictive policy does not cancel an existing
allow-all rule. Restrict egress separately. A container-port declaration is metadata, not a firewall;
its absence does not close a pod socket.

For v3.6.7, the base command-parameters ConfigMap omits both server switches; their CLI defaults
are false. The base RBAC ConfigMap omits `policy.default` rather than declaring a role.
The cited RBAC loader passes the ConfigMap `policy.default` value to the enforcer; an omitted key yields an empty string, so this enforcer skips its additive default-role check. In `argocd-server`, the enforcer is built for `argocd-rbac-cm` with the built-in policy and a claims enforcer, and its `EnableEnforce` switch receives the inverse of the server's disable-auth option. The server starts the ConfigMap policy loader. By default, its gRPC interceptor chains authenticate each call with the server's `Authenticate` function unless authentication is disabled, storing the caller's claims (an empty claims value for an anonymous caller when anonymous access is enabled). From this source reading, four services override that authentication function for every method: the health, session and version services accept unauthenticated callers, and the settings service accepts them only for `Get`, returning any `Authenticate` error for its other methods. The health override, which v3.5.13 has too and v3.5.3 lacks, returns the context with no authentication attempt. For the calls they accept unauthenticated, each of the other three attempts authentication to populate claims and ignores its error; the session service's comment says the server's authentication would run without its override. The server imports its authentication interceptors from `go-grpc-middleware/v2`, which Argo CD's `go.mod` pins at v2.3.4 in v3.6.7, and at v2.3.3 in v3.5.3 and v3.5.13. At v2.3.4 the auth interceptors and `server.go` are unchanged from v2.3.3. At [grpc-go v1.84.0](https://github.com/grpc/grpc-go/blob/v1.84.0/server.go#L1278-L1290) a unary call runs through a stream wrapper that passes the registered implementation and the combined unary interceptor to the generated handler. From this source reading, the override dispatch below holds at v3.6.7 too. The longer library readings that follow are for v3.5.3's pins. Argo CD v3.5.3's `go.sum` lines for v2.3.3 match the `Sum` and `GoModSum` hashes a `go mod download` run for this guide on 23 October 2026 (go1.26.5, GOPROXY `proxy.golang.org`, GOSUMDB `sum.golang.org`) recorded over the downloaded module zip. That match ties `go.sum` to that zip and the tree extracted from it, not to the v2.3.3 git tag tree the cited links point at. In v2.3.3, the unary and stream server auth interceptors each call a service's `AuthFuncOverride`, with the full method name, in place of the default authentication function when the service value they receive implements it, and return its error before the handler runs. Argo CD v3.5.3's `go.mod` requires grpc-go v1.81.1, where v3.5.13 and v3.6.7 require v1.84.0, and v3.5.3's `go.sum` lines for v1.81.1 match the same run's hashes for its downloaded zip. From this source reading of grpc-go v1.81.1, `grpc.NewServer` combines the `ChainUnaryInterceptor` interceptors into one, registration stores each service's implementation, and each unary call passes that implementation and the combined interceptor to the generated method handler. In the same reading, the chain hands every interceptor the same `UnaryServerInfo`, whose `Server` field grpc-go documents as the read-only service implementation the user provides. Argo CD's generated session, version and settings handlers put the value they receive in `Server`, those three services have no streaming methods, and `argocd-server` registers its `*session.Server`, `*version.Server` and `*settings.Server` values, the types that define the overrides. Argo CD's own bug21955 workaround interceptor, first in its unary chain, was read and discards its `*grpc.UnaryServerInfo` parameter. Between that workaround and the auth interceptor the chain runs v2.3.3's logging interceptor, then the metrics interceptor of `go-grpc-middleware/providers/prometheus` v1.1.0, the version all three releases' `go.mod` files pin (its `go.sum` lines also match that run's hashes). Read in the module trees extracted from those zips, both wrap one shared interceptor from `go-grpc-middleware/v2`, at v2.3.3 for the logging interceptor and, by this guide's inference explained below, for the metrics interceptor. In v2.3.3, that shared interceptor reads only `info.FullMethod`, builds its call metadata from that string and calls the handler with the context its reportable returns, writing nothing to `UnaryServerInfo` or its `Server` field. So, with v3.5.3's pins, the auth interceptor receives those values. For each linked tag, a `diff -rq` made for this guide on 23 October 2026 reported no file whose contents differ between a clone of that tag (for providers/prometheus, the clone's `providers/prometheus` module directory) and the module tree extracted from its downloaded zip; the Sources introduction gives this guide's source reading of each path present on one side only. The comparison covers file contents per path; it recomputes no `h1:` hash from the git trees and says nothing about other tags or file modes. For the metrics interceptor, the shared interceptor's v2.3.3 version is this guide's inference, not observed in a build. The providers/prometheus v1.1.0 module imports it from `go-grpc-middleware/v2`, which its own `go.mod` requires at v2.1.0. Minimal version selection builds one version of that module, the highest its module graph requires, and Argo CD v3.5.3's `go.mod` requires v2.3.3, the only v2 version its `go.sum` lists. The API services receive the enforcer: for example, application `List` keeps only applications that pass a `get` check, and `Create` checks `create`. Per-handler coverage and effective runtime overrides were not traced or tested.
Two settings decide who reaches the API without an account. Anonymous access is disabled by default
(`users.anonymous.enabled`); keep it off, because an anonymous caller is granted whatever role
`policy.default` names. Leave `policy.default` empty, as in the base
`argocd-rbac-cm` ConfigMap: the inspected enforcer grants no default-role permissions to a user who matches no role, and access
is granted through explicit roles and group mappings instead. Anonymous access is not the only client-auth switch: keep `server.disable.auth: "false"` in the `argocd-cmd-params-cm` ConfigMap (its default), and inspect the running server's effective arguments and environment for any override that turns client authentication off, because disabling anonymous access does not compensate for authentication being disabled outright. Argo CD RBAC grants through the default
role are additive and cannot be revoked by a later subject rule, so a permissive default is
especially hard to walk back. Define the actual permissions in `policy.csv` in `argocd-rbac-cm`: a `p` rule such as `p, role:team, applications, get, team-project/*, allow` and a `g` rule mapping the intended IdP group to that role, then confirm the group reaches its project and not an unrelated one. On releases without the fixes listed above, `applications, get` alone can be enough to attack the repo-server. Separately, `argocd-server` serves an inbound git-webhook handler at
`/api/webhook` that accepts events without authentication unless you configure a webhook shared
secret. At v3.6.7, Harbor and Docker Hub events are the exception: the vendor calls `webhook.harbor.secret` and
`webhook.dockerhub.secret` required, and Docker Hub events are rejected while the second is unset. The webhook handler triggers application refreshes and reconciliations rather than deploying attacker-supplied
manifests, but leaving it open to spoofed events is a reconciliation and resource-exhaustion vector
once the server is routed externally, so set the secret whenever it is reachable.

Finally, the `argocd-manager` ServiceAccount that Argo CD installs on a registered cluster is bound to
an admin-level ClusterRole, so driving Argo CD is deployment power over every cluster it manages.
Three steps follow: scope who can act through project roles, move applications into restricted `AppProject`s, and tighten
the permissive built-in `default` project itself rather than only moving applications out of it, since
it still governs any new application placed there. AppProjects constrain actions through Argo CD but do not shrink the Kubernetes credentials a compromised controller holds, so also reduce the controller and each registered cluster's `argocd-manager` service-account write permissions to the namespaces and resource kinds actually needed (keeping the read access the install mode requires). A repository writer exercises whatever its reconciliation can do, not inherently every registered cluster. Argo CD's Redis cache and repo-server can also hold
generated manifests, which matter when a config-management plugin injects secrets into them; restrict
access to them with enforced NetworkPolicies, the same isolation Flux's artifacts need. Treat Argo
CD access as cluster-admin
access.

## Flux

Flux has no standalone user-login or management API of its own: it is a set of in-cluster controllers
that reconcile git into the cluster, driven through Kubernetes custom resources under the API server's
authentication and RBAC. There is no login surface of its own to harden, but its controllers still expose
in-cluster HTTP endpoints (below), and a separately installed Flux dashboard brings its own login and exposure. Its
controllers do expose in-cluster listeners (the webhook receiver, the source-controller's artifact
server, metrics, health), so an `ss` inside a controller's own network namespace still shows sockets;
that is expected, not a finding. The surfaces that matter are three. Git repository credentials,
referenced as Secrets by the sources, are the primary one: use read-only deploy credentials for
pull-only reconciliation, keep tenant repositories separate from platform repositories, and narrow
the RBAC on the Secrets that hold them. Bootstrap credentials are separate from reconciliation ones:
`flux bootstrap github --token-auth` leaves the PAT in the cluster as the `flux-system` Secret in the
`flux-system` namespace, while `--token-auth=false` provisions an SSH deploy key that is read-only by
default. Three steps follow: prefer the narrowly scoped key, restrict access to that Secret, and pass any bootstrap token
through stdin or the prompt, never Git or logs. Typed at the prompt, the token stays out of shell
history and `set -x` tracing. Piped in, a token typed literally into the feeding command enters
shell history, and with `set -x` on also the trace; a token the feeding command expands from a
variable reaches the trace with `set -x` on, but history records only the variable's name, which
does not carry its value (a command that assigned the value literally is in history itself). Either
way stdin closes the argv channel only: the account owner and root can still read the token in the
`flux` process. Image automation is the exception to read-only: the
image-automation-controller commits manifest changes back to Git and needs write access (`--read-write-key=true`
when it uses the bootstrap deploy key), so scope that credential to the one repository, protect the
deployment branch, use a dedicated update branch, and restrict who may edit `ImageUpdateAutomation` objects. The source-controller then serves the fetched artifacts to the
other controllers over an internal HTTP listener, and Flux relies on Kubernetes NetworkPolicies, not a
ClusterIP alone, to keep that access to Flux components; apply them, since a CNI that enforces
NetworkPolicy is what actually isolates the artifacts.

The notification-controller webhook receiver is the deliberate network surface. The controller handles
webhook requests on port `9292`, and its `webhook-receiver` Service exposes them on port `80`,
forwarding to `9292`; it is reachable from outside only if you put a LoadBalancer, Ingress, or Gateway
route in front of it. When you do, the receiver type is what authenticates the request, not merely the
presence of a `secretRef`: a `generic` receiver validates nothing, `generic-hmac` and the GitHub,
Bitbucket and Nexus types verify an HMAC signature against the referenced secret, and `gitlab` compares
the `X-Gitlab-Token` header against it. The `generic-oidc` type validates a bearer token against configured
OIDC providers rather than a secret (new in Flux 2.9, and it rejects `.spec.secretRef`), so, when you do,
constrain it with `.spec.oidcProviders[].validations` and a specific `.audience` (which otherwise
defaults to `notification-controller`), since a public issuer can otherwise mint valid tokens for
unrelated callers. Choose a validating type,
terminate TLS at the ingress, and
confine what a webhook can trigger with cross-namespace reference policies.

The third surface is Kubernetes RBAC. Only the kustomize-controller and helm-controller are bound to
`cluster-admin`, because they apply resources, though every controller holds meaningful permissions
including Secret access. Restrict tenant reconciliation to scoped ServiceAccounts: Flux offers
`--no-cross-namespace-refs` to stop a tenant referencing another namespace's sources,
`--default-service-account` to fall back to a named account when a reconciliation omits its own
`spec.serviceAccountName` (it does not override an explicit one), and related lockdown settings.
Two steps follow: enable the Flux lockdown settings your tenancy needs, and protect the
platform git sources that feed the privileged controllers.

## Verify

REASONED: section scope and authoring provenance; local marking review (October 2026, Bash 5.3.9) ran bash -n and ShellCheck 0.11.0 -s bash on the three Verify shell blocks then present, each with exit 0 and no diagnostics. That review covered every block in an earlier form: the Argo CD API and Flux webhook blocks before their curls took the host on a guarded `set --` line, and all three before each block ended with one exit status for everything it runs. The four blocks, in their form before the Argo CD API and Flux webhook blocks gained `python3 -I -c`, were covered by the project's gate suite's bash -n and ShellCheck 0.11.0 passes over every block and by the October and November 2026 stub runs recorded at each block. No stub or live run has covered the Argo CD API and Flux webhook blocks' `python3 -I -c` form, which keeps Python from importing a module from the current directory. The stub outcomes and expected exposed and fixed results are recorded at their individual checks. The expected exposed and fixed results are given per the guide's cited Argo CD RBAC (anonymous access, policy.default in argocd-rbac-cm), Argo CD Repo-server component selectors and metrics allowance, Argo CD Server allow-all ingress policy, Argo CD Profiler paths and exact file-content gate, and Flux notification Receivers (types and payload validation) entries. A live Argo CD or Flux stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available; a Kubernetes cluster is also required. The authoring prerequisites and inconclusive outcomes are described in the unchanged note. Every probe below is REASONED, not demonstrated: the authoring environment has no container runtime;
also, the authoring host forbids opening listeners without an isolated network namespace, and has none;
there is no Kubernetes cluster. None was stood up in its exposed and fixed states. Each names its expected exposed and fixed result
so it discriminates against a live install, based on the cited vendor documentation and pinned source readings. A login page, a
redirect, a `404`, an HTML body, a TLS error, a `kubectl` `Forbidden`, or a missing-CRD error is
inconclusive, never the fixed state.

REASONED: the Argo CD API pair in the block below, per the cited Argo CD documentation and pinned
sources, with the scope note and the token-paste instruction for it; the scope note lists the limits
not traced here, and the paste-alone warning follows CONTRIBUTING rule 7's `read` exception. No
container runtime, isolated network namespace or Kubernetes cluster is available, so no Argo CD response
was observed. During marking review (October 2026) the block passed bash -n under bash 5.3.9 and
ShellCheck 0.11.0 without diagnostics.
In a scratch-local review, the block ran from a file with curl, kubectl, sudo and ss stubbed,
no network and a pseudo-terminal. Unchanged placeholders and substituted dummy inputs each printed
'stub curl' twice, 'stub kubectl' six times, 'stub sudo' and 'stub ss' (file exit 0).
An empty token printed 'supply the token; not probing'; readonly tok printed
'a readonly tok is set in this shell; not probing'; readonly IFS printed
'a readonly IFS is set in this shell; not probing'. Each refusal still printed the anonymous
'stub curl' and all inventory stub lines, and the file exited 0 after inventory continued.
These stub outputs do not verify Argo CD authorization; the live comparison remains anonymous
401 versus application JSON listing the expected application with a valid token.
The marking and scratch-local reviews above covered the block's earlier form, which named
argocd.example.com directly and also held the bootstrap Secret check and cluster inventory that the
next block now runs. The block now takes the Argo CD host, the CA file and an application name on a
guarded `set --` line that refuses an unsubstituted value and example.com, example.net, example.org and
their subdomains. It refuses with 2 before any request when python3 is not installed, and python3 parses
the anonymous request's body on any 2xx status but the token-bearing request's body only on a 200: a response names the application only when it is an application list, a JSON object whose
`items` array holds an item with that `metadata.name`. It records a finding (1) when the anonymous
request answers 2xx with such a list, and 3 when a request fails, the anonymous answer is neither 401
nor such a list, the token-bearing answer is not a 200 with such a list, or python3 cannot parse a body,
so HTML, invalid JSON and JSON that is not such a list are inconclusive. A refusal in its token part
gives 2 only when the anonymous request recorded nothing else, and the block exits 0 only for an anonymous 401 beside that token-bearing 200.
October 2026 stub runs under bash 5.3.9 with curl stubbed, the real python3 parsing and the token typed
at a pseudo-terminal covered the guarded form while its reserved-name check lowercased the host with
`tr`. In those runs an anonymous 401 beside a token-bearing 200 whose
list held the application exited 0; an anonymous 200 whose list held it exited 1, also when the
token-bearing request failed or answered 403 or the token was empty or readonly. A 200 at either request
holding HTML, invalid JSON, `{"error":"demo"}` for an application named demo, a list naming only
another application with demo in an annotation or `spec.name`, a null or non-array `items`, or a
top-level array exited 3.
So did an anonymous login page, 302 or curl failure, a token-bearing 403 or failure, a failing python3
and no readable /dev/tty. A missing python3, each `set --` refusal, and beside an anonymous 401 an empty
or readonly token or a readonly IFS exited 2; an inherited `set -e`, `set -u` or `declare -i tok` left
these results unchanged. The form before the two parse lines gained `python3 -I` instead matches reserved
names in any letter case through bash's `nocasematch` option, and was covered by the project's gate suite's bash -n and ShellCheck 0.11.0
passes over every block, and by November 2026 stub runs under bash 5.3.9 with curl stubbed and no
network. In those runs eight reserved names in lower, upper and mixed case, bare and as subdomains,
each exited 2 with the reserved-name message before any request; two reserved names in upper or mixed
case also did with `tr` absent from PATH, and under an inherited `nocasematch`, readonly and
`declare -i` variables, or `set -e`, and a host outside those names reached the anonymous request. Under
dash, which lacks bash's `shopt`, stub runs of that form refused reserved and other host names
alike with status 2 and its message that the block needs bash, before any request.
No stub or live run has covered the block since its two parse lines gained `python3 -I`.
The remaining limits are these: whether the deployed Redis tag was built from the
recipe its index annotations name, whether Redis's title overwrite
also clears the `REDIS_PASSWORD` environment copy, and per-handler RBAC coverage in `argocd-server`.
Those are not traced here, and the cited source readings are not live
observations.
In the block below, paste the Argo CD bearer token alone at the hidden prompt: a multi-line paste leaves
every line after the first for your shell to run.

```bash
# Argo CD API auth, matched pair against the SAME endpoint. Use your real CA; never skip verification. Anonymous (no
# token) must answer 401 fixed (application JSON exposed); with a valid bearer token it must return JSON
# listing the expected application - the positive control a fronting proxy's 401 cannot fake. Repeat both
# against the ORIGIN from an authorized location (keep the TLS hostname), and test the gRPC/CLI path too.
(                                       # the whole block in one subshell, so one exit status covers both requests
  set +e                                # errexit off here, so a part that ends nonzero is folded into the status below instead of ending the block
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_ARGOCD_HOST' 'REPLACE_WITH_YOUR_CA_FILE' 'REPLACE_WITH_AN_APPLICATION_NAME'   # the Argo CD server's host name, the name its TLS certificate covers, with no scheme, user name, port, path, query, fragment, percent sign or trailing dot, then the path of the CA file that issued that certificate, then the name of an application a valid token lists: replace inside the quotes, keeping them
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 3 ] || { echo "the set -- line needs exactly 3 values; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    ""|*REPLACE_WITH_*|*/*|*:*|*.|*[@?%]*|*'#'*|*[[:space:][:cntrl:]]*) echo "substitute the Argo CD server's host name (no scheme, user name, port, path, query, fragment, percent sign or trailing dot) inside the quotes on the set -- line above; not probing"; exit 2 ;;
  esac
  shopt -s nocasematch || { echo "this block needs bash; run it in bash; not probing"; exit 2; }   # host names ignore letter case, so this case matches them in any case through a bash option, not an outside command that could fail
  case "$1" in
    example.com|example.net|example.org|*.example.com|*.example.net|*.example.org) echo "example.com, example.net, example.org and their subdomains are not your deployment: substitute your own host name on the set -- line above; not probing"; exit 2 ;;
  esac
  shopt -u nocasematch   # every match below compares letter case exactly again
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the CA file path, value 2, which must be a readable local file and goes only to curl's --cacert option, never in a URL
  case "$2" in
    ""|*REPLACE_WITH_*|*[[:cntrl:]]*) echo "substitute the path of the CA file that issued the Argo CD server's certificate inside the quotes on the set -- line above; not probing"; exit 2 ;;
  esac
  [ -r "$2" ] || { echo "the CA file named on the set -- line above is not readable here; not probing"; exit 2; }
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the application name, value 3, which its own case allows only as lowercase ASCII letters, digits, dots and hyphens and which python3 only compares with the listed names, never in a URL
  case "$3" in
    ""|*REPLACE_WITH_*|*[!abcdefghijklmnopqrstuvwxyz0123456789.-]*) echo "substitute the name of an application a valid token lists (lowercase letters, digits, dots and hyphens) inside the quotes on the set -- line above; not probing"; exit 2 ;;
  esac
  command -v python3 > /dev/null || { echo "python3 is not installed here; not probing"; exit 2; }   # python3 parses each response below
  set -- "$1" "$2" "$3" 0               # the 4th value is the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 2 (a part refused its input), which outranks 0
  set -- "$1" "$2" "$3" "$4" "$(if curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 --cacert "$2" \
    -w '\nanon http=%{http_code} exit=%{exitcode} err=%{errormsg}\n' \
    "https://$1/api/v1/applications"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "$3" "$4" "${5##*$'\n'}" "${5%$'\n'*}"   # curl's exit status, then the response and its anon line
  printf '%s' "$6"
  case "$5:${6##*anon http=}" in
    0:401' '*) ;;
    0:2??' '*)
      set -- "$1" "$2" "$3" "$4" "$5" "$6" "$(printf '%s' "${6%$'\n'anon http=*}" | python3 -I -c 'import json, sys; items = (lambda data: data.get("items", False) if isinstance(data, dict) else False)(json.load(sys.stdin)); sys.exit(12 if items is not None and not isinstance(items, list) else 10 if any(isinstance(item, dict) and isinstance(item.get("metadata"), dict) and item.get("metadata").get("name") == sys.argv[1] for item in items or ()) else 11)' "$3"; printf '%s' "$?")"   # python3 exits 10 when an item's metadata.name in the application list is $3, 11 for a list without it, 12 for other JSON and nonzero otherwise
      case "$7" in
        10) echo "FINDING: the anonymous request was answered with application JSON naming $3"; set -- "$1" "$2" "$3" 1 ;;
        11|12) echo "the anonymous request was answered with a 2xx that does not name $3 (a login page or a proxy's page is not the fixed state); inconclusive"; set -- "$1" "$2" "$3" 3 ;;
        *) echo "python3 exit $7: the anonymous 2xx response could not be parsed as JSON; inconclusive"; set -- "$1" "$2" "$3" 3 ;;
      esac ;;
    0:*) echo "the anonymous request was answered with neither 401 nor application JSON (a login page, a redirect or a 404 is not the fixed state); inconclusive"; set -- "$1" "$2" "$3" 3 ;;
    *) echo "curl exit $5: the anonymous request failed (a TLS error is not the fixed state); inconclusive"; set -- "$1" "$2" "$3" 3 ;;
  esac
  # token from `argocd account generate-token` (or a login session); read it without echo, pass via stdin.
  # Run in a subshell with tracing, allexport and errexit OFF, so an inherited `set -x` cannot echo the token,
  # an inherited `set -a` cannot export it (read -s and the stdin header prevent neither), and an inherited
  # `set -e` cannot end the block early.
  # The hidden prompt keeps the token out of shell history; stdin closes the argv channel only, so the
  # account owner and root can still read the token in the subshell and curl.
  (
    trap - DEBUG RETURN ERR  # assumes a clean shell (CONTRIBUTING rule 7): no inherited DEBUG trap, extdebug, function or alias
    set +x +a +e
    { unset -n tok && unset -v tok; } 2>/dev/null ||
      { echo 'a readonly tok is set in this shell; not probing'; exit 2; }
    { unset -n IFS; } 2>/dev/null || { echo 'a readonly IFS is set in this shell; not probing'; exit 2; }
    IFS= read -r -s -p 'Argo CD bearer token: ' tok < /dev/tty || { echo 'the hidden prompt could not read the token; inconclusive'; exit 3; }; echo
    case "$tok" in ''|*[[:cntrl:]]*) echo 'supply the token; not probing'; exit 2 ;; esac
    set -- "$1" "$2" "$3" "$(if printf 'Authorization: Bearer %s\n' "$tok" \
      | curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 --cacert "$2" \
          -H @- -w '\nauth http=%{http_code} exit=%{exitcode} err=%{errormsg}\n' \
          "https://$1/api/v1/applications"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "$1" "$2" "$3" "${4##*$'\n'}" "${4%$'\n'*}"   # curl's exit status, then the response and its auth line
    printf '%s' "$5"
    case "$4:${5##*auth http=}" in
      0:200' '*)
        set -- "$1" "$2" "$3" "$4" "$5" "$(printf '%s' "${5%$'\n'auth http=*}" | python3 -I -c 'import json, sys; items = (lambda data: data.get("items", False) if isinstance(data, dict) else False)(json.load(sys.stdin)); sys.exit(12 if items is not None and not isinstance(items, list) else 10 if any(isinstance(item, dict) and isinstance(item.get("metadata"), dict) and item.get("metadata").get("name") == sys.argv[1] for item in items or ()) else 11)' "$3"; printf '%s' "$?")"   # the same parse and statuses as above
        case "$6" in
          10) echo "the token-bearing request was answered with 200 naming $3"; exit 0 ;;
          11|12) echo "the token-bearing request was answered with 200 but does not name $3, so the positive control failed; inconclusive"; exit 3 ;;
          *) echo "python3 exit $6: the token-bearing response could not be parsed as JSON, so the positive control failed; inconclusive"; exit 3 ;;
        esac ;;
      0:*) echo "the token-bearing request was not answered with 200, so the positive control failed; inconclusive"; exit 3 ;;
      *) echo "curl exit $4: the token-bearing request failed, so the positive control failed; inconclusive"; exit 3 ;;
    esac
  )
  case "$?:$4" in 0:*) ;; 1:*) set -- "$1" "$2" "$3" 1 ;; 2:0) set -- "$1" "$2" "$3" 2 ;; 2:*|*:1) ;; *) set -- "$1" "$2" "$3" 3 ;; esac   # fold the token part's status into the block's, ranked as above
  echo "block exit $4; the response bodies, the origin and gRPC/CLI repeats, and the argocd-cm and argocd-rbac-cm settings are not classified, so judge them yourself"
  exit "$4"
)
```

REASONED: following block; the bootstrap Secret check and cluster inventory, per the guide's cited Argo
CD getting started (initial admin secret), Argo CD Server allow-all ingress policy and Flux security
model entries; no Kubernetes cluster is available, so no listing was read. Run it where kubectl reaches
the cluster; its `ss` line speaks only for the node and network namespace it runs in. It records a
finding (1) when kubectl lists argocd-initial-admin-secret, whose presence the comment in the block reads
as retained bootstrap material, and treats kubectl's `(NotFound)` error as absence, which alone does not
prove the password changed. It records 3 when another kubectl error or a failed `sudo ss -tlnp` occurs,
including a Forbidden or a missing-CRD error, which this section reads as inconclusive; on a cluster
without the Gateway API CRDs the route listing can fail that way, so list `ingress -A` alone there and
read it. A missing `sudo` or `ss` gives 2 only when nothing else was recorded (an earlier finding stays 1 and an
earlier failure 3), and every listing is left for you to judge. Per the guide's cited sudo sudoers
manual, secure_path entry, where sudoers sets `secure_path`, sudo looks `ss` up in that path instead of
your PATH, so this block's `command -v ss` check can refuse although sudo would find `ss`, or pass and
then record 3 when sudo cannot run it. The block's earlier form, which did not check for `sudo`, was covered by the project's
gate suite's bash -n and ShellCheck 0.11.0 passes over every block. It was also covered by October 2026
stub runs with kubectl, sudo and ss stubbed: an absent Secret with every listing succeeding exited 0, a listed Secret
exited 1 (also when a later listing, `sudo` or `ss` failed), and a Forbidden or a failed listing, `sudo`
or `ss` exited 3. A missing `ss` alone exited 2, beside a listed Secret 1, and beside a Forbidden or a
failed listing 3. Those runs covered the earlier form. The current form, which also checks for `sudo`,
passed bash -n (Bash 5.3.9) and ShellCheck 0.11.0 -s bash with no diagnostics in December 2026 drafting
checks. In December 2026 stub runs with kubectl, sudo and ss stubbed, a missing `sudo` alone exited 2,
beside a listed Secret 1 and beside a Forbidden 3; a `sudo` that could not run `ss` exited 3, and `sudo`
and `ss` both working exited 0.

```bash
(                                       # the whole block in one subshell, so one exit status covers every command in it
  set +e                                # errexit off here, so a command that ends nonzero is folded into the status below instead of ending the block
  set -- 0                              # the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 2 (a part refused to run), which outranks 0
  # The bootstrap admin Secret should be gone once the password was rotated (its presence proves retained
  # bootstrap material; its absence alone does not prove the password changed). This prints no secret.
  set -- "$1" "$(if kubectl -n argocd get secret argocd-initial-admin-secret -o name 2>&1; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "${2##*$'\n'}" "${2%$'\n'*}"   # kubectl's exit status, then its output
  printf '%s\n' "$3"
  case "$2:$3" in
    0:*secret/argocd-initial-admin-secret*) echo "FINDING: argocd-initial-admin-secret is still present, so the bootstrap material is retained"; set -- 1 ;;
    0:*) echo "kubectl listed something other than argocd-initial-admin-secret; inconclusive"; set -- 3 ;;
    *'(NotFound)'*) echo "argocd-initial-admin-secret is absent; that alone does not prove the admin password changed" ;;
    *) echo "kubectl exit $2: the bootstrap Secret could not be read (a Forbidden is not the fixed state); inconclusive"; set -- 3 ;;
  esac
  # Network inventory: management access should have no external route. List Services, Ingresses, and
  # Gateway routes, not only the named Service, since another Service, a NodePort, or an HTTPRoute can
  # reach the same pods.
  kubectl -n argocd get svc -o wide ||
    { echo "kubectl exit $?: the argocd Service listing failed; inconclusive"; [ "$1" = 1 ] || set -- 3; }
  kubectl -n argocd get networkpolicy -o yaml ||
    { echo "kubectl exit $?: the argocd NetworkPolicy listing failed; inconclusive"; [ "$1" = 1 ] || set -- 3; }
  kubectl -n argocd get pods -o wide ||
    { echo "kubectl exit $?: the argocd pod listing failed; inconclusive"; [ "$1" = 1 ] || set -- 3; }
  kubectl -n flux-system get svc -o wide ||
    { echo "kubectl exit $?: the flux-system Service listing failed; inconclusive"; [ "$1" = 1 ] || set -- 3; }
  kubectl get ingress,httproute,grpcroute,tlsroute -A ||   # also check NodePort Services and host-network/hostPort pods
    { echo "kubectl exit $?: the route listing failed (a missing-CRD error is not the fixed state; without the Gateway API CRDs, list ingress -A alone and read it); inconclusive"; [ "$1" = 1 ] || set -- 3; }
  if ! command -v sudo > /dev/null; then
    echo "sudo is not installed here; not listing sockets"
    case "$1" in 0) set -- 2 ;; esac
  elif command -v ss > /dev/null; then
    sudo ss -tlnp ||   # speaks only for the node and network namespace it runs in, not the whole cluster
      { echo "sudo ss -tlnp exit $?: the listener inventory failed; inconclusive"; [ "$1" = 1 ] || set -- 3; }
  else
    echo "ss is not installed here; not listing sockets"
    case "$1" in 0) set -- 2 ;; esac
  fi
  echo "block exit $1; the Service, NetworkPolicy, pod and route listings and the listener table are not classified, so judge them yourself"
  exit "$1"
)
```

REASONED: internal socket and policy inventory and the run records of the repo-server metrics probe below, whose declaration is the paragraph after that block; local marking review (October 2026, Bash 5.3.9) ran bash -n and ShellCheck 0.11.0 -s bash with exit 0 and no diagnostics. With stubbed curl, placeholder, empty and invalid addresses printed 'supply the actual IPv4 pod address; not probing' (exit 2); shortened and wrong-marker assignments printed 'incomplete probe; not probing' (exit 2). The quoted-count and unquoted-$# control runs, with stubbed curl, IFS=0 and 20 values (marker plus 19), differed: the quoted count printed 'incomplete probe; not probing' (exit 2), while the unquoted-$# control reached the curl stub and printed 'stub curl' (exit 0). A valid fixture with stubbed curl printed 'stub curl' (exit 0). Those runs covered the block's earlier form, which took no pod role and ended with curl's own status. The current form is covered by the project's gate suite's bash -n and ShellCheck 0.11.0 passes over every block, and by October 2026 stub runs with curl stubbed. In those runs, at the monitoring pod HTTP 200 exited 0 and HTTP 403 or a timeout exited 3; at the unrelated pod HTTP 200 or 403 exited 1 and a timeout or refusal exited 3; a missing address, a missing or unknown pod role, a wrong marker, a shortened `set --` line and 20 values under IFS=0 each exited 2. A live repo-server stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available; a Kubernetes cluster with a supporting CNI, actual component sockets and authorized and unrelated pod vantages is also required. The base policy should return HTTP 200 metrics at both vantages; narrowed policy should return no HTTP response at the unrelated pod while the monitoring pod still returns metrics, per the guide's cited Argo CD Repo-server HTTP metrics and health mux and Argo CD Repo-server component selectors and metrics allowance entries. For internal isolation, inventory actual sockets in each component's network namespace with
`ss -tlnp`, including ports absent from container declarations. Review rendered policies and CNI
enforcement; a NetworkPolicy object's presence alone proves neither reachability nor denial.
The following probe is REASONED for the same missing isolation and cluster capabilities above. Run it inside an authorized monitoring pod and an unrelated pod in another
namespace, against the same actual repo-server pod IP. With the base metrics allowance, expect HTTP
200 and Prometheus metrics from both. After narrowing the allowance, expect no HTTP response from
the unrelated pod while the monitoring pod still receives those metrics. A timeout alone, a missing
curl binary, or a failed positive control is inconclusive. Put monitoring or unrelated on the block's
`set --` line for the pod it runs in. At the monitoring pod it exits 0 for HTTP 200 and 3 otherwise; at
the unrelated pod it exits 1 for any HTTP response and 3 for none, never 0, because no answer there is
the narrowed result only beside a monitoring-pod run that exits 0. The pinned repo-server mux and
NetworkPolicy below supply the exposed-state basis.

```bash
(                                       # a subshell, so the exits below end only the subshell
  set -- secureconfig-probe REPLACE_WITH_REPO_SERVER_POD_IP REPLACE_WITH_monitoring_OR_unrelated   # the pod's IPv4 address, then monitoring or unrelated for the pod this runs in
  [ "${1-}" = secureconfig-probe ] || { echo 'incomplete probe; not probing'; exit 2; }
  [ "$#" -eq 3 ] || { echo 'incomplete probe; not probing'; exit 2; }
  shift
  case "${1-}" in
    ''|*REPLACE_WITH*|*[!0123456789.]*) echo 'supply the actual IPv4 pod address; not probing'; exit 2 ;;
  esac
  case "$2" in
    monitoring|unrelated) ;;
    *) echo 'supply monitoring or unrelated for the pod this runs in; not probing'; exit 2 ;;
  esac
  set -- "$1" "$2" "$(if curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
    -w '\nhttp=%{http_code} exit=%{exitcode} err=%{errormsg}\n' "http://$1:8084/metrics"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "${3##*$'\n'}" "${3%$'\n'*}"   # curl's exit status, then the response and its http= line
  printf '%s' "$4"
  case "$2:$3:${4##*http=}" in
    monitoring:0:200' '*) echo "the monitoring pod received HTTP 200"; set -- 0 ;;
    monitoring:*) echo "the monitoring pod did not receive HTTP 200, so the positive control failed; inconclusive"; set -- 3 ;;
    unrelated:0:*) echo "FINDING: the unrelated pod received an HTTP response, so the metrics allowance still admits it"; set -- 1 ;;
    unrelated:7:*|unrelated:28:*) echo "no HTTP response at the unrelated pod: the narrowed result only beside a monitoring-pod run of this block that exits 0, and a timeout alone is inconclusive, so this pod never exits 0 here"; set -- 3 ;;
    *) echo "curl exit $3: the request failed before any HTTP response; inconclusive"; set -- 3 ;;
  esac
  echo "block exit $1; the response body is not classified, so read it for Prometheus metrics yourself"
  exit "$1"
)
```

REASONED: preceding block; the preceding repo-server guard and this server metrics and profiler comparison; local marking review (October 2026, Bash 5.3.9) ran bash -n and ShellCheck 0.11.0 -s bash on the guard's earlier form with exit 0 and no diagnostics, and that form's stubbed curl and rejection results, with the current form's checks, are recorded in the preceding paragraph. A live Argo CD server stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available; a Kubernetes cluster with a supporting CNI, the mounted profiler file, and monitoring and unrelated pod vantages is also required. Base metrics should return HTTP 200 at both vantages; narrowed policy should yield no HTTP response at the unrelated pod while the monitoring pod still receives metrics. From the allowed pod the profiler should return 401 disabled, 200 for exact true, and 401 for true plus newline, with metrics still answering. The allowed pod's expected profiler and metrics results are stated per the guide's cited Argo CD Repo-server component selectors and metrics allowance, Argo CD Server unauthenticated HTTP metrics mux and profiler registration, Argo CD Server allow-all ingress policy, and Argo CD Profiler paths and exact file-content gate entries. For server metrics, repeat the guarded pod-IP probe above with the actual server pod IP and
port `8083`, keeping `/metrics`. This check is also REASONED for the missing isolated network
namespace and Kubernetes cluster. Before narrowing the server's allow-all policy,
expect HTTP 200 and Prometheus metrics without credentials from both pods; afterwards only the
authorized monitoring pod should receive them. From that allowed pod, repeat with
`/debug/pprof/cmdline`: expect `401` with profiling disabled, then HTTP 200 and the process command
line when the mounted file contains exactly `true`. In an isolated demonstration, confirm that
`true` followed by a newline returns `401` again. Keep `/metrics` as the positive control throughout;
a failed control is inconclusive. The block's status classifies `/metrics` only: for the profiler path,
read the printed `http=` code yourself, since a `401` there is the expected disabled result rather than
a failed control. Return profiling to disabled after the demonstration. The pinned
metrics mux, profiler wrapper and server NetworkPolicy below distinguish these states.

REASONED: the paired Argo CD `401` reading for the Argo CD API block earlier in this section, the Flux receiver checks
for the block below, the receiver status and rejection reading and the pass criteria of the guarded checks, per the
guide's cited Argo CD anonymous-access and RBAC entries, Flux notification Receivers entry and Python HMAC entries.
The paste-alone warning follows CONTRIBUTING rule 7's `read` exception. No live Argo CD or Flux installation is
available, so no status, rejection, receiver response or reconciliation
was observed. During marking review (October 2026) the Flux block passed bash -n under bash 5.3.9 and
ShellCheck 0.11.0 without diagnostics.
In a scratch-local review, the block ran from a file with curl and python3 stubbed, no network
and a pseudo-terminal. Unchanged placeholders and substituted dummy inputs each printed
'stub curl' twice (exit 0); an empty secret printed 'supply the HMAC secret; not probing'
(exit 2); readonly hmac and readonly sig each printed
'a readonly hmac or sig is set in this shell; not probing' (exit 2); readonly IFS printed
'a readonly IFS is set in this shell; not probing' (exit 2). The python3 stub supplied a fixed
signature, so the HMAC computation is not verified. In the local marking review, a python3 stub exiting 1 and one printing no output each printed 'signature generation failed; not probing' (exit 2). With no readable /dev/tty, stdout was empty and Bash printed `<fixture path>: line 16: /dev/tty: No such device or address` on stderr (exit 2). The stub outputs do not verify receiver
authorization or reconciliation; the live comparison remains rejection without a signature
versus acceptance and reconciliation with a valid signature over the same body.
The marking and scratch-local reviews above covered the Flux block's earlier form, which named
flux-webhook.example.com in its `url` assignment and ended with the signed request's own curl status.
The block now takes the receiver's host and its path after `/hook/` on a guarded `set --` line, checked
before the secret prompt, that refuses an unsubstituted value and example.com, example.net, example.org
and their subdomains. It records a finding (1) when the unsigned request is accepted with a 2xx, reads a
4xx or 5xx answer to it as a rejection, and records 3 when a request fails, the unsigned answer is
anything else, or the signed request is not accepted with a 2xx. A failed prompt read or signature now
exits 3 rather than 2. October 2026 stub runs under bash 5.3.9 with curl stubbed, the real python3
signing and the secret typed at a pseudo-terminal covered that form while its reserved-name check
lowercased the host with `tr`. In those runs an unsigned
401 or 500 beside a signed 200 exited 0, and the stub received the body on stdin and the expected HMAC
header. An unsigned 200 exited 1, also when the signed request failed; an unsigned 302 or curl failure,
a signed 401, a failing or silent python3 and no readable /dev/tty exited 3; and an empty secret, a
readonly hmac or IFS and each `set --` refusal exited 2. The form before the signer gained `python3 -I` instead matches reserved
names in any letter case through bash's `nocasematch` option, and was covered by the project's gate
suite's bash -n and ShellCheck 0.11.0 passes over every block, and by November 2026 stub runs under bash
5.3.9 with curl stubbed and no network. In those runs eight reserved names in lower, upper and mixed
case, bare and as subdomains, each exited 2 with the reserved-name message before the secret prompt;
two reserved names in upper or mixed case also did with `tr` absent from PATH, and under an inherited
`nocasematch`, readonly and `declare -i` variables, or `set -e`, and a host outside those names reached
the secret prompt. Under dash, which lacks bash's `shopt`, stub runs of that form refused
reserved and other host names alike with status 2 and its message that the block needs bash, before the
secret prompt.
No stub or live run has covered the block since its signer gained `python3 -I`.
Read the receiver's status without printing the default table, full status, condition messages, or
`.status.webhookPath` (status messages can carry the generated path, itself a capability for a `generic`
receiver): select the name and the Ready condition explicitly. The rejection status is type- and
version-dependent, so read it as rejected rather than a fixed code. A malformed-payload error or a
proxy-only rejection is inconclusive; repeat against the receiver origin from an authorized location.
Because these checks discriminate on a response rather than on silence, an unsubstituted value cannot
read as a pass; the guarded `set --` lines in the Argo CD and Flux blocks refuse an unsubstituted host
and keep the requests off reserved example hosts. A bare reachability probe of your own public address,
whose pass is nothing answering, needs the guarded-subshell form for a further reason: an unsubstituted
address could otherwise time out and read as closed.
A bare `401` proves less than it looks: a fronting authentication proxy can return it while the
underlying `users.anonymous.enabled` is still on, so pair the probe with an authenticated request
through the same route that should succeed, and read the anonymous and `policy.default` settings from
`argocd-cm`/`argocd-rbac-cm` directly. For Flux, test the webhook with an **unauthenticated** request, not merely an unsigned body, since a valid
`X-Gitlab-Token` or OIDC token authenticates without a signature. Paste the receiver's HMAC secret alone at the
block's hidden prompt: a multi-line paste leaves every line after the first for your shell to run.
For a `generic-hmac` receiver the
signature is `X-Signature: sha256=<hex HMAC of the exact body under the receiver's secret>`; send identical
bytes without it (must be rejected) and then with it (must be accepted and trigger the reconciliation):

```bash
# Read the HMAC key without echo.
# Python's hmac reads the key from stdin; only the non-secret request body is passed in argv.
# The hidden prompt keeps the key out of shell history and set +x keeps it out of set -x tracing.
# Stdin closes the argv channel only: the account owner and root can still read the key in the
# subshell and python3.
# The signature, a replayable HMAC for that exact body, goes to curl on stdin as a header line (-H @-)
# and the fixed, non-secret body as an argument. Stdin closes the argv channel only: the account owner
# and root can still read the signature in the subshell and curl.
(                                       # one subshell, so one exit status covers both requests
  trap - DEBUG RETURN ERR  # assumes a clean shell (CONTRIBUTING rule 7): no inherited DEBUG trap, extdebug, function or alias
  set +x +a +e
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_RECEIVER_HOST' 'REPLACE_WITH_RECEIVER_PATH'   # the public host name the Flux receiver is served on, no scheme, user name, port, path, query, fragment, percent sign or trailing dot, then the receiver's path after /hook/: replace inside the quotes, keeping them
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 2 ] || { echo "the set -- line needs exactly 2 values; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    ""|*REPLACE_WITH_*|*/*|*:*|*.|*[@?%]*|*'#'*|*[[:space:][:cntrl:]]*) echo "substitute the receiver's public host name (no scheme, user name, port, path, query, fragment, percent sign or trailing dot) inside the quotes on the set -- line above; not probing"; exit 2 ;;
  esac
  shopt -s nocasematch || { echo "this block needs bash; run it in bash; not probing"; exit 2; }   # host names ignore letter case, so this case matches them in any case through a bash option, not an outside command that could fail
  case "$1" in
    example.com|example.net|example.org|*.example.com|*.example.net|*.example.org) echo "example.com, example.net, example.org and their subdomains are not your deployment: substitute your own host name on the set -- line above; not probing"; exit 2 ;;
  esac
  shopt -u nocasematch   # every match below compares letter case exactly again
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the receiver path, value 2, which its own case refuses with a slash, query, fragment or percent sign and which goes only after /hook/ in the URL path, after the guarded host
  case "$2" in
    ""|*REPLACE_WITH_*|*/*|*[?%]*|*'#'*|*[[:space:][:cntrl:]]*) echo "substitute the receiver's path after /hook/ (no slash, query, fragment or percent sign) inside the quotes on the set -- line above; not probing"; exit 2 ;;
  esac
  { unset -n hmac && unset -v hmac; } 2>/dev/null ||
    { echo 'a readonly hmac is set in this shell; not probing'; exit 2; }
  { unset -n IFS; } 2>/dev/null || { echo 'a readonly IFS is set in this shell; not probing'; exit 2; }
  IFS= read -r -s -p 'receiver HMAC secret: ' hmac < /dev/tty || { echo 'the hidden prompt could not read the HMAC secret; inconclusive'; exit 3; }; echo
  [ -n "$hmac" ] || { echo 'supply the HMAC secret; not probing'; exit 2; }
  set -- "$1" "$2" '{"ref":"refs/heads/main"}'   # the fixed, non-secret request body
  set -- "$1" "$2" "$3" "$(set -o pipefail; if printf '%s' "$hmac" | python3 -I -c \
    'import hmac, sys; print(hmac.new(sys.stdin.buffer.read(), sys.argv[1].encode(), "sha256").hexdigest())' "$3"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "$3" "${4%$'\n'*}" "${4##*$'\n'}"   # the signature with Python's newline, then the signer's exit status
  [ "$5" = 0 ] || { echo 'signature generation failed; not probing'; exit 3; }
  set -- "$1" "$2" "$3" "${4%$'\n'}" 0  # the signature, then the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 0
  [ -n "$4" ] || { echo 'signature generation failed; not probing'; exit 3; }
  set -- "$1" "$2" "$3" "$4" "$5" "$(if printf '%s' "$3" | curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
    -X POST --data-binary @- -w '\nno-sig http=%{http_code}\n' "https://$1/hook/$2"; then printf '\n0'; else printf '\n%s' "$?"; fi)"   # expect rejected
  set -- "$1" "$2" "$3" "$4" "$5" "${6##*$'\n'}" "${6%$'\n'*}"   # curl's exit status, then the response and its no-sig line
  printf '%s' "$7"
  case "$6:${7##*no-sig http=}" in
    0:2??*) echo "FINDING: the receiver accepted the body without a signature"; set -- "$1" "$2" "$3" "$4" 1 ;;
    0:4??*|0:5??*) echo "the unsigned request was rejected; read it as rejected rather than as a fixed code" ;;
    0:*) echo "the unsigned request was answered with neither acceptance nor a 4xx or 5xx rejection; inconclusive"; set -- "$1" "$2" "$3" "$4" 3 ;;
    *) echo "curl exit $6: the unsigned request failed; inconclusive"; set -- "$1" "$2" "$3" "$4" 3 ;;
  esac
  set -- "$1" "$2" "$3" "$4" "$5" "$(if printf 'X-Signature: sha256=%s\n' "$4" | curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
    -X POST --data-binary "$3" -H @- -w '\nsigned http=%{http_code}\n' "https://$1/hook/$2"; then printf '\n0'; else printf '\n%s' "$?"; fi)"   # expect accepted
  set -- "$1" "$2" "$3" "$4" "$5" "${6##*$'\n'}" "${6%$'\n'*}"   # curl's exit status, then the response and its signed line
  printf '%s' "$7"
  case "$6:${7##*signed http=}" in
    0:2??*) echo "the signed request was accepted; confirm the reconciliation it should trigger" ;;
    0:*) echo "the signed request was not accepted with a 2xx, so the positive control failed; inconclusive"; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
    *) echo "curl exit $6: the signed request failed, so the positive control failed; inconclusive"; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
  esac
  echo "block exit $5; the response bodies, the reconciliation the signed request should trigger, and whether a rejection came from the receiver or a proxy are not classified, so judge them yourself"
  exit "$5"
)
```

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- Python HMAC calculation and binary stdin: https://docs.python.org/3/library/hmac.html and https://docs.python.org/3/library/sys.html#sys.stdin
- [curl curl-8_14_1 custom headers (checked October 2026)](https://raw.githubusercontent.com/curl/curl/curl-8_14_1/docs/cmdline-opts/header.md).
- curl curl-8_14_1 (checked October 2026): [--data-binary posts data exactly as specified, with newlines and carriage returns preserved and @- reading stdin (4-32)](https://github.com/curl/curl/blob/curl-8_14_1/docs/cmdline-opts/data-binary.md#L4-L32); [--data sends a POST request and strips carriage returns and newlines from @file input (4-49)](https://github.com/curl/curl/blob/curl-8_14_1/docs/cmdline-opts/data.md#L4-L49).

Argo CD source claims below were checked offline in December 2026 at v3.6.7, commit
`803c55c4f03d8800ec228b9c24dd302c23df2ec1`, except items that name v3.5.3 (commit `c9c369efcc5b2a0bd720803f8d14a1c3eaddf579`) or v3.5.13 (commit `f06be9c84754e68044daa1c816a003d127739643`). Dex v2.46.1 and v2.45.1 source were checked offline in December 2026. Argo CD v3.6.7 deploys Dex v2.46.0 and Redis 8.10.1; Redis 8.10.1 was read at the lines linked below, and Dex v2.46.0 through v2.46.1 plus the comparison of the two tags. Argo CD v3.5.3 and v3.5.13 deploy Dex v2.45.1 and Redis 8.2.3. No v2.46.1 image was read. Dex v2.45.1, Redis 8.2.3, docker-library-redis v8.2.3 (commit `bcbc692165ce2241e194035041c5b5e01d2e1a5f`) and Docker Official Images' `library/redis` file (official-images commits `1ff8d41b352de957628be66246d3af2996948c75` and `f80a67f648fe5f70e6708772537c48237dfbe39b`) and README (commit `326d6f326e8ed6ea7b66fcc53c6b78dd22334a2d`) were checked offline in October 2026. So were go-grpc-middleware v2.3.3 (commit `390bcef25adebe4b0c7dbb365230c0a856737afe`), go-grpc-middleware providers/prometheus v1.1.0 (read in the module tree extracted from its downloaded zip; commit `53040665d19bab33e444905822557433511bb981`, to which its tag peeled in a clone made for this guide on 23 October 2026) and grpc-go v1.81.1 (commit `caf0772c2bcb8bc15d43eb53448e921f34f0b7e8`). The go-grpc-middleware, providers/prometheus and grpc-go versions are the ones Argo CD v3.5.3's `go.mod` pins. Argo CD v3.6.7 pins go-grpc-middleware v2.3.4 and grpc-go v1.84.0. Argo CD v3.5.3's `go.sum` lines for all three match the `Sum` and `GoModSum` hashes a `go mod download` run for this guide on 23 October 2026 (go1.26.5, GOPROXY `proxy.golang.org`, GOSUMDB `sum.golang.org`) recorded over the downloaded module zips. On the same day, `diff -rq` reported no file whose contents differ between each module tree extracted from those zips and a clone of its tag at the commit above (for providers/prometheus, the clone's `providers/prometheus` module directory). In this guide's source reading, each path on one side only is, or holds only, a nested module directory with its own `go.mod`, which the go command leaves out of a module zip, or is the providers/prometheus zip's `LICENSE`, which the go command copies from the repository root into a subdirectory module with none (byte-identical to the root file in a comparison made for this change). That compares file contents per path; it does not recompute the `h1:` hashes from the git trees and says nothing about other tags or file modes. Retained readthedocs links provide operational guidance;
they were not rechecked online. For the Argo CD ones, the v3.5.3 and v3.6.7 documentation trees were compared offline in December 2026. Remaining source limits are identified above. The `redis:8.2.3-alpine` index that ECR and Docker Hub served (`sha256:08ad0b1d280850169a790dba1393ff7a90aef951fc19632cf4d3ce4f78e679ba`), the `ghcr.io/dexidp/dex:v2.45.1` index (`sha256:8499afd690c437f52301efd2b05b2455da5bd2dfc20332cd697dc9937f808462`), that digest's `cosign` signature tag and referrers lookups, and GitHub's attestation for it were read as data on 2026-10-24. No image was pulled or run. As verification reading dated 2026-10-24, gh 2.101.0's `gh attestation verify` verified that attestation's Sigstore bundle; the Dex prose above says what that does and does not show.

- Application-controller metrics port handoff: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/cmd/argocd-application-controller/commands/argocd_application_controller.go#L191-L208
- Application-controller metrics flag: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/cmd/argocd-application-controller/commands/argocd_application_controller.go#L265-L266
- Application-controller hardcoded metrics bind host: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/controller/appcontroller.go#L293-L295
- Application-controller metrics server start: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/controller/appcontroller.go#L969
- Application-controller metrics, file-gated pprof and health mux and HTTP server: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/controller/metrics/metrics.go#L194-L229
- Repo-server TLS and client CA setup: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/reposerver/server.go#L49-L85
- Repo-server gRPC interceptor chain and registration: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/reposerver/server.go#L94-L150
- Repo-server request-derived Helm repository PermissionDenied: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/reposerver/repository/repository.go#L1424-L1440
- Repo-server repository service fields, with no authenticator or enforcer: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/reposerver/repository/repository.go#L93-L112
- Repo-server ListRefs handler, which discards its call context: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/reposerver/repository/repository.go#L241-L268
- Repo-server GenerateManifest handler: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/reposerver/repository/repository.go#L652-L739
- Repo-server certificate fallback: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/util/tls/tls.go#L477-L555
- Dex image tag: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/dex/argocd-dex-server-deployment.yaml#L38-L43
- Dex gRPC configuration field and JSON tag (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/cmd/dex/config.go#L382-L392
- Dex gRPC TLS options (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/cmd/dex/serve.go#L166-L214
- Dex gRPC listener, missing-client-CA warning and registration (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/cmd/dex/serve.go#L600-L631
- Dex API constructor (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/server/apiserver/api.go#L22-L50
- Dex API GetClient secret response and CreateClient (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/server/apiserver/clients.go#L12-L77
- Dex API client update, delete and list handlers (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/server/apiserver/clients.go#L79-L169
- Dex API connector handlers and their feature flag check (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/server/apiserver/connectors.go#L16-L186
- Dex API user identity handlers and their feature flag check (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/server/apiserver/identities.go#L39-L151
- Dex API MFA handlers and their feature flag check (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/server/apiserver/mfa.go#L68-L195
- Dex API session fields, including user ID, IP address and user agent (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/server/apiserver/sessions.go#L13-L40
- Dex API session get, list and delete handlers and their feature flag check (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/server/apiserver/sessions.go#L42-L129
- Dex API session termination by connector and by user, its token revocation and back-channel notices, and their feature flag check (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/server/apiserver/sessions.go#L131-L197
- Dex API consent revocation and its feature flag check (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/server/apiserver/sessions.go#L199-L230
- Dex API password handlers, which check no feature flag (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/server/apiserver/passwords.go#L16-L179
- Dex API refresh token handlers and the session revocation helper (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/server/apiserver/refresh.go#L11-L108
- Dex refresh token revocation, best-effort with logged errors (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/server/tokens/refresh_store.go#L274-L326
- Dex back-channel logout notifier and its delivery failures (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/server/backchannel/backchannel.go#L70-L159
- Dex server setting its back-channel notifier (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/server/server.go#L108-L114
- Dex v2.46.0 release notes, which list the gRPC API for sessions before v2.46.1 (checked December 2026): https://github.com/dexidp/dex/releases/tag/v2.46.0
- Dex v2.46.0 compared with v2.46.1, only the Dockerfile differs (checked December 2026): https://github.com/dexidp/dex/compare/v2.46.0...v2.46.1
- Redis 8.10.1 default bind addresses (checked December 2026): https://github.com/redis/redis/blob/8.10.1/src/server.h#L139
- Redis 8.10.1 argument copy at start-up (checked December 2026): https://github.com/redis/redis/blob/8.10.1/src/server.c#L8096-L8134
- Redis 8.10.1 title update before listener initialization (checked December 2026): https://github.com/redis/redis/blob/8.10.1/src/server.c#L8323-L8339
- Redis 8.10.1 process title setter (checked December 2026): https://github.com/redis/redis/blob/8.10.1/src/server.c#L7877-L7890
- Redis 8.10.1 protected-mode and set-proc-title defaults (checked December 2026): https://github.com/redis/redis/blob/8.10.1/src/config.c#L3293-L3298
- Redis 8.10.1 environment rebuild and argument-area overwrite (checked December 2026): https://github.com/redis/redis/blob/8.10.1/src/setproctitle.c#L87-L316
- docker-library-redis 3b10654333bfc145b9eeed55c4bf495a81ac8ec0 (tag v8.10.1), protected mode patched off (checked December 2026): https://github.com/redis/docker-library-redis/blob/3b10654333bfc145b9eeed55c4bf495a81ac8ec0/alpine/Dockerfile#L82-L87
- docker-library-redis 3b10654333bfc145b9eeed55c4bf495a81ac8ec0 (tag v8.10.1), entrypoint module loading (checked December 2026): https://github.com/redis/docker-library-redis/blob/3b10654333bfc145b9eeed55c4bf495a81ac8ec0/alpine/docker-entrypoint.sh#L150-L184
- go-grpc-middleware v2.3.4 auth override interface, unchanged from v2.3.3 (checked December 2026): https://github.com/grpc-ecosystem/go-grpc-middleware/blob/v2.3.4/interceptors/auth/auth.go#L26-L50
- grpc-go v1.84.0 registration wraps each unary method (checked December 2026): https://github.com/grpc/grpc-go/blob/v1.84.0/server.go#L805-L815
- grpc-go v1.84.0 unary interceptor chain (checked December 2026): https://github.com/grpc/grpc-go/blob/v1.84.0/server.go#L1207-L1241
- grpc-go v1.84.0 unary wrapper passes the implementation and the combined interceptor (checked December 2026): https://github.com/grpc/grpc-go/blob/v1.84.0/server.go#L1278-L1290
- grpc-go v1.84.0 dispatch passes the registered implementation (checked December 2026): https://github.com/grpc/grpc-go/blob/v1.84.0/server.go#L1440-L1450
- Dex feature flag declarations, among them `api_connectors_crud` at L13 and `api_sessions_identities_crud` at L29 (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/pkg/featureflags/set.go#L12-L29
- Dex feature flag environment variable name and lookup (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/pkg/featureflags/flag.go#L14-L22
- Dex static client loading and storage wrapper (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/cmd/dex/serve.go#L224-L250
- Dex server storage handoff (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/cmd/dex/serve.go#L387
- Dex static client lookup (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/storage/static.go#L25-L39
- Dex release workflow tag trigger (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/.github/workflows/release.yaml#L3-L15
- Dex image checkout, name and tag rules (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/.github/workflows/artifacts.yaml#L52-L91
- Dex image build from the checked-out tree (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/.github/workflows/artifacts.yaml#L126-L142
- Dex release job calling the artifacts workflow with `publish: true` and attestation, package and OIDC token write permissions (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/.github/workflows/release.yaml#L10-L24
- Dex image push only when publishing (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/.github/workflows/artifacts.yaml#L103-L109
- Dex `cosign sign` of the pushed `ghcr.io` image digest with the GitHub OIDC token (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/.github/workflows/artifacts.yaml#L145-L148
- Dex build provenance attestation pushed for the `ghcr.io` image digest (checked December 2026): https://github.com/dexidp/dex/blob/v2.46.1/.github/workflows/artifacts.yaml#L206-L212
- Dex v2.45.1 gRPC configuration field and JSON tag, in the release Argo CD v3.5.3 and v3.5.13 deploy (checked December 2026): https://github.com/dexidp/dex/blob/v2.45.1/cmd/dex/config.go#L255-L265
- Dex v2.45.1 gRPC TLS options (checked December 2026): https://github.com/dexidp/dex/blob/v2.45.1/cmd/dex/serve.go#L151-L199
- Dex v2.45.1 static client loading and storage wrapper (checked December 2026): https://github.com/dexidp/dex/blob/v2.45.1/cmd/dex/serve.go#L209-L235
- Dex v2.45.1 server storage handoff (checked December 2026): https://github.com/dexidp/dex/blob/v2.45.1/cmd/dex/serve.go#L363
- Dex v2.45.1 static client lookup (checked December 2026): https://github.com/dexidp/dex/blob/v2.45.1/storage/static.go#L25-L39
- Dex v2.45.1 gRPC listener and API registration (checked December 2026): https://github.com/dexidp/dex/blob/v2.45.1/cmd/dex/serve.go#L553-L563
- Dex v2.45.1 API constructor, GetClient secret response and CreateClient (checked December 2026): https://github.com/dexidp/dex/blob/v2.45.1/server/api.go#L34-L104
- Dex v2.45.1 password and refresh token handlers, which check no feature flag (checked December 2026): https://github.com/dexidp/dex/blob/v2.45.1/server/api.go#L189-L431
- Dex v2.45.1 release workflow tag trigger and release job calling the artifacts workflow with `publish: true` (checked December 2026): https://github.com/dexidp/dex/blob/v2.45.1/.github/workflows/release.yaml#L3-L24
- Dex v2.45.1 image checkout, name and tag rules (checked December 2026): https://github.com/dexidp/dex/blob/v2.45.1/.github/workflows/artifacts.yaml#L52-L91
- Dex v2.45.1 image push only when publishing (checked December 2026): https://github.com/dexidp/dex/blob/v2.45.1/.github/workflows/artifacts.yaml#L103-L109
- Dex v2.45.1 image build and `cosign sign` of the pushed `ghcr.io` image digest (checked December 2026): https://github.com/dexidp/dex/blob/v2.45.1/.github/workflows/artifacts.yaml#L126-L148
- Dex v2.45.1 build provenance attestation for the `ghcr.io` image digest (checked December 2026): https://github.com/dexidp/dex/blob/v2.45.1/.github/workflows/artifacts.yaml#L206-L212
- Redis initial password implementation: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/cmd/argocd/commands/admin/redis_initial_password.go#L21-L88
- Redis image protected-mode patch: https://github.com/redis/docker-library-redis/blob/bcbc692165ce2241e194035041c5b5e01d2e1a5f/alpine/Dockerfile#L81-L87
- Redis image entrypoint and command: https://github.com/redis/docker-library-redis/blob/bcbc692165ce2241e194035041c5b5e01d2e1a5f/alpine/Dockerfile#L151-L154
- Redis entrypoint argument handling: https://github.com/redis/docker-library-redis/blob/bcbc692165ce2241e194035041c5b5e01d2e1a5f/alpine/docker-entrypoint.sh#L93-L111
- Redis entrypoint module loading with `--loadmodule` and its final `exec` (checked November 2026): https://github.com/redis/docker-library-redis/blob/bcbc692165ce2241e194035041c5b5e01d2e1a5f/alpine/docker-entrypoint.sh#L150-L184
- Docker Official Images `redis:8.2.3-alpine` stanza and `GitRepo` (official-images commit 1ff8d41b352de957628be66246d3af2996948c75, which added the tag; checked October 2026): https://github.com/docker-library/official-images/blob/1ff8d41b352de957628be66246d3af2996948c75/library/redis#L7-L19
- Docker Official Images last revision listing `redis:8.2.3-alpine`, with the same `GitCommit` as at official-images commit 1ff8d41b352de957628be66246d3af2996948c75 (checked October 2026): https://github.com/docker-library/official-images/blob/f80a67f648fe5f70e6708772537c48237dfbe39b/library/redis#L39-L43
- Docker Official Images README (official-images commit 326d6f326e8ed6ea7b66fcc53c6b78dd22334a2d; checked October 2026) on library-file tags being built only through a library-file update or a base-image update, and removed tags staying on Docker Hub unmaintained: https://github.com/docker-library/official-images/blob/326d6f326e8ed6ea7b66fcc53c6b78dd22334a2d/README.md#L369
- Docker Official Images README (official-images commit 326d6f326e8ed6ea7b66fcc53c6b78dd22334a2d; checked October 2026) on Bashbrew fetching `GitRepo` at `GitCommit` and naming tags after the library file: https://github.com/docker-library/official-images/blob/326d6f326e8ed6ea7b66fcc53c6b78dd22334a2d/README.md#L413-L415
- Redis default bind addresses: https://github.com/redis/redis/blob/8.2.3/src/server.h#L142-L143
- Redis default bind initialization: https://github.com/redis/redis/blob/8.2.3/src/server.c#L2199-L2221
- Redis TCP listener bind handoff: https://github.com/redis/redis/blob/8.2.3/src/server.c#L2983-L2996
- Redis optional bind prefix handling: https://github.com/redis/redis/blob/8.2.3/src/server.c#L2638-L2673
- Redis argument copy and title initialization at start-up: https://github.com/redis/redis/blob/8.2.3/src/server.c#L7369-L7408
- Redis title update before listener initialization: https://github.com/redis/redis/blob/8.2.3/src/server.c#L7593-L7607
- Redis process title setter: https://github.com/redis/redis/blob/8.2.3/src/server.c#L7172-L7184
- Redis argument copy and argument-area overwrite: https://github.com/redis/redis/blob/8.2.3/src/setproctitle.c#L164-L316
- Redis environment clearing and rebuild through `setenv()` before the title overwrite: https://github.com/redis/redis/blob/8.2.3/src/setproctitle.c#L87-L161
- Redis glibc detection defining `HAVE_CLEARENV` for the environment rebuild: https://github.com/redis/redis/blob/8.2.3/src/setproctitle.c#L53-L55
- Redis Linux title replacement build switch: https://github.com/redis/redis/blob/8.2.3/src/config.h#L199-L204
- Redis set-proc-title default: https://github.com/redis/redis/blob/8.2.3/src/config.c#L3088
- RBAC default role storage and enforcement handoff: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/util/rbac/rbac.go#L316-L348
- RBAC policy ConfigMap key names (`policy.default`): https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/util/rbac/rbac.go#L35-L42
- RBAC ConfigMap loader: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/util/rbac/rbac.go#L456-L469
- RBAC default-role value: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/util/rbac/rbac.go#L552-L560
- RBAC default-role enforcement: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/util/rbac/rbac.go#L401-L427
- RBAC enforcer construction in argocd-server: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L351-L360
- RBAC policy loader start in argocd-server: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L675-L676
- RBAC policy loader callback in argocd-server: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L908-L923
- argocd-server gRPC authentication interceptors: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L987-L1011
- argocd-server v3.5.3 bug21955 workaround interceptor, first in the unary chain, discarding its `*grpc.UnaryServerInfo` parameter. That it comes first in that chain is this guide's source assessment, nothing built or run, for Argo CD c9c369ef's linux/amd64 default-tag package graph with cgo on and test-only imports excluded, in which no package calls grpc-go's global server options hook. The argocd-server bug21955 workaround interceptor sources: https://github.com/argoproj/argo-cd/blob/c9c369efcc5b2a0bd720803f8d14a1c3eaddf579/server/server.go#L1715 and https://github.com/argoproj/argo-cd/blob/c9c369efcc5b2a0bd720803f8d14a1c3eaddf579/server/server.go#L973-L974
- argocd-server v3.6.7 bug21955 workaround interceptor, discarding its `*grpc.UnaryServerInfo` parameter: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L1779
- argocd-server v3.6.7 unary interceptor chain order: the bug21955 workaround, then logging, then metrics, then auth: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L999-L1011
- argocd-server v3.6.7 health service authentication override, which returns the context unchecked: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L932-L940
- argocd-server v3.6.7 health service registration: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L1015-L1016
- argocd-server v3.5.13 health service authentication override: https://github.com/argoproj/argo-cd/blob/f06be9c84754e68044daa1c816a003d127739643/server/server.go#L916-L924
- argocd-server v3.5.13 health service registration: https://github.com/argoproj/argo-cd/blob/f06be9c84754e68044daa1c816a003d127739643/server/server.go#L999-L1000
- argocd-server API services receiving the enforcer: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L1055-L1117
- argocd-server gRPC service registration: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L1018-L1030
- argocd-server service set types, including `*session.Server`, `*settings.Server` and `*version.Server`: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L1038-L1053
- argocd-server call authentication and claims context: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L1590-L1629
- argocd-server session service authentication override: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/session/session.go#L99-L107
- argocd-server version service authentication override: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/version/version.go#L75-L82
- argocd-server settings service authentication override for Get: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/settings/settings.go#L199-L208
- argocd-server import of the `go-grpc-middleware/v2` auth interceptors: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L37
- Argo CD v3.5.3 `go.mod` pin of `go-grpc-middleware/v2` at v2.3.3 (its `go.sum` lines match the recorded download hashes): https://github.com/argoproj/argo-cd/blob/c9c369efcc5b2a0bd720803f8d14a1c3eaddf579/go.mod#L69
- Argo CD v3.5.3 `go.mod` pin of `go-grpc-middleware/providers/prometheus` at v1.1.0 (its `go.sum` lines match the recorded download hashes): https://github.com/argoproj/argo-cd/blob/c9c369efcc5b2a0bd720803f8d14a1c3eaddf579/go.mod#L68
- Argo CD v3.5.3 `go.sum` entries for go-grpc-middleware providers/prometheus v1.1.0 and go-grpc-middleware/v2 v2.3.3, matching the recorded download hashes: https://github.com/argoproj/argo-cd/blob/c9c369efcc5b2a0bd720803f8d14a1c3eaddf579/go.sum#L521-L524
- go-grpc-middleware v2.3.3 (commit 390bcef25adebe4b0c7dbb365230c0a856737afe; checked October 2026) override interface and unary auth interceptor calling a service's `AuthFuncOverride` in place of the default function: https://github.com/grpc-ecosystem/go-grpc-middleware/blob/v2.3.3/interceptors/auth/auth.go#L26-L50
- go-grpc-middleware v2.3.3 (commit 390bcef25adebe4b0c7dbb365230c0a856737afe; checked October 2026) stream auth interceptor calling a service's `AuthFuncOverride` in place of the default function: https://github.com/grpc-ecosystem/go-grpc-middleware/blob/v2.3.3/interceptors/auth/auth.go#L52-L70
- argocd-server v3.5.3 unary interceptor chain order: the bug21955 workaround, then logging, then metrics, then auth: https://github.com/argoproj/argo-cd/blob/c9c369efcc5b2a0bd720803f8d14a1c3eaddf579/server/server.go#L973-L985
- Argo CD v3.5.3 Dex image (source at c9c369efcc5b2a0bd720803f8d14a1c3eaddf579): https://github.com/argoproj/argo-cd/blob/c9c369efcc5b2a0bd720803f8d14a1c3eaddf579/manifests/base/dex/argocd-dex-server-deployment.yaml#L40
- go-grpc-middleware v2.3.3 logging unary server interceptor built on the shared interceptor (read October 2026 in the module tree extracted from its `go.sum`-matched zip): https://github.com/grpc-ecosystem/go-grpc-middleware/blob/v2.3.3/interceptors/logging/interceptors.go#L209-L212
- go-grpc-middleware v2.3.3 shared unary server interceptor, reading only `info.FullMethod` and calling the handler with the context its reportable returns, writing nothing to `UnaryServerInfo` (read October 2026 in that extraction): https://github.com/grpc-ecosystem/go-grpc-middleware/blob/v2.3.3/interceptors/server.go#L16-L28
- go-grpc-middleware v2.3.3 server call metadata built from the full-method string (read October 2026 in that extraction): https://github.com/grpc-ecosystem/go-grpc-middleware/blob/v2.3.3/interceptors/callmeta.go#L38-L45
- go-grpc-middleware providers/prometheus v1.1.0 metrics unary server interceptor built on the shared interceptor, which this guide infers is v2.3.3's in Argo CD v3.5.3's build (read October 2026 in the module tree extracted from its `go.sum`-matched zip): https://github.com/grpc-ecosystem/go-grpc-middleware/blob/providers/prometheus/v1.1.0/providers/prometheus/server_metrics.go#L150-L155
- go-grpc-middleware providers/prometheus v1.1.0 (commit 53040665d19bab33e444905822557433511bb981; checked October 2026) import of the shared interceptor's package from `go-grpc-middleware/v2`: https://github.com/grpc-ecosystem/go-grpc-middleware/blob/providers/prometheus/v1.1.0/providers/prometheus/server_metrics.go#L7
- go-grpc-middleware providers/prometheus v1.1.0 (commit 53040665d19bab33e444905822557433511bb981; checked October 2026) `go.mod` requirement of `go-grpc-middleware/v2` at v2.1.0, below the v2.3.3 that Argo CD v3.5.3's `go.mod` requires: https://github.com/grpc-ecosystem/go-grpc-middleware/blob/providers/prometheus/v1.1.0/providers/prometheus/go.mod#L6
- Argo CD generated session service registration, unary handlers setting `UnaryServerInfo.Server`, and descriptor with no streams: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/pkg/apiclient/session/session.pb.go#L417-L494
- Argo CD generated version service registration, unary handler setting `UnaryServerInfo.Server`, and descriptor with no streams: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/pkg/apiclient/version/version.pb.go#L262-L295
- Argo CD generated settings service registration, unary handlers setting `UnaryServerInfo.Server`, and descriptor with no streams: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/pkg/apiclient/settings/settings.pb.go#L969-L1024
- Argo CD v3.5.3 `go.mod` requirement of grpc-go v1.81.1 (its `go.sum` lines match the recorded download hashes): https://github.com/argoproj/argo-cd/blob/c9c369efcc5b2a0bd720803f8d14a1c3eaddf579/go.mod#L115
- Argo CD v3.5.13 resource setting keys, with no selectors key (source at f06be9c84754e68044daa1c816a003d127739643): https://github.com/argoproj/argo-cd/blob/f06be9c84754e68044daa1c816a003d127739643/util/settings/settings.go#L478-L494
- Argo CD v3.5.3 `go.sum` entries for grpc-go v1.81.1, matching the recorded download hashes: https://github.com/argoproj/argo-cd/blob/c9c369efcc5b2a0bd720803f8d14a1c3eaddf579/go.sum#L1259-L1260
- grpc-go v1.81.1 (commit caf0772c2bcb8bc15d43eb53448e921f34f0b7e8; checked October 2026) nested modules, each directory's own `go.mod`, accounting for the tag clone's git-only directories in the module zip comparison. The grpc-go v1.81.1 nested-module sources: https://github.com/grpc/grpc-go/blob/v1.81.1/cmd/protoc-gen-go-grpc/go.mod#L1, https://github.com/grpc/grpc-go/blob/v1.81.1/examples/go.mod#L1, https://github.com/grpc/grpc-go/blob/v1.81.1/gcp/observability/go.mod#L1 and https://github.com/grpc/grpc-go/blob/v1.81.1/interop/observability/go.mod#L1. More grpc-go v1.81.1 nested-module sources: https://github.com/grpc/grpc-go/blob/v1.81.1/interop/xds/go.mod#L1, https://github.com/grpc/grpc-go/blob/v1.81.1/security/advancedtls/go.mod#L1, https://github.com/grpc/grpc-go/blob/v1.81.1/stats/opencensus/go.mod#L1 and https://github.com/grpc/grpc-go/blob/v1.81.1/test/tools/go.mod#L1
- go-grpc-middleware v2.3.3 (commit 390bcef25adebe4b0c7dbb365230c0a856737afe; checked October 2026) nested modules, each directory's own `go.mod`, accounting for the tag clone's git-only directories in the module zip comparison. The go-grpc-middleware v2.3.3 nested-module sources: https://github.com/grpc-ecosystem/go-grpc-middleware/blob/v2.3.3/.bingo/go.mod#L1 and https://github.com/grpc-ecosystem/go-grpc-middleware/blob/v2.3.3/examples/go.mod#L1. More go-grpc-middleware v2.3.3 nested-module sources: https://github.com/grpc-ecosystem/go-grpc-middleware/blob/v2.3.3/interceptors/logging/examples/go.mod#L1 and https://github.com/grpc-ecosystem/go-grpc-middleware/blob/v2.3.3/providers/prometheus/go.mod#L1
- go-grpc-middleware providers/prometheus v1.1.0 (commit 53040665d19bab33e444905822557433511bb981; checked October 2026) repository-root `LICENSE`, the zip-only file in the module zip comparison, since the tag's `providers/prometheus` directory has none: https://github.com/grpc-ecosystem/go-grpc-middleware/blob/providers/prometheus/v1.1.0/LICENSE
- Go module zip construction at go1.26.5 (read October 2026 in a local go1.26.5 toolchain tree, not compared with upstream; the Go version the proxy built the module zips with is not recorded): [the go command adds the repository-root LICENSE to the zip of a subdirectory module that has none](https://github.com/golang/go/blob/go1.26.5/src/cmd/go/internal/modfetch/coderepo.go#L1170-L1175); [module zip creation omits files in any directory below the module root that holds its own go.mod](https://github.com/golang/go/blob/go1.26.5/src/cmd/vendor/golang.org/x/mod/zip/zip.go#L232-L298).
- grpc-go v1.81.1 (commit caf0772c2bcb8bc15d43eb53448e921f34f0b7e8; checked October 2026) `ChainUnaryInterceptor` server option: https://github.com/grpc/grpc-go/blob/v1.81.1/server.go#L481-L489
- grpc-go v1.81.1 (commit caf0772c2bcb8bc15d43eb53448e921f34f0b7e8; checked October 2026) `NewServer` combining the configured interceptors: https://github.com/grpc/grpc-go/blob/v1.81.1/server.go#L691-L710
- grpc-go v1.81.1 (commit caf0772c2bcb8bc15d43eb53448e921f34f0b7e8; checked October 2026) global server options, which `NewServer` applies before the caller's (lines 693 to 695 of the `#L691-L710` item), appended only by the internal `AddGlobalServerOptions` hook. The `AddGlobalServerOptions` hook's comment (`internal/internal.go` lines 85 to 86) says the 1.0 release of the separate `gcp/observability` module uses it. The grpc-go v1.81.1 global server options source: https://github.com/grpc/grpc-go/blob/caf0772c2bcb8bc15d43eb53448e921f34f0b7e8/server.go#L79-L84
- grpc-go v1.81.1 (commit caf0772c2bcb8bc15d43eb53448e921f34f0b7e8; checked October 2026) `stats/opentelemetry/csm`'s `EnableObservability`, within the grpc module the only caller of the `AddGlobalServerOptions` hook outside tests. Neither `csm` nor `gcp/observability` is in Argo CD c9c369ef's 24 October 2026 linux/amd64 default-tag `go list -deps ./...` graph with cgo on and without test-only imports (source assessment, nothing built or run): https://github.com/grpc/grpc-go/blob/caf0772c2bcb8bc15d43eb53448e921f34f0b7e8/stats/opentelemetry/csm/observability.go#L41-L57
- grpc-go v1.81.1 (commit caf0772c2bcb8bc15d43eb53448e921f34f0b7e8; checked October 2026) service registration storing the implementation: https://github.com/grpc/grpc-go/blob/v1.81.1/server.go#L757-L793
- grpc-go v1.81.1 (commit caf0772c2bcb8bc15d43eb53448e921f34f0b7e8; checked October 2026) unary interceptor chain passing one `UnaryServerInfo` to every interceptor: https://github.com/grpc/grpc-go/blob/v1.81.1/server.go#L1212-L1245
- grpc-go v1.81.1 (commit caf0772c2bcb8bc15d43eb53448e921f34f0b7e8; checked October 2026) unary call passing the stored implementation and the combined interceptor to the method handler: https://github.com/grpc/grpc-go/blob/v1.81.1/server.go#L1430
- grpc-go v1.81.1 (commit caf0772c2bcb8bc15d43eb53448e921f34f0b7e8; checked October 2026) dispatch of a registered service's unary method: https://github.com/grpc/grpc-go/blob/v1.81.1/server.go#L1853-L1857
- grpc-go v1.81.1 (commit caf0772c2bcb8bc15d43eb53448e921f34f0b7e8; checked October 2026) `UnaryServerInfo.Server` documented as the read-only service implementation the user provides: https://github.com/grpc/grpc-go/blob/v1.81.1/interceptor.go#L65-L72
- Application List RBAC filter: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/application/application.go#L289-L334
- Application Create RBAC check: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/application/application.go#L350-L358
- Argo CD Listener constants: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/common/common.go#L75-L92
- Argo CD Server CLI bind, TLS and authentication defaults: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/cmd/argocd-server/commands/argocd_server.go#L310-L327
- Argo CD Server main and metrics socket binding: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L513-L536
- Argo CD Server metrics served separately: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L669-L678
- Argo CD Server unauthenticated HTTP metrics mux and profiler registration: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/metrics/metrics.go#L74-L100
- Argo CD Profiler paths and exact file-content gate: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/util/profile/profile.go#L11-L30
- Argo CD Server command-parameters mount: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/server/argocd-server-deployment.yaml#L444-L446
- Argo CD Server profiler ConfigMap key and filename: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/server/argocd-server-deployment.yaml#L513-L519
- Argo CD Anonymous access setting: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/util/settings/settings.go#L1751-L1764
- Argo CD Base command-parameters ConfigMap: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/config/argocd-cmd-params-cm.yaml#L1-L7
- Argo CD Base RBAC ConfigMap with no default role: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/config/argocd-rbac-cm.yaml#L1-L7
- Argo CD Server authentication ConfigMap wiring: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/server/argocd-server-deployment.yaml#L121-L126
- Argo CD Server Service mapping: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/server/argocd-server-service.yaml#L9-L20
- Argo CD Repo-server HTTP metrics and health mux: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/cmd/argocd-repo-server/commands/argocd_repo_server.go#L181-L213
- Argo CD Repo-server addresses and TLS/client-CA defaults: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/cmd/argocd-repo-server/commands/argocd_repo_server.go#L255-L279
- Argo CD Separate optional repo-server TLS and mTLS Secrets: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/repo-server/argocd-repo-server-deployment.yaml#L399-L416
- Argo CD Application-controller metrics port and health probe: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/application-controller/argocd-application-controller-statefulset.yaml#L404-L409
- Argo CD ApplicationSet wildcard listeners: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/cmd/argocd-applicationset-controller/commands/applicationset_controller.go#L310-L312
- Argo CD ApplicationSet Service ports: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/applicationset-controller/argocd-applicationset-controller-service.yaml#L9-L20
- Argo CD Notifications HTTP metrics bind and handler: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/cmd/argocd-notification/commands/argocd_notification.go#L146-L151
- Argo CD Notifications metrics Service: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/notification/argocd-notifications-controller-metrics-service.yaml#L9-L16
- Argo CD Dex TLS setup and conditional startup: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/cmd/argocd-dex/commands/argocd_dex.go#L82-L119
- Argo CD Dex HTTP TLS default: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/cmd/argocd-dex/commands/argocd_dex.go#L143-L146
- Argo CD Dex configuration generation, including wildcard binds and gRPC without TLS/client-auth settings: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/util/dex/config.go#L17-L198
- Argo CD Dex declared Service ports: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/dex/argocd-dex-server-service.yaml#L9-L25
- Argo CD Redis password initialization and required Secret: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/redis/argocd-redis-deployment.yaml#L18-L59
- Argo CD Redis image rename in the base kustomization: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/redis/kustomization.yaml#L12-L14
- Argo CD Redis image in the rendered install manifest: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/install.yaml#L35582
- Argo CD Redis client TLS is opt-in: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/util/cache/cache.go#L251-L256
- Argo CD Server allow-all ingress policy: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/server/argocd-server-network-policy.yaml#L9-L16
- Argo CD Repo-server component selectors and metrics allowance: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/repo-server/argocd-repo-server-network-policy.yaml#L9-L35
- Argo CD Redis component selectors: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/redis/argocd-redis-network-policy.yaml#L9-L28
- Argo CD Dex component selectors and metrics allowance: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/dex/argocd-dex-server-network-policy.yaml#L9-L29
- Argo CD Application-controller metrics allowance: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/application-controller/argocd-application-controller-network-policy.yaml#L9-L19
- Argo CD ApplicationSet webhook and metrics allowance: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/applicationset-controller/argocd-applicationset-controller-network-policy.yaml#L9-L22
- Argo CD Notifications metrics allowance: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/notification/argocd-notifications-controller-network-policy.yaml#L9-L20
- Argo CD v3.6.7 `go.mod` pins of go-grpc-middleware providers/prometheus v1.1.0 and go-grpc-middleware/v2 v2.3.4: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/go.mod#L70-L71
- Argo CD v3.6.7 `go.mod` requirement of grpc-go v1.84.0: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/go.mod#L119
- Argo CD v3.5.13 `go.mod` pins of go-grpc-middleware providers/prometheus v1.1.0 and go-grpc-middleware/v2 v2.3.3: https://github.com/argoproj/argo-cd/blob/f06be9c84754e68044daa1c816a003d127739643/go.mod#L68-L69
- Argo CD v3.5.13 `go.mod` requirement of grpc-go v1.84.0: https://github.com/argoproj/argo-cd/blob/f06be9c84754e68044daa1c816a003d127739643/go.mod#L115
- Argo CD v3.5.13 Dex image tag: https://github.com/argoproj/argo-cd/blob/f06be9c84754e68044daa1c816a003d127739643/manifests/base/dex/argocd-dex-server-deployment.yaml#L38-L42
- Argo CD v3.5.13 Redis image in the rendered install manifest: https://github.com/argoproj/argo-cd/blob/f06be9c84754e68044daa1c816a003d127739643/manifests/install.yaml#L32491
- Argo CD v3.5.13 Dex wrapper, writing `/tmp/dex.yaml` with mode `0600`: https://github.com/argoproj/argo-cd/blob/f06be9c84754e68044daa1c816a003d127739643/cmd/argocd-dex/commands/argocd_dex.go#L82-L119
- Argo CD v3.5.13 Swagger UI registration, with no switch: https://github.com/argoproj/argo-cd/blob/f06be9c84754e68044daa1c816a003d127739643/server/server.go#L1264
- Argo CD v3.5.13 repo-server listener and OpenTelemetry flags: https://github.com/argoproj/argo-cd/blob/f06be9c84754e68044daa1c816a003d127739643/cmd/argocd-repo-server/commands/argocd_repo_server.go#L258-L264
- Argo CD v3.6.7 Swagger UI registration and its switch: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L1197-L1206
- Argo CD v3.6.7 security documentation on the unauthenticated Swagger UI and how to turn it off: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/docs/operator-manual/security.md#L43-L65
- Argo CD v3.6.7 webhook documentation on the required Harbor secret: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/docs/operator-manual/webhook.md#L277
- Argo CD v3.6.7 webhook documentation on the required Docker Hub secret: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/docs/operator-manual/webhook.md#L346
- Argo CD v3.6.7 webhook documentation on Docker Hub events with no secret configured: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/docs/operator-manual/webhook.md#L388
- Argo CD v3.5 to v3.6 upgrade notes on Helm external schema references: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/docs/operator-manual/upgrading/3.5-3.6.md#L8-L21
- Argo CD v3.6.7 observability page at 803c55c4f03d8800ec228b9c24dd302c23df2ec1, collector TLS and a private CA: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/docs/operator-manual/observability.md#L64-L95
- Argo CD v3.6.7 observability page at 803c55c4f03d8800ec228b9c24dd302c23df2ec1, restarting after OpenTelemetry keys: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/docs/operator-manual/observability.md#L50-L51
- Argo CD observability page, plugin sidecars and the parameters ConfigMap: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/docs/operator-manual/observability.md#L55-L56
- Argo CD v3.6.4 release notes, which list the resource.selectors change (read December 2026 from a saved copy, beside the source at 803c55c4f03d8800ec228b9c24dd302c23df2ec1): https://github.com/argoproj/argo-cd/releases/tag/v3.6.4
- Argo CD v3.6.6 release notes, on the Helm 4.3.3 schema change (read December 2026 from a saved copy, beside the source at 803c55c4f03d8800ec228b9c24dd302c23df2ec1): https://github.com/argoproj/argo-cd/releases/tag/v3.6.6
- Argo CD v3.5.9 release notes, on Helm release names (read December 2026 from a saved copy, beside the source at 803c55c4f03d8800ec228b9c24dd302c23df2ec1): https://github.com/argoproj/argo-cd/releases/tag/v3.5.9
- Argo CD v3.5.4 release notes, on helmGlobals.configHome and the OCI manifest limit (read December 2026 from a saved copy, beside the source at 803c55c4f03d8800ec228b9c24dd302c23df2ec1): https://github.com/argoproj/argo-cd/releases/tag/v3.5.4
- Argo CD v3.5 to v3.6 upgrade notes on OpenTelemetry headers, collector TLS and sampling: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/docs/operator-manual/upgrading/3.5-3.6.md#L27-L99
- Argo CD v3.5 to v3.6 upgrade notes on the default `--local-include` patterns: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/docs/operator-manual/upgrading/3.5-3.6.md#L114-L116
- Argo CD v3.5 to v3.6 upgrade notes on `resource.selectors`: https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/docs/operator-manual/upgrading/3.5-3.6.md#L180-L190
- Argo CD security advisory, repository symlinks into `.git` running commands on the repo-server (read December 2026 from a saved copy): https://github.com/argoproj/argo-cd/security/advisories/GHSA-32j2-vqvw-hj3m
- Argo CD security advisory, Kustomize Helm chart rendering running a repository program (read December 2026 from a saved copy): https://github.com/argoproj/argo-cd/security/advisories/GHSA-fw5c-w8rc-j7fx
- Argo CD security advisory, Kustomize remote URL reference running commands on the repo-server (read December 2026 from a saved copy): https://github.com/argoproj/argo-cd/security/advisories/GHSA-9v9p-x54c-58gc
- Argo CD security advisory, Kustomize Helm release name argument injection on the repo-server (read December 2026 from a saved copy): https://github.com/argoproj/argo-cd/security/advisories/GHSA-43vj-mr2c-f2gw
- Argo CD security advisory, status badge script on the Argo CD origin (read December 2026 from a saved copy): https://github.com/argoproj/argo-cd/security/advisories/GHSA-88wr-8qw5-5gwv
- Argo CD security advisory, forged identity headers to proxy extension backends (read December 2026 from a saved copy): https://github.com/argoproj/argo-cd/security/advisories/GHSA-fjhc-m6c2-3224
- Argo CD security advisory, one unauthenticated request crashing the API server (read December 2026 from a saved copy): https://github.com/argoproj/argo-cd/security/advisories/GHSA-w7rw-fg89-2cjf
- Argo CD security advisory, Bitbucket Cloud webhook sending stored repository credentials to a host from the payload (read December 2026 from a saved copy): https://github.com/argoproj/argo-cd/security/advisories/GHSA-q4f6-wc8m-r246
- Argo CD security advisory, Helm release name disclosing the repo-server environment (read December 2026 from a saved copy): https://github.com/argoproj/argo-cd/security/advisories/GHSA-v2hj-322q-6cg4
- Argo CD security advisory, world-readable Dex configuration (read December 2026 from a saved copy): https://github.com/argoproj/argo-cd/security/advisories/GHSA-8cfq-7w4v-ggm3
- Argo CD security advisory, concurrent logins passing the failure limit (read December 2026 from a saved copy): https://github.com/argoproj/argo-cd/security/advisories/GHSA-4439-h7jw-5cjj
- Argo CD security advisory, delete hooks passing the project check (read December 2026 from a saved copy): https://github.com/argoproj/argo-cd/security/advisories/GHSA-fmxq-cgp8-87wp
- Argo CD security advisory, ApplicationSet cluster generator exposing cluster credentials (read December 2026 from a saved copy): https://github.com/argoproj/argo-cd/security/advisories/GHSA-hr74-g9pw-j38m
- Argo CD security advisory, Jsonnet import reading repo-server files (read December 2026 from a saved copy): https://github.com/argoproj/argo-cd/security/advisories/GHSA-m3vr-7329-44ww
- Argo CD security advisory, repository upsert without the update permission (read December 2026 from a saved copy): https://github.com/argoproj/argo-cd/security/advisories/GHSA-mfgm-4p7x-3ccr
- Argo CD getting started (initial admin secret, server exposure): https://argo-cd.readthedocs.io/en/stable/getting_started/
- Argo CD user management (disable admin, change password): https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/
- Argo CD RBAC (anonymous access, policy.default in argocd-rbac-cm): https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/
- Argo CD ingress and TLS termination: https://argo-cd.readthedocs.io/en/stable/operator-manual/ingress/
- Argo CD git webhook configuration (/api/webhook, shared secret): https://argo-cd.readthedocs.io/en/stable/operator-manual/webhook/
- Argo CD AppProjects: https://argo-cd.readthedocs.io/en/stable/user-guide/projects/
- Flux security model and best practices (NetworkPolicy artifact isolation, controller permissions): https://fluxcd.io/flux/security/best-practices/
- Flux notification Receivers (types and payload validation): https://fluxcd.io/flux/components/notification/receivers/
- Flux v2.9 release (generic-oidc receiver introduced): https://fluxcd.io/blog/2026/06/flux-v2.9.0/
- Flux webhook receivers guide (port 9292, webhook-receiver Service): https://fluxcd.io/flux/guides/webhook-receivers/
- Flux multitenancy configuration (cross-namespace and service-account lockdown): https://fluxcd.io/flux/installation/configuration/multitenancy/
- Argo CD cluster RBAC and security (narrowing `argocd-manager` privileges, remote-bases/SSRF): https://argo-cd.readthedocs.io/en/stable/operator-manual/security/
- Argo CD secret management (destination-cluster operators, repo-server/Redis exposure): https://argo-cd.readthedocs.io/en/stable/operator-manual/secret-management/
- Flux GitHub bootstrap (`--token-auth` PAT Secret, `--read-write-key` for image automation): https://fluxcd.io/flux/installation/bootstrap/github/
- Flux image update automations (Git write-back): https://fluxcd.io/flux/components/image/imageupdateautomations/
- Flux SOPS/age decryption: https://fluxcd.io/flux/guides/mozilla-sops/
- Flux OCIRepository and HelmRepository credential references (`.spec.secretRef`): https://fluxcd.io/flux/components/source/ocirepositories/#secret-reference
- Flux controller permissions (which controllers hold cluster-admin, Secret access): https://fluxcd.io/flux/security/#controller-permissions
- Argo CD repo-server bind defaults (v3.6.7; commit 803c55c4f03d8800ec228b9c24dd302c23df2ec1; checked December 2026): https://github.com/argoproj/argo-cd/blob/v3.6.7/common/common.go#L89-L90
- Argo CD repo-server listener flags and default wiring (v3.6.7; commit 803c55c4f03d8800ec228b9c24dd302c23df2ec1; checked December 2026): https://github.com/argoproj/argo-cd/blob/v3.6.7/cmd/argocd-repo-server/commands/argocd_repo_server.go#L255-L258
- Argo CD Redis password initializer command (v3.6.7; commit 803c55c4f03d8800ec228b9c24dd302c23df2ec1; checked December 2026): https://github.com/argoproj/argo-cd/blob/v3.6.7/cmd/argocd/commands/admin/redis_initial_password.go#L40-L41
- Argo CD additive default-role enforcement (v3.6.7; commit 803c55c4f03d8800ec228b9c24dd302c23df2ec1; checked December 2026): https://github.com/argoproj/argo-cd/blob/v3.6.7/util/rbac/rbac.go#L403-L408
- Argo CD default-role ConfigMap loading (v3.6.7; commit 803c55c4f03d8800ec228b9c24dd302c23df2ec1; checked December 2026): https://github.com/argoproj/argo-cd/blob/v3.6.7/util/rbac/rbac.go#L553-L554
- sudo SUDO_1_9_16p2 sudoers manual, secure_path (checked October 2026): https://github.com/sudo-project/sudo/blob/SUDO_1_9_16p2/docs/sudoers.man.in#L5650-L5655


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- redis-source-next: Redis source (8.10.1)
- redis-image-next: docker-library-redis v8.10.1 source (3b10654333bfc145b9eeed55c4bf495a81ac8ec0)
- grpc-middleware-next: go-grpc-middleware source (v2.3.4)
- grpc-go-next: grpc-go v1.84.0 source (v1.84.0)
- argo: Argo CD v3.6.7 source (803c55c4f03d8800ec228b9c24dd302c23df2ec1)
- argo-3513: Argo CD v3.5.13 source (f06be9c84754e68044daa1c816a003d127739643)
- argo-353: Argo CD v3.5.3 source (c9c369efcc5b2a0bd720803f8d14a1c3eaddf579)
- argo-advisories: Argo CD security advisories (unknown)
- flux-oidc: Flux OIDC introduction (v2.9)
- argo-docs: Argo CD documentation (unknown)
- flux: Flux documentation (unknown)
- dex: Dex source (v2.46.1)
- dex-deployed: Dex source (v2.45.1)
- redis-image: docker-library-redis v8.2.3 source (bcbc692165ce2241e194035041c5b5e01d2e1a5f)
- redis-source: Redis source (8.2.3)
- curl: curl (curl-8_14_1)
- python: Python documentation (unknown)
- grpc-middleware: go-grpc-middleware source (v2.3.3)
- grpc-middleware-prom: go-grpc-middleware providers/prometheus source (v1.1.0)
- grpc-go: grpc-go v1.81.1 source (caf0772c2bcb8bc15d43eb53448e921f34f0b7e8)
- official-images: Docker Official Images library definitions (1ff8d41b352de957628be66246d3af2996948c75)
- official-images-docs: Docker Official Images README (326d6f326e8ed6ea7b66fcc53c6b78dd22334a2d)

Claims (full source mapping in the JSON block below):

- git-boundary (REASONED; argo-docs, flux): Repository writers exercise reconciliation permissions. Guide advice: review platform changes, separate tenants and scope credentials.
- secret-storage (REASONED; argo-docs, flux): Guide advice: protect bootstrap, registry, cluster, webhook and decryption credentials; commit only encrypted secrets and keep SOPS/age keys out of Git.
- egress (REASONED; argo-docs, flux): Guide advice: restrict fetch, API, identity and notification egress. Argo repository allowlists do not constrain remote bases or Helm dependencies.
- argo-bootstrap (REASONED; argo-docs): The Argo CD getting-started guide says "You should delete the argocd-initial-admin-secret from the Argo CD namespace once you changed the password." Guide advice: rotate the initial admin password before deleting argocd-initial-admin-secret. Deletion alone does not rotate it.
- argo-sso (REASONED; argo-docs): The built-in admin is unrestricted. Argo CD recommends using admin only for initial configuration and then switching to local users or configuring SSO integration. Guide advice: configure named SSO roles and IdP MFA, then set admin.enabled=false.
- argo-origin (REASONED; argo-docs, argo): Guide advice: keep the ClusterIP origin private behind authenticated TLS and protect both REST/browser and CLI/gRPC routes.
- argo-server (REASONED; argo): Server defaults to 0.0.0.0:8080; the Service maps 80 and 443 to it.
- argo-tls (REASONED; argo, argo-docs): Server --insecure/server.insecure defaults false and disables backend TLS, not authentication. Guide advice: use only behind protected TLS termination.
- argo-client-tls (REASONED; argo-docs): argocd login --insecure skips client certificate verification; the server initially uses a self-signed certificate.
- argo-metrics (REASONED; argo): Server HTTP metrics on 8083 are unauthenticated and bind to --address, not --metrics-address.
- argo-profiler (REASONED; argo): Server and repo-server pprof paths return 401 unless the profiler file contains exactly true with no newline; enabled profiling has no caller authentication.
- argo-profiler-file (REASONED; argo): ARGOCD_ENABLE_PROFILER_FILE_PATH defaults to /home/argocd/params/profiler.enabled; the server mounts ConfigMap key server.profile.enabled there.
- repo-grpc (REASONED; argo): Repo-server gRPC binds 0.0.0.0:8081 with TLS by default; mTLS is skipped without the client CA, separate from the serving certificate.
- repo-http (REASONED; argo): Repo-server HTTP metrics and health bind 0.0.0.0:8084 without an authentication wrapper.
- repo-limits (REASONED; argo): Repo-server requires verified client certificates with a loaded client CA; missing or unstatable serving files trigger a session self-signed certificate, while an invalid present pair errors. No authorization interceptor appears, and the registered service handlers read no caller identity, so, from this source reading, any client completing the transport handshake can call its methods.
- controller-metrics (REASONED; argo): Application-controller metrics, health and file-gated pprof share one plain-HTTP mux on a hardcoded 0.0.0.0 host; --metrics-port (default 8082) sets only the port, and the command defines no bind-address flag.
- applicationset-webhook (REASONED; argo): ApplicationSet webhook binds :7000; its container and Service declare 7000.
- applicationset-metrics (REASONED; argo): ApplicationSet metrics bind :8080; its container and Service declare 8080.
- applicationset-health (REASONED; argo): ApplicationSet health probes bind :8081 without a container or Service port declaration; missing declarations do not close sockets.
- notifications (REASONED; argo): Notifications HTTP metrics bind 0.0.0.0:9001 without authentication; a metrics Service and TCP liveness probe exist without containerPort.
- dex-http (REASONED; argo): Dex starts only with nonempty generated configuration; HTTP defaults to TLS on 0.0.0.0:5556 using /tmp/tls.crt and /tmp/tls.key.
- dex-grpc (REASONED; argo, argo-3513, dex, dex-deployed): Generated Dex gRPC uses 0.0.0.0:5557 without TLS or client-auth settings. For it, Dex v2.46.1 and v2.45.1 source set no transport credentials or authentication interceptor. In both, GetClient and CreateClient read no caller identity, and GetClient returns client secrets, including Argo CD's static client. Argo CD v3.6.7 deploys v2.46.0, whose code is that of v2.46.1; v3.5.13 deploys v2.45.1.
- dex-grpc-warning (REASONED; argo, argo-3513, dex, dex-deployed): Dex v2.46.1 logs a startup warning when grpc.tlsClientCA is unset: the gRPC API then lacks client-certificate authentication.
- dex-image (REASONED; argo, argo-3513, dex, dex-deployed): Dex v2.46.1 and v2.45.1 release workflows build pushed vX.Y.Z tags, tag the alpine variant by a semver rule and, when publishing, cosign-sign and attest the pushed ghcr.io digest. Argo CD's base names v2.46.0 at v3.6.7 and v2.45.1 at v3.5.13. On 2026-10-24 gh 2.101.0 verified the v2.45.1 digest's SLSA statement as signed by artifacts.yaml at 11d2eeb5, which this guide assesses built it.
- dex-image-tree (REASONED; argo, argo-3513, dex, dex-deployed): The Dex v2.46.1 and v2.45.1 release workflows build the images from the checked-out tree.
- dex-v2461 (REASONED; argo, dex): Argo CD v3.6.7 deploys Dex v2.46.0, whose code v2.46.1 repeats. In it, session, consent, identity and MFA handlers error unless api_sessions_identities_crud, declared false, is enabled, as DEX_API_SESSIONS_IDENTITIES_CRUD can do. Session handlers read, list or end sessions carrying user IDs, IP addresses and user agents; ending one tries, best-effort, to revoke the user's refresh tokens.
- dex-353 (REASONED; argo, argo-3513, dex, dex-deployed, argo-353): Argo CD v3.5.3 and v3.5.13 deploy Dex v2.45.1, not v2.46.x.
- dex-telemetry (REASONED; argo): Dex telemetry uses HTTP on 0.0.0.0:5558; all three Dex ports have Services.
- redis-password (REASONED; argo, argo-3513, redis-image, redis-source, redis-source-next, redis-image-next): Redis receives --requirepass from argocd-redis/auth; secret-init generates and checks that Secret. The redis:8.2.3-alpine tag of v3.5.13, taken as built from docker-library-redis v8.2.3, uses Redis wildcard bind defaults and patches protected mode off; this holds for the public.ecr.aws image only if built from that recipe. The v8.10.1 recipe for v3.6.7 does the same (build not established).
- redis-image-name (REASONED; argo, argo-3513, official-images, official-images-docs): The base Redis kustomization renames redis to public.ecr.aws/docker/library/redis, with tag 8.10.1-alpine at v3.6.7 and 8.2.3-alpine at v3.5.13. Docker Official Images lists redis:8.2.3-alpine as built from docker-library-redis bcbc6921. On 2026-10-24 ECR served Docker Hub's 8.2.3 index, whose annotations name that recipe; that build and later pulls are not established.
- redis-image-name-recipe (REASONED; argo, argo-3513, official-images, official-images-docs): The rendered install.yaml names the renamed Redis image. Docker Official Images gives redis:8.2.3-alpine the Directory alpine of docker-library-redis bcbc6921, and the index annotations that name that recipe are producer metadata.
- redis-argv (REASONED; argo, argo-3513, redis-source, redis-source-next): Redis 8.2.3, which Argo CD v3.5.13 deploys, does not redact a password in its start-up arguments; on Linux, with set-proc-title at its default yes, its first title update zeroes the argument area and any environment strings directly after it before listeners open, leaving heap and setenv() copies. Whether that clears the REDIS_PASSWORD copy is not established. 8.10.1 reads the same.
- redis-modules (REASONED; redis-image): The docker-library-redis bcbc6921 alpine entrypoint, on a redis-server start that is not Sentinel, passes each .so file in /usr/local/lib/redis/modules/ that is non-empty, not a directory, readable and executable with --loadmodule. Guide advice: that directory must not be writable by, or mounted from, untrusted sources.
- redis-tls (REASONED; argo): Base manifests configure no Redis TLS and the Argo Redis client defaults --redis-use-tls=false. Guide advice: protect traffic, Secret and cache.
- component-policies (REASONED; argo): Base policies restrict repo gRPC, Redis and Dex callers by component; enforcement needs a supporting CNI.
- broad-policies (REASONED; argo): Server policy allows all ingress; other metrics and ApplicationSet webhook allowances admit every namespace. Guide advice: narrow existing additive allowances and egress separately.
- argo-anonymous (REASONED; argo, argo-docs): users.anonymous.enabled defaults off; anonymous callers otherwise inherit policy.default.
- argo-disable-auth (REASONED; argo): server.disable.auth defaults false; inspect effective args and environment because anonymous-off does not compensate for disabled authentication.
- argo-default-role (REASONED; argo, argo-docs): Base RBAC ConfigMap omits policy.default; the inspected loader supplies an empty role to the enforcer, which skips its additive default-role check. Default-role grants are additive and cannot be revoked by a later subject rule; define scoped policy.csv roles and group mappings.
- argo-rbac-wiring (REASONED; argo): argocd-server builds its enforcer for argocd-rbac-cm with the built-in policy and a claims enforcer, starts the ConfigMap loader, authenticates gRPC calls by default and stores claims, and passes the enforcer to API services; for example, application List filters on get and Create checks create. Per-handler coverage and runtime overrides remain unverified.
- argo-auth-overrides (REASONED; argo, argo-3513): argocd-server's gRPC interceptors authenticate calls by default unless auth is disabled. From this source reading, four services override that function for every method: health, session and version accept unauthenticated callers, and settings accepts them only for Get. v3.5.13 also has the health override.
- argo-auth-dispatch (REASONED; argo-353, grpc-middleware, grpc-middleware-prom, grpc-go): In Argo CD v3.5.3, the pinned go-grpc-middleware v2.3.3 calls an override on the service value that grpc-go v1.81.1 passes; as read, the interceptors ahead keep it.
- argo-override-dispatch (REASONED; argo, argo-3513, argo-353, grpc-middleware, grpc-middleware-prom, grpc-go, grpc-middleware-next, grpc-go-next): With Argo CD v3.5.3's pins, go-grpc-middleware v2.3.3 calls an AuthFuncOverride on the service value that grpc-go v1.81.1 passes; as read, the interceptors ahead keep it. At v3.6.7, v2.3.4 auth is unchanged and grpc-go v1.84.0 passes the implementation too.
- argo-swagger (REASONED; argo, argo-3513): The API server serves /swagger-ui without authentication by design. At v3.6.7, server.disable.swagger.ui set to "true" turns it off, with default false; v3.5.13 registers it with no switch.
- argo-advisory-exposure (REASONED; argo-advisories): Advisories name v3.5.9 and v3.6.3 as fixing an API server crash by one unauthenticated request and a Bitbucket Cloud webhook that sends stored credentials to a payload host, and v3.5.4 and v3.6.0-rc2 as fixing concurrent local logins that pass the failure limit and delete hooks that skip the project check.
- argo-advisory-secrets (REASONED; argo, argo-3513, argo-advisories): Advisories name v3.5.9 and v3.6.3 as fixing a Helm release name that discloses the repo-server environment, REDIS_PASSWORD included, and a world-readable /tmp/dex.yaml holding SSO secrets. The v3.5.13 and v3.6.7 wrappers write that file with mode 0600.
- argo-advisory-stored (REASONED; argo-advisories): Advisories name v3.5.7 and v3.6.0 as fixing an ApplicationSet cluster generator that exposes cluster credentials through the last-applied annotation, v3.5.4 and v3.6.0-rc2 as fixing a Jsonnet import that reads repo-server files, and v3.5.9 and v3.6.3 as fixing a repository upsert that skips the update permission.
- argo-advisory-floor (REASONED; argo-advisories): Advisories name v3.5.13 and v3.6.7 as fixing command execution on the repo-server through symlinks into .git or a Kustomize Helm release name, script in an enabled status badge, and forged identity headers to an enabled proxy extension. Guide advice: run at least v3.5.13 on the 3.5 line or v3.6.7 on the 3.6 line.
- argo-advisory-get (REASONED; argo-advisories): Two critical advisories, GHSA-9v9p-x54c-58gc and GHSA-fw5c-w8rc-j7fx (the second needs --enable-helm), let two groups run repo-server commands: anyone with only applications, get on an existing Application, and anyone who can commit to a repository that an Application builds with Kustomize. Both are fixed in v3.3.15, v3.4.10, v3.5.4 and v3.6.0-rc2.
- argo-advisory-get-advice (REASONED; argo-advisories): Guide advice for GHSA-9v9p-x54c-58gc and GHSA-fw5c-w8rc-j7fx: until on v3.3.15, v3.4.10, v3.5.4 or v3.6.0-rc2 or later in the line, give neither applications, get nor commit access to a repository that an Application builds with Kustomize to anyone not trusted to run repo-server commands. Restricting get closes only one of the two routes.
- argo-advisory-kustomize (REASONED; argo-advisories): GHSA-9v9p-x54c-58gc (critical) affects releases from v2.7.0 and needs no optional feature; GHSA-fw5c-w8rc-j7fx (critical) affects releases from v2.1.0 and needs --enable-helm. Both are fixed in v3.3.15, v3.4.10, v3.5.4 and v3.6.0-rc2.
- argo-rights-webhook (REASONED; argo-advisories): Fixed in v3.5.9 and v3.6.3: the Bitbucket Cloud webhook forgery needs no account but needs webhook.bitbucket.uuid to be set and known to the sender.
- argo-rights-secrets (REASONED; argo-advisories): As the advisories give it: the Helm release name disclosure, fixed in v3.5.9 and v3.6.3, needs create or update on an Application or Git write access; reading /tmp/dex.yaml, world-readable until v3.5.9 and v3.6.3, needs local access under another user ID.
- argo-rights-imports (REASONED; argo-advisories): Fixed in v3.5.4 and v3.6.0-rc2: the Jsonnet read needs applications, get on a directory Application or Git write access; the delete-hook bypass needs a push and then a deletion of the Application.
- argo-rights-commands (REASONED; argo-advisories): Fixed in v3.5.13 and v3.6.7: the .git symlink attack needs applications, get plus a push, or on the Helm and Source Hydrator routes a push alone; the Kustomize release name attack needs applications, get with --enable-helm and Helm 3.
- argo-rights-features (REASONED; argo-advisories): Fixed in v3.5.13 and v3.6.7: the status badge attack needs applications, create and a victim who opens the URL; forged proxy extension headers need applications, get and extensions, invoke.
- argo-upgrade (REASONED; argo, argo-3513): The v3.6 upgrade notes list breaking changes: Helm 4.3.3 fails external schema references, otlp.insecure alone decides collector TLS, the repo-server OTLP headers variable is renamed, resources that no resource.selectors rule matches are not applied, and sampling and --local-include defaults change. The v3.5.13 command already reads the renamed variable.
- argo-upgrade-35 (REASONED; argo): Argo CD v3.5.3 is affected. On the way to v3.5.13, v3.5.4 stops honouring helmGlobals.configHome and rejects OCI manifests over 4 MiB, and v3.5.9 fails an Application whose Helm release name is invalid or uses template syntax.
- argo-upgrade-selectors (REASONED; argo, argo-3513): The resource.selectors setting is in the 3.6 line and not in v3.5.13; since v3.6.4 a resource that no rule matches is no longer applied, as the v3.6.4 release notes and the v3.6 upgrade notes give it.
- argo-upgrade-helm (REASONED; argo): Since v3.6.6, Argo CD's Helm 4.3.3 also refuses file:// schema references and those in subchart schemas. Guide advice: change the chart so that its schema holds the referenced definitions.
- argo-upgrade-otlp (REASONED; argo): At v3.6.7: Set otlp.insecure to "false" in argocd-cmd-params-cm; restart the components after changing it, and after adding a private collector CA, which is read at startup. Guide advice: trust that CA first.
- argo-otlp-sidecar (REASONED; argo): At v3.6.7, Config Management Plugin sidecars do not read argocd-cmd-params-cm; the observability page says to set the ARGOCD_CMP_SERVER_OTLP_* environment variables on the sidecar container instead.
- argo-auth-chain-ahead (REASONED; argo-353, grpc-middleware, grpc-middleware-prom): Before auth, argocd-server v3.5.3's unary chain runs the bug21955 workaround, v2.3.3 logging and providers/prometheus v1.1.0 metrics interceptors; as read (for metrics, inferred), none writes to UnaryServerInfo or its Server field. As extracted, the last two wrap one shared go-grpc-middleware v2.3.3 interceptor (for metrics, inferred) that reads only info.FullMethod and calls the handler.
- argo-grpc-middleware-pin (REASONED; argo-353, grpc-middleware, grpc-middleware-prom, grpc-go): Argo CD v3.5.3's go.sum lines for go-grpc-middleware v2.3.3, providers/prometheus v1.1.0 and grpc-go v1.81.1 match hashes a go mod download recorded over their zips on 2026-10-23. A diff -rq of each extracted zip and its tag's module directory found no differing file; one-sided paths are, or hold only, nested-module directories, or the prometheus zip LICENSE; no h1: hash was recomputed from git.
- argo-webhook (REASONED; argo-docs): /api/webhook accepts unauthenticated refresh events without a shared secret. The Argo CD webhook documentation says "If Argo CD is publicly accessible, then configuring a webhook secret is recommended to prevent a DDoS attack". Guide advice: configure one to limit spoofed reconciliation and resource exhaustion.
- argo-webhook-required (REASONED; argo): At v3.6.7 the webhook documentation calls webhook.harbor.secret and webhook.dockerhub.secret required for Harbor and Docker Hub webhooks, and says Docker Hub events are rejected while no secret is configured.
- argo-projects (REASONED; argo-docs): Argo CD recommends creating dedicated projects with explicit source, destination, and resource permissions. Guide advice: restrict AppProjects including the built-in default project. Project constraints do not reduce a compromised controller's Kubernetes credentials.
- argo-cluster-rbac (REASONED; argo-docs): The Argo CD security documentation says Argo CD's ClusterRole "can be modified such that write privileges are limited to only the namespaces and resources that you wish Argo CD to manage". Guide advice: reduce controller and registered-cluster argocd-manager write permissions to needed namespaces/resources while retaining required read access.
- flux-api (REASONED; flux): Flux has no standalone management login/API; Kubernetes authenticates its custom-resource operations, while separate dashboards need their own controls.
- flux-bootstrap (REASONED; flux): GitHub bootstrap --token-auth retains a PAT in flux-system; --token-auth=false creates a read-only SSH deploy key by default. Guide advice: protect bootstrap input and Secrets.
- flux-writeback (REASONED; flux): Image automation needs Git write access, including --read-write-key=true for the bootstrap key. Guide advice: scope the repository and protect update branches and objects.
- flux-artifacts (REASONED; flux): Source-controller serves fetched artifacts over internal HTTP; enforced NetworkPolicy, not ClusterIP alone, isolates them.
- flux-receiver-port (REASONED; flux): Webhook receiver listens on 9292 behind Service port 80; external exposure needs a route and TLS termination.
- flux-receiver-types (REASONED; flux): generic validates nothing; generic-hmac, GitHub, Bitbucket and Nexus use HMAC, while gitlab compares X-Gitlab-Token.
- flux-oidc (REASONED; flux, flux-oidc): generic-oidc, introduced in Flux 2.9, rejects secretRef and validates bearer tokens; constrain issuer validations and audience, whose default is notification-controller.
- flux-rbac (REASONED; flux): Only kustomize-controller and helm-controller hold cluster-admin; other controllers still have meaningful permissions including Secret access.
- flux-lockdown (REASONED; flux): The Flux multi-tenancy documentation says "A platform admin can lock down Flux on multi-tenant clusters during bootstrap", with patches setting --no-cross-namespace-refs and --no-remote-bases. Guide advice: use scoped reconciliation ServiceAccounts, --no-cross-namespace-refs and --no-remote-bases. --default-service-account fills an omission, not an explicit serviceAccountName.
- verify-argo (REASONED; argo-docs, argo, curl): Anonymous application listing should fail with 401 while a valid token lists the expected application; repeat at origin and CLI/gRPC and inspect effective RBAC.
- verify-bootstrap (REASONED; argo-docs): Absence of the bootstrap Secret proves removal of that material, not password rotation.
- verify-inventory (REASONED; argo, flux): Guide advice: inventory Services, routes, host ports, policies and component sockets. Node-local ss and policy objects alone do not establish cluster isolation.
- verify-repo-metrics (REASONED; argo): Base policy permits HTTP 200 metrics to monitoring and unrelated pods. Guide advice: narrowed policy should admit only monitoring, with a successful positive control.
- verify-server-metrics (REASONED; argo): Guide advice: repeat on server 8083: only authorized monitoring should receive metrics after narrowing ingress; a failed control is inconclusive.
- verify-profiler (REASONED; argo): From an allowed pod, pprof cmdline should return 401 disabled, 200 for exact true, then 401 for true plus newline. Guide advice: keep metrics as control.
- verify-flux (REASONED; flux, python, curl): Identical generic-hmac bodies without and with X-Signature should be rejected and accepted with reconciliation; status is type/version dependent. The cited curl curl-8_14_1 lines show --data-binary posting data exactly as specified, preserving newlines and carriage returns that --data strips from @file input, reading @- from stdin and @filename from a file, and posting like --data's POST request.
- verify-receiver-status (REASONED; flux): Guide advice: read receiver name and Ready condition without exposing webhookPath or condition messages. Origin checks distinguish receiver rejection from proxy rejection.

````json
{
  "schema": 1,
  "checked": "2026-12-26",
  "documentation_checked": "2026-09",
  "body_sha256": "8757174761dedfb9ab28e9fb67f768d098909677ff3a67126118c1551d2751c9",
  "components": {
    "redis-source-next": {
      "name": "Redis source",
      "basis": "8.10.1",
      "sources": {
        "s8acbddf64524": "https://github.com/redis/redis/blob/8.10.1/src/setproctitle.c#L87-L316",
        "s73712fc76373": "https://github.com/redis/redis/blob/8.10.1/src/server.h#L139",
        "s85ad7553fc73": "https://github.com/redis/redis/blob/8.10.1/src/server.c#L8096-L8134",
        "s93dab0c2e9b6": "https://github.com/redis/redis/blob/8.10.1/src/server.c#L8323-L8339",
        "sd5012aab4615": "https://github.com/redis/redis/blob/8.10.1/src/server.c#L7877-L7890",
        "s9da8c6b4cad3": "https://github.com/redis/redis/blob/8.10.1/src/config.c#L3293-L3298"
      }
    },
    "redis-image-next": {
      "name": "docker-library-redis v8.10.1 source",
      "basis": "3b10654333bfc145b9eeed55c4bf495a81ac8ec0",
      "sources": {
        "s01366557fd01": "https://github.com/redis/docker-library-redis/blob/3b10654333bfc145b9eeed55c4bf495a81ac8ec0/alpine/Dockerfile#L82-L87",
        "s98cb08352320": "https://github.com/redis/docker-library-redis/blob/3b10654333bfc145b9eeed55c4bf495a81ac8ec0/alpine/docker-entrypoint.sh#L150-L184"
      }
    },
    "grpc-middleware-next": {
      "name": "go-grpc-middleware source",
      "basis": "v2.3.4",
      "sources": {
        "s9ceae9749237": "https://github.com/grpc-ecosystem/go-grpc-middleware/blob/v2.3.4/interceptors/auth/auth.go#L26-L50"
      }
    },
    "grpc-go-next": {
      "name": "grpc-go v1.84.0 source",
      "basis": "v1.84.0",
      "sources": {
        "se3a03fe2ecbb": "https://github.com/grpc/grpc-go/blob/v1.84.0/server.go#L805-L815",
        "s1b5fd710191a": "https://github.com/grpc/grpc-go/blob/v1.84.0/server.go#L1207-L1241",
        "sfae3995885a0": "https://github.com/grpc/grpc-go/blob/v1.84.0/server.go#L1278-L1290",
        "s78300b2783ca": "https://github.com/grpc/grpc-go/blob/v1.84.0/server.go#L1440-L1450"
      }
    },
    "argo": {
      "name": "Argo CD v3.6.7 source",
      "basis": "803c55c4f03d8800ec228b9c24dd302c23df2ec1",
      "sources": {
        "s98ae57a09c0c": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/docs/operator-manual/observability.md#L55-L56",
        "s75954aa87ea0": "https://github.com/argoproj/argo-cd/releases/tag/v3.6.6",
        "s8c93b53b9cbb": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/docs/operator-manual/observability.md#L64-L95",
        "s9cd362c4d6e2": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/docs/operator-manual/observability.md#L50-L51",
        "s230af7c75ee6": "https://github.com/argoproj/argo-cd/releases/tag/v3.6.4",
        "s784ab19d6248": "https://github.com/argoproj/argo-cd/releases/tag/v3.5.9",
        "s289e24d2d7e4": "https://github.com/argoproj/argo-cd/releases/tag/v3.5.4",
        "sfcfc6b1ae356": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/server/argocd-server-service.yaml#L9-L20",
        "sdc86d7de6d3e": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/cmd/argocd-server/commands/argocd_server.go#L310-L327",
        "s125395d66787": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L513-L536",
        "s07987b9225af": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L669-L678",
        "sedbbc78960bf": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/metrics/metrics.go#L74-L100",
        "s150ede7bfdd1": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/util/profile/profile.go#L11-L30",
        "s7162e04513aa": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/cmd/argocd-repo-server/commands/argocd_repo_server.go#L181-L213",
        "sbb065aaea622": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/server/argocd-server-deployment.yaml#L444-L446",
        "sdec8ade92376": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/server/argocd-server-deployment.yaml#L513-L519",
        "s64018feea491": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/cmd/argocd-repo-server/commands/argocd_repo_server.go#L255-L279",
        "sdacc05b00947": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/repo-server/argocd-repo-server-deployment.yaml#L399-L416",
        "s062af837c0c8": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/application-controller/argocd-application-controller-statefulset.yaml#L404-L409",
        "s3e03335ff942": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/common/common.go#L75-L92",
        "se770ff49adbb": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/cmd/argocd-applicationset-controller/commands/applicationset_controller.go#L310-L312",
        "s1bea2a10984c": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/applicationset-controller/argocd-applicationset-controller-service.yaml#L9-L20",
        "s7cd90dbbb787": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/cmd/argocd-notification/commands/argocd_notification.go#L146-L151",
        "s294725520503": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/notification/argocd-notifications-controller-metrics-service.yaml#L9-L16",
        "se102d8641f9b": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/cmd/argocd-dex/commands/argocd_dex.go#L82-L119",
        "s174b4284ba3d": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/cmd/argocd-dex/commands/argocd_dex.go#L143-L146",
        "scc3d898c1826": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/util/dex/config.go#L17-L198",
        "sac640f90afe1": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/dex/argocd-dex-server-service.yaml#L9-L25",
        "s0d66a192ac9e": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/redis/argocd-redis-deployment.yaml#L18-L59",
        "s20e7f2916ef4": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/util/cache/cache.go#L251-L256",
        "sd17cb461e090": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/repo-server/argocd-repo-server-network-policy.yaml#L9-L35",
        "s99e638995c53": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/redis/argocd-redis-network-policy.yaml#L9-L28",
        "saf06e98c1d5a": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/dex/argocd-dex-server-network-policy.yaml#L9-L29",
        "s70b0d4794cf4": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/server/argocd-server-network-policy.yaml#L9-L16",
        "s73524529572a": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/application-controller/argocd-application-controller-network-policy.yaml#L9-L19",
        "sd60ab82de35f": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/applicationset-controller/argocd-applicationset-controller-network-policy.yaml#L9-L22",
        "s1501722534de": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/notification/argocd-notifications-controller-network-policy.yaml#L9-L20",
        "s4af215fcf6bf": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/util/settings/settings.go#L1751-L1764",
        "sc1e03a481f55": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/server/argocd-server-deployment.yaml#L121-L126",
        "s7005cf1e35b0": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/config/argocd-cmd-params-cm.yaml#L1-L7",
        "s632edd9e074e": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/config/argocd-rbac-cm.yaml#L1-L7",
        "s7285c4ba1f5f": "https://github.com/argoproj/argo-cd/blob/v3.6.7/common/common.go#L89-L90",
        "s21238b3b88f5": "https://github.com/argoproj/argo-cd/blob/v3.6.7/cmd/argocd-repo-server/commands/argocd_repo_server.go#L255-L258",
        "sa4768433452e": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/cmd/argocd-application-controller/commands/argocd_application_controller.go#L191-L208",
        "s6676f13744cd": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/cmd/argocd-application-controller/commands/argocd_application_controller.go#L265-L266",
        "sc09943cebc65": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/reposerver/server.go#L49-L85",
        "s00fc5177ab2f": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/reposerver/server.go#L94-L150",
        "s452135eb237c": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/util/tls/tls.go#L477-L555",
        "sbe2820cd3c7d": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/dex/argocd-dex-server-deployment.yaml#L38-L43",
        "s0546f59ac7c5": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/cmd/argocd/commands/admin/redis_initial_password.go#L21-L88",
        "sfe31b2c963d0": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/util/rbac/rbac.go#L456-L469",
        "s76388cf6af21": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/util/rbac/rbac.go#L552-L560",
        "s3ef5f0b7b7b0": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/util/rbac/rbac.go#L401-L427",
        "s24c521b1bcc1": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/util/rbac/rbac.go#L316-L348",
        "s4a1294fb1471": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/util/rbac/rbac.go#L35-L42",
        "s6500457e744d": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/controller/appcontroller.go#L293-L295",
        "sf97133130986": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/controller/appcontroller.go#L969",
        "se8df26c9089f": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/controller/metrics/metrics.go#L194-L229",
        "s7cbb3434f946": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/reposerver/repository/repository.go#L1424-L1440",
        "s8e326078c3ea": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/base/redis/kustomization.yaml#L12-L14",
        "s7263c72751d9": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/manifests/install.yaml#L35582",
        "s9d0540a27282": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L351-L360",
        "s3a439e284046": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L675-L676",
        "s303c7b895900": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L908-L923",
        "s0ddad02c8c92": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L987-L1011",
        "s42177549338e": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L1055-L1117",
        "sd05b2e5767ba": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L1590-L1629",
        "sa429f21a523e": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/application/application.go#L289-L334",
        "se34af21f63cf": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/application/application.go#L350-L358",
        "s939351a0a592": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/session/session.go#L99-L107",
        "s1a3fa8dbd655": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/version/version.go#L75-L82",
        "s98a3e41cb5ed": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/settings/settings.go#L199-L208",
        "sc2e625071f07": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/reposerver/repository/repository.go#L93-L112",
        "sc7ea06b8ab1c": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/reposerver/repository/repository.go#L241-L268",
        "se92356be2423": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/reposerver/repository/repository.go#L652-L739",
        "sba43e328049e": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L37",
        "scc7462f46185": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L1018-L1030",
        "s51649f2058aa": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L1038-L1053",
        "s6226c34dba1e": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/pkg/apiclient/session/session.pb.go#L417-L494",
        "s4881b0806b10": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/pkg/apiclient/version/version.pb.go#L262-L295",
        "sed3278dff892": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/pkg/apiclient/settings/settings.pb.go#L969-L1024",
        "s79eba86b4d8a": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L932-L940",
        "s34a82f607679": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L1015-L1016",
        "s7f1c2781d2a0": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L1779",
        "s5350778dcb43": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L999-L1011",
        "s550c0d2fd7b4": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/go.mod#L70-L71",
        "s581cc9d0ebfd": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/go.mod#L119",
        "sbacbae1eb9d8": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/docs/operator-manual/upgrading/3.5-3.6.md#L8-L21",
        "s11c7e0a0b038": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/docs/operator-manual/upgrading/3.5-3.6.md#L27-L99",
        "sc7b5cbd22c83": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/docs/operator-manual/upgrading/3.5-3.6.md#L114-L116",
        "s41e2e96dff34": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/docs/operator-manual/upgrading/3.5-3.6.md#L180-L190",
        "sc80788a9f94f": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/server/server.go#L1197-L1206",
        "s99decca9dca0": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/docs/operator-manual/security.md#L43-L65",
        "s97ec3cf02c38": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/docs/operator-manual/webhook.md#L277",
        "se91042d518fc": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/docs/operator-manual/webhook.md#L346",
        "s6a65bd923141": "https://github.com/argoproj/argo-cd/blob/803c55c4f03d8800ec228b9c24dd302c23df2ec1/docs/operator-manual/webhook.md#L388"
      }
    },
    "argo-3513": {
      "name": "Argo CD v3.5.13 source",
      "basis": "f06be9c84754e68044daa1c816a003d127739643",
      "sources": {
        "sc5f2b058959a": "https://github.com/argoproj/argo-cd/blob/f06be9c84754e68044daa1c816a003d127739643/util/settings/settings.go#L478-L494",
        "seea316315d38": "https://github.com/argoproj/argo-cd/blob/f06be9c84754e68044daa1c816a003d127739643/server/server.go#L916-L924",
        "sbc73078c4862": "https://github.com/argoproj/argo-cd/blob/f06be9c84754e68044daa1c816a003d127739643/server/server.go#L999-L1000",
        "s6dd868d1f53f": "https://github.com/argoproj/argo-cd/blob/f06be9c84754e68044daa1c816a003d127739643/go.mod#L68-L69",
        "sfadad5352178": "https://github.com/argoproj/argo-cd/blob/f06be9c84754e68044daa1c816a003d127739643/go.mod#L115",
        "s761a47a34cb3": "https://github.com/argoproj/argo-cd/blob/f06be9c84754e68044daa1c816a003d127739643/manifests/base/dex/argocd-dex-server-deployment.yaml#L38-L42",
        "s89ca4aabf1c2": "https://github.com/argoproj/argo-cd/blob/f06be9c84754e68044daa1c816a003d127739643/manifests/install.yaml#L32491",
        "s5e02db9ff176": "https://github.com/argoproj/argo-cd/blob/f06be9c84754e68044daa1c816a003d127739643/cmd/argocd-repo-server/commands/argocd_repo_server.go#L258-L264",
        "sd787675a7c92": "https://github.com/argoproj/argo-cd/blob/f06be9c84754e68044daa1c816a003d127739643/cmd/argocd-dex/commands/argocd_dex.go#L82-L119",
        "s0e58bf89662c": "https://github.com/argoproj/argo-cd/blob/f06be9c84754e68044daa1c816a003d127739643/server/server.go#L1264"
      }
    },
    "argo-353": {
      "name": "Argo CD v3.5.3 source",
      "basis": "c9c369efcc5b2a0bd720803f8d14a1c3eaddf579",
      "sources": {
        "s47c1cdf2b9e0": "https://github.com/argoproj/argo-cd/blob/c9c369efcc5b2a0bd720803f8d14a1c3eaddf579/manifests/base/dex/argocd-dex-server-deployment.yaml#L40",
        "sd94bce49cbb4": "https://github.com/argoproj/argo-cd/blob/c9c369efcc5b2a0bd720803f8d14a1c3eaddf579/go.mod#L69",
        "sc491b902058a": "https://github.com/argoproj/argo-cd/blob/c9c369efcc5b2a0bd720803f8d14a1c3eaddf579/go.mod#L68",
        "s774ef5b5febe": "https://github.com/argoproj/argo-cd/blob/c9c369efcc5b2a0bd720803f8d14a1c3eaddf579/go.sum#L521-L524",
        "seed01984c64f": "https://github.com/argoproj/argo-cd/blob/c9c369efcc5b2a0bd720803f8d14a1c3eaddf579/go.mod#L115",
        "s984568b27d03": "https://github.com/argoproj/argo-cd/blob/c9c369efcc5b2a0bd720803f8d14a1c3eaddf579/go.sum#L1259-L1260",
        "s6d4515def993": "https://github.com/argoproj/argo-cd/blob/c9c369efcc5b2a0bd720803f8d14a1c3eaddf579/server/server.go#L1715",
        "s73f95d35b6a3": "https://github.com/argoproj/argo-cd/blob/c9c369efcc5b2a0bd720803f8d14a1c3eaddf579/server/server.go#L973-L974",
        "se1742d8dba7c": "https://github.com/argoproj/argo-cd/blob/c9c369efcc5b2a0bd720803f8d14a1c3eaddf579/server/server.go#L973-L985"
      }
    },
    "argo-advisories": {
      "name": "Argo CD security advisories",
      "basis": "unknown",
      "sources": {
        "s4326cbfe049f": "https://github.com/argoproj/argo-cd/security/advisories/GHSA-fw5c-w8rc-j7fx",
        "sd2155a6d4e4b": "https://github.com/argoproj/argo-cd/security/advisories/GHSA-9v9p-x54c-58gc",
        "sd26433f48380": "https://github.com/argoproj/argo-cd/security/advisories/GHSA-32j2-vqvw-hj3m",
        "sb1c9d3504132": "https://github.com/argoproj/argo-cd/security/advisories/GHSA-43vj-mr2c-f2gw",
        "sdf2342f021e2": "https://github.com/argoproj/argo-cd/security/advisories/GHSA-88wr-8qw5-5gwv",
        "sa74b3e394d12": "https://github.com/argoproj/argo-cd/security/advisories/GHSA-fjhc-m6c2-3224",
        "s29d8b4b2485d": "https://github.com/argoproj/argo-cd/security/advisories/GHSA-w7rw-fg89-2cjf",
        "s9e80b56b6df7": "https://github.com/argoproj/argo-cd/security/advisories/GHSA-q4f6-wc8m-r246",
        "s0af3d0d732c4": "https://github.com/argoproj/argo-cd/security/advisories/GHSA-v2hj-322q-6cg4",
        "s6b8604661f0a": "https://github.com/argoproj/argo-cd/security/advisories/GHSA-8cfq-7w4v-ggm3",
        "s76b00f029d2b": "https://github.com/argoproj/argo-cd/security/advisories/GHSA-4439-h7jw-5cjj",
        "s233827061cd2": "https://github.com/argoproj/argo-cd/security/advisories/GHSA-fmxq-cgp8-87wp",
        "s4ae7acebdb44": "https://github.com/argoproj/argo-cd/security/advisories/GHSA-hr74-g9pw-j38m",
        "s9cba359f7c07": "https://github.com/argoproj/argo-cd/security/advisories/GHSA-m3vr-7329-44ww",
        "s4a1b691a50e6": "https://github.com/argoproj/argo-cd/security/advisories/GHSA-mfgm-4p7x-3ccr"
      }
    },
    "flux-oidc": {
      "name": "Flux OIDC introduction",
      "basis": "v2.9",
      "sources": {
        "s1ea193b2b3cc": "https://fluxcd.io/blog/2026/06/flux-v2.9.0/"
      }
    },
    "argo-docs": {
      "name": "Argo CD documentation",
      "basis": "unknown",
      "sources": {
        "s51e21b74ece6": "https://argo-cd.readthedocs.io/en/stable/operator-manual/security/",
        "s02463a4fb268": "https://argo-cd.readthedocs.io/en/stable/operator-manual/secret-management/",
        "s2efb9ee633af": "https://argo-cd.readthedocs.io/en/stable/getting_started/",
        "sc2590df86f4e": "https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/",
        "sf5f1c41f89bd": "https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/",
        "s3767d400e364": "https://argo-cd.readthedocs.io/en/stable/operator-manual/ingress/",
        "sdac90731b97d": "https://argo-cd.readthedocs.io/en/stable/operator-manual/webhook/",
        "s9357e3b59e84": "https://argo-cd.readthedocs.io/en/stable/user-guide/projects/"
      }
    },
    "flux": {
      "name": "Flux documentation",
      "basis": "unknown",
      "sources": {
        "s493859f3b848": "https://fluxcd.io/flux/security/best-practices/",
        "s4dcd744a2444": "https://fluxcd.io/flux/guides/mozilla-sops/",
        "sd8618bbbc628": "https://fluxcd.io/flux/components/source/ocirepositories/#secret-reference",
        "sf3f80d9941c8": "https://fluxcd.io/flux/installation/configuration/multitenancy/",
        "s0669b973542c": "https://fluxcd.io/flux/security/#controller-permissions",
        "s13bd7f0204b0": "https://fluxcd.io/flux/installation/bootstrap/github/",
        "s8759854c1bdf": "https://fluxcd.io/flux/components/image/imageupdateautomations/",
        "s0acf42beed45": "https://fluxcd.io/flux/guides/webhook-receivers/",
        "s35bb9a844dcf": "https://fluxcd.io/flux/components/notification/receivers/"
      }
    },
    "dex": {
      "name": "Dex source",
      "basis": "v2.46.1",
      "sources": {
        "s18c45a2a7b30": "https://github.com/dexidp/dex/compare/v2.46.0...v2.46.1",
        "se1919d33bc2f": "https://github.com/dexidp/dex/blob/v2.46.1/cmd/dex/serve.go#L166-L214",
        "s17e1206bfe9c": "https://github.com/dexidp/dex/blob/v2.46.1/cmd/dex/serve.go#L600-L631",
        "s29c58d852177": "https://github.com/dexidp/dex/blob/v2.46.1/cmd/dex/config.go#L382-L392",
        "s687506018b4e": "https://github.com/dexidp/dex/blob/v2.46.1/server/apiserver/api.go#L22-L50",
        "s156b9a4aeebb": "https://github.com/dexidp/dex/blob/v2.46.1/server/apiserver/clients.go#L12-L77",
        "s63dfaf55d29d": "https://github.com/dexidp/dex/blob/v2.46.1/server/apiserver/identities.go#L39-L151",
        "sb89903387ade": "https://github.com/dexidp/dex/blob/v2.46.1/server/apiserver/mfa.go#L68-L195",
        "s1393208e976f": "https://github.com/dexidp/dex/blob/v2.46.1/server/apiserver/sessions.go#L13-L40",
        "s72c022ef2687": "https://github.com/dexidp/dex/blob/v2.46.1/server/apiserver/sessions.go#L42-L129",
        "s60ec4e367d8a": "https://github.com/dexidp/dex/blob/v2.46.1/server/apiserver/sessions.go#L131-L197",
        "scc9b63865fc0": "https://github.com/dexidp/dex/blob/v2.46.1/server/apiserver/sessions.go#L199-L230",
        "s2bba5e7643eb": "https://github.com/dexidp/dex/blob/v2.46.1/server/apiserver/passwords.go#L16-L179",
        "sac8c00007fe1": "https://github.com/dexidp/dex/blob/v2.46.1/server/apiserver/refresh.go#L11-L108",
        "sf88a147d76a5": "https://github.com/dexidp/dex/blob/v2.46.1/server/tokens/refresh_store.go#L274-L326",
        "s8c049ae224d8": "https://github.com/dexidp/dex/blob/v2.46.1/server/backchannel/backchannel.go#L70-L159",
        "sbccd2fa0a628": "https://github.com/dexidp/dex/blob/v2.46.1/server/server.go#L108-L114",
        "sc67c53634655": "https://github.com/dexidp/dex/releases/tag/v2.46.0",
        "s33212f3d554d": "https://github.com/dexidp/dex/blob/v2.46.1/pkg/featureflags/set.go#L12-L29",
        "sd6f61790b253": "https://github.com/dexidp/dex/blob/v2.46.1/pkg/featureflags/flag.go#L14-L22",
        "s0b29ca58e1bf": "https://github.com/dexidp/dex/blob/v2.46.1/cmd/dex/serve.go#L224-L250",
        "sda646cc1c654": "https://github.com/dexidp/dex/blob/v2.46.1/cmd/dex/serve.go#L387",
        "s4ad982ce6958": "https://github.com/dexidp/dex/blob/v2.46.1/storage/static.go#L25-L39",
        "sc0d531ca2da5": "https://github.com/dexidp/dex/blob/v2.46.1/.github/workflows/release.yaml#L3-L15",
        "s103d9d5b470f": "https://github.com/dexidp/dex/blob/v2.46.1/.github/workflows/artifacts.yaml#L52-L91",
        "sfd1833cd6a10": "https://github.com/dexidp/dex/blob/v2.46.1/.github/workflows/artifacts.yaml#L126-L142",
        "sb1d6c73afee3": "https://github.com/dexidp/dex/blob/v2.46.1/.github/workflows/release.yaml#L10-L24",
        "sb5d4e03f43e3": "https://github.com/dexidp/dex/blob/v2.46.1/.github/workflows/artifacts.yaml#L103-L109",
        "s3631a586a59a": "https://github.com/dexidp/dex/blob/v2.46.1/.github/workflows/artifacts.yaml#L145-L148",
        "s59718ea80458": "https://github.com/dexidp/dex/blob/v2.46.1/.github/workflows/artifacts.yaml#L206-L212"
      }
    },
    "dex-deployed": {
      "name": "Dex source",
      "basis": "v2.45.1",
      "sources": {
        "s55b453f266f3": "https://github.com/dexidp/dex/blob/v2.45.1/cmd/dex/config.go#L255-L265",
        "s3b9512b79dea": "https://github.com/dexidp/dex/blob/v2.45.1/cmd/dex/serve.go#L151-L199",
        "s4da116cf17b5": "https://github.com/dexidp/dex/blob/v2.45.1/cmd/dex/serve.go#L209-L235",
        "s68762857b08b": "https://github.com/dexidp/dex/blob/v2.45.1/cmd/dex/serve.go#L363",
        "s397fba865163": "https://github.com/dexidp/dex/blob/v2.45.1/storage/static.go#L25-L39",
        "s1b49644d7540": "https://github.com/dexidp/dex/blob/v2.45.1/cmd/dex/serve.go#L553-L563",
        "sdcf6795c44ea": "https://github.com/dexidp/dex/blob/v2.45.1/server/api.go#L34-L104",
        "s6e835c285f05": "https://github.com/dexidp/dex/blob/v2.45.1/server/api.go#L189-L431",
        "s962b902c899e": "https://github.com/dexidp/dex/blob/v2.45.1/.github/workflows/release.yaml#L3-L24",
        "s94b27f414052": "https://github.com/dexidp/dex/blob/v2.45.1/.github/workflows/artifacts.yaml#L52-L91",
        "s5b7f1f0efe07": "https://github.com/dexidp/dex/blob/v2.45.1/.github/workflows/artifacts.yaml#L103-L109",
        "sb5594484c0a3": "https://github.com/dexidp/dex/blob/v2.45.1/.github/workflows/artifacts.yaml#L126-L148",
        "s5fca5a23981a": "https://github.com/dexidp/dex/blob/v2.45.1/.github/workflows/artifacts.yaml#L206-L212"
      }
    },
    "redis-image": {
      "name": "docker-library-redis v8.2.3 source",
      "basis": "bcbc692165ce2241e194035041c5b5e01d2e1a5f",
      "sources": {
        "s67a2f7553c9a": "https://github.com/redis/docker-library-redis/blob/bcbc692165ce2241e194035041c5b5e01d2e1a5f/alpine/Dockerfile#L81-L87",
        "s30643c91686d": "https://github.com/redis/docker-library-redis/blob/bcbc692165ce2241e194035041c5b5e01d2e1a5f/alpine/Dockerfile#L151-L154",
        "sd04db8453288": "https://github.com/redis/docker-library-redis/blob/bcbc692165ce2241e194035041c5b5e01d2e1a5f/alpine/docker-entrypoint.sh#L93-L111",
        "sf4af61ff2672": "https://github.com/redis/docker-library-redis/blob/bcbc692165ce2241e194035041c5b5e01d2e1a5f/alpine/docker-entrypoint.sh#L150-L184"
      }
    },
    "redis-source": {
      "name": "Redis source",
      "basis": "8.2.3",
      "sources": {
        "s667fc16bf18f": "https://github.com/redis/redis/blob/8.2.3/src/server.h#L142-L143",
        "saa497d27f72f": "https://github.com/redis/redis/blob/8.2.3/src/server.c#L2199-L2221",
        "s0f96763525b7": "https://github.com/redis/redis/blob/8.2.3/src/server.c#L2638-L2673",
        "s9b50a7c52721": "https://github.com/redis/redis/blob/8.2.3/src/server.c#L2983-L2996",
        "sfc4931194892": "https://github.com/redis/redis/blob/8.2.3/src/server.c#L7369-L7408",
        "sad31935cbfd5": "https://github.com/redis/redis/blob/8.2.3/src/server.c#L7593-L7607",
        "s798e4cb2e0da": "https://github.com/redis/redis/blob/8.2.3/src/server.c#L7172-L7184",
        "s514f74f25aeb": "https://github.com/redis/redis/blob/8.2.3/src/setproctitle.c#L164-L316",
        "sc2c8077e667c": "https://github.com/redis/redis/blob/8.2.3/src/config.h#L199-L204",
        "s41802d8e64f5": "https://github.com/redis/redis/blob/8.2.3/src/config.c#L3088",
        "s8623193029f8": "https://github.com/redis/redis/blob/8.2.3/src/setproctitle.c#L87-L161",
        "sa8561a476c47": "https://github.com/redis/redis/blob/8.2.3/src/setproctitle.c#L53-L55"
      }
    },
    "curl": {
      "name": "curl",
      "basis": "curl-8_14_1",
      "sources": {
        "s3db522258e44": "https://raw.githubusercontent.com/curl/curl/curl-8_14_1/docs/cmdline-opts/header.md",
        "s9537bb790553": "https://github.com/curl/curl/blob/curl-8_14_1/docs/cmdline-opts/data-binary.md#L4-L32",
        "sd3b039bafbf6": "https://github.com/curl/curl/blob/curl-8_14_1/docs/cmdline-opts/data.md#L4-L49"
      }
    },
    "python": {
      "name": "Python documentation",
      "basis": "unknown",
      "sources": {
        "s7a54556e5dac": "https://docs.python.org/3/library/hmac.html",
        "s31fccd7d50e5": "https://docs.python.org/3/library/sys.html#sys.stdin"
      }
    },
    "grpc-middleware": {
      "name": "go-grpc-middleware source",
      "basis": "v2.3.3",
      "sources": {
        "s9ec5783f5bab": "https://github.com/grpc-ecosystem/go-grpc-middleware/blob/v2.3.3/interceptors/auth/auth.go#L26-L50",
        "s4413e7e06e93": "https://github.com/grpc-ecosystem/go-grpc-middleware/blob/v2.3.3/interceptors/auth/auth.go#L52-L70",
        "s38deb43fcd65": "https://github.com/grpc-ecosystem/go-grpc-middleware/blob/v2.3.3/interceptors/logging/interceptors.go#L209-L212",
        "se4ca59a60a0e": "https://github.com/grpc-ecosystem/go-grpc-middleware/blob/v2.3.3/interceptors/server.go#L16-L28",
        "sf6f4e6a293d3": "https://github.com/grpc-ecosystem/go-grpc-middleware/blob/v2.3.3/interceptors/callmeta.go#L38-L45",
        "s71c21e4cdbaf": "https://github.com/grpc-ecosystem/go-grpc-middleware/blob/v2.3.3/.bingo/go.mod#L1",
        "sa4598ce2f73d": "https://github.com/grpc-ecosystem/go-grpc-middleware/blob/v2.3.3/examples/go.mod#L1",
        "sf540911a60b0": "https://github.com/grpc-ecosystem/go-grpc-middleware/blob/v2.3.3/interceptors/logging/examples/go.mod#L1",
        "s7225a1c63c9c": "https://github.com/grpc-ecosystem/go-grpc-middleware/blob/v2.3.3/providers/prometheus/go.mod#L1"
      }
    },
    "grpc-middleware-prom": {
      "name": "go-grpc-middleware providers/prometheus source",
      "basis": "v1.1.0",
      "sources": {
        "sbb37d9bfd450": "https://github.com/grpc-ecosystem/go-grpc-middleware/blob/providers/prometheus/v1.1.0/providers/prometheus/server_metrics.go#L150-L155",
        "s11f89487025a": "https://github.com/grpc-ecosystem/go-grpc-middleware/blob/providers/prometheus/v1.1.0/LICENSE",
        "s070c3fe7ccfe": "https://github.com/grpc-ecosystem/go-grpc-middleware/blob/providers/prometheus/v1.1.0/providers/prometheus/server_metrics.go#L7",
        "s451c5bbaca48": "https://github.com/grpc-ecosystem/go-grpc-middleware/blob/providers/prometheus/v1.1.0/providers/prometheus/go.mod#L6"
      }
    },
    "grpc-go": {
      "name": "grpc-go v1.81.1 source",
      "basis": "caf0772c2bcb8bc15d43eb53448e921f34f0b7e8",
      "sources": {
        "sd6f265b97017": "https://github.com/grpc/grpc-go/blob/v1.81.1/server.go#L481-L489",
        "s7f712ff2fcd0": "https://github.com/grpc/grpc-go/blob/v1.81.1/server.go#L691-L710",
        "s0fdc41207dd8": "https://github.com/grpc/grpc-go/blob/caf0772c2bcb8bc15d43eb53448e921f34f0b7e8/server.go#L79-L84",
        "s5a39fca6ceeb": "https://github.com/grpc/grpc-go/blob/caf0772c2bcb8bc15d43eb53448e921f34f0b7e8/stats/opentelemetry/csm/observability.go#L41-L57",
        "se04d5024dfba": "https://github.com/grpc/grpc-go/blob/v1.81.1/server.go#L757-L793",
        "s9b3b1bb96432": "https://github.com/grpc/grpc-go/blob/v1.81.1/server.go#L1212-L1245",
        "se661d06557fb": "https://github.com/grpc/grpc-go/blob/v1.81.1/server.go#L1430",
        "s9e56a9214565": "https://github.com/grpc/grpc-go/blob/v1.81.1/server.go#L1853-L1857",
        "sb4ab78a762fd": "https://github.com/grpc/grpc-go/blob/v1.81.1/interceptor.go#L65-L72",
        "s342208064b4f": "https://github.com/grpc/grpc-go/blob/v1.81.1/cmd/protoc-gen-go-grpc/go.mod#L1",
        "s90e76e9ef9cf": "https://github.com/grpc/grpc-go/blob/v1.81.1/examples/go.mod#L1",
        "sb410d3246985": "https://github.com/grpc/grpc-go/blob/v1.81.1/gcp/observability/go.mod#L1",
        "s5b23c5ca5576": "https://github.com/grpc/grpc-go/blob/v1.81.1/interop/observability/go.mod#L1",
        "s763fdf228f24": "https://github.com/grpc/grpc-go/blob/v1.81.1/interop/xds/go.mod#L1",
        "s53ec4d2497b4": "https://github.com/grpc/grpc-go/blob/v1.81.1/security/advancedtls/go.mod#L1",
        "s11e1ee6bc55c": "https://github.com/grpc/grpc-go/blob/v1.81.1/stats/opencensus/go.mod#L1",
        "s144519a15f3a": "https://github.com/grpc/grpc-go/blob/v1.81.1/test/tools/go.mod#L1"
      }
    },
    "official-images": {
      "name": "Docker Official Images library definitions",
      "basis": "1ff8d41b352de957628be66246d3af2996948c75",
      "sources": {
        "s385d77aa2bdf": "https://github.com/docker-library/official-images/blob/1ff8d41b352de957628be66246d3af2996948c75/library/redis#L7-L19",
        "s8ab40bf97d9f": "https://github.com/docker-library/official-images/blob/f80a67f648fe5f70e6708772537c48237dfbe39b/library/redis#L39-L43"
      }
    },
    "official-images-docs": {
      "name": "Docker Official Images README",
      "basis": "326d6f326e8ed6ea7b66fcc53c6b78dd22334a2d",
      "sources": {
        "s79cc3f715062": "https://github.com/docker-library/official-images/blob/326d6f326e8ed6ea7b66fcc53c6b78dd22334a2d/README.md#L369",
        "sb8f4661bdd1f": "https://github.com/docker-library/official-images/blob/326d6f326e8ed6ea7b66fcc53c6b78dd22334a2d/README.md#L413-L415"
      }
    }
  },
  "claims": {
    "git-boundary": {"text": "Repository writers exercise reconciliation permissions. Guide advice: review platform changes, separate tenants and scope credentials.", "components": ["argo-docs", "flux"], "sources": ["argo-docs:s51e21b74ece6", "flux:s493859f3b848"], "status": "REASONED"},
    "secret-storage": {"text": "Guide advice: protect bootstrap, registry, cluster, webhook and decryption credentials; commit only encrypted secrets and keep SOPS/age keys out of Git.", "components": ["argo-docs", "flux"], "sources": ["argo-docs:s02463a4fb268", "flux:s4dcd744a2444", "flux:sd8618bbbc628"], "status": "REASONED"},
    "egress": {"text": "Guide advice: restrict fetch, API, identity and notification egress. Argo repository allowlists do not constrain remote bases or Helm dependencies.", "components": ["argo-docs", "flux"], "sources": ["argo-docs:s51e21b74ece6", "flux:sf3f80d9941c8"], "status": "REASONED"},
    "argo-bootstrap": {"text": "The Argo CD getting-started guide says \"You should delete the argocd-initial-admin-secret from the Argo CD namespace once you changed the password.\" Guide advice: rotate the initial admin password before deleting argocd-initial-admin-secret. Deletion alone does not rotate it.", "components": ["argo-docs"], "sources": ["argo-docs:s2efb9ee633af", "argo-docs:sc2590df86f4e"], "status": "REASONED"},
    "argo-sso": {"text": "The built-in admin is unrestricted. Argo CD recommends using admin only for initial configuration and then switching to local users or configuring SSO integration. Guide advice: configure named SSO roles and IdP MFA, then set admin.enabled=false.", "components": ["argo-docs"], "sources": ["argo-docs:sc2590df86f4e", "argo-docs:sf5f1c41f89bd"], "status": "REASONED"},
    "argo-origin": {"text": "Guide advice: keep the ClusterIP origin private behind authenticated TLS and protect both REST/browser and CLI/gRPC routes.", "components": ["argo-docs", "argo"], "sources": ["argo-docs:s2efb9ee633af", "argo-docs:s3767d400e364", "argo:sfcfc6b1ae356"], "status": "REASONED"},
    "argo-server": {"text": "Server defaults to 0.0.0.0:8080; the Service maps 80 and 443 to it.", "components": ["argo"], "sources": ["argo:sdc86d7de6d3e", "argo:sfcfc6b1ae356", "argo:s3e03335ff942"], "status": "REASONED"},
    "argo-tls": {"text": "Server --insecure/server.insecure defaults false and disables backend TLS, not authentication. Guide advice: use only behind protected TLS termination.", "components": ["argo", "argo-docs"], "sources": ["argo:sdc86d7de6d3e", "argo-docs:s3767d400e364"], "status": "REASONED"},
    "argo-client-tls": {"text": "argocd login --insecure skips client certificate verification; the server initially uses a self-signed certificate.", "components": ["argo-docs"], "sources": ["argo-docs:s2efb9ee633af", "argo-docs:s3767d400e364"], "status": "REASONED"},
    "argo-metrics": {"text": "Server HTTP metrics on 8083 are unauthenticated and bind to --address, not --metrics-address.", "components": ["argo"], "sources": ["argo:s125395d66787", "argo:s07987b9225af", "argo:sedbbc78960bf", "argo:s3e03335ff942", "argo:sdc86d7de6d3e"], "status": "REASONED"},
    "argo-profiler": {"text": "Server and repo-server pprof paths return 401 unless the profiler file contains exactly true with no newline; enabled profiling has no caller authentication.", "components": ["argo"], "sources": ["argo:s150ede7bfdd1", "argo:sedbbc78960bf", "argo:s7162e04513aa"], "status": "REASONED"},
    "argo-profiler-file": {"text": "ARGOCD_ENABLE_PROFILER_FILE_PATH defaults to /home/argocd/params/profiler.enabled; the server mounts ConfigMap key server.profile.enabled there.", "components": ["argo"], "sources": ["argo:s150ede7bfdd1", "argo:sbb065aaea622", "argo:sdec8ade92376"], "status": "REASONED"},
    "repo-grpc": {"text": "Repo-server gRPC binds 0.0.0.0:8081 with TLS by default; mTLS is skipped without the client CA, separate from the serving certificate.", "components": ["argo"], "sources": ["argo:s64018feea491", "argo:sdacc05b00947", "argo:s3e03335ff942", "argo:s7285c4ba1f5f", "argo:s21238b3b88f5"], "status": "REASONED"},
    "repo-http": {"text": "Repo-server HTTP metrics and health bind 0.0.0.0:8084 without an authentication wrapper.", "components": ["argo"], "sources": ["argo:s7162e04513aa", "argo:s64018feea491", "argo:s3e03335ff942", "argo:s7285c4ba1f5f", "argo:s21238b3b88f5"], "status": "REASONED"},
    "repo-limits": {"text": "Repo-server requires verified client certificates with a loaded client CA; missing or unstatable serving files trigger a session self-signed certificate, while an invalid present pair errors. No authorization interceptor appears, and the registered service handlers read no caller identity, so, from this source reading, any client completing the transport handshake can call its methods.", "components": ["argo"], "sources": ["argo:sc09943cebc65", "argo:s00fc5177ab2f", "argo:s452135eb237c", "argo:s7cbb3434f946", "argo:sc2e625071f07", "argo:sc7ea06b8ab1c", "argo:se92356be2423"], "status": "REASONED"},
    "controller-metrics": {"text": "Application-controller metrics, health and file-gated pprof share one plain-HTTP mux on a hardcoded 0.0.0.0 host; --metrics-port (default 8082) sets only the port, and the command defines no bind-address flag.", "components": ["argo"], "sources": ["argo:s062af837c0c8", "argo:sa4768433452e", "argo:s6676f13744cd", "argo:s3e03335ff942", "argo:s6500457e744d", "argo:sf97133130986", "argo:se8df26c9089f", "argo:s150ede7bfdd1"], "status": "REASONED"},
    "applicationset-webhook": {"text": "ApplicationSet webhook binds :7000; its container and Service declare 7000.", "components": ["argo"], "sources": ["argo:se770ff49adbb", "argo:s1bea2a10984c"], "status": "REASONED"},
    "applicationset-metrics": {"text": "ApplicationSet metrics bind :8080; its container and Service declare 8080.", "components": ["argo"], "sources": ["argo:se770ff49adbb", "argo:s1bea2a10984c"], "status": "REASONED"},
    "applicationset-health": {"text": "ApplicationSet health probes bind :8081 without a container or Service port declaration; missing declarations do not close sockets.", "components": ["argo"], "sources": ["argo:se770ff49adbb"], "status": "REASONED"},
    "notifications": {"text": "Notifications HTTP metrics bind 0.0.0.0:9001 without authentication; a metrics Service and TCP liveness probe exist without containerPort.", "components": ["argo"], "sources": ["argo:s7cd90dbbb787", "argo:s294725520503"], "status": "REASONED"},
    "dex-http": {"text": "Dex starts only with nonempty generated configuration; HTTP defaults to TLS on 0.0.0.0:5556 using /tmp/tls.crt and /tmp/tls.key.", "components": ["argo"], "sources": ["argo:se102d8641f9b", "argo:s174b4284ba3d", "argo:scc3d898c1826"], "status": "REASONED"},
    "dex-grpc": {"text": "Generated Dex gRPC uses 0.0.0.0:5557 without TLS or client-auth settings. For it, Dex v2.46.1 and v2.45.1 source set no transport credentials or authentication interceptor. In both, GetClient and CreateClient read no caller identity, and GetClient returns client secrets, including Argo CD's static client. Argo CD v3.6.7 deploys v2.46.0, whose code is that of v2.46.1; v3.5.13 deploys v2.45.1.", "components": ["argo", "argo-3513", "dex", "dex-deployed"], "sources": ["argo:scc3d898c1826", "argo:sac640f90afe1", "argo:sbe2820cd3c7d", "dex:se1919d33bc2f", "dex:s17e1206bfe9c", "dex:s29c58d852177", "dex:s687506018b4e", "dex:s156b9a4aeebb", "dex:s0b29ca58e1bf", "dex:sda646cc1c654", "dex:s4ad982ce6958", "dex-deployed:s55b453f266f3", "dex-deployed:s3b9512b79dea", "dex-deployed:s4da116cf17b5", "dex-deployed:s68762857b08b", "dex-deployed:s397fba865163", "dex-deployed:s1b49644d7540", "dex-deployed:sdcf6795c44ea", "argo-3513:s761a47a34cb3", "dex:s18c45a2a7b30"], "status": "REASONED"},
    "dex-grpc-warning": {"text": "Dex v2.46.1 logs a startup warning when grpc.tlsClientCA is unset: the gRPC API then lacks client-certificate authentication.", "components": ["argo", "argo-3513", "dex", "dex-deployed"], "sources": ["argo:scc3d898c1826", "argo:sac640f90afe1", "argo:sbe2820cd3c7d", "dex:se1919d33bc2f", "dex:s17e1206bfe9c", "dex:s29c58d852177", "dex:s687506018b4e", "dex:s156b9a4aeebb", "dex:s0b29ca58e1bf", "dex:sda646cc1c654", "dex:s4ad982ce6958", "dex-deployed:s55b453f266f3", "dex-deployed:s3b9512b79dea", "dex-deployed:s4da116cf17b5", "dex-deployed:s68762857b08b", "dex-deployed:s397fba865163", "dex-deployed:s1b49644d7540", "dex-deployed:sdcf6795c44ea", "argo-3513:s761a47a34cb3", "dex:s18c45a2a7b30"], "status": "REASONED"},
    "dex-image": {"text": "Dex v2.46.1 and v2.45.1 release workflows build pushed vX.Y.Z tags, tag the alpine variant by a semver rule and, when publishing, cosign-sign and attest the pushed ghcr.io digest. Argo CD's base names v2.46.0 at v3.6.7 and v2.45.1 at v3.5.13. On 2026-10-24 gh 2.101.0 verified the v2.45.1 digest's SLSA statement as signed by artifacts.yaml at 11d2eeb5, which this guide assesses built it.", "components": ["argo", "argo-3513", "dex", "dex-deployed"], "sources": ["argo:sbe2820cd3c7d", "dex:sc0d531ca2da5", "dex:s103d9d5b470f", "dex:sfd1833cd6a10", "dex:sb1d6c73afee3", "dex:sb5d4e03f43e3", "dex:s3631a586a59a", "dex:s59718ea80458", "dex-deployed:s962b902c899e", "dex-deployed:s94b27f414052", "dex-deployed:s5b7f1f0efe07", "dex-deployed:sb5594484c0a3", "dex-deployed:s5fca5a23981a", "argo-3513:s761a47a34cb3"], "status": "REASONED"},
    "dex-image-tree": {"text": "The Dex v2.46.1 and v2.45.1 release workflows build the images from the checked-out tree.", "components": ["argo", "argo-3513", "dex", "dex-deployed"], "sources": ["argo:sbe2820cd3c7d", "dex:sc0d531ca2da5", "dex:s103d9d5b470f", "dex:sfd1833cd6a10", "dex:sb1d6c73afee3", "dex:sb5d4e03f43e3", "dex:s3631a586a59a", "dex:s59718ea80458", "dex-deployed:s962b902c899e", "dex-deployed:s94b27f414052", "dex-deployed:s5b7f1f0efe07", "dex-deployed:sb5594484c0a3", "dex-deployed:s5fca5a23981a", "argo-3513:s761a47a34cb3"], "status": "REASONED"},
    "dex-v2461": {"text": "Argo CD v3.6.7 deploys Dex v2.46.0, whose code v2.46.1 repeats. In it, session, consent, identity and MFA handlers error unless api_sessions_identities_crud, declared false, is enabled, as DEX_API_SESSIONS_IDENTITIES_CRUD can do. Session handlers read, list or end sessions carrying user IDs, IP addresses and user agents; ending one tries, best-effort, to revoke the user's refresh tokens.", "components": ["argo", "dex"], "sources": ["dex:s687506018b4e", "dex:s63dfaf55d29d", "dex:sb89903387ade", "dex:s1393208e976f", "dex:s72c022ef2687", "dex:s60ec4e367d8a", "dex:scc9b63865fc0", "dex:sf88a147d76a5", "dex:s8c049ae224d8", "dex:sc67c53634655", "argo:sbe2820cd3c7d", "dex:s33212f3d554d", "dex:sd6f61790b253", "dex:s18c45a2a7b30"], "status": "REASONED"},
    "dex-353": {"text": "Argo CD v3.5.3 and v3.5.13 deploy Dex v2.45.1, not v2.46.x.", "components": ["argo", "argo-3513", "dex", "dex-deployed", "argo-353"], "sources": ["argo:sbe2820cd3c7d", "dex:sc0d531ca2da5", "dex:s103d9d5b470f", "dex:sfd1833cd6a10", "dex:sb1d6c73afee3", "dex:sb5d4e03f43e3", "dex:s3631a586a59a", "dex:s59718ea80458", "dex-deployed:s962b902c899e", "dex-deployed:s94b27f414052", "dex-deployed:s5b7f1f0efe07", "dex-deployed:sb5594484c0a3", "dex-deployed:s5fca5a23981a", "argo-3513:s761a47a34cb3", "argo-353:s47c1cdf2b9e0"], "status": "REASONED"},
    "dex-telemetry": {"text": "Dex telemetry uses HTTP on 0.0.0.0:5558; all three Dex ports have Services.", "components": ["argo"], "sources": ["argo:scc3d898c1826", "argo:sac640f90afe1"], "status": "REASONED"},
    "redis-password": {"text": "Redis receives --requirepass from argocd-redis/auth; secret-init generates and checks that Secret. The redis:8.2.3-alpine tag of v3.5.13, taken as built from docker-library-redis v8.2.3, uses Redis wildcard bind defaults and patches protected mode off; this holds for the public.ecr.aws image only if built from that recipe. The v8.10.1 recipe for v3.6.7 does the same (build not established).", "components": ["argo", "argo-3513", "redis-image", "redis-source", "redis-source-next", "redis-image-next"], "sources": ["argo:s0d66a192ac9e", "argo:s0546f59ac7c5", "argo:s8e326078c3ea", "argo:s7263c72751d9", "redis-image:s67a2f7553c9a", "redis-image:s30643c91686d", "redis-image:sd04db8453288", "redis-source:s667fc16bf18f", "redis-source:saa497d27f72f", "redis-source:s0f96763525b7", "redis-source:s9b50a7c52721", "argo-3513:s89ca4aabf1c2", "redis-source-next:s73712fc76373", "redis-image-next:s01366557fd01"], "status": "REASONED"},
    "redis-image-name": {"text": "The base Redis kustomization renames redis to public.ecr.aws/docker/library/redis, with tag 8.10.1-alpine at v3.6.7 and 8.2.3-alpine at v3.5.13. Docker Official Images lists redis:8.2.3-alpine as built from docker-library-redis bcbc6921. On 2026-10-24 ECR served Docker Hub's 8.2.3 index, whose annotations name that recipe; that build and later pulls are not established.", "components": ["argo", "argo-3513", "official-images", "official-images-docs"], "sources": ["argo:s0d66a192ac9e", "argo:s8e326078c3ea", "argo:s7263c72751d9", "official-images:s385d77aa2bdf", "official-images:s8ab40bf97d9f", "official-images-docs:sb8f4661bdd1f", "official-images-docs:s79cc3f715062", "argo-3513:s89ca4aabf1c2"], "status": "REASONED"},
    "redis-image-name-recipe": {"text": "The rendered install.yaml names the renamed Redis image. Docker Official Images gives redis:8.2.3-alpine the Directory alpine of docker-library-redis bcbc6921, and the index annotations that name that recipe are producer metadata.", "components": ["argo", "argo-3513", "official-images", "official-images-docs"], "sources": ["argo:s0d66a192ac9e", "argo:s8e326078c3ea", "argo:s7263c72751d9", "official-images:s385d77aa2bdf", "official-images:s8ab40bf97d9f", "official-images-docs:sb8f4661bdd1f", "official-images-docs:s79cc3f715062", "argo-3513:s89ca4aabf1c2"], "status": "REASONED"},
    "redis-argv": {"text": "Redis 8.2.3, which Argo CD v3.5.13 deploys, does not redact a password in its start-up arguments; on Linux, with set-proc-title at its default yes, its first title update zeroes the argument area and any environment strings directly after it before listeners open, leaving heap and setenv() copies. Whether that clears the REDIS_PASSWORD copy is not established. 8.10.1 reads the same.", "components": ["argo", "argo-3513", "redis-source", "redis-source-next"], "sources": ["argo:s0d66a192ac9e", "redis-source:sfc4931194892", "redis-source:sad31935cbfd5", "redis-source:s798e4cb2e0da", "redis-source:s514f74f25aeb", "redis-source:sc2c8077e667c", "redis-source:s41802d8e64f5", "redis-source:s8623193029f8", "redis-source:sa8561a476c47", "argo-3513:s89ca4aabf1c2", "redis-source-next:s85ad7553fc73", "redis-source-next:s93dab0c2e9b6", "redis-source-next:sd5012aab4615", "redis-source-next:s9da8c6b4cad3", "redis-source-next:s8acbddf64524"], "status": "REASONED"},
    "redis-modules": {"text": "The docker-library-redis bcbc6921 alpine entrypoint, on a redis-server start that is not Sentinel, passes each .so file in /usr/local/lib/redis/modules/ that is non-empty, not a directory, readable and executable with --loadmodule. Guide advice: that directory must not be writable by, or mounted from, untrusted sources.", "components": ["redis-image"], "sources": ["redis-image:sd04db8453288", "redis-image:sf4af61ff2672"], "status": "REASONED"},
    "redis-tls": {"text": "Base manifests configure no Redis TLS and the Argo Redis client defaults --redis-use-tls=false. Guide advice: protect traffic, Secret and cache.", "components": ["argo"], "sources": ["argo:s0d66a192ac9e", "argo:s20e7f2916ef4"], "status": "REASONED"},
    "component-policies": {"text": "Base policies restrict repo gRPC, Redis and Dex callers by component; enforcement needs a supporting CNI.", "components": ["argo"], "sources": ["argo:sd17cb461e090", "argo:s99e638995c53", "argo:saf06e98c1d5a"], "status": "REASONED"},
    "broad-policies": {"text": "Server policy allows all ingress; other metrics and ApplicationSet webhook allowances admit every namespace. Guide advice: narrow existing additive allowances and egress separately.", "components": ["argo"], "sources": ["argo:s70b0d4794cf4", "argo:s73524529572a", "argo:sd60ab82de35f", "argo:s1501722534de"], "status": "REASONED"},
    "argo-anonymous": {"text": "users.anonymous.enabled defaults off; anonymous callers otherwise inherit policy.default.", "components": ["argo", "argo-docs"], "sources": ["argo:s4af215fcf6bf", "argo-docs:sf5f1c41f89bd"], "status": "REASONED"},
    "argo-disable-auth": {"text": "server.disable.auth defaults false; inspect effective args and environment because anonymous-off does not compensate for disabled authentication.", "components": ["argo"], "sources": ["argo:sdc86d7de6d3e", "argo:sc1e03a481f55", "argo:s7005cf1e35b0"], "status": "REASONED"},
    "argo-default-role": {"text": "Base RBAC ConfigMap omits policy.default; the inspected loader supplies an empty role to the enforcer, which skips its additive default-role check. Default-role grants are additive and cannot be revoked by a later subject rule; define scoped policy.csv roles and group mappings.", "components": ["argo", "argo-docs"], "sources": ["argo:s632edd9e074e", "argo:sfe31b2c963d0", "argo:s76388cf6af21", "argo:s3ef5f0b7b7b0", "argo:s24c521b1bcc1", "argo:s4a1294fb1471", "argo-docs:sf5f1c41f89bd"], "status": "REASONED"},
    "argo-rbac-wiring": {"text": "argocd-server builds its enforcer for argocd-rbac-cm with the built-in policy and a claims enforcer, starts the ConfigMap loader, authenticates gRPC calls by default and stores claims, and passes the enforcer to API services; for example, application List filters on get and Create checks create. Per-handler coverage and runtime overrides remain unverified.", "components": ["argo"], "sources": ["argo:s9d0540a27282", "argo:s3a439e284046", "argo:s303c7b895900", "argo:s0ddad02c8c92", "argo:s42177549338e", "argo:sd05b2e5767ba", "argo:sa429f21a523e", "argo:se34af21f63cf", "argo:sfe31b2c963d0", "argo:s76388cf6af21"], "status": "REASONED"},
    "argo-auth-overrides": {"text": "argocd-server's gRPC interceptors authenticate calls by default unless auth is disabled. From this source reading, four services override that function for every method: health, session and version accept unauthenticated callers, and settings accepts them only for Get. v3.5.13 also has the health override.", "components": ["argo", "argo-3513"], "sources": ["argo:s0ddad02c8c92", "argo:sd05b2e5767ba", "argo:s939351a0a592", "argo:s1a3fa8dbd655", "argo:s98a3e41cb5ed", "argo:sba43e328049e", "argo:scc7462f46185", "argo:s51649f2058aa", "argo:s6226c34dba1e", "argo:s4881b0806b10", "argo:sed3278dff892", "argo:s7f1c2781d2a0", "argo:s5350778dcb43", "argo:s79eba86b4d8a", "argo:s34a82f607679", "argo-3513:seea316315d38", "argo-3513:sbc73078c4862"], "status": "REASONED"},
    "argo-auth-dispatch": {"text": "In Argo CD v3.5.3, the pinned go-grpc-middleware v2.3.3 calls an override on the service value that grpc-go v1.81.1 passes; as read, the interceptors ahead keep it.", "components": ["argo-353", "grpc-middleware", "grpc-middleware-prom", "grpc-go"], "sources": ["argo-353:se1742d8dba7c", "argo-353:s6d4515def993", "argo-353:s73f95d35b6a3", "argo-353:sc491b902058a", "argo-353:sd94bce49cbb4", "grpc-middleware:s38deb43fcd65", "grpc-middleware:se4ca59a60a0e", "grpc-middleware:sf6f4e6a293d3", "grpc-middleware-prom:sbb37d9bfd450", "argo-353:s774ef5b5febe", "grpc-middleware-prom:s070c3fe7ccfe", "grpc-middleware-prom:s451c5bbaca48", "grpc-go:sd6f265b97017", "grpc-go:s7f712ff2fcd0", "grpc-go:se04d5024dfba", "grpc-go:s9b3b1bb96432", "grpc-go:se661d06557fb", "grpc-go:s9e56a9214565", "grpc-go:sb4ab78a762fd"], "status": "REASONED"},
    "argo-override-dispatch": {"text": "With Argo CD v3.5.3's pins, go-grpc-middleware v2.3.3 calls an AuthFuncOverride on the service value that grpc-go v1.81.1 passes; as read, the interceptors ahead keep it. At v3.6.7, v2.3.4 auth is unchanged and grpc-go v1.84.0 passes the implementation too.", "components": ["argo", "argo-3513", "argo-353", "grpc-middleware", "grpc-middleware-prom", "grpc-go", "grpc-middleware-next", "grpc-go-next"], "sources": ["argo-353:s6d4515def993", "argo-353:s73f95d35b6a3", "argo-353:sd94bce49cbb4", "argo-353:sc491b902058a", "argo-353:se1742d8dba7c", "grpc-middleware:s9ec5783f5bab", "grpc-middleware:s4413e7e06e93", "grpc-middleware:s38deb43fcd65", "grpc-middleware:se4ca59a60a0e", "grpc-middleware:sf6f4e6a293d3", "grpc-middleware-prom:sbb37d9bfd450", "argo-353:seed01984c64f", "grpc-go:sd6f265b97017", "grpc-go:s7f712ff2fcd0", "grpc-go:se04d5024dfba", "grpc-go:s9b3b1bb96432", "grpc-go:se661d06557fb", "grpc-go:s9e56a9214565", "grpc-go:sb4ab78a762fd", "grpc-go:s0fdc41207dd8", "grpc-go:s5a39fca6ceeb", "argo:scc7462f46185", "argo:s51649f2058aa", "argo:s6226c34dba1e", "argo:s4881b0806b10", "argo:sed3278dff892", "argo:s550c0d2fd7b4", "argo:s581cc9d0ebfd", "argo-3513:s6dd868d1f53f", "argo-3513:sfadad5352178", "grpc-middleware-next:s9ceae9749237", "grpc-go-next:se3a03fe2ecbb", "grpc-go-next:s1b5fd710191a", "grpc-go-next:sfae3995885a0", "grpc-go-next:s78300b2783ca"], "status": "REASONED"},
    "argo-swagger": {"text": "The API server serves /swagger-ui without authentication by design. At v3.6.7, server.disable.swagger.ui set to \"true\" turns it off, with default false; v3.5.13 registers it with no switch.", "components": ["argo", "argo-3513"], "sources": ["argo:sc80788a9f94f", "argo:s99decca9dca0", "argo-3513:s0e58bf89662c", "argo:sdc86d7de6d3e"], "status": "REASONED"},
    "argo-advisory-exposure": {"text": "Advisories name v3.5.9 and v3.6.3 as fixing an API server crash by one unauthenticated request and a Bitbucket Cloud webhook that sends stored credentials to a payload host, and v3.5.4 and v3.6.0-rc2 as fixing concurrent local logins that pass the failure limit and delete hooks that skip the project check.", "components": ["argo-advisories"], "sources": ["argo-advisories:s29d8b4b2485d", "argo-advisories:s9e80b56b6df7", "argo-advisories:s76b00f029d2b", "argo-advisories:s233827061cd2"], "status": "REASONED"},
    "argo-advisory-secrets": {"text": "Advisories name v3.5.9 and v3.6.3 as fixing a Helm release name that discloses the repo-server environment, REDIS_PASSWORD included, and a world-readable /tmp/dex.yaml holding SSO secrets. The v3.5.13 and v3.6.7 wrappers write that file with mode 0600.", "components": ["argo", "argo-3513", "argo-advisories"], "sources": ["argo-advisories:s0af3d0d732c4", "argo-advisories:s6b8604661f0a", "argo:se102d8641f9b", "argo-3513:sd787675a7c92"], "status": "REASONED"},
    "argo-advisory-stored": {"text": "Advisories name v3.5.7 and v3.6.0 as fixing an ApplicationSet cluster generator that exposes cluster credentials through the last-applied annotation, v3.5.4 and v3.6.0-rc2 as fixing a Jsonnet import that reads repo-server files, and v3.5.9 and v3.6.3 as fixing a repository upsert that skips the update permission.", "components": ["argo-advisories"], "sources": ["argo-advisories:s4ae7acebdb44", "argo-advisories:s9cba359f7c07", "argo-advisories:s4a1b691a50e6"], "status": "REASONED"},
    "argo-advisory-floor": {"text": "Advisories name v3.5.13 and v3.6.7 as fixing command execution on the repo-server through symlinks into .git or a Kustomize Helm release name, script in an enabled status badge, and forged identity headers to an enabled proxy extension. Guide advice: run at least v3.5.13 on the 3.5 line or v3.6.7 on the 3.6 line.", "components": ["argo-advisories"], "sources": ["argo-advisories:sd26433f48380", "argo-advisories:sb1c9d3504132", "argo-advisories:sdf2342f021e2", "argo-advisories:sa74b3e394d12"], "status": "REASONED"},
    "argo-advisory-get": {"text": "Two critical advisories, GHSA-9v9p-x54c-58gc and GHSA-fw5c-w8rc-j7fx (the second needs --enable-helm), let two groups run repo-server commands: anyone with only applications, get on an existing Application, and anyone who can commit to a repository that an Application builds with Kustomize. Both are fixed in v3.3.15, v3.4.10, v3.5.4 and v3.6.0-rc2.", "components": ["argo-advisories"], "sources": ["argo-advisories:sd2155a6d4e4b", "argo-advisories:s4326cbfe049f"], "status": "REASONED"},
    "argo-advisory-get-advice": {"text": "Guide advice for GHSA-9v9p-x54c-58gc and GHSA-fw5c-w8rc-j7fx: until on v3.3.15, v3.4.10, v3.5.4 or v3.6.0-rc2 or later in the line, give neither applications, get nor commit access to a repository that an Application builds with Kustomize to anyone not trusted to run repo-server commands. Restricting get closes only one of the two routes.", "components": ["argo-advisories"], "sources": ["argo-advisories:sd2155a6d4e4b", "argo-advisories:s4326cbfe049f"], "status": "REASONED"},
    "argo-advisory-kustomize": {"text": "GHSA-9v9p-x54c-58gc (critical) affects releases from v2.7.0 and needs no optional feature; GHSA-fw5c-w8rc-j7fx (critical) affects releases from v2.1.0 and needs --enable-helm. Both are fixed in v3.3.15, v3.4.10, v3.5.4 and v3.6.0-rc2.", "components": ["argo-advisories"], "sources": ["argo-advisories:sd2155a6d4e4b", "argo-advisories:s4326cbfe049f"], "status": "REASONED"},
    "argo-rights-webhook": {"text": "Fixed in v3.5.9 and v3.6.3: the Bitbucket Cloud webhook forgery needs no account but needs webhook.bitbucket.uuid to be set and known to the sender.", "components": ["argo-advisories"], "sources": ["argo-advisories:s29d8b4b2485d", "argo-advisories:s9e80b56b6df7", "argo-advisories:s76b00f029d2b", "argo-advisories:s233827061cd2"], "status": "REASONED"},
    "argo-rights-secrets": {"text": "As the advisories give it: the Helm release name disclosure, fixed in v3.5.9 and v3.6.3, needs create or update on an Application or Git write access; reading /tmp/dex.yaml, world-readable until v3.5.9 and v3.6.3, needs local access under another user ID.", "components": ["argo-advisories"], "sources": ["argo-advisories:s0af3d0d732c4", "argo-advisories:s6b8604661f0a", "argo-advisories:s4ae7acebdb44", "argo-advisories:s9cba359f7c07", "argo-advisories:s4a1b691a50e6", "argo-advisories:s29d8b4b2485d", "argo-advisories:s9e80b56b6df7", "argo-advisories:s76b00f029d2b", "argo-advisories:s233827061cd2"], "status": "REASONED"},
    "argo-rights-imports": {"text": "Fixed in v3.5.4 and v3.6.0-rc2: the Jsonnet read needs applications, get on a directory Application or Git write access; the delete-hook bypass needs a push and then a deletion of the Application.", "components": ["argo-advisories"], "sources": ["argo-advisories:s0af3d0d732c4", "argo-advisories:s6b8604661f0a", "argo-advisories:s4ae7acebdb44", "argo-advisories:s9cba359f7c07", "argo-advisories:s4a1b691a50e6", "argo-advisories:s29d8b4b2485d", "argo-advisories:s9e80b56b6df7", "argo-advisories:s76b00f029d2b", "argo-advisories:s233827061cd2"], "status": "REASONED"},
    "argo-rights-commands": {"text": "Fixed in v3.5.13 and v3.6.7: the .git symlink attack needs applications, get plus a push, or on the Helm and Source Hydrator routes a push alone; the Kustomize release name attack needs applications, get with --enable-helm and Helm 3.", "components": ["argo-advisories"], "sources": ["argo-advisories:sd26433f48380", "argo-advisories:sb1c9d3504132", "argo-advisories:sdf2342f021e2", "argo-advisories:sa74b3e394d12"], "status": "REASONED"},
    "argo-rights-features": {"text": "Fixed in v3.5.13 and v3.6.7: the status badge attack needs applications, create and a victim who opens the URL; forged proxy extension headers need applications, get and extensions, invoke.", "components": ["argo-advisories"], "sources": ["argo-advisories:sd26433f48380", "argo-advisories:sb1c9d3504132", "argo-advisories:sdf2342f021e2", "argo-advisories:sa74b3e394d12"], "status": "REASONED"},
    "argo-upgrade": {"text": "The v3.6 upgrade notes list breaking changes: Helm 4.3.3 fails external schema references, otlp.insecure alone decides collector TLS, the repo-server OTLP headers variable is renamed, resources that no resource.selectors rule matches are not applied, and sampling and --local-include defaults change. The v3.5.13 command already reads the renamed variable.", "components": ["argo", "argo-3513"], "sources": ["argo:sbacbae1eb9d8", "argo:s11c7e0a0b038", "argo:sc7b5cbd22c83", "argo:s41e2e96dff34", "argo-3513:s5e02db9ff176"], "status": "REASONED"},
    "argo-upgrade-35": {"text": "Argo CD v3.5.3 is affected. On the way to v3.5.13, v3.5.4 stops honouring helmGlobals.configHome and rejects OCI manifests over 4 MiB, and v3.5.9 fails an Application whose Helm release name is invalid or uses template syntax.", "components": ["argo"], "sources": ["argo:s289e24d2d7e4", "argo:s784ab19d6248"], "status": "REASONED"},
    "argo-upgrade-selectors": {"text": "The resource.selectors setting is in the 3.6 line and not in v3.5.13; since v3.6.4 a resource that no rule matches is no longer applied, as the v3.6.4 release notes and the v3.6 upgrade notes give it.", "components": ["argo", "argo-3513"], "sources": ["argo:s230af7c75ee6", "argo:s41e2e96dff34", "argo-3513:sc5f2b058959a"], "status": "REASONED"},
    "argo-upgrade-helm": {"text": "Since v3.6.6, Argo CD's Helm 4.3.3 also refuses file:// schema references and those in subchart schemas. Guide advice: change the chart so that its schema holds the referenced definitions.", "components": ["argo"], "sources": ["argo:sbacbae1eb9d8", "argo:s75954aa87ea0"], "status": "REASONED"},
    "argo-upgrade-otlp": {"text": "At v3.6.7: Set otlp.insecure to \"false\" in argocd-cmd-params-cm; restart the components after changing it, and after adding a private collector CA, which is read at startup. Guide advice: trust that CA first.", "components": ["argo"], "sources": ["argo:s9cd362c4d6e2", "argo:s8c93b53b9cbb"], "status": "REASONED"},
    "argo-otlp-sidecar": {"text": "At v3.6.7, Config Management Plugin sidecars do not read argocd-cmd-params-cm; the observability page says to set the ARGOCD_CMP_SERVER_OTLP_* environment variables on the sidecar container instead.", "components": ["argo"], "sources": ["argo:s98ae57a09c0c"], "status": "REASONED"},
    "argo-auth-chain-ahead": {"text": "Before auth, argocd-server v3.5.3's unary chain runs the bug21955 workaround, v2.3.3 logging and providers/prometheus v1.1.0 metrics interceptors; as read (for metrics, inferred), none writes to UnaryServerInfo or its Server field. As extracted, the last two wrap one shared go-grpc-middleware v2.3.3 interceptor (for metrics, inferred) that reads only info.FullMethod and calls the handler.", "components": ["argo-353", "grpc-middleware", "grpc-middleware-prom"], "sources": ["argo-353:se1742d8dba7c", "argo-353:s6d4515def993", "argo-353:s73f95d35b6a3", "argo-353:sc491b902058a", "argo-353:sd94bce49cbb4", "grpc-middleware:s38deb43fcd65", "grpc-middleware:se4ca59a60a0e", "grpc-middleware:sf6f4e6a293d3", "grpc-middleware-prom:sbb37d9bfd450", "argo-353:s774ef5b5febe", "grpc-middleware-prom:s070c3fe7ccfe", "grpc-middleware-prom:s451c5bbaca48"], "status": "REASONED"},
    "argo-grpc-middleware-pin": {"text": "Argo CD v3.5.3's go.sum lines for go-grpc-middleware v2.3.3, providers/prometheus v1.1.0 and grpc-go v1.81.1 match hashes a go mod download recorded over their zips on 2026-10-23. A diff -rq of each extracted zip and its tag's module directory found no differing file; one-sided paths are, or hold only, nested-module directories, or the prometheus zip LICENSE; no h1: hash was recomputed from git.", "components": ["argo-353", "grpc-middleware", "grpc-middleware-prom", "grpc-go"], "sources": ["argo-353:sd94bce49cbb4", "argo-353:sc491b902058a", "argo-353:seed01984c64f", "argo-353:s774ef5b5febe", "argo-353:s984568b27d03", "grpc-middleware:s9ec5783f5bab", "grpc-middleware:s4413e7e06e93", "grpc-middleware-prom:sbb37d9bfd450", "grpc-go:sb4ab78a762fd", "grpc-go:s342208064b4f", "grpc-go:s90e76e9ef9cf", "grpc-go:sb410d3246985", "grpc-go:s5b23c5ca5576", "grpc-go:s763fdf228f24", "grpc-go:s53ec4d2497b4", "grpc-go:s11e1ee6bc55c", "grpc-go:s144519a15f3a", "grpc-middleware:s71c21e4cdbaf", "grpc-middleware:sa4598ce2f73d", "grpc-middleware:sf540911a60b0", "grpc-middleware:s7225a1c63c9c", "grpc-middleware-prom:s11f89487025a"], "status": "REASONED"},
    "argo-webhook": {"text": "/api/webhook accepts unauthenticated refresh events without a shared secret. The Argo CD webhook documentation says \"If Argo CD is publicly accessible, then configuring a webhook secret is recommended to prevent a DDoS attack\". Guide advice: configure one to limit spoofed reconciliation and resource exhaustion.", "components": ["argo-docs"], "sources": ["argo-docs:sdac90731b97d"], "status": "REASONED"},
    "argo-webhook-required": {"text": "At v3.6.7 the webhook documentation calls webhook.harbor.secret and webhook.dockerhub.secret required for Harbor and Docker Hub webhooks, and says Docker Hub events are rejected while no secret is configured.", "components": ["argo"], "sources": ["argo:s97ec3cf02c38", "argo:se91042d518fc", "argo:s6a65bd923141"], "status": "REASONED"},
    "argo-projects": {"text": "Argo CD recommends creating dedicated projects with explicit source, destination, and resource permissions. Guide advice: restrict AppProjects including the built-in default project. Project constraints do not reduce a compromised controller's Kubernetes credentials.", "components": ["argo-docs"], "sources": ["argo-docs:s9357e3b59e84", "argo-docs:s51e21b74ece6"], "status": "REASONED"},
    "argo-cluster-rbac": {"text": "The Argo CD security documentation says Argo CD's ClusterRole \"can be modified such that write privileges are limited to only the namespaces and resources that you wish Argo CD to manage\". Guide advice: reduce controller and registered-cluster argocd-manager write permissions to needed namespaces/resources while retaining required read access.", "components": ["argo-docs"], "sources": ["argo-docs:s51e21b74ece6"], "status": "REASONED"},
    "flux-api": {"text": "Flux has no standalone management login/API; Kubernetes authenticates its custom-resource operations, while separate dashboards need their own controls.", "components": ["flux"], "sources": ["flux:s493859f3b848", "flux:s0669b973542c"], "status": "REASONED"},
    "flux-bootstrap": {"text": "GitHub bootstrap --token-auth retains a PAT in flux-system; --token-auth=false creates a read-only SSH deploy key by default. Guide advice: protect bootstrap input and Secrets.", "components": ["flux"], "sources": ["flux:s13bd7f0204b0"], "status": "REASONED"},
    "flux-writeback": {"text": "Image automation needs Git write access, including --read-write-key=true for the bootstrap key. Guide advice: scope the repository and protect update branches and objects.", "components": ["flux"], "sources": ["flux:s13bd7f0204b0", "flux:s8759854c1bdf"], "status": "REASONED"},
    "flux-artifacts": {"text": "Source-controller serves fetched artifacts over internal HTTP; enforced NetworkPolicy, not ClusterIP alone, isolates them.", "components": ["flux"], "sources": ["flux:s493859f3b848"], "status": "REASONED"},
    "flux-receiver-port": {"text": "Webhook receiver listens on 9292 behind Service port 80; external exposure needs a route and TLS termination.", "components": ["flux"], "sources": ["flux:s0acf42beed45"], "status": "REASONED"},
    "flux-receiver-types": {"text": "generic validates nothing; generic-hmac, GitHub, Bitbucket and Nexus use HMAC, while gitlab compares X-Gitlab-Token.", "components": ["flux"], "sources": ["flux:s35bb9a844dcf"], "status": "REASONED"},
    "flux-oidc": {"text": "generic-oidc, introduced in Flux 2.9, rejects secretRef and validates bearer tokens; constrain issuer validations and audience, whose default is notification-controller.", "components": ["flux", "flux-oidc"], "sources": ["flux:s35bb9a844dcf", "flux-oidc:s1ea193b2b3cc"], "status": "REASONED"},
    "flux-rbac": {"text": "Only kustomize-controller and helm-controller hold cluster-admin; other controllers still have meaningful permissions including Secret access.", "components": ["flux"], "sources": ["flux:s0669b973542c"], "status": "REASONED"},
    "flux-lockdown": {"text": "The Flux multi-tenancy documentation says \"A platform admin can lock down Flux on multi-tenant clusters during bootstrap\", with patches setting --no-cross-namespace-refs and --no-remote-bases. Guide advice: use scoped reconciliation ServiceAccounts, --no-cross-namespace-refs and --no-remote-bases. --default-service-account fills an omission, not an explicit serviceAccountName.", "components": ["flux"], "sources": ["flux:sf3f80d9941c8"], "status": "REASONED"},
    "verify-argo": {"text": "Anonymous application listing should fail with 401 while a valid token lists the expected application; repeat at origin and CLI/gRPC and inspect effective RBAC.", "components": ["argo-docs", "argo", "curl"], "sources": ["argo-docs:sf5f1c41f89bd", "argo:sdc86d7de6d3e", "curl:s3db522258e44"], "status": "REASONED", "verify": [1]},
    "verify-bootstrap": {"text": "Absence of the bootstrap Secret proves removal of that material, not password rotation.", "components": ["argo-docs"], "sources": ["argo-docs:s2efb9ee633af"], "status": "REASONED", "verify": [2]},
    "verify-inventory": {"text": "Guide advice: inventory Services, routes, host ports, policies and component sockets. Node-local ss and policy objects alone do not establish cluster isolation.", "components": ["argo", "flux"], "sources": ["argo:s70b0d4794cf4", "flux:s493859f3b848"], "status": "REASONED", "verify": [2]},
    "verify-repo-metrics": {"text": "Base policy permits HTTP 200 metrics to monitoring and unrelated pods. Guide advice: narrowed policy should admit only monitoring, with a successful positive control.", "components": ["argo"], "sources": ["argo:s7162e04513aa", "argo:sd17cb461e090"], "status": "REASONED", "verify": [3]},
    "verify-server-metrics": {"text": "Guide advice: repeat on server 8083: only authorized monitoring should receive metrics after narrowing ingress; a failed control is inconclusive.", "components": ["argo"], "sources": ["argo:sedbbc78960bf", "argo:s70b0d4794cf4"], "status": "REASONED"},
    "verify-profiler": {"text": "From an allowed pod, pprof cmdline should return 401 disabled, 200 for exact true, then 401 for true plus newline. Guide advice: keep metrics as control.", "components": ["argo"], "sources": ["argo:s150ede7bfdd1", "argo:sedbbc78960bf"], "status": "REASONED"},
    "verify-flux": {"text": "Identical generic-hmac bodies without and with X-Signature should be rejected and accepted with reconciliation; status is type/version dependent. The cited curl curl-8_14_1 lines show --data-binary posting data exactly as specified, preserving newlines and carriage returns that --data strips from @file input, reading @- from stdin and @filename from a file, and posting like --data's POST request.", "components": ["flux", "python", "curl"], "sources": ["flux:s35bb9a844dcf", "python:s7a54556e5dac", "python:s31fccd7d50e5", "curl:s3db522258e44", "curl:s9537bb790553", "curl:sd3b039bafbf6"], "status": "REASONED", "verify": [4]},
    "verify-receiver-status": {"text": "Guide advice: read receiver name and Ready condition without exposing webhookPath or condition messages. Origin checks distinguish receiver rejection from proxy rejection.", "components": ["flux"], "sources": ["flux:s35bb9a844dcf"], "status": "REASONED"}
  }
}
````
<!-- version-basis:end -->
