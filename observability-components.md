# Self-hosted observability components: node_exporter, Alertmanager, Pushgateway, Jaeger, and Loki

node_exporter, Alertmanager, Pushgateway, Jaeger and Loki are monitoring services that usually run beside Prometheus, handling host metrics, alerts, pushed metrics, traces and logs. This guide helps your AI assistant configure each securely, including private listeners, each component's TLS and authentication options switched on, and a login proxy for browsers.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/observability-components.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against node_exporter v1.12.1, Alertmanager v0.34.1, Pushgateway v1.11.3, Jaeger v2.21.0, Loki v3.7.11, Exporter toolkit v0.17.1, OpenTelemetry configtls v1.66.0, and OpenTelemetry basicauth extension v0.160.0, plus 2 more recorded bases; 4 further sources are pinned to a commit and 1 carries no recorded version. Metadata reviewed 2026-12-19; documentation checked September 2026. The guide records 108 claims: 14 demonstrated by a check that ran; 94 reasoned from cited sources and any earlier-form run (not a live demonstration of the shipped form).

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

The Prometheus server has its own section in [admin-uis.md](admin-uis.md). This guide covers the pieces
that usually run next to it, and each of them is an unauthenticated HTTP service by default. node_exporter
hands out a map of the host and a Go profiler. Alertmanager lets anyone create silences, so a real
incident stays quiet. Pushgateway lets anyone write or delete series that Prometheus then trusts. Jaeger's
query port serves every trace, and in v2 an MCP server on the same port. Loki answers any client that
names a tenant. None of them has a login screen or MFA. The three Prometheus-family tools can require
TLS client certificates or bcrypt basic auth natively, Loki can require client certificates but has no
login of its own, and Jaeger can take an OpenTelemetry authenticator, but all of these controls are off
until you configure them. Keep every listener private
([docker.md](docker.md), [cloud-firewalls.md](cloud-firewalls.md), [tunnels.md](tunnels.md)), and front
anything a person reaches with a browser per [fronting-auth.md](fronting-auth.md),
[nginx.md](nginx.md) or [caddy.md](caddy.md). Versions checked: node_exporter v1.12.1, Alertmanager
v0.34.1, Pushgateway v1.11.3, Jaeger v2.21.0, and Loki v3.7.11.

## Prometheus exporters and the shared web configuration

node_exporter listens on port 9100, and its `--web.listen-address` default is `:9100`. An address with
no host part binds every interface. The exporter serves `/metrics` without authentication. The v1.12.1
binary imports Go's `net/http/pprof` and serves the default mux, so `/debug/pprof/` also answers. On a
loopback run, both paths returned `200` with no credentials. The metrics show mounts, interfaces,
kernel and hardware, and the profiler exposes the command line and heap data. The Prometheus security
model says exporters "generally only talk to one configured instance with a preset set of
commands/requests", so the concern is disclosure rather than control. It is still a free survey of the
host for anyone who reaches the port.

node_exporter, Alertmanager and Pushgateway share one fix. The exporter-toolkit web configuration file,
passed with `--web.config.file`, turns on TLS and bcrypt basic auth for every HTTP path the process
serves. The toolkit calls the format experimental. Keep the listener private as well, even with the
file in place.

```yaml
# web.yml, passed as --web.config.file=/etc/prometheus/web.yml
tls_server_config:
  cert_file: /etc/prometheus/tls/server.crt
  key_file: /etc/prometheus/tls/server.key
  # For client certificates instead of (or as well as) passwords:
  # client_auth_type: RequireAndVerifyClientCert
  # client_ca_file: /etc/prometheus/tls/clients-ca.crt
basic_auth_users:
  # bcrypt hash; the toolkit docs suggest: htpasswd -nBC 10 "" | tr -d ':\n'
  scrape: REPLACE_WITH_A_BCRYPT_HASH
```

With this file on the v1.12.1 loopback run, plain HTTP to the port got `400`. HTTPS without credentials
got `401` on both `/metrics` and `/debug/pprof/`, and HTTPS with the right credentials got `200`. The
toolkit says that `client_auth_type` values other than `RequireAndVerifyClientCert` are insecure. It
reads the file on every request, so a changed password or certificate applies without a restart. It
also advises that basic auth is "meant for simple use cases, with a few users", and points to client
certificates or a reverse proxy beyond that. Give Prometheus's scrape job the matching
credentials and CA certificate. Other exporters built on the exporter
toolkit take the same `--web.config.file` flag, but check each exporter's own `--help`, because not
every exporter uses the toolkit.

## Alertmanager

Alertmanager serves its UI and API on `:9093`, all interfaces. Its HA gossip listener is on by default,
at `--cluster.listen-address` default `0.0.0.0:9094`, and the README says gossip needs both TCP and UDP.
The security model is direct: "Any user with access to the Alertmanager HTTP endpoint has access to its
data. They can create and resolve alerts. They can create, modify and delete silences." It also warns
that Alertmanager serves `/api/v2` with `Access-Control-Allow-Origin: *`, which "grants API access to
any website visited by a browser capable of reaching the service".

On the v0.34.1 loopback run with no web configuration, each of these succeeded without credentials:
`GET /api/v2/status` returned `200`, `POST /api/v2/silences` created a silence and returned `200`, and
`POST /-/reload` returned `200`. `GET /debug/pprof/` also returned `200`. The status response carried
`Access-Control-Allow-Origin: *`. The management API documents `/-/reload` with no gating flag.

- **HTTP:** use the same `--web.config.file` as above. With it, the loopback runs returned `401` to an
  unauthenticated silence creation and to an unauthenticated or wrong-password status read, and `200` to
  an authenticated status read. Give Prometheus's Alertmanager client the matching credentials and CA, or
  alerts stop arriving. Alertmanager's own docs call its TLS and basic auth experimental.
- **Gossip:** a single instance does not need it, so set `--cluster.listen-address=` (empty) to stop
  Alertmanager listening for peers. On a loopback run with it empty, Alertmanager held no TCP or UDP
  socket on 9094. An HA pair needs the port reachable by its peers only. Its gossip is plaintext unless you pass
  `--cluster.tls-config` (experimental), a file with `tls_server_config` and `tls_client_config`
  sections, described in Alertmanager's HTTPS documentation.
- **Behind a proxy:** the security model's API Security section, which covers every Prometheus
  component, suggests blocking the mutating paths at a reverse proxy to prevent CSRF, and setting CORS
  headers there for the read-only ones. The README warns not to load-balance
  Prometheus-to-Alertmanager traffic. Point Prometheus at every Alertmanager instead.
