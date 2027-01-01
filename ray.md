# Ray: dashboard, Jobs, and Client ports execute code

Ray is a framework for spreading Python work across machines. This guide helps your AI assistant configure a cluster securely, including dashboard access over SSH, a tailnet or an authenticating TLS proxy, network isolation as the main boundary, and token authentication, available from Ray 2.52.0, on by default for local clusters from Ray 2.59.0 and for every cluster from Ray 2.61.0, as extra protection.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/ray.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against Ray pinned source ray-2.61.0, Ray token authentication introduction 2.52.0, KubeRay chart v1.7.3, KubeRay authentication source v1.6.0, KubeRay prior RayCluster types v1.5.0, CPython WSGI server v3.11.0, and curl minimum write-out version 7.75.0; 1 further source is pinned to a commit and 5 carry no recorded version. Metadata reviewed 2026-12-20; documentation checked September 2026. The guide records 48 claims: 1 demonstrated by a check that ran; 47 reasoned from cited sources and any earlier-form run (not a live demonstration of the shipped form).

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

Ray's own security page is blunt: if you expose the Ray Dashboard, Ray Jobs, or Ray Client services, "anybody who can access the associated ports can execute arbitrary code on your Ray Cluster", explicitly by submitting a Job or connecting a Client, indirectly through the Dashboard REST API, and implicitly because Ray deserializes arbitrary Python objects with cloudpickle. Ray "doesn't implement access controls for developers interacting with a given cluster"; security and isolation "must be enforced outside of the Ray Cluster". The head ports in question are the dashboard (and Jobs API) on `8265`, the Ray Client server on `10001`, and the head node port `6379`, all plain HTTP or gRPC with no login of their own; from Ray 2.61.0 they require the cluster token unless every node and every client sets `RAY_AUTH_MODE=disabled` (step 3). The per-node agent listeners in step 2 add independent paths to job submission, logs, profiling, runtime environments and metrics.

## 1. Keep the dashboard on loopback

`ray start --dashboard-host` defaults to localhost (as of Ray 2.61.0, the first address `localhost` resolves to, IPv4 before IPv6, else `127.0.0.1`), and `--dashboard-port` defaults to `8265`. Leave both alone and say so explicitly, because most tutorials and container entrypoints override the host to make the UI reachable:

```bash
ray start --head --dashboard-host 127.0.0.1 --dashboard-port 8265
```

