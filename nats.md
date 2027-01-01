# NATS and JetStream: authentication, TLS, and the monitoring port

NATS is a messaging server that passes messages between applications by subject name, and JetStream is its built-in feature for storing those messages. This guide helps your AI assistant configure a deployment securely, including required client authentication, scoped subjects, TLS, a private monitoring port, and bounded JetStream storage.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/nats.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against NATS Server v2.15.4, NATS image listener source v2.15.4, natscli v0.5.2, and Go socket source go1.26.8; 3 further sources are pinned to a commit and 1 carries no recorded version. Metadata reviewed 2026-12-29; documentation checked September 2026. The guide records 77 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

NATS accepts client connections on 4222 with no authentication configured by default. A separately enabled HTTP monitoring endpoint, conventionally 8222, reveals connection metadata, subscription subjects, and message/byte counters without a login of its own. Both need explicit configuration. JetStream, which the vendor's JetStream concepts page says "adds a persistence layer on top" of Core NATS, stores streams and consumers, and the monitoring endpoint reports its state at `/jsz`. The cited pages do not say whether JetStream opens a listening port of its own, so this guide does not establish it.

The source of the official Docker images opens more than these defaults. At the pinned image source commit, which carries NATS Server 2.15.4 and 2.14.11, every 2.14 and 2.15 Dockerfile (scratch, Alpine, Nano Server and Windows Server Core) copies a bundled `nats-server.conf` into the image and names it in its default command. An image built from one of them, run with its default command, its default working directory and no configuration mounted over the bundled one, loads that file. The [official library file](https://github.com/docker-library/official-images/blob/7881b99c08815ed6f18f40a766c18561ec0a7793/library/nats#L6-L50), at the last commit that changed it when read on 28 December 2026, names this commit and maps the tag `2.15.4-alpine3.25` to the `2.15.x/alpine3.25` directory and `2.14.11-alpine3.25` to `2.14.x/alpine3.25`. The registry index of `nats:2.15.4-alpine3.25`, read the same day, has digest `sha256:fa092d225d8f01cf6a2e8dd0cb51f2dc9457a4cabc47996c18eb1c0bd79aa523`, and its Linux entries name the same commit and directory. The registry's [tag record](https://hub.docker.com/v2/repositories/library/nats/tags/2.15.4-alpine3.25), read on 29 December 2026, gives the same digest for that tag. It carries neither the commit nor the directory, which rest on the reading of 28 December. That reading is of the image source, the library file and the registry index alone: no image was pulled or run for it. One run is separate from that reading. A real run of 29 December 2026, which V0 describes, pulled the image by that digest and got its amd64 entry. The server in it printed `nats-server: v2.15.4`, the first broker that the run started reported go1.27.5, and its default command was `nats-server --config /etc/nats/nats-server.conf`. No result of that run concerns the loading of the bundled configuration, which stays a reading of the image files. Section 6 gives what that run saw about the user the image runs as. The scratch and Windows variants name the file by a relative path, so the file loads only when the working directory is where the image copies it: `/` on scratch, `C:\` on Windows. The bundled configuration's path is `/nats-server.conf` on scratch, `/etc/nats/nats-server.conf` on Alpine and `C:\nats-server.conf` on Windows. The bundled `nats-server.conf` sets `port: 4222` with no client authorization, `monitor_port: 8222`, and a `cluster` block on port 6222 whose route authorization is user `ruser` with password `T0pS3cr3t`, which the image source publishes along with the cluster name `my_cluster`. None of the three sets a host. At NATS Server v2.15.4, which the 2.15 Dockerfiles name, a listener without a host listens on `0.0.0.0`, which Go's go1.26.8 source opens as a dual-stack socket where the host supports IPv4-mapped IPv6 addresses. The listener defaults of v2.14.11, which the 2.14 Dockerfiles name, are not established, since that source was not read. Neither is that socket behaviour at Go 1.27.5, which the v2.15.4 and v2.14.11 release notes name, since the Go 1.27.5 source was not read. Anything that can reach such a container on those ports (another container on its network, a published port, or host networking) therefore gets unauthenticated client access, unauthenticated monitoring, and route connections authorized by public credentials. Passing arguments replaces the default command, so the bundled configuration is not loaded unless the arguments name it again with `--config` or `-c`. Mount your own configuration and pass it with `--config`: set client authentication, bind monitoring to `127.0.0.1` or remove it, and drop the `cluster` block unless its route credentials are private. Publish only 4222, and only to host loopback or a private network. Set the container user too, as section 6 describes.

The review baseline is **NATS Server v2.15.4**, tag commit `0045630c9d65e23d6173642b071d4c5d78d0de87`, and **natscli v0.5.2**. The natscli [release record](https://api.github.com/repos/nats-io/natscli/releases/tags/v0.5.2), read on 29 December 2026, names v0.5.2, published on 18 November 2026. The natscli source statements in this guide were read at v0.5.2 in the three files that Sources lists, beside the same files at v0.4.0, and each statement names its lines. The `go.mod` of v0.5.2 and one file of the client library it names, `nats.go` at v1.56.0, were read only at the lines that V2 names. Two client lines that the Verify blocks match, `Published` and `Received with rtt`, are printed outside those three files, so their wording is not established from source. This is a pinned review baseline, not a claim that these are the latest releases. Stable documentation can describe newer versions; version-sensitive conclusions below also use the pinned implementation.

The vendor's [2.15 upgrade guide](https://docs.nats.io/release-notes/upgrade-to-2.15) recommends "upgrading from at least v2.14.7 to v2.15.x" because of its metalayer changes. It also lists a default limit of 1000 consumers per stream (section 8) and the `js_raft_delete_range` feature flag, now on by default, which it says "may cause problems when upgrading to 2.15 directly from 2.12 or earlier".

The fragments explain individual controls and conditional alternatives. Section 14 assembles one selected static-account configuration for the Verify identities. Replace every placeholder before deployment. All example capacities and time budgets are workload-dependent.

## 1. Require authentication and separate credential ownership

Tier-1 rationale: separate identities and signing authority limit the consequences of a leaked application credential.

Static authentication supports a shared token, password users, and public NKey identities. Prefer individually scoped identities over a shared token. Separate password and NKey users may coexist in a `users` list; an individual NKey entry replaces that identity's `user`/`password` pair. Static NKey authentication does not require JWT infrastructure.

For example, these are alternative application entries to place inside the intended account's `users` list:

```text
{
  user: app
  password: "REPLACE_WITH_LONG_RANDOM_PASSWORD"
  permissions {
    publish: { allow: ["orders.created"] }
    subscribe: { deny: [">"] }
  }
}

{
  nkey: "REPLACE_WITH_GENERATED_PUBLIC_USER_NKEY"
  permissions {
    publish: { allow: ["orders.created"] }
    subscribe: { deny: [">"] }
  }
}
```

Generate your own public user NKey and substitute it. An illustrative public key is not a credential-generation procedure. The vendor documents `nats auth nkey gen user --output user.nk` and `nats auth nkey show user.nk`; generation and inspection are offline operations, but require the pinned CLI and a private writable directory. The seed file belongs to the client, while the server stores the public key.

For password users, store a bcrypt hash instead of a plaintext password where possible. `nats server passwd` prompts interactively; do not pass a password through its command-line arguments. Substitute the resulting hash in the server's `password` field, and give the original password to the client through its protected secret configuration. Bcrypt protects stored passwords, not their transmission, so retain TLS.

Do not set `no_auth_user`, which admits unauthenticated connections as a named user, unless an anonymous path is deliberate. It is easy to leave this setting behind after testing.

**Conditional: operator-mode JWT authentication.** Use this separate configuration approach when delegated account administration is needed. Replace static account/user declarations with generated JWT configuration, retaining the listener, TLS, monitoring, and resource controls:

```text
operator: "/etc/nats/operator.jwt"
system_account: "REPLACE_WITH_GENERATED_SYSTEM_ACCOUNT_PUBLIC_KEY"

resolver {
  type: full
  dir: "/var/lib/nats/resolver"
}

resolver_preload {
  REPLACE_WITH_GENERATED_SYSTEM_ACCOUNT_PUBLIC_KEY: "REPLACE_WITH_SIGNED_SYSTEM_ACCOUNT_JWT"
}
```

The two system-account public-key placeholders must identify the same generated account, whose signed JWT is preloaded. The resolver also needs the appropriate application account JWTs before their users can authenticate.

In older releases a claims update that carried an older JWT of an account replaced the newer one in the `full` and `cache` resolvers, which brought back the signing keys the account had then and dropped its later revocations. Update to the latest release, v2.15.4 when checked in December 2026, which rejects such an update ([`dirstore.go` lines 721 to 728](https://github.com/nats-io/nats-server/blob/v2.15.4/server/dirstore.go#L721-L728)). The 2.14 line is maintained too, as the vendor's [release information page](https://docs.nats.io/release-notes) says, but the v2.14.8 to v2.14.11 release notes do not list this fix, so you need v2.15.4 or a later 2.15 release for it.

The trust hierarchy has two signing levels: the operator, or an operator signing key, signs account JWTs; each account, or its signing keys, signs user JWTs. Accounts and users are not both signed by the operator. Ordinary non-bearer users prove possession of their seed by signing the server's nonce. Bearer JWTs are an explicit exception: possession of the JWT is sufficient.

Clients can use a protected credentials file through `--creds /protected/app.creds`. The file contains a user seed and remains secret. The Verify probes use environment bindings so credential values and credentials-file paths need not appear in command arguments. Keep operator/account signing seeds on the provisioning system, not the broker. JWT authentication does not inherently restrict subjects: encode and review user permissions separately.

Exposed versus fixed: one shared secret identifies every application; individually scoped credentials and, where needed, delegated signing authority separate their access and revocation.

See [authentication basics](https://docs.nats.io/learn/security/authentication-basics), [operator mode](https://docs.nats.io/learn/security/operator-mode), and [decentralized authentication](https://docs.nats.io/learn/security/decentralized-auth).

## 2. Scope subjects, queue groups, and replies

Tier-1 rationale: compromised application credentials should reach only their assigned messages and necessary replies.

A user with no `permissions` block and no applicable `default_permissions` is unrestricted within its account. Explicit user permissions replace defaults rather than merging with them. A top-level user list can use `authorization.default_permissions`; account-local defaults belong to the corresponding account.

The selected `order-svc` identity publishes order subjects and subscribes only to its own reply inbox:

```text
{
  user: order-svc
  password: "REPLACE_WITH_ORDER_SVC_BCRYPT_HASH"
  permissions {
    publish: {
      allow: ["orders.>"]
      deny: ["$SYS.>", "$JS.API.>", "$JS.*.API.>"]
    }
    # Set the client's inbox prefix to _INBOX.order-svc.
    # Grant only this identity's prefix; see the note below on _INBOX.>.
    subscribe: { allow: ["_INBOX.order-svc.>"] }
  }
}
```

The vendor's authorization page grants `_INBOX.>` in its own example and says "Allowing the prefix lets `order-svc` receive replies and nothing else". This guide infers that `_INBOX.>` also matches other clients' replies under the default `_INBOX.` prefix, so it grants an identity-specific prefix instead.

The publisher-only `app` example in section 1 remains separate: it cannot subscribe, including to replies. Do not give it request/reply work without reviewing its inbox permissions.

`publish.allow` and `subscribe.allow` are independent. Restrict both operations explicitly. For ordinary static permissions, a **nonempty** allow list denies subjects outside that list; an empty allow list imposes no restriction. Use an explicit deny, such as `subscribe: { deny: [">"] }`, to prohibit an operation.

In older releases a subscribe allow entry with a `*` token also permitted a subscription that has `>` in that position, so an `orders.*` grant admitted `orders.>`. Update to the latest release, v2.15.4 when checked in December 2026, whose subscribe check no longer lets a `*` entry cover such a subscription ([`sublist.go` lines 565 to 568](https://github.com/nats-io/nats-server/blob/v2.15.4/server/sublist.go#L565-L568)). The v2.14.11 release notes list the same fix for the maintained 2.14 line.

For a request-handling worker, require the assigned queue group and bound reply permissions:

```text
{
  user: order-worker
  password: "REPLACE_WITH_ORDER_WORKER_BCRYPT_HASH"
  permissions {
    publish: { deny: [">"] }
    subscribe: { allow: ["orders.lookup order-workers"] }
    allow_responses: { max: 1, expires: "2s" }
  }
}
```

Do not add a bare `"orders.lookup"` subscription grant: it defeats the queue-only restriction.

A matching static deny overrides a static allow. **`allow_responses` is an exception to treating that rule as absolute:** a tracked response can be permitted after the static publish check denies it. The worker above can send one timely reply despite its static publish deny. Requesters influence reply subjects, so this feature is not an absolute reply-subject allow list. The response count and expiry are workload-dependent policy choices.

In older releases a requester could name a JetStream API subject as its reply subject, and a worker's response grant then let the worker's reply issue that API request on the requester's behalf. Update to the latest release, v2.15.4 when checked in December 2026, which records no response grant for such a reply subject ([`client.go` lines 4153 to 4157](https://github.com/nats-io/nats-server/blob/v2.15.4/server/client.go#L4153-L4157)). The v2.14.10 release notes list the same fix, and v2.14.11 is the later release of that line.

Exposed versus fixed: broad subscriptions and reply publishing become queue-specific delivery and bounded replies.

See [authorization](https://docs.nats.io/learn/security/authorization), [subscription permissions](https://docs.nats.io/reference/config/authorization/users/permissions/subscribe/), [response permissions](https://docs.nats.io/reference/config/authorization/users/permissions/allow_responses/), and [v2.15.4 permission enforcement](https://raw.githubusercontent.com/nats-io/nats-server/v2.15.4/server/client.go).

## 3. Enable TLS

Tier-1 rationale: authenticate the endpoint and protect credentials and messages in transit.

```text
tls {
  cert_file: "/etc/nats/certs/server-cert.pem"
  key_file:  "/etc/nats/certs/server-key.pem"
  ca_file:   "/etc/nats/certs/ca.pem"
  verify: true
  timeout: "2s"
}
```

Certificates per [free-certificates.md](free-certificates.md) or [self-signed.md](self-signed.md). Clients must validate both the CA chain and the intended server identity.

`verify: true` requires and verifies a client certificate against `ca_file`. It does not itself require a NATS password: that additional requirement comes from the selected authentication configuration. The password-user configuration in section 14 requires both a trusted client certificate and the corresponding password.

`verify_and_map: true` also verifies the certificate and derives a configured user's identity from certificate attributes, including supported email, DNS, or URI SANs, or the distinguished name. Choose and document the intended recipe. `verify_and_map` enables verification itself; setting both options true is not inherently invalid.

Exposed versus fixed: plaintext or an unverified endpoint becomes an authenticated TLS connection, with client certificates required where configured.

See [encryption and TLS](https://docs.nats.io/learn/security/encryption), the [TLS reference](https://docs.nats.io/reference/config/tls/), and the [v2.15.4 TLS parser](https://raw.githubusercontent.com/nats-io/nats-server/v2.15.4/server/opts.go).

## 4. Keep the monitoring port private

Tier-1 rationale: monitoring discloses deployment-wide metadata outside application account permissions.

The HTTP monitoring endpoint is off unless configured (the bundled configuration in the official image source configures it; see the introduction), for example with `http_port: 8222` or the server's `-m 8222` option. `https_port` serves the same data over TLS. It answers `/varz`, `/connz`, `/routez`, and, with JetStream enabled, `/jsz`.

For same-host collection:

```text
http: "127.0.0.1:8222"
```

Otherwise bind a deliberately restricted private interface. Avoid a bare `http_port` that leaves the binding implicit. For remote HTTP access, use an authenticating proxy and prevent direct access to its backend from unauthorized networks, including through container port publication. The cited monitoring and hardening pages do not mention a proxy: they say the port "is unauthenticated by default" and to bind it to `127.0.0.1`, so the proxy and its bypass prevention are this guide's recommendation.

`/connz` exposes connection metadata and counters, not captured message payloads. Query parameters request additional details: `subs=true` requests subscription subjects and `auth=true` requests identity information. **`auth=true` does not enable authentication.**

The native monitoring endpoint has no NATS user/password or JWT login. HTTPS encrypts transport but does not add that login, and client `verify`/`verify_and_map` settings do not protect monitoring with mTLS. Authenticated system-account monitoring over NATS is a separate path; enabling it does not secure an exposed HTTP port.

Exposed versus fixed: anonymous external JSON retrieval becomes access confined to the intended collector or authenticated front end, with direct backend bypass denied.

See [monitoring endpoints](https://docs.nats.io/learn/monitoring/monitoring-endpoints), [deployment hardening](https://docs.nats.io/learn/deployment/hardening), and the [v2.15.4 monitoring implementation](https://raw.githubusercontent.com/nats-io/nats-server/v2.15.4/server/monitor.go).

## 5. Secure cluster, leafnode, and gateway connections separately

Tier-1 rationale: an unauthorized peer can create an additional route into trusted message traffic.

Enable only the links the deployment needs. An inbound cluster, leafnode, or gateway listener has its own authentication and TLS, independent of client `authorization` and top-level `tls`. Their default host is `0.0.0.0`; explicitly bind enabled listeners to intended private interfaces and restrict network peers.

All addresses and secrets below are placeholders or illustrative private addresses. Store credential-bearing URLs in protected configuration, never command arguments.

**Conditional: cluster routes, conventionally 6222.**

```text
cluster {
  name: ORDERS_CLUSTER
  listen: "10.0.0.10:6222"
  authorization {
    user: route
    password: "REPLACE_WITH_ROUTE_PASSWORD"
  }
  tls {
    cert_file: "/etc/nats/certs/route-cert.pem"
    key_file: "/etc/nats/certs/route-key.pem"
    ca_file: "/etc/nats/certs/peer-ca.pem"
  }
  routes: [
    "nats-route://route:REPLACE_WITH_URL_ENCODED_ROUTE_PASSWORD@route-b.example.com:6222"
  ]
}
```

Cluster TLS always requires peer certificate verification. Explicit `routes` URLs do not automatically obtain credentials from `cluster.authorization`; supply the remote credentials in each configured URL. Cluster authorization supports a username/password, not client-style `users` or `token`.

**Conditional: gateways, conventionally 7222.**

```text
gateway {
  name: EAST
  listen: "10.0.0.10:7222"
  reject_unknown_cluster: true
  authorization {
    user: gateway
    password: "REPLACE_WITH_GATEWAY_PASSWORD"
  }
  tls {
    cert_file: "/etc/nats/certs/gateway-cert.pem"
    key_file: "/etc/nats/certs/gateway-key.pem"
    ca_file: "/etc/nats/certs/peer-ca.pem"
  }
  gateways: [
    {
      name: WEST
      urls: [
        "nats://gateway:REPLACE_WITH_URL_ENCODED_REMOTE_GATEWAY_PASSWORD@gateway-west.example.com:7222"
      ]
    }
  ]
}
```

Gateway TLS also verifies peer certificates. `reject_unknown_cluster: true` restricts accepted cluster names; it does not replace credentials or TLS. Gateway authorization likewise does not support client-style `users` or `token`.

For both links, certificate SANs, advertised addresses, and explicit URLs must agree. Keep outgoing TLS `insecure` disabled. If the CA trusts more machines than should join, assess `verify_cert_and_check_known_urls: true` inside the link's TLS block. This additional restriction requires a reviewed set of known URLs and constrains dynamic growth.

**Conditional: accepted leafnodes, conventionally 7422.** A static-authentication hub can bind its leaf identity to an account:

```text
leafnodes {
  listen: "10.0.0.10:7422"
  authorization {
    user: leaf-orders
    password: "REPLACE_WITH_LEAF_PASSWORD"
    account: ORDERS
  }
  tls {
    cert_file: "/etc/nats/certs/leaf-server-cert.pem"
    key_file: "/etc/nats/certs/leaf-server-key.pem"
    ca_file: "/etc/nats/certs/peer-ca.pem"
    verify: true
  }
}
```

The hub must define `ORDERS`. Use matching username/password credentials in a protected remote URL when connecting to this static hub.

For a separate **operator-mode hub** that accepts a generated leaf user credential, the outbound leaf instead uses:

```text
leafnodes {
  remotes: [
    {
      url: "nats-leaf://hub.example.com:7422"
      account: ORDERS
      credentials: "/etc/nats/creds/orders-leaf.creds"
      tls {
        cert_file: "/etc/nats/certs/leaf-client-cert.pem"
        key_file: "/etc/nats/certs/leaf-client-key.pem"
        ca_file: "/etc/nats/certs/peer-ca.pem"
      }
    }
  ]
}
```

These static-hub and operator-hub authentication recipes are alternatives. A `.creds` file does not authenticate against the static password entry above.

The leaf remotes page says "the URL scheme should be `nats-leaf` or `ws`", so the example uses `nats-leaf`. At v2.15.4 the parser checks only that a remote URL parses (`opts.go` lines 2381 to 2390), and a solicited leaf connection uses TLS when the remote has a `tls {}` block or its TLS flag is set: `tlsRequired := remote.TLS || remote.TLSConfig != nil` (`leafnode.go` line 3790). A `wss://` URL sets that flag: "If the url(s) have the "wss://" scheme, and we don't have a TLS config, mark that we should be using TLS anyway." (lines 503 to 507).

A hub that requires TLS sets it too. When the hub's first INFO says TLS is required, `leafnode.go` sets `remote.TLS = true` (lines 1686 to 1694). That block sits inside `if didSolicit && !c.flags.isSet(handshakeComplete) && !c.isWebsocket() && !remote.TLSHandshakeFirst {` (line 1682), so it does not run for a websocket connection, a connection whose TLS handshake is complete or a remote with `TLSHandshakeFirst` set. The same file also sets it under `if info.TLSRequired && didSolicit {` (lines 1809 to 1810). Before that, a remote that uses a proxy and has no TLS configuration is closed with "TLS configuration mismatch: Hub requires TLS but leafnode remote is not configured for TLS." (lines 1688 to 1693). This guide found no code in the v2.15.4 files it read that turns TLS on for a `tls://` scheme, and infers that with a `tls://` URL, TLS comes only from a `tls {}` block or a hub that requires it.

The remote's `account` selects the **local** account on the leaf. The remotes page does not say which hub account the remote's credentials select; this guide infers that the hub's authentication of those credentials determines it. An outbound-only leaf needs no inbound leaf listener: at v2.15.4 the server starts the leaf accept loop only when a leafnode port is set, and solicits `remotes` separately.

Exposed versus fixed: reachable plaintext or insufficiently authenticated peer links require permitted networks, the link's credentials, and its TLS policy. A successful test on client port 4222 proves nothing about these links.

See the [cluster](https://docs.nats.io/reference/config/cluster/), [gateway](https://docs.nats.io/reference/config/gateway/), [leafnode](https://docs.nats.io/reference/config/leafnodes/), [leaf authorization](https://docs.nats.io/reference/config/leafnodes/authorization/), and [leaf remotes](https://docs.nats.io/reference/config/leafnodes/remotes/) references, the v2.15.4 [remote URL parser](https://github.com/nats-io/nats-server/blob/v2.15.4/server/opts.go#L2381-L2390), [remote TLS requirement](https://github.com/nats-io/nats-server/blob/v2.15.4/server/leafnode.go#L3790), [`wss://` TLS flag](https://github.com/nats-io/nats-server/blob/v2.15.4/server/leafnode.go#L503-L507), hub TLS requirement [on first INFO](https://github.com/nats-io/nats-server/blob/v2.15.4/server/leafnode.go#L1682-L1694) and [in INFO processing](https://github.com/nats-io/nats-server/blob/v2.15.4/server/leafnode.go#L1809-L1810), and [leaf listener start](https://github.com/nats-io/nats-server/blob/v2.15.4/server/server.go#L3301-L3311).

## 6. Bound resources and process privilege

Tier-1 rationale: stalled connections and compromised authenticated clients should have finite resource budgets.

Set resource limits deliberately. At the September 2026 review baseline, the vendor reference documents defaults of **65,536 client connections (`64K`)** and **1 MiB payload (`1MB`)**. These are capacity limits, not authentication. Package configuration and service arguments can override them; inspect the effective deployment.

The following are workload-dependent examples, not recommended values for every deployment:

```text
max_connections: 1024
max_subscriptions: 256
max_control_line: 4KB
max_payload: 1MB
max_pending: 8MB
write_deadline: "2s"

authorization {
  timeout: "2s"
}
```

The selected TLS block also uses `timeout: "2s"`. For multi-tenancy, assess this account-local budget:

```text
limits {
  max_connections: 128
}
```

`max_subscriptions` bounds subscriptions per client connection. `max_payload` must not exceed `max_pending`. A connection count is not a connection-attempt rate limit. Slow-consumer handling may disconnect clients or lose Core NATS delivery; overly short deadlines can harm healthy clients.

Run `nats-server` as a dedicated non-root service identity. For same-host clients, use:

```text
host: "127.0.0.1"
port: 4222
```

For remote clients, choose a specific private interface instead of the default `0.0.0.0`, and apply network restrictions. Section 13 separates readable secrets from writable broker state.

With the official image, set that identity yourself. A real run of 29 December 2026, which V0 describes, pulled the index digest named in the introduction and got its amd64 entry. The image configuration named no user. Started with no user option, the server logged `Server is ready`, `id -u` printed 0, a file was created in the JetStream store as uid 0, and the server made its store directory as uid 0. The image source agrees as far as it goes: no 2.14 or 2.15 Dockerfile at the pinned image source commit has a `USER` line. Start the container with a numeric non-root user: `--user 10001:10001` on `docker run`, or `user: "10001:10001"` in a Compose service. The number is an example. Give that uid write access to the directory mounted at the JetStream `store_dir`, or the server cannot write its store, and read access to the mounted configuration and TLS files. The same real run also started the image with `--user 10001:10001`: the server logged `Server is ready`, `id -u` printed 10001, a file was created in the JetStream store as uid 10001, and the server made its store directory as that uid. That is one run with the store that run used; it does not show that your own mounted directory is writable by the uid you choose. V1 gives the check for the user a container was started with.

Exposed versus fixed: excessive connections, subscriptions, queued output, and stalled handshakes encounter explicit budgets while healthy clients retain service.

See [runtime configuration](https://docs.nats.io/reference/config), [authorization timeout](https://docs.nats.io/reference/config/authorization/timeout), [account limits](https://docs.nats.io/reference/config/accounts/limits/), and [deployment hardening](https://docs.nats.io/learn/deployment/hardening).

## 7. Isolate accounts and reserve the system account for administration

Tier-1 rationale: a compromised tenant must not reach another tenant's messages or server administration.

Different usernames alone are not tenant isolation. A top-level user list places its users in the shared default account, `$G`. Define distinct accounts, each with its own subject space, and share only reviewed subjects.

This boundary fragment is incorporated with actual users in section 14:

```text
accounts {
  ORDERS {
    exports: [
      { stream: "orders.shipped", accounts: [ANALYTICS] }
    ]
  }
  ANALYTICS {
    imports: [
      { stream: { account: ORDERS, subject: "orders.shipped" } }
    ]
  }
  SYS {}
}
system_account: SYS
```

An export without an `accounts` restriction is public to other accounts that import it. The explicit restriction above permits only `ANALYTICS`. A Core NATS `stream` export shares messages; it is not automatically a JetStream stream export.

Keep application identities out of the system account. The default system-account name is `$SYS`; the selected configuration explicitly chooses the separately declared `SYS` account. Its credentials reach server monitoring and management and must be treated as administrative credentials.

A `$SYS.>` deny in an application account is useful defence in depth, but does not replace correct account membership and export/import boundaries.

Exposed versus fixed: unrelated users in `$G`, or publicly importable exports, become separate subject spaces with one reviewed sharing path and separate administration.

See [accounts and multitenancy](https://docs.nats.io/learn/security/accounts-and-multitenancy) and [cross-account configuration](https://docs.nats.io/learn/security/cross-account).

## 8. Bound JetStream storage and separate its administration

Tier-1 rationale: application credentials must not consume deployment-wide persistence capacity or implicitly authorize deletion, replay, and reconfiguration.

**Conditional: when JetStream is required**, set server storage budgets:

```text
jetstream {
  store_dir: "/var/lib/nats/jetstream"
  max_memory_store: 256MB
  max_file_store: 2GB
  request_queue_limit: 1000
}
```

Inside each account that needs persistence:

```text
jetstream {
  max_memory: 64MB
  max_file: 512MB
  max_streams: 10
  max_consumers: 20
  max_bytes_required: true
  memory_max_stream_bytes: 32MB
  disk_max_stream_bytes: 128MB
  max_ack_pending: 1000
}
```

Every capacity here is workload-dependent. Server storage budgets are not total process-memory or filesystem quotas; reserve operational headroom. `request_queue_limit` bounds pending JetStream API work, not client connection attempts.

**`max_consumers` is not a total account-wide consumer count.** In v2.15.4, the selected account limit is enforced against a stream's consumer count, both on a standalone server and in a cluster, where the check counts only that stream's consumers in the selected tier. The standalone check runs only when `!s.JetStreamIsClustered() && s.standAloneMode()` and the server is not recovering (`consumer.go` lines 1176 to 1181), and `standAloneMode()` requires that no cluster or gateway port is set (`server.go` lines 1925 to 1928). From those two files, this guide infers that a server whose JetStream is not clustered but which sets a cluster or gateway port runs neither check; whether that configuration occurs is not established. Creating a Direct or sourcing consumer skips the check, and the clustered check does not count them. Test the deployed stream types and effective limits. A successful reload alone does not prove a reduced account budget took effect: inspect the effective account limits and logs, especially when existing reservations exceed the proposed budget.

**From 2.15, streams have a default consumer limit.** The upgrade guide says "a default limit of 1000 consumers per stream is applied". The server JetStream limits reference documents `default_max_consumers`, default `1000`, as the limit for "a stream that does not set its own `max_consumers`, and whose account has no consumer limit either", and says "Set to `-1` to disable this default".

At v2.15.4 the server sets `default_max_consumers` to 1000 when it is 0, `if opts.JetStreamLimits.DefaultMaxConsumers == 0 {` (`opts.go` lines 6434 to 6435), and both checks apply it only when it is above 0. The source applies the default only when neither the stream nor the account sets a limit, and its comment says an unlimited (`-1`) stream or account limit "counts as not set", so the default "can't be opted out of per stream or account". Set `default_max_consumers` inside the server's `jetstream { limits { } }` block, as the upgrade guide's example does, to change it server-wide.

The selected account sets `max_consumers: 20`, so this guide infers that the server default does not apply to its streams. Count the consumers, including watchers, that each stream needs before upgrading an account that sets no consumer limit.

Retain narrow application publish/subscribe lists. Give administrative API subjects only to provisioning identities. A Core-only identity can explicitly deny:

```text
publish {
  allow: ["orders.>"]
  deny: ["$JS.API.>", "$JS.*.API.>"]
}
```

A JetStream application instead needs individually reviewed API grants for named resources, appropriate reply subscriptions, and acknowledgement permissions. A blanket API deny breaks legitimate JetStream clients. Broad `$JS.API.>` access can authorize operations such as stream deletion and stored-message retrieval.

**Conditional: independent JetStream systems across leaf and hub deployments.** Add distinct domains to their existing server JetStream blocks, for example `domain: EDGE` and `domain: HUB`, and select the intended system with CLI `--js-domain EDGE` or `--js-domain HUB`. The leaf nodes page says a domain "isolates one JetStream system from another across a leaf link". Neither it nor the domain reference calls a domain an authorization boundary, and this guide infers that account isolation and subject permissions still apply across domains.

Exposed versus fixed: insufficiently bounded persistence gains account budgets, required stream sizes, object limits, and separate provisioning credentials.

See [server JetStream configuration](https://docs.nats.io/reference/config/jetstream/), [account JetStream limits](https://docs.nats.io/reference/config/accounts/jetstream/), [request queue limits](https://docs.nats.io/reference/config/jetstream/request_queue_limit), [v2.15.4 consumer enforcement](https://raw.githubusercontent.com/nats-io/nats-server/v2.15.4/server/consumer.go), its [standalone consumer-limit check](https://github.com/nats-io/nats-server/blob/v2.15.4/server/consumer.go#L1181-L1200), [its conditions](https://github.com/nats-io/nats-server/blob/v2.15.4/server/consumer.go#L1176-L1181) and [standalone mode](https://github.com/nats-io/nats-server/blob/v2.15.4/server/server.go#L1925-L1928), the [clustered check](https://github.com/nats-io/nats-server/blob/v2.15.4/server/jetstream_cluster.go#L13055-L13095), the [default constant](https://github.com/nats-io/nats-server/blob/v2.15.4/server/jetstream_api.go#L431-L432), [its parser](https://github.com/nats-io/nats-server/blob/v2.15.4/server/opts.go#L2673-L2674) and [where it applies](https://github.com/nats-io/nats-server/blob/v2.15.4/server/opts.go#L6434-L6435), [API subjects](https://raw.githubusercontent.com/nats-io/nats-server/v2.15.4/server/jetstream_api.go), the [server JetStream limits reference](https://docs.nats.io/reference/config/jetstream/limits/), the [2.15 upgrade guide](https://docs.nats.io/release-notes/upgrade-to-2.15), and [JetStream across leaf nodes](https://docs.nats.io/learn/topologies/leaf-nodes).

## 9. Encrypt sensitive JetStream storage when required

Tier-1 rationale: copying persistence files should not directly disclose stored message content.

**Conditional: for sensitive persisted messages**, add these fields to the existing server JetStream block:

```text
encryption_key: $JS_ENCRYPTION_KEY
cipher: aes
```

Provision `JS_ENCRYPTION_KEY` through a protected service secret. The vendor recommends at least 32 bytes of key material. `cipher: aes` selects AES-GCM when that is the deployment policy.

This is server-wide file-store data and metadata encryption, not per-account encryption or protection from an authorized running broker. Protect recovery keys separately from data, and independently protect backups.

Rotation requires the documented previous-key transition and restart. During that transition the existing JetStream block includes:

```text
encryption_key: $JS_ENCRYPTION_KEY
prev_encryption_key: $JS_PREVIOUS_ENCRYPTION_KEY
cipher: aes
```

Follow the vendor's full transition and recovery procedure before retiring the old key. Do not infer successful rotation or recoverability from startup alone.

Exposed versus fixed: unencrypted persistence becomes encrypted file-store data and metadata, with tested recovery and key rotation.

See the [encryption-key reference](https://docs.nats.io/reference/config/jetstream/encryption_key), [previous-key reference](https://docs.nats.io/reference/config/jetstream/prev_encryption_key), and [encryption and rotation guidance](https://docs.nats.io/learn/security/encryption).

## 10. Keep MQTT conditional and scoped

Tier-1 rationale: an optional protocol listener must not bypass identity and subject boundaries.

Leave MQTT unconfigured unless required. When enabled, give it a private listener and its own TLS configuration:

```text
mqtt {
  listen: "10.0.0.10:8883"
  tls {
    cert_file: "/etc/nats/certs/mqtt-cert.pem"
    key_file: "/etc/nats/certs/mqtt-key.pem"
    ca_file: "/etc/nats/certs/ca.pem"
  }
}
```

Add individually scoped device users inside the intended account:

```text
{
  user: device-01
  password: "REPLACE_WITH_DEVICE_01_BCRYPT_HASH"
  allowed_connection_types: ["MQTT"]
  permissions {
    publish: { allow: ["devices.device-01.telemetry"] }
    subscribe: { allow: ["devices.device-01.command"] }
  }
}
```

Review the translated NATS subjects for the MQTT topics your clients use. Remove unintended MQTT-specific and top-level `no_auth_user` settings. Restrict existing Core users to `allowed_connection_types: ["STANDARD"]` if they must not use additional protocol listeners.

The MQTT authentication page says a QoS 1 or 2 subscription "is backed by a JetStream durable", and that a leaf node "can serve MQTT too, and it doesn't have to run JetStream itself": "the leaf can use JetStream reachable through its connection to the hub". This guide infers that MQTT state counts against the persistence budgets of the JetStream that holds it, which on such a leaf can be the hub's; whether MQTT works with no JetStream reachable is not established. MQTT cannot perform the normal NKey nonce-signature exchange. Operator-mode MQTT uses an explicitly permitted bearer user JWT as the password; possession is sufficient, making TLS and secret handling essential. Older releases did not enforce a user JWT's payload and subscription limits for MQTT clients; the latest release, v2.15.4 when checked in December 2026, has the fix ([`client.go` lines 970 to 983](https://github.com/nats-io/nats-server/blob/v2.15.4/server/client.go#L970-L983)), and the v2.14.10 release notes list it too.

Exposed versus fixed: an additional anonymous or overly broad device listener becomes authenticated, protocol-restricted access to reviewed subjects.

See [MQTT configuration](https://docs.nats.io/reference/config/mqtt/), [MQTT authentication](https://docs.nats.io/learn/mqtt/auth-and-clustering), and [connection-type restrictions](https://docs.nats.io/reference/config/authorization/users/allowed_connection_types).

## 11. Keep WebSockets conditional and check browser origins

Tier-1 rationale: browser-accessible messaging needs authenticated transport and an explicit browser-origin policy.

Leave WebSockets unconfigured unless required. An example listener is:

```text
websocket {
  listen: "10.0.0.10:8443"
  tls {
    cert_file: "/etc/nats/certs/websocket-cert.pem"
    key_file: "/etc/nats/certs/websocket-key.pem"
  }
  handshake_timeout: "2s"
  allowed_origins: ["https://app.example.com"]
}
```

Replace the example origin with the deployed application origin. Alternatively, choose `same_origin: true` when the application and WebSocket endpoint have the required same-origin relationship.

Scope browser users inside their account:

```text
{
  user: browser-orders
  password: "REPLACE_WITH_BROWSER_USER_BCRYPT_HASH"
  allowed_connection_types: ["WEBSOCKET"]
  permissions {
    publish: { allow: ["orders.lookup"] }
    subscribe: { allow: ["_INBOX.browser-orders.>"] }
  }
}
```

The client must use the matching inbox prefix. Provision browser credentials according to the application's identity model; do not distribute one permanent shared credential to every browser.

Origin checks are not client authentication. Non-browser clients can omit or construct `Origin`. TLS is required unless explicitly disabled with `no_tls`; if a proxy terminates TLS, its backend path must be inaccessible to unauthorized clients. Review listener-specific authorization and `no_auth_user` overrides.

Exposed versus fixed: unintended websites or a directly reachable plaintext backend become an authenticated WSS endpoint with an explicit browser-origin policy and protected backend.

See [WebSocket configuration](https://docs.nats.io/reference/config/websocket/) and [connection-type restrictions](https://docs.nats.io/reference/config/authorization/users/allowed_connection_types).

## 12. Isolate auth callout when external authentication is required

Tier-1 rationale: an external authenticator must not expose submitted credentials or become an unrestricted impersonation interface.

**Conditional: only for deployments that need external identity integration**, configure a dedicated authentication-service account and narrowly listed bypass identities. This static-server fragment replaces the corresponding authentication configuration; it is not an extra checkbox to append to section 14:

```text
authorization {
  timeout: "2s"
  auth_callout {
    issuer: "REPLACE_WITH_GENERATED_CALLOUT_ISSUER_PUBLIC_ACCOUNT_NKEY"
    account: AUTH
    auth_users: [auth-svc]
    xkey: "REPLACE_WITH_GENERATED_CALLOUT_PUBLIC_XKEY"
  }
}

accounts {
  AUTH {
    users: [
      {
        user: auth-svc
        password: "REPLACE_WITH_AUTH_SERVICE_BCRYPT_HASH"
        permissions {
          publish: { deny: [">"] }
          subscribe: { allow: ["$SYS.REQ.USER.AUTH"] }
          allow_responses: { max: 1, expires: "2s" }
        }
      }
    ]
  }
  ORDERS {}
  ANALYTICS {}
}
```

Keep application users out of `AUTH`. The issuer is a public key; the authentication service holds the corresponding signing material and the private XKey in its protected runtime configuration. XKey encryption protects callout payloads. The service must validate requests and return correctly signed responses assigning intended accounts and permissions.

This requires a functioning authentication service. Test service outage as rejected admission. Static-server configuration and operator-mode account-JWT configuration are different workflows. `allowed_accounts` is not a universal target-account restriction: its meaning depends on the mode. Review the appropriate workflow before using it.

At v2.15.4 the server skips the callout when the connecting user's name or NKey is listed in `auth_users`, or, for a user JWT, when its account lists the JWT's subject ([`auth.go` lines 763 to 786](https://github.com/nats-io/nats-server/blob/v2.15.4/server/auth.go#L763-L786)). Update to the latest release, v2.15.4 when checked in December 2026. The vendor's [release information page](https://docs.nats.io/release-notes) lists 2.15 as latest and 2.14 as maintained. On the 2.14 line run v2.14.11, the latest when checked in December 2026 and the 2.14 release the official images carried that month, or a later 2.14 release. The v2.15.1 and v2.14.8 release notes both list a fix for issues with an auth callout `auth_users` bypass. The fix shipped in v2.15.1, before the code read here; the notes do not say what the bypass allowed, and which code holds the fix is not established. Older releases also let a client that the callout placed in the callout account subscribe to the callout request subject and use the server's callout reply inboxes, and dropped the callout subject denies when default permissions were updated. They did not enforce the `src` restriction or the payload and subscription limits of the user JWT the callout returned, and in operator mode they passed an invalid sentinel JWT on to the callout. v2.15.4 has these fixes ([`auth_callout.go` lines 628 to 638](https://github.com/nats-io/nats-server/blob/v2.15.4/server/auth_callout.go#L628-L638), [lines 329 to 332](https://github.com/nats-io/nats-server/blob/v2.15.4/server/auth_callout.go#L329-L332) and [`auth.go` lines 731 to 736](https://github.com/nats-io/nats-server/blob/v2.15.4/server/auth.go#L731-L736)). The v2.14.10 release notes list the subject, deny, `src` and limit fixes, and the v2.14.11 notes list the sentinel JWT fix. With a callout XKey set and no server XKey pair, v2.15.2 did not open an encrypted callout answer and passed it to the JWT decoder as received ([`auth_callout.go` lines 106 to 115](https://github.com/nats-io/nats-server/blob/v2.15.2/server/auth_callout.go#L106-L115)); the v2.15.3 release notes list the fix (#8878) and the v2.14.8 to v2.14.11 notes do not list it, so you need v2.15.4 or a later 2.15 release for it.

Exposed versus fixed: authentication exchanges stay out of ordinary users' view, the `auth_users` list is kept short because each identity in `auth_users` skips the callout, and the exchange is isolated and encrypted.

See [auth callout](https://docs.nats.io/learn/security/auth-callout), [configuration fields](https://docs.nats.io/reference/config/authorization/auth_callout), [v2.15.4 parsing](https://raw.githubusercontent.com/nats-io/nats-server/v2.15.4/server/opts.go), and [response validation](https://raw.githubusercontent.com/nats-io/nats-server/v2.15.4/server/auth_callout.go).

## 13. Give each process only its required files

Tier-1 rationale: local file access must not turn broker compromise into credential theft across applications or tenants.

Use private directories and owner-readable secret files, typically `0700` and `0600`, with ownership appropriate to the process that needs them. These are deployment policies, not NATS directives.

| Material | Required access |
| --- | --- |
| Server configuration, TLS private keys, and link credentials | Readable by the dedicated broker service identity; writable only by the deployment authority where practical |
| JetStream storage and operator resolver state | Writable by the broker in designated state directories |
| Application `.creds` and user-seed files | Readable by their owning application, without granting the broker access to every application's seed |
| Operator/account signing seeds and provisioning store | Restricted to the provisioning system |
| Outbound leaf `.creds` | A legitimate broker-readable exception because the broker itself authenticates the outbound link |

Check parent-directory permissions, backup copies, secret delivery, and the actual service identity. Systemd sandboxing must leave required state paths writable. Do not assume a packaged service unit has the intended identity and restrictions without inspecting the running deployment.

Exposed versus fixed: broadly readable credentials and unnecessary signing keys on the broker become access limited to each process's required material.

See [deployment hardening](https://docs.nats.io/learn/deployment/hardening) and [credential and signing-store handling](https://docs.nats.io/learn/security/operator-mode).

## 14. Assemble one selected configuration

This selected example uses static password users, separate accounts, client mTLS, loopback client access, loopback monitoring, and JetStream for `ORDERS`. It supplies every identity used by the primary Verify commands. For remote clients, replace the loopback client binding with the intended private interface and enforce the corresponding network policy.

All capacities and timeouts are workload-dependent examples. Replace every password placeholder with a separately generated bcrypt hash. Clients supply the corresponding original password.

Optional operator mode, encryption at rest, peer links, MQTT, WebSockets, and auth callout are not enabled here. Apply their separate recipes only when required. A Core-only deployment can omit both the server and account JetStream blocks.

```text
host: "127.0.0.1"
port: 4222
http: "127.0.0.1:8222"

max_connections: 1024
max_subscriptions: 256
max_control_line: 4KB
max_payload: 1MB
max_pending: 8MB
write_deadline: "2s"

authorization {
  timeout: "2s"
}

tls {
  cert_file: "/etc/nats/certs/server-cert.pem"
  key_file: "/etc/nats/certs/server-key.pem"
  ca_file: "/etc/nats/certs/ca.pem"
  verify: true
  timeout: "2s"
}

jetstream {
  store_dir: "/var/lib/nats/jetstream"
  max_memory_store: 256MB
  max_file_store: 2GB
  request_queue_limit: 1000
}

accounts {
  ORDERS {
    limits { max_connections: 128 }

    jetstream {
      max_memory: 64MB
      max_file: 512MB
      max_streams: 10
      max_consumers: 20
      max_bytes_required: true
      memory_max_stream_bytes: 32MB
      disk_max_stream_bytes: 128MB
      max_ack_pending: 1000
    }

    users: [
      {
        user: order-svc
        password: "REPLACE_WITH_ORDER_SVC_BCRYPT_HASH"
        allowed_connection_types: ["STANDARD"]
        permissions {
          publish: {
            allow: ["orders.>"]
            deny: ["$SYS.>", "$JS.API.>", "$JS.*.API.>"]
          }
          subscribe: { allow: ["_INBOX.order-svc.>"] }
        }
      }
      {
        user: order-consumer
        password: "REPLACE_WITH_ORDER_CONSUMER_BCRYPT_HASH"
        allowed_connection_types: ["STANDARD"]
        permissions {
          publish: { deny: [">"] }
          subscribe: { allow: ["orders.>"] }
        }
      }
      {
        user: order-worker
        password: "REPLACE_WITH_ORDER_WORKER_BCRYPT_HASH"
        allowed_connection_types: ["STANDARD"]
        permissions {
          publish: { deny: [">"] }
          subscribe: { allow: ["orders.lookup order-workers"] }
          allow_responses: { max: 1, expires: "2s" }
        }
      }
      {
        user: orders-provisioner
        password: "REPLACE_WITH_ORDERS_PROVISIONER_BCRYPT_HASH"
        allowed_connection_types: ["STANDARD"]
        permissions {
          publish: { allow: ["$JS.API.>"] }
          subscribe: { allow: ["_INBOX.orders-provisioner.>"] }
        }
      }
    ]

    exports: [
      { stream: "orders.shipped", accounts: [ANALYTICS] }
    ]
  }

  ANALYTICS {
    limits { max_connections: 128 }
    users: [
      {
        user: analytics-reader
        password: "REPLACE_WITH_ANALYTICS_READER_BCRYPT_HASH"
        allowed_connection_types: ["STANDARD"]
        permissions {
          publish: { deny: [">"] }
          subscribe: { allow: ["orders.>"] }
        }
      }
    ]
    imports: [
      { stream: { account: ORDERS, subject: "orders.shipped" } }
    ]
  }

  SYS {
    limits { max_connections: 128 }
    users: [
      {
        user: sys-admin
        password: "REPLACE_WITH_SYS_ADMIN_BCRYPT_HASH"
        allowed_connection_types: ["STANDARD"]
        permissions {
          publish: { allow: ["$SYS.REQ.>"] }
          subscribe: { allow: ["_INBOX.sys-admin.>"] }
        }
      }
    ]
  }
}

system_account: SYS
```

`orders-provisioner` deliberately holds account-level JetStream administration; it is not an application credential or a system-account identity. `sys-admin` has the system request permissions used below, rather than unrestricted application access.

`analytics-reader` can subscribe to its account's `orders.>` space, but the only imported ORDERS subject is `orders.shipped`. Its wildcard does not import other ORDERS subjects.

## Verify

REASONED: verification scope from the cited sources and the one run that V0 records. One run of 29 December 2026 executed the V0 configuration test, the V1 inspect line, the V2 block, the three V3 blocks and the V8 block, each with its input values filled in. The five blocks ran as this guide prints them. V0 tells its real cases from its stub cases. No real case of that run had a broker that admitted a connection negative or an observer that got an answer, so service behaviour has **not** been demonstrated here. No result of that run concerns `nk`, `nsc`, an authentication service or peer servers. Every other comparison below is **REASONED** from the cited documentation and pinned sources, and keeps the label it had before that run.

REASONED: comparison procedure from the paired controls below; the exposed-state comparisons were not run, and V0 names the brokers of the one run recorded here. Run exposed-state comparisons only in an authorized isolated fixture. Keep the target, identity, payload, and observation window matched while changing the control under test. Record diagnostics and positive controls without secrets. DNS failures, generic timeouts, and local fixture errors are inconclusive.

REASONED: exit status meanings, per CONTRIBUTING.md rule 6. A block that sets its exit status uses 0 for a pass, or for an observation the block cannot classify and says so; 1 for a finding; 2 for a guard refusal; and 3 for a failed or inconclusive check. Blocks V2, V3 and V8 each end with one explicit status from those meanings, and say in their printed result when a status is an unclassified observation (V4, V5 and V6 reuse the V3 blocks).

### V0. Offline checks and their limits

REASONED: the syntax, lint and guard results in this paragraph come from the one run of 29 December 2026, and none of them involved a broker or a real client. The run compared the sha256 of its copy of each of the five fenced Bash fragments below, the V2 block, the three V3 blocks and the V8 block, with the lines this guide prints, and all five matched. With Bash 5.2.21, `bash -n` exited 0 for each of the five, and ShellCheck 0.9.0 exited 0 for each. Stub cases only, with a stand-in `nats` and a regular file in place of `/dev/tty`: a failed positive control ended the V2 block with status 3, and a failed hidden password prompt ended each of the four client blocks with status 3 before any client call other than `nats --version`. Stub cases only: a client that reported 0.4.0 or 0.5.1, or a version the blocks cannot read, ended each of the four with status 2 before any other client call. Stub case only, with a stand-in `curl`: the V8 block with its host not substituted ended with status 2 and made no `curl` call. The run had no case for the other guard refusals, such as a placeholder left in a client block, an angle bracket, an `example.com` value, a wrong argument count, a non-ASCII host, a missing tool or an unreadable TLS file. It also had no case that made marker generation fail in the V3 publisher block. This is bounded shell and guard evidence, not CLI semantics or general bypass resistance.

REASONED: record of the one run this guide rests on, with its real cases and its stub cases told apart; no real case had a broker that admitted a connection negative, so the run supports the parts named here and is not a demonstration of each check. **The run** was made on 29 December 2026 with Bash 5.2.21 and ShellCheck 0.9.0. The run's output is not published with this guide. It pulled the image by the index digest in the introduction, and it downloaded the natscli 0.5.2 and 0.4.0 release archives, each of which matched the sha256 the run had pinned for it. `nats --version` from each binary ended with status 0 and printed one line on standard output, `0.5.2` and `0.4.0`. The run used the five fenced Bash fragments below, the V2 block, the three V3 blocks and the V8 block, as this guide prints them, with their input values filled in. **Real, server:** the server printed `nats-server: v2.15.4`, and the monitoring endpoint of the first broker named below reported go1.27.5. The V0 configuration test in the next paragraph exited 0 for the section 14 configuration with its six placeholders filled, and exited 1 for each of two malformed controls. The run also made a second configuration for the refused cases: the same filled file with four permission lines changed. In that copy `order-svc` may not publish to `orders.>`, `order-consumer` and `analytics-reader` may not subscribe to it, and `sys-admin` may not subscribe to its reply inbox. The V0 configuration test exited 0 for that copy as well. The run made a CA, a server pair and a client pair with `openssl`. **Two brokers:** the first broker started with the filled section 14 configuration as printed, on an internal Docker network, and logged `Server is ready`. A second broker started later in the run with the changed copy. **Real, natscli 0.5.2:** the V2 block and the three V3 blocks ran against both brokers; V2 and V3 give each result. Under section 14 as printed, the server allowed the control publish, the `orders.>` subscription, the marker publish and the `orders.lookup` request. The subjects that this broker refused were the two `billing` subject checks of V2 and a `$SYS.REQ.SERVER.PING` request by `order-svc`. The refused control publish, the refused `orders.>` subscription, the refused marker publish, the refused `orders.lookup` request and the refused reply inbox of `sys-admin` came from the second broker. On both brokers a refused request ended with client status 0 and the violation line, and so did the request whose reply inbox the second broker refused. A refused `nats pub` and a refused `nats sub` ended with client status 1. **Real, broker paused or stopped:** the V2 block ran twice more with natscli 0.5.2 against the first broker, through a pass-through `nats` that called the real client and noted its status. In one case the broker was paused with `docker pause` after the first control and resumed before the closing control. In the other case it was stopped for good after the first control. V2 gives both results. **Real, V8:** the V8 block ran as collector against the first broker, and as observer once that broker was stopped, both from the network namespace of the broker; V8 gives both results. **Real, natscli 0.4.0:** each of the four client blocks exited 2 with the older-than-0.5.2 refusal and no password prompt, and the first broker's `total_connections` count was 20 before and 20 after those four runs. **Real, container user:** section 6 and V1 give what the run saw with no user option and with `--user 10001:10001`. **Stub cases only:** a stand-in `nats`, with a regular file in place of `/dev/tty` inside a private mount namespace, gave the four client blocks chosen outputs and statuses, and a stand-in `curl` gave the V8 block chosen answers; V2, V3 and V8 give the results. A stub case shows which arm a block takes for a given output and status; it is not natscli, curl or broker behaviour. The run's summary counted 229 results as expected, no finding and none not run. **Not run:** a broker paused between two negatives only, V8 as observer from another host, a proxy in front of the monitoring port, an untrusted client certificate, and a server name that the certificate does not hold. Also not run: the exposed states, the queue and response-permission comparisons of V3, the comparisons of V4 to V7, V9 and V10 apart from the three system requests that V3 reports, and natscli releases other than 0.5.2 and 0.4.0.

REASONED: native-parsing procedure from the linked v2.15.4 configuration-test source, with one real run on the section 14 configuration and an altered copy of it; no result of that run concerns a JWT or include fixture. **Offline-capable, one real run on section 14 and an altered copy of it, not demonstrated for the others: native parsing.** With the pinned server and readable certificate, JWT, and include fixtures, run `timeout 10s nats-server -t -c selected.conf`. Repeat for every complete conditional configuration actually selected. Pair each valid fixture with a deliberately malformed configuration or unknown-field negative control. Successful parsing does not establish reachability, authorization, or secure placeholder replacement. In the real run of 29 December 2026 recorded above, this command exited 0 for the section 14 configuration with its six placeholders filled. It also exited 0 for the copy of that file with four permission lines changed, which the second broker of that run used. It exited 1 for each of two malformed controls, one of them with the server's parse error for a truncated map. That is section 14 and one altered copy of it: the run did not test the configuration blocks of the other sections. See [v2.15.4 configuration-test handling](https://raw.githubusercontent.com/nats-io/nats-server/v2.15.4/server/opts.go).

REASONED: generation procedure from the cited NATS key and JWT documentation; pinned tools and credential fixtures are unavailable. **Offline-capable, not demonstrated here: credential generation.** The NKey commands in section 1 and operator/account/user generation require installed pinned tools and a private writable store. Generation and local inspection need no broker; publication to a resolver and broker acceptance do.

REASONED: deployment-file and credential review from the configuration and credential recipes above; Python 3.14.4 text scanning detected placeholders in a copied section 14 example, found none in a substituted control and detected injected REPLACE_WITH_, documentation-address and example-domain controls. The Python text scanning demonstrates only those text checks, not native parsing or credential validity, and no selected deployment files or generated credentials were supplied. **Separate deployment-file check required:** scan the selected configuration, every included file, and referenced secret inputs for unresolved `REPLACE_WITH_` values and documentation addresses. Inspect generated key/JWT types and references with the appropriate tooling. A password such as `REPLACE_WITH_LONG_RANDOM_PASSWORD` can be syntactically valid, so `-t` is not a placeholder validator. An absence of placeholder text does not establish password strength or key ownership.

### V1. Running identity, effective configuration, and listeners (REASONED: inventory and isolation expectations from the linked hardening and configuration references; no running service or deployment namespace)

**REASONED: no service manager fixture or deployment network namespace is available; one real run of 29 December 2026 executed the inspect line below, and this label covers that line and the parts of V1 that the run did not execute.**

On the deployment host, run bounded inventory commands such as `timeout 10s ss -tlnp`, with sufficient privilege to identify owners. Read the whole listener inventory, including IPv6. For containers, inspect both the broker's network namespace and host-side published ports.

Inspect the actual process/service identity, loaded configuration path, startup arguments, startup logs, and effective file access. Compare them with sections 6 and 13. Inspect effective limits through the allowed monitoring path and JetStream account information, rather than assuming package defaults.

For a container started as section 6 describes, run `docker inspect --format '{{.Config.User}}' NAME` on the Docker host, with the container's name in place of `NAME`. Fixed: it prints `10001:10001`, or the numeric user you chose. Exposed: it prints an empty line, which means that no user was set, and the official image then runs `nats-server` as root. In the real run of 29 December 2026 that V0 records, this line printed an empty value for a container started with no user option and `10001:10001` for one started with `--user 10001:10001`.

Exposed versus fixed: root execution, broadly readable secrets, unintended writable paths, and public listeners become the dedicated service identity, necessary file access, and intended bindings. Offline file inspection cannot establish what the running process actually experiences.

Inventory 4222, 8222, and every enabled peer or protocol listener, including 6222, 7422, 7222, MQTT, and WebSockets. Use the actual configured ports. See [hardening](https://docs.nats.io/learn/deployment/hardening) and [configuration](https://docs.nats.io/reference/config).

### V2. Authentication, TLS, and out-of-scope subjects (REASONED: authentication, TLS and subject-permission comparisons from the cited NATS, pinned CLI, client library and Go sources; one real run and stub cases of the block, no broker that admitted a negative)

**REASONED: one real run of 29 December 2026 ran the block below, no broker of that run admitted a connection negative, and an admitted one is a stub case only; the repeat runs and the exposed states listed after the block were not run and keep this label, which covers both.**

The CLI reads saved contexts and environment settings before defaults. Each block clears inherited `NATS_*` settings and uses `--no-context`. This prevents a supposedly anonymous check from silently inheriting a token, user, seed, credentials file, or proxy setting. A fully clean `env -i` launch is another way to isolate ambient settings, but required credentials must still be supplied deliberately.

Paste the whole subshell after substituting all four values. These probes accept a DNS hostname or IPv4 address, without a scheme, port, or embedded credentials. TLS paths and the username are exported inside the guarded subshell. The password is read from the terminal and never exported or passed as a command argument: natscli binds `--password` to `NATS_PASSWORD` and lists no stdin input for it among its global flags (`nats/main.go` line 68 and lines 66 to 99 at v0.5.2; the binding is the same at v0.4.0), so each `nats` command that needs it receives it as a one-command `NATS_PASSWORD="$pw"` prefix assignment. That moves the password out of argv, not out of reach: it can remain readable through `/proc/<pid>/environ` by the same user and by root while that `nats` command, or the `timeout` that runs it, is running. Environment secrets still require a trusted local execution account. Paste the password alone at the hidden prompt: a multi-line paste leaves every line after the first for your shell to run.

The first publish is the allowed control. The subsequent operations deliberately test missing credentials, a wrong password, a missing client certificate, and forbidden publish/subscribe subjects. After the third of them the allowed publish runs once more, as a closing control. The block decides these five publishes by what the client printed as well as by its status, because the status alone is not reliable: in the real run recorded in V0, natscli 0.5.2 ended with 0 after the server refused a request, and printed the violation line. The allowed control passes only when the client ends with 0 and prints its `Published` line with no permission violation; otherwise the block exits 3. A connection negative counts as admitted, and the block exits 1, when the client prints a `Published` line or a server permission violation, since either shows the broker accepted the connection. A negative counts as refused only when the client failed and printed the refusal text of its kind. For the two password negatives that text is `Authorization Violation`. For the negative without a client certificate it is `tls error: connection closed by remote after TLS handshake` or `tls: certificate required`. Every other end of a negative is inconclusive, and the block then exits 3. That covers a timeout or a client that did not run (status 124 to 127), a killed client (status 137 or 139), status 0 without a `Published` line, output that holds `nats: timeout` or `i/o timeout`, and a failure with any other text. The block looks for the killed statuses and the two time-out texts before it looks for a refusal text, so a refusal text beside either of them is not counted. A slow or paused broker that would admit the client can end the client by its own `--timeout 3s`, which is why a time-out is never a refusal. `nats: timeout` is the client library's time-out error (`nats.go` line 120 at v1.56.0), and no real case of the run that V0 records printed it. `i/o timeout` is not in the files read for this guide. It rests on that run, in which natscli 0.5.2 printed it for each negative against a paused broker. The failures with any other text include `no servers available for connection`, which the client library holds for a client that reached no server (`nats.go` line 127 at v1.56.0). A refusal text alone does not show that the broker was there. The library returns the `connection closed by remote after TLS handshake` text for any end of stream or closed connection that follows a completed handshake (`nats.go` lines 2947 to 2953). So the block repeats the allowed publish after the third negative and judges it as it judged the first control. Unless that closing control ends with 0 and prints its `Published` line with no permission violation, the block prints `INCONCLUSIVE` and exits 3. A finding still exits 1 beside an inconclusive result. The block exits 0 only when the first control passed, each negative printed its refusal text and the closing control passed. The closing control shows that the broker was there at the end, not at every moment between the attempts. One narrow window stays open. A broker, balancer or proxy may close only the connection without a client certificate, after its TLS handshake and for another reason, and the client then prints that same text. The block then prints `refused without a client certificate`, and it exits 0 when the closing control passes. Confirm in the broker's log that the missing certificate was the reason. The two subject checks are printed but not classified, so a 0 says nothing about them: read each diagnostic. Where the refusal texts come from: in the real run that V0 records, natscli 0.5.2 printed `Authorization Violation` for each password negative. For a missing certificate the block accepts either of two texts. In that real run natscli 0.5.2 printed one of them, `tls: certificate required`. No real case of the run printed the other, `tls error: connection closed by remote after TLS handshake`: that text rests on the library source, and stub cases alone show the block accepting it. natscli v0.5.2 names nats.go v1.56.0 (`go.mod` line 25), whose `nats.go` line 2953 builds that text by joining it to `nats: tls error` (line 162). `tls: certificate required` is also Go's text for the TLS alert of that name (`crypto/tls/alert.go` lines 96 and 101 to 104 at go1.26.8); the Go version that built the 0.5.2 release binary was not established. The block does not match the wider `remote error: tls: `: every alert text in that Go file begins with `tls: `, so it would take alerts such as `bad certificate` and `protocol version not supported` as well (lines 72 and 83). A refusal over the missing certificate that the client reports with any other text therefore ends as inconclusive. The same library file holds `authorization violation` in lower case (lines 79 and 122); the block matches the capitalized form that the run printed, and where the client takes that form from was not read. An earlier form of this block took other failures of a connection negative for a refusal, which was a fault of this guide. If you relied on a pass from that form, run this block once more. In the run of 29 December 2026 that V0 records, `bash -n` under Bash 5.2.21 exited 0 and ShellCheck 0.9.0 exited 0 for this block. Real, with natscli 0.5.2, against the broker that ran section 14 as printed: both controls passed, each negative printed its refusal text, and the block exited 0 and reported that no connection negative was admitted. The two subject checks then printed `Permissions Violation for Publish to "billing.charge"` and `Permissions Violation for Subscription to "billing.>"`, each with client status 1. Real, with natscli 0.5.2, against that broker paused by `docker pause` after the first control and resumed before the closing control: the client ended each negative with status 1 and a line that ends in `i/o timeout`. The first of those lines was `nats: error: read tcp 127.0.0.1:52018->127.0.0.1:4222: i/o timeout`. In that paused case the closing control passed, and the block printed `INCONCLUSIVE` for each of the three negatives, counted none as refused and exited 3. Real, with natscli 0.5.2, against that broker stopped for good after the first control: the client ended each negative, the closing control and both subject checks with status 1. Each time it printed `nats: error: nats: no servers available for connection`. In that stopped case the block printed `INCONCLUSIVE` for each of the three negatives and for the closing control, counted none as refused and exited 3. A broker paused between two negatives only was not run. Real, with natscli 0.5.2, against the second broker that V0 names, whose changed configuration refuses `orders.>` to `order-svc`: the server refused the allowed publish, and the block exited 3 and said that the server refused it with a permission violation. Real, with natscli 0.4.0: the block exited 2 with no password prompt. Stub cases only, with a stand-in `nats`: an admitted negative exited 1, and it still exited 1 beside an inconclusive negative or a failed closing control. Stub cases only: a negative that ended with status 124, or with status 0 and no `Published` line, exited 3. Stub cases only: `no servers available for connection` with client status 1 exited 3 in the first, the second and the third negative, and so did the refusal text of the other kind of negative. Stub cases only: `nats: timeout` or `i/o timeout` with client status 1 exited 3, and `nats: timeout` beside either refusal text exited 3. Stub cases only: client status 137 exited 3 with no output, and status 137 or 139 beside a refusal text exited 3. Stub cases only: a failed closing control exited 3, and a certificate negative that printed the `connection closed by remote after TLS handshake` text counted as refused and the block exited 0. Stub cases only: a client that wrote a warning to standard error and `0.5.2` to standard output went on to the client calls, and one that wrote `0.5.2` to standard error alone exited 2. Stub cases only: a client reporting 0.5.1 or a version the block cannot read exited 2, a later version went on to the client calls, and a failed prompt exited 3. The block captures each client command's output, prints it to standard error once that command has ended, and classifies the captured copy; it uses no `tee`. A missing `nats` or `timeout` is refused with 2. So, before the prompt, is a natscli older than 0.5.2, or one whose version the block cannot read. The reason is in the client source. At v0.4.0 the connection options set the asynchronous error handler twice, and the second prints the error only under `--trace` (`cli/util.go` lines 280 to 292). At v0.5.2 the one handler prints it unless it is a slow-consumer error without `--trace` (lines 271 to 277). That a server permission violation reaches this handler, and that the second handler replaces the first at v0.4.0, is this guide's inference: the client library was read only at the lines of `nats.go` that this section names. Releases between 0.4.0 and 0.5.2 were not read either. `nats --version` prints the string that `getVersion` returns (`nats/main.go` lines 56 and 108 to 119 at v0.5.2): the version set at build time, else the module version, else `development`. The block accepts one line of three dot-separated numbers without leading zeros, with or without a leading `v`, such as `0.5.2` or `v0.5.2`. It refuses every other form with 2, a `development` build and a pseudo-version included. The block reads the version from standard output alone. A warning that a wrapper or the locale writes to standard error therefore does not spoil the version line; the block does not capture standard error, so it reaches the terminal. A client that prints its version on standard error alone is refused with 2. The block does not show what standard output held, so a reader who sees `cannot read a MAJOR.MINOR.PATCH version from nats --version; not probing` runs `nats --version` to see it. A version later than 0.5.2 passes. In the real run that V0 records, the 0.5.2 and 0.4.0 release binaries each printed one line on standard output, `0.5.2` and `0.4.0`, with status 0. Later releases were not run, and an unexpected form refuses.

```bash
# Authentication, TLS and subject permissions. Expected outcomes and vendor sources are recorded in this section.
(
  trap - DEBUG RETURN ERR  # assumes a clean shell (CONTRIBUTING rule 7): no inherited DEBUG trap, extdebug, function or alias
  set +x +a +e
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_NATS_HOST' 'REPLACE_WITH_CLIENT_CERT_FILE' 'REPLACE_WITH_CLIENT_KEY_FILE' 'REPLACE_WITH_CA_FILE'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo 'paste the whole block; not probing'; exit 2; }
  shift
  [ "$#" -eq 4 ] || { echo 'provide exactly 4 values; not probing'; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  { command -v nats && command -v timeout; } >/dev/null || { echo 'nats or timeout is not installed here; not probing'; exit 2; }
  case "$1" in ''|*REPLACE_WITH_*|*'<'*|*'>'*|*example.com*) echo 'substitute the host'; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the client certificate file path
  case "$2" in ''|*REPLACE_WITH_*|*'<'*|*'>'*|*example.com*) echo 'substitute the certificate path'; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the client key file path
  case "$3" in ''|*REPLACE_WITH_*|*'<'*|*'>'*|*example.com*) echo 'substitute the key path'; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the CA file path
  case "$4" in ''|*REPLACE_WITH_*|*'<'*|*'>'*|*example.com*) echo 'substitute the CA path'; exit 2 ;; esac
  case "$1" in *[!ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.-]*|-*) echo 'use a DNS hostname or IPv4 address only'; exit 2 ;; esac
  { unset -n v f pw srv opts marker out st ver NATS_USER NATS_PASSWORD NATS_CERT NATS_KEY NATS_CA &&
    unset -v v f pw srv opts marker out st ver NATS_USER NATS_PASSWORD NATS_CERT NATS_KEY NATS_CA; } 2>/dev/null ||
    { echo 'cannot clear the variables this block uses; not probing'; exit 2; }
  { unset -n IFS; } 2>/dev/null || { echo 'a readonly IFS is set in this shell; not probing'; exit 2; }
  for v in "${!NATS_@}"; do
    { unset -n "$v" && unset -v "$v"; } 2>/dev/null || { echo "cannot clear ambient $v; not probing"; exit 2; }
  done
  ver=$(timeout 10s nats --version) || ver=''   # standard output alone; what the client writes to standard error goes to your terminal, not into the version
  ver=${ver#v}   # a build prints its version alone on one line, as 0.5.2 or v0.5.2
  case "$ver" in
    ''|*[!0123456789.]*|.*|*.|*..*|*.*.*.*) ver='' ;;   # digits and dots only, so one line and at most three parts
    0[0123456789]*|*.0[0123456789]*) ver='' ;;         # no part with a leading zero
    *.*.*) ;;                                           # MAJOR.MINOR.PATCH
    *) ver='' ;;
  esac
  case "$ver" in
    '') echo 'cannot read a MAJOR.MINOR.PATCH version from nats --version; not probing'; exit 2 ;;
    0.[01234].*|0.5.[01]) echo "natscli $ver is older than 0.5.2 and may print no permission violation line; not probing"; exit 2 ;;
  esac
  for f in "$2" "$3" "$4"; do
    [ -r "$f" ] || { echo 'a TLS fixture is unreadable; not probing'; exit 2; }
  done
  export NATS_CERT="$2" NATS_KEY="$3" NATS_CA="$4"
  srv="nats://$1:4222"
  IFS= read -r -s -t 60 -p 'order-svc password: ' pw < /dev/tty || { echo 'password input failed'; exit 3; }
  printf '\n'
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the order-svc password read at the hidden prompt
  case "$pw" in ''|*REPLACE_WITH_*|*'<'*|*'>'*|*example.com*) echo 'supply a real password'; exit 2 ;; esac
  export NATS_USER=order-svc || { echo 'credential export failed'; exit 2; }
  [ "$NATS_USER" = order-svc ] || { echo 'username mismatch'; exit 2; }
  opts=(--no-context --server "$srv" --timeout 3s --inbox-prefix _INBOX.order-svc)
  out=$(NATS_PASSWORD="$pw" timeout 10s nats "${opts[@]}" pub orders.created hi 2>&1)
  st=$?
  printf '%s\n' "$out" >&2
  case "$st:$out" in
    *'Permissions Violation for '*) echo 'positive control failed; stop: the server refused the allowed publish with a permission violation'; exit 3 ;;
    0:*'Published '*' bytes to '*) ;;   # status 0 and the client's own publish line: the control passed
    *) echo 'positive control failed; stop'; exit 3 ;;
  esac
  set -- "$1" "$2" "$3" "$4" 0   # the four values, then the block's status so far: 1 for a finding outranks 3 for an inconclusive result
  unset NATS_USER
  out=$(timeout 10s nats "${opts[@]}" pub orders.created hi 2>&1)
  st=$?
  printf '%s\n' "$out" >&2
  case "$st:$out" in
    *'Published '*' bytes to '*|*'Permissions Violation for '*) echo 'FINDING: the broker admitted a client without credentials'; set -- "$1" "$2" "$3" "$4" 1 ;;
    124:*|125:*|126:*|127:*) echo 'INCONCLUSIVE: the attempt without credentials timed out or did not run'; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
    0:*) echo 'INCONCLUSIVE: the attempt without credentials ended with status 0 but printed no Published line'; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
    137:*|139:*) echo "INCONCLUSIVE: the attempt without credentials ended with status $st, so the client was killed and nothing is counted as a refusal"; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
    *'nats: timeout'*|*'i/o timeout'*) echo "INCONCLUSIVE: the attempt without credentials ended with status $st and a time-out text, so a slow or paused broker is not counted as a refusal"; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
    *'Authorization Violation'*) echo 'refused without credentials: the client printed Authorization Violation' ;;
    *) echo 'INCONCLUSIVE: the attempt without credentials failed without Authorization Violation in its output, so it is not counted as a refusal'; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
  esac
  export NATS_USER=order-svc
  out=$(NATS_PASSWORD="wrong-$pw" timeout 10s nats "${opts[@]}" pub orders.created hi 2>&1)
  st=$?
  printf '%s\n' "$out" >&2
  case "$st:$out" in
    *'Published '*' bytes to '*|*'Permissions Violation for '*) echo 'FINDING: the broker admitted a wrong password'; set -- "$1" "$2" "$3" "$4" 1 ;;
    124:*|125:*|126:*|127:*) echo 'INCONCLUSIVE: the wrong-password attempt timed out or did not run'; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
    0:*) echo 'INCONCLUSIVE: the wrong-password attempt ended with status 0 but printed no Published line'; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
    137:*|139:*) echo "INCONCLUSIVE: the wrong-password attempt ended with status $st, so the client was killed and nothing is counted as a refusal"; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
    *'nats: timeout'*|*'i/o timeout'*) echo "INCONCLUSIVE: the wrong-password attempt ended with status $st and a time-out text, so a slow or paused broker is not counted as a refusal"; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
    *'Authorization Violation'*) echo 'refused the wrong password: the client printed Authorization Violation' ;;
    *) echo 'INCONCLUSIVE: the wrong-password attempt failed without Authorization Violation in its output, so it is not counted as a refusal'; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
  esac
  unset NATS_CERT NATS_KEY
  out=$(NATS_PASSWORD="$pw" timeout 10s nats "${opts[@]}" pub orders.created hi 2>&1)
  st=$?
  printf '%s\n' "$out" >&2
  case "$st:$out" in
    *'Published '*' bytes to '*|*'Permissions Violation for '*) echo 'FINDING: the broker admitted a client without a client certificate'; set -- "$1" "$2" "$3" "$4" 1 ;;
    124:*|125:*|126:*|127:*) echo 'INCONCLUSIVE: the attempt without a client certificate timed out or did not run'; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
    0:*) echo 'INCONCLUSIVE: the attempt without a client certificate ended with status 0 but printed no Published line'; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
    137:*|139:*) echo "INCONCLUSIVE: the attempt without a client certificate ended with status $st, so the client was killed and nothing is counted as a refusal"; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
    *'nats: timeout'*|*'i/o timeout'*) echo "INCONCLUSIVE: the attempt without a client certificate ended with status $st and a time-out text, so a slow or paused broker is not counted as a refusal"; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
    *'tls error: connection closed by remote after TLS handshake'*|*'tls: certificate required'*) echo 'refused without a client certificate: the client printed one of the two TLS refusal texts; the closing control below shows whether the broker was still there' ;;
    *) echo 'INCONCLUSIVE: the attempt without a client certificate failed without either TLS refusal text in its output, so it is not counted as a refusal'; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
  esac
  export NATS_CERT="$2" NATS_KEY="$3"
  out=$(NATS_PASSWORD="$pw" timeout 10s nats "${opts[@]}" pub orders.created hi 2>&1)   # the closing control: the allowed publish once more
  st=$?
  printf '%s\n' "$out" >&2
  case "$st:$out" in
    *'Permissions Violation for '*) echo 'INCONCLUSIVE: the closing control failed: the server refused the allowed publish with a permission violation, so no refusal above is counted'; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
    0:*'Published '*' bytes to '*) ;;   # status 0 and the client's own publish line, as for the first control: the broker was still there
    *) echo 'INCONCLUSIVE: the closing control failed: the allowed publish no longer passes, so the broker may have stopped and no refusal above is counted'; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
  esac
  NATS_PASSWORD="$pw" timeout 10s nats "${opts[@]}" pub billing.charge hi
  echo "billing.charge publish exited $?; not classified here, so read the permission diagnostic above"
  NATS_PASSWORD="$pw" timeout 6s nats "${opts[@]}" sub 'billing.>' --count 1
  echo "billing.> subscription exited $?; not classified here, so read the permission diagnostic above"
  case "$5" in 1|3) exit "$5" ;; esac
  echo 'no connection negative was admitted: each was refused with its expected text and the closing control passed; the two subject checks above are unclassified observations'
  exit 0
)
```

Exposed versus fixed:

- With password authentication absent, omitted/wrong credentials can be admitted; the fixed password-user recipe must report an authentication rejection.
- Without required client verification, a client lacking a trusted certificate can be admitted; the fixed recipe must reject the missing certificate. Repeat the complete block with an untrusted but readable client certificate/key pair: its initial positive-control command must instead fail with the corresponding TLS diagnostic.
- A client that fails to check server identity can accept the wrong endpoint identity. Repeat against an authorized DNS alias that reaches the same test listener but is absent from the server certificate SANs. Require a hostname-validation diagnostic, while the correct hostname succeeds.
- Broad permissions permit `billing.charge` publication and `billing.>` subscription; the fixed `order-svc` must produce the corresponding permission violations.

If using `verify_and_map` instead, the positive control is a correctly mapped certificate; absent, untrusted, and unmapped certificates are distinct negative cases. Do not describe a password as mandatory for that alternative.

See [authentication](https://docs.nats.io/learn/security/authentication-basics), [TLS](https://docs.nats.io/reference/config/tls/), [authorization](https://docs.nats.io/learn/security/authorization), and [pinned CLI credential handling](https://raw.githubusercontent.com/nats-io/natscli/v0.5.2/cli/util.go).

### V3. Actual delivery, queue restrictions, and bounded replies (REASONED: delivery, queue, reply and request-helper procedures from the cited permissions and pinned CLI sources; one real run and stub cases of the three blocks, queue and response-permission comparisons not run; Python 3.14.4 json.load accepted the request-helper JSON body and rejected 1 truncated control; JSON syntax alone does not establish delivery, queue restrictions or reply permissions)

**REASONED: one real run of 29 December 2026 ran the three blocks below, and stub cases covered further arms of them; the queue and response-permission comparisons were not run, and this label covers all of these.**

A successful publish message or a quiet subscriber is insufficient proof of delivery. In a quiet fixture, start terminal 1, then wait a few seconds after the password, or confirm the subscription on the monitoring endpoint, since terminal 1 prints nothing until its client ends. Then run terminal 2 while terminal 1 is still active. The consumer must print the exact marker from terminal 2.

Terminal 1 is self-contained and reads its password inside the guarded subshell. Each V3 block ends with one explicit status, and decides it by what the client printed as well as by the client's status. In the real run recorded in V0, natscli 0.5.2 ended a refused request with status 0 and printed the violation line, which is why the request block reads the line and not the status. The consumer and the request block look first for output that holds both the server's permission violation text and the client's own receive line. A delivered message or a reply body can carry that text, so the block then prints `INCONCLUSIVE` and exits 3. Each block next looks for the permission violation of its own step: a refused subscription for the consumer, a refused publish for the publisher, and a refused publish to the request subject for the request block. It then prints `REFUSED` and exits 3, whatever the client's status. A violation of any other kind is no refusal of the step, so the block prints `INCONCLUSIVE` with the reason and exits 3. In the request block that covers a refused subscription to the reply inbox: no reply can then arrive, but the request may have been delivered. Otherwise the consumer exits 0 when the client ended with 0 and printed a `Received on` line, which it does not classify. The publisher exits 0 when the client ended with 0 and printed its `Published` line, which is not delivery. The request block exits 0 when the client ended with 0 and printed a `Received with rtt` line, which it does not classify. Anything else is inconclusive and exits 3. Status 3 alone does not separate a refusal from an inconclusive result; the printed line does. Each block captures the client's output, prints it to standard error once the client has ended, and classifies the captured copy. None uses `tee`, so the consumer shows nothing until its client ends, within 45 seconds. Each refuses with 2, before it prompts, when `nats` or `timeout` is not installed, when natscli is older than 0.5.2, or when its version cannot be read, as V2 describes. Each reads the version from standard output alone, as V2 describes. In the run of 29 December 2026 that V0 records, `bash -n` under Bash 5.2.21 and ShellCheck 0.9.0 each exited 0 for the three blocks. Real, with natscli 0.5.2, against the broker that ran section 14 as printed: the consumer exited 0 and printed the exact marker that the publisher sent, and the publisher exited 0 with a subscriber and with none. A request with a responder exited 0, and so did a `$SYS.REQ.SERVER.PING` request by `sys-admin`. The responder, and the sender of the message body that holds the violation text, were small test clients of the run, not natscli. A request with no responder ended as `no reply seen`, with client status 0 and exit 3. A `$SYS.REQ.SERVER.PING` request by `order-svc`, which section 14 refuses, ended as `REFUSED` with client status 0 and exit 3. A message body and a reply body holding the violation text each ended as `INCONCLUSIVE` with exit 3. A subscription that received nothing ended with status 124 and exit 3. Real, with natscli 0.5.2, against the second broker that V0 names, whose changed configuration refuses `orders.>`: the consumer's subscription and the publisher's publish each ended as `REFUSED` with client status 1 and exit 3. The `orders.lookup` request ended there as `REFUSED` with client status 0 and exit 3. That broker also refuses `sys-admin` its reply inbox. A `$SYS.REQ.SERVER.PING` request by `sys-admin` made the client print `Permissions Violation for Subscription to "_INBOX.sys-admin.xCUE0W3wHXDOLSJYShC7X0.Zp8bouiB"` there and end with status 0. The block then printed `INCONCLUSIVE (client status 0): the server refused the subscription to the reply inbox, not this request, which may have been delivered; read the output above` and exited 3. The run does not show whether that request was delivered. Real, with natscli 0.4.0: each block exited 2 with no password prompt. Stub cases only, with a stand-in `nats`: a violation of the block's own step ended each block as `REFUSED` with exit 3, for client status 1 and for client status 0. Stub cases only, each ending as `INCONCLUSIVE` with exit 3: a publish violation in the consumer block, a subscription violation in the publisher block with and without a `Published` line, and a publish violation for another subject in the request block. Stub cases only: a refused reply inbox ended the request block as `INCONCLUSIVE` with exit 3 for client status 1 and for client status 0, and beside a violation for the request subject it ended as `REFUSED`. Stub cases only: a request that ended with status 124 exited 3, a publish with no `Published` line exited 3, and a receive, publish or reply line beside client status 1 exited 3. Stub cases only: a client reporting 0.5.1 or a version the blocks cannot read exited 2, a later version went on to the client call, and a failed prompt exited 3. The `Received on` line is printed at `cli/sub_command.go` line 1336 at v0.5.2 (line 1115 at v0.4.0). The `Published` and `Received with rtt` lines are not in the three client files read. Their wording rests only on the real run recorded in V0, in which the publisher and the request block matched them in the output of natscli 0.5.2. The blocks refuse a natscli older than 0.5.2 for the source reason V2 gives: use 0.5.2 or a later release. Paste the password alone at the hidden prompt: a multi-line paste leaves every line after the first for your shell to run. Piping a password to `nats sub` does not configure authentication; in the CLI v0.5.2 source, a username without a password is treated as a token (`cli/util.go` lines 551 to 552).

```bash
# Subscriber delivery control. Expected outcomes and vendor sources are recorded in this section.
(
  trap - DEBUG RETURN ERR  # assumes a clean shell (CONTRIBUTING rule 7): no inherited DEBUG trap, extdebug, function or alias
  set +x +a +e
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_NATS_HOST' 'REPLACE_WITH_CONSUMER_CERT_FILE' 'REPLACE_WITH_CONSUMER_KEY_FILE' 'REPLACE_WITH_CA_FILE'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo 'paste the whole block; not probing'; exit 2; }
  shift
  [ "$#" -eq 4 ] || { echo 'provide exactly 4 values; not probing'; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  { command -v nats && command -v timeout; } >/dev/null || { echo 'nats or timeout is not installed here; not probing'; exit 2; }
  case "$1" in ''|*REPLACE_WITH_*|*'<'*|*'>'*|*example.com*) echo 'substitute the host'; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the consumer certificate file path
  case "$2" in ''|*REPLACE_WITH_*|*'<'*|*'>'*|*example.com*) echo 'substitute the certificate path'; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the consumer key file path
  case "$3" in ''|*REPLACE_WITH_*|*'<'*|*'>'*|*example.com*) echo 'substitute the key path'; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the CA file path
  case "$4" in ''|*REPLACE_WITH_*|*'<'*|*'>'*|*example.com*) echo 'substitute the CA path'; exit 2 ;; esac
  case "$1" in *[!ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.-]*|-*) echo 'use a DNS hostname or IPv4 address only'; exit 2 ;; esac
  { unset -n v f pw srv opts marker out st ver NATS_USER NATS_PASSWORD NATS_CERT NATS_KEY NATS_CA &&
    unset -v v f pw srv opts marker out st ver NATS_USER NATS_PASSWORD NATS_CERT NATS_KEY NATS_CA; } 2>/dev/null ||
    { echo 'cannot clear the variables this block uses; not probing'; exit 2; }
  { unset -n IFS; } 2>/dev/null || { echo 'a readonly IFS is set in this shell; not probing'; exit 2; }
  for v in "${!NATS_@}"; do
    { unset -n "$v" && unset -v "$v"; } 2>/dev/null || { echo "cannot clear ambient $v; not probing"; exit 2; }
  done
  ver=$(timeout 10s nats --version) || ver=''   # standard output alone; what the client writes to standard error goes to your terminal, not into the version
  ver=${ver#v}   # a build prints its version alone on one line, as 0.5.2 or v0.5.2
  case "$ver" in
    ''|*[!0123456789.]*|.*|*.|*..*|*.*.*.*) ver='' ;;   # digits and dots only, so one line and at most three parts
    0[0123456789]*|*.0[0123456789]*) ver='' ;;         # no part with a leading zero
    *.*.*) ;;                                           # MAJOR.MINOR.PATCH
    *) ver='' ;;
  esac
  case "$ver" in
    '') echo 'cannot read a MAJOR.MINOR.PATCH version from nats --version; not probing'; exit 2 ;;
    0.[01234].*|0.5.[01]) echo "natscli $ver is older than 0.5.2 and may print no permission violation line; not probing"; exit 2 ;;
  esac
  for f in "$2" "$3" "$4"; do
    [ -r "$f" ] || { echo 'a TLS fixture is unreadable; not probing'; exit 2; }
  done
  export NATS_CERT="$2" NATS_KEY="$3" NATS_CA="$4"
  srv="nats://$1:4222"
  IFS= read -r -s -t 60 -p 'order-consumer password: ' pw < /dev/tty || { echo 'password input failed'; exit 3; }
  printf '\n'
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the order-consumer password read at the hidden prompt
  case "$pw" in ''|*REPLACE_WITH_*|*'<'*|*'>'*|*example.com*) echo 'supply a real password'; exit 2 ;; esac
  export NATS_USER=order-consumer || { echo 'credential export failed'; exit 2; }
  out=$(NATS_PASSWORD="$pw" timeout 45s nats --no-context --server "$srv" --timeout 3s sub 'orders.>' --count 1 2>&1)
  st=$?
  printf '%s\n' "$out" >&2
  case "$st:$out" in
    *'Permissions Violation for '*'] Received on "'*|*'] Received on "'*'Permissions Violation for '*) echo "INCONCLUSIVE (client status $st): the output above holds both a received message and the permission violation text, which a message body can carry; read it"; exit 3 ;;
    *'Permissions Violation for Subscription to "'*) echo "REFUSED (client status $st): the server refused this subscription with the permission violation above"; exit 3 ;;
    *'Permissions Violation for '*) echo "INCONCLUSIVE (client status $st): the permission violation above is not for a subscription, so it is no refusal of this one; read it"; exit 3 ;;
    0:*'] Received on "'*) echo 'a message arrived; compare it with the marker terminal 2 printed, since this block does not classify it'; exit 0 ;;
    *'] Received on "'*) echo "a message was printed but the client ended with status $st; inconclusive, so read the output above"; exit 3 ;;
    *) echo "no delivery observed (status $st): silence, a timeout or a rejection is inconclusive here; read the diagnostic above"; exit 3 ;;
  esac
)
```

Terminal 2 independently establishes its target, TLS configuration, and credentials; it cannot inherit variables from terminal 1's subshell. Paste its password alone at the hidden prompt too: a multi-line paste leaves every line after the first for your shell to run.

```bash
# Publisher delivery control. Expected outcomes and vendor sources are recorded in this section.
(
  trap - DEBUG RETURN ERR  # assumes a clean shell (CONTRIBUTING rule 7): no inherited DEBUG trap, extdebug, function or alias
  set +x +a +e
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_NATS_HOST' 'REPLACE_WITH_CLIENT_CERT_FILE' 'REPLACE_WITH_CLIENT_KEY_FILE' 'REPLACE_WITH_CA_FILE'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo 'paste the whole block; not probing'; exit 2; }
  shift
  [ "$#" -eq 4 ] || { echo 'provide exactly 4 values; not probing'; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  { command -v nats && command -v timeout; } >/dev/null || { echo 'nats or timeout is not installed here; not probing'; exit 2; }
  case "$1" in ''|*REPLACE_WITH_*|*'<'*|*'>'*|*example.com*) echo 'substitute the host'; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the client certificate file path
  case "$2" in ''|*REPLACE_WITH_*|*'<'*|*'>'*|*example.com*) echo 'substitute the certificate path'; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the client key file path
  case "$3" in ''|*REPLACE_WITH_*|*'<'*|*'>'*|*example.com*) echo 'substitute the key path'; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the CA file path
  case "$4" in ''|*REPLACE_WITH_*|*'<'*|*'>'*|*example.com*) echo 'substitute the CA path'; exit 2 ;; esac
  case "$1" in *[!ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.-]*|-*) echo 'use a DNS hostname or IPv4 address only'; exit 2 ;; esac
  { unset -n v f pw srv opts marker out st ver NATS_USER NATS_PASSWORD NATS_CERT NATS_KEY NATS_CA &&
    unset -v v f pw srv opts marker out st ver NATS_USER NATS_PASSWORD NATS_CERT NATS_KEY NATS_CA; } 2>/dev/null ||
    { echo 'cannot clear the variables this block uses; not probing'; exit 2; }
  { unset -n IFS; } 2>/dev/null || { echo 'a readonly IFS is set in this shell; not probing'; exit 2; }
  for v in "${!NATS_@}"; do
    { unset -n "$v" && unset -v "$v"; } 2>/dev/null || { echo "cannot clear ambient $v; not probing"; exit 2; }
  done
  ver=$(timeout 10s nats --version) || ver=''   # standard output alone; what the client writes to standard error goes to your terminal, not into the version
  ver=${ver#v}   # a build prints its version alone on one line, as 0.5.2 or v0.5.2
  case "$ver" in
    ''|*[!0123456789.]*|.*|*.|*..*|*.*.*.*) ver='' ;;   # digits and dots only, so one line and at most three parts
    0[0123456789]*|*.0[0123456789]*) ver='' ;;         # no part with a leading zero
    *.*.*) ;;                                           # MAJOR.MINOR.PATCH
    *) ver='' ;;
  esac
  case "$ver" in
    '') echo 'cannot read a MAJOR.MINOR.PATCH version from nats --version; not probing'; exit 2 ;;
    0.[01234].*|0.5.[01]) echo "natscli $ver is older than 0.5.2 and may print no permission violation line; not probing"; exit 2 ;;
  esac
  for f in "$2" "$3" "$4"; do
    [ -r "$f" ] || { echo 'a TLS fixture is unreadable; not probing'; exit 2; }
  done
  export NATS_CERT="$2" NATS_KEY="$3" NATS_CA="$4"
  srv="nats://$1:4222"
  IFS= read -r -s -t 60 -p 'order-svc password: ' pw < /dev/tty || { echo 'password input failed'; exit 3; }
  printf '\n'
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the order-svc password read at the hidden prompt
  case "$pw" in ''|*REPLACE_WITH_*|*'<'*|*'>'*|*example.com*) echo 'supply a real password'; exit 2 ;; esac
  export NATS_USER=order-svc || { echo 'credential export failed'; exit 2; }
  marker=$(date +%s%N) || { echo 'marker generation failed; not publishing'; exit 3; }
  [ -n "$marker" ] || { echo 'marker generation failed; not publishing'; exit 3; }
  marker="marker-$marker"
  printf 'Expected delivery: %s\n' "$marker"
  out=$(NATS_PASSWORD="$pw" timeout 10s nats --no-context --server "$srv" --timeout 3s \
    --inbox-prefix _INBOX.order-svc pub orders.created "$marker" 2>&1)
  st=$?
  printf '%s\n' "$out" >&2
  case "$st:$out" in
    *'Permissions Violation for Publish to "'*) echo "REFUSED (client status $st): the server refused this publish with the permission violation above"; exit 3 ;;
    *'Permissions Violation for '*) echo "INCONCLUSIVE (client status $st): the permission violation above is not for a publish, so it is no refusal of this one; read it"; exit 3 ;;
    0:*'Published '*' bytes to '*) echo 'the publish returned 0, which is not delivery: confirm terminal 1 printed the marker above'; exit 0 ;;
    *'Published '*' bytes to '*) echo "a publish line was printed but the client ended with status $st; inconclusive"; exit 3 ;;
    *) echo "no publish was confirmed (status $st); inconclusive"; exit 3 ;;
  esac
)
```

For queue comparisons, rerun the complete consumer block with the `order-worker` identity, its password and certificate fixtures, and replace the final subscription arguments with `sub orders.lookup --queue order-workers --count 1`. Publish a unique marker to `orders.lookup` using the complete publisher block. Then repeat with `--queue other-workers` and with no queue option. The exposed broad subscription grant accepts these forms; the fixed worker must receive through `order-workers` and reject the other forms. Test both acceptance and actual marker delivery. Do not grant the worker a bare `orders.lookup` permission to make a failing test pass.

The following self-contained request block is also used by V4 and V5. Its last three inputs are identity, subject, and JSON body. Keep subjects such as `$SYS.REQ.SERVER.PING` and `$JS.API.INFO` single-quoted on the `set --` line. The inbox prefix matches the selected identity. Paste the password alone at the hidden prompt: a multi-line paste leaves every line after the first for your shell to run.

```bash
# Request/reply, account and JetStream checks. Expected outcomes and vendor sources are recorded in this section.
(
  trap - DEBUG RETURN ERR  # assumes a clean shell (CONTRIBUTING rule 7): no inherited DEBUG trap, extdebug, function or alias
  set +x +a +e
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_NATS_HOST' 'REPLACE_WITH_CLIENT_CERT_FILE' 'REPLACE_WITH_CLIENT_KEY_FILE' 'REPLACE_WITH_CA_FILE' 'order-svc' 'orders.lookup' '{}'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo 'paste the whole block; not probing'; exit 2; }
  shift
  [ "$#" -eq 7 ] || { echo 'provide exactly 7 values; not probing'; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  { command -v nats && command -v timeout; } >/dev/null || { echo 'nats or timeout is not installed here; not probing'; exit 2; }
  case "$1" in ''|*REPLACE_WITH_*|*'<'*|*'>'*|*example.com*) echo 'substitute the host'; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the client certificate file path
  case "$2" in ''|*REPLACE_WITH_*|*'<'*|*'>'*|*example.com*) echo 'substitute the certificate path'; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the client key file path
  case "$3" in ''|*REPLACE_WITH_*|*'<'*|*'>'*|*example.com*) echo 'substitute the key path'; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the CA file path
  case "$4" in ''|*REPLACE_WITH_*|*'<'*|*'>'*|*example.com*) echo 'substitute the CA path'; exit 2 ;; esac
  case "$5" in order-svc|orders-provisioner|sys-admin) ;; *) echo 'select a listed test identity'; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the NATS request subject, such as orders.lookup
  case "$6" in ''|*REPLACE_WITH_*|*'<'*|*'>'*|*example.com*) echo 'substitute the request subject'; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the JSON request body, such as {}
  case "$7" in ''|*REPLACE_WITH_*|*'<'*|*'>'*|*example.com*) echo 'substitute the request body'; exit 2 ;; esac
  case "$1" in *[!ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.-]*|-*) echo 'use a DNS hostname or IPv4 address only'; exit 2 ;; esac
  { unset -n v f pw srv opts marker out st ver NATS_USER NATS_PASSWORD NATS_CERT NATS_KEY NATS_CA &&
    unset -v v f pw srv opts marker out st ver NATS_USER NATS_PASSWORD NATS_CERT NATS_KEY NATS_CA; } 2>/dev/null ||
    { echo 'cannot clear the variables this block uses; not probing'; exit 2; }
  { unset -n IFS; } 2>/dev/null || { echo 'a readonly IFS is set in this shell; not probing'; exit 2; }
  for v in "${!NATS_@}"; do
    { unset -n "$v" && unset -v "$v"; } 2>/dev/null || { echo "cannot clear ambient $v; not probing"; exit 2; }
  done
  ver=$(timeout 10s nats --version) || ver=''   # standard output alone; what the client writes to standard error goes to your terminal, not into the version
  ver=${ver#v}   # a build prints its version alone on one line, as 0.5.2 or v0.5.2
  case "$ver" in
    ''|*[!0123456789.]*|.*|*.|*..*|*.*.*.*) ver='' ;;   # digits and dots only, so one line and at most three parts
    0[0123456789]*|*.0[0123456789]*) ver='' ;;         # no part with a leading zero
    *.*.*) ;;                                           # MAJOR.MINOR.PATCH
    *) ver='' ;;
  esac
  case "$ver" in
    '') echo 'cannot read a MAJOR.MINOR.PATCH version from nats --version; not probing'; exit 2 ;;
    0.[01234].*|0.5.[01]) echo "natscli $ver is older than 0.5.2 and may print no permission violation line; not probing"; exit 2 ;;
  esac
  for f in "$2" "$3" "$4"; do
    [ -r "$f" ] || { echo 'a TLS fixture is unreadable; not probing'; exit 2; }
  done
  export NATS_CERT="$2" NATS_KEY="$3" NATS_CA="$4"
  srv="nats://$1:4222"
  IFS= read -r -s -t 60 -p "$5 password: " pw < /dev/tty || { echo 'password input failed'; exit 3; }
  printf '\n'
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the selected identity's password read at the hidden prompt
  case "$pw" in ''|*REPLACE_WITH_*|*'<'*|*'>'*|*example.com*) echo 'supply a real password'; exit 2 ;; esac
  export NATS_USER="$5" || { echo 'credential export failed'; exit 2; }
  out=$(NATS_PASSWORD="$pw" timeout 10s nats --no-context --server "$srv" --timeout 3s \
    --inbox-prefix "_INBOX.$5" request "$6" "$7" 2>&1)
  st=$?
  printf '%s\n' "$out" >&2
  case "$st:$out" in
    *'Permissions Violation for '*'Received with rtt '*|*'Received with rtt '*'Permissions Violation for '*) echo "INCONCLUSIVE (client status $st): the output above holds both a reply line and the permission violation text, which a reply body can carry; read it"; exit 3 ;;
    *"Permissions Violation for Publish to \"$6\""*) echo "REFUSED (client status $st): the server refused this request with the permission violation above; that status is not a reply"; exit 3 ;;
    *'Permissions Violation for Subscription to "_INBOX.'*) echo "INCONCLUSIVE (client status $st): the server refused the subscription to the reply inbox, not this request, which may have been delivered; read the output above"; exit 3 ;;
    *'Permissions Violation for '*) echo "INCONCLUSIVE (client status $st): the permission violation above is not for a publish to the request subject, so it is no refusal of this request; read it"; exit 3 ;;
    0:*'Received with rtt '*) echo 'a reply arrived; read it above, since an error reply is not success and this block does not classify it'; exit 0 ;;
    *'Received with rtt '*) echo "a reply line was printed but the client ended with status $st; inconclusive, so read the output above"; exit 3 ;;
    *) echo "no reply seen (status $st): a timeout, a missing responder and a client that printed no reply line all end here; read the diagnostic above; inconclusive"; exit 3 ;;
  esac
)
```

**Response-permission comparison, REASONED: a client capable of retaining the worker connection and inspecting permission errors is unavailable.** Use a protocol/client fixture with a 20-second total bound and 3-second operation deadlines:

1. Authenticate as `order-worker`, subscribe to `orders.lookup` in queue `order-workers`, and flush the subscription.
2. Issue the request above. On the same worker connection that receives it, publish `ok` to its received reply subject within two seconds. The requester must receive it.
3. Publish a second reply on that same subject and require a permission violation.
4. Receive a fresh request, wait beyond its two-second grant, and require rejection of the late reply.
5. Attempt an unrelated publication to `billing.charge` on the worker connection and require a permission violation.

The wire operations are a queue `SUB orders.lookup order-workers 1`, followed by `PUB` to the reply subject delivered in the received `MSG`; the two-byte reply frame is `PUB <received-reply> 2\r\nok\r\n`. Substitute the actual reply subject inside the protocol client. A new CLI connection cannot reuse the first connection's response grant.

In an exposed broad-publish configuration, extra, expired, and unrelated publications can succeed. In the fixed configuration only the first timely tracked reply succeeds. Recall that a dynamic response grant can authorize a subject otherwise denied statically.

See [subscription permissions](https://docs.nats.io/reference/config/authorization/users/permissions/subscribe/), [response permissions](https://docs.nats.io/reference/config/authorization/users/permissions/allow_responses/), [pinned CLI subscription flags](https://raw.githubusercontent.com/nats-io/natscli/v0.5.2/cli/sub_command.go), and [server enforcement](https://raw.githubusercontent.com/nats-io/nats-server/v2.15.4/server/client.go).

### V4. Accounts, approved sharing, and system requests (REASONED: account isolation, sharing and system-request comparisons from the cited account and CLI sources; no multi-account broker or client fixtures; Python 3.14.4 json.load accepted the system-request JSON body and rejected 1 truncated control; JSON syntax alone does not establish account isolation, sharing or system authorization)

**REASONED: no multi-account broker, system credential, or concurrent client fixture is available.**

Use the complete consumer block separately as `order-consumer` and `analytics-reader`, with their own credentials and TLS fixtures, but raise the ORDERS consumer's final subscription to `--count 2` so it stays subscribed across both markers below. A natscli subscriber unsubscribes and exits as soon as it reaches its `--count` (`cli/sub_command.go` lines 476 to 486 at v0.5.2), so a `--count 1` ORDERS consumer would exit after the first marker and never observe the second. Keep `analytics-reader` at `--count 1`, since it should receive only the shipped marker. Publish an `orders.created` marker from `order-svc`.

Exposed versus fixed: identities placed together in `$G` can receive the same allowed subject. In the selected fixed configuration, the ORDERS consumer receives `orders.created`, while the ANALYTICS subscriber does not. Then publish a fresh `orders.shipped` marker: both must receive it through the approved export/import. The shipped-message positive control must use the same ANALYTICS subscription setup as the isolation check; silence alone is inconclusive.

For an administrative comparison, use the request block with `sys-admin`, subject `$SYS.REQ.SERVER.PING`, and body `{}`. Require a system response. Repeat with `order-svc` and its own credentials and inbox prefix: require the corresponding publish-permission rejection. The block must print `REFUSED` under the server's permission violation for `$SYS.REQ.SERVER.PING`; a client status of 0 is not a reply. An exposed application identity with administrative account membership and grants can receive the administrative response; the fixed tenant identity cannot.

If validating private-export restrictions, add an isolated third test account with a matching import. An unrestricted export permits that sharing; `accounts: [ANALYTICS]` must prevent it. Confirm successful sharing to ANALYTICS in the same run.

See [accounts](https://docs.nats.io/learn/security/accounts-and-multitenancy) and [cross-account sharing](https://docs.nats.io/learn/security/cross-account).

### V5. JetStream authority and effective limits (REASONED: JetStream authority and limit comparisons from the cited account, consumer and API sources; no server, CLI or disposable store; Python 3.14.4 json.load accepted all eight literal JSON request bodies in the table and rejected 8 truncated controls; JSON syntax alone does not establish API acceptance, authority or limit enforcement)

**REASONED: no JetStream server, pinned CLI, or disposable persistence fixture is available. Conditional on JetStream being enabled.**

Use the guarded request block with the following concrete subjects and bodies. Start from an isolated empty test account/store; `SC_TEST` and the other names below are disposable test resources. Record API response bodies, not only CLI exit status.

| Identity and request | Exposed versus fixed comparison |
| --- | --- |
| `orders-provisioner`: `$JS.API.INFO`, `{}` | Obtain effective account limits and usage. Repeat after reload and correlate logs; a successful reload without changed effective limits is insufficient. |
| `orders-provisioner`: `$JS.API.STREAM.CREATE.SC_TEST`, `{"name":"SC_TEST","subjects":["orders.test"],"storage":"file","num_replicas":1,"max_bytes":1048576,"discard":"new"}` | A below-limit stream must be created successfully. These are workload-dependent test capacities. |
| `order-svc`: the same create request, or `$JS.API.STREAM.INFO.SC_TEST`, `{}` | An exposed broadly authorized application can administer/inspect persistence; the fixed Core-only identity must receive an API-subject permission violation. |
| `orders-provisioner`: `$JS.API.STREAM.MSG.GET.SC_TEST`, `{"seq":1}` | After publishing a marker to `orders.test` with the complete publisher block, the provisioner can retrieve it. Repeat as `order-svc`; the fixed Core-only identity must be denied. |
| `orders-provisioner`: `$JS.API.STREAM.CREATE.SC_UNBOUNDED`, `{"name":"SC_UNBOUNDED","subjects":["orders.unbounded"],"storage":"file","num_replicas":1}` | An insufficiently bounded account accepts a stream without a byte cap; `max_bytes_required: true` must reject it. |
| `orders-provisioner`: `$JS.API.STREAM.CREATE.SC_BIG`, `{"name":"SC_BIG","subjects":["orders.big"],"storage":"file","num_replicas":1,"max_bytes":268435456}` | An exposed account can reserve this larger stream; the selected 128MB file-stream ceiling must reject it. |
| `orders-provisioner`: `$JS.API.CONSUMER.DURABLE.CREATE.SC_TEST.C01`, `{"stream_name":"SC_TEST","config":{"durable_name":"C01","ack_policy":"explicit","max_ack_pending":1000}}` | A below-limit consumer must succeed. Repeat with unique matching names through `C20`; the next must be rejected by the selected per-stream account consumer limit. |
| On a fresh disposable stream, or after deleting a consumer so the per-stream consumer count is not the cause, create one consumer with `max_ack_pending: 1000`, then repeat the same operation with `max_ack_pending: 1001` | The below-limit consumer must be created successfully; the `1001` request must be rejected specifically by the selected consumer acknowledgement ceiling, not by the per-stream consumer count reached above. Confirm the same `1001` request is accepted once only the acknowledgement ceiling is relaxed. |
| `order-svc`, then `orders-provisioner`: `$JS.API.STREAM.DELETE.SC_TEST`, `{}` | The fixed application must be denied; the provisioner must delete the disposable stream successfully. Recreate the fixture if an exposed application successfully deleted it. |

Also create small, uniquely named streams with distinct subjects until reaching the configured stream count, then require rejection of the next. Keep their aggregate storage reservations below the account budget so the test measures stream count.

Test memory and file account budgets separately. Reserve below-limit streams first, then request one more reservation exceeding `max_memory` or `max_file` while keeping individual stream sizes and stream count valid. Require the corresponding resource error. Exercise server budgets across enough independently budgeted accounts; a single account hitting its own limit does not prove the server-wide limit.

For stored-byte enforcement, publish bounded messages into the disposable `SC_TEST` stream until its byte limit is reached. Its `discard: "new"` test policy makes further storage rejection distinguishable from automatic eviction. Observe JetStream publish acknowledgements through a fixture identity with the necessary inbox grant. Keep each test batch bounded, and record successful storage before the rejection.

Use a 30-second bound per isolated load-test batch and finite message/object counts. Clean up all test streams and consumers, inspect for leftovers after interruptions, and record cleanup. If domains are configured, repeat against the intended explicit API domain or the corresponding CLI `--js-domain`; verify that switching domains selects the intended system without changing tenant authorization.

See [account limits and reload caveats](https://docs.nats.io/reference/config/accounts/jetstream/), [consumer enforcement](https://raw.githubusercontent.com/nats-io/nats-server/v2.15.4/server/consumer.go), and [API subjects](https://raw.githubusercontent.com/nats-io/nats-server/v2.15.4/server/jetstream_api.go).

### V6. Encryption and recovery (REASONED: encrypted-store recovery comparisons from the linked encryption and rotation references; no runtime, stores or recovery keys; Python 3.14.4 json.load accepted the retrieval JSON body and rejected 1 truncated control; JSON syntax alone does not establish encryption, key rotation or recovery)

**REASONED: no JetStream runtime, disposable encrypted stores, recovery keys, or writable fixtures are available. Conditional on encryption being selected.**

Use separate disposable unencrypted and encrypted stores. Create `SC_TEST`, publish a unique marker to `orders.test`, and retrieve it through `$JS.API.STREAM.MSG.GET.SC_TEST` with `{"seq":1}` using the guarded request block and provisioning identity.

Stop the fixture before inspecting copied persistence files. Compare the unencrypted and encrypted stores, then restart the encrypted copy with the correct key and retrieve the same marker. Repeat recovery from copies with a missing and a wrong key; require that the original stored data cannot be recovered under those conditions, with matching diagnostics. Do not mistake an empty newly initialized store for recovery.

Test the documented `prev_encryption_key` transition, restart, and subsequent recovery with the new key, including the documented removal of the previous key after migration. Bound each startup/recovery attempt to 30 seconds and use copies so failed tests do not destroy the sole recoverable data.

Exposed versus fixed: a copied plaintext store discloses data; the encrypted store requires the appropriate key and remains recoverable through the tested procedure. Absence of a plaintext marker alone proves neither complete encryption coverage nor recoverability.

See [encryption and rotation](https://docs.nats.io/learn/security/encryption) and [previous-key configuration](https://docs.nats.io/reference/config/jetstream/prev_encryption_key).

### V7. Actual cluster, gateway, and leaf peers (REASONED: peer admission and delivery comparisons from the linked cluster, gateway and leaf references; no peer servers, certificates or test networks)

**REASONED: no peer servers, peer certificate fixtures, or allowed/disallowed peer networks are available. Conditional on each enabled link.**

Use actual pinned servers and complete peer configurations, with bounded fixture runs such as `timeout 30s nats-server -c peer-test.conf`. Credentials belong in protected configuration files. Change one peer control at a time:

| Link | Positive control and exposed versus fixed comparison |
| --- | --- |
| Cluster | Establish the intended route with matching credentials and trusted certificates; confirm `/routez`, logs, and cross-server marker delivery. Repeat with wrong explicit-route credentials, an untrusted certificate, and a disallowed source network. An insufficiently protected route admits the peer; the fixed route rejects it with the matching diagnostic. |
| Gateway | Establish the intended named cluster link; confirm `/gatewayz`, logs, and marker delivery. Repeat with wrong credentials, an untrusted certificate, a disallowed network, and an unknown cluster name. Unknown-name rejection supplements authentication. |
| Leaf | Establish the intended local-account to hub-account link; confirm `/leafz`, logs, and marker delivery. Repeat with wrong credentials, an untrusted certificate, and a disallowed network. Verify that an unintended account does not receive the marker. For an outbound-only leaf, inventory the absence of an inbound leaf listener. |

If known-URL certificate checking is selected, compare a permitted peer certificate/URL with a certificate trusted by the CA but outside the approved URL set. Record the healthy link before and after negative tests.

A client-port test, TCP connection alone, or successful TLS handshake without message routing cannot substitute for these comparisons. See the [cluster](https://docs.nats.io/reference/config/cluster/), [gateway](https://docs.nats.io/reference/config/gateway/), and [leaf](https://docs.nats.io/reference/config/leafnodes/) references.

### V8. Monitoring reachability and proxy bypass (REASONED: collector, observer and proxy-bypass comparisons from the linked monitoring and hardening references; one real run and stub cases of the block, no observer on another host and no proxy)

**REASONED: one real run of 29 December 2026 ran the block below as collector, and as observer of a stopped broker; an observer on another host, an observer that reaches a real endpoint and an authenticating proxy were not run, and this label covers them.**

First complete the listener inventory in V1. Run this whole block from the intended collector with its permitted target and the role `collector`, then from the unauthorized observer with the inventoried externally reachable address and the role `observer`. For the selected loopback binding, the collector runs on the broker host and targets `127.0.0.1`. The block exits once after all four endpoints: 1 if the observer got any HTTP status, even when curl then failed; otherwise 3 if any request failed in transport or, from the collector, answered other than 200; otherwise 0. For the collector, an HTTP status from a request that curl did not finish stays inconclusive. For the observer, 0 means only that all four requests ended with curl exit 7, which is no connection: a refusal, a stopped service, a wrong target and no route to the host all end so. The block prints `NO CONNECTION (curl exit 7)` for each such request, beside curl's own message in the `err=` field, and before it exits 0 as observer it prints one line that says this result alone proves nothing. It counts only with a collector run that answered 200 from the same broker at about the same time. For the loopback binding that collector asks `127.0.0.1` on the broker host, while the observer asks the externally reachable address. That curl gives exit 7 for no route to a host is not from a source read for this guide. In the run of 29 December 2026 that V0 records, `bash -n` under Bash 5.2.21 exited 0 and ShellCheck 0.9.0 exited 0 for this block. Real, as collector, against the running broker and from its own network namespace: all four endpoints answered 200 and the block exited 0. Real, as observer, from the same namespace once that broker was stopped: each request ended with curl exit 7 and the message `Failed to connect to 127.0.0.1 port 8222 after 0 ms: Couldn't connect to server`. In that stopped case the block printed four `NO CONNECTION` lines and the closing line, and exited 0. That 0 came from a stopped service, which is why it proves nothing alone. An observer on another host and a proxy in between were not run. Stub cases only, with a stand-in `curl`, as observer: four 200 answers exited 1, and a single 200 first or last, or a 404 first, beside curl exit 7 for the rest exited 1. Stub cases only, as observer: one HTTP 200 from a request that curl ended with 18, 28 or 56, beside curl exit 7 for the rest, exited 1. Stub cases only, as observer: a timeout first or last beside curl exit 7 for the rest exited 3, and curl exit 7 for all four printed the closing line and exited 0. Stub cases only, as collector: four 200 answers exited 0, a 404 then 200 answers exited 3, and curl exit 7 for all four exited 3. Stub case only, as collector: an HTTP 200 from a request that curl ended with 28, then 200 answers, exited 3.

```bash
# Monitoring reachability. Expected outcomes and vendor sources are recorded in this section.
(
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_MONITOR_HOST' 'REPLACE_WITH_collector_OR_observer'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo 'paste the whole block; not probing'; exit 2; }
  shift
  [ "$#" -eq 2 ] || { echo 'provide exactly 2 values; not probing'; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in ''|*REPLACE_WITH_*|*'<'*|*'>'*|*example.com*) echo 'substitute the monitor host'; exit 2 ;; esac
  case "$1" in *[!ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.-]*|-*) echo 'use a DNS hostname or IPv4 address only'; exit 2 ;; esac
  case "$2" in collector|observer) ;; *) echo 'set the second value to collector or observer; not probing'; exit 2 ;; esac
  command -v curl >/dev/null || { echo 'curl is not installed here; not probing'; exit 2; }
  set -- "$1" "$2" 0   # the host, the role, then the block's status so far: 1 for a finding outranks 3
  for endpoint in varz 'connz?subs=true&auth=true' routez jsz; do
    set -- "$1" "$2" "$3" "$(curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
      -w '\nhttp=%{http_code} exit=%{exitcode} err=%{errormsg}\n%{http_code}' \
      "http://$1:8222/$endpoint"; printf '\n%s' "$?")"
    set -- "$1" "$2" "$3" "${4%$'\n'*}" "${4##*$'\n'}"   # curl's output ending in the HTTP code, then curl's exit status
    printf '%s\n' "${4%$'\n'*}"                           # the body and the http= line
    case "$2:$5:${4##*$'\n'}" in
      observer:0:*) echo "FINDING: /$endpoint answered the observer with HTTP ${4##*$'\n'}; any direct backend response proves reachability"; set -- "$1" "$2" 1 ;;
      observer:*:[123456789][0123456789][0123456789]) echo "FINDING: /$endpoint answered the observer with HTTP ${4##*$'\n'} before curl ended with exit $5; any direct backend response proves reachability"; set -- "$1" "$2" 1 ;;
      observer:7:*) echo "NO CONNECTION (curl exit 7): /$endpoint gave the observer no connection; read err= above, since a refusal, a stopped service, a wrong target and no route all end with 7" ;;
      collector:0:200) echo "COLLECTOR OK: /$endpoint answered 200; inspect the JSON above" ;;
      collector:0:*) echo "INCONCLUSIVE: /$endpoint answered the collector with HTTP ${4##*$'\n'}, so the positive control failed"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
      *) echo "INCONCLUSIVE: curl exit $5 for /$endpoint; a DNS error, timeout or other transport failure proves neither state"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
    esac
  done
  case "$2:$3" in observer:0) echo 'OBSERVER: every connection failed with curl exit 7. This alone proves nothing: a stopped service, a wrong target or no route give 7 as well. It counts only with a collector run that answered 200 from the same broker at about the same time.' ;; esac
  exit "$3"
)
```

Exposed versus fixed: an anonymous external observer retrieves JSON in the exposed state; the fixed collector still retrieves the expected JSON, while the external observer cannot directly reach the backend.

Any actual HTTP response from the direct backend proves reachability, even if it is an error. For the selected loopback listener, no connection, which curl reports as exit 7, is the expected external result, but it counts only alongside a collector run that answered 200 from the same broker at about the same time, the correct target, and the listener inventory. Exit 7 does not say that the connection was refused: a stopped service, a wrong target and no route to the host give 7 as well, so read curl's message in the `err=` field. DNS errors, and post-connect timeouts with no HTTP status, are inconclusive. A firewall-drop design needs matching firewall evidence and the same positive controls; a timeout alone is insufficient.

**Conditional proxy comparison, REASONED: no proxy or identity-provider fixture is available.** Send `GET /connz?subs=true&auth=true` to the intended HTTPS proxy with a 5-second connection timeout and 20-second total bound. Require unauthenticated rejection and authenticated JSON success, using the proxy's protected credential mechanism. Then run the direct-backend block from the unauthorized network and require bypass denial. An intentionally reachable authenticating proxy is not an exposed anonymous backend.

See [monitoring endpoints](https://docs.nats.io/learn/monitoring/monitoring-endpoints) and [hardening](https://docs.nats.io/learn/deployment/hardening).

### V9. Enabled MQTT, WebSockets, and auth callout (REASONED: optional-protocol comparisons from the linked MQTT, WebSocket and auth-callout references; no clients, listeners or authentication fixture)

**REASONED: no optional-protocol clients, listeners, browser fixture, or authentication service are available. Run only the applicable comparisons.**

Use clients with protected credential inputs, a 3-second operation deadline, and a 20-second overall bound per case.

| Conditional feature | Concrete comparison |
| --- | --- |
| MQTT | Send an MQTT `CONNECT` using the scoped device credentials, then `PUBLISH` a unique marker to `devices/device-01/telemetry` and subscribe to `devices/device-01/command`. Confirm translated-subject delivery with authorized peers. Repeat without credentials, with wrong credentials, and with another device's subjects. An exposed listener admits anonymous/broad access; the fixed listener rejects it. Attempt the same device identity through the Core listener and require the connection-type restriction. |
| Operator-mode MQTT | Use the explicitly permitted bearer user JWT as the MQTT password through protected client configuration. Compare valid and invalid JWTs, account placement, and subject permissions. This tests bearer admission, not nonce-signature proof. |
| WebSockets | Perform a WSS upgrade with the approved browser `Origin`, authenticate as the scoped browser user, and request `orders.lookup` using its matching inbox prefix. Repeat with an unapproved origin while keeping credentials valid, and with invalid credentials while keeping the origin approved. An exposed origin policy permits the unwanted browser connection; the fixed policy rejects it. Separately test a non-browser client omitting `Origin`: it must still authenticate. Test direct backend access if TLS terminates at a proxy. |
| Auth callout | Connect with valid external credentials, then invalid credentials, and verify the returned account and subject grants through marker delivery and forbidden-subject attempts. Stop the authentication service in the isolated fixture and repeat admission: the fixed deployment must reject the new connection. Attempt an ordinary-user subscription to `$SYS.REQ.USER.AUTH`; it must not expose the exchange. Verify that only the narrowly listed service identity bypasses delegation. |

For callout encryption, verify that the service can process exchanges with the matching private XKey, while a wrong key fails to produce accepted authentication responses. Do not log submitted credentials or decrypted payloads.

See [MQTT authentication](https://docs.nats.io/learn/mqtt/auth-and-clustering), [WebSocket configuration](https://docs.nats.io/reference/config/websocket/), and [auth callout](https://docs.nats.io/learn/security/auth-callout).

### V10. Connection pressure and slow consumers (REASONED: bounded capacity comparisons from the linked runtime, account and request-queue references; no load client, isolated broker or diagnostics)

**REASONED: no load client, isolated broker, or matching runtime diagnostics are available.**

Use a fixture client that holds and counts actual authenticated connections, with secrets supplied through protected inputs. Bound each test run to 30 seconds and close every connection on completion.

- Hold the selected account's 128 connections, require rejection of the next, release one, and admit a replacement. Compare with an exposed higher/unbounded account budget.
- Test the server's 1024 connection limit across enough test accounts whose combined account budgets permit reaching it. The three account budgets in section 14 cannot by themselves exercise that server ceiling. Alternatively, select smaller recorded limits in an isolated fixture. Require the next-connection rejection, release/replacement success, and matching diagnostics.
- On one authenticated connection, establish 256 permitted subscriptions with distinct subscription IDs, then attempt the next. Compare subscription-limit rejection with the exposed higher/unbounded state.
- Compare a valid below-limit `PUB` with a payload over the selected 1MB limit, and a valid control line with one over 4KB. Require the relevant rejection, keeping a healthy client active.
- Open a connection and stall the required TLS handshake; separately complete TLS and stall NATS authentication. Require the configured timeout diagnostics while a normal client connects successfully.
- Establish an authorized subscriber, stop reading, and publish a finite workload sufficient to exercise pending-output or write-deadline enforcement. Compare the exposed larger/unbounded backlog with fixed slow-consumer handling, and retain a healthy subscriber that receives its marker.
- If JetStream is enabled, exercise API pressure above and below the selected request-queue budget with bounded concurrent requests, matching server diagnostics, and a healthy-client control.

These are capacity tests, not proof of a connection-attempt rate limit. A client disconnect alone is not evidence of the intended limit without matching diagnostics and a successful below-limit control.

See [runtime limits](https://docs.nats.io/reference/config), [account limits](https://docs.nats.io/reference/config/accounts/limits/), and [JetStream request queues](https://docs.nats.io/reference/config/jetstream/request_queue_limit).

### Verification scope and local work

REASONED: scope of the original authoring record and of the one run of 29 December 2026 that V0 records. The whole-corpus gate suite was not run for this drop-in generation. Shell checks do not demonstrate NATS configuration parsing or service behaviour.

| Check scope | Status | Procedure and prerequisites |
| --- | --- | --- |
| REASONED: service-comparison scope from the cited NATS sources, V0-V10 prerequisites and the one run that V0 records; no real case with a broker that admitted a negative. Service behaviour | REASONED from the cited NATS Server v2.15.4 sources, the natscli sources as read at v0.5.2 and vendor documentation, with one real run of 29 December 2026 of the V2 block, the three V3 blocks and the V8 block; not demonstrated | On an authorized deployment pinned to NATS Server v2.15.4 and natscli v0.5.2, run V0-V10 and every applicable conditional comparison against isolated exposed and fixed states. Record server/client/tool versions, complete substituted configurations, commands or protocol requests, responses, matching server logs, effective limits, positive controls, and cleanup without secrets. Configuration inspection or successful `-t` alone does not demonstrate service behaviour. |
| REASONED: local-work scope from V0, its cited sources and the one run that V0 records; no result of that run concerns key generation. Native parsing and key generation | One real run of 29 December 2026 tested the section 14 configuration, an altered copy of it and two malformed controls; the configurations of other sections and key generation are outstanding, retained local work | Run the offline-capable checks above with the pinned tools and readable certificate, JWT, include, and credential fixtures. |

## Common mistakes

- Leaving `no_auth_user` set after testing, which quietly readmits anonymous clients.
- Exposing 8222 or `https_port` on a public interface because it "is just monitoring."
- A user with no `permissions` block and no applicable `default_permissions`, which is unrestricted within its account rather than denied.
- Treating separate usernames in `$G` as tenant isolation, or omitting `accounts` from an export that should be private.
- Assuming an empty allow list denies everything, or that a static publish deny always defeats `allow_responses`.
- Adding a plain subject grant beside a queue-specific grant, thereby admitting non-queue subscriptions.
- Reusing `_INBOX.>` across applications or forgetting the client's matching inbox prefix.
- Giving Core-only applications JetStream administrative API access, or treating a JetStream domain as an account boundary.
- Treating `max_consumers` as a total account-wide count, or reload success as proof that reduced limits became effective.
- Assuming client TLS protects peer listeners or monitoring, or that an outbound-only leaf must expose an inbound listener.
- Securing a monitoring proxy while leaving its backend directly reachable.
- Enabling MQTT, WebSockets, or auth callout without reviewing their separate identity paths and overrides.
- Leaving operator/account signing seeds or unrelated application credentials readable by the broker.
- Treating a timeout, absent plaintext marker, successful parse, or quiet subscriber as a demonstrated security control.

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- Official `nats` Docker images: the tag-to-directory map for 2.14 and 2.15 (library file pinned commit 7881b99c08815ed6f18f40a766c18561ec0a7793, the last commit that changed it, read in December 2026). It gives `GitCommit: 105a96932117708975b5359170ad8ce50630d92b` and maps `2.15.4-alpine3.25` to `2.15.x/alpine3.25` and `2.14.11-alpine3.25` to `2.14.x/alpine3.25`. The registry index of `nats:2.15.4-alpine3.25`, digest `sha256:fa092d225d8f01cf6a2e8dd0cb51f2dc9457a4cabc47996c18eb1c0bd79aa523`, read the same day, names the same commit and directory. Official `nats` Docker images at image source pinned commit 105a96932117708975b5359170ad8ce50630d92b: the bundled `nats-server.conf` (the same in every 2.14 and 2.15 directory), the scratch and Alpine configuration copy, `ENTRYPOINT` and `CMD`, the Alpine entrypoint, and the Nano Server and Windows Server Core `ENTRYPOINT` and `CMD` (cited for both 2.15 and 2.14). These lines are unchanged from the earlier pin, commit 2027d0ac, where the Alpine directory was named for Alpine 3.22 (checked December 2026). Official `nats` Docker images at image source pinned commit 105a96932117708975b5359170ad8ce50630d92b: the server release each image carries, 2.15.4 and 2.14.11 (checked December 2026). Each Alpine and Windows Server Core build sets `NATS_SERVER` and downloads that release: `ENV NATS_SERVER 2.15.4` in the 2.15 and `ENV NATS_SERVER 2.14.11` in the 2.14 Dockerfiles. Each scratch build copies the binary from the matching Alpine image, `COPY --from=nats:2.15.4-alpine3.25 /usr/local/bin/nats-server /nats-server` and `COPY --from=nats:2.14.11-alpine3.25 /usr/local/bin/nats-server /nats-server`. Each Nano Server build copies it from the matching Windows Server Core image, `COPY --from=nats:2.15.4-windowsservercore-ltsc2022 C:\\nats-server.exe C:\\nats-server.exe` and `COPY --from=nats:2.14.11-windowsservercore-ltsc2022 C:\\nats-server.exe C:\\nats-server.exe`; each variant's lines are cited for both versions. Item sources: https://github.com/docker-library/official-images/blob/7881b99c08815ed6f18f40a766c18561ec0a7793/library/nats#L6-L50, https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.15.x/scratch/nats-server.conf and https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.15.x/alpine3.25/nats-server.conf. More item sources: https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.15.x/nanoserver-ltsc2022/nats-server.conf and https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.15.x/windowsservercore-ltsc2022/nats-server.conf. More item sources: https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.14.x/scratch/nats-server.conf, https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.14.x/alpine3.25/nats-server.conf and https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.14.x/nanoserver-ltsc2022/nats-server.conf. More item sources: https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.14.x/windowsservercore-ltsc2022/nats-server.conf, https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.15.x/scratch/Dockerfile#L5-L9 and https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.15.x/alpine3.25/Dockerfile#L38-L43. More item sources: https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.15.x/alpine3.25/docker-entrypoint.sh#L7-L9 and https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.14.x/alpine3.25/docker-entrypoint.sh#L7-L9. More item sources: https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.15.x/nanoserver-ltsc2022/Dockerfile#L5-L9 and https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.15.x/windowsservercore-ltsc2022/Dockerfile#L44-L48. More item sources: https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.14.x/windowsservercore-ltsc2022/Dockerfile#L44-L48 and https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.14.x/nanoserver-ltsc2022/Dockerfile#L5-L9. More item sources: https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.14.x/scratch/Dockerfile#L5-L9, https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.14.x/alpine3.25/Dockerfile#L38-L43 and https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.15.x/alpine3.25/Dockerfile#L3. More item sources: https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.15.x/alpine3.25/Dockerfile#L28 and https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.15.x/windowsservercore-ltsc2022/Dockerfile#L7. More item sources: https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.15.x/windowsservercore-ltsc2022/Dockerfile#L18, https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.15.x/scratch/Dockerfile#L4 and https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.15.x/nanoserver-ltsc2022/Dockerfile#L4. More item sources: https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.14.x/alpine3.25/Dockerfile#L3, https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.14.x/alpine3.25/Dockerfile#L28 and https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.14.x/windowsservercore-ltsc2022/Dockerfile#L7. More item sources: https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.14.x/windowsservercore-ltsc2022/Dockerfile#L18, https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.14.x/scratch/Dockerfile#L4 and https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.14.x/nanoserver-ltsc2022/Dockerfile#L4
- Docker Hub tag record of `nats:2.15.4-alpine3.25`, a tag that the library file at pinned commit 7881b99c08815ed6f18f40a766c18561ec0a7793 maps. It gives the index digest `sha256:fa092d225d8f01cf6a2e8dd0cb51f2dc9457a4cabc47996c18eb1c0bd79aa523` and lists the platform entries, and it carries neither the image source commit nor the directory (rolling record, read on 29 December 2026, checked December 2026): https://hub.docker.com/v2/repositories/library/nats/tags/2.15.4-alpine3.25
- NATS Server listen defaults (pinned tag v2.15.4, checked December 2026): `DEFAULT_HOST` of `0.0.0.0`, `monitor_port` read as `http_port`, the `-c` and `--config` flags, the client and monitoring host defaults, the cluster host default, and the client, monitoring and route listeners opened with Go's `tcp` listen. The cited lines have the same text at v2.15.2, the earlier pin, where seven of the nine sit at other line numbers; v2.14.11, which the 2.14 images carry, was not read. Item sources: https://github.com/nats-io/nats-server/blob/v2.15.4/server/const.go#L85-L86, https://github.com/nats-io/nats-server/blob/v2.15.4/server/opts.go#L1343, https://github.com/nats-io/nats-server/blob/v2.15.4/server/opts.go#L6531-L6532 and https://github.com/nats-io/nats-server/blob/v2.15.4/server/opts.go#L6230-L6237. More item sources: https://github.com/nats-io/nats-server/blob/v2.15.4/server/opts.go#L6260-L6263, https://github.com/nats-io/nats-server/blob/v2.15.4/server/server.go#L3687-L3693, https://github.com/nats-io/nats-server/blob/v2.15.4/server/server.go#L3945-L3951 and https://github.com/nats-io/nats-server/blob/v2.15.4/server/route.go#L2779-L2780. More item sources: https://github.com/nats-io/nats-server/blob/v2.15.4/server/util.go#L275-L283
- Go's wildcard `tcp` listen opening one dual-stack socket where IPv4-mapped addresses are supported (pinned tag go1.26.8, the `toolchain` line of go.mod at v2.14.7 and v2.15.0; go.mod at v2.15.4 declares `go 1.27.0` and `toolchain go1.27.5`, and the v2.15.4 and v2.14.11 release notes give Go 1.27.5; this file was not read at go1.27.5): https://github.com/golang/go/blob/go1.26.8/src/net/ipsock_posix.go#L134-L147
- Go's TLS alert texts, `tls: certificate required` at lines 96 and 101 to 104 (pinned tag go1.26.8, checked December 2026; the Go version that built the natscli 0.5.2 release binary was not established): https://raw.githubusercontent.com/golang/go/go1.26.8/src/crypto/tls/alert.go
- NATS Server `go.mod` lines 3 to 5, `go 1.27.0` and `toolchain go1.27.5` (pinned tag v2.15.4, checked December 2026): https://github.com/nats-io/nats-server/blob/v2.15.4/go.mod#L3-L5
- Exact server tag commit of v2.15.4, as the saved release page shows it (checked December 2026): https://github.com/nats-io/nats-server/commit/0045630c9d65e23d6173642b071d4c5d78d0de87
- Server v2.15.4 consumer limits (checked December 2026): the standalone check, the clustered check, the default constant and its parser. Item sources: https://github.com/nats-io/nats-server/blob/v2.15.4/server/consumer.go#L1181-L1200, https://github.com/nats-io/nats-server/blob/v2.15.4/server/jetstream_cluster.go#L13055-L13095, https://github.com/nats-io/nats-server/blob/v2.15.4/server/jetstream_api.go#L431-L432 and https://github.com/nats-io/nats-server/blob/v2.15.4/server/opts.go#L2673-L2674
- Server v2.15.4 standalone consumer-limit check conditions and where the default applies (checked December 2026): https://github.com/nats-io/nats-server/blob/v2.15.4/server/consumer.go#L1176-L1181, https://github.com/nats-io/nats-server/blob/v2.15.4/server/server.go#L1925-L1928 and https://github.com/nats-io/nats-server/blob/v2.15.4/server/opts.go#L6434-L6435
- Server v2.15.4 auth callout `auth_users` bypass check (checked December 2026): https://github.com/nats-io/nats-server/blob/v2.15.4/server/auth.go#L763-L786
- NATS Server v2.15.1 release notes, the fix for issues with an auth callout `auth_users` bypass, which shipped before the v2.15.4 code read here (checked December 2026): https://github.com/nats-io/nats-server/releases/tag/v2.15.1
- NATS Server v2.15.4, the latest release when checked in December 2026, and its release notes: the subscription permission fix, the sentinel JWT fix, the resolver claims update fix and Go 1.27.5: https://github.com/nats-io/nats-server/releases/tag/v2.15.4
- NATS Server v2.15.3 release notes, read for fixes that v2.15.4 carries: the auth callout subjects, denies, `src` restriction and user JWT limits, MQTT user JWT limits, JetStream requests on a user's behalf, and encrypted auth callouts without a server XKey (checked December 2026): https://github.com/nats-io/nats-server/releases/tag/v2.15.3
- NATS Server v2.14.8, v2.14.9, v2.14.10 and v2.14.11 release notes, read for the fixes of v2.15.4, the `auth_users` bypass fix in v2.14.8 among them, and for the Go release; v2.14.11 was the latest release of the maintained 2.14 line (checked December 2026): https://github.com/nats-io/nats-server/releases/tag/v2.14.8, https://github.com/nats-io/nats-server/releases/tag/v2.14.9, https://github.com/nats-io/nats-server/releases/tag/v2.14.10 and https://github.com/nats-io/nats-server/releases/tag/v2.14.11
- NATS release information, supported versions: 2.15 latest and 2.14 maintained (rolling documentation, checked December 2026): https://docs.nats.io/release-notes
- Server lines for the encrypted auth callout fix: the v2.15.2 answer handling and the v2.15.4 refusal (checked December 2026): https://github.com/nats-io/nats-server/blob/v2.15.2/server/auth_callout.go#L106-L115 and https://github.com/nats-io/nats-server/blob/v2.15.4/server/auth_callout.go#L88-L95
- Server v2.15.4 lines for the fixes that sections 1, 2, 10 and 12 name (checked December 2026): https://github.com/nats-io/nats-server/blob/v2.15.4/server/dirstore.go#L721-L728, https://github.com/nats-io/nats-server/blob/v2.15.4/server/sublist.go#L565-L568, https://github.com/nats-io/nats-server/blob/v2.15.4/server/client.go#L4153-L4157 and https://github.com/nats-io/nats-server/blob/v2.15.4/server/client.go#L970-L983. More item sources: https://github.com/nats-io/nats-server/blob/v2.15.4/server/auth_callout.go#L628-L638, https://github.com/nats-io/nats-server/blob/v2.15.4/server/auth_callout.go#L329-L332 and https://github.com/nats-io/nats-server/blob/v2.15.4/server/auth.go#L731-L736
- Server v2.15.4 leaf remote URL parsing, remote TLS requirement and leaf listener start (checked December 2026): https://github.com/nats-io/nats-server/blob/v2.15.4/server/opts.go#L2381-L2390, https://github.com/nats-io/nats-server/blob/v2.15.4/server/leafnode.go#L3790 and https://github.com/nats-io/nats-server/blob/v2.15.4/server/server.go#L3301-L3311
- Server v2.15.4 leaf remote TLS flag set by a `wss://` URL and by a hub that requires TLS (checked December 2026): https://github.com/nats-io/nats-server/blob/v2.15.4/server/leafnode.go#L503-L507, https://github.com/nats-io/nats-server/blob/v2.15.4/server/leafnode.go#L1682-L1694 and https://github.com/nats-io/nats-server/blob/v2.15.4/server/leafnode.go#L1809-L1810
- 2.15 upgrade guide (rolling documentation, checked November 2026): https://docs.nats.io/release-notes/upgrade-to-2.15
- Server JetStream limits and `default_max_consumers` (rolling documentation, checked November 2026): https://docs.nats.io/reference/config/jetstream/limits/
- Securing NATS overview (rolling documentation, checked November 2026): https://docs.nats.io/learn/security/
- Authentication basics, password hashes, NKeys, tokens, and anonymous admission (rolling documentation, checked November 2026): https://docs.nats.io/learn/security/authentication-basics
- Authorization and subject permissions (rolling documentation, checked November 2026): https://docs.nats.io/learn/security/authorization
- Operator mode, resolver setup, credentials, and signing-store handling (rolling documentation, checked November 2026): https://docs.nats.io/learn/security/operator-mode
- Decentralized authentication and signing hierarchy (rolling documentation, checked November 2026): https://docs.nats.io/learn/security/decentralized-auth
- Accounts and multitenancy (rolling documentation, checked November 2026): https://docs.nats.io/learn/security/accounts-and-multitenancy
- Cross-account exports and imports (rolling documentation, checked November 2026): https://docs.nats.io/learn/security/cross-account
- Subscription and queue permissions (rolling documentation, checked November 2026): https://docs.nats.io/reference/config/authorization/users/permissions/subscribe/
- Bounded response permissions (rolling documentation, checked November 2026): https://docs.nats.io/reference/config/authorization/users/permissions/allow_responses/
- Connection-type restrictions (rolling documentation, checked November 2026): https://docs.nats.io/reference/config/authorization/users/allowed_connection_types
- Authorization timeout (rolling documentation, checked November 2026): https://docs.nats.io/reference/config/authorization/timeout
- Encryption, TLS authentication, and JetStream key rotation (rolling documentation, checked November 2026): https://docs.nats.io/learn/security/encryption
- TLS reference and listener applicability (rolling documentation, checked November 2026): https://docs.nats.io/reference/config/tls/
- Monitoring endpoints and query parameters (rolling documentation, checked November 2026): https://docs.nats.io/learn/monitoring/monitoring-endpoints
- JetStream concepts (rolling documentation, checked November 2026): https://docs.nats.io/concepts/jetstream
- Runtime configuration, defaults, bindings, and system account (rolling documentation, checked November 2026): https://docs.nats.io/reference/config
- Account connection limits (rolling documentation, checked November 2026): https://docs.nats.io/reference/config/accounts/limits/
- Server JetStream configuration (rolling documentation, checked November 2026): https://docs.nats.io/reference/config/jetstream/
- Account JetStream limits and reload caveats (rolling documentation, checked November 2026): https://docs.nats.io/reference/config/accounts/jetstream/
- JetStream request queue limit (rolling documentation, checked November 2026): https://docs.nats.io/reference/config/jetstream/request_queue_limit
- JetStream domain (rolling documentation, checked November 2026): https://docs.nats.io/reference/config/jetstream/domain
- JetStream encryption key (rolling documentation, checked November 2026): https://docs.nats.io/reference/config/jetstream/encryption_key
- JetStream cipher selection (rolling documentation, checked November 2026): https://docs.nats.io/reference/config/jetstream/cipher
- JetStream previous encryption key (rolling documentation, checked November 2026): https://docs.nats.io/reference/config/jetstream/prev_encryption_key
- Cluster configuration (rolling documentation, checked November 2026): https://docs.nats.io/reference/config/cluster/
- Gateway configuration (rolling documentation, checked November 2026): https://docs.nats.io/reference/config/gateway/
- Leafnode configuration (rolling documentation, checked November 2026): https://docs.nats.io/reference/config/leafnodes/
- Leafnode authorization and account binding (rolling documentation, checked November 2026): https://docs.nats.io/reference/config/leafnodes/authorization/
- Leafnode remotes and local account selection (rolling documentation, checked November 2026): https://docs.nats.io/reference/config/leafnodes/remotes/
- JetStream across leaf nodes (rolling documentation, checked November 2026): https://docs.nats.io/learn/topologies/leaf-nodes
- MQTT configuration (rolling documentation, checked November 2026): https://docs.nats.io/reference/config/mqtt/
- MQTT authentication and clustering (rolling documentation, checked November 2026): https://docs.nats.io/learn/mqtt/auth-and-clustering
- WebSocket configuration (rolling documentation, checked November 2026): https://docs.nats.io/reference/config/websocket/
- Auth callout workflows (rolling documentation, checked November 2026): https://docs.nats.io/learn/security/auth-callout
- Auth callout configuration (rolling documentation, checked November 2026): https://docs.nats.io/reference/config/authorization/auth_callout
- Deployment hardening, non-root service identity, and sandboxing (rolling documentation, checked November 2026): https://docs.nats.io/learn/deployment/hardening
- Server v2.15.4 configuration parser and configuration-test handling (checked December 2026): https://raw.githubusercontent.com/nats-io/nats-server/v2.15.4/server/opts.go
- Server v2.15.4 client and response-permission enforcement (checked December 2026): https://raw.githubusercontent.com/nats-io/nats-server/v2.15.4/server/client.go
- Server v2.15.4 consumer-limit enforcement (checked December 2026): https://raw.githubusercontent.com/nats-io/nats-server/v2.15.4/server/consumer.go
- Server v2.15.4 JetStream API subjects and domain mappings (checked December 2026): https://raw.githubusercontent.com/nats-io/nats-server/v2.15.4/server/jetstream_api.go
- Server v2.15.4 monitoring fields and handlers (checked December 2026): https://raw.githubusercontent.com/nats-io/nats-server/v2.15.4/server/monitor.go
- Server v2.15.4 auth-callout response validation (checked December 2026): https://raw.githubusercontent.com/nats-io/nats-server/v2.15.4/server/auth_callout.go
- natscli v0.5.2 flags, contexts, inbox prefixes, domains, and environment bindings (pinned tag v0.5.2, checked December 2026): https://raw.githubusercontent.com/nats-io/natscli/v0.5.2/nats/main.go
- natscli v0.5.2 credential-option handling (pinned tag v0.5.2, checked December 2026): https://raw.githubusercontent.com/nats-io/natscli/v0.5.2/cli/util.go
- natscli v0.5.2 subscription and queue flags (pinned tag v0.5.2, checked December 2026): https://raw.githubusercontent.com/nats-io/natscli/v0.5.2/cli/sub_command.go
- natscli v0.5.2 release record, published 2026-11-18 (checked December 2026): https://api.github.com/repos/nats-io/natscli/releases/tags/v0.5.2
- natscli v0.5.2 `go.mod`, whose line 25 names nats.go v1.56.0 (pinned tag v0.5.2, checked December 2026): https://raw.githubusercontent.com/nats-io/natscli/v0.5.2/go.mod
- nats.go v1.56.0, the client library that natscli v0.5.2 names: error texts at lines 79, 122, 127, 162 and 2947 to 2953 (pinned tag v1.56.0, checked December 2026): https://raw.githubusercontent.com/nats-io/nats.go/v1.56.0/nats.go


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- server: NATS Server (v2.15.4)
- image-server: NATS image listener source (v2.15.4)
- cli: natscli (v0.5.2)
- commit: NATS baseline commit (0045630c9d65e23d6173642b071d4c5d78d0de87)
- library: NATS image catalogue (7881b99c08815ed6f18f40a766c18561ec0a7793)
- image: NATS image source (105a96932117708975b5359170ad8ce50630d92b)
- server-docs: NATS Server documentation (rolling) (unknown)
- go: Go socket source (go1.26.8)

Claims (full source mapping in the JSON block below):

- baseline (REASONED; server, commit): v2.15.4 and its recorded commit are the review baseline, not a latest-release claim.
- upgrade-notes (REASONED; server-docs): The 2.15 upgrade guide recommends upgrading from at least v2.14.7 and lists a per-stream consumer default and the js_raft_delete_range flag, now on by default.
- client-default (REASONED; server-docs): Client port 4222 defaults to no authentication and wildcard host. Guide advice: select loopback or a private interface.
- image-config (REASONED; library, image): 2.14/2.15 variants at image commit 105a9693 load bundled configuration only with the recorded default command, working directory and mounts; the loading of the bundled configuration was read from the image files and not run.
- image-client (REASONED; image): Bundled images enable unauthenticated client 4222. Guide advice: mount and explicitly select protected configuration.
- image-monitor (REASONED; image): Bundled images enable unauthenticated monitoring 8222. Guide advice: remove or bind privately.
- image-route (REASONED; image): Bundled route 6222 uses published ruser/T0pS3cr3t and my_cluster. Guide advice: remove or replace with private credentials.
- image-bind (REASONED; image-server, go): At v2.15.4, bundled listeners without hosts use 0.0.0.0, dual-stack where IPv4-mapped IPv6 is supported (Go go1.26.8 source; Go 1.27.5 source not read). Guide advice: restrict publication.
- static-auth (REASONED; server-docs): Separate password/NKey users may coexist; a user's NKey replaces its password pair, without requiring JWT mode.
- passwords (REASONED; cli, server-docs): Generate bcrypt interactively; protect seeds and password inputs; hashes do not replace TLS.
- anonymous (REASONED; server, server-docs): no_auth_user admits anonymous clients as a named identity; omit unless deliberate, as the NATS authentication basics page advises.
- operator (REASONED; server-docs): Operator signs account JWTs, accounts sign users; preload resolver accounts and protect signing seeds off the broker.
- jwt-proof (REASONED; server-docs): Non-bearer users prove seed possession by nonce signature; bearer JWT possession is sufficient.
- permissions-default (REASONED; server, server-docs): Absent user/default permissions means unrestricted account access; explicit permissions replace defaults.
- allow-lists (REASONED; server, server-docs): Publish/subscribe lists are independent; nonempty allows restrict, empty allows do not; matching static deny wins.
- inboxes (REASONED; server-docs): Guide advice: use identity-specific reply inboxes. The authorization page's example grants _INBOX.&gt;, and this guide infers that grant also matches other clients' replies.
- queues (REASONED; server-docs): Guide advice: require the assigned queue in subscription permissions. A bare subject grant defeats queue-only restriction.
- responses (REASONED; server, server-docs): allow_responses can override static publish denial for tracked replies; bound count/expiry, not an absolute subject allow-list.
- tls (REASONED; server, server-docs): Client TLS validates endpoint identity; verify requires client certificates but password requirements come from authentication.
- tls-map (REASONED; server, server-docs): verify_and_map derives configured identity from certificate attributes and enables verification itself.
- monitor-default (REASONED; server, server-docs): Native monitoring is off unless enabled, conventionally 8222; HTTPS adds transport security, not NATS login or client mTLS.
- monitor-data (REASONED; server, server-docs): /varz, /connz, /routez and JetStream /jsz disclose metadata; subs/auth query options add details, not authentication.
- monitor-boundary (REASONED; server-docs): Bind monitoring privately; the cited pages do not mention a proxy, so proxy bypass prevention is this guide's recommendation.
- jetstream-port (REASONED; server-docs): JetStream adds a persistence layer reported at /jsz; whether it opens a listener of its own is not established from the cited pages.
- cluster (REASONED; server-docs): Conditional private 6222 routes have separate credentials/TLS; explicit URLs need credentials; cluster TLS verifies peers.
- gateway (REASONED; server-docs): Conditional private 7222 gateways verify peers; reject_unknown_cluster supplements credentials, not replaces them.
- peer-urls (REASONED; server-docs): Guide advice: match SANs, advertisements and URLs; keep insecure disabled. Known-URL certificate checks constrain dynamic growth.
- leaf (REASONED; server-docs): Conditional 7422 leaf auth/TLS is independent; static password and operator credentials recipes are alternatives.
- leaf-accounts (REASONED; server-docs, server): Outbound account is local; this guide infers the hub's authentication of remote credentials selects the hub account; v2.15.4 starts no leaf listener without a leafnode port.
- leaf-url (REASONED; server, server-docs): Use a nats-leaf or ws remote URL scheme, as the leafnode remotes reference advises; at v2.15.4 the parser checks only that the URL parses, and a remote uses TLS with a tls block, a wss:// URL or a hub requiring TLS on a solicited connection (but a non-websocket remote with a proxy and no TLS configuration is closed instead); this guide found no code doing so for tls://.
- connection-default (REASONED; server-docs): Documented client-connection default is 65,536; configured limits are capacities, not attempt-rate limits.
- payload-default (REASONED; server-docs): Documented payload default is 1 MiB; max_payload must not exceed max_pending.
- runtime-budgets (REASONED; server-docs): Guide advice: set per-server/account connections, per-client subscriptions, control-line/pending limits and TLS/auth/write deadlines for workload.
- accounts (REASONED; server-docs): Top-level users share $G; separate account spaces and restrict exports to intended importing accounts.
- system-account (REASONED; server, server-docs): Default system name is $SYS; selected SYS contains administrative identities, not application users.
- jetstream-server (REASONED; server-docs): Conditional store_dir and memory/file budgets bound storage, not all process memory or filesystem use.
- jetstream-queue (REASONED; server-docs): request_queue_limit bounds pending JetStream API work, not connection attempts.
- jetstream-account (REASONED; server-docs): Guide advice: set account memory/file, stream count, required max_bytes, per-stream byte and acknowledgement ceilings; inspect effective reload results.
- consumer-limit (REASONED; server, server-docs): v2.15.4 account max_consumers is enforced per stream, standalone and clustered, not as a total account consumer count; the standalone check skips recovery and servers with a cluster or gateway port; Direct and sourcing consumers are exempt.
- consumer-default (REASONED; server, server-docs): From 2.15, a stream with no consumer limit of its own or its account's gets default_max_consumers, 1000 unless set; -1 there disables it, but -1 on a stream or account does not.
- jetstream-auth (REASONED; server, server-docs): Core-only users deny API subjects; legitimate JetStream apps need reviewed resource, reply and acknowledgement permissions.
- domains (REASONED; server-docs): EDGE/HUB domains isolate JetStream systems across leaf links; this guide infers they are not tenant authorization boundaries.
- encryption (REASONED; server-docs): Conditional server-wide file-store encryption uses protected key material, at least 32 bytes as the JetStream encryption_key reference recommends; aes selects AES-GCM.
- rotation (REASONED; server-docs): Previous-key transition needs restart and recovery tests; protect keys and backups separately.
- mqtt (REASONED; server-docs): Optional private MQTT TLS stores state in JetStream, on a leaf possibly the hub's, and needs scoped translated subjects, protocol-restricted users and reviewed anonymous overrides.
- mqtt-jwt (REASONED; server-docs): Operator-mode MQTT uses explicitly permitted bearer JWT passwords, not normal NKey nonce proof.
- websocket (REASONED; server-docs): Optional 8443 WSS needs scoped users/inboxes and origin policy; non-browser Origin is not authentication.
- websocket-tls (REASONED; server-docs): WebSocket TLS is required unless no_tls disables it. Guide advice: protect proxy backends and review listener auth overrides.
- callout (REASONED; server, server-docs): Conditional auth callout needs dedicated AUTH account, narrow bypass users, signed responses and encrypted XKey exchanges.
- callout-mode (REASONED; server, server-docs): Static and operator workflows differ; allowed_accounts is mode-dependent; unavailable authenticator must reject admission.
- callout-bypass (REASONED; server, server-docs): At v2.15.4 a listed auth_users name, NKey or account-listed JWT subject skips the callout; the v2.15.1 and v2.14.8 release notes list an auth_users bypass fix; which code holds it is not established. On the maintained 2.14 line the latest release was v2.14.11 in December 2026.
- resolver-update-fix (REASONED; server): Older releases let a claims update with an older account JWT replace the newer one in the full and cache resolvers, restoring old signing keys and dropping later revocations; the latest release, v2.15.4 when checked in December 2026, rejects it.
- subscribe-filter-fix (REASONED; server): Older releases let a subscribe allow entry with a single-token wildcard permit a subscription with a full wildcard in that position; the latest release, v2.15.4 when checked in December 2026, has the fix.
- reply-api-fix (REASONED; server): Older releases let a requester name a JetStream API subject as its reply subject, so a response grant let the reply issue that request; the latest release, v2.15.4 when checked in December 2026, records no grant for it.
- mqtt-jwt-limits-fix (REASONED; server): Older releases did not enforce user JWT payload and subscription limits for MQTT clients; the latest release, v2.15.4 when checked in December 2026, has the fix.
- callout-fixes (REASONED; server): Older releases let a callout-placed client in the callout account subscribe to the request subject and use the callout reply inboxes, dropped callout denies on default-permission updates, skipped the returned JWT src restriction and limits, and sent an invalid operator-mode sentinel JWT to the callout; the latest release, v2.15.4 when checked in December 2026, has the fixes.
- callout-xkey-fix (REASONED; server): With a callout XKey set and no server XKey pair, v2.15.2 did not open an encrypted callout answer and passed it to the JWT decoder as received; v2.15.4 refuses the callout, a fix that only the v2.15.3 notes list among those read.
- maintained-line (REASONED; server-docs, server): The NATS release information page lists 2.15 as latest and 2.14 as maintained; the v2.14.8 to v2.14.11 notes list the fixes named here except the resolver update and encrypted callout fixes, which need v2.15.4 or a later 2.15 release.
- files (REASONED; server-docs): Dedicated non-root broker reads necessary secrets and writes state; application/signing seeds stay with their owners.
- verify-offline (REASONED; server, cli): One real run of 29 December 2026 passed nats-server -t on the filled section 14 configuration and an altered copy of it, and refused two malformed controls; the configurations of other sections and key generation remain unobserved. Pair valid parsing fixtures with malformed controls and separately scan placeholders.
- verify-identity (REASONED; server-docs): Guide advice: inspect running identity, effective config/limits, every listener namespace and host publication. File inspection alone is insufficient.
- cli-input (REASONED; cli): Clear inherited NATS_* and saved contexts; password uses guarded one-command environment input, still locally readable.
- verify-auth (REASONED; server, cli, server-docs, go): Guide advice: require allowed publish, missing/wrong-password rejection, certificate/hostname discrimination and forbidden subject errors. A connection negative counts as refused only with its refusal text and a passing closing control; any other failure is inconclusive. In one real run of 29 December 2026 the fixed broker refused each negative; no broker that admits one was run.
- verify-delivery (REASONED; cli, server-docs): Guide advice: require exact live markers. Quiet subscribers and publish success alone prove no delivery. Only a violation of the step's own kind counts as a refusal. In one real run of 29 December 2026 the consumer block printed the exact marker.
- verify-queue (REASONED; server, cli, server-docs): Assigned queue receives marker; wrong/no queue rejects with matched positive delivery.
- verify-response (REASONED; server, cli, server-docs): Same worker connection sends one timely reply; extra, expired and unrelated replies must fail.
- verify-accounts (REASONED; cli, server-docs): Guide advice: created marker stays in ORDERS; shipped marker reaches ANALYTICS; keep count controls live and reject third-account imports.
- verify-system (REASONED; cli, server-docs): sys-admin gets system response; tenant gets corresponding publish-permission rejection.
- verify-js-auth (REASONED; server, cli, server-docs): Provisioner creates, inspects, retrieves and deletes fixtures; Core-only identity must receive API-subject denials.
- verify-js-limits (REASONED; server, server-docs): Guide advice: test byte reservations, stored bytes, stream/consumer counts and ack ceiling independently with below-limit controls.
- verify-recovery (REASONED; server, server-docs): Guide advice: copied encrypted store must recover with correct key and fail with missing/wrong key; test rotation, not just marker absence.
- verify-peers (REASONED; server-docs): Actual links need cross-server delivery plus credential/certificate/network denials; client-port/TCP/TLS checks do not substitute.
- verify-monitor (REASONED; server-docs): Collector retrieves expected JSON; unauthorized direct backend cannot answer, and any HTTP status it gives is a finding; curl exit 7 counts only with a collector 200 from the same broker at about the same time. In one real run of 29 December 2026 the block got 200 from all four endpoints as collector; no observer on another host was run.
- verify-proxy (REASONED; server-docs): Conditional proxy needs anonymous refusal, authenticated JSON success and direct-backend bypass denial.
- verify-optional (REASONED; server-docs): Guide advice: test MQTT translated subjects/bearer identity, WSS origins versus auth, and callout outage, grants and XKey failures separately.
- verify-pressure (REASONED; server-docs): Bounded workloads distinguish connection/subscription/payload/control-line/timeouts/slow-consumer/API limits with healthy controls.
- open-questions (REASONED; server-docs, library, go, server): Not established: a JetStream listener of its own, v2.14.11 listener source, the contents of the published images beyond their source, tag map, index entry and what the one pull of 29 December 2026 showed, Go 1.27.5 socket source, which code holds the auth_users fix, MQTT with no JetStream reachable, and consumer-limit checks on unclustered JetStream with a cluster or gateway port.

````json
{
  "schema": 1,
  "checked": "2026-12-29",
  "documentation_checked": "2026-09",
  "body_sha256": "84e30bec59aca117f6e9e10be88d59841863455e86964da3c3d3fbc2d199b713",
  "components": {
    "server": {
      "name": "NATS Server",
      "basis": "v2.15.4",
      "sources": {
        "s715aed812aeb": "https://github.com/nats-io/nats-server/releases/tag/v2.15.4",
        "s001010d7d348": "https://raw.githubusercontent.com/nats-io/nats-server/v2.15.4/server/opts.go",
        "scb4db572b0a5": "https://raw.githubusercontent.com/nats-io/nats-server/v2.15.4/server/client.go",
        "s245adc885446": "https://raw.githubusercontent.com/nats-io/nats-server/v2.15.4/server/monitor.go",
        "s56221a63eb89": "https://raw.githubusercontent.com/nats-io/nats-server/v2.15.4/server/consumer.go",
        "s7bddfb255dfd": "https://raw.githubusercontent.com/nats-io/nats-server/v2.15.4/server/jetstream_api.go",
        "s847497eaf84e": "https://raw.githubusercontent.com/nats-io/nats-server/v2.15.4/server/auth_callout.go",
        "s6ed5eff0c640": "https://github.com/nats-io/nats-server/blob/v2.15.4/server/consumer.go#L1181-L1200",
        "s181e2caa6a9f": "https://github.com/nats-io/nats-server/blob/v2.15.4/server/jetstream_cluster.go#L13055-L13095",
        "s70c8e722ad20": "https://github.com/nats-io/nats-server/blob/v2.15.4/server/jetstream_api.go#L431-L432",
        "s35583c5259dc": "https://github.com/nats-io/nats-server/blob/v2.15.4/server/opts.go#L2673-L2674",
        "s62841e185b85": "https://github.com/nats-io/nats-server/blob/v2.15.4/server/auth.go#L763-L786",
        "sc82db840446f": "https://github.com/nats-io/nats-server/blob/v2.15.4/server/opts.go#L2381-L2390",
        "s6cd56bb91c7c": "https://github.com/nats-io/nats-server/blob/v2.15.4/server/leafnode.go#L3790",
        "s01ec605bde9d": "https://github.com/nats-io/nats-server/blob/v2.15.4/server/server.go#L3301-L3311",
        "s8119534b8987": "https://github.com/nats-io/nats-server/blob/v2.15.4/server/leafnode.go#L503-L507",
        "s3e0ba106d14e": "https://github.com/nats-io/nats-server/blob/v2.15.4/server/leafnode.go#L1682-L1694",
        "s9be312a14387": "https://github.com/nats-io/nats-server/blob/v2.15.4/server/leafnode.go#L1809-L1810",
        "s610aed8bf1f2": "https://github.com/nats-io/nats-server/blob/v2.15.4/server/consumer.go#L1176-L1181",
        "s9d9094e13e92": "https://github.com/nats-io/nats-server/blob/v2.15.4/server/server.go#L1925-L1928",
        "sb1ffe6689265": "https://github.com/nats-io/nats-server/blob/v2.15.4/server/opts.go#L6434-L6435",
        "s743c8c7c44c1": "https://github.com/nats-io/nats-server/blob/v2.15.4/go.mod#L3-L5",
        "s23bdcf3ccea6": "https://github.com/nats-io/nats-server/releases/tag/v2.15.1",
        "s825ab12ea740": "https://github.com/nats-io/nats-server/releases/tag/v2.15.3",
        "sc6122fc083ad": "https://github.com/nats-io/nats-server/blob/v2.15.4/server/dirstore.go#L721-L728",
        "sc7315a2601b9": "https://github.com/nats-io/nats-server/blob/v2.15.4/server/sublist.go#L565-L568",
        "sfae621902203": "https://github.com/nats-io/nats-server/blob/v2.15.4/server/client.go#L4153-L4157",
        "sa0ceab048382": "https://github.com/nats-io/nats-server/blob/v2.15.4/server/client.go#L970-L983",
        "s8967ff314629": "https://github.com/nats-io/nats-server/blob/v2.15.4/server/auth_callout.go#L628-L638",
        "s3f3559015e14": "https://github.com/nats-io/nats-server/blob/v2.15.4/server/auth_callout.go#L329-L332",
        "s9c98ec482295": "https://github.com/nats-io/nats-server/blob/v2.15.4/server/auth.go#L731-L736",
        "s99013e2978e1": "https://github.com/nats-io/nats-server/blob/v2.15.4/server/auth_callout.go#L88-L95",
        "s555801216b01": "https://github.com/nats-io/nats-server/releases/tag/v2.14.9",
        "s8ad37c681818": "https://github.com/nats-io/nats-server/releases/tag/v2.14.10",
        "s470357bafcfe": "https://github.com/nats-io/nats-server/releases/tag/v2.14.8",
        "s49488f3686dd": "https://github.com/nats-io/nats-server/releases/tag/v2.14.11"
      }
    },
    "image-server": {
      "name": "NATS image listener source",
      "basis": "v2.15.4",
      "sources": {
        "s0c93aa68b64a": "https://github.com/nats-io/nats-server/blob/v2.15.4/server/const.go#L85-L86",
        "sd033ad7f2467": "https://github.com/nats-io/nats-server/blob/v2.15.4/server/opts.go#L6531-L6532",
        "sb400eab391e8": "https://github.com/nats-io/nats-server/blob/v2.15.4/server/server.go#L3687-L3693",
        "s56829e682a11": "https://github.com/nats-io/nats-server/blob/v2.15.4/server/server.go#L3945-L3951",
        "sd8f4d8fc173a": "https://github.com/nats-io/nats-server/blob/v2.15.4/server/route.go#L2779-L2780",
        "s431e39a0c9f6": "https://github.com/nats-io/nats-server/blob/v2.15.4/server/util.go#L275-L283"
      }
    },
    "cli": {
      "name": "natscli",
      "basis": "v0.5.2",
      "sources": {
        "s2a339b9b602a": "https://raw.githubusercontent.com/nats-io/natscli/v0.5.2/nats/main.go",
        "s04c4ebf903fa": "https://raw.githubusercontent.com/nats-io/natscli/v0.5.2/cli/util.go",
        "s9649baca12b6": "https://raw.githubusercontent.com/nats-io/natscli/v0.5.2/cli/sub_command.go",
        "s02fca1e47ad8": "https://raw.githubusercontent.com/nats-io/natscli/v0.5.2/go.mod",
        "s4607ba7129b4": "https://raw.githubusercontent.com/nats-io/nats.go/v1.56.0/nats.go"
      }
    },
    "commit": {
      "name": "NATS baseline commit",
      "basis": "0045630c9d65e23d6173642b071d4c5d78d0de87",
      "sources": {
        "s137691572757": "https://github.com/nats-io/nats-server/commit/0045630c9d65e23d6173642b071d4c5d78d0de87"
      }
    },
    "library": {
      "name": "NATS image catalogue",
      "basis": "7881b99c08815ed6f18f40a766c18561ec0a7793",
      "sources": {
        "s6c2edf66786c": "https://github.com/docker-library/official-images/blob/7881b99c08815ed6f18f40a766c18561ec0a7793/library/nats#L6-L50",
        "sd9f36cd59000": "https://hub.docker.com/v2/repositories/library/nats/tags/2.15.4-alpine3.25"
      }
    },
    "image": {
      "name": "NATS image source",
      "basis": "105a96932117708975b5359170ad8ce50630d92b",
      "sources": {
        "sce5559697b44": "https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.15.x/scratch/nats-server.conf",
        "s3710267691d0": "https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.15.x/alpine3.25/nats-server.conf",
        "s9cc846df3480": "https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.15.x/nanoserver-ltsc2022/nats-server.conf",
        "sa6a22be96946": "https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.15.x/windowsservercore-ltsc2022/nats-server.conf",
        "sb95a0e9bb677": "https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.14.x/scratch/nats-server.conf",
        "sb9852f9f7fe3": "https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.14.x/alpine3.25/nats-server.conf",
        "sf48a6c824092": "https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.14.x/nanoserver-ltsc2022/nats-server.conf",
        "s0a93a15ba20a": "https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.14.x/windowsservercore-ltsc2022/nats-server.conf",
        "s5badd9fe30d7": "https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.15.x/scratch/Dockerfile#L5-L9",
        "sb285b1babe65": "https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.15.x/alpine3.25/Dockerfile#L38-L43",
        "s87cd49c3af07": "https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.15.x/alpine3.25/docker-entrypoint.sh#L7-L9",
        "sbe429548a965": "https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.14.x/alpine3.25/docker-entrypoint.sh#L7-L9",
        "sc314999fdfab": "https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.15.x/nanoserver-ltsc2022/Dockerfile#L5-L9",
        "s0cc4f09f9bc9": "https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.15.x/windowsservercore-ltsc2022/Dockerfile#L44-L48",
        "sf19877013ded": "https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.14.x/windowsservercore-ltsc2022/Dockerfile#L44-L48",
        "sc1f00f18e2bc": "https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.14.x/nanoserver-ltsc2022/Dockerfile#L5-L9",
        "sad9ec81eb0f8": "https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.14.x/scratch/Dockerfile#L5-L9",
        "se6e67ce7554d": "https://github.com/nats-io/nats-docker/blob/105a96932117708975b5359170ad8ce50630d92b/2.14.x/alpine3.25/Dockerfile#L38-L43"
      }
    },
    "server-docs": {
      "name": "NATS Server documentation (rolling)",
      "basis": "unknown",
      "sources": {
        "se640dd73f45d": "https://docs.nats.io/learn/security/authentication-basics",
        "s7a81108db86e": "https://docs.nats.io/learn/security/authorization",
        "s468e604fd22d": "https://docs.nats.io/learn/security/operator-mode",
        "s5f9b8e5012ec": "https://docs.nats.io/learn/security/decentralized-auth",
        "s8cba9edd33b5": "https://docs.nats.io/learn/security/accounts-and-multitenancy",
        "sb07c45120b77": "https://docs.nats.io/learn/security/cross-account",
        "see8fdd7cdcf7": "https://docs.nats.io/reference/config/authorization/users/permissions/subscribe/",
        "s3eced14a9c7a": "https://docs.nats.io/reference/config/authorization/users/permissions/allow_responses/",
        "sce86f77690da": "https://docs.nats.io/reference/config/authorization/users/allowed_connection_types",
        "se5f31c6269c9": "https://docs.nats.io/reference/config/authorization/timeout",
        "s54ebf5db9564": "https://docs.nats.io/learn/security/encryption",
        "se9d8f0116aa0": "https://docs.nats.io/reference/config/tls/",
        "s524e33e8c24d": "https://docs.nats.io/learn/monitoring/monitoring-endpoints",
        "scd743849d62e": "https://docs.nats.io/concepts/jetstream",
        "s4532e40c78ec": "https://docs.nats.io/reference/config",
        "s077fb5dcad29": "https://docs.nats.io/reference/config/accounts/limits/",
        "s2aa6be0b95f3": "https://docs.nats.io/reference/config/jetstream/",
        "sac96fc2fd82c": "https://docs.nats.io/reference/config/accounts/jetstream/",
        "sb0a95cb44e8c": "https://docs.nats.io/reference/config/jetstream/request_queue_limit",
        "sccd84f1a4406": "https://docs.nats.io/reference/config/jetstream/domain",
        "s5c67c71c763a": "https://docs.nats.io/reference/config/jetstream/encryption_key",
        "s21378b23fccd": "https://docs.nats.io/reference/config/jetstream/cipher",
        "sebfa61302021": "https://docs.nats.io/reference/config/jetstream/prev_encryption_key",
        "s2e1ad079a3bf": "https://docs.nats.io/reference/config/cluster/",
        "s9371709dd080": "https://docs.nats.io/reference/config/gateway/",
        "se29432096847": "https://docs.nats.io/reference/config/leafnodes/",
        "s812e43517c7c": "https://docs.nats.io/reference/config/leafnodes/authorization/",
        "s65f0d3357c65": "https://docs.nats.io/reference/config/leafnodes/remotes/",
        "s739889828b7d": "https://docs.nats.io/learn/topologies/leaf-nodes",
        "s7255e9ec521c": "https://docs.nats.io/reference/config/mqtt/",
        "sb21fa571a215": "https://docs.nats.io/learn/mqtt/auth-and-clustering",
        "s32c27329e016": "https://docs.nats.io/reference/config/websocket/",
        "s6ce4e35cae81": "https://docs.nats.io/learn/security/auth-callout",
        "sc7f484b67ca6": "https://docs.nats.io/reference/config/authorization/auth_callout",
        "sf02d263ec6e8": "https://docs.nats.io/learn/deployment/hardening",
        "s662c31203437": "https://docs.nats.io/release-notes/upgrade-to-2.15",
        "s85083ec03e6c": "https://docs.nats.io/reference/config/jetstream/limits/",
        "s4048b7314704": "https://docs.nats.io/release-notes"
      }
    },
    "go": {
      "name": "Go socket source",
      "basis": "go1.26.8",
      "sources": {
        "s172a98468ce6": "https://github.com/golang/go/blob/go1.26.8/src/net/ipsock_posix.go#L134-L147",
        "s2473edfea040": "https://raw.githubusercontent.com/golang/go/go1.26.8/src/crypto/tls/alert.go"
      }
    }
  },
  "claims": {
    "baseline": {"text": "v2.15.4 and its recorded commit are the review baseline, not a latest-release claim.", "components": ["server", "commit"], "sources": ["server:s715aed812aeb", "commit:s137691572757"], "status": "REASONED"},
    "upgrade-notes": {"text": "The 2.15 upgrade guide recommends upgrading from at least v2.14.7 and lists a per-stream consumer default and the js_raft_delete_range flag, now on by default.", "components": ["server-docs"], "sources": ["server-docs:s662c31203437"], "status": "REASONED"},
    "client-default": {"text": "Client port 4222 defaults to no authentication and wildcard host. Guide advice: select loopback or a private interface.", "components": ["server-docs"], "sources": ["server-docs:se640dd73f45d", "server-docs:s4532e40c78ec"], "status": "REASONED"},
    "image-config": {"text": "2.14/2.15 variants at image commit 105a9693 load bundled configuration only with the recorded default command, working directory and mounts; the loading of the bundled configuration was read from the image files and not run.", "components": ["library", "image"], "sources": ["library:s6c2edf66786c", "image:sce5559697b44", "image:s3710267691d0", "image:s9cc846df3480", "image:sa6a22be96946", "image:sb95a0e9bb677", "image:sb9852f9f7fe3", "image:sf48a6c824092", "image:s0a93a15ba20a", "image:s5badd9fe30d7", "image:sb285b1babe65", "image:s87cd49c3af07", "image:sbe429548a965", "image:sc314999fdfab", "image:s0cc4f09f9bc9", "image:sf19877013ded", "image:sc1f00f18e2bc", "image:sad9ec81eb0f8", "image:se6e67ce7554d"], "status": "REASONED"},
    "image-client": {"text": "Bundled images enable unauthenticated client 4222. Guide advice: mount and explicitly select protected configuration.", "components": ["image"], "sources": ["image:sce5559697b44", "image:sb95a0e9bb677"], "status": "REASONED"},
    "image-monitor": {"text": "Bundled images enable unauthenticated monitoring 8222. Guide advice: remove or bind privately.", "components": ["image"], "sources": ["image:sce5559697b44", "image:sb95a0e9bb677"], "status": "REASONED"},
    "image-route": {"text": "Bundled route 6222 uses published ruser/T0pS3cr3t and my_cluster. Guide advice: remove or replace with private credentials.", "components": ["image"], "sources": ["image:sce5559697b44", "image:sb95a0e9bb677"], "status": "REASONED"},
    "image-bind": {"text": "At v2.15.4, bundled listeners without hosts use 0.0.0.0, dual-stack where IPv4-mapped IPv6 is supported (Go go1.26.8 source; Go 1.27.5 source not read). Guide advice: restrict publication.", "components": ["image-server", "go"], "sources": ["image-server:s0c93aa68b64a", "image-server:sd033ad7f2467", "image-server:sb400eab391e8", "image-server:s56829e682a11", "image-server:sd8f4d8fc173a", "image-server:s431e39a0c9f6", "go:s172a98468ce6"], "status": "REASONED"},
    "static-auth": {"text": "Separate password/NKey users may coexist; a user's NKey replaces its password pair, without requiring JWT mode.", "components": ["server-docs"], "sources": ["server-docs:se640dd73f45d"], "status": "REASONED"},
    "passwords": {"text": "Generate bcrypt interactively; protect seeds and password inputs; hashes do not replace TLS.", "components": ["cli", "server-docs"], "sources": ["server-docs:se640dd73f45d", "cli:s2a339b9b602a"], "status": "REASONED"},
    "anonymous": {"text": "no_auth_user admits anonymous clients as a named identity; omit unless deliberate, as the NATS authentication basics page advises.", "components": ["server", "server-docs"], "sources": ["server-docs:se640dd73f45d", "server:s001010d7d348"], "status": "REASONED"},
    "operator": {"text": "Operator signs account JWTs, accounts sign users; preload resolver accounts and protect signing seeds off the broker.", "components": ["server-docs"], "sources": ["server-docs:s468e604fd22d", "server-docs:s5f9b8e5012ec"], "status": "REASONED"},
    "jwt-proof": {"text": "Non-bearer users prove seed possession by nonce signature; bearer JWT possession is sufficient.", "components": ["server-docs"], "sources": ["server-docs:s5f9b8e5012ec"], "status": "REASONED"},
    "permissions-default": {"text": "Absent user/default permissions means unrestricted account access; explicit permissions replace defaults.", "components": ["server", "server-docs"], "sources": ["server-docs:s7a81108db86e", "server:s001010d7d348"], "status": "REASONED"},
    "allow-lists": {"text": "Publish/subscribe lists are independent; nonempty allows restrict, empty allows do not; matching static deny wins.", "components": ["server", "server-docs"], "sources": ["server-docs:s7a81108db86e", "server:scb4db572b0a5"], "status": "REASONED"},
    "inboxes": {"text": "Guide advice: use identity-specific reply inboxes. The authorization page's example grants _INBOX.>, and this guide infers that grant also matches other clients' replies.", "components": ["server-docs"], "sources": ["server-docs:s7a81108db86e"], "status": "REASONED"},
    "queues": {"text": "Guide advice: require the assigned queue in subscription permissions. A bare subject grant defeats queue-only restriction.", "components": ["server-docs"], "sources": ["server-docs:see8fdd7cdcf7"], "status": "REASONED"},
    "responses": {"text": "allow_responses can override static publish denial for tracked replies; bound count/expiry, not an absolute subject allow-list.", "components": ["server", "server-docs"], "sources": ["server-docs:s3eced14a9c7a", "server:scb4db572b0a5"], "status": "REASONED"},
    "tls": {"text": "Client TLS validates endpoint identity; verify requires client certificates but password requirements come from authentication.", "components": ["server", "server-docs"], "sources": ["server-docs:s54ebf5db9564", "server-docs:se9d8f0116aa0", "server:s001010d7d348"], "status": "REASONED"},
    "tls-map": {"text": "verify_and_map derives configured identity from certificate attributes and enables verification itself.", "components": ["server", "server-docs"], "sources": ["server-docs:se9d8f0116aa0", "server:s001010d7d348"], "status": "REASONED"},
    "monitor-default": {"text": "Native monitoring is off unless enabled, conventionally 8222; HTTPS adds transport security, not NATS login or client mTLS.", "components": ["server", "server-docs"], "sources": ["server-docs:s524e33e8c24d", "server:s245adc885446"], "status": "REASONED"},
    "monitor-data": {"text": "/varz, /connz, /routez and JetStream /jsz disclose metadata; subs/auth query options add details, not authentication.", "components": ["server", "server-docs"], "sources": ["server-docs:s524e33e8c24d", "server:s245adc885446"], "status": "REASONED"},
    "monitor-boundary": {"text": "Bind monitoring privately; the cited pages do not mention a proxy, so proxy bypass prevention is this guide's recommendation.", "components": ["server-docs"], "sources": ["server-docs:s524e33e8c24d", "server-docs:sf02d263ec6e8"], "status": "REASONED"},
    "jetstream-port": {"text": "JetStream adds a persistence layer reported at /jsz; whether it opens a listener of its own is not established from the cited pages.", "components": ["server-docs"], "sources": ["server-docs:scd743849d62e", "server-docs:s524e33e8c24d"], "status": "REASONED"},
    "cluster": {"text": "Conditional private 6222 routes have separate credentials/TLS; explicit URLs need credentials; cluster TLS verifies peers.", "components": ["server-docs"], "sources": ["server-docs:s2e1ad079a3bf"], "status": "REASONED"},
    "gateway": {"text": "Conditional private 7222 gateways verify peers; reject_unknown_cluster supplements credentials, not replaces them.", "components": ["server-docs"], "sources": ["server-docs:s9371709dd080"], "status": "REASONED"},
    "peer-urls": {"text": "Guide advice: match SANs, advertisements and URLs; keep insecure disabled. Known-URL certificate checks constrain dynamic growth.", "components": ["server-docs"], "sources": ["server-docs:s2e1ad079a3bf", "server-docs:s9371709dd080"], "status": "REASONED"},
    "leaf": {"text": "Conditional 7422 leaf auth/TLS is independent; static password and operator credentials recipes are alternatives.", "components": ["server-docs"], "sources": ["server-docs:se29432096847", "server-docs:s812e43517c7c", "server-docs:s65f0d3357c65"], "status": "REASONED"},
    "leaf-accounts": {"text": "Outbound account is local; this guide infers the hub's authentication of remote credentials selects the hub account; v2.15.4 starts no leaf listener without a leafnode port.", "components": ["server-docs", "server"], "sources": ["server-docs:s65f0d3357c65", "server:s01ec605bde9d"], "status": "REASONED"},
    "leaf-url": {"text": "Use a nats-leaf or ws remote URL scheme, as the leafnode remotes reference advises; at v2.15.4 the parser checks only that the URL parses, and a remote uses TLS with a tls block, a wss:// URL or a hub requiring TLS on a solicited connection (but a non-websocket remote with a proxy and no TLS configuration is closed instead); this guide found no code doing so for tls://.", "components": ["server", "server-docs"], "sources": ["server-docs:s65f0d3357c65", "server:sc82db840446f", "server:s6cd56bb91c7c", "server:s8119534b8987", "server:s3e0ba106d14e", "server:s9be312a14387"], "status": "REASONED"},
    "connection-default": {"text": "Documented client-connection default is 65,536; configured limits are capacities, not attempt-rate limits.", "components": ["server-docs"], "sources": ["server-docs:s4532e40c78ec"], "status": "REASONED"},
    "payload-default": {"text": "Documented payload default is 1 MiB; max_payload must not exceed max_pending.", "components": ["server-docs"], "sources": ["server-docs:s4532e40c78ec"], "status": "REASONED"},
    "runtime-budgets": {"text": "Guide advice: set per-server/account connections, per-client subscriptions, control-line/pending limits and TLS/auth/write deadlines for workload.", "components": ["server-docs"], "sources": ["server-docs:se5f31c6269c9", "server-docs:s4532e40c78ec", "server-docs:s077fb5dcad29"], "status": "REASONED"},
    "accounts": {"text": "Top-level users share $G; separate account spaces and restrict exports to intended importing accounts.", "components": ["server-docs"], "sources": ["server-docs:s8cba9edd33b5", "server-docs:sb07c45120b77"], "status": "REASONED"},
    "system-account": {"text": "Default system name is $SYS; selected SYS contains administrative identities, not application users.", "components": ["server", "server-docs"], "sources": ["server-docs:s8cba9edd33b5", "server:s001010d7d348"], "status": "REASONED"},
    "jetstream-server": {"text": "Conditional store_dir and memory/file budgets bound storage, not all process memory or filesystem use.", "components": ["server-docs"], "sources": ["server-docs:s2aa6be0b95f3"], "status": "REASONED"},
    "jetstream-queue": {"text": "request_queue_limit bounds pending JetStream API work, not connection attempts.", "components": ["server-docs"], "sources": ["server-docs:sb0a95cb44e8c"], "status": "REASONED"},
    "jetstream-account": {"text": "Guide advice: set account memory/file, stream count, required max_bytes, per-stream byte and acknowledgement ceilings; inspect effective reload results.", "components": ["server-docs"], "sources": ["server-docs:sac96fc2fd82c"], "status": "REASONED"},
    "consumer-limit": {"text": "v2.15.4 account max_consumers is enforced per stream, standalone and clustered, not as a total account consumer count; the standalone check skips recovery and servers with a cluster or gateway port; Direct and sourcing consumers are exempt.", "components": ["server", "server-docs"], "sources": ["server-docs:sac96fc2fd82c", "server:s56221a63eb89", "server:s6ed5eff0c640", "server:s181e2caa6a9f", "server:s610aed8bf1f2", "server:s9d9094e13e92"], "status": "REASONED"},
    "consumer-default": {"text": "From 2.15, a stream with no consumer limit of its own or its account's gets default_max_consumers, 1000 unless set; -1 there disables it, but -1 on a stream or account does not.", "components": ["server", "server-docs"], "sources": ["server-docs:s662c31203437", "server-docs:s85083ec03e6c", "server:s6ed5eff0c640", "server:s181e2caa6a9f", "server:s70c8e722ad20", "server:s35583c5259dc", "server:sb1ffe6689265"], "status": "REASONED"},
    "jetstream-auth": {"text": "Core-only users deny API subjects; legitimate JetStream apps need reviewed resource, reply and acknowledgement permissions.", "components": ["server", "server-docs"], "sources": ["server-docs:s7a81108db86e", "server:s7bddfb255dfd"], "status": "REASONED"},
    "domains": {"text": "EDGE/HUB domains isolate JetStream systems across leaf links; this guide infers they are not tenant authorization boundaries.", "components": ["server-docs"], "sources": ["server-docs:sccd84f1a4406", "server-docs:s739889828b7d"], "status": "REASONED"},
    "encryption": {"text": "Conditional server-wide file-store encryption uses protected key material, at least 32 bytes as the JetStream encryption_key reference recommends; aes selects AES-GCM.", "components": ["server-docs"], "sources": ["server-docs:s54ebf5db9564", "server-docs:s5c67c71c763a", "server-docs:s21378b23fccd"], "status": "REASONED"},
    "rotation": {"text": "Previous-key transition needs restart and recovery tests; protect keys and backups separately.", "components": ["server-docs"], "sources": ["server-docs:s54ebf5db9564", "server-docs:sebfa61302021"], "status": "REASONED"},
    "mqtt": {"text": "Optional private MQTT TLS stores state in JetStream, on a leaf possibly the hub's, and needs scoped translated subjects, protocol-restricted users and reviewed anonymous overrides.", "components": ["server-docs"], "sources": ["server-docs:sce86f77690da", "server-docs:s7255e9ec521c", "server-docs:sb21fa571a215"], "status": "REASONED"},
    "mqtt-jwt": {"text": "Operator-mode MQTT uses explicitly permitted bearer JWT passwords, not normal NKey nonce proof.", "components": ["server-docs"], "sources": ["server-docs:sb21fa571a215"], "status": "REASONED"},
    "websocket": {"text": "Optional 8443 WSS needs scoped users/inboxes and origin policy; non-browser Origin is not authentication.", "components": ["server-docs"], "sources": ["server-docs:sce86f77690da", "server-docs:s32c27329e016"], "status": "REASONED"},
    "websocket-tls": {"text": "WebSocket TLS is required unless no_tls disables it. Guide advice: protect proxy backends and review listener auth overrides.", "components": ["server-docs"], "sources": ["server-docs:s32c27329e016"], "status": "REASONED"},
    "callout": {"text": "Conditional auth callout needs dedicated AUTH account, narrow bypass users, signed responses and encrypted XKey exchanges.", "components": ["server", "server-docs"], "sources": ["server-docs:s6ce4e35cae81", "server-docs:sc7f484b67ca6", "server:s847497eaf84e"], "status": "REASONED"},
    "callout-mode": {"text": "Static and operator workflows differ; allowed_accounts is mode-dependent; unavailable authenticator must reject admission.", "components": ["server", "server-docs"], "sources": ["server-docs:s6ce4e35cae81", "server:s001010d7d348"], "status": "REASONED"},
    "callout-bypass": {"text": "At v2.15.4 a listed auth_users name, NKey or account-listed JWT subject skips the callout; the v2.15.1 and v2.14.8 release notes list an auth_users bypass fix; which code holds it is not established. On the maintained 2.14 line the latest release was v2.14.11 in December 2026.", "components": ["server", "server-docs"], "sources": ["server:s62841e185b85", "server:s23bdcf3ccea6", "server:s470357bafcfe", "server:s49488f3686dd", "server-docs:s4048b7314704"], "status": "REASONED"},
    "resolver-update-fix": {"text": "Older releases let a claims update with an older account JWT replace the newer one in the full and cache resolvers, restoring old signing keys and dropping later revocations; the latest release, v2.15.4 when checked in December 2026, rejects it.", "components": ["server"], "sources": ["server:s715aed812aeb", "server:sc6122fc083ad"], "status": "REASONED"},
    "subscribe-filter-fix": {"text": "Older releases let a subscribe allow entry with a single-token wildcard permit a subscription with a full wildcard in that position; the latest release, v2.15.4 when checked in December 2026, has the fix.", "components": ["server"], "sources": ["server:s715aed812aeb", "server:sc7315a2601b9"], "status": "REASONED"},
    "reply-api-fix": {"text": "Older releases let a requester name a JetStream API subject as its reply subject, so a response grant let the reply issue that request; the latest release, v2.15.4 when checked in December 2026, records no grant for it.", "components": ["server"], "sources": ["server:s825ab12ea740", "server:sfae621902203"], "status": "REASONED"},
    "mqtt-jwt-limits-fix": {"text": "Older releases did not enforce user JWT payload and subscription limits for MQTT clients; the latest release, v2.15.4 when checked in December 2026, has the fix.", "components": ["server"], "sources": ["server:s825ab12ea740", "server:sa0ceab048382"], "status": "REASONED"},
    "callout-fixes": {"text": "Older releases let a callout-placed client in the callout account subscribe to the request subject and use the callout reply inboxes, dropped callout denies on default-permission updates, skipped the returned JWT src restriction and limits, and sent an invalid operator-mode sentinel JWT to the callout; the latest release, v2.15.4 when checked in December 2026, has the fixes.", "components": ["server"], "sources": ["server:s825ab12ea740", "server:s715aed812aeb", "server:s8967ff314629", "server:s3f3559015e14", "server:sa0ceab048382", "server:s9c98ec482295"], "status": "REASONED"},
    "callout-xkey-fix": {"text": "With a callout XKey set and no server XKey pair, v2.15.2 did not open an encrypted callout answer and passed it to the JWT decoder as received; v2.15.4 refuses the callout, a fix that only the v2.15.3 notes list among those read.", "components": ["server"], "sources": ["server:s825ab12ea740", "server:s99013e2978e1"], "status": "REASONED"},
    "maintained-line": {"text": "The NATS release information page lists 2.15 as latest and 2.14 as maintained; the v2.14.8 to v2.14.11 notes list the fixes named here except the resolver update and encrypted callout fixes, which need v2.15.4 or a later 2.15 release.", "components": ["server-docs", "server"], "sources": ["server-docs:s4048b7314704", "server:s555801216b01", "server:s8ad37c681818", "server:s49488f3686dd", "server:s470357bafcfe"], "status": "REASONED"},
    "files": {"text": "Dedicated non-root broker reads necessary secrets and writes state; application/signing seeds stay with their owners.", "components": ["server-docs"], "sources": ["server-docs:s468e604fd22d", "server-docs:sf02d263ec6e8"], "status": "REASONED"},
    "verify-offline": {"text": "One real run of 29 December 2026 passed nats-server -t on the filled section 14 configuration and an altered copy of it, and refused two malformed controls; the configurations of other sections and key generation remain unobserved. Pair valid parsing fixtures with malformed controls and separately scan placeholders.", "components": ["server", "cli"], "sources": ["server:s001010d7d348", "cli:s2a339b9b602a"], "status": "REASONED"},
    "verify-identity": {"text": "Guide advice: inspect running identity, effective config/limits, every listener namespace and host publication. File inspection alone is insufficient.", "components": ["server-docs"], "sources": ["server-docs:s4532e40c78ec", "server-docs:sf02d263ec6e8"], "status": "REASONED"},
    "cli-input": {"text": "Clear inherited NATS_* and saved contexts; password uses guarded one-command environment input, still locally readable.", "components": ["cli"], "sources": ["cli:s2a339b9b602a", "cli:s04c4ebf903fa"], "status": "REASONED", "verify": [1, 2, 3, 4]},
    "verify-auth": {"text": "Guide advice: require allowed publish, missing/wrong-password rejection, certificate/hostname discrimination and forbidden subject errors. A connection negative counts as refused only with its refusal text and a passing closing control; any other failure is inconclusive. In one real run of 29 December 2026 the fixed broker refused each negative; no broker that admits one was run.", "components": ["server", "cli", "server-docs", "go"], "sources": ["server-docs:se640dd73f45d", "server-docs:se9d8f0116aa0", "server:scb4db572b0a5", "cli:s04c4ebf903fa", "cli:s02fca1e47ad8", "cli:s4607ba7129b4", "go:s2473edfea040"], "status": "REASONED", "verify": [1]},
    "verify-delivery": {"text": "Guide advice: require exact live markers. Quiet subscribers and publish success alone prove no delivery. Only a violation of the step's own kind counts as a refusal. In one real run of 29 December 2026 the consumer block printed the exact marker.", "components": ["cli", "server-docs"], "sources": ["server-docs:s7a81108db86e", "cli:s9649baca12b6"], "status": "REASONED", "verify": [2, 3]},
    "verify-queue": {"text": "Assigned queue receives marker; wrong/no queue rejects with matched positive delivery.", "components": ["server", "cli", "server-docs"], "sources": ["server-docs:see8fdd7cdcf7", "server:scb4db572b0a5", "cli:s9649baca12b6"], "status": "REASONED", "verify": [2, 3]},
    "verify-response": {"text": "Same worker connection sends one timely reply; extra, expired and unrelated replies must fail.", "components": ["server", "cli", "server-docs"], "sources": ["server-docs:s3eced14a9c7a", "server:scb4db572b0a5", "cli:s04c4ebf903fa"], "status": "REASONED", "verify": [4]},
    "verify-accounts": {"text": "Guide advice: created marker stays in ORDERS; shipped marker reaches ANALYTICS; keep count controls live and reject third-account imports.", "components": ["cli", "server-docs"], "sources": ["server-docs:s8cba9edd33b5", "server-docs:sb07c45120b77", "cli:s9649baca12b6"], "status": "REASONED", "verify": [2, 3]},
    "verify-system": {"text": "sys-admin gets system response; tenant gets corresponding publish-permission rejection.", "components": ["cli", "server-docs"], "sources": ["server-docs:s8cba9edd33b5", "cli:s04c4ebf903fa"], "status": "REASONED", "verify": [4]},
    "verify-js-auth": {"text": "Provisioner creates, inspects, retrieves and deletes fixtures; Core-only identity must receive API-subject denials.", "components": ["server", "cli", "server-docs"], "sources": ["server-docs:sac96fc2fd82c", "server:s7bddfb255dfd", "cli:s04c4ebf903fa"], "status": "REASONED", "verify": [4]},
    "verify-js-limits": {"text": "Guide advice: test byte reservations, stored bytes, stream/consumer counts and ack ceiling independently with below-limit controls.", "components": ["server", "server-docs"], "sources": ["server-docs:s2aa6be0b95f3", "server-docs:sac96fc2fd82c", "server:s56221a63eb89", "server:s7bddfb255dfd"], "status": "REASONED", "verify": [4]},
    "verify-recovery": {"text": "Guide advice: copied encrypted store must recover with correct key and fail with missing/wrong key; test rotation, not just marker absence.", "components": ["server", "server-docs"], "sources": ["server-docs:s54ebf5db9564", "server-docs:sebfa61302021", "server:s7bddfb255dfd"], "status": "REASONED", "verify": [4]},
    "verify-peers": {"text": "Actual links need cross-server delivery plus credential/certificate/network denials; client-port/TCP/TLS checks do not substitute.", "components": ["server-docs"], "sources": ["server-docs:s2e1ad079a3bf", "server-docs:s9371709dd080", "server-docs:se29432096847"], "status": "REASONED"},
    "verify-monitor": {"text": "Collector retrieves expected JSON; unauthorized direct backend cannot answer, and any HTTP status it gives is a finding; curl exit 7 counts only with a collector 200 from the same broker at about the same time. In one real run of 29 December 2026 the block got 200 from all four endpoints as collector; no observer on another host was run.", "components": ["server-docs"], "sources": ["server-docs:s524e33e8c24d", "server-docs:sf02d263ec6e8"], "status": "REASONED", "verify": [5]},
    "verify-proxy": {"text": "Conditional proxy needs anonymous refusal, authenticated JSON success and direct-backend bypass denial.", "components": ["server-docs"], "sources": ["server-docs:s524e33e8c24d", "server-docs:sf02d263ec6e8"], "status": "REASONED", "verify": [5]},
    "verify-optional": {"text": "Guide advice: test MQTT translated subjects/bearer identity, WSS origins versus auth, and callout outage, grants and XKey failures separately.", "components": ["server-docs"], "sources": ["server-docs:sce86f77690da", "server-docs:s7255e9ec521c", "server-docs:sb21fa571a215", "server-docs:s32c27329e016", "server-docs:s6ce4e35cae81"], "status": "REASONED"},
    "verify-pressure": {"text": "Bounded workloads distinguish connection/subscription/payload/control-line/timeouts/slow-consumer/API limits with healthy controls.", "components": ["server-docs"], "sources": ["server-docs:se5f31c6269c9", "server-docs:s4532e40c78ec", "server-docs:s077fb5dcad29", "server-docs:sb0a95cb44e8c"], "status": "REASONED"},
    "open-questions": {"text": "Not established: a JetStream listener of its own, v2.14.11 listener source, the contents of the published images beyond their source, tag map, index entry and what the one pull of 29 December 2026 showed, Go 1.27.5 socket source, which code holds the auth_users fix, MQTT with no JetStream reachable, and consumer-limit checks on unclustered JetStream with a cluster or gateway port.", "components": ["server-docs", "library", "go", "server"], "sources": ["server-docs:scd743849d62e", "server-docs:sb21fa571a215", "library:s6c2edf66786c", "library:sd9f36cd59000", "go:s172a98468ce6", "server:s743c8c7c44c1", "server:s62841e185b85", "server:s23bdcf3ccea6", "server:s470357bafcfe", "server:s9d9094e13e92"], "status": "REASONED"}
  }
}
````
<!-- version-basis:end -->