- **Receiver secrets:** keep passwords, tokens, API keys and webhook URLs out of `alertmanager.yml`.
  The v0.34.1 configuration reference types these fields `<secret>` ("a regular string that is a
  secret, such as a password") or `<tmpl_secret>`. Most have a file-reading twin that the reference
  calls mutually exclusive with the inline value, for example `smtp_auth_password_file`,
  `auth_password_file`, `webhook_url_file`, `api_key_file`, `routing_key_file`, `bot_token_file` and
  `url_file`. In `http_config` the twins are `basic_auth.password_file`,
  `authorization.credentials_file` and `oauth2.client_secret_file`. Put each secret in its own file,
  readable only by the Alertmanager user, and reference it through the `_file` field. For SNS, the
  reference says that when `access_key` and `secret_key` are blank "the environment variables
  `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` are used", and calls `role_arn` "an alternative to
  using AWS API keys". Check each secret field you use for its `_file` form.

## Pushgateway

Pushgateway listens on `:9091`. The security model states the exposure: "Any user with access to the
Pushgateway HTTP endpoint can create, modify and delete the metrics contained within. As the Pushgateway
is usually scraped with `honor_labels` enabled, this means anyone with access to the Pushgateway can
create any time series in Prometheus." That reaches your alerting and dashboards. A forged series can
hide an outage or trigger a false page.

On the v1.11.3 loopback run, an unauthenticated `POST /metrics/job/demo` returned `200` and the series
appeared on `/metrics`. An unauthenticated `DELETE` of the group returned `202`. `/debug/pprof/` is
registered outside every flag check in the source, and it answered `200`. The admin API (which includes
wipe) is off unless you pass `--web.enable-admin-api`, and `PUT /api/v1/admin/wipe` returned `404` by
default. Lifecycle shutdown is off unless you pass `--web.enable-lifecycle`. Leave both flags off.

The same `--web.config.file` protects Pushgateway. The README says the settings "affect all HTTP
endpoints", including `/metrics`, the push API, the admin API and the web UI. With the file in place,
an unauthenticated push returned `401` and an authenticated one returned `200`. Give pushing jobs their
own credentials, and scrape with credentials too.

## Jaeger (v2)

Jaeger v2 run with no `--config` uses its built-in all-in-one configuration, with in-memory storage. In
that configuration, the collector receivers take their host from `${env:JAEGER_LISTEN_HOST:-localhost}`.
That covers OTLP on 4317 and 4318, Jaeger gRPC and Thrift HTTP on 14250 and 14268, Jaeger Thrift over
UDP on 6831 and 6832, Zipkin on 9411, remote sampling on 5778 and 5779, health on 13133, expvar on
27777, zpages on 27778, and self-metrics on 8888 (the loopback run showed each of them, UDP included,
on 127.0.0.1). The docs explain that `JAEGER_LISTEN_HOST` is "useful when running Jaeger in a container
and it needs to be `0.0.0.0`", and the project's v2.21.0 Dockerfile sets `ENV JAEGER_LISTEN_HOST=0.0.0.0`,
so in the official image every one of these listens on every interface and a published port reaches it.

The query service is the exception. The all-in-one file does not set `jaeger_query` endpoints, and the
code default is `":" + port`. That makes the UI and query API `:16686` and query gRPC `:16685`, both on
every interface, whether or not `JAEGER_LISTEN_HOST` is set. The documentation's own example sets them to
`0.0.0.0:16686` and `0.0.0.0:16685`. The v2.21.0 all-in-one also enables MCP (`ai: mcp: {}`), which the
source says serves "Jaeger telemetry MCP server at <basePath>/api/ai/mcp/ on the query port". An exposed
query port therefore gives an AI client the same unauthenticated trace access.

On a v2.21.0 loopback run, every query surface answered without credentials: `GET /api/v3/services`
returned `200`, the UI at `/` returned `200`, and an MCP `initialize` POST to `/api/ai/mcp/` returned
`200`. The v1 `/api/services` returned `404`; the v2.21.0 release notes list "remove v1 http endpoints the ui
no longer calls". Probe the
v3 path, or a 404 will read as a pass. Traces carry URLs, SQL, headers and whatever else the
instrumentation recorded.

Bind the query endpoints explicitly and add an authenticator. Jaeger's security page lists TLS and mTLS
for query clients and points to proxies for user login. The v2.21.0 build includes the OpenTelemetry
`basicauth` extension, and the query `http` block is an OpenTelemetry HTTP server configuration, so it
takes an `auth.authenticator`:

```yaml
extensions:
  basicauth/server:
    htpasswd:
      file: /etc/jaeger/htpasswd   # htpasswd-format entries; bcrypt ones worked on the loopback run
  jaeger_query:
    http:
      endpoint: 10.0.0.5:16686     # a private address, not the ":16686" default
      tls:
        cert_file: /etc/jaeger/tls/server.crt
        key_file: /etc/jaeger/tls/server.key
      auth:
        authenticator: basicauth/server
    grpc:
      endpoint: 127.0.0.1:16685
    storage:
      traces: some_storage
service:
  extensions: [basicauth/server, jaeger_storage, jaeger_query]  # keep your other extensions
```

On the loopback run with `basicauth/server` on the query `http` server, `/api/v3/services`, the UI and
the MCP endpoint each returned `401` without credentials and `401` with a wrong password. Each returned
`200` with the right credentials. With the `tls` block added (the OpenTelemetry `cert_file` and
`key_file` settings), HTTPS without credentials got `401`, HTTPS with them `200`, and plain HTTP `400`;
leave `tls` out and the password crosses the network in cleartext. That wiring is inferred from the OpenTelemetry types. Jaeger's
documentation does not describe it, so re-test it after an upgrade. Keep the gRPC query port on
loopback unless a client needs it: its server configuration also has an `auth` setting, which was
not demonstrated here. Remove `mcp` from `ai` if nothing uses it. For per-user login, front the UI with an
authenticating proxy per [fronting-auth.md](fronting-auth.md).

The collector receivers need the same care. In the official image, `JAEGER_LISTEN_HOST=0.0.0.0` puts
every receiver listed above on every interface, with neither TLS nor authentication. In the v2.21.0
all-in-one config that variable sets the host of 13 listeners: the receivers on 4317, 4318, 14250,
14268, 9411 and UDP 6831 and 6832, remote sampling on 5778 and 5779, health on 13133, expvar on
27777, zpages on 27778 and metrics on 8888. The query ports 16686 and 16685 have no endpoint in that
config, so the variable does not move them; restrict them as the section above says. The same config
also lists a `grpc` entry with no endpoint under the `healthcheckv2` extension; whether and where it
listens is not established by the pages this guide cites, and this guide's checks do not cover it.
Outside a container, leave `JAEGER_LISTEN_HOST` unset, so the all-in-one's `localhost` fallback applies
to all 13, or set it to a private address. In a container, publish only the ports you need, each on a
private host address, per [docker.md](docker.md); every port you publish is reachable wherever that
host address is. To bind listeners one at a time, run with your own `--config` and give each one an
explicit `endpoint`. Or override a value with `--set`, which the configuration page offers as "handy
when running the all-in-one role that relies on a built-in config". Its example is
`--set=receivers.otlp.protocols.grpc.endpoint=0.0.0.0:4317`; use a private address instead of
`0.0.0.0`. Each `--set` moves only the value it names. In the official image, each of those 13
listeners that you do not override stays on `0.0.0.0`, so override all 13, or set
`JAEGER_LISTEN_HOST` itself to a private address.

Remove what you do not use. The all-in-one pipeline is `receivers: [otlp, jaeger, zipkin]`. The OTLP
receiver README says "A protocol can be disabled by simply not specifying it in the list of
protocols", and the Jaeger receiver README says "A protocol must be named under the `protocols` object
for the jaeger receiver to start". For the UDP protocols, `thrift_binary` (6832) and `thrift_compact`
(6831), that README lists only queue, packet-size, worker and socket-buffer options. Drop them unless
a legacy client needs them, and then keep them on a private address.

A receiver that must accept spans from other hosts needs TLS and an authenticator. The OTLP receiver
README lists the gRPC, HTTP, TLS and auth helper settings, and both the HTTP and gRPC server
configurations include `tls` and `auth`. The `basicauth` README's own example puts
`authenticator: basicauth/server` on the OTLP HTTP receiver. In a `tls` block, `client_ca_file` sets
`RequireAndVerifyClientCert`, per configtls. Jaeger's security page lists TLS with mTLS for HTTP and
gRPC from SDKs to the collector. The Jaeger receiver README names only the gRPC and TLS helpers for
its protocols, and this guide gives no TLS or authentication configuration for the Jaeger receiver's
`grpc` (14250) or `thrift_http` (14268), or for Zipkin (9411). Remove those receivers, or keep their
ports on a private address that only trusted senders can reach.

```yaml
extensions:
  basicauth/server:
    htpasswd:
      file: /etc/jaeger/htpasswd
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 10.0.0.5:4317      # a private address
        tls:
          cert_file: /etc/jaeger/tls/server.crt
          key_file: /etc/jaeger/tls/server.key
          # client_ca_file: /etc/jaeger/tls/clients-ca.crt   # requires verified client certificates
        auth:
          authenticator: basicauth/server
      http:
        endpoint: 10.0.0.5:4318
        tls:
          cert_file: /etc/jaeger/tls/server.crt
          key_file: /etc/jaeger/tls/server.key
        auth:
          authenticator: basicauth/server
service:
  extensions: [basicauth/server, jaeger_storage, jaeger_query]  # keep your other extensions
  pipelines:
    traces:
      receivers: [otlp]              # jaeger and zipkin removed
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

None of this receiver configuration was run for this guide. The TLS and authenticator wiring follows
the pinned OpenTelemetry documentation, not a Jaeger test, and the Zipkin receiver's options were not
checked. The Verify section checks the receivers' private bind only, not their TLS or authenticator
settings. Each SDK or collector that sends spans then needs matching credentials or a client
certificate, as described for the OpenTelemetry Collector in
[llm-observability.md](llm-observability.md).

## Grafana Loki

Loki's documentation leaves no doubt: "Grafana Loki does not come with any included authentication
layer. You must run an authenticating reverse proxy in front of your services." At Loki v3.7.11 with
dskit `08fe193cb6257a1de5baac14c97dce779c698dab`, `server.http-listen-address` and
`server.grpc-listen-address` default to empty. `server.http-listen-port` defaults to 3100 in Loki,
overriding dskit's 80; `server.grpc-listen-port` keeps dskit's 9095. Both listen networks default to
`tcp`. dskit passes the address and port through `net.JoinHostPort` to `net.Listen`: an empty
address becomes `:3100` or `:9095`, a wildcard listener. IPv4 and IPv6 coverage depends on the
host's Go/OS networking support; do not assume IPv6 is excluded. These are source-derived defaults,
not observed sockets. The shipped `cmd/loki/loki-local-config.yaml` instead sets gRPC 9096 and
`auth_enabled: false`; `production/docker/config/loki.yaml` explicitly sets both addresses to
`0.0.0.0`, ports 3100/9095 and `auth_enabled: true`. Read your effective configuration.

With memberlist as the ring store, Loki v3.7.11 uses dskit
`08fe193cb6257a1de5baac14c97dce779c698dab`: its TCP-only gossip transport defaults to
`memberlist.bind-port` 7946 and `memberlist.bind-addr` 0.0.0.0 (a wildcard bind). An omitted or
empty bind-address list selects 0.0.0.0; an empty string inside the list is invalid. TLS defaults
to off, and gossip has no peer authentication without it. `memberlist.cluster-label` adds a label
to outgoing messages and rejects mismatched incoming labels unless
`memberlist.cluster-label-verification-disabled` is true. Treat that label as protection against
accidental cluster mixing, not as a credential: a peer can send the same label. This dskit wiring
exposes no HashiCorp memberlist `SecretKey` or keyring setting. Without TLS, a reachable peer speaking
the protocol and matching any configured label can join the gossip cluster and submit KV updates, including ring
tokens and instance states, subject to the codec and merge rules. Disrupted ingestion or queries are
a consequence inferred from that state-sharing path, not demonstrated here.

`memberlist.tls-enabled` enables TLS, but at this pin it does **not** require or verify incoming
client certificates. The transport reuses dskit's `ClientConfig`: `memberlist.tls-cert-path` and
`memberlist.tls-key-path` supply its certificate and key, while `memberlist.tls-ca-path` populates
`RootCAs` for outgoing server verification, not `ClientCAs`. `ClientAuth` stays at Go's default
`NoClientCert`; no memberlist setting here selects `RequireAndVerifyClientCert`. Keep
`memberlist.tls-insecure-skip-verify` false (the default); `memberlist.tls-server-name` can set the
expected server certificate name. TLS with these settings is not mutual peer authentication. Bind
`memberlist.bind-addr` (YAML `memberlist.bind_addr`, a list) to the private cluster network and restrict
access to trusted cluster peers with network controls, even with TLS enabled. If incoming client
certificate verification is required, enforce it through a separate authenticated transport boundary.
`memberlist.advertise-addr` and `memberlist.advertise-port` select the IP and port announced to peers,
for example through NAT; they do not restrict the listener. Without an explicit advertise address,
the transport derives an address from the first bind (a private IP for 0.0.0.0) and advertises its
actual bound port. Set an explicit reachable cluster IP when that automatic choice is unsuitable.

`auth_enabled: true`, the default, selects multi-tenancy, not authentication. Tenant-scoped
HTTP handlers require `X-Scope-OrgID`, but the header does not prove the caller owns that tenant.
dskit's tenant validation checks syntax and length, not identity or permission. With
`auth_enabled: false`, Loki uses tenant `fake`. A missing-header rejection is not a login gate.
dskit's default gRPC interceptor chain has no credential authentication; Loki adds its auth setup,
with explicit tenant-check exemptions for health, frontend worker, scheduler and other internal RPCs.
The complete interceptor behaviour has not been re-traced here. Do not expose gRPC on the
strength of `auth_enabled`.

A reachable client without credentials can submit logs through `POST /loki/api/v1/push` and query
through `/loki/api/v1/query` or `/loki/api/v1/query_range`, subject to tenant headers and ingestion
or query policies. `GET /config` exposes configuration; `/metrics` and `/debug/pprof/` are
registered by default, though dskit answers `/debug/pprof/cmdline` with 404. These routes have no tenant-auth wrapper. When the ingester runs,
`GET` or `POST /flush` and `GET` or `POST /ingester/shutdown` call maintenance handlers without
that wrapper; `/ingester/prepare_shutdown` also accepts `POST`, `GET` and `DELETE`.
The compactor's worker mode returns before the deletion routes are registered. The compactor
outside its worker mode, with no TSDB or boltdb-shipper index in the schema, logs that it is not
starting and registers nothing, with no error. The `retention_enabled: true` setting also requires
`compactor.delete-request-store`, or startup fails. When the compactor runs outside its worker mode,
with a TSDB or boltdb-shipper index in the schema and `retention_enabled: true`, `/loki/api/v1/delete`
accepts `PUT`/`POST` to request deletion, `GET` to list requests and `DELETE` to cancel one.
Those routes wrap HTTP tenant middleware and deletion `TenantMiddleware`. The latter rejects a
missing/invalid tenant or policy error with HTTP 400, and a tenant for which `validDeletionLimit`
returns false with HTTP 403. A caller reaching the route with a tenant context that passes this
check may use the handlers; tenant headers alone do not authenticate the caller. Limits name
`disabled`, `filter-only` and `filter-and-delete`, default to `filter-and-delete`, and expose
per-tenant overrides. The flag help says the API is available for `filter-only` and
`filter-and-delete` when retention is on. In v3.7.11, `validDeletionLimit` reads
the tenant's `DeletionMode`, passes it to `deletionmode.ParseMode`, and returns
`DeleteEnabled()`: true for `filter-only` and `filter-and-delete`, false for `disabled`.
Parsing accepts only those exact strings; any other value returns an error. Thus, after
tenant validation, the same middleware allows create, list and cancel for either enabled
mode, returns HTTP 403 for `disabled`, and HTTP 400 for an unrecognized mode.
This is source reasoning about admission to the handlers, not observed responses or proof
of eventual deletion. A permitted
`PUT`/`POST` validates the query and time range, returns HTTP 400 for bad inputs or 500 for store
failure, and returns HTTP 204 with `X-Delete-Request-ID` after the request is stored. `GET` lists
that tenant's requests as JSON, with 500 on store failure. When both `start` and `end`
are supplied, an invalid value writes HTTP 400 without stopping the handler. `DELETE` looks
up a request under the tenant ID: an ID the store does not find returns 404; processed
requests return 400; partially completed or overdue
requests return 400 unless `force=true`; store failure returns 500; removal returns 204. A stored
request does not establish eventual deletion. From source reading of the compactor at v3.7.11, without a
Loki run (REASONED), its delete-requests manager selects the requests its store returns as unprocessed
only after `delete_request_cancel_period` plus one minute has passed since each was created, and only
for tenants whose mode is then `filter-and-delete`, so it never selects a `filter-only` tenant's
request for removal. The manager tries to mark a request whose whole interval is older than the
tenant's longest retention period as processed without filtering, and loads at most the configured
delete batch size at a time. Each attempt to mark a request processed calls the delete-request
store's `MarkShardAsProcessed`; on a store error, the manager logs the error and returns nothing
to the caller, which carries on. The compactor passes the manager, behind its retention expiration
checker, to the retention
marker. When a mark phase starts, the manager loads that batch (in the main horizontal-scaling mode,
only requests without a line filter), and when the phase finishes it tries to mark each loaded
request processed, which it does not do when the phase fails or times out; the code that runs those
phases and the marker's code were not read. In the main horizontal-scaling mode, requests with a
line filter instead go into a deletion manifest that the manager builds every five minutes. Given a
job built from that manifest, the deletion job runner examines each chunk the job lists. The runner
skips a listed chunk that storage reports as not found, leaves a found chunk unchanged when no
request's filter matches any of its lines, and otherwise rewrites the found chunk without the matched
lines; the job queue's dispatch of those jobs and the worker's registration of that runner were not
read. After passing the collected storage updates to the tables
manager, whose code was not read, the job builder tries to mark the manifest's requests processed
through a callback that returns nothing, then goes on to delete the manifest's files whatever the
marks' outcome, and a failed job cancels the manifest's processing. Marking a request processed
does not establish that its chunks are gone: the retention
sweeper that deletes marked chunks was not read. The gRPC listener registers ingester push/query services in single-binary mode
and an HTTP-over-gRPC bridge to the HTTP router. HTTP-only TLS or a proxy in front of 3100 therefore
does not protect all paths to these services. These exposure consequences are REASONED, not live
attack results.

There are two fixes, and you can use both:

- **mTLS on the servers.** dskit's `server.http_tls_config` and `server.grpc_tls_config` each
  accept `cert_file`, `key_file`, `client_ca_file` and `client_auth_type`; YAML also accepts
  inline `cert`, `key` and `client_ca`. At v3.7.11, dskit also accepts a server-level
  `tls_curve_preferences` key, outside those two TLS blocks (`-server.tls-curve-preferences`; for the internal server,
  `-internal-server.http-tls-curve-preferences`). All default to empty, so both listeners serve
  plaintext by default. TLS is constructed only when both a certificate and a key are supplied. A CA file
  alone does not enable TLS or require a client certificate. Unlike memberlist's transport above,
  both server configs pass client-auth policy and client CAs to the TLS builder. Set
  `client_auth_type: RequireAndVerifyClientCert` and the trusted client CA to require verified
  client certificates. The example enables HTTP mTLS and recommends loopback gRPC for one process
  with no remote gRPC clients; check ingestion and queries with your effective configuration:

  ```yaml
  # Overlay on a working single-binary config (keep your storage and schema_config).
  common:
    instance_addr: 127.0.0.1   # advertised address must be reachable on the gRPC bind
    replication_factor: 1      # one instance; the default is 3
    ring:
      kvstore:
        store: inmemory        # single binary: no memberlist gossip listener
  server:
    http_listen_address: 10.0.0.6
    grpc_listen_address: 127.0.0.1   # single-process recommendation; verify internal clients
    http_tls_config:
      cert_file: /etc/loki/tls/server.crt
      key_file: /etc/loki/tls/server.key
      client_auth_type: RequireAndVerifyClientCert
      client_ca_file: /etc/loki/tls/clients-ca.crt
  ```

  `common.instance_addr` supplies common ring and frontend addresses; explicit component settings
  can override it. `modules.go` sets the ingester lifecycler's listen port to the server gRPC listen
  port, which Loki replaces with the bound port when it is configured as 0 (the ingester
  module depends on `Server`, and dskit's module manager initializes a module's dependencies
  before the module itself). The lifecycler takes its advertised port from
  `GetInstancePort(cfg.Port, cfg.ListenPort)`, which returns a positive configured `Port`
  (default 0; a configured common ring copies its `instance_port` into it) and otherwise that
  listen port. The advertised address is the configured `Addr`, or else one that
  `netutil.GetFirstAddressOf` selects from the configured interfaces, joined with that port.
  The lifecycler registers this address in the ring, and distributor and querier construction
  receive the ring and ingester client settings.
  Distributors select ingester ring entries for writes; queriers select ring entries for reads.
  Both obtain clients by each entry's advertised address, and the ingester client calls `grpc.Dial`
  with dskit gRPC client options. `modules.go` builds the server gRPC listen address and port,
  target flags, scheduler ring and worker configuration into the worker service configuration and
  passes it to `querier.InitWorkerService`. In v3.7.11 `worker_service.go`, standalone means
  the frontend, scheduler, read and all target flags are all false. In that case, a nil
  scheduler ring and empty frontend and scheduler addresses return no worker service;
  otherwise the worker configuration and ring are passed to `NewQuerierWorker`.
  Outside that standalone case, if the ring is nil and both addresses are empty, the initializer
  sets `FrontendAddress` to the server gRPC port with the nonempty gRPC listen address,
  or `127.0.0.1` when that listen address is empty, then passes the configuration and ring
  to `NewQuerierWorker`. This automatic branch warns that unresponsive queries may need
  explicit worker configuration.
  The querier worker selects the scheduler ring first, then an explicit scheduler address,
  then a frontend address, which may be explicit or automatically set above.
  It constructs ring/DNS watchers. Each DNS lookup period, the ring watcher requests the scheduler
  ring's `Write` replication set for key 0 and, only when that set is non-empty, reports addresses
  added to or removed from its previous list. The DNS watcher hands the lookup period to dskit's
  resolver as its polling frequency and resolves the address with no SRV service name: an IP
  address is reported once, and a host name is re-resolved by host lookup each period, with
  dskit's default port 443 when the address names no port.
  `AddressAdded` passes a target to `connect`, whose
  `grpc.DialContext` uses `QuerySchedulerGRPCClientConfig` for scheduler connections or
  `NewQueryFrontendGRPCClientConfig` for frontend connections.
  `AddressAdded` then passes that connection to a processor manager, which runs processor
  goroutines on it (`processQueriesOnSingleStream`); the worker divides its maximum concurrency
  among managers, at least one each. `AddressRemoved` stops a manager, which notifies the remote
  end of shutdown and closes the connection.
  A direct frontend processor opens `Process` on the supplied connection; a scheduler
  processor opens `QuerierLoop` on it. Scheduler requests carry `FrontendAddress` into
  the result path, which asks the frontend pool for that address and calls `QueryResult`;
  the pool's client factory calls `grpc.Dial` with `NewQueryFrontendGRPCClientConfig`.
  These are source call sites; this guide does not infer successful connections from them.
  The scheduler processor's frontend pool has no service discovery and health-checks its clients
  every 5 seconds with a 1-second timeout. dskit client pools cache one client per address and
  create it through the pool factory on first use. A pool with health checks enabled removes a
  client whose health check keeps failing past the grace period. Health checks are always enabled
  for the frontend pool and, through `health_check_ingesters` (default true), for the ingester
  pools; Loki sets no grace period in these pools, so the first failed check removes the client.
  The distributor and querier ingester pools also remove clients whose addresses are no longer
  among the healthy ring entries.
  Lifecyclers write their instance entry, including the advertised address, into the ring key by
  KV compare-and-swap at ring initialization and on each heartbeat. The KV backend is `consul`,
  `etcd`, a process-wide `inmemory` store, `memberlist` or `multi` (plus a test-only `mock`). Ring
  clients read and then watch the same key and build replication sets from its entries:
  distributors take a `WriteNoExtend` set per stream, and queriers, outside partition-ingester
  queries, take the healthy `Read` set and call `ring.DoUntilQuorum`. The `ring.DoUntilQuorum`
  function runs the per-ingester call in parallel until its quorum condition is met or too many
  calls fail; each call takes a pooled client by the entry's address.
  Push HTTP handlers call `PushWithResolver`; outside the `all`, `write` and `ingester` targets
  the distributor also registers the gRPC `Pusher` service. Kafka writes are off by default
  and ingester writes are on. With Kafka writes on, the distributor requires a partition ring,
  creates a Kafka writer client and produces each stream's records to an active partition.
  Queriers send the ingester interval of a log selection to the ingester querier when
  `query_store_only` is unset and the selection ends within the ingester lookback, which is
  `query_ingesters_within` (0 sends every selection) unless the ingester's
  `query_store_max_look_back_period` is nonzero when the querier module initializes and
  replaces it. Without the `all` target, a configured 0 stays 0 and `query_ingesters_within`
  applies. When the target list includes `all` but none of `querier`, `ruler`, `read`,
  `index-gateway` or `backend`, and the active or next schema period uses a boltdb-shipper or
  TSDB index, the store module, which the querier module depends on and the module manager
  initializes first, turns a configured 0 into a computed minimum that then replaces
  `query_ingesters_within`. That minimum is the ingester's maximum chunk age plus
  21 minutes, the index cache validity and three resync intervals of that index's shipper.
  The setting's flag help limits it to boltdb-shipper or TSDB indexes with the `filesystem`
  object store, and the same `all`-target store setup rejects a nonzero value with any other
  object store. With the `filesystem` object store, that setup also rejects a positive value
  below the computed minimum and keeps `-1` and any other negative value unchanged. The flag
  help documents `-1` as infinite, which sends every selection to ingesters and none directly to
  the store; the querier treats only exactly `-1` that way, querying ingesters for the whole
  selection and skipping its store query. A positive value, once the querier module copies it,
  limits the querier's own store query to the part of a selection before now minus that value,
  and a selection starting after that point goes to ingesters only. For any other negative
  value, now minus that value lies in the future, and the querier sets the end of any store
  request it makes to that point without clamping it to the selection's end, whereas the ingester
  leaves the start of its own store request unchanged for `-1` and every other negative value.
  From this source reading, without a Loki run, when that future point is after the selection's
  end, the querier's interval code also starts the ingester interval there and ends it at the
  selection's end without checking their order. The same source reading, without a Loki run,
  shows that in that case, unless `query_store_only` is set, the querier sends that inverted
  interval to the ingester querier for log and sample selections that pass the querier's request
  validation and reach interval construction. Under those `all`-target
  conditions, the ingester itself also queries the store for the log and sample selections it
  serves: the ingester module depends on the store module, so the module manager initializes the
  store first and the ingester receives the adjusted configuration. The ingester moves the start
  of each store request up to now minus a positive lookback, leaves it unchanged for `-1` and
  other negative values, and skips the store query when that adjusted start is after the
  selection's end. From the same source reading, the ingester querier passes the inverted
  interval to the gRPC `Query` or `QuerySample` call of each ingester it queries, which the
  ingester module registers the ingester, or a wrapper that Go code embedding Loki may set (the
  field has no YAML key), to serve. Without a configured wrapper, the ingester itself serves
  those calls: since it never moves a store request's start earlier, it makes no store query for
  that interval whatever its own lookback, and its in-memory query looks up streams in its index
  at the interval's start and skips each chunk unless the chunk's bounds start no later than the
  selection's end and end no earlier than that future point. From the same source reading, in that
  case the ingester adds every stream to each index it builds (a bit-prefix index for TSDB schema
  periods, an inverted index for others), and the lookup uses the interval's start only to pick the
  index of the schema period containing it, for a future start the latest period starting at or
  before it. The same source reading shows that, in that case, the lookup matches label matchers
  and shard without reading time, so the inverted interval causes no lookup error. In the same
  reading, no stream, chunk or head-block iterator swaps or
  clamps the interval: a chunk, block or head block is read only if it starts no later than the
  selection's end and ends no earlier than that future point, and the ordered head block's log
  iterator drops every entry before the start or at or after the end. By that reading, the chunk's
  time-range filters, used for block entries in both directions, the head block in forward log
  queries and all sample queries, skip entries before the start but accept an entry timestamped
  exactly at the start before testing the end, so, in this guide's assessment, they pass only
  entries dated exactly at that future point. From the same source reading, the distributor
  validates each pushed entry against a context built from `time.Now()`: a timestamp strictly
  newer than now plus the tenant's `creation_grace_period` (default 10m) is rejected as too far
  in the future, so one exactly at that bound passes. The `reject_old_samples` setting (default
  true), in the same validation and source reading, rejects entries older than now minus
  `reject_old_samples_max_age` (default 7d). The distributor, from the same source reading, after
  validation and with `increment_duplicate_timestamp` on (default false), sets each
  different-line duplicate after the first to the previous stored entry's timestamp plus one
  nanosecond, so a push of n such entries at the bound can store the last one n-1 nanoseconds
  past it. The ingester's own push chain, from its gRPC push through stream validation and
  append, compares entry timestamps with stream state and the schema configuration that stream
  creation reads, never the clock. That push chain skips duplicates of the stream's last line,
  applies rate limits, drops entries below the stream's highest timestamp minus half
  `max_chunk_age` (default 2h) when unordered writes (default true) are on, and in the ordered
  path rejects an entry older than the head block's newest or, when the head block is empty with
  earlier cut blocks, than the previous block's maximum. This push chain, in source, therefore
  imposes no clock-relative upper bound on a stored entry's timestamp. In this guide's
  assessment, when the lookback's magnitude is at most the tenant's creation grace
  period, the inverted interval's start lies at or before the latest timestamp the distributor
  accepts at the query's moment, so an ingester can hold an entry dated exactly at that start.
  The comparison assumes the querier and distributor read one reference clock and the tenant's
  grace period is unchanged, since an entry keeping its submitted timestamp must pass
  validation while now plus that grace period still reaches the start. For a larger magnitude,
  a direct ingester gRPC push is one route this reading establishes. The Kafka partition-ingester
  consumer decodes each record of its partition and calls the ingester's own `Push` directly, not
  through gRPC, with the record key as tenant. The distributor writes its Kafka records only after
  the same validation and duplicate-timestamp handling as its ingester writes, so in this guide's
  assessment the distributor's records add no route of their own, and the distributor's
  duplicate-timestamp shifts are not ruled out. Ingesters read the topic that `kafka_config.topic`
  names (flag `kafka.topic`, empty by default and required when the ingester's Kafka ingestion is
  enabled). In this guide's assessment from a source reading of the repository at commit 09e6ce2,
  whose search for Go Kafka producers was not repeated at v3.7.11, the other Go Kafka producers
  at that commit add no route either. The data-object tee, built only with Kafka writes on, encodes the same
  validated streams with its own topic, set by flag `distributor.dataobj-tee.topic` (empty by
  default and required when the tee is enabled), and produces them through the distributor's Kafka
  client. No validation found in this reading compares the tee's topic with the ingesters' topic,
  so with the two set equal an ingester's partition reader can receive the tee's records, as
  copies of streams the distributor has already validated. The data-object consumer's metastore
  producer writes to the fixed topic `loki.metastore-events`, the ingest-limits producer to the
  topic its flag `ingest-limits.topic` names and, at commit 09e6ce2, the stream generator tool in `tools` to the topic its own
  `kafka.topic` flag names, and the ingesters' topic can be set to any of them. Those three
  producers write metastore object-written events, stream-metadata records and stream metadata. In
  this guide's assessment, decoding any of those records as a log stream fails, because each
  record carries a field whose wire type the stream decoder rejects or, for stream metadata whose
  hash and size are both zero, is empty, which the decoder also rejects; the Kafka consumer logs
  the failure and pushes nothing for that record. For metastore and ingest-limits records, that
  outcome assumes that the timestamp and label decoders that `Entry.Unmarshal` calls return an
  error rather than panic; those decoders were not read. In this guide's assessment, a panic there
  would push nothing either, so metastore and ingest-limits records add no route either way.
  Programs that import Loki were not traced by this reading.
  No Loki run has observed an ingester holding or returning such an entry. By that reading too,
  backward log queries do not time-filter the head block, and the
  unordered head block queries its vendored go-datastructures v1.1.8 range tree from the interval's
  start to one nanosecond before its end, both inclusive; for the inverted interval that query
  returns no entry, so the head block yields nothing. From the same source reading, when the
  ingester's `Query` or `QuerySample` code gets an iterator that yields nothing without an error
  and the request context is not yet done, it sends one batch with no streams or series, carrying
  its query statistics and warnings, and returns no error unless that send returns an error other
  than the exact value `context.Canceled`. If the context is already done before the send, that
  code skips it with no error; it never aborts a send in progress. In Loki's vendored grpc-go
  `stream.go`, the server stream's `SendMsg` makes no context check of its own: it returns an error
  from `prepareMsg`'s encoding or compression as is, a `ResourceExhausted` status for a message over
  the send limit and any error from the transport stream's `Write` passed through `toRPCErr`, and
  writes a status for any error other than `io.EOF`. From source reading of the generated code, the
  `Send` methods of the `Query` and `QuerySample` server streams return `ServerStream.SendMsg`'s
  result unchanged, and grpc-go builds the server stream and passes it to the handler through the
  configured stream interceptors, after an optional server `streamWrapper` that grpc-go v1.85.0 adds. In dskit, the logging and instrumentation stream interceptors pass
  that stream and the handler's error through unchanged, and the user-header interceptor's wrapper
  replaces only the stream's `Context`. The in-flight limiter stream interceptor that dskit adds
  only when code sets `GrpcMethodLimiter`, a field with no YAML key, also passes that stream and the
  handler's error through unchanged, after a limiter check that can end the call before the handler
  runs. Loki also installs a recovery stream interceptor on every target, query-tags, HTTP-header
  and ingestion-policy ones on the `ingester`, `write` and `all` targets and a query-limits one when
  per-request limits are enabled, and it passes the server configuration to
  `fakeauth.SetupAuthMiddleware`. That function appends one stream interceptor: a fake-tenant one
  with authentication off, or, with authentication on, one that calls dskit's user-header
  interceptor except for listed methods. From source reading, the query-tags, HTTP-header,
  ingestion-policy, query-limits and fake-tenant interceptors, and the OpenTracing interceptor that
  dskit adds when a global tracer is registered, each pass the handler either the stream itself or
  a wrapper that replaces only its `Context`, and return the handler's error unchanged. In the
  vendored opentracing-contrib go-grpc package, `OpenTracingStreamServerInterceptor` passes the
  original stream when an `IncludingSpans` function rejects the call and otherwise a wrapper that
  embeds the stream and overrides only `Context`, so under none of its options does it wrap
  `SendMsg`; dskit passes it no option. The
  query-limits interceptor can also end the call before the handler runs when its metadata does
  not parse. The recovery interceptor is built by the vendored go-grpc-middleware recovery package.
  From source reading at v3.7.11, that package's `StreamServerInterceptor` passes the handler the
  original stream and returns the handler's error, replacing it only after a panic, with the result
  of Loki's `onPanic`; it wraps neither the stream nor `SendMsg`.
  A search of every Go file in the v3.7.11 tree's `pkg`, `cmd`, `clients` and `vendor` directories
  finds no appender to dskit's
  `GRPCStreamMiddleware` beyond `loki.go`, `modules.go` and `fakeauth.SetupAuthMiddleware`, so the
  stream interceptors named here are all that Loki code in those directories adds. The same search finds nothing that
  sets dskit's `GRPCOptions`, a field with no YAML key whose server options dskit appends to its
  own, and no call of grpc-go's `AddGlobalServerOptions` hook, whose options `NewServer` applies
  first, so neither adds a stream interceptor or stats handler in those v3.7.11 directories.
  grpc-go v1.85.0 runs a server's `streamWrapper`, when set, on each stream before the
  interceptors; only `xdsFilterWrapperOption`, which grpc-go's xDS server applies, sets it, and the
  same search finds no call of that xDS server's constructor, so Loki's servers run without one.
  Programs that import Loki were not traced by this reading. The transport stream's
  `Write`, which `SendMsg` calls, only returns the
  result of its transport's `write`, and grpc-go's HTTP/2 server transport sets itself as that
  transport for each stream it creates. In that transport, `write`, and the header write it makes
  first, check the stream's state, not its context: for a stream already marked done, they return
  `ErrConnClosing` if the transport's `done` channel is closed and otherwise `ContextErr` of the
  context's error, and `write` returns the same after a failed wait for write quota. `Close` marks
  the transport closing before it closes that channel, so such a write in between takes the
  `ContextErr` path. `ContextErr` gives a `Canceled`
  or `DeadlineExceeded` status for those two context errors and an `Internal` status for any other
  value, including none, but at v3.7.11 `streamContextErr` passes `context.Canceled` instead when
  the context has no error yet. A client reset or the server's deadline timer marks the stream done
  and then cancels the stream's context, while a transport close cancels it without marking it done;
  `toRPCErr` turns `ErrConnClosing`, a connection error, into an `Unavailable` status and returns
  status errors unchanged. In this guide's reading of `http2_server.go` at v3.7.11, only
  `finishStream` and `closeStream` mark a stream done, and each marks it done before it cancels the
  context, so a write can find a done stream whose context is not yet cancelled; `streamContextErr`
  then reports `Canceled`. Those paths cancel the context the transport creates
  for the stream, but `streamContextErr` reads the stream's current context, which grpc-go's
  `handleStream` replaces through `SetContext` with a context built from the original and passed
  through the configured stats handlers' `TagRPC`. The dskit server always configures otelgrpc's
  server handler, and adds its in-flight limiter when `GrpcMethodLimiter` is set and its own stats
  handler when stats tracking is enabled. From source reading, the limiter's `TagRPC` returns its input,
  dskit's stats handler's returns a `context.WithValue` child of its input, and otelgrpc's returns a
  `context.WithValue` child of the context that its propagator extraction and tracer start return.
  From source reading at v3.7.11, grpc-go's `NewCombinedHandler` returns nil for no handler, a lone
  handler as is and otherwise one that chains each handler's `TagRPC` in order, each taking the
  previous one's result; dskit always passes otelgrpc's handler, so Loki's servers have at least
  one, and the search above finds no handler added through `GRPCOptions` or global server options.
  Before `TagRPC`, the transport wraps the context it creates for the stream in a
  `context.WithValue` child through `metadata.NewIncomingContext` when the request carries
  metadata, then replaces it with what any tap handle returns, and `handleStream` adds a
  `context.WithValue` child through `contextWithServer`. The dskit server builds that tap handle
  with `grpcutil.ComposeTapHandles` from its `GRPCTapHandles` field, which has no YAML key, and,
  when `GrpcMethodLimiter` is set, the in-flight limiter's tap handle. `ComposeTapHandles` returns
  a lone handle as is and otherwise calls each in order on the previous one's context. A search of
  every Go file in the v3.7.11 tree's `pkg`, `cmd`, `clients` and `vendor` directories finds
  `GRPCTapHandles` only in that field's declaration and dskit's append, so nothing there sets it; programs that import Loki were not traced
  by this reading.
  The otelgrpc server handler, which dskit builds with no option, takes OpenTelemetry's global
  propagator and tracer provider by default. From source reading of `cmd/loki/main.go`, Loki's
  `main` calls dskit's `NewOTelOrJaegerFromEnv`, with no option, when `tracing.enabled`, true by
  default, is set. That function takes its Jaeger path when `JAEGER_AGENT_HOST`, `JAEGER_ENDPOINT`
  or `JAEGER_SAMPLER_MANAGER_HOST_PORT` is non-empty, else its OpenTelemetry path when
  `OTEL_TRACES_EXPORTER`, `OTEL_EXPORTER_OTLP_ENDPOINT` or `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` is
  non-empty, and otherwise installs no tracer provider or propagator. Unless its setup fails
  first, each path sets the global tracer provider to `otelpyroscope`'s provider wrapping an SDK
  provider, since `main` does not disable pyroscope. It sets the global propagator to a
  composite of TraceContext, Baggage, contrib Jaeger and dskit Jaeger debugging when
  `OTEL_PROPAGATORS` is empty, otherwise of those its `tracecontext`, `baggage` and `jaeger`
  entries name, or of none if it lists `none`. At v3.7.11 the OpenTelemetry path also picks its
  sampler from `OTEL_TRACES_SAMPLER` and `OTEL_TRACES_SAMPLER_ARG`. A Jaeger remote sampler
  that `OTEL_TRACES_SAMPLER` names (`jaeger_remote` or `parentbased_jaeger_remote`) takes
  precedence; otherwise the path uses parent-based always-sample when the variable is empty or
  unrecognized. For such a remote sampler, a missing or malformed `OTEL_TRACES_SAMPLER_ARG` makes
  `NewOTelFromEnv` return an error.
  By the same source reading, the `Extract` methods of OpenTelemetry's global, composite,
  TraceContext and Baggage propagators, the contrib Jaeger propagator and dskit's Jaeger debugging
  propagator return their input or a context built from it only by `context.WithValue`. So do the
  `Start` methods of the SDK, global and noop tracers, except where the global tracer returns its
  delegate's result, where the SDK tracer returns the context of `runtime/trace.NewTask`, which it
  calls when `runtime/trace.IsEnabled` reports true, and in `otelpyroscope`'s `Start`, which
  otelgrpc's tracer start reaches once `main` installs a provider; `NewTask` and that `Start` were
  not read. That reading also sets aside the global tracer's auto-instrumentation path, which its
  code comment says is off by default, and a baggage set hook, for which a search of the Go files in
  the v3.7.11 tree's `pkg`, `cmd` and `vendor` directories finds no call of its installer, `ContextWithSetHook`. It also does not cover the Go standard library's
  `context.WithValue`, the `pprof.WithLabels` and `x/net/trace` contexts that `handleStream` can
  add before `TagRPC`, or the in-flight limiter's `RPCCallStarting`, whose returned context the
  limiter's tap handle wraps in a `context.WithValue` child that the transport makes the stream's
  context. From source reading, `handleStream` adds the `x/net/trace` context only when grpc-go's
  `EnableTracing` package variable is true, and a search of the Go files in the v3.7.11 tree's
  `pkg`, `cmd` and `vendor` directories finds that variable read in `NewServer`, `handleStream`
  and the client's `newAttemptLocked` but never assigned, so nothing in those directories sets it; programs that import Loki were not traced
  by this reading.
  `handleStream` adds the `pprof.WithLabels` context only when the setting grpc-go reads from the
  `GRPC_GO_SERVER_GOROUTINE_LABELS` environment variable has its server-method bit set, so that
  depends on the deployment's environment. Which status
  code the send then fails with is therefore not established, though the failure is a gRPC status
  error either way. In this guide's assessment, which this reading does not establish, that status
  would be `Canceled` or `DeadlineExceeded`, not `Internal`, provided a `context.WithValue` child
  reports its parent's `Done` and `Err` and the code not covered adds no cancellable context. So,
  in this guide's reading, an empty-batch send that passes `SendMsg`'s message preparation and
  reaches `Write` on a stream already marked done fails with a gRPC status error, never the exact
  value `context.Canceled`, and the ingester code returns that error. That reading does not cover
  an error from `prepareMsg`, which `SendMsg` returns as is before it calls `Write`. That reading
  also assumes grpc-go's HTTP/2 server transport. In grpc-go, `ServeHTTP` builds a different
  transport on Go's own HTTP/2 server, whose code was not read. A search of the non-test Go files
  in the v3.7.11 tree's `pkg`, `cmd` and `vendor` directories finds no call of a gRPC server's `ServeHTTP`, and outside the vendored Bigtable
  emulator and grpc-go's xDS wrapper the only non-test `grpc.NewServer` call is dskit's, which
  builds Loki's main and internal gRPC servers. In dskit, the HTTP server's handler wraps only the
  HTTP router, and `Run` serves the gRPC server with `Serve` on its gRPC listener, so the
  empty-batch reading's transport assumption holds for Loki's servers in those v3.7.11 directories;
  programs that import Loki were not traced by this reading.
  From source reading of grpc-go's control buffer and write quota, enqueuing a frame fails, with
  `ErrConnClosing`, only once the control buffer is finished, which the transport's `Close` does
  and the transport's loopy writer also does when it exits, and a write-quota wait ends only when
  quota returns or the context the transport created is done. So, assuming grpc-go's HTTP/2 server
  transport, if the context ends after those checks, a send whose write-quota wait succeeds then
  puts its data frame on the control buffer. If that enqueue succeeds, the send returns no error and
  the ingester code then returns none; once the control buffer is finished, the enqueue fails with
  `ErrConnClosing`, as in the transport-close case below. After a failed wait, `write`
  returns `ErrConnClosing` if the transport's `done` channel is closed and otherwise `ContextErr` of
  the stream's current context, whose state is not established beyond the source reading above.
  Under the same assumption, if the transport closes
  before the stream is marked done, a send that enqueues its frames before the control buffer is
  finished returns no error. A later enqueue fails with `ErrConnClosing`, and so does `write`
  after a write-quota wait that `Close` ends by cancelling the stream, since `Close` first closes the
  transport's `done` channel; the header write and `toRPCErr` turn that error into an `Unavailable`
  status, which the ingester code returns. The ingester querier's
  per-ingester iterator records those
  statistics and warnings, yields nothing and ends without an error at the end of the stream, while
  any other receive error propagates, and the querier merges the per-ingester iterators with any
  store query it makes for the selection. A source-reading word search for `Wrapper` in the Go files of Loki's
  `pkg`, `cmd` and `clients` trees at v3.7.11 finds only that field's
  declaration, its one-method `Wrap` interface and the ingester module's nil check and `Wrap` call,
  besides a code comment, and no vendored Go file imports Loki's `ingester` or `loki` package;
  nothing in those trees sets it. The v3.7.8 search also covered the `integration` and `tools`
  trees, non-Go files and the rest of that repository outside `vendor/`, finding only two
  Bootstrap stylesheet source maps and a documentation script comment besides; those parts were
  not searched at v3.7.11. So what the ingester querier and ingesters return for the
  interval is still not established and has not been observed, and what a wrapper set by a program
  that imports Loki does was not traced by this reading.
  `Run` initializes the target modules through the module manager and starts the resulting
  services together. The internal server module exists only when `internal-server.enable` is
  true (default false); it is then inserted before `Server` in each module dependency list that
  names `Server`, and its HTTP listener defaults to `localhost:3101`. It serves routes including
  `/ready` and the buildinfo route and, when their modules run, `/ring`, `/memberlist` and the
  compactor's handler prefix. Its flags register no gRPC listen network, address or port, and
  `initInternalServer` hands its configuration to dskit's `server.New` after replacing only its
  signal handler. From source reading, without a Loki run, unless YAML sets those fields, dskit
  therefore listens on `tcp`, its default for an empty network, at an empty address and port 0, an
  any-address listener on an OS-chosen port, and dskit's `Server.Run` registers the HTTP-over-gRPC
  bridge to the internal router on that listener's gRPC server. `pkg/loki/config_wrapper.go`, read
  whole at v3.7.8 and byte-identical at v3.7.11, does not set these fields either: apart from passing flag registration to
  `Config.RegisterFlags`, it changes configuration only in `ApplyDynamicConfig`, which sets
  `QueryScheduler.UseSchedulerRing` itself and makes its other changes in the helpers it calls,
  and the file contains no `Server` identifier. No such listener has been observed.
  `common.instance_addr` also
  sets `MemberlistKV.AdvertiseAddr` when set; memberlist gossip is separate from these gRPC
  calls. A single-binary compactor client uses the server gRPC listen address and port when deletion
  filtering is enabled. Loopback remains this guide's recommendation for this configuration, not a guarantee for
  every single-binary deployment: verify effective
  advertised and dial addresses, worker/frontend/scheduler settings, successful pushes and queries,
  and any compactor calls. From source reading of `setupModuleManager`, without a Loki run, `write`
  depends on the ingester, distributor and pattern ingester modules, `read` on the query frontend
  and querier, `backend` on the query scheduler, ruler, compactor, index gateway and bloom planner,
  builder and gateway, and `all` on the same modules as `read` and `write` plus the query scheduler,
  ruler, compactor and UI. The four targets have no init function of their own; configuration adds
  ingest limits to `all` when they are enabled, the backend modules to `read` in the deprecated
  legacy read mode, and other dependencies by configuration and target. The dskit module manager runs
  each module's init function once, after those of its dependencies, and returns the first init
  error with the module's name, which Loki's `Run` returns before it creates the service manager. By
  the same reading, init functions register gRPC services only on the main server: the distributor's
  `Pusher` outside the `all`, `write` and `ingester` targets, the ingester's `Pusher`, `Querier` and
  `StreamData`, the query scheduler's two services, the index gateway's, and that of whichever query
  frontend version is built. Others depend on settings: the pattern ingester, ingest limits,
  ingest-limits frontend, bloom gateway and bloom planner services when enabled, the ruler's with
  its API enabled, and the compactor's delete-requests service with the deletion routes above and
  its job queue in the main horizontal-scaling mode; `Run` adds the gRPC health service. From a
  search of the v3.7.11 tree's non-test Go files under `pkg`, `cmd`, `clients` and `vendor` for the
  generated client constructors of the services that `modules.go` registers, without a Loki run,
  every caller there uses the clients below. The v3.7.8 search, which also found no other non-test
  code naming a service method directly and covered the stream generator under `tools`, a tree
  outside those directories, was not repeated for those points. The ingester's `Pusher`, `Querier`
  and `StreamData` clients are built only for the distributor's and the ingester querier's client
  pools, and besides the `Push` and `Querier` calls above, the distributor's rate store calls
  `GetStreamRates` on ingesters. The pattern ring client carries the pattern tee's `Push` and the
  pattern querier's `Query` to the pattern ingesters in its ring. The ingest-limits frontend calls
  `ExceedsLimits`, `UpdateRates` and `GetAssignedPartitions` on the ingest-limits instances in
  their ring, and the distributor calls the frontend's `ExceedsLimits` and `UpdateRates` on healthy
  instances of the frontend's ring. A query frontend opens `FrontendLoop` to each scheduler that
  the scheduler ring or DNS reports, and, besides the querier worker's calls above, a scheduler
  reports a failed request's error by `QueryResult` to the frontend address that the request
  carries. A ruler calls `Rules` on each ruler in its ring's replication set. The compactor's gRPC
  client, dialled at the gRPC address that `compactorAddress` returns or, in the compactor's worker
  mode, at `compactor_grpc_address`, calls `GetDeleteRequests` and `GetCacheGenNumbers` and, in
  worker mode, opens the job queue's `Loop`. The index gateway client calls the index gateway on
  ring or DNS-resolved addresses, the bloom gateway client calls `FilterChunkRefs` and
  `PrefetchBloomBlocks` on DNS-resolved addresses, and the bloom builder opens `BuilderLoop` and
  sends `NotifyBuilderShutdown` to the planner's ring-leader or configured address. At v3.7.8,
  outside `pkg`, only the stream generator tool in `tools` builds such clients: a `Pusher` client for its
  configured distributor address and an ingest-limits-frontend client pool on that frontend's
  ring. These call sites do not show that any call succeeds. From the same source reading, with
  Kafka writes on and ingester writes off, the distributor's own Kafka write sends each validated
  stream to an active partition of the tenant's partition-ring shuffle shard, and the distributor
  skips its ingester write; an enabled pattern tee still pushes the streams to pattern ingesters,
  and an enabled data-object tee writes them to that tee's configured topic. The distributor
  module fails to initialize unless the ingester's Kafka ingestion is also enabled in the same
  configuration. An ingester with Kafka ingestion enabled takes its
  partition ID from its instance ID, builds a partition-ring lifecycler and, before its ingester
  ring lifecycler starts, starts a partition reader for that partition of the configured topic,
  from the offset after the last committed one or, when none is committed, from the reader's start
  offset. The reader hands each polled batch to the Kafka consumer, which pushes each record as
  above, retries a push only while it fails with the ingester's read-only error, and queues for
  commit the highest offset before the first record it did not push. With
  `query_partition_ingesters` set, the ingester querier shuffle-shards the partition ring for the
  tenant over the ingester lookback and queries each partition's replication set until its quorum
  is met, with minimized requests. This guide's assessment is that these cited paths do not
  establish whether each module starts successfully or live reachability. Remote components need a
  private address reachable from their hosts.

  Keep gRPC restricted to trusted callers: plaintext loopback is still reachable by local users.
  Enabling `grpc_tls_config` also requires compatible TLS settings on every internal gRPC client,
  including client certificates when required; changing the server alone can break internal RPCs.
  This HTTP mTLS overlay does not configure those clients. mTLS does not set `X-Scope-OrgID`;
  your agent or proxy must still supply the tenant header when multi-tenancy is enabled.
  With the `inmemory` ring, check that no gossip listener is present. With memberlist, apply the
  separate private-cluster and trusted-peer restrictions above.

  **REASONED:** all Loki socket, push/query, administrative-route and TLS/client-certificate checks
  here follow the cited documentation and pinned sources: the authoring host forbids opening listeners without an isolated network
  namespace, and has none. Expected HTTP mTLS outcomes are a successful authorized request, handshake
  rejection without a trusted client certificate, and refusal of plaintext application requests.
  Check both IPv4 and IPv6 exposure, gRPC reachability and internal RPC success.
  No Loki listener or TLS test was run for this audit.
- **An authenticating proxy that owns the tenant header.** The vendor's nginx example sets
  `proxy_set_header X-Scope-OrgID $remote_user;` so that "nginx overwrites any tenant header sent by the
  client". Keep Loki itself reachable only from that proxy. See [nginx.md](nginx.md) and
  [fronting-auth.md](fronting-auth.md).

Keep object-store credentials out of the Loki configuration file. In v3.7.11 the S3 settings
`access_key_id`, `secret_access_key` and `session_token` are plain `<string>` fields. The storage
page's S3 example also puts the key pair in the URL
(`s3://<access_key>:<uri-encoded-secret-access-key>@<region>`). Two documented alternatives avoid
writing them down. The first is identity-based access. The storage page says "If you don't wish to
hard-code S3 credentials, you can also configure an EC2 instance role", which leaves only
`s3: s3://region` and `bucketnames` under `storage_config.aws`. For GCS, a blank `service_account`
means "most services will fall back to GCP's Application Default Credentials (ADC) strategy", and the
page notes that "GCP recommends Workload Identity Federation instead of a service account key". Azure
has `use_managed_identity` and `use_federated_token`, both default `false`. The second is environment
expansion: start Loki with `-config.expand-env=true` and write `${VAR}` in place of the value. Each
reference "is replaced at startup by the value of the environment variable", and "References to
undefined variables are replaced by empty strings unless you specify a default value or custom error
text", so an unset variable silently becomes an empty credential. Expansion keeps the secret out of
the file, not out of the process. `GET /config` exposes the loaded configuration, and whether it masks
these fields was not checked here, so the listener restrictions above still apply.

## Verify

REASONED: following block; this introduction and the TCP and UDP listener inventory below for every port it names, per the guide's cited node_exporter v1.12.1 source, Alertmanager v0.34.1 README, Pushgateway v1.11.3 README, Jaeger v2.21.0 ports, dskit pinned wildcard listener construction and sudo sudoers manual, secure_path entries. No second host and no isolated network namespace were available, so no wildcard bind was observed. During marking review (October 2026) the block passed bash -n under bash 5.3.9, and its two commands, run without sudo on the review host as ss -tlnp and ss -ulnp (iproute2 6.19.0), accepted their flags and showed none of the named TCP or UDP ports listening, with an empty process column, so they tested no target; the sudo form was not run. That review covered an earlier form of the block, two top-level commands with no exit status of their own; the current form, which runs both in a subshell, is covered by the project's gate suite's bash -n and ShellCheck 0.11.0 passes. The current form exits 2 before either inventory when ss is not installed; otherwise it exits 1 when a named port is on a wildcard address, else 3 when either inventory fails or awk cannot read either table, else 0. Stub runs in December 2026 (bash 5.3.9, with sudo, ss and awk replaced by logging stubs) gave each of those four statuses, including 0 for empty tables and 3 when awk failed on either table. Stub runs of the current form (October 2026, bash 5.3.9, with sudo and ss replaced by stubs, under inherited set -e, a readonly variable and a declare -i variable) exited 0 with a passing ss that listed only loopback binds, 3 with a failing ss, and 2 with no ss on PATH, printing "ss is not installed here; not listing sockets" once. Where sudoers sets `secure_path`, sudo looks `ss` up in that path instead of your PATH, so the `command -v ss` check can refuse although sudo would find `ss`, or pass and then end with status 3 when sudo cannot run it. Exposed, a listed port shows a wildcard bind; fixed, loopback or a private address. The non-Loki loopback HTTP runs on 127.0.0.1 against the versions named at the top
are declared DEMONSTRATED in the paragraph directly before the credential block below and were not repeated in this marking review. Those loopback runs used an earlier form of the credential block, whose guard refusals ended with status 0 and whose results set no exit status; the current form, whose guard refusals exit with status 2 and which exits 1, 3 or 0 on its two results, has not been run against a service, and the project's gate suite's bash -n and ShellCheck 0.11.0 passes cover it. All Loki checks are REASONED: the authoring host
forbids opening listeners without an isolated network namespace, and has none. The default
all-interfaces binds were not observed, so they are
reasoned: the authoring host forbids binding every interface, so each run overrode the address to
127.0.0.1. The binds follow from each binary's `--help` default (`:9100`, `:9093`, `0.0.0.0:9094`,
`:9091`) and from source (Loki's empty listen addresses; Jaeger's `":" + port` query default). Go
listens on every interface for an address with no host. The probes from a second host are reasoned
too: the authoring environment had no second host, so the refusal or timeout expected there was not
observed. On the host:

```bash
# Listener inventory expectations follow the cited sources and recorded loopback runs; wildcard binds and Loki listeners were not observed.
(                 # a subshell, so the exit below ends only the subshell
  set +e          # errexit off here, so each result below is recorded instead of ending the block
  command -v ss >/dev/null || { echo "ss is not installed here; not listing sockets"; exit 2; }
  set -- 0 "$(if sudo ss -tlnp; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "${2%$'\n'*}" "${2##*$'\n'}"   # the block's status so far (1, a finding, outranks 3, inconclusive, which outranks 0; a missing ss exited 2 above, before either inventory), the TCP table, then its exit status
  printf '%s' "$2"   # loopback or a private address only: 9100 9093 9094 9091 3100 9095 7946, and
                     # Jaeger's 16686 16685 4317 4318 14250 14268 9411 5778 5779 13133 27777 27778 8888
  [ "$3" = 0 ] || { echo "sudo ss -tlnp exit $3: the TCP inventory failed; inconclusive"; set -- 3 "$2" "$3"; }
  if printf '%s' "$2" | awk -v ports=' 9100 9093 9094 9091 3100 9095 7946 16686 16685 4317 4318 14250 14268 9411 5778 5779 13133 27777 27778 8888 ' 'NR > 1 { p = $4; sub(/.*:/, "", p); h = substr($4, 1, length($4) - length(p) - 1); if ((h == "*" || h == "0.0.0.0" || h == "[::]") && index(ports, " " p " ")) found = 1 } END { exit !found }'; then
    echo "FINDING: a TCP port named above is bound to a wildcard address"; set -- 1 "$2" "$3"
  else
    case "$?" in 1) ;; *) echo "awk could not read the TCP table; inconclusive"; [ "$1" = 1 ] || set -- 3 "$2" "$3" ;; esac
  fi
  set -- "$1" "$(if sudo ss -ulnp; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "${2%$'\n'*}" "${2##*$'\n'}"   # the status so far, the UDP table, then its exit status
  printf '%s' "$2"   # Alertmanager gossip also uses UDP 9094; Jaeger's Thrift receivers UDP 6831 and 6832
  [ "$3" = 0 ] || { echo "sudo ss -ulnp exit $3: the UDP inventory failed; inconclusive"; [ "$1" = 1 ] || set -- 3 "$2" "$3"; }
  if printf '%s' "$2" | awk -v ports=' 9094 6831 6832 ' 'NR > 1 { p = $4; sub(/.*:/, "", p); h = substr($4, 1, length($4) - length(p) - 1); if ((h == "*" || h == "0.0.0.0" || h == "[::]") && index(ports, " " p " ")) found = 1 } END { exit !found }'; then
    echo "FINDING: a UDP port named above is bound to a wildcard address"; set -- 1 "$2" "$3"
  else
    case "$?" in 1) ;; *) echo "awk could not read the UDP table; inconclusive"; [ "$1" = 1 ] || set -- 3 "$2" "$3" ;; esac
  fi
  echo "block exit $1; whether a specific address is private, and every port not named above, are not classified, so judge them yourself"
  exit "$1"
)
```

REASONED: the recorded stub run of the following block's guard and the off-host probe this paragraph introduces, per the guide's cited listener and authentication sources; no wildcard bind was observed because no isolated network namespace was available. The following block's guard was run with a stub curl: unchanged, it printed its substitute-the-service-address refusal. That stub run used an earlier form of the following block, whose guard refusals ended with status 0, and was not repeated on the current form, whose guard refusals exit with status 2 and which exits 1 for any 200 and 3 for a request that fails other than by a refused or timed-out connection; the project's gate suite's bash -n and ShellCheck 0.11.0 passes cover it. Exposed, the reasoned expectation is `*:9100` (or `0.0.0.0:`/`[::]:`) for an unconfigured node_exporter,
and likewise for the others. Fixed means a loopback or private address. Then probe from a host that
should not have access. The block refuses to run until you substitute the address.

```bash
(                              # a subshell, so your own script arguments are untouched
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_THE_SERVICE_ADDRESS'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "the set -- line needs exactly 1 value; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the address holds a non-ASCII character: give an ASCII IP address or the host's punycode (xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    *REPLACE_WITH_*|"") echo "substitute the service address on the set -- line above; not probing"; exit 2 ;;
    *) set +e                  # errexit off here, so each result below is recorded instead of ending the block
       set -- 0 "http://$1:9100/metrics" "http://$1:9093/api/v2/status" "http://$1:9091/metrics" \
                "http://$1:16686/api/v3/services" "http://$1:3100/config"   # the block's status so far (1, a finding, outranks 3, inconclusive, which outranks 0), then the URLs still to probe
       while [ "$#" -gt 1 ]; do
         set -- "$(if curl -q -g -sS -o /dev/null --noproxy '*' --connect-timeout 5 --max-time 15 \
           -w "$2 http=%{http_code} exit=%{exitcode} err=%{errormsg}\n" "$2"; then printf '\n0'; else printf '\n%s' "$?"; fi)" "$@"
         printf '%s' "${1%$'\n'*}"   # this URL's line; the capture is followed by the status so far and the URLs
         case "${1##*$'\n'}:${1%$'\n'*}" in
           *' http=200 '*) echo "FINDING: $3 answered an unauthenticated request with 200"; set -- "$1" 1 "${@:3}" ;;
           0:*|7:*|28:*) ;;          # another status, or a refused or timed-out connection: judged below
           *) echo "curl exit ${1##*$'\n'}: the request to $3 failed in some other way; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 "${@:3}" ;;
         esac
         set -- "$2" "${@:4}"
       done
       echo "block exit $1; every status other than 200, including 401 and a Loki 401 without a tenant header, and each refused or timed-out connection, whose err text must show it failed while connecting, are not classified, so judge them yourself"
       exit "$1" ;;
  esac
)
```

REASONED: preceding block; the second-host probes of node_exporter, Alertmanager, Pushgateway, Jaeger and Loki and the Loki tenant-header repeat, per the guide's cited Prometheus security model, Exporter toolkit v0.17.1 web configuration, Jaeger 2.21 security and Loki v3.7.11 authentication entries. External probes follow the cited listener and authentication sources. The authoring environment had no second host, and no Loki listener was run. During marking review (October 2026) the block passed bash -n under bash 5.3.9 and ran with a stub curl and no network: without its set -- line it printed the paste-the-whole-block refusal, and with 203.0.113.10 substituted the stub received the five URLs in order. The bash -n and stub runs recorded here covered the probe block in an earlier form, whose guard refusals ended with status 0, and the stub runs were not repeated on the current form. The current form's guard refusals exit with status 2, it exits 1 for any 200 and 3 for a request that fails other than by a refused or timed-out connection, and the project's gate suite's bash -n and ShellCheck 0.11.0 passes cover it. The expected exposed and fixed results are those stated here. Any `200` is the finding: that service answers the unauthenticated request. For a service that uses
TLS, switch that URL to `https`. A `401` then means its authentication is on. From a host that should
be blocked, a connection refusal or a connect timeout is consistent with isolation. Read the `err`
text to confirm it happened while connecting, not in a local proxy or policy. The write-out fields need
curl 7.75.0 or newer. For Loki, a `401` without a tenant header proves nothing. Repeat the Loki probe
with `-H 'X-Scope-OrgID: anyone'` added, and treat a `200` as exposure.

REASONED: the positive-control and stdin-password instructions for the following credential pair, per the guide's cited Exporter toolkit v0.17.1 web configuration entry. The pair itself is declared below from the guide's recorded loopback runs; this marking review did not repeat them. During marking review (October 2026) that block passed bash -n under bash 5.3.9 and ran with a stub curl and no network: unchanged, it printed its substitute-the-URL refusal; an http:// URL drew the use-an-https-URL refusal; a user containing a colon was refused; and with dummy values the password reached curl only on stdin as an escaped user line, never in argv. The bash -n and stub runs recorded here covered the credential block in an earlier form, whose guard refusals ended with status 0, and the stub runs were not repeated on the current form, whose guard refusals exit with status 2 and which exits 1, 3 or 0 on its two results; the project's gate suite's bash -n and ShellCheck 0.11.0 passes cover it. Exposed, the request without credentials returns 200; fixed, 401 without and 200 with credentials. Run the positive control from a host that should have access, so a dead service is not read as fixed.
The password reaches curl on stdin, not argv. Substitute inside the quotes, and add
`--cacert /path/to/ca.crt` if the certificate is private.

DEMONSTRATED: following block; the recorded loopback HTTPS GETs for node_exporter, Pushgateway, Alertmanager and Jaeger returned 401 without credentials and 200 with them. The loopback runs used an earlier form of the block, whose guard refusals ended with status 0 and whose two results set no exit status; the current form, whose guard refusals exit with status 2 and which exits 1, 3 or 0 on those two results, has not been run against a service, and the project's gate suite's bash -n and ShellCheck 0.11.0 passes cover it. The Loki mTLS sentence below is a reasoned equivalent that did not run. Fixed, the following block's `no credentials` result is `401` and its `with credentials` result is `200`. The loopback runs gave exactly that
pair over HTTPS for GETs of node_exporter `/metrics`, Pushgateway `/metrics`, Alertmanager
`/api/v2/status` and Jaeger `/api/v3/services`. For Loki under mTLS, the REASONED equivalent is `--cert` and `--key` on an authorized client
(`200`) against the same request without them, which fails in the handshake. This closes the argv
channel only. The password can still reach shell history or `set -x` output, and stdin does not hide it
from your own account's view of the process.

```bash
(
  trap - DEBUG RETURN ERR  # assumes a clean shell (CONTRIBUTING rule 7): no inherited DEBUG trap, extdebug, function or alias
  # The password you substitute on the set -- line enters shell history.
  # Clear that history line afterward.
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_URL' 'REPLACE_WITH_USER' 'REPLACE_WITH_PASSWORD'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 3 ] || { echo "the set -- line needs exactly 3 values; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the URL holds a non-ASCII character: give its host's ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in *REPLACE_WITH_*|""|*[[:cntrl:]]*) echo "substitute the URL (https://...) on the set -- line above; not probing"; exit 2 ;; esac
  case "$1" in https://*) ;; *) echo "use an https:// URL: basic auth over plain HTTP sends the password in cleartext; not probing"; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the user name, value 2, which its own case refuses with a colon or a control character and which reaches curl only on stdin, in the escaped user line of --config -, never in a URL
  case "$2" in *REPLACE_WITH_*|""|*[[:cntrl:]]*|*:*) echo "substitute the user (no colon) on the set -- line above; not probing"; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the password, value 3, which its own case refuses with a control character and which reaches curl only on stdin, in the escaped user line of --config -, never in a URL or argv
  case "$3" in *REPLACE_WITH_*|""|*[[:cntrl:]]*) echo "substitute the password on the set -- line above; not probing"; exit 2 ;; esac
  set -- "$1" "${2//\\/\\\\}" "${3//\\/\\\\}"
  set -- "$1" "${2//\"/\\\"}" "${3//\"/\\\"}" 0   # the 4th value is the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 0
  set +e                   # errexit off here, so each result below is recorded instead of ending the block
  set -- "$1" "$2" "$3" "$4" "$(if curl -q -g -sS -o /dev/null --noproxy '*' --connect-timeout 5 --max-time 15 \
    -w 'no credentials: http=%{http_code} exit=%{exitcode} err=%{errormsg}\n' "$1"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "$3" "$4" "${5##*$'\n'}" "${5%$'\n'*}"   # curl's exit status, then its output
  printf '%s' "$6"
  case "$5:$6" in
    0:*'http=401 '*) ;;
    0:*'http=200 '*) echo "FINDING: the request without credentials returned 200"; set -- "$1" "$2" "$3" 1 ;;
    0:*) echo "the request without credentials returned neither 401 nor 200; inconclusive"; [ "$4" = 1 ] || set -- "$1" "$2" "$3" 3 ;;
    *) echo "curl exit $5: the request without credentials failed; inconclusive"; [ "$4" = 1 ] || set -- "$1" "$2" "$3" 3 ;;
  esac
  set -- "$1" "$2" "$3" "$4" "$(if printf 'user = "%s:%s"\n' "$2" "$3" | curl -q -g -sS -o /dev/null --noproxy '*' --connect-timeout 5 --max-time 15 \
    -w 'with credentials: http=%{http_code} exit=%{exitcode} err=%{errormsg}\n' --config - "$1"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "$3" "$4" "${5##*$'\n'}" "${5%$'\n'*}"
  printf '%s' "$6"
  case "$5:$6" in
    0:*'http=200 '*) ;;
    0:*) echo "the request with credentials did not return 200, so the positive control failed; inconclusive"; [ "$4" = 1 ] || set -- "$1" "$2" "$3" 3 ;;
    *) echo "curl exit $5: the request with credentials failed, so the positive control failed; inconclusive"; [ "$4" = 1 ] || set -- "$1" "$2" "$3" 3 ;;
  esac
  echo "block exit $4; whether this host should have access is not checked"
  exit "$4"
)
```

### Jaeger receiver binding (REASONED: private-bind check for Jaeger v2.21.0 receivers per the cited all-in-one configuration and the listener inventory block above; no Jaeger deployment in the authoring environment)