Never pass `--dashboard-host 0.0.0.0` (or `::`) on a machine with a public interface. In Docker the two binds are different things: the host publishes on loopback only (`-p 127.0.0.1:8265:8265`, which Docker's port-publishing docs say only the Docker host can reach, assuming a normal bridge-network NAT setup and a Docker version at or after 28.0.0). The [Docker 28.0.0 release notes](https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/release-notes/28.md#L768-L768) record a fix for neighbour hosts reaching loopback-mapped ports, so this guide assesses earlier Docker releases as potentially allowing hosts on the same layer-2 network to reach a loopback-published port. The other bind is inside the container, where the dashboard must listen on the container's own interface (`--dashboard-host 0.0.0.0` there, private to the Compose network and the host), because a dashboard bound to the container's `127.0.0.1` is not reachable through the published port at all. See [docker.md](docker.md).

Reach the dashboard and the Jobs API through a channel that already authenticates you:

```bash
ssh -o ExitOnForwardFailure=yes -L 127.0.0.1:8265:127.0.0.1:8265 user@203.0.113.10   # bind the LOCAL end to loopback explicitly (a bare -L 8265: follows your ssh GatewayPorts); then open http://127.0.0.1:8265
ray job submit --address http://127.0.0.1:8265 -- python script.py
ray dashboard cluster.yaml                             # cluster launcher: sets up the same SSH forwarding
kubectl port-forward svc/"$HEAD_SERVICE" 8265:8265    # KubeRay: the RayCluster head service
```

A tailnet ([tailscale.md](tailscale.md)) is the other clean option: the dashboard binds to the tailnet address, and only enrolled devices can route to it. If a browser-facing hostname is unavoidable, put an authenticating TLS proxy in front ([nginx.md](nginx.md), [caddy.md](caddy.md), or [cloudflare.md](cloudflare.md) with Access) and keep the origin on loopback; Ray's docs themselves list "deploy a TLS proxy in front of your Ray cluster" as the pattern. If that proxy adds its own `Authorization` header, for example HTTP Basic for its own login, strip it before forwarding to Ray. [Ray's HTTP token middleware](https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/authentication/http_token_authentication.py#L45-L106) reads `Authorization` before `X-Ray-Authorization`, so with token authentication on it checks the proxy's header as the Ray token and answers 403. From Ray 2.61.0 a cluster with `RAY_AUTH_MODE=disabled` answers 401 to any request that carries a non-empty `Authorization` or `X-Ray-Authorization` header.

## 2. Network isolation is the primary boundary

Ray expects "a controlled, isolated network" between all its components. Beyond `8265`, the head node listens on `6379` (the GCS cluster-metadata server), `10001` (Ray Client), and every node opens worker ports `10002` to `19999` by default plus several randomized ports. Do not rely on Ray's bind addresses to keep these private.
- In Ray 2.61.0's source, the core gRPC servers (the GCS, the raylet, the object manager and every worker) listen on every interface whenever the node's address is anything other than `127.0.0.1`, `::1` or `localhost` ([`grpc_server.cc`](https://github.com/ray-project/ray/blob/ray-2.61.0/src/ray/rpc/grpc_server.cc#L68-L69), [`network_util.h`](https://github.com/ray-project/ray/blob/ray-2.61.0/src/ray/util/network_util.h#L111-L113)). On an ordinary cluster with a private node address, `6379` therefore listens on all interfaces.
- Ray Serve replicas open an inter-deployment gRPC server on `[::]` with an OS-chosen port ([`replica.py`](https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/serve/_private/replica.py#L1838)).

Those two points are read from the source and were not run.

**Observed on 2026-09-24 with Ray 2.58.0:** in each of four runs using `ray start --head --node-ip-address=127.0.0.1 --port=6379 --dashboard-host=127.0.0.1`, `ss` still showed the GCS listener as `*:6379`. The cause was not established. Do not rely on `--node-ip-address` alone to keep the GCS off other interfaces; restrict access with a host firewall or network namespace, and verify the listeners with `ss`.

Put every node of a cluster in one private network or security group that admits only the cluster's own members ([cloud-firewalls.md](cloud-firewalls.md), [host.md](host.md), [kubernetes.md](kubernetes.md)), and expose nothing from that group to the internet. The Ray Client port in particular is a remote code execution endpoint by design; use Ray Jobs over the forwarded dashboard port instead of publishing `10001`.

Every node also runs two agent processes, the dashboard agent and the runtime env agent, and `--include-dashboard=false` stops neither: that flag only decides whether the head's dashboard process serves its API and UI (the process itself still starts, reduced to a usage-stats module), while normal head and worker startup supplies both agent commands to the raylet. Their four listeners, read from the Ray 2.61.0 source and not run, are the agent HTTP server with a default port below and three of the "several randomized ports" above. Minimal mode is selected when the optional dashboard dependencies cannot be imported, not by which install command was used: a base installation with those dependencies already present can run the full agent. In minimal mode the dashboard agent has no HTTP or gRPC server, and its reporter module and metrics exporter are absent; only the runtime env agent HTTP listener remains among these four. With the optional dependencies present, all four normally run, but disabling metrics collection skips the metrics exporter (collection is enabled by default).

- The dashboard agent serves HTTP on port `52365` by default on every non-minimal head and worker (`--dashboard-agent-listen-port` changes it); this default also applies to local clusters started by `ray.init()`. It binds the effective node IP and adds a listener on resolved localhost when `is_localhost(node_ip)` is false, meaning the address is not exactly `127.0.0.1`, `::1` or `localhost`. It serves the Jobs agent API, whose `POST /api/job_agent/jobs/` runs an arbitrary entrypoint command on the cluster, with stop, delete, logs and log-tail routes beside it, and it serves the node's whole Ray log directory as static files under `/logs`, directory index included. The head dashboard's Jobs API on `8265` forwards job submission to the head node's agent, so a request straight to the head node's agent reaches the same job manager while skipping anything placed in front of `8265`. Each worker agent has its own job manager and also accepts cluster job submissions; the driver normally runs on the head, but resource requests, a label selector or `RAY_JOB_ALLOW_DRIVER_ON_WORKER_NODES=1` can allow worker placement. A network-reachable agent therefore remains a code-execution path even while step 1 keeps `8265` on loopback; direct access does not bypass the agent's own token check when enabled. With token authentication disabled its only filter is a heuristic that turns away browser-looking requests (a `Mozilla` User-Agent or browser-typical headers), and from Ray 2.61.0 it also answers 401 to a request that carries a non-empty `Authorization` header or a non-empty `X-Ray-Authorization` header; a plain HTTP client without those browser markers and headers passes it. With token authentication on (the default from Ray 2.61.0, step 3), every route on it requires the token except `/api/healthz` and `/api/local_raylet_healthz`.
- The same agent opens a gRPC listener on an OS-assigned port by default (`--dashboard-agent-grpc-port` fixes it), on resolved localhost when the effective node address is exactly `127.0.0.1`, `::1` or `localhost`, and otherwise on the all-interfaces address. That gRPC listener serves, among its registered services, log listing and streaming plus CPU, GPU and memory profiling services that attach profilers to processes on the node. At Ray 2.61.0 the agent builds this server with `create_grpc_server_with_interceptors`, which [adds Ray's authentication server interceptor to every server it creates, whatever the authentication mode](https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/grpc_utils.py#L101-L130). That function's docstring says the interceptor also rejects tokens when authentication is disabled and Kubernetes token authentication is off. The interceptor's own checks are in a file this guide has not read, so how it enforces the token on this listener in each mode is not verified here.
- The runtime env agent serves HTTP on an OS-assigned port by default (`--runtime-env-agent-port` fixes it), bound to the effective node IP, with routes that create and delete runtime environments, which is package installation on the node (step 5); its token middleware exempts no path, and with token authentication disabled it answers any caller that sends no authorization header.
- The non-minimal dashboard agent's reporter module, when metrics collection is enabled, serves Prometheus metrics on an OS-assigned port by default (`--metrics-export-port` fixes it). It passes resolved localhost when the effective node address is exactly `127.0.0.1`, `::1` or `localhost`, and otherwise an empty address, to a WSGI server separate from the agent's middleware. From Ray 2.61.0 [that server wraps the metrics app in a token check](https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/prometheus_exporter.py#L330-L340): with token authentication on, a scrape without the token gets 401 and one with a wrong token gets 403, unless `RAY_AUTH_SKIP_METRICS=1` is set on the node ([token check](https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/authentication/http_token_authentication.py#L111-L154)). With `RAY_AUTH_MODE=disabled` there is no check; at ray-2.58.2 this endpoint had no authentication under any setting. What it exposes is read-only cluster and host telemetry. Ray uses `wsgiref.simple_server.make_server` with its default `AF_INET` server: the empty address binds all IPv4 interfaces, and a resolved localhost of `::1` cannot bind that IPv4 socket. This IPv6 limitation is read from the source, not demonstrated with a Ray exporter. The [Ray 2.61.0 release notes](https://github.com/ray-project/ray/releases/tag/ray-2.61.0) say the same 401 and 403 apply to all of Ray's Prometheus endpoints: each node, the dashboard head, the autoscaler and the Serve HAProxy exporter on port `9101` (step 6). They say to add the token to each scrape job, or to set `RAY_AUTH_SKIP_METRICS=1` on every node. They also say `ray metrics launch-prometheus` now fails when it finds no token, or when the token file is unreadable, empty or holds more than one non-blank line, instead of writing a Prometheus config without authentication.

There is no independent bind-host setting for these listeners; their bind decisions use Ray's effective node address. `ray start` passes a supplied `--node-ip-address` through `resolve_ip_for_localhost`, which replaces `127.0.0.1`, `::1` and `localhost` with `get_node_ip_address()`; with cluster mode enabled this normally discovers a network address. Passing `--node-ip-address=127.0.0.1` therefore does not, by itself, give loopback agent binds. The `ray.init()` startup path performs the same normalization. `RAY_ENABLE_WINDOWS_OR_OSX_CLUSTER` controls whole-node address selection (disabled cluster mode selects resolved localhost), not an independent agent bind. These source paths do not establish the cause of the earlier GCS observations. Keep the network boundary and the step 3 token even when the dashboard is on loopback. For the agent gRPC listener, `GetAllInterfacesIP` selects `0.0.0.0`, or `::` when resolved localhost is IPv6, independently of the node address's family; the metrics server remains IPv4 as described above.

Ray does not isolate jobs from each other. Workloads that must not see each other's data or credentials go on separate clusters.

The head's `6379` is the GCS (cluster-metadata) server, not a Redis instance: Ray stopped launching Redis by default in Ray 1.11. What guards it is the network boundary here plus token authentication (step 3) and the gRPC TLS of step 4, not a database password. External Redis is only an opt-in backend for GCS fault tolerance; if you configure it (`ray start --redis-password` / `--redis-username`, or KubeRay's `gcsFaultToleranceOptions.redisPassword` sourced from a Secret), that credential authenticates the separate Redis connection and does not authenticate GCS clients. Do not `export RAY_REDIS_PASSWORD` as a substitute for `--redis-password` on the head; Ray does not read it as one.

## 3. Token authentication (Ray 2.52.0 and later)

Starting in Ray 2.52.0 the cluster can require a shared-secret token on its control-plane API and internal connections. The [Ray 2.59.0 release notes](https://github.com/ray-project/ray/releases/tag/ray-2.59.0) turn it on by default for local clusters only: `ray.init()` without an address generates a token at `~/.ray/auth_token` when none exists, and `ray start --head` enables it only when a token is already available. The [Ray 2.60.0 release notes](https://github.com/ray-project/ray/releases/tag/ray-2.60.0) add that C++ and Java drivers that start their own local cluster turn it on as well. [Ray 2.61.0 sets token authentication to `token` by default](https://github.com/ray-project/ray/blob/ray-2.61.0/src/ray/common/ray_config_def.h#L35-L39), so every cluster requires the token. The [Ray 2.61.0 release notes](https://github.com/ray-project/ray/releases/tag/ray-2.61.0) say the dashboard then asks for the token before it shows any page. They also say the Jobs, State and Serve CLIs and SDKs need the token on any machine that is not the head. To opt out, set `RAY_AUTH_MODE=disabled` on every node and every client; `RAY_AUTH_MODE` accepts only `token` or `disabled`, and from Ray 2.61.0 any other value, an empty one included, fails at startup ([release notes](https://github.com/ray-project/ray/releases/tag/ray-2.61.0)). Per those notes, a cluster with `RAY_AUTH_MODE=disabled` rejects requests that carry a token. Over gRPC it rejects any authorization metadata, including metadata a `ray://` client sends for its own proxy, and over HTTP it answers 401 (step 1). For a cluster started with `ray up`, the notes say to opt out with the top-level `auth_mode: disabled` key in the cluster YAML. From Ray 2.61.0 `ray up` decides whether to ship the token from that key (`token` or `disabled`), not from the `RAY_AUTH_MODE` of the shell running it; clients still need `RAY_AUTH_MODE=disabled`. Token authentication supplements network isolation and covers Ray's control plane. Ray Serve applications need their own authentication (step 6).

```bash
ray get-auth-token --generate           # writes ~/.ray/auth_token and prints it; ray start --head never creates one, and from Ray 2.61.0 fails without one (the 2.59.0 notes say 2.59 starts an unauthenticated cluster with a warning; the 2.60.0 notes record no change to that)
chmod 700 ~/.ray
chmod 600 ~/.ray/auth_token
RAY_AUTH_MODE=token ray start --head    # token is the default from Ray 2.61.0; on 2.60 and earlier this guide names it on every node and client (below)
```

Every node and every client needs the same token. On Ray 2.60 and earlier, where `token` is not the default, every worker node and every client also needs `RAY_AUTH_MODE=token`: the [Ray 2.60.0 release notes](https://github.com/ray-project/ray/releases/tag/ray-2.60.0) record that worker nodes need it to join a token-auth head, and this guide applies the same reasoning to clients. Ray reads it from `RAY_AUTH_TOKEN`, then from the file named by `RAY_AUTH_TOKEN_PATH`, then from `~/.ray/auth_token`; the docs recommend the file paths over the environment variable so other code that reads the environment cannot see it. Copy the file to each node before `ray start`, keep it at mode 0600 in a 0700 `~/.ray` (the [Ray 2.61.0 release notes](https://github.com/ray-project/ray/releases/tag/ray-2.61.0) say Ray 2.61.0 sets both modes on an existing default `~/.ray/auth_token` when it loads it), and never commit it: tokens do not expire and are stored in plaintext ([secrets.md](secrets.md)). The [Ray 2.60.1 release notes](https://github.com/ray-project/ray/releases/tag/ray-2.60.1) say that before that release `ray.init()`, when it started a new local cluster with token authentication, and `ray get-auth-token --generate` both wrote `~/.ray/auth_token` with the default umask (typically 0644), so other local users could read it. From 2.60.1 Ray creates a new token file as 0600 and a new `~/.ray` as 0700, but a token file written by an earlier version keeps its mode. So run the two `chmod` lines above for any token file that either path wrote before 2.60.1, and for every copy of it on other nodes. The Ray 2.61.0 notes say Ray 2.61.0 also sets both modes when it loads an existing default `~/.ray/auth_token`, which also makes the target of a symlinked `~/.ray` or token file private. They do not cover a file that `RAY_AUTH_TOKEN_PATH` names directly. For a cluster started with `ray up`, the Ray 2.61.0 notes say `ray up` and the autoscaler distribute the token to worker nodes. They also say `ray up` fails before it launches a head when `RAY_AUTH_TOKEN` yields no token or `RAY_AUTH_TOKEN_PATH` names a missing or empty file. They add that existing `ray up` clusters, including ones that ran with authentication off in 2.60, update every node once after the upgrade: each node reruns its setup commands and restarts Ray, and Docker containers restart. Run the first `ray up` after upgrading without `--no-restart`; in Docker mode, the notes say, a running container keeps the old token after the local token changes. The token travels as an HTTP header, so over plain HTTP it is visible to the network; only send it inside the SSH tunnel, tailnet, or TLS proxy from step 1.

On Kubernetes, [KubeRay v1.6.0](https://github.com/kuberay-project/kuberay/blob/v1.6.0/ray-operator/apis/ray/v1/raycluster_types.go#L17-L19) defines the `authOptions` field of a `RayCluster`; the [v1.5.0 types file](https://github.com/kuberay-project/kuberay/blob/v1.5.0/ray-operator/apis/ray/v1/raycluster_types.go#L12-L47) has no `AuthOptions` in `RayClusterSpec`. This guide infers support in v1.6.0 and later from those tags; later releases have not been checked. The Ray 2.61.0 release notes cited below conflict with that inference: they give KubeRay 1.7.0 as the first release for `authOptions: {mode: token}`, and this guide has not reconciled the two. With token mode enabled, the [v1.6.0 controller](https://github.com/kuberay-project/kuberay/blob/v1.6.0/ray-operator/controllers/ray/raycluster_controller.go#L369-L433) creates a Secret with a random token only when Kubernetes ServiceAccount token authentication is off, `SecretName` is null or empty, and the generated-name Secret does not already exist; if that Secret exists, it creates none. A nonempty `SecretName` selects the named Secret without creating one, and ServiceAccount token authentication creates no Secret. The [head pod call](https://github.com/kuberay-project/kuberay/blob/v1.6.0/ray-operator/controllers/ray/common/pod.go#L234-L236) and [worker pod call](https://github.com/kuberay-project/kuberay/blob/v1.6.0/ray-operator/controllers/ray/common/pod.go#L460-L462) both use the [pod builder](https://github.com/kuberay-project/kuberay/blob/v1.6.0/ray-operator/controllers/ray/common/pod.go#L253-L271), which sets `RAY_AUTH_MODE` if unset on the Ray containers of head and worker pods and on the `wait-gcs-ready` init container when present. The [head autoscaler call](https://github.com/kuberay-project/kuberay/blob/v1.6.0/ray-operator/controllers/ray/common/pod.go#L194-L220) also sets it on the autoscaler container when autoscaling is enabled. Outside ServiceAccount token authentication, the builder adds `RAY_AUTH_TOKEN` from the selected Secret if unset on those containers; in ServiceAccount mode it does not add `RAY_AUTH_TOKEN` and instead adds `RAY_ENABLE_K8S_TOKEN_AUTH` and mounts a token ([environment-variable code](https://github.com/kuberay-project/kuberay/blob/v1.6.0/ray-operator/controllers/ray/common/pod.go#L296-L336)). For Secret-based token authentication, clients read the token with `kubectl get secrets 'REPLACE_WITH_SECRET_NAME' --template='{{.data.auth_token}}' | base64 -d` (quote the name, or the shell reads the unquoted `<name>` as input redirection, and quote the template so its braces are not globbed). At Ray 2.61.0 the shared HTTP header helper [raises `AuthenticationError` when token authentication is on and no token is found](https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/authentication/http_token_authentication.py#L209-L233), and the Ray 2.61.0 release notes say a client without the right token fails at once. Of the files this guide has read at ray-2.61.0, two call that helper: the dashboard head's client for its node agents (`job_head.py` L126 to L128) and the Ray Client proxier, for its request to the runtime env agent (`proxier.py` L280). Whether the client that `ray job submit` uses calls it is unread. The server answers a request without the token with 401. The [Ray 2.61.0 release notes](https://github.com/ray-project/ray/releases/tag/ray-2.61.0) say that with KubeRay 1.7.x and earlier a RayCluster without `authOptions: {mode: token}` fails to start its head with "no authentication token was found". They also say KubeRay 1.8.0 and later set `RAY_AUTH_MODE=disabled` on every Ray container when `authOptions` is not set, so those clusters run with authentication off; set `authOptions: {mode: token}` explicitly. This guide has not checked either behaviour in KubeRay source.

MFA: Ray has no user accounts, so a second factor can only come from the path to the cluster: the SSH login, the tailnet, or an identity-aware proxy in front of the dashboard ([mfa.md](mfa.md)).

## 4. TLS for the gRPC traffic

Ray can encrypt and mutually authenticate its internal gRPC connections. Export these in the environment of every node, head and workers alike, before Ray starts there; Ray reads them at startup (`RAY_USE_TLS` defaults to `0`), so a plain assignment without `export`, or a variable set after the node started, never reaches the Ray processes:

```bash
export RAY_USE_TLS=1                                 # default 0
export RAY_TLS_SERVER_CERT=/etc/ray/tls/tls.crt      # presented to other endpoints
export RAY_TLS_SERVER_KEY=/etc/ray/tls/tls.key
export RAY_TLS_CA_CERT=/etc/ray/tls/ca.crt           # CA that signs every node's certificate
```

Ray warns that this costs performance (large for small workloads, smaller for large ones) and that it "is not a replacement for network isolation". The docs describe it for the gRPC traffic; for the dashboard and Jobs HTTP API they point to a TLS proxy in front, which is the fronting proxy in step 1.

## 5. Job dependencies and setup hooks run as code

For a job submitted through the Jobs API, Ray installs its `runtime_env` before the entrypoint runs (a `runtime_env` passed to `ray.init` instead applies to the child tasks and actors it spawns), so submitting a job, or connecting a Client, is permission to execute code on the cluster, not just to run a fixed program. `ray job submit --runtime-env env.yaml` (or `--runtime-env-json`) and the `runtime_env=` argument to `ray.init` accept `pip`/`conda` (which download and install packages, and package installation can run distribution-provided code) and `working_dir`/`py_modules` (pulled from a local path or a remote archive URI). The same `ray job submit` options and `ray.init` `runtime_env=` argument also accept a `py_executable` command and an experimental `worker_process_setup_hook` that runs on every worker before your tasks. Ray ships no built-in policy that disables runtime environments or allowlists their packages, URIs, or hooks: `RuntimeEnvConfig`'s `eager_install` and `setup_timeout_seconds` only change when and how long installation runs, never whether a dependency is trusted. So the boundary is the same token and network boundary as everything else here, plus the operational practice of prebuilding reviewed dependencies into the image ([docker.md](docker.md)) rather than resolving them from an untrusted submission at run time. Treat anyone who can submit a job or reach the Client port as able to run arbitrary code.

## 6. Keep Ray Serve application endpoints private

Ray Serve runs your Python deployment code behind an HTTP proxy on port `8000`, and its bind default depends on how you start it: `serve.start(http_options=...)` and `HTTPOptions` in Python default to `127.0.0.1`, but a Serve config file's `http_options` defaults to `0.0.0.0`, every interface. `proxy_location` defaults to `EveryNode`, a proxy on each node that holds a replica. Serve has no built-in application authentication: the cluster's `RAY_AUTH_MODE=token` protects Ray's own control plane, not requests to your Serve endpoints, so a reachable Serve proxy answers anyone. Keep the proxy origin on loopback or a private interface and put an authenticating TLS proxy in front (step 1), or add authentication inside the app through Serve's FastAPI integration. `HTTPOptions` does expose `ssl_keyfile`, `ssl_certfile`, and `ssl_ca_certs` (all `None` by default) if you terminate TLS at Serve itself, but presenting a CA there does not by itself require a client certificate. The optional gRPC proxy listens on `9000` only when you configure `grpc_options` with servicer functions; treat `9000` like the other ports only when you have configured it. If Serve runs HAProxy, the [Ray 2.61.0 release notes](https://github.com/ray-project/ray/releases/tag/ray-2.61.0) say its Prometheus exporter on `9101` returns 401 without the cluster token and 403 with a wrong one. Those notes list that token check as new in Ray 2.61.0, so this guide infers, without having read the HAProxy exporter code, that the exporter has no Ray token check before 2.61.0 or with `RAY_AUTH_MODE=disabled`. They also say that with token authentication on, HAProxy's stats page moves from the stats port (`:8404/stats` by default) to the metrics port (`:9101/stats` by default), behind the token, and `RAY_SERVE_HAPROXY_STATS_PORT` then has no effect. Per the same notes, the metrics port then answers only GET and HEAD on the metrics and stats paths. The opt-out those notes give for the metrics endpoints is `RAY_AUTH_SKIP_METRICS=1` on every node; they do not say whether it also returns the stats page to `8404`, and this guide has not checked. Keep `9101` and `8404` private like `8000`; the external port probe in Verify does not check them.

## 7. Run Ray processes with restricted privileges

The official `rayproject/ray` image already runs as the non-root user `ray` (UID 1000, GID 100), but its base image grants that user passwordless `sudo`, so a compromised worker can regain root inside the container: "starts non-root" is not "stays unprivileged". On Kubernetes, KubeRay's ray-cluster Helm chart (v1.7.3) exposes `podSecurityContext` and `securityContext` on both the head and every worker group (each defaults to `{}`); on a plain `RayCluster` manifest the same settings live on the pod template and container. Set an explicit container security context on the Ray containers:

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 1000
  runAsGroup: 100
  allowPrivilegeEscalation: false
  capabilities:
    drop: ["ALL"]
  seccompProfile:
    type: RuntimeDefault
```

For a plain `RayCluster`, the containers are at `spec.headGroupSpec.template.spec.containers[*]` and `spec.workerGroupSpecs[*].template.spec.containers[*]`; for a bare Docker run, apply the same non-root, dropped-capabilities, read-only-where-possible posture from [container-hardening.md](container-hardening.md) and [kubernetes.md](kubernetes.md). This only limits what already-executing code can reach; it does not stop the cloudpickle deserialization or job-submission paths above, so it is a layer on top of the network and token boundaries, never a replacement.

## Verify

REASONED: mixed historical listener observations and unrun service comparisons from the cited Ray 2.61.0 sources; the four watcher-stopped attempts and local ss observations below are historical, were not repeated here and did not establish exposed/fixed behavior; no isolated cluster is available for the service comparisons. Service behaviour is not demonstrated here. A watcher stopped each of four loopback runs of Ray 2.58.0 on recording the GCS listening on every interface (`*:6379`), which the authoring host forbids. No isolated network namespace was available to contain the runs, and no isolated multi-node Ray cluster is available in the authoring environment. The `ss` command was run locally in the earlier attempts; the per-node agent inventory, external-reachability probes (including all four agent listeners), direct `/logs/` token controls, dashboard job-submission controls and gRPC-TLS health-check are **REASONED**, with expected exposed and fixed outcomes derived from the cited Ray 2.61.0 sources and vendor documentation.

REASONED: following block; the per-node listener inventory, and in the four blocks after it the external and agent-port probes, the successful token-authenticated job, the rejected token-free job and the correct/mismatched-CA gRPC health checks, follow the cited Ray sources; no isolated cluster, second host or deployed TLS fixture. In an earlier form those five blocks were one fence, and Bash 5.3.9 bash -n accepted both Verify fences of that form. Extracted address subshells with curl replaced by printf LOCAL_CURL accepted 192.168.50.7 and bad value; empty input, original placeholders and set -- without arguments skipped. All exited 0; skips are not reachability results. The bash -n run and the address-subshell runs recorded here covered that earlier form of both fences, whose guard refusals in the address, agent-port and direct-agent subshells ended with status 0. In the token-file subshell, replacing only the home token path with a disposable path and ray with printf LOCAL_RAY rejected absent, empty, directory and symlink fixtures with exit 2; a regular file containing DUMMY_NOT_A_SECRET plus LF reached the marker, exited 0 and changed mode 0644 to 0600. That run covered an earlier form of the token-file subshell, which also exited 2 when chmod failed. This demonstrates local preparation only, not either job outcome or TLS. The current forms of the five blocks exit 2 on a guard refusal and otherwise with one status for each block, 1 for a finding, 3 for a failed or inconclusive check and 0 for a pass or an unclassified observation. Apart from the token-free block, which this guide reworked for Ray 2.61.0, they are covered by the project's gate suite's bash -n and ShellCheck 0.11.0 passes and by the stub runs recorded next. The listener inventory refuses with status 2, printing `ss is not installed here; not listing sockets`, when `ss` is missing, and exits 3 when `ss` fails. The port probes read curl's `time_connect` first and record 3 when it is missing or malformed. With no TCP connection, a curl exit 7 or connect timeout records 0 whatever its `err` text, with a message that from another host this is consistent with isolation but not proof and should be corroborated, and any other curl error records 3. In stub runs of the five current blocks, with ss, curl and ray replaced by stubs, the inventory exited 2 without `ss`, 3 when `ss` failed and 0 otherwise. Each port probe exited 3 for a failure with no write-out line and for a name-resolution failure, 1 for an HTTP response with a non-zero `time_connect`, and 0 for a refusal, a connect timeout and an exit 7 with the generic `Could not connect to server` text, each with zero timing, and the port loop kept 1 when a later port was inconclusive or formed no connection. The token-authenticated submit exited 0 when the stub submit succeeded, 3 when it failed and 2 without a token file, and the token-free submit exited 0 on an Unauthorized rejection, 1 when accepted, 3 on a connection error and 2 on a client holding a token. Those token-free runs covered an earlier form that ran `ray job submit` with no token. Per the Ray 2.61.0 release notes a client without the right token fails at once, and nothing read here shows whether `ray job submit` sends anything first, so the current form sends the Jobs API request with curl and reads the HTTP status: 401 exits 0, any 2xx exits 1 and anything else exits 3, with no exit 2. Its 401 expectation for a token-free `POST /api/jobs/` to the head on `8265` rests on the dashboard head, which at Ray 2.61.0 [installs the token middleware on its HTTP application with its own exempt paths](https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/http_server_head.py#L426-L449), which do not include `/api/jobs/`. It does not rest on the dashboard agent's middleware, because the head forwards the submission to its agent [with the head's own token](https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/modules/job/job_head.py#L126-L147). The [Ray 2.61.0 release notes](https://github.com/ray-project/ray/releases/tag/ray-2.61.0) say the dashboard asks for the token before it shows any page. The [Ray 2.61.0 token authentication docs](https://github.com/ray-project/ray/blob/ray-2.61.0/doc/source/ray-security/token-auth.md) say the dashboard prompts for the token, and that with authentication disabled the dashboard head applies the same header rejection as the agents. The 401 code itself rests on the shared [middleware factory](https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/authentication/http_token_authentication.py#L45-L106), which answers 401 when no `Authorization` header, `X-Ray-Authorization` header or token cookie carries a token, and 403 for a wrong token. The release notes give 401 only for metrics scrapes and for a disabled cluster that receives an authorization header, and neither they nor the docs give a status code for a token-free request to the dashboard with token authentication on. For that current form, Bash 5.3.9 bash -n and ShellCheck 0.11.0 passed with no output on the extracted block. In stub runs with curl replaced by a stub that prints only its write-out line, http=401 exited 0, http=200 and http=201 exited 1, and http=403 exited 3. A stub exit 7 with http=000, standing for an unreachable server, exited 3. These are syntax and guard checks only, not Ray server behaviour. **Per-node listener inventory, REASONED:** no isolated multi-node Ray cluster in the authoring environment; expected outcomes follow the cited Ray 2.61.0 sources. Inventory listeners on **every head and worker**, in the network namespace where Ray runs. Use `sudo ss -tlnp` if needed to see their owning processes. Record the dashboard agent HTTP port (default 52365, or the configured `--dashboard-agent-listen-port`) and the actual dashboard agent gRPC, runtime env agent HTTP and metrics export ports from that inventory. The last three are OS-assigned by default, so repeat the inventory after a restart. Attribute each port to its agent process; do not guess from the worker-port range. In minimal mode only runtime env HTTP remains among these four; with metrics collection disabled the metrics exporter is absent. An expected listener missing without an established reason is inconclusive.

```bash
(                                       # a subshell, so the exits below end only the subshell
  command -v ss >/dev/null 2>&1 || { echo 'ss is not installed here; not listing sockets'; exit 2; }
  if ss -tlnp; then   # 8265: 127.0.0.1 (or the tailnet IP), never wildcard; agent gRPC and metrics can show wildcard binds (step 2)
                      # read every listener; per the source, 10001 shows the node IP address (private in step 2's layout) plus a loopback listener, but 6379 can show every
                      # interface (see step 2), so only the network boundary keeps it private
                      # if you run Ray Serve, keep 8000 (HTTP proxy) private too, and 9000 (gRPC) when configured
    echo "unclassified observation: read every listener above against step 2, and record the agent ports for the agent-port block below"
  else
    echo "ss -tlnp exit $?: the listener inventory failed; inconclusive"; exit 3
  fi
)
```

```bash
# REASONED: no isolated multi-node Ray cluster in the authoring environment; expected outcomes follow the cited Ray 2.61.0 sources.
# From another network, repeat against every public IPv4 and IPv6 address of every head and worker
# (enclose an IPv6 literal in square brackets). Check 8265 dashboard, 6379 head, 10001 Client and
# 8000 if Ray Serve is deployed. The separate block below adds all four agent listeners.
# Keep all these origins off untrusted networks, including when token authentication is enabled;
# it does not cover Serve, and it covers metrics from Ray 2.61.0 unless RAY_AUTH_SKIP_METRICS=1. A port records 0 when
# no TCP connection formed: curl exits 7 or hits the connect timeout (28) and time_connect stays 0.000000.
# From another host that is consistent with isolation but not proof, because curl also exits 7 for a local
# socket error, so corroborate each such port, for example with a deny record at the enforcement point
# or the err text. A non-zero time_connect (even if the port then speaks gRPC
# not HTTP, so http is 000, or HTTP returns 401 or 403) means exposure, regardless of authentication. A
# name-resolution or other curl error with no TCP connection, or a missing time_connect, is inconclusive.
(                                       # a subshell, so your own script arguments are untouched
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_THE_SERVER_PUBLIC_IP'   # replace inside the quotes, keeping them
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
  esac
  set -- "$1" 0 8265 6379 10001 8000   # the address, the block's status so far (1, a finding, outranks 3, inconclusive, which outranks 0), then the ports; 8000 is Ray Serve, if deployed; 9000 too when its gRPC proxy is configured
  while [ "$#" -gt 2 ]; do
    set -- "$(if curl -q -g -sI -o /dev/null --noproxy '*' --connect-timeout 5 --max-time 10 \
      -w "port=$3 http=%{http_code} time_connect=%{time_connect} exit=%{exitcode} err=%{errormsg}\n" "http://$1:$3/"; then printf '\n0'; else printf '\n%s' "$?"; fi)" "$@"
    set -- "${1%%$'\n'*}" "${1##*$'\n'}" "${@:2}"   # curl's line, its exit status, the address, the status so far, then the ports left
    printf '%s\n' "$1"
    case "$1" in
      *' time_connect='*) set -- "$1" "$2" "${1#* time_connect=}" "${@:3}" ;;
      *) set -- "$1" "$2" '' "${@:3}" ;;
    esac
    set -- "$1" "$2" "${3%% *}" "${@:4}"   # curl's line, its exit status, its time_connect value (empty if curl wrote none), the address, the status so far, then the ports left
    case "$3" in
      *[!0123456789.]*|*.*.*) set -- "$1" "$2" '' "${@:4}" ;;   # anything but digits around one dot is not a timing value
    esac
    case "$3" in
      0.000000)
        case "$2" in
          7|28) echo "curl exit $2 on port $6: no TCP connection from this vantage, consistent with isolation but not proof; corroborate it, for example with a deny record at the enforcement point or the err text above" ;;
          *) echo "curl exit $2 on port $6 with no TCP connection: a name-resolution or local socket error is inconclusive"; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 "${@:6}" ;;
        esac ;;
      [0123456789]*.*[0123456789]) echo "FINDING: port $6 completed a TCP connection, which means exposure regardless of authentication"; set -- "$1" "$2" "$3" "$4" 1 "${@:6}" ;;
      *) echo "curl wrote no valid time_connect for port $6, so whether a TCP connection formed is unknown; inconclusive"; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 "${@:6}" ;;
    esac
    set -- "$4" "$5" "${@:7}"           # the address, the status so far, then the ports not yet probed
  done
  echo "block exit $2; corroborate each port that formed no TCP connection, as its line above says; this covers 8265, 6379, 10001 and 8000 at this address only, so repeat it for every other public address"
  exit "$2"
)
```

```bash
# REASONED: no isolated multi-node Ray cluster in the authoring environment; expected outcomes follow the cited Ray 2.61.0 sources.
# On EVERY head and worker, probe the default 52365 or its configured replacement first. Then run
# this whole block again for EACH of the three actual agent ports recorded from ss above, where
# present. Also repeat it for other inventoried listeners, including worker and Serve replica ports.
# Use every externally routed node/container address, IPv4 and IPv6. Apply the reading rules above:
# exposed means a completed TCP connection (even 401/403); fixed means no TCP connection formed, which
# from another host is consistent with isolation but not proof, so corroborate it as the block's message says.
(
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_THE_NODE_PUBLIC_IP' '52365'   # replace inside the quotes
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 2 ] || { echo "the set -- line needs exactly 2 values; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the address holds a non-ASCII character: give an ASCII IP address or the host's punycode (xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    *REPLACE_WITH_*|"") echo "substitute the node's public address; not probing"; exit 2 ;;
  esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the listener port, value 2, which must be digits only from 1 to 65535 and follows the colon in the probe URL
  case "$2" in
    *REPLACE_WITH_*|""|*[!0123456789]*) echo "supply the actual numeric listener port; not probing"; exit 2 ;;
  esac
  if [ "${#2}" -gt 5 ] || [ "$2" -lt 1 ] || [ "$2" -gt 65535 ]; then
    echo "port must be 1 to 65535; not probing"; exit 2
  fi
  set -- "$1" "$2" "$(if curl -q -g -sI -o /dev/null --noproxy '*' --connect-timeout 5 --max-time 10 \
    -w "port=$2 http=%{http_code} time_connect=%{time_connect} exit=%{exitcode} err=%{errormsg}\n" "http://$1:$2/"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "${3%%$'\n'*}" "${3##*$'\n'}"   # the address, the port, curl's line, then its exit status
  printf '%s\n' "$3"
  case "$3" in
    *' time_connect='*) set -- "$1" "$2" "$3" "$4" "${3#* time_connect=}" ;;
    *) set -- "$1" "$2" "$3" "$4" '' ;;
  esac
  set -- "$1" "$2" "$3" "$4" "${5%% *}"   # the address, the port, curl's line, its exit status, then its time_connect value (empty if curl wrote none)
  case "$5" in
    *[!0123456789.]*|*.*.*) set -- "$1" "$2" "$3" "$4" '' ;;   # anything but digits around one dot is not a timing value
  esac
  case "$5" in
    0.000000) ;;
    [0123456789]*.*[0123456789]) echo "FINDING: port $2 completed a TCP connection, which means exposure regardless of authentication"; exit 1 ;;
    *) echo "curl wrote no valid time_connect for port $2, so whether a TCP connection formed is unknown; inconclusive"; exit 3 ;;
  esac
  case "$4" in
    7|28) echo "curl exit $4 on port $2: no TCP connection from this vantage, consistent with isolation but not proof; corroborate it, for example with a deny record at the enforcement point or the err text above, then repeat for every other agent port and address"; exit 0 ;;
    *) echo "curl exit $4 on port $2 with no TCP connection: a name-resolution or local socket error is inconclusive"; exit 3 ;;
  esac
)
```

```bash
# REASONED: the token-authenticated job submission follows the cited Ray 2.61.0 sources; no isolated cluster or cluster token is available.
# Through the SSH tunnel of step 1, with RAY_AUTH_MODE=token on the cluster.
# POSITIVE control first: WITH the token the submit succeeds, proving the endpoint is live and reachable:
# Assumes a clean Bash shell with trusted startup files, and a token file owned by this account
# under ~/.ray in directories no other account can write to or replace. Ray reads the file itself.
(
  trap - DEBUG RETURN ERR
  set +x +a +e
  { unset -n RAY_AUTH_TOKEN RAY_AUTH_TOKEN_PATH RAY_AUTH_MODE &&
    unset -v RAY_AUTH_TOKEN RAY_AUTH_TOKEN_PATH RAY_AUTH_MODE; } 2>/dev/null ||
    { echo 'cannot clear Ray authentication variables; not submitting'; exit 2; }
  if [ ! -f "$HOME/.ray/auth_token" ] || [ -L "$HOME/.ray/auth_token" ] ||
     [ ! -r "$HOME/.ray/auth_token" ] || [ ! -s "$HOME/.ray/auth_token" ]; then
    echo 'need a readable, non-empty regular token file, not a symlink; not submitting'; exit 2
  fi
  chmod 600 -- "$HOME/.ray/auth_token" ||
    { echo 'cannot protect the token file; not submitting'; exit 3; }
  if RAY_AUTH_MODE=token RAY_AUTH_TOKEN_PATH="$HOME/.ray/auth_token" \
    ray job submit --address http://127.0.0.1:8265 -- python -c "print(1)"; then
    echo "the token-authenticated submit succeeded, so the endpoint is live and nothing here is left to judge; run the token-free curl block below through the same tunnel, which sends no token whatever this client holds"
  else
    echo "ray job submit exit $?: the token-authenticated positive control failed, so a token-free refusal would prove nothing; inconclusive"; exit 3
  fi
)
# Only the path is in the environment; the token stays in the file and Ray's memory, readable by
# this account and root. Clearing variables does not erase a token previously exported or logged.
```

```bash
# REASONED: the token-free job submission and the gRPC TLS checks follow the cited Ray 2.61.0 sources; no isolated cluster is available.
# NEGATIVE: the same submission sent with NO token must be refused for AUTHENTICATION (HTTP 401).
# Ray 2.61.0's token authentication docs say a node or client with no token fails before connecting, so a
# token-free ray CLI may never test the server; this block sends the Jobs API request with curl, which adds no Authorization,
# X-Ray-Authorization or cookie. A connection error (tunnel down, wrong address) is INCONCLUSIVE, not a pass:
(                                       # a subshell, so the exits below end only the subshell
  set -- "$(if curl -q -g -sS -o /dev/null --noproxy '*' --connect-timeout 5 --max-time 20 \
    -H 'Content-Type: application/json' --data-raw '{"entrypoint": "python -c \"print(1)\""}' \
    -w 'http=%{http_code}' 'http://127.0.0.1:8265/api/jobs/'; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "${1%%$'\n'*}" "${1##*$'\n'}"   # curl's status line, then its exit status
  printf '%s\n' "$1"
  case "$1" in
    http=401) echo "HTTP 401: the token-free submit was refused for authentication; nothing in this submit is left to judge, but if you set RAY_USE_TLS=1, run the gRPC TLS health-check pair below by hand"; exit 0 ;;
    http=2[0123456789][0123456789]) echo "FINDING: the token-free submit was accepted"; exit 1 ;;
    *) echo "curl exit $2 with $1 and no 401: a connection or other error is inconclusive"; exit 3 ;;
  esac
)
# gRPC TLS (only if you set RAY_USE_TLS=1 in step 4): the socket checks above do not prove the gRPC layer is
# encrypted. Confirm it the way Ray's docs show, running `ray health-check` once with the correct
# RAY_TLS_CA_CERT (succeeds) and once with a MISMATCHED CA or server name (Ray demonstrates a
# certificate-name mismatch), which must fail verification; a local configuration error is inconclusive.
```

### Direct agent token control

REASONED: direct-agent target selection from the cited static-route and token middleware sources; no live head/worker agents or trusted forwarding path. **Direct agent token control, REASONED:** no isolated multi-node Ray cluster in the authoring environment; expected outcomes follow the cited Ray 2.61.0 sources. On every non-minimal head and worker, use a trusted path directly to that node's agent HTTP port, not the head dashboard or its proxy. Run on the node against its resolved localhost, or use a dedicated SSH forward to that agent; the step 1 forward for 8265 does not forward 52365. Substitute an origin such as `http://127.0.0.1:52365` (or its actual address and configured port), without a trailing slash. Send a token only over the trusted path.