REASONED: private-bind check for the Jaeger v2.21.0 receivers, per the guide's cited all-in-one configuration and the TCP and UDP listener inventory block at the start of this section; no Jaeger deployment is available in the authoring environment, so this check has not run against a receiver. On the receiver host, while Jaeger is running, run that inventory block and read every line it lists. Exposed: a receiver port (TCP 4317, 4318, 14250, 14268 or 9411, or UDP 6831 or 6832) is listed on `*`, `0.0.0.0` or `[::]`, and the block prints a `FINDING` line and exits 1. That is what the official image's `JAEGER_LISTEN_HOST=0.0.0.0` gives each of the 13 listeners it sets. Fixed only when every receiver port you kept is listed, each on an address in your private ranges, and no receiver port is listed on a wildcard address. The block flags wildcard binds but not a bind to a public address, and its `FINDING` line does not name the port, so compare each listed address yourself; an exit 1 caused only by another service's port does not change this reading. Inconclusive, never the fixed state: exit 2 or 3, any line saying an inventory failed or awk could not read a table, a kept receiver port missing from the listing, an exit 0 with nothing listed, or a Jaeger process that is not running, because a stopped receiver lists nothing. For the same reason, a receiver port that another host cannot reach does not confirm a private bind. This check does not cover the `healthcheckv2` `grpc` entry, which has no endpoint in the cited config, or the receivers' TLS and authenticator settings.

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- node_exporter v1.12.1 README (port 9100, `--web.config.file`): https://github.com/prometheus/node_exporter/blob/v1.12.1/README.md
- node_exporter v1.12.1 source (`:9100` default, `net/http/pprof` import): https://github.com/prometheus/node_exporter/blob/v1.12.1/node_exporter.go
- Exporter toolkit v0.17.1 web configuration (`tls_server_config`, `client_auth_type`, `basic_auth_users`, experimental status): https://github.com/prometheus/exporter-toolkit/blob/v0.17.1/docs/web-configuration.md
- Prometheus security model (exporters, Alertmanager, Pushgateway, CORS, API Security): https://github.com/prometheus/docs/blob/a0d29881382ad1ea20597d34fc4229984b326576/docs/operating/security.md
- Alertmanager v0.34.1 README (cluster listen address, TCP and UDP, load-balancing warning): https://github.com/prometheus/alertmanager/blob/v0.34.1/README.md
- Alertmanager v0.34.1 HTTPS and gossip TLS (`--web.config.file`, `--cluster.tls-config`): https://github.com/prometheus/alertmanager/blob/v0.34.1/docs/https.md
- Alertmanager v0.34.1 management API (`/-/reload`): https://github.com/prometheus/alertmanager/blob/v0.34.1/docs/management_api.md
- Alertmanager v0.34.1 configuration (`<secret>` placeholder, receiver `_file` fields, `password_file`, `credentials_file`, `client_secret_file`, `sigv4` fallback) (checked November 2026): https://github.com/prometheus/alertmanager/blob/v0.34.1/docs/configuration.md
- Pushgateway v1.11.3 README (port 9091, TLS and basic auth scope, DELETE, admin API): https://github.com/prometheus/pushgateway/blob/v1.11.3/README.md
- Pushgateway v1.11.3 source (admin and lifecycle flags, pprof route): https://github.com/prometheus/pushgateway/blob/v1.11.3/main.go
- Jaeger 2.21 configuration (`JAEGER_LISTEN_HOST`, `jaeger_query` endpoints): https://github.com/jaegertracing/documentation/blob/4d150659ee4ed3ccc69253ec77c368392f59e625/content/docs/v2/2.21/deployment/configuration.md
- Jaeger 2.21 security (TLS and mTLS for query clients, proxy guidance): https://github.com/jaegertracing/documentation/blob/4d150659ee4ed3ccc69253ec77c368392f59e625/content/docs/v2/2.21/deployment/security.md
- Jaeger v2.21.0 all-in-one configuration: https://github.com/jaegertracing/jaeger/blob/v2.21.0/cmd/jaeger/internal/all-in-one.yaml
- Jaeger v2.21.0 query defaults and MCP (`PortToHostPort`, `ai.mcp`): https://github.com/jaegertracing/jaeger/blob/v2.21.0/cmd/jaeger/internal/extension/jaegerquery/internal/flags.go
- Jaeger v2.21.0 ports: https://github.com/jaegertracing/jaeger/blob/v2.21.0/ports/ports.go
- Jaeger v2.21.0 Dockerfile (`ENV JAEGER_LISTEN_HOST=0.0.0.0`): https://github.com/jaegertracing/jaeger/blob/v2.21.0/cmd/jaeger/Dockerfile
- Jaeger v2.21.0 release notes (v1 HTTP endpoints removed): https://github.com/jaegertracing/jaeger/releases/tag/v2.21.0
- OpenTelemetry Collector configtls v1.66.0, as pinned by Jaeger v2.21.0 (`cert_file`, `key_file`): https://github.com/open-telemetry/opentelemetry-collector/blob/cd3455cf3a7f672208140b1ebb1581c542b2b0ed/config/configtls/README.md
- OpenTelemetry Collector contrib v0.160.0 basicauth extension (`htpasswd`, `authenticator`): https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/v0.160.0/extension/basicauthextension/README.md
- OpenTelemetry Collector OTLP receiver at commit cd3455cf3a7f672208140b1ebb1581c542b2b0ed, the commit of this guide's configtls entry (protocol disabling, gRPC, HTTP, TLS and auth helpers) (checked November 2026): https://github.com/open-telemetry/opentelemetry-collector/blob/cd3455cf3a7f672208140b1ebb1581c542b2b0ed/receiver/otlpreceiver/README.md
- OpenTelemetry Collector confighttp at commit cd3455cf3a7f672208140b1ebb1581c542b2b0ed (server `tls` and `auth`) (checked November 2026): https://github.com/open-telemetry/opentelemetry-collector/blob/cd3455cf3a7f672208140b1ebb1581c542b2b0ed/config/confighttp/README.md
- OpenTelemetry Collector configgrpc at commit cd3455cf3a7f672208140b1ebb1581c542b2b0ed (server `tls` and `auth`) (checked November 2026): https://github.com/open-telemetry/opentelemetry-collector/blob/cd3455cf3a7f672208140b1ebb1581c542b2b0ed/config/configgrpc/README.md
- OpenTelemetry Collector contrib v0.160.0 Jaeger receiver (protocols start only when named, UDP options, gRPC and TLS helpers) (checked November 2026): https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/v0.160.0/receiver/jaegerreceiver/README.md
- Loki v3.7.11 authentication (no built-in auth, tenancy header, mTLS, nginx tenant header): https://github.com/grafana/loki/blob/v3.7.11/docs/sources/operations/authentication.md
- Loki v3.7.11 configuration reference (`-config.expand-env`, `${VAR}` expansion, S3 and Azure credential fields) (checked December 2026): https://github.com/grafana/loki/blob/v3.7.11/docs/sources/shared/configuration.md
- Loki v3.7.11 storage (S3 URL credentials, EC2 instance role, GCS ADC and Workload Identity Federation note) (checked December 2026): https://github.com/grafana/loki/blob/v3.7.11/docs/sources/configure/storage.md
- Loki v3.7.11 HTTP API (`/config`, `/flush`, `/ingester/shutdown`, deletion): https://github.com/grafana/loki/blob/v3.7.11/docs/sources/reference/loki-http-api.md
- Loki v3.7.11 `auth.enabled` default and fake tenant: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L150-L162
- Loki v3.7.11 common config (`common.replication-factor` default 3): https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/common/common.go
- Loki v3.7.11 config wrapper (`common.instance_addr` copied into component addresses): https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/config_wrapper.go#L162-L174
- Loki v3.7.11 config wrapper, read whole (no `Server` field; configuration changes only in `ApplyDynamicConfig` and its helpers): https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/config_wrapper.go
- Loki v3.7.11 sample local configuration: https://github.com/grafana/loki/blob/v3.7.11/cmd/loki/loki-local-config.yaml#L1-L16
- The dskit pinned listener and TLS flag defaults, and the `server.register-instrumentation` default (true) are the subject of this entry. The `server.register-instrumentation` default was first read in the module tree extracted from the downloaded dskit v0.0.0-20260209132809-8d1c6d34bb5a zip, whose proxy-reported origin is commit 8d1c6d34bb5a42b04caa982d68403c5a643bb742, and that zip was not compared with that commit's git tree. At the commit the URL below pins, `server.go` sets the `server.register-instrumentation` default to true. Pinned dskit sources: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/server/server.go#L193-L217
- Loki v3.7.11 HTTP port override: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L241-L269
- Loki v3.7.11 production Docker listener overrides: https://github.com/grafana/loki/blob/v3.7.11/production/docker/config/loki.yaml#L1-L8
- Loki v3.7.11 auth setup and gRPC exemptions: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L495-L509
- Loki v3.7.11 fake HTTP tenant propagation: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L209-L223
- Loki v3.7.11 push routes and middleware: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L389-L412
- Loki v3.7.11 query frontend middleware and routes: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L1297-L1368
- Loki v3.7.11 config route: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L533-L540
- Loki v3.7.11 ingester gRPC services and maintenance routes: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L741-L780
- Loki v3.7.11 conditional deletion routes and middleware (compactor worker mode returns first) are the subject of this entry. Loki v3.7.11 sources: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L1856-L1859 ; https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L1870-L1873 ; https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L1889-L1898 ; https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L1925-L1942
- Loki v3.7.11 deletion tenant-policy middleware: https://github.com/grafana/loki/blob/v3.7.11/pkg/compactor/deletion/tenant_request_handler.go#L10-L34
- Loki v3.7.11 deletion create handler: https://github.com/grafana/loki/blob/v3.7.11/pkg/compactor/deletion/request_handler.go#L49-L110
- Loki v3.7.11 deletion list handler: https://github.com/grafana/loki/blob/v3.7.11/pkg/compactor/deletion/request_handler.go#L134-L190
- Loki v3.7.11 deletion cancel handler: https://github.com/grafana/loki/blob/v3.7.11/pkg/compactor/deletion/request_handler.go#L259-L303
- Loki v3.7.11 log entry deletion documentation (cancellation period, `deletion_mode` values): https://github.com/grafana/loki/blob/v3.7.11/docs/sources/operations/storage/logs-deletion.md
- Loki v3.7.11 compactor retention marker, tables manager, delete-requests manager initialization and deletion job builder registration: https://github.com/grafana/loki/blob/v3.7.11/pkg/compactor/compactor.go#L309-L347
- Loki v3.7.11 compactor delete-request store, handlers and delete-requests manager set-up, behind the retention expiration checker: https://github.com/grafana/loki/blob/v3.7.11/pkg/compactor/compactor.go#L352-L393
- Loki v3.7.11 compactor expiration checker (retention first, then the delete-requests manager): https://github.com/grafana/loki/blob/v3.7.11/pkg/compactor/compactor.go#L552-L607
- Loki v3.7.11 delete-requests manager initialization (job builder marking requests processed in the main horizontal-scaling mode): https://github.com/grafana/loki/blob/v3.7.11/pkg/compactor/deletion/delete_requests_manager.go#L121-L157
- Loki v3.7.11 delete-requests manager deletion manifest loop: https://github.com/grafana/loki/blob/v3.7.11/pkg/compactor/deletion/delete_requests_manager.go#L201-L288
- Loki v3.7.11 delete-requests manager request selection (cancellation period plus one minute, `filter-and-delete` only, requests beyond retention, batch size): https://github.com/grafana/loki/blob/v3.7.11/pkg/compactor/deletion/delete_requests_manager.go#L332-L457 ; https://github.com/grafana/loki/blob/v3.7.11/pkg/compactor/deletion/delete_requests_manager.go#L667-L683
- Loki v3.7.11 delete-requests manager expiration check, mark phases and marking requests processed: https://github.com/grafana/loki/blob/v3.7.11/pkg/compactor/deletion/delete_requests_manager.go#L478-L584
- Loki v3.7.11 deletion job builder manifest and segment processing: https://github.com/grafana/loki/blob/v3.7.11/pkg/compactor/deletion/job_builder.go#L116-L239
- Loki v3.7.11 deletion job builder jobs split at `maxChunksPerJob` chunks: https://github.com/grafana/loki/blob/v3.7.11/pkg/compactor/deletion/job_builder.go#L323-L370
- Loki v3.7.11 deletion job builder job results, storage updates and manifest cleanup marking requests processed: https://github.com/grafana/loki/blob/v3.7.11/pkg/compactor/deletion/job_builder.go#L372-L437
- Loki v3.7.11 deletion job runner chunk rewrite: https://github.com/grafana/loki/blob/v3.7.11/pkg/compactor/deletion/job_runner.go#L54-L203
- Loki v3.7.11 deletion mode defaults: https://github.com/grafana/loki/blob/v3.7.11/pkg/validation/limits.go#L450-L453
- Loki v3.7.11 tenant deletion mode override: https://github.com/grafana/loki/blob/v3.7.11/pkg/validation/limits.go#L1128-L1132
- Loki v3.7.11 worker address selection and discovery: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/worker/worker.go#L117-L182
- Loki v3.7.11 worker gRPC dial: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/worker/worker.go#L222-L245
- Loki v3.7.11 worker gRPC dial options: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/worker/worker.go#L297-L310
- Loki v3.7.11 frontend stream: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/worker/frontend_processor.go#L50-L89
- Loki v3.7.11 scheduler stream: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/worker/scheduler_processor.go#L88-L173
- Loki v3.7.11 scheduler request handling and reply to the frontend address: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/worker/scheduler_processor.go#L192-L253
- Loki v3.7.11 scheduler response gRPC dial: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/worker/scheduler_processor.go#L255-L344
- Loki v3.7.11 frontend client pool construction: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/worker/scheduler_processor.go#L58
- Loki v3.7.11 ingester client dial: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/client/client.go#L65-L91
- Loki v3.7.11 ingester lifecycler construction: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/ingester.go#L358-L365
- Loki v3.7.11 querier ingester client factory: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/ingester_querier.go#L58-L74
- Loki v3.7.11 querier ingester call: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/ingester_querier.go#L187-L220
- Loki v3.7.11 distributor ingester client factory: https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L249-L253
- Loki v3.7.11 distributor ingester ring assignment: https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L344
- Loki v3.7.11 distributor client and ring parameters: https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L231-L236
- Loki v3.7.11 distributor push dispatch: https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L900-L921
- Loki v3.7.11 distributor per-ingester push task: https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L1216-L1231
- Loki v3.7.11 distributor ring selection: https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L879-L893
- Loki v3.7.11 distributor ingester push: https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L1258-L1271
- Loki v3.7.11 distributor ingester client pool: https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L346
- Loki v3.7.11 worker connection inputs: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L561-L570
- Loki v3.7.11 worker service initializer call: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L724-L730
- Loki v3.7.11 common ring propagation to ingester: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/config_wrapper.go#L193-L248
- Loki v3.7.11 ingester clients receive ring configuration: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L363-L380
- Loki v3.7.11 ingester ring built from the lifecycler ring configuration and ring key: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L261-L262
- Loki v3.7.11 querier ingester-client construction: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L1120-L1128
- Loki v3.7.11 single-binary compactor address: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L1231-L1252
- Loki v3.7.11 conditional compactor gRPC client: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L2522-L2551
- dskit pinned TLS YAML fields: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/server/server.go#L69-L78
- dskit pinned wildcard listener construction: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/server/server.go#L320-L343
- dskit pinned server TLS and client-auth construction: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/server/server.go#L372-L412
- dskit pinned instrumentation registration gate (`if cfg.RegisterInstrumentation`), first read in the module tree extracted from the downloaded dskit v0.0.0-20260209132809-8d1c6d34bb5a zip, whose proxy-reported origin is commit 8d1c6d34bb5a42b04caa982d68403c5a643bb742 (not compared with that commit's git tree), and reread unchanged on 2026-12-19 at the commit this link pins: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/server/server.go#L428-L429
- dskit pinned default gRPC interceptor chain: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/server/server.go#L450-L485
- dskit pinned metrics and pprof routes: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/server/server.go#L596-L610
- dskit pinned HTTP-over-gRPC bridge: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/server/server.go#L700-L708
- dskit pinned HTTP tenant propagation: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/middleware/http_auth.go#L13-L23
- dskit pinned gRPC tenant propagation: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/middleware/grpc_auth.go#L36-L57
- dskit pinned tenant syntax validation: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/tenant/tenant.go#L90-L104
- Loki v3.7.11 dskit dependency pin: https://github.com/grafana/loki/blob/v3.7.11/go.mod#L55
- dskit pinned transport flags (`memberlist.bind-addr` list, `memberlist.bind-port` default 7946, `memberlist.tls-enabled` default off): https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/kv/memberlist/tcp_transport.go#L41-L86
- dskit pinned listener construction (empty list becomes 0.0.0.0, invalid address rejection, shared TLS config): https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/kv/memberlist/tcp_transport.go#L133-L197
- dskit pinned advertise address and port selection: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/kv/memberlist/tcp_transport.go#L394-L451
- dskit pinned cluster-label and advertise flags: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/kv/memberlist/memberlist_client.go#L263-L266
- dskit pinned, item read at commit 8d1c6d3 and not re-read at commit 08fe193, where its code changed: memberlist wiring (TCP transport, delegate and labels; no SecretKey or keyring configuration): https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/kv/memberlist/memberlist_client.go#L526-L596
- dskit pinned TLS fields and defaults: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/crypto/tls/tls.go#L27-L64
- dskit pinned TLS construction (RootCAs and certificates; ClientAuth and ClientCAs unset): https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/crypto/tls/tls.go#L86-L175
- Go TLS ClientAuthType (NoClientCert default and RequireAndVerifyClientCert semantics): https://pkg.go.dev/crypto/tls#ClientAuthType
- dskit pinned, item read at commit 8d1c6d3 and not re-read at commit 08fe193, where its code changed: incoming KV updates and propagation: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/kv/memberlist/memberlist_client.go#L1499-L1601
- dskit pinned gRPC dial options: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/grpcclient/grpcclient.go#L135-L144
- dskit pinned ring lifecycler advertised address: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/lifecycler.go#L189-L229
- dskit pinned ring lifecycler registration: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/lifecycler.go#L709-L723
- dskit pinned lifecycler ring entry update: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/lifecycler.go#L778-L781
- dskit pinned lifecycler loop calling ring initialization: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/lifecycler.go#L541-L544
- dskit pinned lifecycler ring initialization entry: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/lifecycler.go#L681
- dskit pinned, item read at commit 8d1c6d3 and not re-read at commit 08fe193, where its code changed: remote-state merging and codec validation: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/kv/memberlist/memberlist_client.go#L1847-L1942
- Go `net.Listen` (an empty host listens on all addresses): https://pkg.go.dev/net#Listen
- [Loki v3.7.11 tenant middleware, fake tenant, and gRPC exemptions (checked December 2026)](https://raw.githubusercontent.com/grafana/loki/v3.7.11/pkg/util/fakeauth/fake_auth.go).
- [curl curl-8_14_1 write-out fields and version requirements (checked October 2026)](https://github.com/curl/curl/blob/curl-8_14_1/docs/cmdline-opts/write-out.md#L75-L79).
- Loki v3.7.11 deletion limit-to-mode call chain: https://github.com/grafana/loki/blob/v3.7.11/pkg/compactor/deletion/util.go#L24-L36
- Loki v3.7.11 deletion mode names: https://github.com/grafana/loki/blob/v3.7.11/pkg/compactor/deletionmode/mode.go#L15-L24
- Loki v3.7.11 deletion mode parsing and DeleteEnabled: https://github.com/grafana/loki/blob/v3.7.11/pkg/compactor/deletionmode/mode.go#L38-L56
- Loki v3.7.11 worker service configuration and standalone predicate: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/worker_service.go#L18-L42
- Loki v3.7.11 worker service address fallback and constructor calls: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/worker_service.go#L56-L112
- Loki v3.7.11 scheduler processor frontend client configuration and factory: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/worker/scheduler_processor.go#L38-L60
- Loki v3.7.11 bound gRPC port replacing a configured 0: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L225-L231
- dskit pinned instance address and GetInstancePort precedence: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/util.go#L16-L39
- dskit pinned lifecycler address and port flags: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/lifecycler.go#L97-L100
- dskit pinned lifecycler heartbeat: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/lifecycler.go#L602-L606
- dskit pinned lifecycler ring initialization write: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/lifecycler.go#L697-L725
- dskit pinned lifecycler heartbeat write: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/lifecycler.go#L950-L973
- dskit pinned KV backend selection: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/kv/client.go#L137-L176
- dskit pinned ring KV client construction: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/ring.go#L319-L334
- dskit pinned ring initial read and watch: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/ring.go#L379-L411
- dskit pinned ring replication set for a key: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/ring.go#L497-L544
- dskit pinned healthy replication set for an operation: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/ring.go#L711-L792
- dskit pinned DoUntilQuorum: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/replication_set.go#L157-L316
- dskit pinned pool address factory: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/client/pool.go#L43-L49
- dskit pinned client pool construction and client creation: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/client/pool.go#L95-L165
- dskit pinned stale and unhealthy client removal: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/client/pool.go#L238-L318
- dskit pinned ring service discovery for client pools: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/client/ring_service_discovery.go#L9-L25
- dskit pinned DNS target parsing and resolution: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/grpcutil/dns_resolver.go#L76-L171
- dskit pinned DNS SRV skip, host lookup and polling: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/grpcutil/dns_resolver.go#L191-L268
- Loki v3.7.11 module start-up in Run: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L562-L664
- Loki v3.7.11 server and conditional internal-server module registration: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L750-L761
- Loki v3.7.11 module dependencies: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L816-L867
- Loki v3.7.11 internal-server dependency insertion: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L923-L941
- Loki v3.7.11 internal-server flags: https://github.com/grafana/loki/blob/v3.7.11/pkg/server/internal_server.go#L10-L34
- Loki v3.7.11 internal-server construction: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L246-L259
- Loki v3.7.11 server service running the server: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L2636-L2654
- Loki v3.7.11 ring routes on both servers: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L266-L269
- Loki v3.7.11 internal-server signal-handler replacement: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L2674-L2677
- Loki v3.7.11 module init functions, with none for the `all`, `read`, `write` and `backend` targets: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L753-L813
- Loki v3.7.11 configuration- and target-dependent module dependencies: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L869-L921
- Loki v3.7.11 analytics dependency on the ring when the ingester is active: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L952-L956
- Loki v3.7.11 ingest-limits gRPC service when enabled: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L442-L467
- Loki v3.7.11 ingest-limits frontend gRPC service when enabled: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L498-L518
- Loki v3.7.11 pattern ingester gRPC service when enabled: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L784-L800
- Loki v3.7.11 query frontend v1 or v2 gRPC service: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L1278-L1286
- Loki v3.7.11 ruler gRPC service with the ruler API enabled: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L1660-L1667
- Loki v3.7.11 bloom gateway gRPC service when enabled: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L1944-L1956
- Loki v3.7.11 index gateway gRPC service: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L1998-L2005
- Loki v3.7.11 bloom planner gRPC service when bloom building is enabled: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L2054-L2086
- Loki v3.7.11 query scheduler gRPC services: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L2134-L2141
- Loki v3.7.11 ingester querier's other `Querier` calls: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/ingester_querier.go#L266-L492
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: ingester client construction (`Pusher`, `Querier` and `StreamData` clients): https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/ingester/client/client.go#L66-L92
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: distributor rate store `GetStreamRates` calls to ingesters: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/distributor/ratestore.go#L288-L309
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: pattern ring client pool: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/pattern/ring_client.go#L45-L55
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: pattern tee `Push` calls to pattern ingesters: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/pattern/tee_service.go#L306-L317 ; https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/pattern/tee_service.go#L399
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: pattern querier `Query` calls: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/pattern/ingester_querier.go#L52-L59
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: ingest-limits frontend client pool on the ingest-limits ring: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/limits/frontend/frontend.go#L68-L85
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: ingest-limits frontend `ExceedsLimits` and `UpdateRates` calls: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/limits/frontend/ring.go#L144 ; https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/limits/frontend/ring.go#L194
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: ingest-limits frontend `GetAssignedPartitions` call: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/limits/frontend/ring.go#L388
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: distributor ingest-limits-frontend client pool and ring client: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/distributor/distributor.go#L267-L278
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: distributor `ExceedsLimits` and `UpdateRates` calls on healthy frontends: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/distributor/ingest_limits.go#L39-L64
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: query frontend scheduler watchers (scheduler ring or DNS): https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/lokifrontend/frontend/v2/frontend_scheduler_worker.go#L49-L64
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: query frontend scheduler worker `FrontendLoop`: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/lokifrontend/frontend/v2/frontend_scheduler_worker.go#L208-L235
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: scheduler error forwarded by `QueryResult` to the request's frontend address: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/scheduler/scheduler.go#L553-L589
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: ruler `Rules` calls to the rulers in its ring's replication set: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/ruler/base/ruler.go#L968-L1001
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: ruler client construction: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/ruler/base/client_pool.go#L82-L100
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: compactor gRPC client (`GetDeleteRequests`, `GetCacheGenNumbers` and the job queue client): https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/compactor/client/grpc.go#L42-L146
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: cache-generation loader compactor client: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/loki/modules.go#L1212-L1231
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: compactor worker mode client at `compactor_grpc_address`: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/loki/modules.go#L1821-L1864
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: compactor job queue worker `Loop`: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/compactor/jobqueue/worker.go#L143-L148
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: index gateway client pool (ring mode, or DNS of the configured address) and its client construction: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/indexgateway/client.go#L166-L223 ; https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/indexgateway/client_pool.go#L25-L36
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: bloom gateway client (DNS-discovered addresses; `PrefetchBloomBlocks` and `FilterChunkRefs`): https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/bloomgateway/client.go#L124-L260
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: bloom builder planner address, client and `BuilderLoop`: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/bloombuild/builder/builder.go#L211-L244
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: bloom builder `NotifyBuilderShutdown` call: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/bloombuild/builder/builder.go#L132
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: stream generator distributor `Pusher` client: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/tools/stream-generator/distributor/client/client.go#L63-L98
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: stream generator ingest-limits-frontend client pool: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/tools/stream-generator/generator/service.go#L104-L114
- Loki v3.7.11 push HTTP handlers: https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/http.go#L28-L38
- Loki v3.7.11 push handler dispatch: https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/http.go#L151
- Loki v3.7.11 distributor gRPC Push: https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L552-L558
- Loki v3.7.11 distributor Kafka and ingester write flags: https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L127-L136
- Loki v3.7.11 distributor Kafka writer construction: https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L293-L308
- Loki v3.7.11 distributor Kafka dispatch: https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L860-L867
- Loki v3.7.11 distributor Kafka record production: https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L1296-L1326
- Loki v3.7.11 distributor push validation context time: https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L589-L592
- Loki v3.7.11 distributor per-entry validation call: https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L690-L695
- Loki v3.7.11 distributor duplicate-timestamp reference initialized to the first entry's timestamp: https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L686
- Loki v3.7.11 distributor duplicate-timestamp increment after validation: https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L749-L758
- Loki v3.7.11 validation context timestamp bounds: https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/validator.go#L66-L71
- Loki v3.7.11 entry timestamp validation (old and future checks): https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/validator.go#L94-L113
- Loki v3.7.11 `reject_old_samples` default: https://github.com/grafana/loki/blob/v3.7.11/pkg/validation/limits.go#L327
- Loki v3.7.11 `increment_duplicate_timestamp` default: https://github.com/grafana/loki/blob/v3.7.11/pkg/validation/limits.go#L328
- Loki v3.7.11 `reject_old_samples_max_age` and `creation_grace_period` defaults: https://github.com/grafana/loki/blob/v3.7.11/pkg/validation/limits.go#L351-L354
- Loki v3.7.11 `creation_grace_period` override getter (future meaning): https://github.com/grafana/loki/blob/v3.7.11/pkg/validation/limits.go#L751-L754
- Loki v3.7.11 `unordered_writes` default: https://github.com/grafana/loki/blob/v3.7.11/pkg/validation/limits.go#L362
- Loki v3.7.11 ingester `max_chunk_age` default: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/ingester.go#L162
- Loki v3.7.11 ingester gRPC push to its tenant instance: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/ingester.go#L1011-L1034
- Loki v3.7.11 ingester Kafka consumer factory (the ingester as pusher): https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/ingester.go#L398
- Loki v3.7.11 Kafka consumer storing the pusher it pushes into: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/kafka_consumer.go#L53-L71
- Loki v3.7.11 Kafka consumer record push into the ingester: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/kafka_consumer.go#L150-L159
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: distributor tee call, write count and ingester write skipped with ingester writes off: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/distributor/distributor.go#L839-L869
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: pattern tee added to the distributor's tee when the pattern ingester is enabled: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/loki/modules.go#L832-L854
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: distributor data-object tee, when enabled, producing streams to that tee's configured topic: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/distributor/distributor.go#L310-L329 ; https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/distributor/dataobj_tee.go#L206-L214
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: distributor module requiring the ingester's Kafka ingestion when Kafka writes are on: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/loki/modules.go#L354-L359
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: ingester partition ID, partition-ring lifecycler and partition reader: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/ingester/ingester.go#L371-L405
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: ingester partition reader started before the ingester ring lifecycler: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/ingester/ingester.go#L633-L647
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: partition reader start offset, running phase and fetch loop: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/kafka/partition/reader_service.go#L150-L209 ; https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/kafka/partition/reader_service.go#L349-L371
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: Kafka reader for its partition of the configured topic: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/kafka/partition/reader.go#L122-L151
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: Kafka reader records (tenant from the record key): https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/kafka/partition/reader.go#L216-L251
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: Kafka consumer record decode, push retries on `ErrReadOnly` and offset commit: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/ingester/kafka_consumer.go#L139-L232
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: Kafka `topic` setting (flag `kafka.topic`, empty by default) and its required check: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/kafka/config.go#L83-L87 ; https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/kafka/config.go#L118-L124
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: top-level `kafka_config`, validated when the ingester's Kafka ingestion is enabled: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/loki/loki.go#L117 ; https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/loki/loki.go#L358-L361
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: top-level `kafka_config` passed to the ingester: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/loki/modules.go#L754
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: Kafka writer client's default produce topic from its configuration: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/kafka/client/writer_client.go#L40-L49
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: vendored franz-go record topic, replaced by the client default when empty or when the client sets `DefaultProduceTopicAlways`, an option nothing outside `vendor/` uses: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/vendor/github.com/twmb/franz-go/pkg/kgo/producer.go#L536-L551
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: data-object tee topic setting, empty by default and required when the tee is enabled: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/distributor/dataobj_tee.go#L39-L54
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: Kafka record encoding with the topic, the tenant as key and a protobuf log stream as value: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/kafka/encoding.go#L45-L58 ; https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/kafka/encoding.go#L118-L131
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: data-object consumer's metastore events client on the fixed topic `loki.metastore-events`: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/dataobj/consumer/service.go#L63-L74
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: metastore event record and its field tags: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/dataobj/consumer/metastore.go#L35-L54 ; https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/dataobj/metastore/metastore.pb.go#L180-L207
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: ingest-limits topic setting, empty by default and required when ingest limits are enabled: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/limits/config.go#L101-L106 ; https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/limits/config.go#L109-L137
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: ingest-limits writer client and producer on that topic: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/limits/service.go#L97-L101 ; https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/limits/service.go#L139-L159
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: ingest-limits stream-metadata record production: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/limits/limit.go#L58-L85 ; https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/limits/producer.go#L62-L85 ; https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/limits/store.go#L211-L269
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: ingest-limits stream-metadata record field tags: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/limits/proto/limits.pb.go#L1489-L1505
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: stream generator Kafka settings registered under the `kafka` prefix: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/tools/stream-generator/generator/config.go#L60-L61 ; https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/tools/stream-generator/generator/config.go#L106
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: stream generator Kafka writer, built only in the `stream-metadata` push mode: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/tools/stream-generator/generator/service.go#L96-L102 ; https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/tools/stream-generator/generator/kafka.go#L163-L176
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: stream generator stream-metadata record production: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/tools/stream-generator/generator/kafka.go#L97-L114
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: stream metadata field tags: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/limits/proto/limits.pb.go#L1449-L1472
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: Kafka record decoding without labels, rejecting empty data: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/kafka/encoding.go#L178-L190
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: log stream type alias and its decoder's field wire-type checks: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/logproto/alias.go#L12 ; https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/push/types.go#L246-L359
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: ingester querier partition replication sets queried with minimized requests: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/querier/ingester_querier.go#L195-L205
- Loki v3.7.11 ingester instance push to streams: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/instance.go#L231-L261
- Loki v3.7.11 stream creation chunk format from the entries' minimum timestamp: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/instance.go#L316
- Loki v3.7.11 chunk format selection from the schema configuration: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/instance.go#L423-L440
- Loki v3.7.11 ingester stream push (validate, then store): https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/stream.go#L186-L247
- Loki v3.7.11 ingester stream entry validation (duplicate, rate limit, too far behind): https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/stream.go#L401-L461
- Loki v3.7.11 ingester stream store and ordered append: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/stream.go#L339-L384
- Loki v3.7.11 ordered head block append: https://github.com/grafana/loki/blob/v3.7.11/pkg/chunkenc/memchunk.go#L186-L200
- Loki v3.7.11 ordered chunk append previous-block check: https://github.com/grafana/loki/blob/v3.7.11/pkg/chunkenc/memchunk.go#L872-L874
- Loki v3.7.11 querier store and ingester flags: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/querier.go#L77-L81
- Loki v3.7.11 querier ingester interval: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/querier.go#L176-L198
- Loki v3.7.11 querier sample ingester interval: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/querier.go#L242-L261
- Loki v3.7.11 querier intervals built from its configuration: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/querier.go#L302-L304
- Loki v3.7.11 ingester querier ring and partition sets: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/ingester_querier.go#L168-L186
- Loki v3.7.11 ingester client pool with ring discovery: https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/clientpool/ingester_client_pool.go#L30-L46
- Loki v3.7.11 processor manager: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/worker/processor_manager.go#L35-L89
- Loki v3.7.11 worker watchers: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/worker/worker.go#L157-L196
- Loki v3.7.11 worker address removal and concurrency: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/worker/worker.go#L247-L295
- Loki v3.7.11 ring watcher: https://github.com/grafana/loki/blob/v3.7.11/pkg/util/ring_watcher.go#L14-L117
- Loki v3.7.11 DNS watcher: https://github.com/grafana/loki/blob/v3.7.11/pkg/util/dns_watcher.go#L30-L83
- dskit pinned DNS default port and resolver polling frequency: https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/grpcutil/dns_resolver.go#L18-L36
- Loki v3.7.11 ingester pool health-check flag (`health_check_ingesters` default true): https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/clientpool/ingester_client_pool.go#L26
- dskit pinned module initialization (dependencies before the module): https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/modules/modules.go#L116-L156
- Loki v3.7.11 querier ingester and store intervals: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/intervals.go#L9-L104
- Loki v3.7.11 ingester store lookback copied to the querier: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L530-L532
- Loki v3.7.11 ingester store lookback flag (`-1` for infinite): https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/ingester.go#L163
- Loki v3.7.11 querier store query skipped without a store interval: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/querier.go#L200-L212
- Loki v3.7.11 querier sample store query skipped without a store interval: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/querier.go#L263-L272
- Loki v3.7.11 `-1` store lookback returning no store interval: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/intervals.go#L23-L25
- Loki v3.7.11 store module shipper setup for an object-storage index: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L900-L908
- Loki v3.7.11 all-target shipper store setup applying the store lookback: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L1050-L1102
- Loki v3.7.11 store lookback check (0 becomes the minimum; nonzero rejected without the `filesystem` object store): https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L2563-L2578
- Loki v3.7.11 shipper delays, minimum store lookback and resync interval: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L2597-L2629
- Loki v3.7.11 boltdb shard period (15 minutes): https://github.com/grafana/loki/blob/v3.7.11/pkg/storage/stores/shipper/indexshipper/boltdb/table.go#L27
- Loki v3.7.11 index upload interval (1 minute): https://github.com/grafana/loki/blob/v3.7.11/pkg/storage/stores/shipper/indexshipper/shipper.go#L45
- Loki v3.7.11 active schema period and object-storage index check: https://github.com/grafana/loki/blob/v3.7.11/pkg/storage/config/schema_config.go#L345-L378
- Loki v3.7.11 store and querier module registration: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L770-L771
- Loki v3.7.11 module dependency registration: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L943-L947
- Loki v3.7.11 target-list membership check (`isTarget`): https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L387-L389
- Loki v3.7.11 ingester log query merging a store query: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/ingester.go#L1112-L1129
- Loki v3.7.11 ingester sample query merging a store query: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/ingester.go#L1185-L1201
- Loki v3.7.11 ingester store query range (`QueryStore` gate; `-1` leaves the start unchanged): https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/ingester.go#L1650-L1670
- Loki v3.7.11 querier log request validation: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/querier.go#L158-L169
- Loki v3.7.11 querier sample request validation: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/querier.go#L224-L235
- Loki v3.7.11 ingester querier log and sample calls: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/ingester_querier.go#L234-L264
- Loki v3.7.11 ingester registered as the gRPC Querier service: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L758-L763
- Loki v3.7.11 generated Querier `Query` and `QuerySample` handlers: https://github.com/grafana/loki/blob/v3.7.11/pkg/logproto/logproto.pb.go#L6166-L6193
- Loki v3.7.11 ingester log query of its tenant instance: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/ingester.go#L1103-L1110
- Loki v3.7.11 ingester sample query of its tenant instance: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/ingester.go#L1170-L1178
- Loki v3.7.11 ingester instance log query over matching streams: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/instance.go#L519-L532
- Loki v3.7.11 ingester instance sample query over matching streams: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/instance.go#L587-L610
- Loki v3.7.11 ingester index lookup at the request start: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/instance.go#L962-L975
- Loki v3.7.11 ingester stream chunk skip for log queries: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/stream.go#L588-L594
- Loki v3.7.11 ingester stream chunk skip for sample queries: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/stream.go#L635-L641
- Loki v3.7.11 ingester instance index construction (`NewMultiInvertedIndex`): https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/instance.go#L152-L163
- Loki v3.7.11 ingester stream creation adding the stream to the index: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/instance.go#L312-L314
- Loki v3.7.11 ingester stream creation by fingerprint adding the stream to the index: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/instance.go#L404-L405
- Loki v3.7.11 ingester per-period index construction and add to every built index: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/index/multi.go#L26-L73
- Loki v3.7.11 ingester per-period index lookup and period selection: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/index/multi.go#L84-L117
- Loki v3.7.11 inverted index lookup by matchers and shard: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/index/index.go#L159-L183
- Loki v3.7.11 bit-prefix index lookup by matchers and shard: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/index/bitprefix.go#L131-L169
- Loki v3.7.11 ingester stream log chunk iterator call: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/stream.go#L601-L607
- Loki v3.7.11 ingester stream sample chunk iterator call: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/stream.go#L648-L650
- Loki v3.7.11 chunk log iterator (block skip, head block, time-range filters): https://github.com/grafana/loki/blob/v3.7.11/pkg/chunkenc/memchunk.go#L1005-L1087
- Loki v3.7.11 chunk sample iterator (block skip, head block, time-range filter): https://github.com/grafana/loki/blob/v3.7.11/pkg/chunkenc/memchunk.go#L1090-L1147
- Loki v3.7.11 ordered head block log iterator bounds and entry filter: https://github.com/grafana/loki/blob/v3.7.11/pkg/chunkenc/memchunk.go#L1310-L1328
- Loki v3.7.11 ordered head block sample iterator bounds: https://github.com/grafana/loki/blob/v3.7.11/pkg/chunkenc/memchunk.go#L1380-L1397
- Loki v3.7.11 unordered head block range-tree interval and query: https://github.com/grafana/loki/blob/v3.7.11/pkg/chunkenc/unordered.go#L185-L210
- Loki v3.7.11 unordered head block construction with a one-dimension range tree: https://github.com/grafana/loki/blob/v3.7.11/pkg/chunkenc/unordered.go#L69-L75
- Loki v3.7.11 unordered head block log iterator over the range-tree query: https://github.com/grafana/loki/blob/v3.7.11/pkg/chunkenc/unordered.go#L260-L310
- Loki v3.7.11 go-datastructures v1.1.8 requirement: https://github.com/grafana/loki/blob/v3.7.11/go.mod#L19
- Loki v3.7.11 vendored go-datastructures range-tree inclusive-interval contract: https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/Workiva/go-datastructures/rangetree/interface.go#L38-L47
- Loki v3.7.11 vendored go-datastructures range-tree constructor: https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/Workiva/go-datastructures/rangetree/orderedtree.go#L259-L263
- Loki v3.7.11 vendored go-datastructures range-tree apply and Query: https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/Workiva/go-datastructures/rangetree/orderedtree.go#L180-L225
- Loki v3.7.11 vendored go-datastructures range-tree node search: https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/Workiva/go-datastructures/rangetree/ordered.go#L25-L30
- Loki v3.7.11 vendored go-datastructures range-tree bounded scan: https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/Workiva/go-datastructures/rangetree/ordered.go#L81-L98
- Loki v3.7.11 vendored go-datastructures range-tree entries pool and `NewEntries`: https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/Workiva/go-datastructures/rangetree/entries.go#L21-L45
- Loki v3.7.11 entry time-range filter: https://github.com/grafana/loki/blob/v3.7.11/pkg/iter/entry_iterator.go#L478-L509
- Loki v3.7.11 sample time-range filter: https://github.com/grafana/loki/blob/v3.7.11/pkg/iter/sample_iterator.go#L681-L716
- Loki v3.7.11 ingester log batch send: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/instance.go#L1104-L1143
- Loki v3.7.11 ingester sample batch send: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/instance.go#L1145-L1179
- Loki v3.7.11 vendored grpc-go server stream `SendMsg` (no context check; `toRPCErr` of a transport `Write` error): https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/stream.go#L1819-L1900
- Loki v3.7.11 vendored grpc-go `prepareMsg` (encoding and compression errors returned as is): https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/stream.go#L1995-L2012
- Loki v3.7.11 generated Querier `Query` and `QuerySample` server-stream `Send` methods (return `SendMsg`'s result): https://github.com/grafana/loki/blob/v3.7.11/pkg/logproto/logproto.pb.go#L6179-L6206
- Loki v3.7.11 vendored grpc-go stream interceptor chaining: https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/server.go#L1263-L1276
- Loki v3.7.11 vendored grpc-go `processRPC` (unary and streaming merged; server stream passed through any `streamWrapper`, then the interceptor chain): https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/server.go#L1292-L1517
- Loki v3.7.11 vendored grpc-go `AddGlobalServerOptions` hook (appends global server options): https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/server.go#L80-L82
- Loki v3.7.11 vendored grpc-go `NewServer` (global server options applied before the caller's): https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/server.go#L712-L719
- Loki v3.7.11 vendored grpc-go `StreamInterceptor` and `ChainStreamInterceptor` server options: https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/server.go#L504-L523
- Loki v3.7.11 vendored dskit server stream interceptors (logging, OpenTracing with a global tracer, instrumentation, configured ones, then the in-flight limiter when `GrpcMethodLimiter` is set, chained with `grpc.ChainStreamInterceptor`): https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/server/server.go#L472-L510
- Loki v3.7.11 vendored dskit `GrpcMethodLimiter` field (`yaml:"-"`): https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/server/server.go#L173
- Loki v3.7.11 vendored dskit `GRPCOptions` field (`yaml:"-"`): https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/server/server.go#L125
- Loki v3.7.11 vendored dskit server options (`GRPCOptions` appended, then any TLS credentials, before `grpc.NewServer`): https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/server/server.go#L548-L553
- Loki v3.7.11 vendored dskit logging stream interceptor (stream and error passed through): https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/middleware/grpc_logging.go#L84-L103
- Loki v3.7.11 vendored dskit instrumentation stream interceptor (stream and error passed through): https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/middleware/grpc_instrumentation.go#L57-L66
- Loki v3.7.11 vendored dskit user-header stream wrapper (replaces only `Context`): https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/middleware/grpc_auth.go#L46-L66
- Loki v3.7.11 vendored dskit in-flight limiter stream interceptor (stream and error passed through): https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/server/limits.go#L140-L150
- Loki v3.7.11 auth and gRPC recovery middleware setup: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L486-L514
- Loki v3.7.11 query-limits and ingester stream interceptors: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L2182-L2207
- Loki v3.7.11 vendored grpc-go server stream deadline timer: https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/http2_server.go#L601-L616
- Loki v3.7.11 vendored grpc-go server stream reset handling: https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/http2_server.go#L837-L842
- Loki v3.7.11 vendored grpc-go `streamContextErr` and server header write: https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/http2_server.go#L1010-L1057
- Loki v3.7.11 vendored grpc-go server transport `write` (state checks, no context check): https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/http2_server.go#L1167-L1198
- Loki v3.7.11 vendored grpc-go `ServerStream.Write` (returns its transport's `write`): https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/server_stream.go#L69-L72
- Loki v3.7.11 vendored grpc-go server stream construction (the HTTP/2 server transport set as its transport): https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/http2_server.go#L401-L406
- Loki v3.7.11 vendored grpc-go server stream context and cancel function, created with the stream: https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/http2_server.go#L535-L539
- Loki v3.7.11 vendored grpc-go server transport `Close` (streams cancelled, not marked done): https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/http2_server.go#L1300-L1323
- Loki v3.7.11 vendored grpc-go `finishStream` and `closeStream` (stream marked done, then context cancelled): https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/http2_server.go#L1346-L1391
- Loki v3.7.11 vendored grpc-go `handleStream` (stream context passed through any stats handler's `TagRPC`, then set with `SetContext`): https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/server.go#L1537-L1590
- Loki v3.7.11 vendored grpc-go `ServerStream.SetContext` (replaces the stream's context): https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/server_stream.go#L121-L125
- Loki v3.7.11 vendored grpc-go `ServeHTTP` (a separate transport on Go's own HTTP/2 server): https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/server.go#L1132-L1142
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: main and internal servers built by dskit's server constructors: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/loki/modules.go#L188 ; https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/loki/modules.go#L248
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: vendored dskit `New` and `NewWithMetrics` (both call `newServer`): https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/vendor/github.com/grafana/dskit/server/server.go#L284-L295
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: vendored dskit `grpc.NewServer` call and HTTP server whose handler wraps only the HTTP router: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/vendor/github.com/grafana/dskit/server/server.go#L534-L547
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: vendored dskit `Run` (HTTP-over-gRPC registration, then `Serve` on the gRPC listener): https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/vendor/github.com/grafana/dskit/server/server.go#L678-L683
- Loki v3.7.11 basis, item read at commit 09e6ce2 and not re-read at v3.7.11: main HTTP server handler rewrapped, with cleartext HTTP/2 enabled on that server: https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/loki/modules.go#L209-L222 ; https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/util/server/unencrypted_http2.go#L6-L14
- Loki v3.7.11 vendored grpc-go `ErrConnClosing`: https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/transport.go#L826-L828
- Loki v3.7.11 vendored grpc-go `ContextErr`: https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/transport.go#L871-L880
- Loki v3.7.11 vendored grpc-go `toRPCErr`: https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/rpc_util.go#L1127-L1155
- Loki v3.7.11 vendored grpc-go `status.FromError`: https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/status/status.go#L96-L127
- Loki v3.7.11 vendored grpc-go status `Error` type: https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/status/status.go#L205-L228
- Loki v3.7.11 vendored grpc-go write quota (`init` keeps the done channel it is given; `get` waits for quota or that channel): https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/flowcontrol.go#L44-L67
- Loki v3.7.11 vendored grpc-go server stream write quota, initialized with the done channel of the context the transport created: https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/http2_server.go#L623-L624
- Loki v3.7.11 vendored grpc-go control buffer `put` and `executeAndPut` (`ErrConnClosing` only once the buffer is closed): https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/controlbuf.go#L423-L474
- Loki v3.7.11 vendored grpc-go control buffer `finish` (closes the buffer): https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/controlbuf.go#L527-L560
- Loki v3.7.11 vendored grpc-go loopy writer `run`, which finishes the control buffer when it exits, and the server transport goroutine that runs it: https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/controlbuf.go#L661-L670 ; https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/http2_server.go#L348-L350
- Loki v3.7.11 vendored grpc-go `NewServer` stats handler (`istats.NewCombinedHandler` of the configured handlers): https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/server.go#L720-L729
- Loki v3.7.11 vendored dskit server stats handlers (otelgrpc's server handler always; the in-flight limiter when `GrpcMethodLimiter` is set; dskit's stats handler when configured): https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/server/server.go#L500-L502 ; https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/server/server.go#L508-L542
- Loki v3.7.11 vendored otelgrpc server handler `TagRPC` (a `context.WithValue` child of the extracted, span-started context): https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/contrib/instrumentation/google.golang.org/grpc/otelgrpc/stats_handler.go#L103-L163
- Loki v3.7.11 vendored dskit in-flight limiter `TagRPC` (returns its input): https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/server/limits.go#L151-L153
- Loki v3.7.11 vendored dskit stats handler `TagRPC` (a `context.WithValue` child): https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/middleware/grpc_stats.go#L65-L75
- Loki v3.7.11 vendored grpc-go `NewCombinedHandler` and combined `TagRPC` (each handler's `TagRPC` chained in order): https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/stats/stats.go#L35-L51
- Loki v3.7.11 vendored grpc-go server tap handle (its context becomes the stream's context): https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/http2_server.go#L572-L574
- Loki v3.7.11 vendored dskit in-flight limiter tap handle (a `context.WithValue` child of what `RPCCallStarting` returns): https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/server/limits.go#L63-L88
- Loki v3.7.11 vendored otelgrpc propagator extraction from incoming metadata: https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/contrib/instrumentation/google.golang.org/grpc/otelgrpc/metadata_supplier.go#L51-L60
- Loki v3.7.11 vendored OpenTelemetry global propagator (forwards to its delegate or an empty composite): https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/internal/global/propagator.go#L27-L66
- Loki v3.7.11 vendored OpenTelemetry composite propagator `Extract` (members chained in order): https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/propagation/propagation.go#L136-L141
- Loki v3.7.11 vendored OpenTelemetry TraceContext `Extract` (input or a remote span context child): https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/propagation/trace_context.go#L73-L79
- Loki v3.7.11 vendored OpenTelemetry Baggage `Extract` (input or a baggage child): https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/propagation/baggage.go#L50-L78
- Loki v3.7.11 vendored OpenTelemetry `baggage.ContextWithBaggage`: https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/baggage/context.go#L13-L16
- Loki v3.7.11 vendored OpenTelemetry internal `ContextWithList` (a `context.WithValue` child, then any set hook): https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/internal/baggage/context.go#L55-L68
- Loki v3.7.11 vendored contrib Jaeger propagator `Extract` and header parsing: https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/contrib/propagators/jaeger/jaeger_propagator.go#L74-L151
- Loki v3.7.11 vendored contrib Jaeger `withDebug` (a `context.WithValue` child): https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/contrib/propagators/jaeger/context.go#L15-L17
- Loki v3.7.11 vendored dskit `JaegerDebuggingPropagator.Extract` (input or a `context.WithValue` child): https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/tracing/otel_jaeger.go#L330-L338
- Loki v3.7.11 vendored OpenTelemetry `ContextWithSpan` and `ContextWithRemoteSpanContext` (`context.WithValue` children): https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/trace/context.go#L13-L31
- Loki v3.7.11 vendored OpenTelemetry global tracer `Start` (delegate, auto-instrumentation path or a span child): https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/internal/global/trace.go#L144-L188
- Loki v3.7.11 vendored OpenTelemetry SDK tracer `Start`: https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/sdk/trace/tracer.go#L32-L78
- Loki v3.7.11 vendored OpenTelemetry SDK span `runtimeTrace` (`runtime/trace.NewTask` when enabled): https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/sdk/trace/span.go#L844-L856
- Loki v3.7.11 vendored OpenTelemetry noop tracer `Start`: https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/trace/noop.go#L40-L47
- Loki v3.7.11 vendored OpenTelemetry `noop.Tracer.Start`: https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/trace/noop/noop.go#L54-L73
- Loki v3.7.11 vendored OpenTelemetry global tracer delegation (`SetTracerProvider` makes the installed provider the default provider's delegate, and each of its tracers takes that provider's tracer): https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/internal/global/state.go#L77-L98 ; https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/internal/global/trace.go#L59-L74 ; https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/internal/global/trace.go#L138-L139
- Loki v3.7.11 vendored grpc-go server stream metadata context (`metadata.NewIncomingContext` when the request carries metadata): https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/http2_server.go#L541-L544
- Loki v3.7.11 vendored grpc-go `metadata.NewIncomingContext` (a `context.WithValue` child): https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/metadata/metadata.go#L235-L237
- Loki v3.7.11 vendored grpc-go `contextWithServer` (a `context.WithValue` child): https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/server.go#L1792-L1794
- Loki v3.7.11 vendored grpc-go `EnableTracing` package variable (a `bool`, so `false` unless code assigns it): https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/trace.go#L31-L33
- Loki v3.7.11 vendored grpc-go `handleStream` `x/net/trace` context, added only when `EnableTracing` is true: https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/server.go#L1546-L1560
- Loki v3.7.11 vendored grpc-go `NewServer` and client `newAttemptLocked` reads of `EnableTracing`: https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/server.go#L733-L736 ; https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/stream.go#L569-L582
- Loki v3.7.11 vendored grpc-go `GRPC_GO_SERVER_GOROUTINE_LABELS` setting, read from the environment: https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/envconfig/envconfig.go#L62-L69
- Loki v3.7.11 vendored grpc-go `handleStream` `pprof.WithLabels` branch, taken only when that setting's server-method bit is set: https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/server.go#L1540-L1545
- Loki v3.7.11 vendored dskit `GRPCTapHandles` field (`yaml:"-"`): https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/server/server.go#L126
- Loki v3.7.11 vendored dskit server tap handles (`GRPCTapHandles`, then the in-flight limiter's when `GrpcMethodLimiter` is set, composed with `grpcutil.ComposeTapHandles`): https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/server/server.go#L522-L530
- Loki v3.7.11 vendored dskit `grpcutil.ComposeTapHandles` (a lone handle as is, otherwise each in order): https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/grpcutil/taphandle.go#L10-L25
- Loki v3.7.11 vendored otelgrpc default propagator and tracer provider (OpenTelemetry's global ones): https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/contrib/instrumentation/google.golang.org/grpc/otelgrpc/config.go#L77-L78
- Loki v3.7.11 `main` tracing setup (`NewOTelOrJaegerFromEnv` with no option when tracing is enabled): https://github.com/grafana/loki/blob/v3.7.11/cmd/loki/main.go#L113-L127
- Loki v3.7.11 `tracing.enabled` flag (default true): https://github.com/grafana/loki/blob/v3.7.11/pkg/tracing/config.go#L11-L13
- Loki v3.7.11 `Tracing` configuration field and its flag registration: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L126 ; https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L226
- Loki v3.7.11 vendored dskit `NewOTelOrJaegerFromEnv` (Jaeger path, OpenTelemetry path or no tracing, by environment variable): https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/tracing/otel_jaeger.go#L47-L69
- Loki v3.7.11 vendored dskit Jaeger-path tracer provider and propagator installation (`otelpyroscope` wrapper unless disabled): https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/tracing/otel_jaeger.go#L296-L307
- Loki v3.7.11 vendored dskit `NewOTelFromEnv` (OpenTelemetry-path tracer provider and propagator installation, `otelpyroscope` wrapper unless disabled): https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/tracing/otel.go#L37-L81
- Loki v3.7.11 vendored dskit `OTelPropagatorsFromEnv` (`OTEL_PROPAGATORS`, defaulting to TraceContext, Baggage, Jaeger and Jaeger debugging): https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/tracing/otel.go#L340-L369
- Loki v3.7.11 vendored dskit `server.tls-curve-preferences` flag (empty by default): https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/server/server.go#L201
- Loki v3.7.11 internal-server `internal-server.http-tls-curve-preferences` flag (empty by default): https://github.com/grafana/loki/blob/v3.7.11/pkg/server/internal_server.go#L26
- Loki v3.7.11 vendored dskit `otelSamplerFromEnv` (`OTEL_TRACES_SAMPLER` and `OTEL_TRACES_SAMPLER_ARG`, defaulting to parent-based always-sample): https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/tracing/otel.go#L299-L320
- Loki v3.7.11 vendored dskit `maybeJaegerRemoteSamplerFromEnv` (`jaeger_remote` and `parentbased_jaeger_remote` names, and the error for a missing or malformed `OTEL_TRACES_SAMPLER_ARG`): https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/tracing/otel.go#L170-L243
- Loki v3.7.11 recovery stream interceptor (built by the vendored go-grpc-middleware recovery package): https://github.com/grafana/loki/blob/v3.7.11/pkg/util/server/recovery.go#L39
- Loki v3.7.11 vendored go-grpc-middleware recovery `StreamServerInterceptor` (original stream passed to the handler; its error returned, replaced only after a panic) and `recoverFrom`: https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grpc-ecosystem/go-grpc-middleware/v2/interceptors/recovery/interceptors.go#L39-L59
- Loki v3.7.11 vendored go-grpc-middleware recovery `WithRecoveryHandler` (returns the handler's result): https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grpc-ecosystem/go-grpc-middleware/v2/interceptors/recovery/options.go#L31-L37
- Loki v3.7.11 query-tags stream interceptor and its `Context`-only wrapper: https://github.com/grafana/loki/blob/v3.7.11/pkg/util/server/grpc_query_tags.go#L66-L81
- Loki v3.7.11 HTTP-header stream interceptor: https://github.com/grafana/loki/blob/v3.7.11/pkg/util/server/grpc_headers.go#L56-L61
- Loki v3.7.11 ingestion-policy stream interceptor and its `Context`-only wrapper: https://github.com/grafana/loki/blob/v3.7.11/pkg/validation/ingestion_policies.go#L256-L312
- Loki v3.7.11 query-limits stream interceptor and its `Context`-only wrapper (a metadata parse error ends the call): https://github.com/grafana/loki/blob/v3.7.11/pkg/util/querylimits/grpc.go#L63-L122
- Loki v3.7.11 `fakeauth.SetupAuthMiddleware` stream interceptors and the fake-tenant wrapper: https://github.com/grafana/loki/blob/v3.7.11/pkg/util/fakeauth/fake_auth.go#L15-L78
- Loki v3.7.11 vendored OpenTracing stream server interceptor and its `Context`-only wrapper: https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/opentracing-contrib/go-grpc/server.go#L91-L135
- Loki v3.7.11 vendored OpenTracing interceptor options (`LogPayloads`, `IncludingSpans` and `SpanDecorator`): https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/opentracing-contrib/go-grpc/options.go#L14-L80
- Loki v3.7.11 ingester log query batch limit and send call: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/ingester.go#L1131-L1139
- Loki v3.7.11 ingester sample query send call: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/ingester.go#L1203-L1205
- Loki v3.7.11 log batch read: https://github.com/grafana/loki/blob/v3.7.11/pkg/iter/entry_iterator.go#L681-L716
- Loki v3.7.11 sample batch read: https://github.com/grafana/loki/blob/v3.7.11/pkg/iter/sample_iterator.go#L718-L753
- Loki v3.7.11 ingester querier log stream iterator: https://github.com/grafana/loki/blob/v3.7.11/pkg/iter/entry_iterator.go#L362-L388
- Loki v3.7.11 ingester querier sample stream iterator: https://github.com/grafana/loki/blob/v3.7.11/pkg/iter/sample_iterator.go#L480-L505
- Loki v3.7.11 querier log iterator merge: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/querier.go#L213-L216
- Loki v3.7.11 querier sample iterator merge: https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/querier.go#L274
- Loki v3.7.11 ingester `Wrapper` field (`yaml:"-"`): https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/ingester.go#L126-L127
- Loki v3.7.11 ingester `Wrapper` interface: https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/ingester.go#L210-L212
- Loki v3.7.11 internal-server memberlist route: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L1804-L1806
- Loki v3.7.11 compactor handler prefix on both servers: https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L1918-L1923
- [curl curl-8_14_1 custom headers (checked October 2026)](https://raw.githubusercontent.com/curl/curl/curl-8_14_1/docs/cmdline-opts/header.md).
- [curl curl-8_14_1 configuration from stdin (checked October 2026)](https://raw.githubusercontent.com/curl/curl/curl-8_14_1/docs/cmdline-opts/config.md).
- sudo SUDO_1_9_16p2 sudoers manual, secure_path (checked October 2026): https://github.com/sudo-project/sudo/blob/SUDO_1_9_16p2/docs/sudoers.man.in#L5650-L5655


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- node: node_exporter (v1.12.1)
- alert: Alertmanager (v0.34.1)
- push: Pushgateway (v1.11.3)
- jaeger: Jaeger (v2.21.0)
- loki: Loki (v3.7.11)
- jaeger-docs: Jaeger documentation (4d150659ee4ed3ccc69253ec77c368392f59e625)
- toolkit: Exporter toolkit (v0.17.1)
- security: Prometheus security model (a0d29881382ad1ea20597d34fc4229984b326576)
- tls: OpenTelemetry configtls (v1.66.0)
- basic: OpenTelemetry basicauth extension (v0.160.0)
- otel-core: OpenTelemetry Collector core (cd3455cf3a7f672208140b1ebb1581c542b2b0ed)
- jaeger-receiver: OpenTelemetry Jaeger receiver (v0.160.0)
- dskit: dskit (08fe193cb6257a1de5baac14c97dce779c698dab)
- go: Go documentation (unknown)
- curl: curl (curl-8_14_1)

Claims (full source mapping in the JSON block below):

- node-bind (REASONED; node, go): node_exporter defaults to :9100 on all interfaces; private binds are required.
- node-open (DEMONSTRATED; node): Unconfigured loopback metrics and pprof both returned 200 without credentials.
- toolkit-config (REASONED; toolkit, node, alert, push): --web.config.file enables TLS and bcrypt Basic auth across HTTP paths; the format is experimental and not every exporter uses it.
- node-tls (DEMONSTRATED; node, toolkit): Loopback HTTP returned 400; HTTPS metrics/pprof rejected absent credentials and accepted correct ones.
- toolkit-mtls (REASONED; toolkit): Use RequireAndVerifyClientCert with client_ca_file for verified clients; other client_auth_type values are called insecure by the toolkit.
- toolkit-reload (REASONED; toolkit): The toolkit rereads web configuration per request; password/certificate changes apply without restart.
- toolkit-clients (REASONED; toolkit, alert, push): Basic auth suits a few users. Guide advice: supply matching credentials/CA to scrapers, pushers and Alertmanager clients, or use client certificates/proxy login.
- alert-bind (REASONED; alert, go): Alertmanager HTTP defaults :9093; HA gossip defaults 0.0.0.0:9094 and needs both TCP and UDP.
- alert-api (DEMONSTRATED; alert, security): Loopback anonymous status, silence creation, reload and pprof succeeded; status carried wildcard CORS.
- alert-auth (DEMONSTRATED; alert, toolkit): Web configuration rejected anonymous silence creation and absent/wrong status passwords; valid status credentials succeeded.
- alert-gossip-off (DEMONSTRATED; alert): An empty --cluster.listen-address disabled both gossip socket protocols in the loopback run.
- alert-gossip-tls (REASONED; alert): HA gossip is plaintext without experimental --cluster.tls-config. Guide advice: restrict it to peers and configure server/client TLS sections.
- alert-proxy (REASONED; security, alert): Guide advice: proxy mutating routes/CORS to reduce CSRF. The Alertmanager README says to send Prometheus traffic to every Alertmanager rather than load-balancing it.
- alert-secret-files (REASONED; alert): The v0.34.1 reference types receiver credentials as secrets and offers mutually exclusive _file fields for most. Guide advice: reference per-secret files instead of inline values; sigv4 can use environment credentials or role_arn.
- push-bind (REASONED; push, security): Pushgateway defaults :9091; reachable users can forge trusted series, particularly with honor_labels.
- push-write (DEMONSTRATED; push): Anonymous loopback POST wrote a series visible on metrics; an anonymous DELETE of the group returned 202.
- push-pprof (DEMONSTRATED; push): Anonymous loopback GET /debug/pprof/ returned 200.
- push-pprof-registration (REASONED; push): The pinned source registers /debug/pprof/ outside every flag check.
- push-admin (DEMONSTRATED; push): Admin wipe defaults off; loopback PUT /api/v1/admin/wipe returned 404 without --web.enable-admin-api.
- push-lifecycle (REASONED; push): Lifecycle shutdown defaults off. Guide advice: leave --web.enable-lifecycle and the admin API disabled.
- push-auth (DEMONSTRATED; push, toolkit): With web configuration, anonymous push returned 401 and authenticated push 200.
- push-auth-scope (REASONED; push): The README says web configuration affects all HTTP endpoints: metrics, push API, admin API and web UI.
- jaeger-config (REASONED; jaeger, jaeger-docs): No --config selects in-memory all-in-one; receiver/diagnostic hosts use JAEGER_LISTEN_HOST with localhost fallback.
- jaeger-receivers (REASONED; jaeger): All-in-one maps OTLP 4317/4318, Jaeger 14250/14268 and UDP 6831/6832, Zipkin 9411 and sampling 5778/5779.
- jaeger-diagnostics (REASONED; jaeger): Health 13133, expvar 27777, zpages 27778 and metrics 8888 follow JAEGER_LISTEN_HOST.
- jaeger-loopback (DEMONSTRATED; jaeger): The overridden loopback run showed every listed receiver/diagnostic listener, including UDP, on 127.0.0.1.
- jaeger-image (REASONED; jaeger): The official image sets JAEGER_LISTEN_HOST=0.0.0.0, exposing these listeners to its interfaces and published ports.
- jaeger-query (REASONED; jaeger, jaeger-docs): Query HTTP 16686 and gRPC 16685 default wildcard independently of JAEGER_LISTEN_HOST. Guide advice: bind both explicitly.
- jaeger-mcp (REASONED; jaeger): All-in-one enables ai.mcp on the query HTTP port at /api/ai/mcp/. Guide advice: remove mcp from ai when unused.
- jaeger-open (DEMONSTRATED; jaeger): Anonymous loopback v3 services, UI and MCP initialize returned 200; removed v1 services returned 404, not proof of protection.
- jaeger-basic (DEMONSTRATED; jaeger, basic): Query basicauth/server with htpasswd rejected absent/wrong credentials on services, UI and MCP; correct credentials returned 200.
- jaeger-tls (DEMONSTRATED; jaeger, tls): Query HTTP TLS cert_file/key_file gave HTTPS 401/200 and plaintext 400; inferred wiring was tested locally and needs upgrade retesting.
- jaeger-grpc (REASONED; jaeger, jaeger-docs): Query gRPC auth exists but was not demonstrated. Guide advice: restrict it, authenticate remote collectors separately and front human UI access.
- jaeger-receiver-bind (REASONED; jaeger, jaeger-docs): The image's 0.0.0.0 puts the 13 listeners the all-in-one config binds to JAEGER_LISTEN_HOST, receivers included, on every interface without TLS or auth. Guide advice: leave it unset or private outside containers, or set every endpoint via --config or --set; each --set moves only the value it names.
- jaeger-receiver-prune (REASONED; otel-core, jaeger-receiver, jaeger): Unlisted OTLP and Jaeger receiver protocols are not served; the Jaeger receiver README lists only queue, packet, worker and buffer options for UDP Thrift. Guide advice: remove unused receivers and protocols.
- jaeger-receiver-auth (REASONED; otel-core, basic, tls, jaeger-docs): OTLP receiver HTTP/gRPC servers accept tls and auth; basicauth's README shows an OTLP HTTP authenticator; client_ca_file requires verified client certificates. Receiver wiring was not run.
- loki-listeners (REASONED; loki, dskit, go): From source reading and Go's net.Listen documentation, empty TCP listen addresses yield wildcard HTTP 3100 and gRPC 9095; IPv4/IPv6 depends on Go/OS support.
- loki-samples (REASONED; loki): Local sample uses gRPC 9096/auth_enabled false; production Docker config uses wildcard 3100/9095/auth_enabled true.
- memberlist-bind (REASONED; loki, dskit): With the memberlist store, TCP gossip defaults 0.0.0.0:7946; an empty list selects wildcard and an empty list entry is invalid.
- memberlist-label (REASONED; dskit): Cluster labels reject mismatches unless verification is disabled, but matching labels are not credentials; no SecretKey/keyring setting is wired.
- memberlist-updates (REASONED; dskit): Without TLS, reachable matching-label peers can submit KV/ring state subject to codecs/merge rules; disruption is inferred, not demonstrated.
- memberlist-tls (REASONED; dskit, go): TLS defaults off; enabled transport verifies outgoing servers but leaves incoming ClientAuth at NoClientCert, so it is not mutual peer authentication.
- memberlist-policy (REASONED; dskit): Guide advice: keep tls-insecure-skip-verify false, set expected server name as needed, bind privately and restrict trusted peers even with TLS.
- memberlist-advertise (REASONED; dskit): Advertise address/port affect discovery, not bind; absent overrides derive an address from the first bind and actual port.
- loki-tenants (REASONED; loki, dskit): From source reading, auth_enabled defaults true and requires tenant headers, not credentials; false uses fake, and tenant validation checks syntax/length only.
- loki-grpc-auth (REASONED; dskit, loki): From source reading, default dskit interceptors lack credentials; Loki has tenant exemptions; complete interceptor behaviour was not re-traced.
- loki-push-query (REASONED; loki): From source reading, reachable clients can push/query without credentials subject to tenant headers and ingest/query policies.
- loki-config (REASONED; loki): From source reading, GET /config exposes configuration without a tenant-auth wrapper.
- loki-diagnostics (REASONED; dskit): From source reading, metrics and pprof routes are registered by default without a tenant-auth wrapper.
- loki-maintenance (REASONED; loki): From source reading, ingester flush/shutdown accept GET/POST; prepare_shutdown accepts POST/GET/DELETE, without tenant-auth wrappers.
- loki-delete (REASONED; loki): Non-worker compactor deletion routes require a supported shipper index, retention and a delete-request store; tenant and deletion-policy middleware gate create/list/cancel. After tenant validation, filter-only and filter-and-delete pass, disabled gets 403 and an unrecognized mode gets 400, by source reasoning, not observed responses; admission does not establish eventual deletion.
- loki-delete-mode (REASONED; loki): In v3.7.11, validDeletionLimit parses the tenant's DeletionMode; only the exact strings disabled, filter-only and filter-and-delete parse, and DeleteEnabled is true for the latter two. TenantMiddleware returns 400 for tenant or parsing errors, 403 for disabled, otherwise invokes the handler; this is source reasoning, not observed responses.
- loki-grpc-bridge (REASONED; loki, dskit): From source reading, single-binary ingester RPC and HTTP-over-gRPC expose paths that HTTP-only TLS/proxying does not protect.
- loki-mtls (REASONED; dskit): From source reading, HTTP/gRPC TLS defaults empty and requires a cert/key pair. Guide advice: configure client CA plus RequireAndVerifyClientCert, not CA alone.
- loki-ring (REASONED; loki): This guide's single-binary overlay uses inmemory ring, loopback instance address and replication_factor 1 instead of default 3 (from source reading). Guide advice: check no gossip listener remains.
- loki-internal (REASONED; loki): From source reading, querier worker init gets server gRPC listen address/port, target flags, scheduler ring and worker config; ingester lifecycler listen port is the gRPC listen port.
- loki-internal-dials (REASONED; loki, dskit): Worker and distributor/querier ingester dial sites are traced by source reading; loopback gRPC is this guide's configuration-specific advice. Guide advice: verify advertised/dial addresses, internal worker/ingester success, any compactor calls and live reachability.
- loki-worker-init (REASONED; loki): From source reading, with frontend, scheduler, read and all targets off, InitWorkerService returns no worker if the scheduler ring and both addresses are unset. Otherwise it passes worker config and ring to NewQuerierWorker; outside that standalone case, unset ring/addresses trigger a frontend address using the gRPC port and a nonempty listen address, else 127.0.0.1.
- loki-worker-dials (REASONED; loki): From source reading, workers prefer scheduler ring, scheduler address, then frontend address; AddressAdded calls grpc.DialContext with that client's options, handing it to a processor manager. Frontend Process and scheduler QuerierLoop open on a supplied connection; scheduler results go to the message's FrontendAddress via grpc.Dial with frontend options; success unverified.
- loki-instance-port (REASONED; loki, dskit): From source reading, GetInstancePort returns a positive configured lifecycler port, else the listen port, which Loki sets to the server gRPC listen port or the bound port when that is 0; a configured common ring copies its instance_port into the lifecycler port. The advertised address is the configured address, else one chosen from the configured interfaces.
- loki-ring-kv (REASONED; dskit): From source reading, lifecyclers CAS their entry, with the advertised address, into the ring key at initialization and on heartbeat; KV backends are consul, etcd, process-wide inmemory, memberlist or multi, plus test-only mock.
- loki-ring-reads (REASONED; dskit, loki): From source reading, ring clients read then watch the ring key; distributors take per-stream write sets and queriers, outside partition-ingester queries, the healthy read set via ring.DoUntilQuorum.
- loki-client-pools (REASONED; loki, dskit): From source reading, dskit pools cache one client per address, created on first use. With health checks on (frontend pool; ingester pools by default), one failed check removes a client, as Loki sets no grace period.
- loki-client-pools-discovery (REASONED; loki, dskit): From source reading, ingester pools drop addresses missing from healthy ring entries; the frontend pool has no discovery and checks every 5s. Pooling does not establish effective addresses or successful calls.
- loki-worker-watchers (REASONED; loki, dskit): From source reading, ring watchers take the scheduler ring's key-0 Write set each lookup period and reconcile only non-empty results; DNS watchers poll at that period with no SRV name, report an IP target once and re-resolve host names, with dskit's default port 443 if none is given.
- loki-worker-managers (REASONED; loki): From source reading, addresses that the worker's ring or DNS watchers add get processor managers sharing max concurrency, at least one each; removal notifies the peer and closes the connection.
- loki-request-callers (REASONED; loki): From source reading, push HTTP handlers call PushWithResolver; outside all, write and ingester targets the distributor also registers gRPC Pusher. Kafka writes default off, ingester writes on; Kafka writes need a partition ring and produce to an active partition.
- loki-ingester-query-window (REASONED; loki): From source reading, without query_store_only, Loki queriers query ingesters for selections ending within the ingester store lookback if it is nonzero when the querier module initializes, else query_ingesters_within (0: all); a -1 lookback, documented as infinite, sends every selection to ingesters and none directly to the store.
- loki-ingester-lookback-all (REASONED; loki, dskit): From source reading, when Loki's target list includes all but none of querier, ruler, read, index-gateway or backend, and the active or next schema period uses a boltdb-shipper or TSDB index, the store module turns a configured 0 ingester store lookback into a computed minimum that replaces query_ingesters_within. Per that reading, without all, 0 stays 0.
- loki-ingester-lookback-minimum (REASONED; loki): From source reading, Loki's computed minimum ingester store lookback is the ingester's maximum chunk age plus 21 minutes (a 15-minute boltdb shard period, 1-minute index upload interval and 5-minute buffer), the index cache validity and three resync intervals of the active or next period's shipper index.
- loki-ingester-lookback-store (REASONED; loki): From source reading, Loki's query_store_max_look_back_period flag help limits it to boltdb-shipper/TSDB indexes with the filesystem object store; the all target's boltdb-shipper/TSDB store setup rejects a nonzero value with any other object store.
- loki-ingester-store-all (REASONED; loki, dskit): From source reading, when Loki's target list includes all but none of querier, ruler, read, index-gateway or backend, and the active or next schema period uses a boltdb-shipper or TSDB index, the ingester also queries the store for the log and sample selections it serves unless the lookback-adjusted start is after the selection end.
- loki-ingester-store-range (REASONED; loki): From source reading, when a Loki ingester queries the store for a log or sample selection, it moves the start of the store request up to now minus a positive store lookback, leaves it unchanged for -1 and other negative values, and skips the store query when that adjusted start is after the selection end.
- loki-ingester-lookback-bounds (REASONED; loki): From source reading, when Loki's target list includes all but none of querier, ruler, read, index-gateway or backend, its boltdb-shipper or TSDB store setup with the filesystem object store rejects a positive query_store_max_look_back_period below the computed minimum. Per that reading, the same setup passes -1 and any other negative value through calculateMaxLookBack unchanged.
- loki-querier-store-window (REASONED; loki): From source reading, when the ingester store lookback that the Loki querier module copies at initialization is positive, the querier limits its own store query to the part of a selection before now minus that lookback, querying only ingesters when the selection starts after that point. Per that reading, a copy of exactly -1 instead skips the store and sends the whole selection to ingesters.
- loki-querier-store-negative (REASONED; loki): From source reading, when the ingester store lookback the Loki querier module copies at initialization is negative but not -1, now minus that lookback lies in the future, and the querier sets the end of any store request to that point without clamping it to the selection end. Per that reading, the Loki ingester, by contrast, leaves its store request start unchanged for every negative lookback.
- loki-querier-ingester-inverted (REASONED; loki): From source reading, if a Loki selection passing request validation reaches interval construction and the querier's initialization copy of the ingester store lookback is negative but not -1 with now minus it past the selection end, the querier starts its ingester interval there, ends it at the selection end without an order check and sends it to its ingester querier unless query_store_only is set.
- loki-ingester-inverted-call (REASONED; loki): From source reading, Loki's ingester querier passes the log or sample request it receives, including an inverted interval from the querier, to each queried ingester's gRPC Query or QuerySample call. Per that reading, the ingester module registers the ingester, or a wrapper Loki-embedding Go code may set, as the Querier service whose generated handlers decode the request and call those methods.
- loki-ingester-inverted-store (REASONED; loki): From source reading, without a configured wrapper, a Loki ingester serving a log or sample request whose start is after its end makes no store query for it, whatever its store lookback: its store-request code moves a start only later, to now minus a positive lookback, and returns no store request when that adjusted start is after the end.
- loki-ingester-inverted-memory (REASONED; loki): From source reading, without a configured wrapper, a Loki ingester's in-memory log or sample query skips every chunk of each index-matched stream unless the chunk's bounds start no later than the request end and end no earlier than the request start, so for an inverted interval it keeps only chunks spanning from that end to that start.
- loki-ingester-inverted-lookup (REASONED; loki): From source reading, a Loki v3.7.11 ingester adds every stream to each index it builds, and its index lookup uses an inverted interval's start only to pick the index of the schema period containing it, for a future start the latest period starting at or before it. Per that reading, the lookup matches label matchers and shard without reading time, so the interval's order causes no lookup error.
- loki-ingester-inverted-iterators (REASONED; loki): From source reading, Loki v3.7.11's ingester stream, chunk and head-block iterators neither swap nor clamp an inverted interval: they read a chunk, block or head block only if it starts no later than the interval's end and ends no earlier than its start. Per that reading, the v3.7.11 ordered head block's log iterator drops each entry before the interval's start or at or after its end.
- loki-ingester-inverted-time-filter (REASONED; loki): From source reading, Loki v3.7.11's chunk time-range filters, used for block entries in both directions, the head block in forward log queries and all sample queries, skip entries before the start but accept one timestamped exactly at it before testing the end; in this guide's assessment, they pass only such entries for an inverted interval.
- loki-push-future-bound (REASONED; loki): From source reading, Loki v3.7.11's distributor validates each pushed entry against a time.Now() context: a timestamp strictly newer than now plus the tenant's creation_grace_period (default 10m) is rejected as too far in the future, so one exactly at that bound passes. Per that reading, reject_old_samples (default true) rejects entries older than now minus reject_old_samples_max_age (default 7d).
- loki-ingester-push-validation (REASONED; loki): From source reading, Loki v3.7.11's ingester gRPC push chain compares timestamps with stream state and schema configuration, never the clock, with no future timestamp bound. Unordered writes (default true) drop entries below the stream's highest timestamp minus half max_chunk_age (default 2h); ordered appends reject those older than the head block's newest or, head empty, the last block's maximum.
- loki-ingester-inverted-hold (REASONED; loki): Without a Loki run, in this guide's source assessment, an ingester can hold an entry dated exactly at the inverted interval's future start when the lookback's magnitude is at most creation_grace_period, on one clock, grace unchanged. For a larger magnitude a direct ingester gRPC push can; Go Kafka producers in the tree at commit 09e6ce2 add no route of their own; duplicate shifts are open.
- loki-ingester-inverted-unordered (REASONED; loki): From source reading, Loki v3.7.11's backward log queries do not time-filter a chunk's head block, and the unordered head block queries its vendored go-datastructures v1.1.8 range tree from an interval's start to one nanosecond before its end, both inclusive. For an inverted interval that query returns no entry, so the head block yields nothing.
- loki-ingester-empty-send (REASONED; loki): Per source reading, Loki v3.7.11 ingester Query or QuerySample sends one empty batch of stats and warnings for an empty error-free iterator if the context is not done, failing only on Send errors but context.Canceled, like a done stream's status error, assuming grpc-go's HTTP/2 server transport; no interceptor read wraps SendMsg. Ingester querier iterators record those, yield nothing, end cleanly.
- loki-stream-context (REASONED; loki): From source reading, Loki v3.7.11's vendored grpc-go chains stats handlers' TagRPC in order; the dskit server's TagRPC methods, the propagator Extract paths and the SDK, global and noop tracers' Start return their input or a context.WithValue descendant, outside paths named as unread. The status code of a send after a failed write-quota wait is not established.
- loki-tracing-install (REASONED; loki): From source reading, Loki v3.7.11's main calls dskit's NewOTelOrJaegerFromEnv when tracing.enabled (default true) is set. If a JAEGER_AGENT_HOST, JAEGER_ENDPOINT, JAEGER_SAMPLER_MANAGER_HOST_PORT, OTEL_TRACES_EXPORTER or OTLP endpoint variable is non-empty and setup succeeds, it installs an otelpyroscope-wrapped SDK tracer provider and a composite propagator set by OTEL_PROPAGATORS; else none.
- loki-querier-inverted-merge (REASONED; loki): From source reading, a Loki v3.7.11 querier merges the ingester querier's per-ingester iterators for a log or sample selection with the iterator of any store query it makes for that selection, which it skips when query_ingester_only is set or it builds no store interval; a log selection with only one iterator gets that iterator unmerged.
- loki-ingester-wrapper-search (REASONED; loki): From source reading, a word search for Wrapper in Loki v3.7.11's pkg, cmd and clients Go files finds only Ingester.Wrapper's declaration (no YAML key), its one-method Wrap interface and initIngester's nil check and Wrap call, besides a comment, and no vendored Go file imports Loki's ingester or loki package; nothing there sets it. Other v3.7.8 trees were not searched again.
- loki-querier-ingester-inverted-result (REASONED; loki): Source reading of Loki's querier, ingester querier and ingester query code, with no Loki run, does not establish what they return for the inverted ingester interval a negative store lookback besides -1 yields: in this guide's assessment ingesters can hold entries dated exactly at its start when the lookback's magnitude is within the grace period, on one clock, grace unchanged; no run observed it.
- loki-internal-server (REASONED; loki, dskit): From source reading, Run initializes target modules and starts them together. internal_server is off by default; when enabled it precedes Server and its HTTP listener defaults to localhost:3101.
- loki-internal-server-grpc (REASONED; loki, dskit, go): From source reading and Go's net.Listen docs, the internal server's flags and config_wrapper.go set no gRPC network, address or port, and initInternalServer passes that configuration to dskit's server.New, so unless YAML sets them, dskit opens an any-address tcp listener on an OS-chosen port carrying the HTTP bridge; not observed.
- loki-internal-routes (REASONED; loki): When enabled, the internal server's HTTP router serves routes including /ready and buildinfo and, when their modules run, /ring, /memberlist and the compactor handler prefix; these are source registrations, not observed responses.
- loki-target-modules (REASONED; loki, dskit): From source reading, write depends on the ingester, distributor and pattern ingester, read on the query frontend and querier, backend on the query scheduler, ruler, compactor, index gateway and bloom modules, and all on read's and write's modules plus the scheduler, ruler, compactor and UI. dskit runs each init once, dependencies first.
- loki-grpc-services (REASONED; loki): From source reading, Loki's init functions register gRPC services only on the main server, some only when enabled: distributor and ingester Pusher, ingester Querier and StreamData, pattern, ingest limits, frontend, scheduler, ruler, compactor, job queue, bloom gateway, index gateway and bloom planner. Only Loki's clients call their constructors in Loki v3.7.11 non-test pkg, cmd, clients or vendor.
- loki-grpc-tls (REASONED; dskit, loki): Inferred from dskit's server TLS source, gRPC TLS requires compatible TLS on every internal client; local users can reach plaintext loopback and, per Loki's authentication documentation, mTLS does not supply tenant headers.
- loki-proxy (REASONED; loki): An authenticating proxy must overwrite X-Scope-OrgID with its identity and be the only caller that can reach Loki.
- loki-store-secrets (REASONED; loki): In v3.7.11 S3 keys are plain config strings. Guide advice: prefer instance-role, ADC or managed-identity access, or -config.expand-env=true with ${VAR}; undefined variables become empty strings and expansion does not keep values out of the process.
- verify-inventory (REASONED; node, alert, push, jaeger, dskit): Guide advice: inventory every TCP/UDP listener. Wildcard defaults, all Loki listeners and off-host isolation were not observed. The inventory block exits 2 when ss is missing, else 1 for a named port on a wildcard address, else 3 when ss or awk fails on either table, else 0.
- verify-external (REASONED; security, toolkit, jaeger-docs): External 200 exposes unauthenticated HTTP; HTTPS 401 shows auth, not isolation. Guide advice: confirm connection failures and a permitted positive control.
- verify-loki (REASONED; loki, curl): A tenant-header rejection is not authentication. Guide advice: repeat with an arbitrary X-Scope-OrgID and test both families, gRPC and internal RPCs.
- verify-basic (DEMONSTRATED; node, push, alert, jaeger, toolkit): Loopback HTTPS GETs on node/Pushgateway metrics, Alertmanager status and Jaeger v3 services gave no-credential 401 and credentialed 200. The runs covered an earlier form, whose guard refusals ended with status 0 and whose results set no exit status; gate bash -n and ShellCheck passes cover the current form.
- verify-loki-mtls (REASONED; loki, dskit): Guide advice: authorized HTTP mTLS should succeed, untrusted/missing client certs fail handshake and plaintext fail. No Loki listener/TLS run occurred.
- verify-secret (REASONED; toolkit, curl): Basic-auth stdin closes argv exposure only; shell history, tracing and your own account's view of the process can still leak the password.
- verify-receiver-bind (REASONED; jaeger): Guide advice: rerun the listener inventory on the receiver host while Jaeger runs; a receiver port on a wildcard address is exposure, fixed needs every kept receiver port listed on a private address, and an inventory failure, missing port, empty listing or stopped process is inconclusive. Receiver TLS and auth are not checked. Not run.

````json
{
  "schema": 1,
  "checked": "2026-12-19",
  "documentation_checked": "2026-09",
  "body_sha256": "4594779884a315c9e00792e4959f43ffe6c7b5b1beb33a5456f6e61a32e01905",
  "components": {
    "node": {
      "name": "node_exporter",
      "basis": "v1.12.1",
      "sources": {
        "s9cc780c8cd13": "https://github.com/prometheus/node_exporter/blob/v1.12.1/README.md",
        "s896899f5a500": "https://github.com/prometheus/node_exporter/blob/v1.12.1/node_exporter.go"
      }
    },
    "alert": {
      "name": "Alertmanager",
      "basis": "v0.34.1",
      "sources": {
        "s0fd66cba968e": "https://github.com/prometheus/alertmanager/blob/v0.34.1/README.md",
        "s120d6ecf3fcd": "https://github.com/prometheus/alertmanager/blob/v0.34.1/docs/https.md",
        "s2f25ecba24e9": "https://github.com/prometheus/alertmanager/blob/v0.34.1/docs/management_api.md",
        "s2456061e2919": "https://github.com/prometheus/alertmanager/blob/v0.34.1/docs/configuration.md"
      }
    },
    "push": {
      "name": "Pushgateway",
      "basis": "v1.11.3",
      "sources": {
        "s5c9f9745f42d": "https://github.com/prometheus/pushgateway/blob/v1.11.3/README.md",
        "s17fa4021d868": "https://github.com/prometheus/pushgateway/blob/v1.11.3/main.go"
      }
    },
    "jaeger": {
      "name": "Jaeger",
      "basis": "v2.21.0",
      "sources": {
        "s5619bba2be59": "https://github.com/jaegertracing/jaeger/blob/v2.21.0/cmd/jaeger/internal/all-in-one.yaml",
        "sc6f47d82b947": "https://github.com/jaegertracing/jaeger/blob/v2.21.0/cmd/jaeger/internal/extension/jaegerquery/internal/flags.go",
        "s15354f575fde": "https://github.com/jaegertracing/jaeger/blob/v2.21.0/ports/ports.go",
        "sb0d71eec9578": "https://github.com/jaegertracing/jaeger/blob/v2.21.0/cmd/jaeger/Dockerfile",
        "s9cba9ed883db": "https://github.com/jaegertracing/jaeger/releases/tag/v2.21.0"
      }
    },
    "loki": {
      "name": "Loki",
      "basis": "v3.7.11",
      "sources": {
        "sa8ec6089a9a7": "https://github.com/grafana/loki/blob/v3.7.11/docs/sources/operations/authentication.md",
        "sa45c5164749a": "https://github.com/grafana/loki/blob/v3.7.11/docs/sources/reference/loki-http-api.md",
        "sc4fd40d9dde1": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L150-L162",
        "sdc7f07774b29": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/common/common.go",
        "s6c3b68a1ce53": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/config_wrapper.go#L162-L174",
        "s729f7bb06d23": "https://github.com/grafana/loki/blob/v3.7.11/cmd/loki/loki-local-config.yaml#L1-L16",
        "s2be7a5370d30": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L241-L269",
        "sc5aed7e6f5cb": "https://github.com/grafana/loki/blob/v3.7.11/production/docker/config/loki.yaml#L1-L8",
        "s8189d3b95aab": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L495-L509",
        "sf09301734aa9": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L209-L223",
        "s3d83cd26c988": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L389-L412",
        "s470c42aea098": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L1297-L1368",
        "sfa725237e1ca": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L533-L540",
        "s8684be216cc9": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L741-L780",
        "sa01238108b74": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L1856-L1859",
        "sd51f2055e241": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L1870-L1873",
        "sd24cefd303b5": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L1889-L1898",
        "sdea144e4f32e": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L1925-L1942",
        "scac2c3babcd3": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L561-L570",
        "se4625a159387": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L724-L730",
        "sa87b0a4306eb": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/config_wrapper.go#L193-L248",
        "sb9ce3235369d": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L363-L380",
        "sfaf9ee5d1a55": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L261-L262",
        "scf09a920d4f3": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L1120-L1128",
        "s491cc96a2b13": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L1231-L1252",
        "s3d40f2437249": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L2522-L2551",
        "s73c8bc03c662": "https://github.com/grafana/loki/blob/v3.7.11/go.mod#L55",
        "sbcf1f9428ad1": "https://github.com/grafana/loki/blob/v3.7.11/pkg/compactor/deletion/tenant_request_handler.go#L10-L34",
        "s6ec183fa7649": "https://github.com/grafana/loki/blob/v3.7.11/pkg/compactor/deletion/request_handler.go#L49-L110",
        "s692e06c30a02": "https://github.com/grafana/loki/blob/v3.7.11/pkg/compactor/deletion/request_handler.go#L134-L190",
        "s5f05896fe0c5": "https://github.com/grafana/loki/blob/v3.7.11/pkg/compactor/deletion/request_handler.go#L259-L303",
        "s6b6f9901d0c1": "https://github.com/grafana/loki/blob/v3.7.11/pkg/validation/limits.go#L450-L453",
        "s35d771fc19d9": "https://github.com/grafana/loki/blob/v3.7.11/pkg/validation/limits.go#L1128-L1132",
        "s13e31a03914d": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/worker/worker.go#L117-L182",
        "sfcee99809acf": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/worker/worker.go#L222-L245",
        "s6f03ee9b8b0c": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/worker/worker.go#L297-L310",
        "sb521c0b92e96": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/worker/frontend_processor.go#L50-L89",
        "sb5c122434b6f": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/worker/scheduler_processor.go#L88-L173",
        "s5553c624f5e1": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/worker/scheduler_processor.go#L192-L253",
        "s4cb482aa700c": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/worker/scheduler_processor.go#L255-L344",
        "s27e9bbc7a7a5": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/worker/scheduler_processor.go#L58",
        "s17c9b8f17f2b": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/client/client.go#L65-L91",
        "s2128d7373a08": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/ingester.go#L358-L365",
        "s7521eb835dd1": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/ingester_querier.go#L58-L74",
        "sdb286dae6297": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/ingester_querier.go#L187-L220",
        "s716d940be628": "https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L249-L253",
        "s65e4a11a026e": "https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L344",
        "s9e50c44bfef1": "https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L231-L236",
        "sfd1fab99278b": "https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L900-L921",
        "s5d044766292f": "https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L1216-L1231",
        "s94fb96ac0c48": "https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L879-L893",
        "s086a32b74ab6": "https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L1258-L1271",
        "s367aae54a84c": "https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L346",
        "s657611217064": "https://raw.githubusercontent.com/grafana/loki/v3.7.11/pkg/util/fakeauth/fake_auth.go",
        "sf6106ac15c47": "https://github.com/grafana/loki/blob/v3.7.11/pkg/compactor/deletion/util.go#L24-L36",
        "s5739daeb6de0": "https://github.com/grafana/loki/blob/v3.7.11/pkg/compactor/deletionmode/mode.go#L15-L24",
        "sd27233a78f55": "https://github.com/grafana/loki/blob/v3.7.11/pkg/compactor/deletionmode/mode.go#L38-L56",
        "s4668cfde4328": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/worker_service.go#L18-L42",
        "scb7acdea2faa": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/worker_service.go#L56-L112",
        "s8f9f3813b2f1": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/worker/scheduler_processor.go#L38-L60",
        "s12721a3caabb": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L225-L231",
        "s612781638c7e": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L562-L664",
        "se46ef7d85685": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L750-L761",
        "sde816b558e59": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L816-L867",
        "sb998e7573636": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L923-L941",
        "s058f782d4d5c": "https://github.com/grafana/loki/blob/v3.7.11/pkg/server/internal_server.go#L10-L34",
        "s8a98a1e6fdf9": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L246-L259",
        "s26ba79ed0e93": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L2636-L2654",
        "sed71f663adb2": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L266-L269",
        "sef78a4dda4a9": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L2674-L2677",
        "s8987556f1ffc": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L753-L813",
        "s98f2dc33802f": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L869-L921",
        "s61e610c0e2ec": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L952-L956",
        "sb1336ec4692c": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L442-L467",
        "s64b198469bb0": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L498-L518",
        "s258404cca81d": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L784-L800",
        "sed5706587624": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L1278-L1286",
        "s6001f6e6b399": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L1660-L1667",
        "s20c6826934a5": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L1944-L1956",
        "sd9aaa22bf0d3": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L1998-L2005",
        "sac4d31bc8177": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L2054-L2086",
        "s2387ca7f0830": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L2134-L2141",
        "s41934028cf37": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/ingester_querier.go#L266-L492",
        "s30d3c3b9b475": "https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/http.go#L28-L38",
        "s394d18514060": "https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/http.go#L151",
        "sa08e9fe32080": "https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L552-L558",
        "s1035ea0edccd": "https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L127-L136",
        "s54f35b5e374c": "https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L293-L308",
        "s76b9ec937540": "https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L860-L867",
        "sb128a90b8052": "https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L1296-L1326",
        "s1d8def31bf95": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/querier.go#L77-L81",
        "s2bae983beea7": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/querier.go#L176-L198",
        "se5c296c2b938": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/querier.go#L242-L261",
        "sf10d618030eb": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/querier.go#L302-L304",
        "sfefca189b241": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/ingester_querier.go#L168-L186",
        "s270ee6e22b1a": "https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/clientpool/ingester_client_pool.go#L30-L46",
        "s3cf88070db00": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/worker/processor_manager.go#L35-L89",
        "s0f2d2fd3ef93": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/worker/worker.go#L157-L196",
        "sd0bc7a714cbf": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/worker/worker.go#L247-L295",
        "sd08b10de5d90": "https://github.com/grafana/loki/blob/v3.7.11/pkg/util/ring_watcher.go#L14-L117",
        "s4ad7bd7ba06c": "https://github.com/grafana/loki/blob/v3.7.11/pkg/util/dns_watcher.go#L30-L83",
        "sb95b708fc62c": "https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/clientpool/ingester_client_pool.go#L26",
        "s5479b6058e95": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/intervals.go#L9-L104",
        "s83f7aeb48e7a": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L530-L532",
        "s325034158b92": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/ingester.go#L163",
        "s4003a858076d": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/querier.go#L200-L212",
        "sbcbf4d09b595": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/querier.go#L263-L272",
        "sb7ddc9921760": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/intervals.go#L23-L25",
        "sf6a90ff95915": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L900-L908",
        "s502380dd1dde": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L1050-L1102",
        "s2b0d7eff0ed1": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L2563-L2578",
        "s1505d6f4e2fc": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L2597-L2629",
        "s51e629fb5ecb": "https://github.com/grafana/loki/blob/v3.7.11/pkg/storage/stores/shipper/indexshipper/boltdb/table.go#L27",
        "s5a1d8c3b9bc1": "https://github.com/grafana/loki/blob/v3.7.11/pkg/storage/stores/shipper/indexshipper/shipper.go#L45",
        "s49879ed1aa66": "https://github.com/grafana/loki/blob/v3.7.11/pkg/storage/config/schema_config.go#L345-L378",
        "s8d34bfe9ce57": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L770-L771",
        "s0fc9e40becd1": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L943-L947",
        "s043509877a10": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L387-L389",
        "s29aef092ab07": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/ingester.go#L1112-L1129",
        "sabae27bea797": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/ingester.go#L1185-L1201",
        "s44ec137b8ab7": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/ingester.go#L1650-L1670",
        "saa92e6f212e6": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/querier.go#L158-L169",
        "sf40da5aaf7b1": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/querier.go#L224-L235",
        "saeab2bed9f83": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/ingester_querier.go#L234-L264",
        "sdcbb42ad9224": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L758-L763",
        "s04f58533c534": "https://github.com/grafana/loki/blob/v3.7.11/pkg/logproto/logproto.pb.go#L6166-L6193",
        "sd94111ff2569": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/ingester.go#L1103-L1110",
        "seeefd69c198b": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/ingester.go#L1170-L1178",
        "sb4fd316e36c0": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/instance.go#L519-L532",
        "sfd0af6c3132c": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/instance.go#L587-L610",
        "se6ff7120ed8c": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/instance.go#L962-L975",
        "sbc8eb42aaceb": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/stream.go#L588-L594",
        "s9ed69d17f321": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/stream.go#L635-L641",
        "sad98c8c830b6": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L1804-L1806",
        "sb6e823b2eff6": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L1918-L1923",
        "sd0e7fa5b0c20": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/instance.go#L152-L163",
        "s277a9ae630d7": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/instance.go#L312-L314",
        "s242ecd261989": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/instance.go#L404-L405",
        "s240c3bbc387e": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/index/multi.go#L26-L73",
        "s48552486d89e": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/index/multi.go#L84-L117",
        "sde8cf4b6eb15": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/index/index.go#L159-L183",
        "sc851d05fd1c8": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/index/bitprefix.go#L131-L169",
        "s3d0549dc5a75": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/stream.go#L601-L607",
        "s223865f5bf24": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/stream.go#L648-L650",
        "sfabbd27ee0f4": "https://github.com/grafana/loki/blob/v3.7.11/pkg/chunkenc/memchunk.go#L1005-L1087",
        "s355845799355": "https://github.com/grafana/loki/blob/v3.7.11/pkg/chunkenc/memchunk.go#L1090-L1147",
        "se87b686b663e": "https://github.com/grafana/loki/blob/v3.7.11/pkg/chunkenc/memchunk.go#L1310-L1328",
        "sb339152424b1": "https://github.com/grafana/loki/blob/v3.7.11/pkg/chunkenc/memchunk.go#L1380-L1397",
        "s01a007a5191b": "https://github.com/grafana/loki/blob/v3.7.11/pkg/chunkenc/unordered.go#L185-L210",
        "s1dbdb310419d": "https://github.com/grafana/loki/blob/v3.7.11/go.mod#L19",
        "s92adefd2f2e9": "https://github.com/grafana/loki/blob/v3.7.11/pkg/chunkenc/unordered.go#L69-L75",
        "s8e8eae749ae4": "https://github.com/grafana/loki/blob/v3.7.11/pkg/chunkenc/unordered.go#L260-L310",
        "s6ef61c2e8375": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/Workiva/go-datastructures/rangetree/interface.go#L38-L47",
        "s798ff69fee5f": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/Workiva/go-datastructures/rangetree/orderedtree.go#L259-L263",
        "sea4516783e6c": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/Workiva/go-datastructures/rangetree/orderedtree.go#L180-L225",
        "s5a18d00ca590": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/Workiva/go-datastructures/rangetree/ordered.go#L25-L30",
        "sa261b4aa2816": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/Workiva/go-datastructures/rangetree/ordered.go#L81-L98",
        "s5bc2b9c71d33": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/Workiva/go-datastructures/rangetree/entries.go#L21-L45",
        "s838e0b57cb31": "https://github.com/grafana/loki/blob/v3.7.11/pkg/iter/entry_iterator.go#L478-L509",
        "sfc870a4db124": "https://github.com/grafana/loki/blob/v3.7.11/pkg/iter/sample_iterator.go#L681-L716",
        "s6bf743f421e6": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/instance.go#L1104-L1143",
        "sb4f3bfc5dbe4": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/instance.go#L1145-L1179",
        "s74c3de537a34": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/ingester.go#L1131-L1139",
        "sd61f5821ae01": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/ingester.go#L1203-L1205",
        "se2991f398f42": "https://github.com/grafana/loki/blob/v3.7.11/pkg/iter/entry_iterator.go#L681-L716",
        "se07779e4cf01": "https://github.com/grafana/loki/blob/v3.7.11/pkg/iter/sample_iterator.go#L718-L753",
        "scc821253e6b9": "https://github.com/grafana/loki/blob/v3.7.11/pkg/iter/entry_iterator.go#L362-L388",
        "s5915bded7397": "https://github.com/grafana/loki/blob/v3.7.11/pkg/iter/sample_iterator.go#L480-L505",
        "s51c6935e864f": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/querier.go#L213-L216",
        "s9d90d2ad9f07": "https://github.com/grafana/loki/blob/v3.7.11/pkg/querier/querier.go#L274",
        "s83e2196c6c8d": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/ingester.go#L126-L127",
        "s032de2ef77e1": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/ingester.go#L210-L212",
        "scc7d1f273efa": "https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L589-L592",
        "s7634772b2e0d": "https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L690-L695",
        "s3fddc9e3b6bc": "https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/validator.go#L66-L71",
        "s59296c76a598": "https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/validator.go#L94-L113",
        "sa9a2bd0fa4b8": "https://github.com/grafana/loki/blob/v3.7.11/pkg/validation/limits.go#L327",
        "s2d398c565d15": "https://github.com/grafana/loki/blob/v3.7.11/pkg/validation/limits.go#L351-L354",
        "sb79ede2ee7b9": "https://github.com/grafana/loki/blob/v3.7.11/pkg/validation/limits.go#L751-L754",
        "sb7fbfe7b6995": "https://github.com/grafana/loki/blob/v3.7.11/pkg/validation/limits.go#L362",
        "sf8ac37230881": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/ingester.go#L162",
        "s7a19b909f36b": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/ingester.go#L1011-L1034",
        "sdc28b6bd4e3c": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/instance.go#L231-L261",
        "s9e42d27f0073": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/stream.go#L186-L247",
        "scb3fd4575550": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/stream.go#L401-L461",
        "sd6324cdcfb55": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/stream.go#L339-L384",
        "s1a6144f15c7c": "https://github.com/grafana/loki/blob/v3.7.11/pkg/chunkenc/memchunk.go#L186-L200",
        "s65e6d0cec914": "https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L749-L758",
        "s89760ecdbb85": "https://github.com/grafana/loki/blob/v3.7.11/pkg/distributor/distributor.go#L686",
        "sefc4ad5cad3f": "https://github.com/grafana/loki/blob/v3.7.11/pkg/validation/limits.go#L328",
        "sc1c0c82022ac": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/ingester.go#L398",
        "se3c7948d5c22": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/kafka_consumer.go#L53-L71",
        "s73d0b7a68e34": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/kafka_consumer.go#L150-L159",
        "s1a6c623da665": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/instance.go#L316",
        "s84d10b0a8753": "https://github.com/grafana/loki/blob/v3.7.11/pkg/ingester/instance.go#L423-L440",
        "s2513460f05c5": "https://github.com/grafana/loki/blob/v3.7.11/pkg/chunkenc/memchunk.go#L872-L874",
        "s518981d2b79b": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/config_wrapper.go",
        "sd2b25a792748": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/stream.go#L1819-L1900",
        "s2b3579a829de": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/stream.go#L1995-L2012",
        "s638f2545809b": "https://github.com/grafana/loki/blob/v3.7.11/pkg/logproto/logproto.pb.go#L6179-L6206",
        "sbf44e7d0259f": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/server.go#L1263-L1276",
        "sdaf459396977": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/server.go#L1292-L1517",
        "s3548f70d6175": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/server/server.go#L472-L510",
        "s798cac3c078a": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/middleware/grpc_logging.go#L84-L103",
        "sa3b0ab6d8ad8": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/middleware/grpc_instrumentation.go#L57-L66",
        "s66604e4895f1": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/middleware/grpc_auth.go#L46-L66",
        "sa8ca0fbd7fe4": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L486-L514",
        "sed6587e61620": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/modules.go#L2182-L2207",
        "s2452cb25e8cd": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/http2_server.go#L601-L616",
        "s315c7435a281": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/http2_server.go#L837-L842",
        "s80916b4f89a9": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/http2_server.go#L1010-L1057",
        "s74b584e26f6d": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/http2_server.go#L1167-L1198",
        "s0f257caf426c": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/http2_server.go#L1300-L1323",
        "s274ea9cdd60b": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/http2_server.go#L1346-L1391",
        "s075da26190fb": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/transport.go#L826-L828",
        "sa5e597387c5e": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/transport.go#L871-L880",
        "sfae39717542f": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/rpc_util.go#L1127-L1155",
        "s502faa750bed": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/status/status.go#L96-L127",
        "sbad26fb30352": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/status/status.go#L205-L228",
        "s9de64f3334dc": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/server_stream.go#L69-L72",
        "s07b3775b4896": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/http2_server.go#L401-L406",
        "s6937f23a28c4": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/server/limits.go#L140-L150",
        "s25079966221c": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/server/server.go#L173",
        "s8819615d9800": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/server.go#L80-L82",
        "s2d1dd4e12103": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/server.go#L712-L719",
        "sa1c4cec3399d": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/server.go#L504-L523",
        "sd40c0a2ba9cd": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/server/server.go#L125",
        "s199539d445f9": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/server/server.go#L548-L553",
        "sc2705694b8c1": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/ingester/client/client.go#L66-L92",
        "s34e985ffc25f": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/distributor/ratestore.go#L288-L309",
        "scdd1efa4b625": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/pattern/ring_client.go#L45-L55",
        "s9637e24d4a76": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/pattern/tee_service.go#L306-L317",
        "sfbbe8d6f0c8b": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/pattern/ingester_querier.go#L52-L59",
        "sb7905b55bf8a": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/limits/frontend/frontend.go#L68-L85",
        "sde152f1440c8": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/distributor/distributor.go#L267-L278",
        "s158db2e4f90c": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/lokifrontend/frontend/v2/frontend_scheduler_worker.go#L49-L64",
        "s5391a2d500b5": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/scheduler/scheduler.go#L553-L589",
        "s2c42813fbbc1": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/ruler/base/ruler.go#L968-L1001",
        "s19b349e08fd1": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/compactor/client/grpc.go#L42-L146",
        "s8c054d8b740d": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/indexgateway/client.go#L166-L223",
        "sfca9a77e69b1": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/bloomgateway/client.go#L124-L260",
        "s9de56a5b8b27": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/bloombuild/builder/builder.go#L211-L244",
        "s61779f8269a0": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/tools/stream-generator/distributor/client/client.go#L63-L98",
        "s1086bb06662d": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/distributor/distributor.go#L839-L869",
        "s861664803499": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/kafka/partition/reader.go#L216-L251",
        "sf9ef7591755e": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/ingester/kafka_consumer.go#L139-L232",
        "sa050ceb04cea": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/kafka/config.go#L83-L87",
        "s11d04b8a83cd": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/distributor/dataobj_tee.go#L39-L54",
        "s6e92710b6c7d": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/dataobj/consumer/service.go#L63-L74",
        "s15fcd48516e5": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/limits/producer.go#L62-L85",
        "sc6b2e0b6d26a": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/tools/stream-generator/generator/kafka.go#L97-L114",
        "s7832fbb96765": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/kafka/encoding.go#L178-L190",
        "s27e4e7b322b7": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/push/types.go#L246-L359",
        "sa05dadacc9a7": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/kafka/encoding.go#L45-L58",
        "sdfe8e95abe48": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/kafka/encoding.go#L118-L131",
        "sb999c70880c3": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/dataobj/consumer/metastore.go#L35-L54",
        "s104fbc7a699f": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/dataobj/metastore/metastore.pb.go#L180-L207",
        "s9b3d31b2b6c1": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/limits/limit.go#L58-L85",
        "sd72e6a5f3e04": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/limits/proto/limits.pb.go#L1489-L1505",
        "s9dbe31d6448e": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/limits/proto/limits.pb.go#L1449-L1472",
        "s04c8e8dc2ec3": "https://github.com/grafana/loki/blob/09e6ce2ff1bdc19763a10265b870c86f51c98655/pkg/limits/store.go#L211-L269",
        "s358e6f704f4d": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grpc-ecosystem/go-grpc-middleware/v2/interceptors/recovery/interceptors.go#L39-L59",
        "scdae321db39e": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grpc-ecosystem/go-grpc-middleware/v2/interceptors/recovery/options.go#L31-L37",
        "s16f9526e00ae": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/stats/stats.go#L35-L51",
        "s0c4603acb422": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/http2_server.go#L572-L574",
        "s7c1dd0bca549": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/server/limits.go#L63-L88",
        "s4a123d38c398": "https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/contrib/instrumentation/google.golang.org/grpc/otelgrpc/metadata_supplier.go#L51-L60",
        "s3976f2eedd5c": "https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/internal/global/propagator.go#L27-L66",
        "se0f459117965": "https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/propagation/propagation.go#L136-L141",
        "sdeb6629c6268": "https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/propagation/trace_context.go#L73-L79",
        "sb2119c1079c5": "https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/propagation/baggage.go#L50-L78",
        "sc5608504828c": "https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/baggage/context.go#L13-L16",
        "s640685ce6ca5": "https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/internal/baggage/context.go#L55-L68",
        "s7dcb07984ae9": "https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/contrib/propagators/jaeger/jaeger_propagator.go#L74-L151",
        "s5bba1b950f91": "https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/contrib/propagators/jaeger/context.go#L15-L17",
        "s1920181f3a64": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/tracing/otel_jaeger.go#L330-L338",
        "s063b901f953b": "https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/trace/context.go#L13-L31",
        "sf55fae4384ba": "https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/internal/global/trace.go#L144-L188",
        "sb2d95c070d8a": "https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/sdk/trace/tracer.go#L32-L78",
        "se6719ccd9612": "https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/sdk/trace/span.go#L844-L856",
        "sc9294d9c2990": "https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/trace/noop.go#L40-L47",
        "s5a1def9c39a9": "https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/trace/noop/noop.go#L54-L73",
        "seac567a68d9f": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/server.go#L1537-L1590",
        "s83363d47fef2": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/server_stream.go#L121-L125",
        "s82e75663b716": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/server.go#L720-L729",
        "s85bd01e0d653": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/server/server.go#L500-L502",
        "s2f8ebeb293d3": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/server/server.go#L508-L542",
        "s798766b9bfeb": "https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/contrib/instrumentation/google.golang.org/grpc/otelgrpc/stats_handler.go#L103-L163",
        "s1ccd35b821bb": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/server/limits.go#L151-L153",
        "s8bee44ecf7fc": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/middleware/grpc_stats.go#L65-L75",
        "sb6dc34d14163": "https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/internal/global/state.go#L77-L98",
        "sb89105d698be": "https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/internal/global/trace.go#L59-L74",
        "s9ce3fdcba0a9": "https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/otel/internal/global/trace.go#L138-L139",
        "s6a72b5f6ab4c": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/transport/http2_server.go#L541-L544",
        "sad7cb75d7e0a": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/metadata/metadata.go#L235-L237",
        "s554001a49bf6": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/server.go#L1792-L1794",
        "s307843d60721": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/server/server.go#L126",
        "se55ae2ab6259": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/server/server.go#L522-L530",
        "s4c947fabe91b": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/grpcutil/taphandle.go#L10-L25",
        "s32697baa4357": "https://github.com/grafana/loki/blob/v3.7.11/vendor/go.opentelemetry.io/contrib/instrumentation/google.golang.org/grpc/otelgrpc/config.go#L77-L78",
        "sf7b2c20ed969": "https://github.com/grafana/loki/blob/v3.7.11/cmd/loki/main.go#L113-L127",
        "s921f0930c4e0": "https://github.com/grafana/loki/blob/v3.7.11/pkg/tracing/config.go#L11-L13",
        "s00a6d4ab37cc": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L126",
        "sb736817acff2": "https://github.com/grafana/loki/blob/v3.7.11/pkg/loki/loki.go#L226",
        "se99349c19151": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/tracing/otel_jaeger.go#L47-L69",
        "sc70f05d807c9": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/tracing/otel_jaeger.go#L296-L307",
        "sd7ddf5963c75": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/tracing/otel.go#L37-L81",
        "s441934872c95": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/tracing/otel.go#L340-L369",
        "s547be6951b1e": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/server/server.go#L201",
        "s4be379f56845": "https://github.com/grafana/loki/blob/v3.7.11/pkg/server/internal_server.go#L26",
        "s95eaba25cc53": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/tracing/otel.go#L299-L320",
        "s0dd150b0b1d2": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/grafana/dskit/tracing/otel.go#L170-L243",
        "sb44a143e7e95": "https://github.com/grafana/loki/blob/v3.7.11/pkg/util/server/recovery.go#L39",
        "s56d4fb2a03e4": "https://github.com/grafana/loki/blob/v3.7.11/pkg/util/server/grpc_query_tags.go#L66-L81",
        "sb5e7b0f36cba": "https://github.com/grafana/loki/blob/v3.7.11/pkg/util/server/grpc_headers.go#L56-L61",
        "sfccc154352aa": "https://github.com/grafana/loki/blob/v3.7.11/pkg/validation/ingestion_policies.go#L256-L312",
        "s9542a0bf1455": "https://github.com/grafana/loki/blob/v3.7.11/pkg/util/querylimits/grpc.go#L63-L122",
        "s0fb53bd478ff": "https://github.com/grafana/loki/blob/v3.7.11/pkg/util/fakeauth/fake_auth.go#L15-L78",
        "sca8509ae09a7": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/opentracing-contrib/go-grpc/server.go#L91-L135",
        "scecd81dd3fd3": "https://github.com/grafana/loki/blob/v3.7.11/vendor/github.com/opentracing-contrib/go-grpc/options.go#L14-L80",
        "s3fdc250fe71d": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/trace.go#L31-L33",
        "sc6df28ec0beb": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/server.go#L1546-L1560",
        "s7225ffa8aedd": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/server.go#L733-L736",
        "s43a07f5562f3": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/stream.go#L569-L582",
        "sb26412dc03a9": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/internal/envconfig/envconfig.go#L62-L69",
        "s34a7eafcc69e": "https://github.com/grafana/loki/blob/v3.7.11/vendor/google.golang.org/grpc/server.go#L1540-L1545",
        "s2fb04794585e": "https://github.com/grafana/loki/blob/v3.7.11/docs/sources/shared/configuration.md",
        "s0d2fe4d0d77f": "https://github.com/grafana/loki/blob/v3.7.11/docs/sources/configure/storage.md"
      }
    },
    "jaeger-docs": {
      "name": "Jaeger documentation",
      "basis": "4d150659ee4ed3ccc69253ec77c368392f59e625",
      "sources": {
        "s2c0a96684979": "https://github.com/jaegertracing/documentation/blob/4d150659ee4ed3ccc69253ec77c368392f59e625/content/docs/v2/2.21/deployment/configuration.md",
        "s4969c5ffaa59": "https://github.com/jaegertracing/documentation/blob/4d150659ee4ed3ccc69253ec77c368392f59e625/content/docs/v2/2.21/deployment/security.md"
      }
    },
    "toolkit": {
      "name": "Exporter toolkit",
      "basis": "v0.17.1",
      "sources": {
        "sbb86207a38e5": "https://github.com/prometheus/exporter-toolkit/blob/v0.17.1/docs/web-configuration.md"
      }
    },
    "security": {
      "name": "Prometheus security model",
      "basis": "a0d29881382ad1ea20597d34fc4229984b326576",
      "sources": {
        "s3ffe42e99660": "https://github.com/prometheus/docs/blob/a0d29881382ad1ea20597d34fc4229984b326576/docs/operating/security.md"
      }
    },
    "tls": {
      "name": "OpenTelemetry configtls",
      "basis": "v1.66.0",
      "sources": {
        "s11d519172812": "https://github.com/open-telemetry/opentelemetry-collector/blob/cd3455cf3a7f672208140b1ebb1581c542b2b0ed/config/configtls/README.md"
      }
    },
    "basic": {
      "name": "OpenTelemetry basicauth extension",
      "basis": "v0.160.0",
      "sources": {
        "s881d8805b6c6": "https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/v0.160.0/extension/basicauthextension/README.md"
      }
    },
    "otel-core": {
      "name": "OpenTelemetry Collector core",
      "basis": "cd3455cf3a7f672208140b1ebb1581c542b2b0ed",
      "sources": {
        "sc9df94ffd98e": "https://github.com/open-telemetry/opentelemetry-collector/blob/cd3455cf3a7f672208140b1ebb1581c542b2b0ed/receiver/otlpreceiver/README.md",
        "s70dcb19a6836": "https://github.com/open-telemetry/opentelemetry-collector/blob/cd3455cf3a7f672208140b1ebb1581c542b2b0ed/config/confighttp/README.md",
        "s0d8d7965bf32": "https://github.com/open-telemetry/opentelemetry-collector/blob/cd3455cf3a7f672208140b1ebb1581c542b2b0ed/config/configgrpc/README.md"
      }
    },
    "jaeger-receiver": {
      "name": "OpenTelemetry Jaeger receiver",
      "basis": "v0.160.0",
      "sources": {
        "sda1e92f33ca0": "https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/v0.160.0/receiver/jaegerreceiver/README.md"
      }
    },
    "dskit": {
      "name": "dskit",
      "basis": "08fe193cb6257a1de5baac14c97dce779c698dab",
      "sources": {
        "scaf9e88615a4": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/server/server.go#L193-L217",
        "sf5a3a68e0284": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/server/server.go#L69-L78",
        "s57251120ecb2": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/server/server.go#L320-L343",
        "sb113fadcd71b": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/server/server.go#L372-L412",
        "sc112beb9b092": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/server/server.go#L428-L429",
        "s1dc3a02f6e1b": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/server/server.go#L450-L485",
        "s39c3484ea8e4": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/server/server.go#L596-L610",
        "sf8fcceebd5ae": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/server/server.go#L700-L708",
        "sa3ee4d327ae1": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/middleware/http_auth.go#L13-L23",
        "s8eb7008ed8ea": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/middleware/grpc_auth.go#L36-L57",
        "s53719762fe69": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/tenant/tenant.go#L90-L104",
        "s57c42132f9b8": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/kv/memberlist/tcp_transport.go#L41-L86",
        "scad9be7d9125": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/kv/memberlist/tcp_transport.go#L133-L197",
        "s8d43a4b0a197": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/kv/memberlist/tcp_transport.go#L394-L451",
        "s21f8a76f8ffc": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/kv/memberlist/memberlist_client.go#L263-L266",
        "sc4eeab544274": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/kv/memberlist/memberlist_client.go#L526-L596",
        "sf0a15120289b": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/crypto/tls/tls.go#L27-L64",
        "s4b082c54a3ac": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/crypto/tls/tls.go#L86-L175",
        "s25cbc32f89fc": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/kv/memberlist/memberlist_client.go#L1499-L1601",
        "s0c04972074eb": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/grpcclient/grpcclient.go#L135-L144",
        "s5f3e008d7a24": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/lifecycler.go#L189-L229",
        "s77010b082770": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/lifecycler.go#L709-L723",
        "s0ab51cdebe90": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/lifecycler.go#L778-L781",
        "s098bc66fffae": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/lifecycler.go#L541-L544",
        "sc5f2ab5e08d3": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/lifecycler.go#L681",
        "s0fd4937475c5": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/kv/memberlist/memberlist_client.go#L1847-L1942",
        "s2f4b390f26e4": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/util.go#L16-L39",
        "s43eb78cf67c0": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/lifecycler.go#L97-L100",
        "s4831b9ba985f": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/lifecycler.go#L602-L606",
        "s4a1c83e5efce": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/lifecycler.go#L697-L725",
        "s971215065ff9": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/lifecycler.go#L950-L973",
        "see56362462e0": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/kv/client.go#L137-L176",
        "sce066701e429": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/ring.go#L319-L334",
        "sf3bdc76f648f": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/ring.go#L379-L411",
        "s6b7ba236de02": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/ring.go#L497-L544",
        "sa5db623ad3e5": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/ring.go#L711-L792",
        "scd444e65cd94": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/replication_set.go#L157-L316",
        "sacd604c3d327": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/client/pool.go#L43-L49",
        "s296621422151": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/client/pool.go#L95-L165",
        "sf3d096754dd2": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/client/pool.go#L238-L318",
        "sfe6e0af3c57d": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/ring/client/ring_service_discovery.go#L9-L25",
        "s9c11c4117b10": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/grpcutil/dns_resolver.go#L76-L171",
        "s9c34946e421d": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/grpcutil/dns_resolver.go#L191-L268",
        "se164e4d75058": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/grpcutil/dns_resolver.go#L18-L36",
        "s750a54eeab83": "https://github.com/grafana/dskit/blob/08fe193cb6257a1de5baac14c97dce779c698dab/modules/modules.go#L116-L156"
      }
    },
    "go": {
      "name": "Go documentation",
      "basis": "unknown",
      "sources": {
        "sd3b3c1c431ec": "https://pkg.go.dev/crypto/tls#ClientAuthType",
        "s37204ff1b27c": "https://pkg.go.dev/net#Listen"
      }
    },
    "curl": {
      "name": "curl",
      "basis": "curl-8_14_1",
      "sources": {
        "s5e1383feef7d": "https://github.com/curl/curl/blob/curl-8_14_1/docs/cmdline-opts/write-out.md#L75-L79",
        "s3db522258e44": "https://raw.githubusercontent.com/curl/curl/curl-8_14_1/docs/cmdline-opts/header.md",
        "s82a34ee18632": "https://raw.githubusercontent.com/curl/curl/curl-8_14_1/docs/cmdline-opts/config.md"
      }
    }
  },
  "claims": {
    "node-bind": {"text": "node_exporter defaults to :9100 on all interfaces; private binds are required.", "components": ["node", "go"], "sources": ["node:s9cc780c8cd13", "node:s896899f5a500", "go:s37204ff1b27c"], "status": "REASONED"},
    "node-open": {"text": "Unconfigured loopback metrics and pprof both returned 200 without credentials.", "components": ["node"], "sources": ["node:s896899f5a500"], "status": "DEMONSTRATED", "evidence": "On a loopback run, both paths returned `200` with no credentials."},
    "toolkit-config": {"text": "--web.config.file enables TLS and bcrypt Basic auth across HTTP paths; the format is experimental and not every exporter uses it.", "components": ["toolkit", "node", "alert", "push"], "sources": ["toolkit:sbb86207a38e5", "node:s9cc780c8cd13", "alert:s120d6ecf3fcd", "push:s5c9f9745f42d"], "status": "REASONED"},
    "node-tls": {"text": "Loopback HTTP returned 400; HTTPS metrics/pprof rejected absent credentials and accepted correct ones.", "components": ["node", "toolkit"], "sources": ["node:s896899f5a500", "toolkit:sbb86207a38e5"], "status": "DEMONSTRATED", "evidence": "HTTPS without credentials got `401` on both `/metrics` and `/debug/pprof/`, and HTTPS with the right credentials got `200`."},
    "toolkit-mtls": {"text": "Use RequireAndVerifyClientCert with client_ca_file for verified clients; other client_auth_type values are called insecure by the toolkit.", "components": ["toolkit"], "sources": ["toolkit:sbb86207a38e5"], "status": "REASONED"},
    "toolkit-reload": {"text": "The toolkit rereads web configuration per request; password/certificate changes apply without restart.", "components": ["toolkit"], "sources": ["toolkit:sbb86207a38e5"], "status": "REASONED"},
    "toolkit-clients": {"text": "Basic auth suits a few users. Guide advice: supply matching credentials/CA to scrapers, pushers and Alertmanager clients, or use client certificates/proxy login.", "components": ["toolkit", "alert", "push"], "sources": ["toolkit:sbb86207a38e5", "alert:s120d6ecf3fcd", "push:s5c9f9745f42d"], "status": "REASONED"},
    "alert-bind": {"text": "Alertmanager HTTP defaults :9093; HA gossip defaults 0.0.0.0:9094 and needs both TCP and UDP.", "components": ["alert", "go"], "sources": ["alert:s0fd66cba968e", "go:s37204ff1b27c"], "status": "REASONED"},
    "alert-api": {"text": "Loopback anonymous status, silence creation, reload and pprof succeeded; status carried wildcard CORS.", "components": ["alert", "security"], "sources": ["alert:s2f25ecba24e9", "security:s3ffe42e99660"], "status": "DEMONSTRATED", "evidence": "`GET /api/v2/status` returned `200`, `POST /api/v2/silences` created a silence and returned `200`, and `POST /-/reload` returned `200`. `GET /debug/pprof/` also returned `200`."},
    "alert-auth": {"text": "Web configuration rejected anonymous silence creation and absent/wrong status passwords; valid status credentials succeeded.", "components": ["alert", "toolkit"], "sources": ["alert:s120d6ecf3fcd", "toolkit:sbb86207a38e5"], "status": "DEMONSTRATED", "evidence": "the loopback runs returned `401` to an unauthenticated silence creation and to an unauthenticated or wrong-password status read, and `200` to an authenticated status read."},
    "alert-gossip-off": {"text": "An empty --cluster.listen-address disabled both gossip socket protocols in the loopback run.", "components": ["alert"], "sources": ["alert:s0fd66cba968e"], "status": "DEMONSTRATED", "evidence": "On a loopback run with it empty, Alertmanager held no TCP or UDP socket on 9094."},
    "alert-gossip-tls": {"text": "HA gossip is plaintext without experimental --cluster.tls-config. Guide advice: restrict it to peers and configure server/client TLS sections.", "components": ["alert"], "sources": ["alert:s120d6ecf3fcd"], "status": "REASONED"},
    "alert-proxy": {"text": "Guide advice: proxy mutating routes/CORS to reduce CSRF. The Alertmanager README says to send Prometheus traffic to every Alertmanager rather than load-balancing it.", "components": ["security", "alert"], "sources": ["security:s3ffe42e99660", "alert:s0fd66cba968e"], "status": "REASONED"},
    "alert-secret-files": {"text": "The v0.34.1 reference types receiver credentials as secrets and offers mutually exclusive _file fields for most. Guide advice: reference per-secret files instead of inline values; sigv4 can use environment credentials or role_arn.", "components": ["alert"], "sources": ["alert:s2456061e2919"], "status": "REASONED"},
    "push-bind": {"text": "Pushgateway defaults :9091; reachable users can forge trusted series, particularly with honor_labels.", "components": ["push", "security"], "sources": ["push:s5c9f9745f42d", "security:s3ffe42e99660"], "status": "REASONED"},
    "push-write": {"text": "Anonymous loopback POST wrote a series visible on metrics; an anonymous DELETE of the group returned 202.", "components": ["push"], "sources": ["push:s5c9f9745f42d"], "status": "DEMONSTRATED", "evidence": "an unauthenticated `POST /metrics/job/demo` returned `200` and the series appeared on `/metrics`. An unauthenticated `DELETE` of the group returned `202`."},
    "push-pprof": {"text": "Anonymous loopback GET /debug/pprof/ returned 200.", "components": ["push"], "sources": ["push:s17fa4021d868"], "status": "DEMONSTRATED", "evidence": "it answered `200`"},
    "push-pprof-registration": {"text": "The pinned source registers /debug/pprof/ outside every flag check.", "components": ["push"], "sources": ["push:s17fa4021d868"], "status": "REASONED"},
    "push-admin": {"text": "Admin wipe defaults off; loopback PUT /api/v1/admin/wipe returned 404 without --web.enable-admin-api.", "components": ["push"], "sources": ["push:s17fa4021d868"], "status": "DEMONSTRATED", "evidence": "`PUT /api/v1/admin/wipe` returned `404` by default."},
    "push-lifecycle": {"text": "Lifecycle shutdown defaults off. Guide advice: leave --web.enable-lifecycle and the admin API disabled.", "components": ["push"], "sources": ["push:s17fa4021d868"], "status": "REASONED"},
    "push-auth": {"text": "With web configuration, anonymous push returned 401 and authenticated push 200.", "components": ["push", "toolkit"], "sources": ["push:s5c9f9745f42d", "toolkit:sbb86207a38e5"], "status": "DEMONSTRATED", "evidence": "an unauthenticated push returned `401` and an authenticated one returned `200`."},
    "push-auth-scope": {"text": "The README says web configuration affects all HTTP endpoints: metrics, push API, admin API and web UI.", "components": ["push"], "sources": ["push:s5c9f9745f42d"], "status": "REASONED"},
    "jaeger-config": {"text": "No --config selects in-memory all-in-one; receiver/diagnostic hosts use JAEGER_LISTEN_HOST with localhost fallback.", "components": ["jaeger", "jaeger-docs"], "sources": ["jaeger:s5619bba2be59", "jaeger-docs:s2c0a96684979"], "status": "REASONED"},
    "jaeger-receivers": {"text": "All-in-one maps OTLP 4317/4318, Jaeger 14250/14268 and UDP 6831/6832, Zipkin 9411 and sampling 5778/5779.", "components": ["jaeger"], "sources": ["jaeger:s5619bba2be59", "jaeger:s15354f575fde"], "status": "REASONED"},
    "jaeger-diagnostics": {"text": "Health 13133, expvar 27777, zpages 27778 and metrics 8888 follow JAEGER_LISTEN_HOST.", "components": ["jaeger"], "sources": ["jaeger:s5619bba2be59", "jaeger:s15354f575fde"], "status": "REASONED"},
    "jaeger-loopback": {"text": "The overridden loopback run showed every listed receiver/diagnostic listener, including UDP, on 127.0.0.1.", "components": ["jaeger"], "sources": ["jaeger:s5619bba2be59"], "status": "DEMONSTRATED", "evidence": "the loopback run showed each of them, UDP included, on 127.0.0.1"},
    "jaeger-image": {"text": "The official image sets JAEGER_LISTEN_HOST=0.0.0.0, exposing these listeners to its interfaces and published ports.", "components": ["jaeger"], "sources": ["jaeger:sb0d71eec9578"], "status": "REASONED"},
    "jaeger-query": {"text": "Query HTTP 16686 and gRPC 16685 default wildcard independently of JAEGER_LISTEN_HOST. Guide advice: bind both explicitly.", "components": ["jaeger", "jaeger-docs"], "sources": ["jaeger:sc6f47d82b947", "jaeger:s15354f575fde", "jaeger-docs:s2c0a96684979"], "status": "REASONED"},
    "jaeger-mcp": {"text": "All-in-one enables ai.mcp on the query HTTP port at /api/ai/mcp/. Guide advice: remove mcp from ai when unused.", "components": ["jaeger"], "sources": ["jaeger:s5619bba2be59", "jaeger:sc6f47d82b947"], "status": "REASONED"},
    "jaeger-open": {"text": "Anonymous loopback v3 services, UI and MCP initialize returned 200; removed v1 services returned 404, not proof of protection.", "components": ["jaeger"], "sources": ["jaeger:s9cba9ed883db", "jaeger:sc6f47d82b947"], "status": "DEMONSTRATED", "evidence": "`GET /api/v3/services` returned `200`, the UI at `/` returned `200`, and an MCP `initialize` POST to `/api/ai/mcp/` returned `200`."},
    "jaeger-basic": {"text": "Query basicauth/server with htpasswd rejected absent/wrong credentials on services, UI and MCP; correct credentials returned 200.", "components": ["jaeger", "basic"], "sources": ["jaeger:sc6f47d82b947", "basic:s881d8805b6c6"], "status": "DEMONSTRATED", "evidence": "`/api/v3/services`, the UI and the MCP endpoint each returned `401` without credentials and `401` with a wrong password. Each returned `200` with the right credentials."},
    "jaeger-tls": {"text": "Query HTTP TLS cert_file/key_file gave HTTPS 401/200 and plaintext 400; inferred wiring was tested locally and needs upgrade retesting.", "components": ["jaeger", "tls"], "sources": ["jaeger:sc6f47d82b947", "tls:s11d519172812"], "status": "DEMONSTRATED", "evidence": "HTTPS without credentials got `401`, HTTPS with them `200`, and plain HTTP `400`"},
    "jaeger-grpc": {"text": "Query gRPC auth exists but was not demonstrated. Guide advice: restrict it, authenticate remote collectors separately and front human UI access.", "components": ["jaeger", "jaeger-docs"], "sources": ["jaeger:sc6f47d82b947", "jaeger-docs:s4969c5ffaa59"], "status": "REASONED"},
    "jaeger-receiver-bind": {"text": "The image's 0.0.0.0 puts the 13 listeners the all-in-one config binds to JAEGER_LISTEN_HOST, receivers included, on every interface without TLS or auth. Guide advice: leave it unset or private outside containers, or set every endpoint via --config or --set; each --set moves only the value it names.", "components": ["jaeger", "jaeger-docs"], "sources": ["jaeger:sb0d71eec9578", "jaeger:s5619bba2be59", "jaeger-docs:s2c0a96684979"], "status": "REASONED"},
    "jaeger-receiver-prune": {"text": "Unlisted OTLP and Jaeger receiver protocols are not served; the Jaeger receiver README lists only queue, packet, worker and buffer options for UDP Thrift. Guide advice: remove unused receivers and protocols.", "components": ["otel-core", "jaeger-receiver", "jaeger"], "sources": ["otel-core:sc9df94ffd98e", "jaeger-receiver:sda1e92f33ca0", "jaeger:s5619bba2be59"], "status": "REASONED"},
    "jaeger-receiver-auth": {"text": "OTLP receiver HTTP/gRPC servers accept tls and auth; basicauth's README shows an OTLP HTTP authenticator; client_ca_file requires verified client certificates. Receiver wiring was not run.", "components": ["otel-core", "basic", "tls", "jaeger-docs"], "sources": ["otel-core:sc9df94ffd98e", "otel-core:s70dcb19a6836", "otel-core:s0d8d7965bf32", "basic:s881d8805b6c6", "tls:s11d519172812", "jaeger-docs:s4969c5ffaa59"], "status": "REASONED"},
    "loki-listeners": {"text": "From source reading and Go's net.Listen documentation, empty TCP listen addresses yield wildcard HTTP 3100 and gRPC 9095; IPv4/IPv6 depends on Go/OS support.", "components": ["loki", "dskit", "go"], "sources": ["loki:s2be7a5370d30", "dskit:scaf9e88615a4", "dskit:s57251120ecb2", "go:s37204ff1b27c"], "status": "REASONED"},
    "loki-samples": {"text": "Local sample uses gRPC 9096/auth_enabled false; production Docker config uses wildcard 3100/9095/auth_enabled true.", "components": ["loki"], "sources": ["loki:s729f7bb06d23", "loki:sc5aed7e6f5cb"], "status": "REASONED"},
    "memberlist-bind": {"text": "With the memberlist store, TCP gossip defaults 0.0.0.0:7946; an empty list selects wildcard and an empty list entry is invalid.", "components": ["loki", "dskit"], "sources": ["loki:s73c8bc03c662", "dskit:s57c42132f9b8", "dskit:scad9be7d9125"], "status": "REASONED"},
    "memberlist-label": {"text": "Cluster labels reject mismatches unless verification is disabled, but matching labels are not credentials; no SecretKey/keyring setting is wired.", "components": ["dskit"], "sources": ["dskit:s21f8a76f8ffc", "dskit:sc4eeab544274"], "status": "REASONED"},
    "memberlist-updates": {"text": "Without TLS, reachable matching-label peers can submit KV/ring state subject to codecs/merge rules; disruption is inferred, not demonstrated.", "components": ["dskit"], "sources": ["dskit:sc4eeab544274", "dskit:s25cbc32f89fc", "dskit:s0fd4937475c5"], "status": "REASONED"},
    "memberlist-tls": {"text": "TLS defaults off; enabled transport verifies outgoing servers but leaves incoming ClientAuth at NoClientCert, so it is not mutual peer authentication.", "components": ["dskit", "go"], "sources": ["dskit:s57c42132f9b8", "dskit:scad9be7d9125", "dskit:sf0a15120289b", "dskit:s4b082c54a3ac", "go:sd3b3c1c431ec"], "status": "REASONED"},
    "memberlist-policy": {"text": "Guide advice: keep tls-insecure-skip-verify false, set expected server name as needed, bind privately and restrict trusted peers even with TLS.", "components": ["dskit"], "sources": ["dskit:sf0a15120289b", "dskit:s4b082c54a3ac"], "status": "REASONED"},
    "memberlist-advertise": {"text": "Advertise address/port affect discovery, not bind; absent overrides derive an address from the first bind and actual port.", "components": ["dskit"], "sources": ["dskit:s8d43a4b0a197", "dskit:s21f8a76f8ffc"], "status": "REASONED"},
    "loki-tenants": {"text": "From source reading, auth_enabled defaults true and requires tenant headers, not credentials; false uses fake, and tenant validation checks syntax/length only.", "components": ["loki", "dskit"], "sources": ["loki:sc4fd40d9dde1", "loki:sf09301734aa9", "dskit:sa3ee4d327ae1", "dskit:s53719762fe69"], "status": "REASONED"},
    "loki-grpc-auth": {"text": "From source reading, default dskit interceptors lack credentials; Loki has tenant exemptions; complete interceptor behaviour was not re-traced.", "components": ["dskit", "loki"], "sources": ["dskit:s1dc3a02f6e1b", "dskit:s8eb7008ed8ea", "loki:s8189d3b95aab", "loki:s657611217064"], "status": "REASONED"},
    "loki-push-query": {"text": "From source reading, reachable clients can push/query without credentials subject to tenant headers and ingest/query policies.", "components": ["loki"], "sources": ["loki:s3d83cd26c988", "loki:s470c42aea098"], "status": "REASONED"},
    "loki-config": {"text": "From source reading, GET /config exposes configuration without a tenant-auth wrapper.", "components": ["loki"], "sources": ["loki:sfa725237e1ca", "loki:sa45c5164749a"], "status": "REASONED"},
    "loki-diagnostics": {"text": "From source reading, metrics and pprof routes are registered by default without a tenant-auth wrapper.", "components": ["dskit"], "sources": ["dskit:scaf9e88615a4", "dskit:sc112beb9b092", "dskit:s39c3484ea8e4"], "status": "REASONED"},
    "loki-maintenance": {"text": "From source reading, ingester flush/shutdown accept GET/POST; prepare_shutdown accepts POST/GET/DELETE, without tenant-auth wrappers.", "components": ["loki"], "sources": ["loki:s8684be216cc9"], "status": "REASONED"},
    "loki-delete": {"text": "Non-worker compactor deletion routes require a supported shipper index, retention and a delete-request store; tenant and deletion-policy middleware gate create/list/cancel. After tenant validation, filter-only and filter-and-delete pass, disabled gets 403 and an unrecognized mode gets 400, by source reasoning, not observed responses; admission does not establish eventual deletion.", "components": ["loki"], "sources": ["loki:sa01238108b74", "loki:sd51f2055e241", "loki:sd24cefd303b5", "loki:sdea144e4f32e", "loki:sbcf1f9428ad1", "loki:s6ec183fa7649", "loki:s692e06c30a02", "loki:s5f05896fe0c5", "loki:s6b6f9901d0c1", "loki:s35d771fc19d9", "loki:sf6106ac15c47", "loki:s5739daeb6de0", "loki:sd27233a78f55"], "status": "REASONED"},
    "loki-delete-mode": {"text": "In v3.7.11, validDeletionLimit parses the tenant's DeletionMode; only the exact strings disabled, filter-only and filter-and-delete parse, and DeleteEnabled is true for the latter two. TenantMiddleware returns 400 for tenant or parsing errors, 403 for disabled, otherwise invokes the handler; this is source reasoning, not observed responses.", "components": ["loki"], "sources": ["loki:sbcf1f9428ad1", "loki:sf6106ac15c47", "loki:s5739daeb6de0", "loki:sd27233a78f55"], "status": "REASONED"},
    "loki-grpc-bridge": {"text": "From source reading, single-binary ingester RPC and HTTP-over-gRPC expose paths that HTTP-only TLS/proxying does not protect.", "components": ["loki", "dskit"], "sources": ["loki:s8684be216cc9", "dskit:sf8fcceebd5ae"], "status": "REASONED"},
    "loki-mtls": {"text": "From source reading, HTTP/gRPC TLS defaults empty and requires a cert/key pair. Guide advice: configure client CA plus RequireAndVerifyClientCert, not CA alone.", "components": ["dskit"], "sources": ["dskit:scaf9e88615a4", "dskit:sf5a3a68e0284", "dskit:sb113fadcd71b"], "status": "REASONED"},
    "loki-ring": {"text": "This guide's single-binary overlay uses inmemory ring, loopback instance address and replication_factor 1 instead of default 3 (from source reading). Guide advice: check no gossip listener remains.", "components": ["loki"], "sources": ["loki:sdc7f07774b29", "loki:s6c3b68a1ce53", "loki:sa87b0a4306eb"], "status": "REASONED"},
    "loki-internal": {"text": "From source reading, querier worker init gets server gRPC listen address/port, target flags, scheduler ring and worker config; ingester lifecycler listen port is the gRPC listen port.", "components": ["loki"], "sources": ["loki:scac2c3babcd3", "loki:se4625a159387", "loki:s8684be216cc9"], "status": "REASONED"},
    "loki-internal-dials": {"text": "Worker and distributor/querier ingester dial sites are traced by source reading; loopback gRPC is this guide's configuration-specific advice. Guide advice: verify advertised/dial addresses, internal worker/ingester success, any compactor calls and live reachability.", "components": ["loki", "dskit"], "sources": ["loki:s65e4a11a026e", "dskit:s0ab51cdebe90", "loki:s9e50c44bfef1", "loki:sfd1fab99278b", "loki:s5d044766292f", "dskit:s098bc66fffae", "dskit:sc5f2ab5e08d3", "loki:s5553c624f5e1", "loki:s27e9bbc7a7a5", "loki:s367aae54a84c", "loki:s8684be216cc9", "loki:scac2c3babcd3", "loki:se4625a159387", "loki:sa87b0a4306eb", "loki:s6c3b68a1ce53", "loki:sb9ce3235369d", "loki:sfaf9ee5d1a55", "loki:scf09a920d4f3", "loki:s491cc96a2b13", "loki:s3d40f2437249", "loki:s13e31a03914d", "loki:sfcee99809acf", "loki:s6f03ee9b8b0c", "loki:sb521c0b92e96", "loki:sb5c122434b6f", "loki:s4cb482aa700c", "loki:s17c9b8f17f2b", "loki:s2128d7373a08", "loki:s7521eb835dd1", "loki:sdb286dae6297", "loki:s716d940be628", "loki:s94fb96ac0c48", "loki:s086a32b74ab6", "dskit:s0c04972074eb", "dskit:s5f3e008d7a24", "dskit:s77010b082770", "dskit:sc4eeab544274"], "status": "REASONED"},
    "loki-worker-init": {"text": "From source reading, with frontend, scheduler, read and all targets off, InitWorkerService returns no worker if the scheduler ring and both addresses are unset. Otherwise it passes worker config and ring to NewQuerierWorker; outside that standalone case, unset ring/addresses trigger a frontend address using the gRPC port and a nonempty listen address, else 127.0.0.1.", "components": ["loki"], "sources": ["loki:scac2c3babcd3", "loki:se4625a159387", "loki:s4668cfde4328", "loki:scb7acdea2faa"], "status": "REASONED"},
    "loki-worker-dials": {"text": "From source reading, workers prefer scheduler ring, scheduler address, then frontend address; AddressAdded calls grpc.DialContext with that client's options, handing it to a processor manager. Frontend Process and scheduler QuerierLoop open on a supplied connection; scheduler results go to the message's FrontendAddress via grpc.Dial with frontend options; success unverified.", "components": ["loki"], "sources": ["loki:s13e31a03914d", "loki:sfcee99809acf", "loki:s6f03ee9b8b0c", "loki:sb521c0b92e96", "loki:sb5c122434b6f", "loki:s5553c624f5e1", "loki:s4cb482aa700c", "loki:s27e9bbc7a7a5", "loki:s8f9f3813b2f1", "loki:s3cf88070db00"], "status": "REASONED"},
    "loki-instance-port": {"text": "From source reading, GetInstancePort returns a positive configured lifecycler port, else the listen port, which Loki sets to the server gRPC listen port or the bound port when that is 0; a configured common ring copies its instance_port into the lifecycler port. The advertised address is the configured address, else one chosen from the configured interfaces.", "components": ["loki", "dskit"], "sources": ["dskit:s2f4b390f26e4", "dskit:s43eb78cf67c0", "dskit:s5f3e008d7a24", "loki:s12721a3caabb", "loki:s8684be216cc9", "loki:sa87b0a4306eb", "loki:sde816b558e59", "dskit:s750a54eeab83"], "status": "REASONED"},
    "loki-ring-kv": {"text": "From source reading, lifecyclers CAS their entry, with the advertised address, into the ring key at initialization and on heartbeat; KV backends are consul, etcd, process-wide inmemory, memberlist or multi, plus test-only mock.", "components": ["dskit"], "sources": ["dskit:s4831b9ba985f", "dskit:s4a1c83e5efce", "dskit:s971215065ff9", "dskit:s098bc66fffae", "dskit:see56362462e0"], "status": "REASONED"},
    "loki-ring-reads": {"text": "From source reading, ring clients read then watch the ring key; distributors take per-stream write sets and queriers, outside partition-ingester queries, the healthy read set via ring.DoUntilQuorum.", "components": ["dskit", "loki"], "sources": ["dskit:sce066701e429", "dskit:sf3bdc76f648f", "dskit:s6b7ba236de02", "dskit:sa5db623ad3e5", "dskit:scd444e65cd94", "loki:s94fb96ac0c48", "loki:sdb286dae6297", "loki:sfefca189b241"], "status": "REASONED"},
    "loki-client-pools": {"text": "From source reading, dskit pools cache one client per address, created on first use. With health checks on (frontend pool; ingester pools by default), one failed check removes a client, as Loki sets no grace period.", "components": ["loki", "dskit"], "sources": ["dskit:sacd604c3d327", "dskit:s296621422151", "dskit:sf3d096754dd2", "loki:s270ee6e22b1a", "loki:s367aae54a84c", "loki:s7521eb835dd1", "loki:s8f9f3813b2f1", "loki:sb95b708fc62c"], "status": "REASONED"},
    "loki-client-pools-discovery": {"text": "From source reading, ingester pools drop addresses missing from healthy ring entries; the frontend pool has no discovery and checks every 5s. Pooling does not establish effective addresses or successful calls.", "components": ["loki", "dskit"], "sources": ["dskit:s296621422151", "dskit:sf3d096754dd2", "dskit:sfe6e0af3c57d", "loki:s270ee6e22b1a", "loki:s367aae54a84c", "loki:s7521eb835dd1", "loki:s8f9f3813b2f1"], "status": "REASONED"},
    "loki-worker-watchers": {"text": "From source reading, ring watchers take the scheduler ring's key-0 Write set each lookup period and reconcile only non-empty results; DNS watchers poll at that period with no SRV name, report an IP target once and re-resolve host names, with dskit's default port 443 if none is given.", "components": ["loki", "dskit"], "sources": ["loki:s0f2d2fd3ef93", "loki:sd08b10de5d90", "loki:s4ad7bd7ba06c", "dskit:s9c11c4117b10", "dskit:s9c34946e421d", "dskit:se164e4d75058"], "status": "REASONED"},
    "loki-worker-managers": {"text": "From source reading, addresses that the worker's ring or DNS watchers add get processor managers sharing max concurrency, at least one each; removal notifies the peer and closes the connection.", "components": ["loki"], "sources": ["loki:sfcee99809acf", "loki:s3cf88070db00", "loki:sd0bc7a714cbf", "loki:s0f2d2fd3ef93", "loki:sd08b10de5d90", "loki:s4ad7bd7ba06c"], "status": "REASONED"},
    "loki-request-callers": {"text": "From source reading, push HTTP handlers call PushWithResolver; outside all, write and ingester targets the distributor also registers gRPC Pusher. Kafka writes default off, ingester writes on; Kafka writes need a partition ring and produce to an active partition.", "components": ["loki"], "sources": ["loki:s3d83cd26c988", "loki:s30d3c3b9b475", "loki:s394d18514060", "loki:sa08e9fe32080", "loki:s1035ea0edccd", "loki:s54f35b5e374c", "loki:s76b9ec937540", "loki:sb128a90b8052"], "status": "REASONED"},
    "loki-ingester-query-window": {"text": "From source reading, without query_store_only, Loki queriers query ingesters for selections ending within the ingester store lookback if it is nonzero when the querier module initializes, else query_ingesters_within (0: all); a -1 lookback, documented as infinite, sends every selection to ingesters and none directly to the store.", "components": ["loki"], "sources": ["loki:s1d8def31bf95", "loki:s2bae983beea7", "loki:s5479b6058e95", "loki:s83f7aeb48e7a", "loki:s325034158b92", "loki:sb7ddc9921760", "loki:s4003a858076d", "loki:sbcbf4d09b595"], "status": "REASONED"},
    "loki-ingester-lookback-all": {"text": "From source reading, when Loki's target list includes all but none of querier, ruler, read, index-gateway or backend, and the active or next schema period uses a boltdb-shipper or TSDB index, the store module turns a configured 0 ingester store lookback into a computed minimum that replaces query_ingesters_within. Per that reading, without all, 0 stays 0.", "components": ["loki", "dskit"], "sources": ["loki:s49879ed1aa66", "loki:sf6a90ff95915", "loki:s502380dd1dde", "loki:s043509877a10", "loki:s2b0d7eff0ed1", "loki:s83f7aeb48e7a", "loki:sde816b558e59", "loki:s8d34bfe9ce57", "loki:s0fc9e40becd1", "loki:s612781638c7e", "dskit:s750a54eeab83"], "status": "REASONED"},
    "loki-ingester-lookback-minimum": {"text": "From source reading, Loki's computed minimum ingester store lookback is the ingester's maximum chunk age plus 21 minutes (a 15-minute boltdb shard period, 1-minute index upload interval and 5-minute buffer), the index cache validity and three resync intervals of the active or next period's shipper index.", "components": ["loki"], "sources": ["loki:s502380dd1dde", "loki:s1505d6f4e2fc", "loki:s51e629fb5ecb", "loki:s5a1d8c3b9bc1"], "status": "REASONED"},
    "loki-ingester-lookback-store": {"text": "From source reading, Loki's query_store_max_look_back_period flag help limits it to boltdb-shipper/TSDB indexes with the filesystem object store; the all target's boltdb-shipper/TSDB store setup rejects a nonzero value with any other object store.", "components": ["loki"], "sources": ["loki:s325034158b92", "loki:sf6a90ff95915", "loki:s502380dd1dde", "loki:s2b0d7eff0ed1"], "status": "REASONED"},
    "loki-ingester-store-all": {"text": "From source reading, when Loki's target list includes all but none of querier, ruler, read, index-gateway or backend, and the active or next schema period uses a boltdb-shipper or TSDB index, the ingester also queries the store for the log and sample selections it serves unless the lookback-adjusted start is after the selection end.", "components": ["loki", "dskit"], "sources": ["loki:sf6a90ff95915", "loki:s502380dd1dde", "loki:s043509877a10", "loki:s49879ed1aa66", "loki:s2b0d7eff0ed1", "loki:s29aef092ab07", "loki:sabae27bea797", "loki:s44ec137b8ab7", "loki:sde816b558e59", "dskit:s750a54eeab83", "loki:s8684be216cc9"], "status": "REASONED"},
    "loki-ingester-store-range": {"text": "From source reading, when a Loki ingester queries the store for a log or sample selection, it moves the start of the store request up to now minus a positive store lookback, leaves it unchanged for -1 and other negative values, and skips the store query when that adjusted start is after the selection end.", "components": ["loki"], "sources": ["loki:s44ec137b8ab7", "loki:s29aef092ab07", "loki:sabae27bea797"], "status": "REASONED"},
    "loki-ingester-lookback-bounds": {"text": "From source reading, when Loki's target list includes all but none of querier, ruler, read, index-gateway or backend, its boltdb-shipper or TSDB store setup with the filesystem object store rejects a positive query_store_max_look_back_period below the computed minimum. Per that reading, the same setup passes -1 and any other negative value through calculateMaxLookBack unchanged.", "components": ["loki"], "sources": ["loki:sf6a90ff95915", "loki:s502380dd1dde", "loki:s2b0d7eff0ed1"], "status": "REASONED"},
    "loki-querier-store-window": {"text": "From source reading, when the ingester store lookback that the Loki querier module copies at initialization is positive, the querier limits its own store query to the part of a selection before now minus that lookback, querying only ingesters when the selection starts after that point. Per that reading, a copy of exactly -1 instead skips the store and sends the whole selection to ingesters.", "components": ["loki"], "sources": ["loki:s83f7aeb48e7a", "loki:s5479b6058e95", "loki:s2bae983beea7", "loki:s4003a858076d", "loki:sbcbf4d09b595"], "status": "REASONED"},
    "loki-querier-store-negative": {"text": "From source reading, when the ingester store lookback the Loki querier module copies at initialization is negative but not -1, now minus that lookback lies in the future, and the querier sets the end of any store request to that point without clamping it to the selection end. Per that reading, the Loki ingester, by contrast, leaves its store request start unchanged for every negative lookback.", "components": ["loki"], "sources": ["loki:s83f7aeb48e7a", "loki:s5479b6058e95", "loki:s2bae983beea7", "loki:s4003a858076d", "loki:sbcbf4d09b595", "loki:s44ec137b8ab7"], "status": "REASONED"},
    "loki-querier-ingester-inverted": {"text": "From source reading, if a Loki selection passing request validation reaches interval construction and the querier's initialization copy of the ingester store lookback is negative but not -1 with now minus it past the selection end, the querier starts its ingester interval there, ends it at the selection end without an order check and sends it to its ingester querier unless query_store_only is set.", "components": ["loki"], "sources": ["loki:s83f7aeb48e7a", "loki:s5479b6058e95", "loki:sf10d618030eb", "loki:s2bae983beea7", "loki:se5c296c2b938", "loki:s1d8def31bf95", "loki:saa92e6f212e6", "loki:sf40da5aaf7b1"], "status": "REASONED"},
    "loki-ingester-inverted-call": {"text": "From source reading, Loki's ingester querier passes the log or sample request it receives, including an inverted interval from the querier, to each queried ingester's gRPC Query or QuerySample call. Per that reading, the ingester module registers the ingester, or a wrapper Loki-embedding Go code may set, as the Querier service whose generated handlers decode the request and call those methods.", "components": ["loki"], "sources": ["loki:s2bae983beea7", "loki:se5c296c2b938", "loki:saeab2bed9f83", "loki:sdcbb42ad9224", "loki:s04f58533c534"], "status": "REASONED"},
    "loki-ingester-inverted-store": {"text": "From source reading, without a configured wrapper, a Loki ingester serving a log or sample request whose start is after its end makes no store query for it, whatever its store lookback: its store-request code moves a start only later, to now minus a positive lookback, and returns no store request when that adjusted start is after the end.", "components": ["loki"], "sources": ["loki:s44ec137b8ab7", "loki:s29aef092ab07", "loki:sabae27bea797"], "status": "REASONED"},
    "loki-ingester-inverted-memory": {"text": "From source reading, without a configured wrapper, a Loki ingester's in-memory log or sample query skips every chunk of each index-matched stream unless the chunk's bounds start no later than the request end and end no earlier than the request start, so for an inverted interval it keeps only chunks spanning from that end to that start.", "components": ["loki"], "sources": ["loki:sd94111ff2569", "loki:seeefd69c198b", "loki:sb4fd316e36c0", "loki:sfd0af6c3132c", "loki:se6ff7120ed8c", "loki:sbc8eb42aaceb", "loki:s9ed69d17f321"], "status": "REASONED"},
    "loki-ingester-inverted-lookup": {"text": "From source reading, a Loki v3.7.11 ingester adds every stream to each index it builds, and its index lookup uses an inverted interval's start only to pick the index of the schema period containing it, for a future start the latest period starting at or before it. Per that reading, the lookup matches label matchers and shard without reading time, so the interval's order causes no lookup error.", "components": ["loki"], "sources": ["loki:sd0e7fa5b0c20", "loki:s277a9ae630d7", "loki:s242ecd261989", "loki:s240c3bbc387e", "loki:s48552486d89e", "loki:sde8cf4b6eb15", "loki:sc851d05fd1c8", "loki:se6ff7120ed8c"], "status": "REASONED"},
    "loki-ingester-inverted-iterators": {"text": "From source reading, Loki v3.7.11's ingester stream, chunk and head-block iterators neither swap nor clamp an inverted interval: they read a chunk, block or head block only if it starts no later than the interval's end and ends no earlier than its start. Per that reading, the v3.7.11 ordered head block's log iterator drops each entry before the interval's start or at or after its end.", "components": ["loki"], "sources": ["loki:s3d0549dc5a75", "loki:s223865f5bf24", "loki:sfabbd27ee0f4", "loki:s355845799355", "loki:se87b686b663e", "loki:sb339152424b1", "loki:s01a007a5191b", "loki:sbc8eb42aaceb", "loki:s9ed69d17f321"], "status": "REASONED"},
    "loki-ingester-inverted-time-filter": {"text": "From source reading, Loki v3.7.11's chunk time-range filters, used for block entries in both directions, the head block in forward log queries and all sample queries, skip entries before the start but accept one timestamped exactly at it before testing the end; in this guide's assessment, they pass only such entries for an inverted interval.", "components": ["loki"], "sources": ["loki:sfabbd27ee0f4", "loki:s355845799355", "loki:s838e0b57cb31", "loki:sfc870a4db124"], "status": "REASONED"},
    "loki-push-future-bound": {"text": "From source reading, Loki v3.7.11's distributor validates each pushed entry against a time.Now() context: a timestamp strictly newer than now plus the tenant's creation_grace_period (default 10m) is rejected as too far in the future, so one exactly at that bound passes. Per that reading, reject_old_samples (default true) rejects entries older than now minus reject_old_samples_max_age (default 7d).", "components": ["loki"], "sources": ["loki:scc7d1f273efa", "loki:s7634772b2e0d", "loki:s3fddc9e3b6bc", "loki:s59296c76a598", "loki:sa9a2bd0fa4b8", "loki:s2d398c565d15", "loki:sb79ede2ee7b9"], "status": "REASONED"},
    "loki-ingester-push-validation": {"text": "From source reading, Loki v3.7.11's ingester gRPC push chain compares timestamps with stream state and schema configuration, never the clock, with no future timestamp bound. Unordered writes (default true) drop entries below the stream's highest timestamp minus half max_chunk_age (default 2h); ordered appends reject those older than the head block's newest or, head empty, the last block's maximum.", "components": ["loki"], "sources": ["loki:s7a19b909f36b", "loki:sdc28b6bd4e3c", "loki:s9e42d27f0073", "loki:scb3fd4575550", "loki:sd6324cdcfb55", "loki:s1a6144f15c7c", "loki:s2513460f05c5", "loki:s1a6c623da665", "loki:s84d10b0a8753", "loki:sb7fbfe7b6995", "loki:sf8ac37230881"], "status": "REASONED"},
    "loki-ingester-inverted-hold": {"text": "Without a Loki run, in this guide's source assessment, an ingester can hold an entry dated exactly at the inverted interval's future start when the lookback's magnitude is at most creation_grace_period, on one clock, grace unchanged. For a larger magnitude a direct ingester gRPC push can; Go Kafka producers in the tree at commit 09e6ce2 add no route of their own; duplicate shifts are open.", "components": ["loki"], "sources": ["loki:s5479b6058e95", "loki:s59296c76a598", "loki:s3fddc9e3b6bc", "loki:s2d398c565d15", "loki:scc7d1f273efa", "loki:s7a19b909f36b", "loki:scb3fd4575550", "loki:sc1c0c82022ac", "loki:se3c7948d5c22", "loki:s73d0b7a68e34", "loki:s89760ecdbb85", "loki:s65e6d0cec914", "loki:sefc4ad5cad3f", "loki:s1086bb06662d", "loki:s861664803499", "loki:sf9ef7591755e", "loki:sa050ceb04cea", "loki:s11d04b8a83cd", "loki:s6e92710b6c7d", "loki:s15fcd48516e5", "loki:sc6b2e0b6d26a", "loki:s7832fbb96765", "loki:s27e4e7b322b7", "loki:sa05dadacc9a7", "loki:sdfe8e95abe48", "loki:sb999c70880c3", "loki:s104fbc7a699f", "loki:s9b3d31b2b6c1", "loki:sd72e6a5f3e04", "loki:s9dbe31d6448e", "loki:s04c8e8dc2ec3"], "status": "REASONED"},
    "loki-ingester-inverted-unordered": {"text": "From source reading, Loki v3.7.11's backward log queries do not time-filter a chunk's head block, and the unordered head block queries its vendored go-datastructures v1.1.8 range tree from an interval's start to one nanosecond before its end, both inclusive. For an inverted interval that query returns no entry, so the head block yields nothing.", "components": ["loki"], "sources": ["loki:sfabbd27ee0f4", "loki:s01a007a5191b", "loki:s1dbdb310419d", "loki:s92adefd2f2e9", "loki:s8e8eae749ae4", "loki:s6ef61c2e8375", "loki:s798ff69fee5f", "loki:sea4516783e6c", "loki:s5a18d00ca590", "loki:sa261b4aa2816", "loki:s5bc2b9c71d33"], "status": "REASONED"},
    "loki-ingester-empty-send": {"text": "Per source reading, Loki v3.7.11 ingester Query or QuerySample sends one empty batch of stats and warnings for an empty error-free iterator if the context is not done, failing only on Send errors but context.Canceled, like a done stream's status error, assuming grpc-go's HTTP/2 server transport; no interceptor read wraps SendMsg. Ingester querier iterators record those, yield nothing, end cleanly.", "components": ["loki"], "sources": ["loki:s358e6f704f4d", "loki:scdae321db39e", "loki:s6bf743f421e6", "loki:sb4f3bfc5dbe4", "loki:s74c3de537a34", "loki:sd61f5821ae01", "loki:se2991f398f42", "loki:se07779e4cf01", "loki:scc821253e6b9", "loki:s5915bded7397", "loki:saeab2bed9f83", "loki:sd2b25a792748", "loki:s2b3579a829de", "loki:s98f2dc33802f", "loki:s638f2545809b", "loki:sbf44e7d0259f", "loki:sdaf459396977", "loki:s3548f70d6175", "loki:s798cac3c078a", "loki:sa3b0ab6d8ad8", "loki:s66604e4895f1", "loki:sa8ca0fbd7fe4", "loki:sed6587e61620", "loki:s2452cb25e8cd", "loki:s315c7435a281", "loki:s80916b4f89a9", "loki:s74b584e26f6d", "loki:s0f257caf426c", "loki:s274ea9cdd60b", "loki:s075da26190fb", "loki:sa5e597387c5e", "loki:sfae39717542f", "loki:s502faa750bed", "loki:sbad26fb30352", "loki:s9de64f3334dc", "loki:s07b3775b4896", "loki:s6937f23a28c4", "loki:s25079966221c", "loki:s8819615d9800", "loki:s2d1dd4e12103", "loki:sa1c4cec3399d", "loki:sd40c0a2ba9cd", "loki:s199539d445f9", "loki:sb44a143e7e95", "loki:s56d4fb2a03e4", "loki:sb5e7b0f36cba", "loki:sfccc154352aa", "loki:s9542a0bf1455", "loki:s0fb53bd478ff", "loki:sca8509ae09a7", "loki:scecd81dd3fd3"], "status": "REASONED"},
    "loki-stream-context": {"text": "From source reading, Loki v3.7.11's vendored grpc-go chains stats handlers' TagRPC in order; the dskit server's TagRPC methods, the propagator Extract paths and the SDK, global and noop tracers' Start return their input or a context.WithValue descendant, outside paths named as unread. The status code of a send after a failed write-quota wait is not established.", "components": ["loki"], "sources": ["loki:s16f9526e00ae", "loki:s0c4603acb422", "loki:s7c1dd0bca549", "loki:s4a123d38c398", "loki:s3976f2eedd5c", "loki:se0f459117965", "loki:sdeb6629c6268", "loki:sb2119c1079c5", "loki:sc5608504828c", "loki:s640685ce6ca5", "loki:s7dcb07984ae9", "loki:s5bba1b950f91", "loki:s1920181f3a64", "loki:s063b901f953b", "loki:sf55fae4384ba", "loki:sb2d95c070d8a", "loki:se6719ccd9612", "loki:sc9294d9c2990", "loki:s5a1def9c39a9", "loki:seac567a68d9f", "loki:s83363d47fef2", "loki:s82e75663b716", "loki:s85bd01e0d653", "loki:s2f8ebeb293d3", "loki:s798766b9bfeb", "loki:s1ccd35b821bb", "loki:s8bee44ecf7fc", "loki:sb6dc34d14163", "loki:sb89105d698be", "loki:s9ce3fdcba0a9", "loki:s6a72b5f6ab4c", "loki:sad7cb75d7e0a", "loki:s554001a49bf6", "loki:s307843d60721", "loki:se55ae2ab6259", "loki:s4c947fabe91b", "loki:s32697baa4357", "loki:s3fdc250fe71d", "loki:sc6df28ec0beb", "loki:s7225ffa8aedd", "loki:s43a07f5562f3", "loki:sb26412dc03a9", "loki:s34a7eafcc69e"], "status": "REASONED"},
    "loki-tracing-install": {"text": "From source reading, Loki v3.7.11's main calls dskit's NewOTelOrJaegerFromEnv when tracing.enabled (default true) is set. If a JAEGER_AGENT_HOST, JAEGER_ENDPOINT, JAEGER_SAMPLER_MANAGER_HOST_PORT, OTEL_TRACES_EXPORTER or OTLP endpoint variable is non-empty and setup succeeds, it installs an otelpyroscope-wrapped SDK tracer provider and a composite propagator set by OTEL_PROPAGATORS; else none.", "components": ["loki"], "sources": ["loki:sf7b2c20ed969", "loki:s921f0930c4e0", "loki:s00a6d4ab37cc", "loki:sb736817acff2", "loki:se99349c19151", "loki:sc70f05d807c9", "loki:sd7ddf5963c75", "loki:s441934872c95", "loki:s32697baa4357"], "status": "REASONED"},
    "loki-querier-inverted-merge": {"text": "From source reading, a Loki v3.7.11 querier merges the ingester querier's per-ingester iterators for a log or sample selection with the iterator of any store query it makes for that selection, which it skips when query_ingester_only is set or it builds no store interval; a log selection with only one iterator gets that iterator unmerged.", "components": ["loki"], "sources": ["loki:s1d8def31bf95", "loki:s2bae983beea7", "loki:s4003a858076d", "loki:s51c6935e864f", "loki:se5c296c2b938", "loki:sbcbf4d09b595", "loki:s9d90d2ad9f07", "loki:saeab2bed9f83", "loki:s5479b6058e95"], "status": "REASONED"},
    "loki-ingester-wrapper-search": {"text": "From source reading, a word search for Wrapper in Loki v3.7.11's pkg, cmd and clients Go files finds only Ingester.Wrapper's declaration (no YAML key), its one-method Wrap interface and initIngester's nil check and Wrap call, besides a comment, and no vendored Go file imports Loki's ingester or loki package; nothing there sets it. Other v3.7.8 trees were not searched again.", "components": ["loki"], "sources": ["loki:s83e2196c6c8d", "loki:s032de2ef77e1", "loki:sdcbb42ad9224"], "status": "REASONED"},
    "loki-querier-ingester-inverted-result": {"text": "Source reading of Loki's querier, ingester querier and ingester query code, with no Loki run, does not establish what they return for the inverted ingester interval a negative store lookback besides -1 yields: in this guide's assessment ingesters can hold entries dated exactly at its start when the lookback's magnitude is within the grace period, on one clock, grace unchanged; no run observed it.", "components": ["loki"], "sources": ["loki:s5479b6058e95", "loki:s2bae983beea7", "loki:se5c296c2b938", "loki:saeab2bed9f83", "loki:se6ff7120ed8c", "loki:sbc8eb42aaceb", "loki:s9ed69d17f321", "loki:sfabbd27ee0f4", "loki:s01a007a5191b", "loki:s1dbdb310419d", "loki:scc7d1f273efa", "loki:s59296c76a598", "loki:s2d398c565d15"], "status": "REASONED"},
    "loki-internal-server": {"text": "From source reading, Run initializes target modules and starts them together. internal_server is off by default; when enabled it precedes Server and its HTTP listener defaults to localhost:3101.", "components": ["loki", "dskit"], "sources": ["loki:s612781638c7e", "loki:se46ef7d85685", "loki:sde816b558e59", "loki:sb998e7573636", "loki:s058f782d4d5c", "loki:s2be7a5370d30", "loki:s8a98a1e6fdf9", "loki:sed71f663adb2", "dskit:s57251120ecb2"], "status": "REASONED"},
    "loki-internal-server-grpc": {"text": "From source reading and Go's net.Listen docs, the internal server's flags and config_wrapper.go set no gRPC network, address or port, and initInternalServer passes that configuration to dskit's server.New, so unless YAML sets them, dskit opens an any-address tcp listener on an OS-chosen port carrying the HTTP bridge; not observed.", "components": ["loki", "dskit", "go"], "sources": ["loki:se46ef7d85685", "loki:s058f782d4d5c", "loki:s2be7a5370d30", "loki:s8a98a1e6fdf9", "loki:sef78a4dda4a9", "loki:s26ba79ed0e93", "loki:s518981d2b79b", "dskit:s57251120ecb2", "dskit:sf8fcceebd5ae", "go:s37204ff1b27c"], "status": "REASONED"},
    "loki-internal-routes": {"text": "When enabled, the internal server's HTTP router serves routes including /ready and buildinfo and, when their modules run, /ring, /memberlist and the compactor handler prefix; these are source registrations, not observed responses.", "components": ["loki"], "sources": ["loki:s612781638c7e", "loki:sed71f663adb2", "loki:sad98c8c830b6", "loki:sb6e823b2eff6"], "status": "REASONED"},
    "loki-target-modules": {"text": "From source reading, write depends on the ingester, distributor and pattern ingester, read on the query frontend and querier, backend on the query scheduler, ruler, compactor, index gateway and bloom modules, and all on read's and write's modules plus the scheduler, ruler, compactor and UI. dskit runs each init once, dependencies first.", "components": ["loki", "dskit"], "sources": ["loki:s8987556f1ffc", "loki:sde816b558e59", "loki:s98f2dc33802f", "loki:s61e610c0e2ec", "loki:s612781638c7e", "dskit:s750a54eeab83"], "status": "REASONED"},
    "loki-grpc-services": {"text": "From source reading, Loki's init functions register gRPC services only on the main server, some only when enabled: distributor and ingester Pusher, ingester Querier and StreamData, pattern, ingest limits, frontend, scheduler, ruler, compactor, job queue, bloom gateway, index gateway and bloom planner. Only Loki's clients call their constructors in Loki v3.7.11 non-test pkg, cmd, clients or vendor.", "components": ["loki"], "sources": ["loki:s3d83cd26c988", "loki:s8684be216cc9", "loki:sb1336ec4692c", "loki:s64b198469bb0", "loki:s258404cca81d", "loki:sed5706587624", "loki:s6001f6e6b399", "loki:sdea144e4f32e", "loki:s20c6826934a5", "loki:sd9aaa22bf0d3", "loki:sac4d31bc8177", "loki:s2387ca7f0830", "loki:s086a32b74ab6", "loki:saeab2bed9f83", "loki:s41934028cf37", "loki:sb521c0b92e96", "loki:sb5c122434b6f", "loki:sc2705694b8c1", "loki:s34e985ffc25f", "loki:scdd1efa4b625", "loki:s9637e24d4a76", "loki:sfbbe8d6f0c8b", "loki:sb7905b55bf8a", "loki:sde152f1440c8", "loki:s158db2e4f90c", "loki:s5391a2d500b5", "loki:s2c42813fbbc1", "loki:s19b349e08fd1", "loki:s8c054d8b740d", "loki:sfca9a77e69b1", "loki:s9de56a5b8b27", "loki:s61779f8269a0"], "status": "REASONED"},
    "loki-grpc-tls": {"text": "Inferred from dskit's server TLS source, gRPC TLS requires compatible TLS on every internal client; local users can reach plaintext loopback and, per Loki's authentication documentation, mTLS does not supply tenant headers.", "components": ["dskit", "loki"], "sources": ["dskit:sb113fadcd71b", "loki:sa8ec6089a9a7"], "status": "REASONED"},
    "loki-proxy": {"text": "An authenticating proxy must overwrite X-Scope-OrgID with its identity and be the only caller that can reach Loki.", "components": ["loki"], "sources": ["loki:sa8ec6089a9a7"], "status": "REASONED"},
    "loki-store-secrets": {"text": "In v3.7.11 S3 keys are plain config strings. Guide advice: prefer instance-role, ADC or managed-identity access, or -config.expand-env=true with ${VAR}; undefined variables become empty strings and expansion does not keep values out of the process.", "components": ["loki"], "sources": ["loki:s2fb04794585e", "loki:s0d2fe4d0d77f"], "status": "REASONED"},
    "verify-inventory": {"text": "Guide advice: inventory every TCP/UDP listener. Wildcard defaults, all Loki listeners and off-host isolation were not observed. The inventory block exits 2 when ss is missing, else 1 for a named port on a wildcard address, else 3 when ss or awk fails on either table, else 0.", "components": ["node", "alert", "push", "jaeger", "dskit"], "sources": ["node:s896899f5a500", "alert:s0fd66cba968e", "push:s5c9f9745f42d", "jaeger:s5619bba2be59", "dskit:scaf9e88615a4", "dskit:s57c42132f9b8"], "status": "REASONED", "verify": [1]},
    "verify-external": {"text": "External 200 exposes unauthenticated HTTP; HTTPS 401 shows auth, not isolation. Guide advice: confirm connection failures and a permitted positive control.", "components": ["security", "toolkit", "jaeger-docs"], "sources": ["security:s3ffe42e99660", "toolkit:sbb86207a38e5", "jaeger-docs:s4969c5ffaa59"], "status": "REASONED", "verify": [2]},
    "verify-loki": {"text": "A tenant-header rejection is not authentication. Guide advice: repeat with an arbitrary X-Scope-OrgID and test both families, gRPC and internal RPCs.", "components": ["loki", "curl"], "sources": ["loki:sa8ec6089a9a7", "loki:s8189d3b95aab", "curl:s3db522258e44"], "status": "REASONED", "verify": [2]},
    "verify-basic": {"text": "Loopback HTTPS GETs on node/Pushgateway metrics, Alertmanager status and Jaeger v3 services gave no-credential 401 and credentialed 200. The runs covered an earlier form, whose guard refusals ended with status 0 and whose results set no exit status; gate bash -n and ShellCheck passes cover the current form.", "components": ["node", "push", "alert", "jaeger", "toolkit"], "sources": ["node:s896899f5a500", "push:s5c9f9745f42d", "alert:s120d6ecf3fcd", "jaeger:sc6f47d82b947", "toolkit:sbb86207a38e5"], "status": "DEMONSTRATED", "evidence": "The loopback runs gave exactly that pair over HTTPS for GETs of node_exporter `/metrics`, Pushgateway `/metrics`, Alertmanager `/api/v2/status` and Jaeger `/api/v3/services`.", "verify": [3]},
    "verify-loki-mtls": {"text": "Guide advice: authorized HTTP mTLS should succeed, untrusted/missing client certs fail handshake and plaintext fail. No Loki listener/TLS run occurred.", "components": ["loki", "dskit"], "sources": ["loki:sa8ec6089a9a7", "dskit:sb113fadcd71b"], "status": "REASONED"},
    "verify-secret": {"text": "Basic-auth stdin closes argv exposure only; shell history, tracing and your own account's view of the process can still leak the password.", "components": ["toolkit", "curl"], "sources": ["toolkit:sbb86207a38e5", "curl:s5e1383feef7d", "curl:s82a34ee18632"], "status": "REASONED"},
    "verify-receiver-bind": {"text": "Guide advice: rerun the listener inventory on the receiver host while Jaeger runs; a receiver port on a wildcard address is exposure, fixed needs every kept receiver port listed on a private address, and an inventory failure, missing port, empty listing or stopped process is inconclusive. Receiver TLS and auth are not checked. Not run.", "components": ["jaeger"], "sources": ["jaeger:s5619bba2be59"], "status": "REASONED"}
  }
}
````
<!-- version-basis:end -->