REASONED: paired exposed anonymous, fixed authenticated and fixed anonymous expectations from the cited static-route and token middleware sources; no live agent or cluster token. In an isolated exposed state with token mode off, select `anonymous`: a non-browser GET to `/logs/` should return 200 and the log directory index. With token mode on, first select `token` and supply the valid cluster token: expect the same access. Then select `anonymous` against that same live agent: expect 401. From Ray 2.61.0 the `token` branch against an agent with token authentication disabled gets 401, not 200, because at Ray 2.61.0 that agent's middleware rejects a request carrying a non-empty `Authorization` header or a non-empty `X-Ray-Authorization` header; the block reports it as inconclusive. A connection error, 404, redirect, unexpected body or failed positive control is inconclusive; 403 is not the expected missing-token result. `/api/healthz` and `/api/local_raylet_healthz` are exempt and cannot discriminate token enforcement. These expectations follow the pinned static route and app-wide token middleware cited in Sources.

REASONED: following block; direct-agent anonymous/token request preparation and the paired /logs/ controls follow the cited Ray sources; no live agent or cluster token. Bash 5.3.9 ran the complete subshell with curl replaced by printf LOCAL_CURL. With origin http://127.0.0.1:52365 and token mode, stdin containing an empty line, REPLACE_WITH_TOKEN or bad plus byte 0x01 plus value printed the token diagnostic without a marker; DUMMY_NOT_A_SECRET plus LF reached one marker. All exited 0. The anonymous branch accepted both that substituted origin and bad value; empty/original-placeholder origins and set -- without arguments skipped. These are local guard observations, not URL validation, HTTP status or authorization evidence. The Bash runs recorded here covered the direct-agent block in an earlier form, in which every guard refusal apart from the three token-preparation refusals ended with status 0. The current form exits 2 on a guard refusal and 3 when the token read or the request fails; with `anonymous` it exits 0 on 401, in either mode it exits 0 on 200 with an unclassified-observation line, and any other response exits 3. The block does not match a 200's body, because the form of the log directory index that the pinned static route returns was not read from that source for this check, so read the body yourself: for `anonymous` the index is the exposure, for `token` it is the expected access, and any other body makes the result inconclusive. The current form is covered by the project's gate suite's bash -n and ShellCheck 0.11.0 passes and by stub runs with curl replaced by a stub, in which an anonymous 401 and a 200 in either mode exited 0, an anonymous 403, a 404 and a failed request exited 3, and an empty token exited 2. This block assumes a clean Bash shell with trusted startup files. The hidden prompt and stdin header keep the token out of curl's argv and the pasted command history, and the block's `set +x` keeps it out of `set -x` tracing; none of these hides it from the account owner or root. Do not put the token in the pasted text. Paste the token alone at the hidden prompt: a multi-line paste leaves every line after the first for your shell to run.

```bash
(
  trap - DEBUG RETURN ERR
  set +x +a +e
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_TRUSTED_AGENT_ORIGIN' 'anonymous'   # replace inside the quotes; mode: anonymous or token
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 2 ] || { echo "the set -- line needs exactly 2 values; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the origin holds a non-ASCII character: give its host's ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    *REPLACE_WITH_*|"") echo "substitute the trusted agent origin; not probing"; exit 2 ;;
  esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the mode, value 2, which must be anonymous or token and only selects the branch and the result line
  case "$2" in
    anonymous)
      set -- "$1" "$2" "$(if curl -q -g -s --noproxy '*' --connect-timeout 5 --max-time 10 \
        -w '\nhttp=%{http_code} exit=%{exitcode} err=%{errormsg}\n' "$1/logs/"; then printf '\n0'; else printf '\n%s' "$?"; fi)" ;;
    token)
      { unset -n RAY_AGENT_PROBE_TOKEN && unset -v RAY_AGENT_PROBE_TOKEN; } 2>/dev/null || { echo 'cannot clear token variable; not probing'; exit 2; }
      { unset -n IFS; } 2>/dev/null || { echo 'cannot clear IFS attributes; not probing'; exit 2; }
      IFS= read -r -s -p 'Cluster token: ' RAY_AGENT_PROBE_TOKEN || { echo 'token read failed; not probing'; exit 3; }
      printf '\n'
      # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the cluster token, read at the hidden prompt and sent only as an Authorization header on curl's stdin
      case "$RAY_AGENT_PROBE_TOKEN" in
        *REPLACE_WITH_*|""|*[[:cntrl:]]*) echo 'empty, placeholder or control character in token; not probing'; exit 2 ;;
      esac
      set -- "$1" "$2" "$(if printf 'Authorization: Bearer %s\n' "$RAY_AGENT_PROBE_TOKEN" | curl -q -g -s --noproxy '*' \
        --connect-timeout 5 --max-time 10 --header @- \
        -w '\nhttp=%{http_code} exit=%{exitcode} err=%{errormsg}\n' "$1/logs/"; then printf '\n0'; else printf '\n%s' "$?"; fi)" ;;
    *) echo 'mode must be anonymous or token; not probing'; exit 2 ;;
  esac
  set -- "$1" "$2" "${3%$'\n'*}" "${3##*$'\n'}"   # the origin, the mode, the response and curl's line, then curl's exit status
  printf '%s' "$3"
  set -- "$1" "$2" "$3" "$4" "${3%$'\n'}"
  set -- "$1" "$2" "$3" "$4" "${5##*$'\n'}"        # curl's write-out line alone
  [ "$4" = 0 ] || { echo "curl exit $4: the request failed; inconclusive"; exit 3; }
  case "$2:$5" in
    'anonymous:http=401 '*) echo "the anonymous request was refused with 401; this is the pass only after the token run against this same agent answered 200"; exit 0 ;;
    'anonymous:http=200 '*) echo "unclassified observation: the anonymous request answered 200, and this block does not match the body, because the form of the log directory index was not read from the pinned Ray source; read the body above: a log directory index is the exposure, and any other body makes this inconclusive"; exit 0 ;;
    'token:http=200 '*) echo "unclassified observation: the token request answered 200, and this block does not match the body, because the form of the log directory index was not read from the pinned Ray source; read the body above, which must be the log directory index, then run anonymous against this same agent"; exit 0 ;;
    'anonymous:http=403 '*) echo "HTTP 403 is not the expected missing-token result; inconclusive"; exit 3 ;;
    *) echo "this response is not a result this check classifies for $2: a 404, redirect, other status or failed positive control is inconclusive"; exit 3 ;;
  esac
)
```

## Common mistakes

- `--dashboard-host 0.0.0.0` copied from a quickstart so the UI "works" from a laptop; forward the port instead.
- Treating token authentication as permission to expose `8265` to the internet. Ray says the opposite.
- Publishing `10001` for Ray Client convenience. It is unauthenticated code execution unless the token and isolation above are both in place.
- Putting the head node in a security group that also hosts unrelated services; any compromise there reaches every Ray worker.
- Securing the head port `6379` with a "Redis password". It is the GCS metadata server, not Redis; isolate the network and enable token authentication (step 3) instead.
- Assuming `RAY_AUTH_MODE=token` also protects Ray Serve endpoints. It protects Ray's control plane, not your Serve app; put authentication in front of the Serve proxy (step 6).
- Trusting the official image because it "runs as non-root", while its `ray` user holds passwordless sudo (step 7).

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- Ray security guidelines (arbitrary code execution, network isolation, TLS is not a replacement, token auth from 2.52.0): https://docs.ray.io/en/latest/ray-security/index.html
- Ray token authentication (`RAY_AUTH_MODE`, `RAY_AUTH_TOKEN`, `RAY_AUTH_TOKEN_PATH`, `ray get-auth-token`, plaintext-header caveat): https://docs.ray.io/en/latest/ray-security/token-auth.html
- Ray 2.61.0 token authentication on by default, opt-out, token creation, file modes, input precedence, clients on other machines, disabled-mode header rejection and metrics opt-out (checked December 2026): https://github.com/ray-project/ray/blob/ray-2.61.0/doc/source/ray-security/token-auth.md
- Ray 2.61.0 token authentication configuration default `token` (checked December 2026): https://github.com/ray-project/ray/blob/ray-2.61.0/src/ray/common/ray_config_def.h#L35-L39
- Ray 2.59.0 release notes, read beside the guide's ray-2.61.0 basis: token authentication on by default for local clusters (checked December 2026): https://github.com/ray-project/ray/releases/tag/ray-2.59.0
- Ray 2.60.0 release notes, read beside the guide's ray-2.61.0 basis: worker nodes needing `RAY_AUTH_MODE=token` to join a token-auth head, and token authentication on in C++ and Java drivers that start their own local cluster (checked December 2026): https://github.com/ray-project/ray/releases/tag/ray-2.60.0
- Ray 2.61.0 release notes, which give token authentication on for every cluster, the dashboard and the Jobs, State and Serve tools needing the token, `RAY_AUTH_MODE` values and disabled-mode gRPC and HTTP rejection. They also give token file modes, the metrics token with the HAProxy exporter and stats page, and `ray metrics launch-prometheus` failing without a usable token. They give `ray up` `auth_mode`, node restarts and `ray up` failing before it launches a head when `RAY_AUTH_TOKEN` yields no token or `RAY_AUTH_TOKEN_PATH` names a missing or empty file, and KubeRay interaction (checked December 2026): https://github.com/ray-project/ray/releases/tag/ray-2.61.0
- Ray 2.60.1 release notes, read beside the guide's ray-2.61.0 basis: token files written at the default umask before 2.60.1, and new token files created as 0600 in a new 0700 `~/.ray` from 2.60.1 (checked December 2026): https://github.com/ray-project/ray/releases/tag/ray-2.60.1
- Ray 2.61.0 metrics token check with `RAY_AUTH_SKIP_METRICS`, and the client's refusal to send without a token when token authentication is on (checked December 2026): https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/authentication/http_token_authentication.py#L111-L154 and https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/authentication/http_token_authentication.py#L209-L233
- `ray start` CLI reference (`--dashboard-host` default, `--dashboard-port` 8265, `--port` 6379, `--ray-client-server-port` 10001): https://docs.ray.io/en/latest/cluster/cli.html
- Configuring Ray (TLS environment variables, ports opened by nodes): https://docs.ray.io/en/latest/ray-core/configure.html
- Configure Ray clusters to use token authentication (KubeRay `authOptions`, 401 without token): https://docs.ray.io/en/latest/cluster/kubernetes/user-guides/kuberay-auth.html
- KubeRay v1.6.0 `RayClusterSpec.authOptions` and token options (checked October 2026): https://github.com/kuberay-project/kuberay/blob/v1.6.0/ray-operator/apis/ray/v1/raycluster_types.go#L17-L19, https://github.com/kuberay-project/kuberay/blob/v1.6.0/ray-operator/apis/ray/v1/raycluster_types.go#L81-L107
- KubeRay v1.5.0 `RayClusterSpec` comparison (checked October 2026): https://github.com/kuberay-project/kuberay/blob/v1.5.0/ray-operator/apis/ray/v1/raycluster_types.go#L12-L47
- KubeRay v1.6.0 token Secret reconciliation and auth-mode predicate (checked October 2026): https://github.com/kuberay-project/kuberay/blob/v1.6.0/ray-operator/controllers/ray/raycluster_controller.go#L369-L433, https://github.com/kuberay-project/kuberay/blob/v1.6.0/ray-operator/controllers/ray/utils/util.go#L760-L766
- KubeRay v1.6.0 head and worker pod token calls, head autoscaler token call, and Ray-container and init-container token setup (checked October 2026). KubeRay v1.6.0 token call and setup sources (checked October 2026): https://github.com/kuberay-project/kuberay/blob/v1.6.0/ray-operator/controllers/ray/common/pod.go#L194-L220, https://github.com/kuberay-project/kuberay/blob/v1.6.0/ray-operator/controllers/ray/common/pod.go#L234-L236 and https://github.com/kuberay-project/kuberay/blob/v1.6.0/ray-operator/controllers/ray/common/pod.go#L460-L462. KubeRay v1.6.0 token call and setup sources (checked October 2026), continued: https://github.com/kuberay-project/kuberay/blob/v1.6.0/ray-operator/controllers/ray/common/pod.go#L253-L271 and https://github.com/kuberay-project/kuberay/blob/v1.6.0/ray-operator/controllers/ray/common/pod.go#L296-L336
- Docker, port publishing (loopback publishing): https://docs.docker.com/engine/network/port-publishing/
- Docker Engine v28.0.0 release notes, neighbour-host loopback-publishing fix (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/release-notes/28.md#L768-L768
- curl manual (`--connect-timeout` bounds the connection phase only; the `time_connect`, `exitcode`, and `errormsg` write-out variables, the last two added in curl 7.75.0): https://curl.se/docs/manpage.html
- Ray runtime environments (`runtime_env`, pip/conda/working_dir/py_modules/setup hook, no admission-control policy): https://docs.ray.io/en/latest/ray-core/handling-dependencies.html
- Ray RuntimeEnv and RuntimeEnvConfig API (`eager_install`, `setup_timeout_seconds`): https://docs.ray.io/en/latest/ray-core/api/doc/ray.runtime_env.RuntimeEnv.html
- Ray Serve HTTPOptions (Python host default 127.0.0.1, port 8000, ssl_keyfile/ssl_certfile/ssl_ca_certs): https://docs.ray.io/en/latest/serve/api/doc/ray.serve.config.HTTPOptions.html
- Ray Serve config schema HTTPOptionsSchema (config-file http_options 0.0.0.0 host default): https://docs.ray.io/en/latest/serve/api/doc/ray.serve.schema.HTTPOptionsSchema.html
- Ray Serve deploy schema (proxy_location EveryNode default): https://docs.ray.io/en/latest/serve/api/doc/ray.serve.schema.ServeDeploySchema.html
- Ray Serve HTTP guide (FastAPI integration for app-level auth): https://docs.ray.io/en/latest/serve/http-guide.html
- GCS fault tolerance with external Redis (KubeRay `gcsFaultToleranceOptions.redisPassword`): https://docs.ray.io/en/latest/cluster/kubernetes/user-guides/kuberay-gcs-ft.html
- Redis in Ray, past and future (Redis dropped as the default in Ray 1.11): https://www.anyscale.com/blog/redis-in-ray-past-and-future
- Ray base image user and passwordless sudo (pinned tag): https://raw.githubusercontent.com/ray-project/ray/ray-2.61.0/docker/base-deps/Dockerfile
- Ray core gRPC server bind address (pinned tag): https://github.com/ray-project/ray/blob/ray-2.61.0/src/ray/rpc/grpc_server.cc#L68-L69
- Ray `IsLocalhost` (pinned tag): https://github.com/ray-project/ray/blob/ray-2.61.0/src/ray/util/network_util.h#L111-L113
- Ray `ray start` `--dashboard-host` default `get_localhost_ip()` and `--dashboard-port` default `DEFAULT_DASHBOARD_PORT` (8265), with `GetLocalhostIP()` resolving `localhost` as IPv4 first, then IPv6, else `127.0.0.1` (pinned tag). Ray `ray start` dashboard host and port default sources (pinned tag): https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/scripts/scripts.py#L601-L617, https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/ray_constants.py#L323 and https://github.com/ray-project/ray/blob/ray-2.61.0/src/ray/util/network_util.cc#L257-L278
- Ray Serve replica inter-deployment gRPC server (pinned tag): https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/serve/_private/replica.py#L1838
- Ray Client server listeners, `--host` address plus loopback (pinned tag): https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/util/client/server/server.py#L798-L800
- Ray Client proxier listeners, `--host` address plus loopback (pinned tag): https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/util/client/server/proxier.py#L914-L916
- Ray Client server started with the node IP address (pinned tag): https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/node.py#L1614-L1617
- Ray Client server `--host` set from that address (pinned tag): https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/services.py#L2488-L2495
- Ray dashboard agent HTTP listener (pinned tag): default `52365`, the `ray start` flags for the four agent ports, the node-IP-plus-loopback bind, the token middleware with its two exempt health paths and its rejection of a non-empty authorization header without token auth, and the browser-request heuristic. Ray dashboard agent HTTP listener sources (pinned tag): https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/ray_constants.py#L327, https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/scripts/scripts.py#L618-L635 and https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/scripts/scripts.py#L687-L692. Ray dashboard agent HTTP listener sources (pinned tag), continued: https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/http_server_agent.py#L20-L23, https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/http_server_agent.py#L54-L66 and https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/http_server_agent.py#L107-L113. Ray dashboard agent HTTP listener sources (pinned tag), continued: https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/authentication/http_token_authentication.py#L45-L106 and https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/optional_utils.py#L131-L208
- Ray Jobs agent routes and the head's forwarding to them (pinned tag): submit, stop, delete, logs and log tail on the agent; the head's submission client, its head-node agent resolution and its token header. Ray Jobs agent route and head forwarding sources (pinned tag): https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/modules/job/job_agent.py#L32-L196, https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/modules/job/job_head.py#L126-L147 and https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/modules/job/job_head.py#L280-L293
- Ray dashboard head HTTP application, its exempt paths and the token middleware it installs (pinned tag): https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/http_server_head.py#L426-L449
- Ray log directory served by the agent, and its log and profiling gRPC services (pinned tag). Ray agent-served log directory and gRPC service sources (pinned tag): https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/modules/log/log_agent.py#L242-L246 and https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/modules/log/log_agent.py#L261-L303. Ray agent-served log directory and gRPC service sources (pinned tag), continued: https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/modules/log/log_agent.py#L340-L408 and https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/modules/reporter/reporter_agent.py#L693-L761
- Ray dashboard agent gRPC bind and its server-builder call, and the minimal-install case (pinned tag): https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/agent.py#L155-L175, https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/agent.py#L188-L193 and https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/agent.py#L116-L133. Ray gRPC server builder, which adds the authentication server interceptor in every authentication mode (pinned tag; the interceptor's own checks not read): https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/grpc_utils.py#L101-L130
- Ray agent ports defaulting to OS-assigned, and both agents launched by the raylet regardless of `--include-dashboard` (pinned tag). Ray agent port and launch sources (pinned tag): https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/node.py#L393-L398, https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/node.py#L1727-L1737 and https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/node.py#L1836. Ray agent port and launch sources (pinned tag), continued: https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/services.py#L1389-L1395 and https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/services.py#L1883-L1904. Ray agent port and launch sources (pinned tag), continued: https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/services.py#L1942-L1953 and https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/services.py#L2046-L2055
- Ray Prometheus metrics endpoint bind and its token-checked WSGI server (pinned tag): https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/modules/reporter/reporter_agent.py#L610-L631 and https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/prometheus_exporter.py#L330-L340
- Ray runtime env agent bind, routes and token middleware (pinned tag): https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/runtime_env/agent/main.py#L218-L224 and https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/runtime_env/agent/main.py#L243-L248
- Ray all-interfaces address (pinned tag): `get_all_interfaces_ip()` calls `GetAllInterfacesIP`, which returns `0.0.0.0`, or `::` for an IPv6 localhost: https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/includes/network_util.pxi#L103-L110 and https://github.com/ray-project/ray/blob/ray-2.61.0/src/ray/util/network_util.cc#L280-L289
- Ray effective node address, CLI and Python localhost normalization, and whole-node cluster-mode setting (pinned tag). Ray node address and cluster-mode sources (pinned tag): https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/scripts/scripts.py#L850-L854 and https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/services.py#L782-L817. Ray node address and cluster-mode sources (pinned tag), continued: https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/worker.py#L1833-L1834 and https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/ray_constants.py#L670-L677
- Ray local `ray.init()` cluster agent HTTP default, inherited from `RayParams` (pinned tag): https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/parameter.py#L165-L167 and https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/worker.py#L1882-L1910
- Ray minimal mode dependency test, module filtering, absent reporter/exporter and runtime env agent's vendored aiohttp (pinned tag). Ray minimal mode sources (pinned tag): https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/utils.py#L1147-L1161, https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/services.py#L1930-L1934 and https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/utils.py#L310-L339. Ray minimal mode sources (pinned tag), continued: https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/agent.py#L116-L133, https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/modules/reporter/reporter_agent.py#L2452-L2454 and https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/runtime_env/agent/main.py#L23-L33
- Ray metrics collection enabled by default and raylet propagation of its disable option (pinned tag): https://github.com/ray-project/ray/blob/ray-2.61.0/src/ray/common/ray_config_def.h#L719-L720 and https://github.com/ray-project/ray/blob/ray-2.61.0/src/ray/raylet/node_manager.cc#L3567-L3570
- Ray agent-local job managers and default head placement, with resource, label-selector and worker-placement overrides (pinned tag). Ray job manager and placement sources (pinned tag): https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/modules/job/job_agent.py#L198-L205 and https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/modules/job/job_manager.py#L427-L469. Ray job manager and placement sources (pinned tag), continued: https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/modules/job/job_manager.py#L570-L612
- Ray metrics imports the standard WSGI server (pinned tag), whose default server inherits `AF_INET` (CPython v3.11.0). That WSGI import and `AF_INET` default are the source basis for the IPv4-only bind and `::1` limitation. Ray metrics WSGI server sources (pinned tag): https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/prometheus_exporter.py#L10 and https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/prometheus_exporter.py#L330-L340. CPython `AF_INET` default sources (CPython v3.11.0): https://github.com/python/cpython/blob/v3.11.0/Lib/wsgiref/simple_server.py#L1-L160, https://github.com/python/cpython/blob/v3.11.0/Lib/http/server.py#L120-L145 and https://github.com/python/cpython/blob/v3.11.0/Lib/socketserver.py#L400-L480
- Ray direct `/logs/` Verify discriminator: static directory index inside the agent middleware, disabled-mode pass-through for requests that carry no authorization header, 401 for missing credentials, valid-token access and exact health exemptions (pinned tag). Ray direct `/logs/` Verify discriminator sources (pinned tag): https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/modules/log/log_agent.py#L242-L246 and https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/http_server_agent.py#L20-L23. Ray direct `/logs/` Verify discriminator sources (pinned tag), continued: https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/http_server_agent.py#L102-L114 and https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/authentication/http_token_authentication.py#L45-L106
- Kubernetes security contexts (runAsNonRoot, drop capabilities, seccomp): https://kubernetes.io/docs/tasks/configure-pod-container/security-context/
- KubeRay ray-cluster Helm chart values (head/worker podSecurityContext and securityContext, default {}): https://github.com/kuberay-project/kuberay/blob/v1.7.3/helm-chart/ray-cluster/values.yaml
- [Ray ray-2.61.0 Serve gRPC default port and servicer-function requirement (checked December 2026)](https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/serve/config.py#L1109-L1117).


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- ray: Ray pinned source (ray-2.61.0)
- token-min: Ray token authentication introduction (2.52.0)
- docs: Ray documentation (unknown)
- redis-history: Ray Redis history announcement (unknown)
- kuberay-auth: KubeRay authentication documentation (unknown)
- kuberay: KubeRay chart (v1.7.3)
- kuberay-auth-source: KubeRay authentication source (v1.6.0)
- kuberay-auth-prior: KubeRay prior RayCluster types (v1.5.0)
- docker: Docker publishing documentation (unknown)
- kubernetes: Kubernetes security contexts (unknown)
- docker-release: Docker Engine release notes (4e9a5751518ed8223a8dcde53693badddd72604f)
- python: CPython WSGI server (v3.11.0)
- curl: curl minimum write-out version (7.75.0)

Claims (full source mapping in the JSON block below):

- boundary (REASONED; docs): Dashboard, Jobs and Client access permits arbitrary code execution; use an isolated cluster network and separate clusters for mutually untrusted jobs.
- dashboard (REASONED; ray): Dashboard defaults to resolved localhost, IPv4 before IPv6 then 127.0.0.1, on port 8265; state loopback explicitly.
- docker (REASONED; docker, docker-release): Bridge publishing uses host loopback and container-interface bind; this guide assesses Docker 28.0.0 or later with normal NAT as the loopback-isolation minimum because the 28.0.0 release notes record a fix for neighbour hosts reaching loopback-mapped ports.
- access (REASONED; docs, kuberay-auth): Reach Dashboard/Jobs through loopback SSH forwarding, launcher forwarding, KubeRay forwarding or a private tailnet; public browser access needs an authenticating TLS proxy.
- head-ports (REASONED; docs): Head GCS uses 6379 and Client 10001; worker ports default 10002-19999 plus randomized listeners.
- core-bind (REASONED; ray): Core gRPC source binds all interfaces unless node address is exactly 127.0.0.1, ::1 or localhost; private node IP does not imply private bind.
- gcs-observation (DEMONSTRATED; ray): Four attempted Ray 2.58.0 loopback starts still showed GCS *:6379; the cause was not established and the watcher stopped the runs.
- client-bind (REASONED; ray): Ray Client server/proxier listen on the supplied node address plus loopback. Guide advice: restrict access and prefer Jobs over publishing Client.
- serve-replica (REASONED; ray): Serve inter-deployment gRPC binds [::] on an OS-chosen port; this is source reasoning, not a run.
- agents (REASONED; ray): --include-dashboard=false does not stop dashboard/runtime-env agents; head dashboard itself is reduced to usage stats.
- minimal (REASONED; ray): Missing optional imports select minimal mode: no agent HTTP/gRPC or metrics reporter; runtime-env HTTP remains. Base installs may have full dependencies.
- agent-http (REASONED; ray): Non-minimal agent HTTP defaults 52365, including ray.init; --dashboard-agent-listen-port changes it, with node-IP plus conditional localhost binds.
- agent-jobs (REASONED; ray): Direct /api/job_agent/jobs/ submission and stop/delete/log routes bypass a proxy on 8265; head forwarding reaches its agent job manager.
- agent-placement (REASONED; ray): Worker agents accept cluster submissions with their own managers; drivers normally use the head unless resources, labels or worker-placement override permit workers.
- agent-logs (REASONED; ray): Agent static /logs exposes the node log directory and index.
- agent-http-auth (REASONED; ray): With token mode disabled a browser heuristic is the only filter, and from 2.61.0 a non-empty Authorization or X-Ray-Authorization header gets 401; token mode guards all agent HTTP paths except two health endpoints.
- agent-grpc (REASONED; ray): Agent gRPC defaults OS-assigned with --dashboard-agent-grpc-port override; localhost or wildcard bind serves log/profiling RPCs. Its server builder adds the auth interceptor in every mode; the interceptor's checks were not read.
- runtime-agent (REASONED; ray): Runtime-env HTTP defaults OS-assigned on node IP with --runtime-env-agent-port override; create/delete installs packages, and token middleware exempts no route.
- metrics-agent (REASONED; ray): Metrics default enabled; non-minimal reporter uses an OS-assigned port or --metrics-export-port; from 2.61.0 its WSGI server is token-checked unless RAY_AUTH_SKIP_METRICS=1 or auth is disabled.
- metrics-ipv4 (REASONED; ray, python): WSGI metrics uses AF_INET: empty address is IPv4 wildcard, localhost is used for local node addresses, and resolved ::1 cannot bind this socket.
- node-normalization (REASONED; ray): Both CLI and ray.init normalize localhost node arguments to a discovered address; cluster-mode setting changes whole-node selection, not independent agent binds.
- agent-family (REASONED; ray): Agent gRPC wildcard selection is 0.0.0.0 or :: based on resolved localhost, independently of node address family.
- gcs-not-redis (REASONED; redis-history, docs): 6379 is GCS, not Redis; Redis stopped being launched by default in 1.11.
- redis-backend (REASONED; docs): External Redis is opt-in GCS fault-tolerance storage; Redis credentials do not authenticate GCS clients and RAY_REDIS_PASSWORD is not a head flag substitute.
- token-default (REASONED; token-min, ray): Shared token authentication exists since 2.52.0, is on by default for local clusters from 2.59.0 and for every cluster from 2.61.0; RAY_AUTH_MODE=disabled on every node and client opts out (ray up reads the auth_mode YAML key), and other values fail at startup. It supplements network isolation and does not protect Serve apps.
- token-input (REASONED; ray): As the Ray token authentication documentation advises, keep token mode, the 2.61.0 default; precedence is RAY_AUTH_TOKEN, RAY_AUTH_TOKEN_PATH then ~/.ray/auth_token, shared by every node/client.
- token-storage (REASONED; ray): Generate token files before startup, since ray start never creates one; keep them 0600 in a 0700 ~/.ray and copy them to each node; tokens are plaintext, do not expire and must never be committed.
- token-transport (REASONED; docs, ray): Token HTTP headers require a trusted tunnel or TLS; plaintext HTTP exposes them on the network.
- proxy-auth-header (REASONED; ray): A fronting proxy must strip its own Authorization header: token mode checks it as the Ray token and answers 403, and from 2.61.0 disabled mode answers 401 to a non-empty Authorization or X-Ray-Authorization header.
- kuberay-token (REASONED; kuberay-auth, kuberay-auth-source, kuberay-auth-prior): KubeRay v1.6.0 defines authOptions; v1.5.0 RayClusterSpec lacks it. With token mode enabled, the controller creates a random-token Secret when Kubernetes ServiceAccount token authentication is off, SecretName is null or empty, and the generated-name Secret does not already exist; it leaves an existing generated-name Secret or a supplied named Secret in place and creates no Secret in ServiceAccount mode. The pod builder sets RAY_AUTH_MODE when unset on head and worker Ray containers, on the wait-gcs-ready init container when present, and on the head autoscaler when autoscaling is enabled; outside ServiceAccount mode it adds RAY_AUTH_TOKEN from the selected Secret when unset, and in ServiceAccount mode it does not add RAY_AUTH_TOKEN. This guide infers support in v1.6.0 and later from the compared tags; later releases have not been checked.
- kuberay-ray-261 (REASONED; ray): Per the ray-2.61.0 release notes, KubeRay 1.7.x and earlier fail to start a head without authOptions mode token, and KubeRay 1.8.0 and later set RAY_AUTH_MODE=disabled when authOptions is unset; not checked in KubeRay source.
- mfa (REASONED; docs): Ray has no user accounts; MFA belongs on SSH, tailnet or identity-aware proxy access.
- grpc-tls (REASONED; docs): RAY_USE_TLS defaults 0; export it and server certificate/key/CA variables on every node before startup for internal gRPC mutual TLS.
- tls-scope (REASONED; docs): gRPC TLS can cost performance and does not replace isolation or the dashboard/Jobs HTTP TLS proxy.
- runtime-code (REASONED; docs): Job runtime_env installs before entrypoint; ray.init environments apply to child tasks/actors. Packages, archives, py_executable and setup hooks execute submitted code.
- runtime-policy (REASONED; docs): No built-in package/URI/hook admission policy; eager_install and setup_timeout_seconds control timing, not trust. Prebuild reviewed dependencies.
- serve-bind (REASONED; docs): Serve HTTP defaults port 8000, Python host 127.0.0.1 but config-file host 0.0.0.0; EveryNode puts proxies on nodes with replicas.
- serve-auth (REASONED; docs): Serve apps have no built-in application auth and are outside cluster token mode; restrict origins and add proxy or FastAPI authentication.
- serve-tls (REASONED; docs): Serve ssl_keyfile/ssl_certfile/ssl_ca_certs default None; supplying a CA does not itself require client certificates.
- serve-grpc (REASONED; docs, ray): Optional Serve gRPC uses 9000 only with configured servicer functions.
- image-privilege (REASONED; ray): Official image ray UID 1000/GID 100 has passwordless sudo; non-root startup alone does not prevent root escalation.
- pod-security (REASONED; kuberay, kubernetes): KubeRay v1.7.3 head/worker pod/container contexts default empty; enforce non-root UID/GID, no privilege escalation, dropped capabilities and RuntimeDefault seccomp.
- verify-inventory (REASONED; ray): Guide advice: inventory every head/worker and actual randomized agent ports after restarts; expected missing listeners need explanation. No isolated multi-node cluster was available.
- verify-external (REASONED; docs, curl): Guide advice: probe every routed IPv4/IPv6 origin and inventoried port; completed TCP, even HTTP 401 or non-HTTP, proves exposure. Guide advice: resolver/local errors are inconclusive.
- verify-jobs (REASONED; ray, kuberay-auth): Through the trusted tunnel valid-token submission must succeed and a token-free Jobs API request sent with curl must get HTTP 401, not a connection error; per the 2.61.0 notes a client without the right token fails at once.
- verify-grpc-tls (REASONED; docs): ray health-check must pass with the correct CA and fail certificate verification with a wrong CA/name; local config errors are inconclusive.
- verify-agent (REASONED; ray): Direct non-browser /logs/ must expose an index with token mode off, allow a valid token with it on and reject absent tokens with 401; health exemptions cannot discriminate; from 2.61.0 a token sent to a disabled agent gets 401.
- verify-token-secret (REASONED; ray, curl): Trusted-path hidden prompt and stdin header avoid new token argv/history exposure and set +x avoids tracing; account owner/root can still read memory.

````json
{
  "schema": 1,
  "checked": "2026-12-20",
  "documentation_checked": "2026-09",
  "body_sha256": "e424557be4cdc185d2bd3ee340abdb6864768e80d9b7669917402db5aa1f522e",
  "components": {
    "ray": {
      "name": "Ray pinned source",
      "basis": "ray-2.61.0",
      "sources": {
        "s08b4daf8f65b": "https://github.com/ray-project/ray/blob/ray-2.61.0/doc/source/ray-security/token-auth.md",
        "s6c4b84883cb7": "https://github.com/ray-project/ray/blob/ray-2.61.0/src/ray/common/ray_config_def.h#L35-L39",
        "seb7b5fec740c": "https://raw.githubusercontent.com/ray-project/ray/ray-2.61.0/docker/base-deps/Dockerfile",
        "s0636284d7d3b": "https://github.com/ray-project/ray/blob/ray-2.61.0/src/ray/rpc/grpc_server.cc#L68-L69",
        "sb6d765b95272": "https://github.com/ray-project/ray/blob/ray-2.61.0/src/ray/util/network_util.h#L111-L113",
        "sc2348fdbcd3c": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/scripts/scripts.py#L601-L617",
        "s8d6375611795": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/ray_constants.py#L323",
        "s95cae91bd098": "https://github.com/ray-project/ray/blob/ray-2.61.0/src/ray/util/network_util.cc#L257-L278",
        "s51d3afec811c": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/serve/_private/replica.py#L1838",
        "s9f3f3b0aacaf": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/util/client/server/server.py#L798-L800",
        "s141650c277cd": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/util/client/server/proxier.py#L914-L916",
        "s57cb009b2578": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/node.py#L1614-L1617",
        "s293b4db2381c": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/services.py#L2488-L2495",
        "s0956c0a84a72": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/ray_constants.py#L327",
        "s9b955417e010": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/scripts/scripts.py#L618-L635",
        "s25740da7b7c0": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/scripts/scripts.py#L687-L692",
        "sf0d268d81c71": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/http_server_agent.py#L20-L23",
        "sb85ab5bb8343": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/http_server_agent.py#L54-L66",
        "s8d54b3b37507": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/http_server_agent.py#L107-L113",
        "sc62fec97aab5": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/authentication/http_token_authentication.py#L45-L106",
        "s78eddfc428bf": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/optional_utils.py#L131-L208",
        "s04f5f77c0a71": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/modules/job/job_agent.py#L32-L196",
        "sd79847705d5b": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/modules/job/job_head.py#L126-L147",
        "sf82cc668c02d": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/modules/job/job_head.py#L280-L293",
        "se4d298ef7cef": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/modules/log/log_agent.py#L242-L246",
        "s0e8f8c0893f4": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/modules/log/log_agent.py#L261-L303",
        "seb306df23e30": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/modules/log/log_agent.py#L340-L408",
        "s3d126348eba0": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/modules/reporter/reporter_agent.py#L693-L761",
        "sb49cc15eb5fa": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/agent.py#L155-L175",
        "s3c79934c3939": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/agent.py#L188-L193",
        "sc4c9ea0041e9": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/agent.py#L116-L133",
        "sa55376bc0f02": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/grpc_utils.py#L101-L130",
        "s4b9a4a6f77f3": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/node.py#L393-L398",
        "sfc793cac65b8": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/node.py#L1727-L1737",
        "s3bc8908dc116": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/node.py#L1836",
        "sb73e0cd2ee8c": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/services.py#L1389-L1395",
        "sc91434fa538d": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/services.py#L1883-L1904",
        "s7353c8a90d5b": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/services.py#L1942-L1953",
        "s4fe806d77c53": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/services.py#L2046-L2055",
        "sa1ff8a6d1340": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/modules/reporter/reporter_agent.py#L610-L631",
        "s35ad8475e276": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/prometheus_exporter.py#L330-L340",
        "s73ce0988863e": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/runtime_env/agent/main.py#L218-L224",
        "sdb1539447ac6": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/runtime_env/agent/main.py#L243-L248",
        "s765a1aab5ad4": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/includes/network_util.pxi#L103-L110",
        "s8ad92c3352e3": "https://github.com/ray-project/ray/blob/ray-2.61.0/src/ray/util/network_util.cc#L280-L289",
        "s9391aaed7eb0": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/scripts/scripts.py#L850-L854",
        "s1a7fb8c39731": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/services.py#L782-L817",
        "s6f08fc2d60a9": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/worker.py#L1833-L1834",
        "sead4f823f1db": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/ray_constants.py#L670-L677",
        "s37127382bce9": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/parameter.py#L165-L167",
        "sa62b171c5695": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/worker.py#L1882-L1910",
        "s4accd7a30d59": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/utils.py#L1147-L1161",
        "sc9d8258a0cee": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/services.py#L1930-L1934",
        "s692a36be0ac1": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/utils.py#L310-L339",
        "sc5285f753d4b": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/modules/reporter/reporter_agent.py#L2452-L2454",
        "sf58be4c4540e": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/runtime_env/agent/main.py#L23-L33",
        "s313377ccf5a9": "https://github.com/ray-project/ray/blob/ray-2.61.0/src/ray/common/ray_config_def.h#L719-L720",
        "s365afac92727": "https://github.com/ray-project/ray/blob/ray-2.61.0/src/ray/raylet/node_manager.cc#L3567-L3570",
        "s04d94b1ed41c": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/modules/job/job_agent.py#L198-L205",
        "s446b903f4536": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/modules/job/job_manager.py#L427-L469",
        "sd5481987e237": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/modules/job/job_manager.py#L570-L612",
        "s74fef1299e28": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/prometheus_exporter.py#L10",
        "sa04edbc881b8": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/http_server_agent.py#L102-L114",
        "s7212dc1d18a9": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/serve/config.py#L1109-L1117",
        "s548b9396b58e": "https://github.com/ray-project/ray/releases/tag/ray-2.59.0",
        "s584006a10fed": "https://github.com/ray-project/ray/releases/tag/ray-2.60.0",
        "s26347acd1a64": "https://github.com/ray-project/ray/releases/tag/ray-2.61.0",
        "sa681a47de29b": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/authentication/http_token_authentication.py#L111-L154",
        "seaa244682b0c": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/_private/authentication/http_token_authentication.py#L209-L233",
        "s59ee4a7d9bb1": "https://github.com/ray-project/ray/releases/tag/ray-2.60.1",
        "s716c70b44c31": "https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/dashboard/http_server_head.py#L426-L449"
      }
    },
    "token-min": {
      "name": "Ray token authentication introduction",
      "basis": "2.52.0",
      "sources": {
        "sa5e2c2d58c12": "https://docs.ray.io/en/latest/ray-security/index.html"
      }
    },
    "docs": {
      "name": "Ray documentation",
      "basis": "unknown",
      "sources": {
        "sa5e2c2d58c12": "https://docs.ray.io/en/latest/ray-security/index.html",
        "s6f0aa11f549a": "https://docs.ray.io/en/latest/ray-security/token-auth.html",
        "s56c7c98ab722": "https://docs.ray.io/en/latest/cluster/cli.html",
        "s261570b2672b": "https://docs.ray.io/en/latest/ray-core/configure.html",
        "sc375ff2ca01f": "https://docs.ray.io/en/latest/ray-core/handling-dependencies.html",
        "sb7a1d0b7dfb3": "https://docs.ray.io/en/latest/ray-core/api/doc/ray.runtime_env.RuntimeEnv.html",
        "scd3f7d8a9b02": "https://docs.ray.io/en/latest/serve/api/doc/ray.serve.config.HTTPOptions.html",
        "s15aa6ec80fb8": "https://docs.ray.io/en/latest/serve/api/doc/ray.serve.schema.HTTPOptionsSchema.html",
        "s045d75fbdecc": "https://docs.ray.io/en/latest/serve/api/doc/ray.serve.schema.ServeDeploySchema.html",
        "sc98a37c2b157": "https://docs.ray.io/en/latest/serve/http-guide.html",
        "s54ed4b890b65": "https://docs.ray.io/en/latest/cluster/kubernetes/user-guides/kuberay-gcs-ft.html"
      }
    },
    "redis-history": {
      "name": "Ray Redis history announcement",
      "basis": "unknown",
      "sources": {
        "sb5afda59324d": "https://www.anyscale.com/blog/redis-in-ray-past-and-future"
      }
    },
    "kuberay-auth": {
      "name": "KubeRay authentication documentation",
      "basis": "unknown",
      "sources": {
        "saf5247262bc7": "https://docs.ray.io/en/latest/cluster/kubernetes/user-guides/kuberay-auth.html"
      }
    },
    "kuberay": {
      "name": "KubeRay chart",
      "basis": "v1.7.3",
      "sources": {
        "s626d18971231": "https://github.com/kuberay-project/kuberay/blob/v1.7.3/helm-chart/ray-cluster/values.yaml"
      }
    },
    "kuberay-auth-source": {
      "name": "KubeRay authentication source",
      "basis": "v1.6.0",
      "sources": {
        "s417d19011876": "https://github.com/kuberay-project/kuberay/blob/v1.6.0/ray-operator/apis/ray/v1/raycluster_types.go#L17-L19",
        "s458847583318": "https://github.com/kuberay-project/kuberay/blob/v1.6.0/ray-operator/apis/ray/v1/raycluster_types.go#L81-L107",
        "sb656a53eb388": "https://github.com/kuberay-project/kuberay/blob/v1.6.0/ray-operator/controllers/ray/raycluster_controller.go#L369-L433",
        "s950487dca90c": "https://github.com/kuberay-project/kuberay/blob/v1.6.0/ray-operator/controllers/ray/common/pod.go#L194-L220",
        "s75fe88e2e7f7": "https://github.com/kuberay-project/kuberay/blob/v1.6.0/ray-operator/controllers/ray/common/pod.go#L234-L236",
        "s0c69263cf3da": "https://github.com/kuberay-project/kuberay/blob/v1.6.0/ray-operator/controllers/ray/common/pod.go#L253-L271",
        "sa247fb19c9a7": "https://github.com/kuberay-project/kuberay/blob/v1.6.0/ray-operator/controllers/ray/common/pod.go#L296-L336",
        "se2297a39bafa": "https://github.com/kuberay-project/kuberay/blob/v1.6.0/ray-operator/controllers/ray/common/pod.go#L460-L462",
        "s98da5c4b5deb": "https://github.com/kuberay-project/kuberay/blob/v1.6.0/ray-operator/controllers/ray/utils/util.go#L760-L766"
      }
    },
    "kuberay-auth-prior": {
      "name": "KubeRay prior RayCluster types",
      "basis": "v1.5.0",
      "sources": {
        "s5c1c11450a05": "https://github.com/kuberay-project/kuberay/blob/v1.5.0/ray-operator/apis/ray/v1/raycluster_types.go#L12-L47"
      }
    },
    "docker": {
      "name": "Docker publishing documentation",
      "basis": "unknown",
      "sources": {
        "s1e53417c513d": "https://docs.docker.com/engine/network/port-publishing/"
      }
    },
    "kubernetes": {
      "name": "Kubernetes security contexts",
      "basis": "unknown",
      "sources": {
        "sb78ea91d0308": "https://kubernetes.io/docs/tasks/configure-pod-container/security-context/"
      }
    },
    "docker-release": {
      "name": "Docker Engine release notes",
      "basis": "4e9a5751518ed8223a8dcde53693badddd72604f",
      "sources": {
        "sd733f57ded23": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/release-notes/28.md#L768-L768"
      }
    },
    "python": {
      "name": "CPython WSGI server",
      "basis": "v3.11.0",
      "sources": {
        "sdd5a8e2ab59c": "https://github.com/python/cpython/blob/v3.11.0/Lib/wsgiref/simple_server.py#L1-L160",
        "se4933ce3da65": "https://github.com/python/cpython/blob/v3.11.0/Lib/http/server.py#L120-L145",
        "s0020052d7267": "https://github.com/python/cpython/blob/v3.11.0/Lib/socketserver.py#L400-L480"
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
    "boundary": {"text": "Dashboard, Jobs and Client access permits arbitrary code execution; use an isolated cluster network and separate clusters for mutually untrusted jobs.", "components": ["docs"], "sources": ["docs:sa5e2c2d58c12"], "status": "REASONED"},
    "dashboard": {"text": "Dashboard defaults to resolved localhost, IPv4 before IPv6 then 127.0.0.1, on port 8265; state loopback explicitly.", "components": ["ray"], "sources": ["ray:sc2348fdbcd3c", "ray:s8d6375611795", "ray:s95cae91bd098"], "status": "REASONED"},
    "docker": {"text": "Bridge publishing uses host loopback and container-interface bind; this guide assesses Docker 28.0.0 or later with normal NAT as the loopback-isolation minimum because the 28.0.0 release notes record a fix for neighbour hosts reaching loopback-mapped ports.", "components": ["docker", "docker-release"], "sources": ["docker:s1e53417c513d", "docker-release:sd733f57ded23"], "status": "REASONED"},
    "access": {"text": "Reach Dashboard/Jobs through loopback SSH forwarding, launcher forwarding, KubeRay forwarding or a private tailnet; public browser access needs an authenticating TLS proxy.", "components": ["docs", "kuberay-auth"], "sources": ["docs:sa5e2c2d58c12", "docs:s56c7c98ab722", "kuberay-auth:saf5247262bc7"], "status": "REASONED"},
    "head-ports": {"text": "Head GCS uses 6379 and Client 10001; worker ports default 10002-19999 plus randomized listeners.", "components": ["docs"], "sources": ["docs:s56c7c98ab722", "docs:s261570b2672b"], "status": "REASONED"},
    "core-bind": {"text": "Core gRPC source binds all interfaces unless node address is exactly 127.0.0.1, ::1 or localhost; private node IP does not imply private bind.", "components": ["ray"], "sources": ["ray:s0636284d7d3b", "ray:sb6d765b95272"], "status": "REASONED"},
    "gcs-observation": {"text": "Four attempted Ray 2.58.0 loopback starts still showed GCS *:6379; the cause was not established and the watcher stopped the runs.", "components": ["ray"], "sources": ["ray:s0636284d7d3b", "ray:sb6d765b95272"], "status": "DEMONSTRATED", "evidence": "in each of four runs using `ray start --head --node-ip-address=127.0.0.1 --port=6379 --dashboard-host=127.0.0.1`, `ss` still showed the GCS listener as `*:6379`."},
    "client-bind": {"text": "Ray Client server/proxier listen on the supplied node address plus loopback. Guide advice: restrict access and prefer Jobs over publishing Client.", "components": ["ray"], "sources": ["ray:s9f3f3b0aacaf", "ray:s141650c277cd", "ray:s57cb009b2578", "ray:s293b4db2381c"], "status": "REASONED"},
    "serve-replica": {"text": "Serve inter-deployment gRPC binds [::] on an OS-chosen port; this is source reasoning, not a run.", "components": ["ray"], "sources": ["ray:s51d3afec811c"], "status": "REASONED"},
    "agents": {"text": "--include-dashboard=false does not stop dashboard/runtime-env agents; head dashboard itself is reduced to usage stats.", "components": ["ray"], "sources": ["ray:sfc793cac65b8", "ray:s3bc8908dc116", "ray:sb73e0cd2ee8c", "ray:sc91434fa538d", "ray:s7353c8a90d5b", "ray:s4fe806d77c53"], "status": "REASONED"},
    "minimal": {"text": "Missing optional imports select minimal mode: no agent HTTP/gRPC or metrics reporter; runtime-env HTTP remains. Base installs may have full dependencies.", "components": ["ray"], "sources": ["ray:sc4c9ea0041e9", "ray:s4accd7a30d59", "ray:sc9d8258a0cee", "ray:s692a36be0ac1", "ray:sc5285f753d4b", "ray:sf58be4c4540e"], "status": "REASONED"},
    "agent-http": {"text": "Non-minimal agent HTTP defaults 52365, including ray.init; --dashboard-agent-listen-port changes it, with node-IP plus conditional localhost binds.", "components": ["ray"], "sources": ["ray:s0956c0a84a72", "ray:s9b955417e010", "ray:sb85ab5bb8343", "ray:s37127382bce9", "ray:sa62b171c5695"], "status": "REASONED"},
    "agent-jobs": {"text": "Direct /api/job_agent/jobs/ submission and stop/delete/log routes bypass a proxy on 8265; head forwarding reaches its agent job manager.", "components": ["ray"], "sources": ["ray:s04f5f77c0a71", "ray:sd79847705d5b", "ray:sf82cc668c02d"], "status": "REASONED"},
    "agent-placement": {"text": "Worker agents accept cluster submissions with their own managers; drivers normally use the head unless resources, labels or worker-placement override permit workers.", "components": ["ray"], "sources": ["ray:s04d94b1ed41c", "ray:s446b903f4536", "ray:sd5481987e237"], "status": "REASONED"},
    "agent-logs": {"text": "Agent static /logs exposes the node log directory and index.", "components": ["ray"], "sources": ["ray:se4d298ef7cef"], "status": "REASONED"},
    "agent-http-auth": {"text": "With token mode disabled a browser heuristic is the only filter, and from 2.61.0 a non-empty Authorization or X-Ray-Authorization header gets 401; token mode guards all agent HTTP paths except two health endpoints.", "components": ["ray"], "sources": ["ray:sf0d268d81c71", "ray:s8d54b3b37507", "ray:sc62fec97aab5", "ray:s78eddfc428bf"], "status": "REASONED"},
    "agent-grpc": {"text": "Agent gRPC defaults OS-assigned with --dashboard-agent-grpc-port override; localhost or wildcard bind serves log/profiling RPCs. Its server builder adds the auth interceptor in every mode; the interceptor's checks were not read.", "components": ["ray"], "sources": ["ray:s9b955417e010", "ray:s0e8f8c0893f4", "ray:seb306df23e30", "ray:s3d126348eba0", "ray:sb49cc15eb5fa", "ray:s3c79934c3939", "ray:s4b9a4a6f77f3", "ray:sa55376bc0f02"], "status": "REASONED"},
    "runtime-agent": {"text": "Runtime-env HTTP defaults OS-assigned on node IP with --runtime-env-agent-port override; create/delete installs packages, and token middleware exempts no route.", "components": ["ray"], "sources": ["ray:s4b9a4a6f77f3", "ray:s73ce0988863e", "ray:sdb1539447ac6", "ray:s9b955417e010"], "status": "REASONED"},
    "metrics-agent": {"text": "Metrics default enabled; non-minimal reporter uses an OS-assigned port or --metrics-export-port; from 2.61.0 its WSGI server is token-checked unless RAY_AUTH_SKIP_METRICS=1 or auth is disabled.", "components": ["ray"], "sources": ["ray:s4b9a4a6f77f3", "ray:sa1ff8a6d1340", "ray:s35ad8475e276", "ray:s313377ccf5a9", "ray:s365afac92727", "ray:s25740da7b7c0", "ray:sa681a47de29b"], "status": "REASONED"},
    "metrics-ipv4": {"text": "WSGI metrics uses AF_INET: empty address is IPv4 wildcard, localhost is used for local node addresses, and resolved ::1 cannot bind this socket.", "components": ["ray", "python"], "sources": ["ray:sa1ff8a6d1340", "ray:s35ad8475e276", "ray:s74fef1299e28", "python:sdd5a8e2ab59c", "python:se4933ce3da65", "python:s0020052d7267"], "status": "REASONED"},
    "node-normalization": {"text": "Both CLI and ray.init normalize localhost node arguments to a discovered address; cluster-mode setting changes whole-node selection, not independent agent binds.", "components": ["ray"], "sources": ["ray:s9391aaed7eb0", "ray:s1a7fb8c39731", "ray:s6f08fc2d60a9", "ray:sead4f823f1db"], "status": "REASONED"},
    "agent-family": {"text": "Agent gRPC wildcard selection is 0.0.0.0 or :: based on resolved localhost, independently of node address family.", "components": ["ray"], "sources": ["ray:s765a1aab5ad4", "ray:s8ad92c3352e3"], "status": "REASONED"},
    "gcs-not-redis": {"text": "6379 is GCS, not Redis; Redis stopped being launched by default in 1.11.", "components": ["redis-history", "docs"], "sources": ["redis-history:sb5afda59324d", "docs:s56c7c98ab722"], "status": "REASONED"},
    "redis-backend": {"text": "External Redis is opt-in GCS fault-tolerance storage; Redis credentials do not authenticate GCS clients and RAY_REDIS_PASSWORD is not a head flag substitute.", "components": ["docs"], "sources": ["docs:s56c7c98ab722", "docs:s54ed4b890b65"], "status": "REASONED"},
    "token-default": {"text": "Shared token authentication exists since 2.52.0, is on by default for local clusters from 2.59.0 and for every cluster from 2.61.0; RAY_AUTH_MODE=disabled on every node and client opts out (ray up reads the auth_mode YAML key), and other values fail at startup. It supplements network isolation and does not protect Serve apps.", "components": ["token-min", "ray"], "sources": ["token-min:sa5e2c2d58c12", "ray:s08b4daf8f65b", "ray:s6c4b84883cb7", "ray:s548b9396b58e", "ray:s584006a10fed", "ray:s26347acd1a64"], "status": "REASONED"},
    "token-input": {"text": "As the Ray token authentication documentation advises, keep token mode, the 2.61.0 default; precedence is RAY_AUTH_TOKEN, RAY_AUTH_TOKEN_PATH then ~/.ray/auth_token, shared by every node/client.", "components": ["ray"], "sources": ["ray:s08b4daf8f65b", "ray:s584006a10fed"], "status": "REASONED"},
    "token-storage": {"text": "Generate token files before startup, since ray start never creates one; keep them 0600 in a 0700 ~/.ray and copy them to each node; tokens are plaintext, do not expire and must never be committed.", "components": ["ray"], "sources": ["ray:s08b4daf8f65b", "ray:s26347acd1a64", "ray:s59ee4a7d9bb1"], "status": "REASONED"},
    "token-transport": {"text": "Token HTTP headers require a trusted tunnel or TLS; plaintext HTTP exposes them on the network.", "components": ["docs", "ray"], "sources": ["docs:s6f0aa11f549a", "ray:s08b4daf8f65b"], "status": "REASONED"},
    "proxy-auth-header": {"text": "A fronting proxy must strip its own Authorization header: token mode checks it as the Ray token and answers 403, and from 2.61.0 disabled mode answers 401 to a non-empty Authorization or X-Ray-Authorization header.", "components": ["ray"], "sources": ["ray:sc62fec97aab5", "ray:s08b4daf8f65b", "ray:s26347acd1a64"], "status": "REASONED"},
    "kuberay-token": {"text": "KubeRay v1.6.0 defines authOptions; v1.5.0 RayClusterSpec lacks it. With token mode enabled, the controller creates a random-token Secret when Kubernetes ServiceAccount token authentication is off, SecretName is null or empty, and the generated-name Secret does not already exist; it leaves an existing generated-name Secret or a supplied named Secret in place and creates no Secret in ServiceAccount mode. The pod builder sets RAY_AUTH_MODE when unset on head and worker Ray containers, on the wait-gcs-ready init container when present, and on the head autoscaler when autoscaling is enabled; outside ServiceAccount mode it adds RAY_AUTH_TOKEN from the selected Secret when unset, and in ServiceAccount mode it does not add RAY_AUTH_TOKEN. This guide infers support in v1.6.0 and later from the compared tags; later releases have not been checked.", "components": ["kuberay-auth", "kuberay-auth-source", "kuberay-auth-prior"], "sources": ["kuberay-auth:saf5247262bc7", "kuberay-auth-source:s417d19011876", "kuberay-auth-source:s458847583318", "kuberay-auth-source:sb656a53eb388", "kuberay-auth-source:s950487dca90c", "kuberay-auth-source:s75fe88e2e7f7", "kuberay-auth-source:s0c69263cf3da", "kuberay-auth-source:sa247fb19c9a7", "kuberay-auth-source:se2297a39bafa", "kuberay-auth-source:s98da5c4b5deb", "kuberay-auth-prior:s5c1c11450a05"], "status": "REASONED"},
    "kuberay-ray-261": {"text": "Per the ray-2.61.0 release notes, KubeRay 1.7.x and earlier fail to start a head without authOptions mode token, and KubeRay 1.8.0 and later set RAY_AUTH_MODE=disabled when authOptions is unset; not checked in KubeRay source.", "components": ["ray"], "sources": ["ray:s26347acd1a64"], "status": "REASONED"},
    "mfa": {"text": "Ray has no user accounts; MFA belongs on SSH, tailnet or identity-aware proxy access.", "components": ["docs"], "sources": ["docs:sa5e2c2d58c12"], "status": "REASONED"},
    "grpc-tls": {"text": "RAY_USE_TLS defaults 0; export it and server certificate/key/CA variables on every node before startup for internal gRPC mutual TLS.", "components": ["docs"], "sources": ["docs:s261570b2672b"], "status": "REASONED"},
    "tls-scope": {"text": "gRPC TLS can cost performance and does not replace isolation or the dashboard/Jobs HTTP TLS proxy.", "components": ["docs"], "sources": ["docs:sa5e2c2d58c12", "docs:s261570b2672b"], "status": "REASONED"},
    "runtime-code": {"text": "Job runtime_env installs before entrypoint; ray.init environments apply to child tasks/actors. Packages, archives, py_executable and setup hooks execute submitted code.", "components": ["docs"], "sources": ["docs:sc375ff2ca01f"], "status": "REASONED"},
    "runtime-policy": {"text": "No built-in package/URI/hook admission policy; eager_install and setup_timeout_seconds control timing, not trust. Prebuild reviewed dependencies.", "components": ["docs"], "sources": ["docs:sc375ff2ca01f", "docs:sb7a1d0b7dfb3"], "status": "REASONED"},
    "serve-bind": {"text": "Serve HTTP defaults port 8000, Python host 127.0.0.1 but config-file host 0.0.0.0; EveryNode puts proxies on nodes with replicas.", "components": ["docs"], "sources": ["docs:scd3f7d8a9b02", "docs:s15aa6ec80fb8", "docs:s045d75fbdecc"], "status": "REASONED"},
    "serve-auth": {"text": "Serve apps have no built-in application auth and are outside cluster token mode; restrict origins and add proxy or FastAPI authentication.", "components": ["docs"], "sources": ["docs:sa5e2c2d58c12", "docs:sc98a37c2b157"], "status": "REASONED"},
    "serve-tls": {"text": "Serve ssl_keyfile/ssl_certfile/ssl_ca_certs default None; supplying a CA does not itself require client certificates.", "components": ["docs"], "sources": ["docs:scd3f7d8a9b02"], "status": "REASONED"},
    "serve-grpc": {"text": "Optional Serve gRPC uses 9000 only with configured servicer functions.", "components": ["docs", "ray"], "sources": ["docs:s045d75fbdecc", "ray:s7212dc1d18a9"], "status": "REASONED"},
    "image-privilege": {"text": "Official image ray UID 1000/GID 100 has passwordless sudo; non-root startup alone does not prevent root escalation.", "components": ["ray"], "sources": ["ray:seb7b5fec740c"], "status": "REASONED"},
    "pod-security": {"text": "KubeRay v1.7.3 head/worker pod/container contexts default empty; enforce non-root UID/GID, no privilege escalation, dropped capabilities and RuntimeDefault seccomp.", "components": ["kuberay", "kubernetes"], "sources": ["kuberay:s626d18971231", "kubernetes:sb78ea91d0308"], "status": "REASONED"},
    "verify-inventory": {"text": "Guide advice: inventory every head/worker and actual randomized agent ports after restarts; expected missing listeners need explanation. No isolated multi-node cluster was available.", "components": ["ray"], "sources": ["ray:s0956c0a84a72", "ray:sb49cc15eb5fa", "ray:s4b9a4a6f77f3", "ray:sa1ff8a6d1340", "ray:s73ce0988863e"], "status": "REASONED", "verify": [1]},
    "verify-external": {"text": "Guide advice: probe every routed IPv4/IPv6 origin and inventoried port; completed TCP, even HTTP 401 or non-HTTP, proves exposure. Guide advice: resolver/local errors are inconclusive.", "components": ["docs", "curl"], "sources": ["docs:sa5e2c2d58c12", "docs:s261570b2672b", "curl:s2b2686afaf41"], "status": "REASONED", "verify": [2, 3]},
    "verify-jobs": {"text": "Through the trusted tunnel valid-token submission must succeed and a token-free Jobs API request sent with curl must get HTTP 401, not a connection error; per the 2.61.0 notes a client without the right token fails at once.", "components": ["ray", "kuberay-auth"], "sources": ["ray:s08b4daf8f65b", "ray:sc62fec97aab5", "ray:seaa244682b0c", "ray:s716c70b44c31", "ray:sd79847705d5b", "ray:s26347acd1a64", "kuberay-auth:saf5247262bc7"], "status": "REASONED", "verify": [4, 5]},
    "verify-grpc-tls": {"text": "ray health-check must pass with the correct CA and fail certificate verification with a wrong CA/name; local config errors are inconclusive.", "components": ["docs"], "sources": ["docs:s261570b2672b"], "status": "REASONED", "verify": [5]},
    "verify-agent": {"text": "Direct non-browser /logs/ must expose an index with token mode off, allow a valid token with it on and reject absent tokens with 401; health exemptions cannot discriminate; from 2.61.0 a token sent to a disabled agent gets 401.", "components": ["ray"], "sources": ["ray:se4d298ef7cef", "ray:sf0d268d81c71", "ray:sc62fec97aab5", "ray:sa04edbc881b8"], "status": "REASONED", "verify": [6]},
    "verify-token-secret": {"text": "Trusted-path hidden prompt and stdin header avoid new token argv/history exposure and set +x avoids tracing; account owner/root can still read memory.", "components": ["ray", "curl"], "sources": ["ray:s08b4daf8f65b", "curl:s2b2686afaf41"], "status": "REASONED", "verify": [6]}
  }
}
````
<!-- version-basis:end -->
