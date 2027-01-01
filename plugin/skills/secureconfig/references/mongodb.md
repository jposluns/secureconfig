# MongoDB: TLS and authorization

MongoDB is a database that stores records as flexible, JSON-like documents. This guide helps your AI assistant configure it securely, including authorization with collection-scoped application roles, a private bind, TLS for clients and cluster members, and, on MongoDB Enterprise only, auditing, diagnostic-log redaction and native storage encryption.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/mongodb.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against MongoDB bind source r9.0.9 and r8.0.40, MongoDB documentation 9.0 and 8.0, and MongoDB server fix for ticket SERVER-130169; 2 further sources are pinned to a commit and 3 carry no recorded version. Metadata reviewed 2026-12-26; documentation checked September 2026. The guide records 98 claims: 1 demonstrated by a check that ran; 97 reasoned from cited sources and any earlier-form run (not a live demonstration of the shipped form).

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

MongoDB's history of mass data leaks comes from 2 settings: binding to all interfaces and running with authorization off. Fix both before anything else, then add TLS. Use a supported MongoDB release and its current security patches. MongoDB 4.2 reached end of life on April 30, 2023; it is not a deployment recommendation. Compatibility note: these examples use `tls` options; older configurations used `ssl` names. Check the [vendor lifecycle schedule](https://www.mongodb.com/legal/support-policy/lifecycles) before deploying.

This guide covers MongoDB 9.0.9 and, for major 8, 8.0.40, the newest release of the 8.0 line. MongoDB calls 8.0 a major release and 8.3 a minor release, so the 8.x statements here follow 8.0. Of 8.3.18, the highest 8.x release, only the bind code, the release notes and the alerts were read. See the [8.0](https://www.mongodb.com/docs/v9.0/release-notes/8.0/) and [8.3](https://www.mongodb.com/docs/manual/release-notes/8.3/) release notes.

For a self-managed server, run at least 9.0.9, 8.3.18, 8.0.40 or 7.0.50, the lowest releases that hold every server fix this guide lists. These flaws need no login or expose login material:

- CVE-2026-118383 (score 9.5), "Pre-authentication use-after-free in MongoDB Server replica set primary catch-up", is fixed in 9.0.7, 8.3.16, 8.0.37 and 7.0.48. It affects replica set members, including those of sharded clusters, not a standalone `mongod`. The record also lists fixes in 6.0.30, 5.0.35 and 4.4.32 for those older lines.
- CVE-2026-141644 (score 8.7), "Unauthenticated remote crash via unchecked return value in X.509 distinguished-name parsing", is fixed in 9.0.9 and 8.3.18. It affects servers that use X.509-capable cluster authentication and accept client connections without a certificate. Its record lists only 9.0 and 8.3.
- CVE-2026-147581, CVE-2026-147582 and CVE-2026-147583 (score 8.7 each) need no login: a missing check that ties up the server, time updates that can stop a sharded cluster (147582, sharded clusters only) and a crash (147583, only a `mongod` without sharding). Self-managed 8.0 servers get all three fixes in 8.0.40. The alerts name 8.0.39 and, for the first two, 7.0.49, both marked "Atlas Only" in the release notes, so run 8.0.40 or 7.0.50. No 7.0 fix is listed for the third, and no 9.0 or 8.3 range for any of them.
- CVE-2026-141622 (score 7.7), "Authentication material of other users returned in diagnostic command output", is fixed in 9.0.9, 8.3.18, 8.0.40 and 7.0.50. A user with a cluster monitoring privilege can use it to obtain another user's credential.

These alerts and their CVE records list no 8.2 range, so whether 8.2 is affected is unknown: move an 8.2 server to 8.3.18, and from there to 9.0.9 if you want 9.0 (this guide's advice). See the [MongoDB alerts](https://www.mongodb.com/resources/products/alerts) and the [9.0 release notes](https://www.mongodb.com/docs/manual/release-notes/9.0/).

This guide covers self-managed Community and Enterprise deployments. Tier labels below describe deployment priorities, not MongoDB subscription tiers.

## 1. Enable authorization and create the admin user

In `/etc/mongod.conf`, merge these settings into the existing mappings:

```yaml
net:
  port: 27017
  bindIp: 127.0.0.1        # widen deliberately, e.g. 127.0.0.1,10.0.0.5
security:
  authorization: enabled
```

Write `enabled` in lower case, exactly as shown. From 9.0.0, 8.3.9, 8.2.13, 8.0.30 and 7.0.41, `mongod` rejects any value other than `enabled` or `disabled` at startup. Earlier releases silently ignore incorrect case, such as `Enabled`, and leave authorization disabled (CVE-2026-82067, score 9.2). See the authorization option in the [9.0](https://www.mongodb.com/docs/v9.0/reference/configuration-options/) and [8.0](https://www.mongodb.com/docs/v8.0/reference/configuration-options/) references. The "Unauthenticated collection access" check below reveals it.

The official Docker images (7.0, 8.0 and 8.3 at their pinned commit) do not start from those settings. The 9.0 Linux image at commit `81c08853947d9521436f113008e72ae9d2a481e3` handles the credentials, the bind address and the default command the same way; no 9.0 Windows image was read. On Linux, for the `mongod` command, their default, the entrypoint adds `--bind_ip_all` whenever neither the arguments nor a configuration file passed with `--config` sets a bind address (`bindIp`, or `bindIpAll: true`; the entrypoint reads only a file named by `--config`, not by the short form `-f`, so a bind set only in a `-f` file does not stop it). The same Linux entrypoint, for the `mongod` command, adds `--auth` only when both `MONGO_INITDB_ROOT_USERNAME` and `MONGO_INITDB_ROOT_PASSWORD` (or their `_FILE` forms) are set; setting only one makes the entrypoint exit. A Linux container started with neither credential, and with no bind, authorization or internal-authentication (`keyFile`, `clusterAuthMode`) setting in its arguments or in a configuration file passed with `--config` or `-f`, therefore listens on every IPv4 address (and on IPv6 as well only if `net.ipv6` is true, by `--ipv6` or in a configuration file) with authorization off. The Windows images have no such entrypoint: their command is `mongod --bind_ip_all`, and the credential variables do not turn authorization on. `mongod` reads no configuration file unless one is passed with `--config` or `-f`, so mounting this file is not enough: supply both credentials on Linux, or pass the configuration with `--config` (its loopback `bindIp` then refuses connections through a published port, so add the container's own address if clients connect that way), and publish only to host loopback or a private network.

Restart the package-managed service, then use the localhost exception to create the first administrator. Connect from the server itself with `mongosh`, keeping the listener on loopback until TLS is active. The exception applies to an installation without existing users or roles; it is not an administrative recovery mechanism. See [enable access control](https://www.mongodb.com/docs/manual/tutorial/enable-authentication/).

```javascript
db.getSiblingDB("admin").createUser({
  user: "admin",
  pwd: passwordPrompt(),
  mechanisms: ["SCRAM-SHA-256"],
  roles: [{ role: "userAdminAnyDatabase", db: "admin" }]
});
```

Creating that first user ends the localhost exception but does not authenticate the current shell. Authenticate before creating anything else: `db.getSiblingDB("admin").auth("admin", passwordPrompt())`.

Before 9.0.7, 8.3.16, 8.0.37 and 7.0.48, an incorrect authorization check in the localhost exception could give unauthorized administrative access (CVE-2026-120815, score 8.6). Its record points to the ticket that the notes for 9.0.7, 8.3.16, 8.0.37 and 7.0.48 list as a fix for the exception staying active after a `$external` user is created. The CVE text itself names no user condition, so upgrade even where an administrator already exists. Once an administrator exists, set `enableLocalhostAuthBypass: false` under `setParameter` in each `mongod` configuration and restart; recovering a lost administrator does not use this exception (this guide's reading of the [parameters](https://www.mongodb.com/docs/v9.0/reference/parameters/) and the [localhost exception](https://www.mongodb.com/docs/manual/core/localhost-exception/) pages). Until you upgrade an older server, treat anyone who can reach its loopback listener as a possible administrator. See the [MongoDB alerts](https://www.mongodb.com/resources/products/alerts) and the [9.0 release notes](https://www.mongodb.com/docs/manual/release-notes/9.0/).

Complete section 2 before running the application-user commands below. Reconnect as the administrator over TLS, using section 3's SCRAM connection form with username `admin` and authentication database `admin`. While binding remains local, use a certificate hostname that resolves to loopback on the server. `passwordPrompt()` keeps the password out of the command text but does not encrypt the data sent by `createUser()`; TLS protects that transport. See [user creation and its transport warning](https://www.mongodb.com/docs/manual/reference/method/db.createuser/).

### Collection-scoped application roles

Tier 1. Community and Enterprise.

A compromised application can read or modify unrelated data when its account has broader privileges than its workload requires.

Create a separate identity per application, per [authentication.md](authentication.md). The database containing a user is its authentication database; its assigned roles determine access. Use `read` for database-wide readers. Use `readWrite` only when its collection and index management permissions are appropriate. The [vendor's role capability table](https://www.mongodb.com/docs/compass/connect/required-access/) documents those broader permissions.

For narrower access, run this in an authenticated administrative `mongosh` session over TLS:

```javascript
db.getSiblingDB("REPLACE_WITH_APP_DB").createRole({
  role: "REPLACE_WITH_APP_ROLE",
  privileges: [{
    resource: {
      db: "REPLACE_WITH_APP_DB",
      collection: "REPLACE_WITH_COLLECTION"
    },
    actions: ["find", "insert", "update"]
  }],
  roles: []
});

db.getSiblingDB("REPLACE_WITH_APP_DB").createUser({
  user: "REPLACE_WITH_APP_USER",
  pwd: passwordPrompt(),
  mechanisms: ["SCRAM-SHA-256"],
  roles: [{
    role: "REPLACE_WITH_APP_ROLE",
    db: "REPLACE_WITH_APP_DB"
  }]
});
```

This role grants no document deletion, collection dropping, or index management. It does permit creating the named non-capped collection: MongoDB accepts `insert` privilege on that collection for this operation. Provision collections and indexes through a separate deployment identity, and add privileges only for operations the application needs. See [privilege actions](https://www.mongodb.com/docs/manual/reference/privilege-actions/) and [collection creation privileges](https://www.mongodb.com/docs/manual/reference/command/create/).

Both `privileges` and `roles` are required in `createRole()`. A role outside `admin` can grant privileges only within its own database and inherit only roles from that database. See [createRole](https://www.mongodb.com/docs/manual/reference/method/db.createrole/).

At the time of writing, omitting a user's `mechanisms` normally creates both SCRAM-SHA-1 and SCRAM-SHA-256 credentials. Omitting the connection's `authMechanism` permits negotiation to fall back from SCRAM-SHA-256 to SCRAM-SHA-1. The explicit user and client settings here restrict this application to SCRAM-SHA-256; confirm driver compatibility before restricting existing users. See [credential creation](https://www.mongodb.com/docs/manual/reference/method/db.createuser/) and [connection negotiation](https://www.mongodb.com/docs/manual/reference/connection-string-options/).

### Restrict application authentication sources

Tier 1 where remote connections are required. Community and Enterprise.

A stolen credential remains usable from any reachable source unless authentication also checks the connection's origin.

After creating the application user, apply source restrictions from the administrative TLS session. Substitute the application's actual source network and every database listener address through which it must authenticate:

```javascript
db.getSiblingDB("REPLACE_WITH_APP_DB").updateUser(
  "REPLACE_WITH_APP_USER",
  {
    authenticationRestrictions: [{
      clientSource: ["10.20.10.0/24"],
      serverAddress: ["10.20.0.11", "10.20.0.12", "10.20.0.13"]
    }]
  }
);
```

`clientSource` matches the client address MongoDB sees. `serverAddress` matches the local address that accepted the connection. Account for proxies, NAT, routers, failover, and alternate paths. These restrictions govern authentication; they do not prevent TCP connections from reaching the listener.

Keep an administrative recovery path while changing restrictions. Incompatible restrictions inherited through multiple roles can prevent a user from authenticating. See [updateUser authentication restrictions](https://www.mongodb.com/docs/manual/reference/method/db.updateuser/).

MFA: the wire protocol has no TOTP dialogue in Community edition; x.509 client-certificate authentication adds a possession factor held by the connecting machine for direct connections, stronger than a password alone but not MFA for a person. Put human paths to the host, including SSH and admin UIs, behind MFA per [mfa.md](mfa.md). Community supports [SCRAM and x.509 authentication](https://www.mongodb.com/docs/manual/administration/security-checklist/).

### Cap incoming connections

Tier 2. Community and Enterprise; the MongoDB 9.0 and 8.0 configuration references mark no edition restriction on this setting, unlike its Enterprise-only options.

Each incoming connection uses two file descriptors and a thread in `mongod` or `mongos`, and low operating-system limits can lead to failed connections and loss of service. Merge a cap into the existing `net` mapping, substituting a whole number for the placeholder:

```yaml
net:
  maxIncomingConnections: REPLACE_WITH_CONNECTION_LIMIT
```

`net.maxIncomingConnections` is the maximum number of simultaneous connections that `mongos` or `mongod` accepts, and it has no effect if it is higher than the operating system's configured maximum connection tracking threshold. Do not set it too low: the configuration reference warns that you may then encounter errors during normal application operation. The `mongod` reference documents a `--maxConns` command-line option for `mongod` alone, in nearly the same words, except that it says you will encounter those errors; this guide keeps the setting in the configuration file. For a `mongos` whose client creates multiple connections and lets them time out rather than closing them, MongoDB advises a value slightly higher than the maximum number of connections that the client creates, or the maximum size of the connection pool. The cap is an addition to the private bind, firewall rules and authorization, not a replacement for them.

At the time of writing, the MongoDB 9.0 configuration reference marks this setting as changed in version 8.1 (and 8.0.16 and 7.0.31). The 9.0 and 8.0 references give its default as `(RLIMIT_NOFILE / 2) * 0.8` on Linux and 1,000,000 on Windows. On Linux the value must be less than or equal to `(RLIMIT_NOFILE / 2) * 0.8`, a bound computed from the process's open-file limit; if you set a larger value, MongoDB uses the default instead. See the [maxIncomingConnections option](https://www.mongodb.com/docs/v9.0/reference/configuration-options/#mongodb-setting-net.maxIncomingConnections) and the [`--maxConns` option](https://www.mongodb.com/docs/v9.0/reference/program/mongod/#std-option-mongod.--maxConns).

MongoDB recommends an open-files (`-n`) limit of 64000 and a processes/threads (`-u`) limit of 64000 for `mongod` and `mongos`, and generates a startup warning when the open-files limit is under 64000. A service file installed through a package manager such as `yum` or `apt` already contains these values. For another systemd service, set `LimitNOFILE=64000` and `LimitNPROC=64000` in the `[Service]` section of its service file, then restart the service; changed limits apply only after the process restarts. See [UNIX ulimit settings](https://www.mongodb.com/docs/v9.0/reference/ulimit/#recommended-ulimit-settings).

## 2. Enable TLS

Get a certificate using [free-certificates.md](free-certificates.md) or [self-signed.md](self-signed.md). Its SAN must cover the hostname clients use.

For initial installation, run the following as root with an unused destination in an existing, protected directory. Substitute the operating system account and group running `mongod`:

```bash
(
  set -eC
  umask 077
  cat server.crt server.key > /etc/ssl/mongodb/server.pem
  chown REPLACE_WITH_MONGOD_OS_USER:REPLACE_WITH_MONGOD_OS_GROUP /etc/ssl/mongodb/server.pem
  chmod 600 /etc/ssl/mongodb/server.pem
)
```

The creation mask applies before the private key is written. `set -C` refuses to overwrite an existing regular file. This is an initial-install block, not a certificate-rotation procedure. If the service cannot read the PEM, fix ownership and directory access; do not make the private key world-readable. See the Bash documentation for [umask](https://www.gnu.org/software/bash/manual/html_node/Bourne-Shell-Builtins.html) and [redirection](https://www.gnu.org/software/bash/manual/bash.html).

Merge `tls` into the existing `net` mapping, preserving `port`, private binding, and other settings. Do not append a second top-level `net` key:

```yaml
net:
  tls:
    mode: requireTLS
    certificateKeyFile: /etc/ssl/mongodb/server.pem
    CAFile: /etc/ssl/mongodb/ca.crt
    # SCRAM-only clients work; see section 3 before requiring certificates.
    allowConnectionsWithoutCertificates: true
```

With this CA configuration, clients must present certificates unless `allowConnectionsWithoutCertificates` is `true`. Any certificate presented is still validated. This allows SCRAM-only clients while encrypting their connections. See [TLS certificate validation](https://www.mongodb.com/docs/manual/tutorial/configure-ssl/).

On macOS, run 9.0.7, 8.3.16, 8.0.37, 7.0.48 or later: the [MongoDB alerts](https://www.mongodb.com/resources/products/alerts) list a certificate validation bypass over IPv6 in MongoDB's macOS TLS client before those releases (CVE-2026-120808, score 9.1): someone on the network path can intercept an outbound connection to an IPv6 address.

`allowTLS` and `preferTLS` accept both plaintext and TLS connections. Use mixed modes only during a controlled transition; finish with `requireTLS`. See [TLS modes](https://www.mongodb.com/docs/manual/reference/configuration-options/#net.tls.mode).

Restart the package-managed service after changing its configuration, confirm that startup succeeded, and reconnect over TLS before testing or creating application credentials. Widen binding only deliberately, to required private interfaces, with firewall rules limiting access. Configuration-file changes must be applied to the service actually running MongoDB; see [configuration-file startup](https://www.mongodb.com/docs/manual/reference/configuration-options/).

### Authenticate replica-set and sharded-cluster members

Tier 1 for distributed deployments. Community and Enterprise. Skip this subsection for a standalone server.

Application authentication alone does not establish which processes may act as cluster members. Configure internal authentication on every replica-set member and every participating `mongod` and `mongos`, including config servers and routers. Membership credentials do not replace TLS.

MongoDB recommends x.509 membership authentication for production. Merge these settings into the existing `security` and `net.tls` mappings:

```yaml
security:
  clusterAuthMode: x509
  transitionToAuth: false
net:
  tls:
    clusterFile: /etc/ssl/mongodb/member.pem
```

Retain `requireTLS`, `certificateKeyFile`, and `CAFile`. `clusterFile` contains this member's certificate and private key for outgoing internal authentication. Keep its key readable only by the service account.

Under the default membership rules, member certificates need matching `O`, `OU`, and `DC` attributes, with at least one populated, a common issuing CA, and SANs matching the hostnames peers use. If EKU is present, the server certificate needs `serverAuth` and the separate membership certificate needs `clientAuth`. If one certificate serves both purposes, its EKU must include both. Application certificates must use a different membership attribute combination. See [internal authentication](https://www.mongodb.com/docs/manual/core/security-internal-authentication/) and [x.509 membership configuration](https://www.mongodb.com/docs/manual/tutorial/configure-x509-member-authentication/).

Where keyfile authentication is used, generate the shared key once. Run this as root with an unused destination:

```bash
(
  set -eC
  umask 077
  openssl rand -base64 756 > /etc/mongodb-keyfile
  chown REPLACE_WITH_MONGOD_OS_USER:REPLACE_WITH_MONGOD_OS_GROUP /etc/mongodb-keyfile
  chmod 400 /etc/mongodb-keyfile
)
```

Distribute that same file securely to every member and router, setting ownership for each service account. Do not generate independent keys on different members.

Use this configuration instead of the x.509 membership fragment, merging it into the existing `security` mapping:

```yaml
security:
  keyFile: /etc/mongodb-keyfile
  clusterAuthMode: keyFile
  transitionToAuth: false
```

Retain TLS. Unix keyfiles must have no group or world permissions and must be readable by the service account. Keyfiles can contain multiple keys for rotation, but all members must share a common key. See [keyfile requirements and setup](https://www.mongodb.com/docs/manual/tutorial/enforce-keyfile-access-control-in-existing-replica-set/).

These are final configurations, not rolling migration procedures. Follow the vendor's transition procedure for an existing cluster. `transitionToAuth: true` permits unauthenticated operations and does not enforce user access controls. Keep it `false` in the final state. See [transitionToAuth](https://www.mongodb.com/docs/manual/reference/configuration-options/#security.transitionToAuth).

Keep `security.authorization: enabled` on `mongod`. That particular setting is not available on `mongos`; internal authentication enables client access control there. See the [mongod](https://www.mongodb.com/docs/manual/reference/program/mongod/) and [mongos](https://www.mongodb.com/docs/manual/reference/program/mongos/) references.

### Restrict member authentication sources

Tier 1 where remote connections are required. Community and Enterprise.

For this example's three-member cluster, merge the following into `security` on the participating processes:

```yaml
security:
  clusterIpSourceAllowlist:
    - 10.20.0.11/32
    - 10.20.0.12/32
    - 10.20.0.13/32
```

Substitute actual source addresses and include every required member and router, including addresses seen after NAT. The setting was introduced in MongoDB 5.0 and has no effect without authentication. It restricts internal authentication, not application accounts or TCP reachability. See [clusterIpSourceAllowlist](https://www.mongodb.com/docs/manual/reference/configuration-options/#security.clusterIpSourceAllowlist).

## 3. Client side

Connect as the application identity, using the database in which that user was created:

```bash
mongosh --host db.example.com --port 27017 --tls \
  --tlsCAFile /path/ca.crt \
  --username REPLACE_WITH_APP_USER \
  --authenticationDatabase REPLACE_WITH_APP_DB \
  --authenticationMechanism SCRAM-SHA-256 --password
```

Run `mongosh` 2.14.0 or later: earlier releases trust certificates from recoverable intermediate CAs ([CVE-2026-115930](https://www.cve.org/CVERecord?id=CVE-2026-115930), score 7.6). That release bundles Node.js 24.22.1 or later. If you installed it through npm, also update the Node.js on that host; the record does not say which releases of other Node.js lines are safe. The final `--password` prompts without putting the password in argv. See [mongosh authentication options](https://www.mongodb.com/docs/mongodb-shell/reference/options/).

Enable TLS in your driver and configure its CA trust. Many drivers accept `tls=true` and `tlsCAFile` in the connection string, but `tlsCAFile` is not supported by every driver; some require their own TLS/CA option. Keep certificate and hostname validation enabled. Do not ship `tlsAllowInvalidCertificates`; install the CA instead, per [self-signed.md](self-signed.md). See [connection-string TLS options](https://www.mongodb.com/docs/manual/reference/connection-string-options/).

### Alternative: authenticate the application with x.509

Tier 1 for deployments adopting certificate authentication; otherwise Tier 2. Community and Enterprise.

Requiring a trusted certificate without defining its database identity and privileges can leave authentication incomplete or accidentally confer cluster-member privileges.

TLS certificate validation and MongoDB x.509 authentication are separate steps. Register the certificate subject in `$external`, then authenticate with `MONGODB-X509`.

Obtain the RFC2253 subject:

```bash
openssl x509 -in /path/client.pem -inform PEM -subject -nameopt RFC2253
```

Copy only the subject value, excluding the `subject=` prefix and the certificate output. Run this as the user administrator over TLS:

```javascript
db.getSiblingDB("$external").createUser({
  user: "REPLACE_WITH_EXACT_RFC2253_SUBJECT",
  roles: [{
    role: "REPLACE_WITH_APP_ROLE",
    db: "REPLACE_WITH_APP_DB"
  }]
});
```

Connect using that certificate and its private key:

```bash
mongosh --host db.example.com --port 27017 --tls \
  --tlsCAFile /path/ca.crt \
  --tlsCertificateKeyFile /path/client.pem \
  --authenticationDatabase "\$external" \
  --authenticationMechanism MONGODB-X509
```

The escaped dollar sign passes the literal database name `$external`. Without an explicit username, `mongosh` uses the certificate subject. See the [client x.509 procedure](https://www.mongodb.com/docs/manual/tutorial/configure-x509-client-authentication/).

Client certificates must be current, meet the documented CA requirements, and contain `digitalSignature` key usage and `clientAuth` EKU. Keep their subjects and membership attributes separate from both server and member certificates. Matching the cluster's membership identity can confer internal privileges. See [client certificate requirements and membership separation](https://www.mongodb.com/docs/manual/core/security-x.509/).

The server's own membership check could fail open before 9.0.7, 8.3.16, 8.0.37 and 7.0.48, so that a holder of a cluster-member certificate could gain internal privileges in a non-default X.509 cluster authentication setup (CVE-2026-120807, score 7.5). The record does not name the setting. The fixed check runs when `net.tls.clusterAuthX509.extensionValue` is set, which this guide's configuration does not set, and `enforceUserClusterSeparation` is on, which is on unless you turn it off (read in the fix, not run). See the [MongoDB alerts](https://www.mongodb.com/resources/products/alerts).

For remote application access, also apply section 1's source restrictions to this `$external` user: use `$external` as the database and the exact RFC2253 subject as the username in `updateUser()`. Restrictions on the SCRAM identity do not transfer automatically to this separate identity.

If your certificates embed MongoDB roles, run 9.0.9, 8.3.18, 8.0.40, 7.0.50 or later. Before those releases, roles embedded in a certificate bypass inherited authentication restrictions (CVE-2026-141618, score 8.6): the holder of a client certificate from a trusted CA that names such a role can use it from addresses the restriction excludes. See the [MongoDB alerts](https://www.mongodb.com/resources/products/alerts).

Once all connecting tools have suitable certificates, merge this change into the existing `net.tls` mapping and restart the service:

```yaml
net:
  tls:
    allowConnectionsWithoutCertificates: false
```

Keep authorization enabled. This switch requires a certificate during TLS establishment; it does not select `MONGODB-X509` or assign database roles. SCRAM clients must also present a valid client certificate after this change.

At the time of writing, the MongoDB 9.0 TLS page requires `allowConnectionsWithoutCertificates: true` for `mongot`; the 8.0 page does not mention `mongot`. Check that topology before enforcing the certificate requirement. See the TLS page for [9.0](https://www.mongodb.com/docs/v9.0/tutorial/configure-ssl/) and [8.0](https://www.mongodb.com/docs/v8.0/tutorial/configure-ssl/).

Keep certificate issuance and human MFA guidance in [free-certificates.md](free-certificates.md), [self-signed.md](self-signed.md), and [mfa.md](mfa.md).

## 4. Verify

REASONED: service-comparison provenance, per the guide's cited MongoDB security checklist and Community authentication support; a live MongoDB stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. Local syntax and stub checks do not establish the exposed and fixed service outcomes described in the subsections. All existing tool-availability and earlier local-test statements in this Verify section are the original author's historical account: This guide's service behavior is **REASONED, not demonstrated**. The authoring environment has no `mongod`, `mongosh`, Docker, or Podman, and no available authorized deployment for exposed-versus-fixed tests. The expected outcomes are REASONED from the cited MongoDB documentation.

Local checks did run: Bash parsing, ShellCheck, JavaScript syntax parsing, duplicate-key YAML parsing, and merges for both membership alternatives. Shell-only argument tracing checked probe dispatch; it did not simulate or verify MongoDB behavior. Placeholder tests rejected unchanged tokens, embedded `REPLACE_WITH_` values, angle brackets, empty values, example hosts, shortened assignments, an omitted assignment with ordinary inherited arguments, and a wrong argument count under a modified `IFS`. The JavaScript probe guards also rejected unchanged placeholders before database access.

REASONED: the records in this section name and link the MongoDB 8.0 pages they were reasoned from, and they stay as recorded. In December 2026 the statements that rest on those pages were compared with the 9.0 pages, and they still hold there. No check in this section was run against MongoDB 9.0.9 or 8.0.40.

### Listener exposure (REASONED: listener inventory and interpretation; a live MongoDB stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. Locally, Bash parsing and ShellCheck 0.11.0 exited 0 without diagnostics; a stubbed ss returned fixture listeners. Those runs and the attempt recorded below covered an earlier form of the block, a bare ss -tlnp whose exit status was its own, and the project's gate suite's bash -n and ShellCheck 0.11.0 checks covered a later form, which exited 3 when ss failed and 0 otherwise. The current form, which exits 2 when ss is not installed, 3 when ss fails and 0 otherwise, is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes and by local stub runs with ss passing, failing and missing, which exited 0, 3 and 2. Expected comparison: unintended wildcard or public binds are exposed; selected private or loopback binds are the fixed expectation. These deployment outcomes remain unobserved in this run, per the guide's cited MongoDB security checklist and Community authentication support.)

**REASONED:** no MongoDB service is available. The local command was attempted, but the sandbox refused its netlink socket with `Operation not permitted`; that output establishes nothing about listeners.

Run on every database and router host:

```bash
# Listener inventory; no MongoDB service or permitted netlink socket. Expected binds and network-hardening source follow.
(                                       # a subshell, so the exits below end only the subshell
  command -v ss >/dev/null || { echo "ss is not installed here; not listing sockets"; exit 2; }
  if ss -tlnp; then
    echo "unclassified observation: read every listener above; an unintended wildcard or public bind is the exposed state"; exit 0
  else
    echo "ss -tlnp exit $?: the listener inventory failed; inconclusive"; exit 3
  fi
)
```

Read every relevant listener. The exposed state includes an unintended wildcard or public listener. The fixed state listens only on loopback or deliberately selected private addresses. Check the actual configured ports, including any non-default ports, and inspect firewall rules separately. A private listener alone does not prove remote firewall behavior. See [network hardening](https://www.mongodb.com/docs/manual/administration/security-checklist/).

### Guarded connection probes (REASONED: all five connection modes, options, substitution and paste guards; a live MongoDB stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. Locally, Bash parsing and ShellCheck 0.11.0 exited 0 without diagnostics; stub runs printed STUB_MONGOSH with the expected arguments for all five modes, while invalid values, omitted or shortened assignments and an unknown mode exited 1 with guard messages. These runs covered an earlier form of the block, whose guard refusals exited with status 1. In the current form, guard refusals exit with status 2, and the modes exit 1 for a completed plaintext ping, 3 for a failed control or session and otherwise 0. The project's gate suite's bash -n and ShellCheck 0.11.0 checks pass on the current form. The stub runs of all five modes were not repeated. The current form adds a `command -v mongosh` guard after the input checks, which refuses with status 2 and no mongosh call when mongosh is not installed. In December 2026, after their refusal messages stopped claiming a TLS control that had failed, the plaintext and missing-certificate modes were run with stub mongosh (no network). These runs exited 1 only when the plaintext mode's ping completed, 3 when the TLS control failed and that ping, in the mode that has one, did not complete, 2 with mongosh absent (the first recorded run of that guard's refusal), and 0 in the remaining runs; no other mode was rerun. Expected comparison: plaintext acceptance, anonymous access and missing-certificate acceptance must change as the corresponding controls are enabled; authenticated TLS remains the positive control. These deployment outcomes remain unobserved in this run, per the guide's cited mongosh connection, TLS, authentication, and password-prompt options; Bash redirection and noclobber behavior.)

Use the whole Bash block below. Substitute inside the single quotes on its `set --` lines. Supply all six values even when a mode does not use every value. Use the real hostname covered by the server certificate and a valid application client PEM, never a cluster-member PEM.

The modes are `plaintext`, `tls`, `scram`, `x509`, and `missing-certificate`. `tls` presents a client certificate but omits MongoDB authentication. `--norc` prevents a local startup script from authenticating the shell unexpectedly.

The guard assumes normal Bash builtins. A literal apostrophe requires proper shell escaping rather than direct substitution inside the quotes. Paste the whole block: a fragment starting after its guards cannot be protected, and inherited arguments containing the exact marker and count are indistinguishable from the intended assignment.

**REASONED for every connection mode:** no `mongod`, `mongosh`, Docker, or Podman is available. Expected exposed and fixed outcomes follow each probe below. The options are documented in the [mongosh reference](https://www.mongodb.com/docs/mongodb-shell/reference/options/). In November 2026, stub-client runs of the block below under LC_ALL unset and C.UTF-8 refused a non-ASCII host with exit 2 and the punycode message before any probe, and gave the same output as before for ASCII and xn-- values and the placeholders.

```bash
# Connection modes; no mongod, mongosh, Docker, Podman or authorized deployment. Expected outcomes and MongoDB sources follow.
(
  set -- PASTE_WHOLE_BLOCK 'scram' 'REPLACE_WITH_DB_HOST' \
    'REPLACE_WITH_CA_FILE' 'REPLACE_WITH_CLIENT_PEM' \
    'REPLACE_WITH_APP_USER' 'REPLACE_WITH_APP_DB'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || {
    echo "paste the whole block, including set --; not probing"; exit 2;
  }
  shift
  [ "$#" -eq 6 ] || {
    echo "the set -- line needs exactly 6 values; not probing"; exit 2;
  }
  case "$(LC_ALL=C; case "$2" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  check_values() {
    while [ "$#" -gt 0 ]; do
      # guard-conventions: allow C5-NON-ASCII-TARGET not a host: this loop checks all six values in turn; the one host, value 2, passes the non-ASCII guard above
      case "$1" in
        ""|*REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|*example.net*|*example.org*|*203.0.113.*)
          echo "substitute all placeholders inside the quotes; not probing"; return 1 ;;
      esac
      shift
    done
  }
  check_values "$@" || exit 2
  command -v mongosh >/dev/null || { echo "mongosh is not installed here; not probing"; exit 2; }
  set -- "$@" 0                         # the 7th value is the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 0

  case "$1" in
    plaintext|missing-certificate)      # positive control first: a TLS ping that presents the client certificate
      if mongosh --norc --host "$2" --port 27017 --tls \
        --tlsCAFile "$3" --tlsCertificateKeyFile "$4" \
        --eval 'db.runCommand({ping: 1})'; then
        echo "positive control: the TLS ping presenting the client certificate completed"
      else
        echo "mongosh exit $?: the TLS ping presenting the client certificate, this mode's positive control, did not complete; inconclusive"
        set -- "$1" "$2" "$3" "$4" "$5" "$6" 3
      fi ;;
  esac
  case "$1" in
    plaintext)
      if mongosh --norc --host "$2" --port 27017 \
        --eval 'db.runCommand({ping: 1})'; then
        echo "FINDING: the plaintext ping completed, so this endpoint accepts connections without TLS"
        set -- "$1" "$2" "$3" "$4" "$5" "$6" 1
      else
        echo "mongosh exit $?: the plaintext ping did not complete"
        case "$7" in                    # 0 here means the TLS control above completed
          0) echo "unclassified observation: the TLS control above completed, so a TLS rejection in the error above is the requireTLS result; this block does not read the error, so judge it yourself; that control is an unauthenticated ping, so the guide's authenticated scram control still applies" ;;
          *) echo "the TLS control above did not complete either, so this run cannot tell a TLS rejection from an unreachable or failing endpoint; inconclusive" ;;
        esac
      fi ;;
    tls)
      if mongosh --norc --host "$2" --port 27017 --tls \
        --tlsCAFile "$3" --tlsCertificateKeyFile "$4"; then
        echo "the tls session ended; what it showed is not classified, so judge it yourself"
      else
        echo "mongosh exit $?: the tls session did not connect or ended with an error; inconclusive"
        set -- "$1" "$2" "$3" "$4" "$5" "$6" 3
      fi ;;
    scram)
      if mongosh --norc --host "$2" --port 27017 --tls \
        --tlsCAFile "$3" --tlsCertificateKeyFile "$4" \
        --username "$5" --authenticationDatabase "$6" \
        --authenticationMechanism SCRAM-SHA-256 --password; then
        echo "the scram session ended; what it showed is not classified, so judge it yourself"
      else
        echo "mongosh exit $?: the scram session did not connect or ended with an error; inconclusive (an authentication failure is the expected result only from an excluded source or listener)"
        set -- "$1" "$2" "$3" "$4" "$5" "$6" 3
      fi ;;
    x509)
      if mongosh --norc --host "$2" --port 27017 --tls \
        --tlsCAFile "$3" --tlsCertificateKeyFile "$4" \
        --authenticationDatabase "\$external" \
        --authenticationMechanism MONGODB-X509; then
        echo "the x509 session ended; what it showed is not classified, so judge it yourself"
      else
        echo "mongosh exit $?: the x509 session did not connect or ended with an error; inconclusive (an authentication failure is the expected result only for an unregistered subject)"
        set -- "$1" "$2" "$3" "$4" "$5" "$6" 3
      fi ;;
    missing-certificate)
      if mongosh --norc --host "$2" --port 27017 --tls \
        --tlsCAFile "$3" --eval 'db.runCommand({ping: 1})'; then
        echo "the TLS ping without a client certificate completed: expected with allowConnectionsWithoutCertificates true and the exposed state once it is false, so judge it against your setting"
      else
        echo "mongosh exit $?: the TLS ping without a client certificate did not complete"
        case "$7" in                    # 0 here means the TLS control above completed
          0) echo "unclassified observation: the TLS control above completed, so a certificate rejection in the error above is the result the setting false requires; this block does not read the error, so judge it yourself" ;;
          *) echo "the TLS control above did not complete either, so this run cannot tell a certificate rejection from an unreachable or failing endpoint; inconclusive" ;;
        esac
      fi ;;
    *) echo "unknown mode; not probing"; exit 2 ;;
  esac
  echo "block exit $7; any session's contents, any error text and, for missing-certificate, whether a completed ping matches your setting are left for you to judge"
  exit "$7"
)
```

### Plaintext versus TLS (REASONED: plaintext and authenticated TLS comparison; a live MongoDB stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. Locally, Bash parsing and ShellCheck 0.11.0 exited 0 without diagnostics; plaintext and scram dispatch printed STUB_MONGOSH with their respective arguments. Those runs of the connection block covered an earlier form, whose guard refusals exited with status 1 and whose plaintext mode had no in-run TLS control, and the scram dispatch was not repeated. In the current form, guard refusals exit with status 2, and the plaintext mode exits 1 when its ping completes and 0 when it is refused after the TLS control completed. The project's gate suite's bash -n and ShellCheck 0.11.0 checks pass on the current form, which adds a `mongosh` guard. In December 2026, stub mongosh runs (no network) of the current plaintext mode exited 1 whenever the plaintext ping completed, 3 when the TLS control failed and the plaintext ping did not complete, whose message no longer claims a control that failed, and 0 for a failed plaintext ping after a completed control. Expected comparison: plaintext ping succeeds when allowed and fails under requireTLS while authenticated TLS succeeds. These deployment outcomes remain unobserved in this run, per the guide's cited Configuration-file startup and network, TLS, and security options; Connectivity probe using ping.)

**REASONED:** no `mongod`, `mongosh`, Docker, or Podman is available.

Run `scram` mode from a permitted application source as the TLS positive control, then repeat the whole block with mode `plaintext` against the same endpoint.

With plaintext accepted, the plaintext `ping` succeeds. With `requireTLS`, it must not complete over plaintext while the TLS control succeeds. A refusal or timeout alone is inconclusive; inspect the failure and server evidence to distinguish TLS rejection from an unreachable host. `ping` tests connectivity, not authorization. See [TLS modes](https://www.mongodb.com/docs/manual/reference/configuration-options/#net.tls.mode) and [ping](https://www.mongodb.com/docs/manual/reference/command/ping/).

### Unauthenticated collection access (REASONED: anonymous collection access, session identity and misleading results; a live MongoDB stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. Locally, Node.js syntax parsing exited 0 without diagnostics; the unchanged JavaScript placeholders threw Substitute database and collection; not probing before database access. Expected comparison: an anonymous read succeeds without authorization and fails with Unauthorized code 13 when authorization is enabled; an authenticated read is the positive control. These deployment outcomes remain unobserved in this run, per the guide's cited Authenticated identities reported by connectionStatus; Collection read command; Privilege actions for collection operations; MongoDB authorization and authentication error codes; listDatabases privilege-dependent behavior.)

**REASONED:** no `mongod`, `mongosh`, Docker, or Podman is available.

Open a fresh session using `tls` mode, then substitute and run:

Unauthenticated collection access; no MongoDB deployment. Expected authorization outcomes and MongoDB sources follow.

```javascript
(() => {
  const appDB = "REPLACE_WITH_APP_DB";
  const collection = "REPLACE_WITH_COLLECTION";
  if ([appDB, collection].some(v => !v || /REPLACE_WITH_|[<>]/.test(v))) {
    throw new Error("Substitute database and collection; not probing");
  }
  const status = db.runCommand({connectionStatus: 1});
  if (status.ok !== 1 || status.authInfo.authenticatedUsers.length !== 0) {
    throw new Error("Use a fresh TLS session without MongoDB authentication");
  }
  printjson(db.getSiblingDB(appDB).runCommand({
    find: collection, filter: {}, limit: 1, singleBatch: true
  }));
})();
```

Use an existing application collection. With authorization disabled, the read succeeds. With authorization enabled, it must fail with `Unauthorized`, code `13`. Pair this with the authenticated collection read below.

Once certificates are mandatory, this probe must still present a valid application client certificate while omitting MongoDB authentication. Otherwise it only tests the TLS certificate requirement. `connectionStatus` confirms that the session has no authenticated MongoDB identity. See [connectionStatus](https://www.mongodb.com/docs/manual/reference/command/connectionstatus/), [find privileges](https://www.mongodb.com/docs/manual/reference/privilege-actions/), and [error codes](https://www.mongodb.com/docs/manual/reference/error-codes/).

Do not substitute `listDatabases` as proof of collection access. Its results depend on privileges and `authorizedDatabases`. A timeout, closed shell, empty output, or unrelated error is not an authorization denial. See [listDatabases behavior](https://www.mongodb.com/docs/manual/reference/command/listdatabases/).

### Application role: allow its collection, deny unrelated access and deletion (REASONED: collection-role allows, denials, result checks and cleanup; a live MongoDB stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. Locally, Node.js syntax parsing exited 0 without diagnostics; unchanged placeholders threw Substitute all probe values; not probing before database access. Expected comparison: the fixed role permits own-collection insert, update and read while denying unrelated reads and inserts and own-collection deletion with code 13; database-wide readWrite defeats those denial checks. These deployment outcomes remain unobserved in this run, per the guide's cited Collection read command; Collection insert command and write results; Collection update command and write results; Collection delete command; Privilege actions for collection operations; Built-in role capabilities for database, collection, and index operations; MongoDB authorization and authentication error codes.)

**REASONED:** no `mongod`, `mongosh`, Docker, or Podman is available.

Use a disposable test deployment with two existing ordinary collections and the application's actual role configuration. The probe document must satisfy the collection's validation rules. Choose a fresh probe ID for each run. Use `scram` mode as the application identity, then run:

Collection-role allows and denials; no disposable MongoDB deployment. Expected results and command sources follow.

```javascript
(() => {
  const appDB = "REPLACE_WITH_APP_DB";
  const own = "REPLACE_WITH_COLLECTION";
  const other = "REPLACE_WITH_OTHER_COLLECTION";
  const probeId = "REPLACE_WITH_UNIQUE_PROBE_ID";
  if ([appDB, own, other, probeId].some(v => !v || /REPLACE_WITH_|[<>]/.test(v))) {
    throw new Error("Substitute all probe values; not probing");
  }
  if (own === other) throw new Error("Use two different collections");
  const target = db.getSiblingDB(appDB);
  function allow(command) {
    const result = target.runCommand(command);
    if (result.ok !== 1 || result.writeErrors?.length || result.writeConcernError) {
      printjson(result);
      throw new Error("Expected successful operation");
    }
    return result;
  }
  function deny(command) {
    let result;
    try {
      result = target.runCommand(command);
    } catch (error) {
      if (error.code === 13) {
        print("DENY: Unauthorized (13)");
        return;
      }
      throw error;
    }
    if (result.ok !== 0 || result.code !== 13) {
      printjson(result);
      throw new Error("Expected Unauthorized (13)");
    }
    print("DENY: Unauthorized (13)");
  }

  const inserted = allow({
    insert: own, documents: [{_id: probeId, secureconfigProbe: 1}]
  });
  if (inserted.n !== 1) throw new Error("Expected one inserted document");
  const updated = allow({
    update: own,
    updates: [{
      q: {_id: probeId},
      u: {$set: {secureconfigProbe: 2}},
      multi: false,
      upsert: false
    }]
  });
  if (updated.n !== 1) throw new Error("Expected one matched document");
  const read = allow({
    find: own, filter: {_id: probeId}, limit: 1, singleBatch: true
  });
  if (read.cursor.firstBatch.length !== 1 ||
      read.cursor.firstBatch[0].secureconfigProbe !== 2) {
    throw new Error("Expected to read the updated probe document");
  }
  print("ALLOW: insert, update, find on own collection");

  deny({find: other, filter: {}, limit: 1, singleBatch: true});
  deny({insert: other, documents: [{_id: probeId, secureconfigProbe: 1}]});
  deny({delete: own, deletes: [{q: {_id: probeId}, limit: 1}]});
})();
```

The fixed role must allow insertion, update, and reading of the probe document, then deny the other collection's read and insert and deny deletion from its own collection.

In the exposed comparison, database-wide `readWrite` allows those operations and the denial checks must fail. The script stops at its first unexpected result; demonstrate each denial separately against that exposed state. Have the deployment identity clean up probe documents afterward, including any written to the other collection during an exposed-state test.

The command shapes and results are documented under [find](https://www.mongodb.com/docs/manual/reference/command/find/), [insert](https://www.mongodb.com/docs/manual/reference/command/insert/), [update](https://www.mongodb.com/docs/manual/reference/command/update/), and [delete](https://www.mongodb.com/docs/manual/reference/command/delete/). The required actions are documented under [privilege actions](https://www.mongodb.com/docs/manual/reference/privilege-actions/).

### Authentication-source restrictions (REASONED: clientSource, serverAddress, identity inspection and positive controls; a live MongoDB stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. Locally, Node.js syntax parsing exited 0 without diagnostics; scram and tls dispatch printed STUB_MONGOSH with the respective arguments; a JavaScript stub printed STUB_DB runCommand with connectionStatus. Those runs of the connection block covered an earlier form, whose guard refusals exited with status 1; none was re-run on the current form, whose guard refusals exit with status 2. Expected comparison: authentication succeeds on both paths before restriction and only on the permitted source or listener afterward, with TLS reachability held constant. These deployment outcomes remain unobserved in this run, per the guide's cited Update users and apply authentication restrictions; Authenticated identities reported by connectionStatus.)

**REASONED:** no `mongod`, `mongosh`, Docker, or Podman, or separate permitted and excluded source hosts, is available.

Run the guarded `scram` connection with the same valid credentials from a permitted source and an excluded source. First establish TLS reachability from each using `tls` mode and the valid client certificate.

Without the user restriction, authentication from both sources succeeds. With the restriction applied, the permitted source authenticates and can read its collection; the excluded source must receive a MongoDB authentication failure. A TLS error or timeout does not demonstrate the restriction.

In the permitted session, inspect:

User source and listener restrictions; no MongoDB deployment or permitted/excluded hosts. Expected results and sources follow.

```javascript
db.runCommand({connectionStatus: 1});
```

Confirm the expected application user and authentication database, then run the collection checks. Test `serverAddress` on its own: hold the permitted source, valid credentials, and client certificate constant, and connect through both an allowed listener address and a reachable listener address you will exclude. Before `serverAddress` is applied, authentication must succeed through both, which proves the excluded listener is reachable. After applying `serverAddress`, authentication must fail through the excluded listener and continue to succeed through the allowed one; MongoDB matches `serverAddress` against the address that accepted the connection. Repeating the probes through permitted listeners only would pass with `serverAddress` omitted, so it does not demonstrate the restriction, and a TLS error or timeout against the excluded listener does not either. See [source and listener address matching](https://www.mongodb.com/docs/manual/reference/method/db.updateuser/#authentication-restrictions) and [authenticated identity reporting](https://www.mongodb.com/docs/manual/reference/command/connectionstatus/).

### x.509 identity and certificate requirement (REASONED: registered, unregistered and missing client certificates, identity and role controls; a live MongoDB stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. Locally, x509 and missing-certificate stub dispatch printed STUB_MONGOSH with the respective arguments; x509 passed the literal $external database; a generated local certificate returned subject=CN=probe.internal from openssl x509 -subject -nameopt RFC2253. Those runs of the connection block covered an earlier form, whose guard refusals exited with status 1; none was re-run on the current form, whose guard refusals exit with status 2. Expected comparison: a trusted subject fails authentication before registration and succeeds afterward; missing certificates pass TLS only before mandatory-certificate enforcement. These deployment outcomes remain unobserved in this run, per the guide's cited Register and authenticate x.509 client identities; Configure TLS and client-certificate validation; mongosh connection, TLS, authentication, and password-prompt options.)

**REASONED:** no `mongod`, `mongosh`, Docker, or Podman, or deployment-issued client certificates, is available.

Use the guarded connection block for these cases:

- `x509` with a valid registered client certificate: authentication must succeed. Run `connectionStatus` and confirm the exact subject in `$external`, then repeat the collection-role checks.
- `x509` with a valid, trusted application certificate whose subject is not registered: TLS must be acceptable, but MongoDB authentication must fail. Use a different subject with no cluster-membership attributes. Pair it with the registered-certificate success; an expired or untrusted certificate only tests TLS validation.
- `missing-certificate`: with `allowConnectionsWithoutCertificates: true`, the TLS `ping` can succeed without MongoDB authentication. With the setting `false`, the server must reject the certificate-less TLS connection while the registered-certificate control succeeds.

For the identity demonstration, the same trusted certificate fails x.509 authentication before its subject is registered and succeeds afterward with only the assigned role. Missing-certificate rejection after enforcement demonstrates the TLS requirement separately. Repeat the unauthenticated collection probe with a valid certificate to demonstrate authorization as well.

See [x.509 user registration](https://www.mongodb.com/docs/manual/tutorial/configure-x509-client-authentication/) and [certificate validation behavior](https://www.mongodb.com/docs/manual/tutorial/configure-ssl/).

### Distributed membership (REASONED: member credentials, source restrictions, status and sharded paths; a live MongoDB stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. Locally, Node.js syntax parsing exited 0 without diagnostics; a JavaScript stub printed STUB_DB adminCommand with replSetGetStatus. Expected comparison: valid members remain healthy while invalid credentials or excluded sources are rejected after enforcement; unrestricted fixtures provide the exposed comparisons. These deployment outcomes remain unobserved in this run, per the guide's cited Internal membership authentication and certificate requirements; Configuration-file startup and network, TLS, and security options; Replica-set status and required privilege.)

**REASONED:** no `mongod`, `mongosh`, Docker, or Podman, or multi-host cluster, is available.

In an isolated replica-set test, compare a configured member with valid membership credentials against that member using wrong credentials, and compare permitted versus excluded member source addresses. Keep the application-facing TLS configuration constant.

From a separate operator session with the `replSetGetStatus` privilege, inspect:

Cluster membership; no multi-host MongoDB deployment. Expected results and membership sources follow.

```javascript
db.adminCommand({replSetGetStatus: 1});
```

The fixed configuration must permit valid members and reject invalid membership authentication or excluded sources. Correlate member health with explicit authentication failures in the participating processes' diagnostic output; an unhealthy member alone could reflect a network failure. Compare with an isolated exposed deployment lacking membership authentication and, separately, one lacking the source restriction. Include router-to-shard and config-server paths when demonstrating a sharded deployment.

See [internal membership authentication](https://www.mongodb.com/docs/manual/core/security-internal-authentication/), [member source restrictions](https://www.mongodb.com/docs/manual/reference/configuration-options/#security.clusterIpSourceAllowlist), and [replica-set status](https://www.mongodb.com/docs/manual/reference/command/replsetgetstatus/).

### Verify Enterprise auditing (REASONED: audit destination, event coverage, filters and successful authorization; a live MongoDB stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. Locally, Node.js syntax parsing exited 0 without diagnostics; a JavaScript stub printed STUB_DB adminCommand with getParameter and auditAuthorizationSuccess. Expected comparison: no destination produces no records; configured auditing records permitted event types, and successful authCheck records require auditAuthorizationSuccess true. These deployment outcomes remain unobserved in this run, per the guide's cited MongoDB 8.0 Enterprise auditing; MongoDB 8.0 audit event definitions (authCheck and authenticate results); MongoDB 8.0 server parameters (auditAuthorizationSuccess, redactClientLogData); MongoDB 8.0 audit filters.)

**REASONED:** no MongoDB Enterprise deployment or readable audit destination is available.

In an isolated Enterprise fixture with the auditing configuration from section 5, perform a successful authentication, a failed authentication, a collection creation, a permitted collection read, and a read attempted by an authenticated user that lacks find permission on the collection, then inspect the audit destination. Confirm the successful-authorization-check setting first:

Enterprise audit coverage; no Enterprise deployment or readable audit destination. Expected events and MongoDB 8.0 sources follow.

```javascript
db.adminCommand({getParameter: 1, auditAuthorizationSuccess: 1});
```

With no destination configured, no audit records are produced. With the destination configured, a failed authentication is recorded as an `authenticate` event, a schema change such as the collection creation is recorded by default, and the unauthorized read is recorded as a failed `authCheck` (result 13) regardless of the setting. The permitted read's successful `authCheck` appears in the configured destination only once `auditAuthorizationSuccess` is `true`, at a performance cost, and an authentication-only filter records nothing else. The presence of an audit file alone proves neither event coverage nor successful-operation auditing; correlate each record with the test identity, operation, and time. See [auditing](https://www.mongodb.com/docs/v8.0/core/auditing/), [the auditAuthorizationSuccess parameter](https://www.mongodb.com/docs/v8.0/reference/parameters/), and the [audit event definitions](https://www.mongodb.com/docs/v8.0/reference/audit-message/mongo/).

### Verify diagnostic-log redaction (REASONED: diagnostic-log canary, verbosity and redaction; a live MongoDB stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. Locally, Node.js syntax parsing exited 0 without diagnostics; JavaScript stubs printed STUB_DB setLogLevel and STUB_INSERT with the canary document. Expected comparison: matching log entries contain the canary before redaction and ### values afterward, retaining metadata. These deployment outcomes remain unobserved in this run, per the guide's cited MongoDB 8.0 server parameters (auditAuthorizationSuccess, redactClientLogData); MongoDB 8.0 log-redaction example.)

**REASONED:** no MongoDB Enterprise binaries, running test server, or process-log access is available.

Set the log verbosity to 1 in both fixtures so the operation is logged regardless of latency, insert a harmless canary, read the corresponding entry in the process log, then restore the previous verbosity:

Diagnostic-log redaction; no Enterprise test server or process-log access. Expected canary results and MongoDB 8.0 sources follow.

```javascript
db.setLogLevel(1);
db.clients.insertOne({name: "Probe", note: "SECURECONFIG_REDACTION_CANARY"});
```

Without redaction, the canary value appears in the matching log entry. With `security.redactClientLogData` enabled, the entry still exists but its attached values are shown as `###`, while metadata such as error and operation codes and line numbers remains visible. A missing log entry is inconclusive on its own. See [the redactClientLogData parameter](https://www.mongodb.com/docs/v8.0/reference/parameters/) and the [log-redaction example](https://www.mongodb.com/docs/v8.0/administration/monitoring/).

### Verify storage encryption (REASONED: encrypted and unencrypted storage, key initialization and KMIP failure; a live MongoDB stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. Locally, Bash parsing and ShellCheck 0.11.0 exited 0 without diagnostics; fixture grep printed Encryption key manager initialized and returned 1 without output for an unrelated line. Those runs covered an earlier form of the block, a bare grep whose exit status was grep's own; on the current form, which exits 0 when grep matches and 3 when it matches nothing or fails, only the project's gate suite's bash -n and ShellCheck 0.11.0 checks run, and the fixture grep was not repeated. Expected comparison: encrypted files require the correct keys; missing keys or mismatched KMIP identity prevent startup, while unencrypted files reopen without keys. These deployment outcomes remain unobserved in this run, per the guide's cited MongoDB 8.0 encryption at rest; MongoDB 8.0 configure encryption and KMIP procedure.)

**REASONED:** no MongoDB Enterprise binaries, disposable data directory, or KMIP endpoint is available.

Create equivalent unencrypted and encrypted fixtures, each holding a known document, then confirm on disposable copies that the encrypted data files require the key configuration while a correctly configured server reads them. Inspect the startup log for the key-manager initialization:

```bash
# Storage encryption; no Enterprise fixture, disposable data directory or KMIP endpoint. Expected key-manager results and MongoDB 8.0 sources follow.
(                                       # a subshell, so the exits below end only the subshell
  if grep -iE 'encryption.*key|key manager' /var/log/mongodb/mongod.log; then
    echo "unclassified observation: read the matched lines above; with encryption enabled, the log records that the encryption key manager initialized"; exit 0
  else
    case "$?" in
      1) echo "no matching line in /var/log/mongodb/mongod.log, so it shows no key-manager initialization; inconclusive (the log may have rotated or be written elsewhere)"; exit 3 ;;
      *) echo "grep could not read /var/log/mongodb/mongod.log; inconclusive"; exit 3 ;;
    esac
  fi
)
```

With encryption enabled, the log records that the encryption key manager initialized; with a mismatched KMIP server identity or a missing key, initialization fails and the server does not start. The unencrypted fixture reopens with no key. Do not treat the absence of plaintext under `strings` as proof of encryption, since compression alone can produce that result. See the [encryption-at-rest reference](https://www.mongodb.com/docs/v8.0/core/security-encryption-at-rest/) and the [configure-encryption procedure](https://www.mongodb.com/docs/v8.0/tutorial/configure-encryption/).

### Verify field-level encryption (CSFLE) (REASONED: CSFLE client separation, ciphertext, decryption and plaintext-write rejection; a live MongoDB stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. Locally, static review found no runnable command or configuration block in this subsection. Expected comparison: ordinary fields are plaintext, protected fields are ciphertext to a client without decryption, key-authorized clients recover the value, and an encryption-requiring schema rejects plaintext writes. These deployment outcomes remain unobserved in this run, per the guide's cited MongoDB 8.0 client-side field level encryption; MongoDB 8.0 CSFLE manual (explicit) encryption; MongoDB 8.0 CSFLE client options.)

**REASONED:** no MongoDB deployment, encryption-capable driver, or provisioned data-encryption key is available.

CSFLE is verified with distinct client handles, not a single shell session, because a client configured for automatic encryption also decrypts on read. Through an encryption-configured client, insert a known canary into a protected collection and retain the returned `_id`; on the Community explicit path, encrypt the field value with `ClientEncryption.encrypt()` before the write. Read that document by `_id` through a client configured without automatic decryption: against an ordinary collection the field is plaintext, while against the protected collection it is encrypted binary data, and a key-authorized client recovers the original value. A plaintext write attempted against a server-side `$jsonSchema` that requires encryption is rejected. A denied read alone does not demonstrate field encryption, and a read through the same automatic-encryption client silently decrypts the field, so it cannot serve as the exposed control. See [CSFLE](https://www.mongodb.com/docs/v8.0/core/csfle/), its [manual-encryption reference](https://www.mongodb.com/docs/v8.0/core/csfle/fundamentals/manual-encryption/), and [CSFLE client options](https://www.mongodb.com/docs/v8.0/core/csfle/reference/csfle-options-clients/).

### Verify Queryable Encryption (REASONED: Queryable Encryption and the closing deployment-comparison row, under its own row declaration; a live MongoDB stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. Locally, static review found no runnable command or configuration block in the Queryable Encryption procedure. Expected comparison: ordinary fields are plaintext, protected fields are ciphertext without decryption, configured equality and numeric or date range queries match appropriately, and plaintext writes are rejected. These deployment outcomes remain unobserved in this run, per the guide's cited MongoDB 8.0 Queryable Encryption; MongoDB 8.0 Queryable Encryption limitations; MongoDB 8.0 Queryable Encryption manual encryption (edition split); MongoDB 8.0 Queryable Encryption supported operations (range BSON types).)

**REASONED:** no replica-set or sharded MongoDB deployment, encryption-capable driver, or provisioned key is available.

Create a Queryable Encryption collection with an `encryptedFields` definition and compare it against an ordinary collection, using distinct client handles as for CSFLE. Through the configured client, insert a canary and retain its `_id`; on the Community explicit path, encrypt values explicitly. Read by `_id` through a client configured without decryption: the ordinary collection returns plaintext, the encrypted collection ciphertext, and the configured client recovers the value. Query support depends on the field's configured query type: a field declared in `encryptedFields` without a `queryType` is encrypted but not queryable, so set `queryType: "equality"` on the encrypted string field and confirm the configured client matches an encrypted equality query. A range query is a separate fixture with `queryType: "range"`, which requires the encrypted field to be a numeric or date type (`int`, `long`, `double`, `decimal`, or `date`), not a string, with documents inside and outside the tested interval. A plaintext write against the declared encrypted fields is rejected. Missing results or a connection error alone do not establish confidentiality. See [Queryable Encryption](https://www.mongodb.com/docs/v8.0/core/queryable-encryption/), its [limitations](https://www.mongodb.com/docs/v8.0/core/queryable-encryption/reference/limitations/), the [manual-encryption reference](https://www.mongodb.com/docs/v8.0/core/queryable-encryption/fundamentals/manual-encryption/), and [supported operations](https://www.mongodb.com/docs/v8.0/core/queryable-encryption/reference/supported-operations/).

| Check scope | Status | Deployment comparison and prerequisites |
| --- | --- | --- |
| Service behavior | REASONED: deployment-comparison inventory; a live MongoDB stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. Local Bash and JavaScript syntax checks exited 0, shell and JavaScript guard fixtures rejected unchanged placeholders, and stub dispatch tested argument construction only. Those Bash runs covered earlier forms of the listener, connection and storage-encryption blocks, whose connection guard refusals exited with status 1, and the shell guard fixtures and stub dispatch were not repeated. On the current forms, whose connection guard refusals exit with status 2 and whose listener, connection and log checks exit 0, 1 or 3, the project's gate suite's bash -n and ShellCheck 0.11.0 checks run on the listener and storage-encryption blocks. The listener block's current form is also covered by local stub runs with ss passing, failing and missing, as recorded under Listener exposure; only those gate checks run on the storage-encryption block. Those checks also pass on the connection block's current form, which adds a `mongosh` guard. The comparisons specified in this row remain unobserved, per the guide's cited sources (part 1 of 3): MongoDB security checklist and Community authentication support; Configure TLS and client-certificate validation; Create custom roles and understand their scope; Update users and apply authentication restrictions. The guide's cited sources for the same unobserved comparisons as part 1 (part 2 of 3): Register and authenticate x.509 client identities; Internal membership authentication and certificate requirements; MongoDB 8.0 Enterprise auditing; MongoDB 8.0 server parameters (auditAuthorizationSuccess, redactClientLogData). The guide's cited sources for the same unobserved comparisons as part 1 (part 3 of 3): MongoDB 8.0 encryption at rest; MongoDB 8.0 configure encryption and KMIP procedure; MongoDB 8.0 client-side field level encryption; MongoDB 8.0 Queryable Encryption. REASONED from the cited MongoDB documentation; not demonstrated | On an authorized isolated deployment with MongoDB binaries, certificates, listener-inspection permission, and permitted/excluded source hosts, demonstrate (part 1 of 2): exposed versus fixed listener binding, plaintext/TLS behavior, unauthenticated collection access with a valid client certificate, collection-role allows and denials. The same demonstration on that authorized isolated deployment is to cover (part 2 of 2): user source/listener restrictions, registered/unregistered/missing client-certificate cases, membership credentials, and member/router source restrictions. Record commands, versions, responses, and positive controls. The sections 5 to 9 controls are also REASONED: on an authorized MongoDB Enterprise deployment with an audit destination, encryption keys or a KMIP endpoint, and an encryption-capable driver, additionally demonstrate (part 1 of 2): audit records for authentication and authorization events with auditAuthorizationSuccess off and on, diagnostic-log redaction of a canary value. The same demonstration on that authorized MongoDB Enterprise deployment is to cover (part 2 of 2): encrypted versus plaintext storage fixtures under local-key and KMIP configurations, and CSFLE and Queryable Encryption field ciphertext with a permitted encrypted query and a rejected plaintext write. |

### Connection cap, open-file and process limits (REASONED: connection cap, open-file and process limits of each running mongod and mongos, read from its command line, the configuration file that command line names (read through the process's own root directory) and /proc limits. No MongoDB binaries or authorized deployment were available to the drafting pass, which had no network access and no authorization to run containers, so the installed Podman could not obtain or run a MongoDB image. Locally, on the block's current form, Bash parsing and ShellCheck 0.11.0 exited 0 without diagnostics in November 2026. The block exited 3 on a local host where no mongod or mongos runs. A copy with its /proc paths pointed at fixture files and a stub ps returned the expected status in 16 of 16 cases: an unset cap (1), a commented-out cap (1), a cap with a trailing comment under net (0), a cap above the Linux bound (1), a soft open-file limit and a soft process limit below 64000 (1 each), and an unreadable configuration file, an unrecognized form and a missing process (3 each). The other 7 cases were a cap of 030000 and one of 09000, each from the flag and from the file (3), a single-dash -maxConns (3), a cap file present only outside the process's root (3) and a ps that printed a process and then failed (3). In 5 more fixture runs, `--configsvr`, `--configdb` with a separate value and `--configdb=` with a value, each beside a readable configuration file, returned 0, and an argument with a planted value joined to `-f` or `--conf` returned 3 without printing that value. The block still prints the value after `--maxConns` when it is not a whole number, and the path after `--config` or `-f` when that path is relative or cannot be read, so do not paste its output where those values must not appear. No real mongod or mongos has been observed with this block, per the guide's cited MongoDB 8.0 net.maxIncomingConnections setting, defaults and Linux bound; MongoDB 8.0 mongod --maxConns option; MongoDB 8.0 UNIX ulimit settings and /proc limits. The expected outcomes and MongoDB 8.0 source links follow the block.)

**REASONED:** no `mongod` or `mongos` process, MongoDB binaries or authorized deployment is available; the block ran only against fixture files.

Run on every Linux database and router host, as root or as the account that runs MongoDB, so the block can read the configuration file:

```bash
(                                       # a subshell, so the exits below end only the subshell
  for t in ps awk tr; do
    command -v "$t" >/dev/null || { echo "$t is not installed here; not checking"; exit 2; }
  done
  set -- "$(ps -C mongod,mongos -o pid= -o comm=; printf '\n%s' "$?")"   # ps output, then its exit status
  [ "${1##*$'\n'}" = 0 ] || { echo "INCONCLUSIVE: ps exited ${1##*$'\n'}, as it does when no mongod or mongos runs or when it fails; not checking"; exit 3; }
  printf '%s\n' "${1%$'\n'*}" | {
    found=0; result=0                   # 1 (a finding) outranks 3 (inconclusive), which outranks 0
    finding() { echo "FINDING: $*"; result=1; }
    unsure() { echo "INCONCLUSIVE: $*"; [ "$result" -eq 1 ] || result=3; }
    while read -r pid name; do
      [ -n "$pid" ] || continue         # the blank line left after the ps output
      found=1; p="$name $pid"
      # Process limits: soft Max open files ($4) and soft Max processes ($3)
      nofile=$(awk '/^Max open files/ {print $4}' "/proc/$pid/limits" 2>/dev/null) || nofile=
      nproc=$(awk '/^Max processes/ {print $3}' "/proc/$pid/limits" 2>/dev/null) || nproc=
      case "$nofile" in
        ""|*[!0123456789]*) unsure "$p: could not read a numeric soft Max open files from /proc/$pid/limits"; nofile= ;;
        *) if [ "$nofile" -lt 64000 ]; then finding "$p: soft open-file limit $nofile is below 64000"
           else echo "$p: soft open-file limit $nofile"; fi ;;
      esac
      case "$nproc" in
        unlimited) echo "$p: soft process limit unlimited" ;;
        ""|*[!0123456789]*) unsure "$p: could not read soft Max processes from /proc/$pid/limits" ;;
        *) if [ "$nproc" -lt 64000 ]; then finding "$p: soft process limit $nproc is below 64000"
           else echo "$p: soft process limit $nproc"; fi ;;
      esac
      # Command line: --maxConns and the configuration file named by --config or -f
      cmd=$(tr '\0' '\n' 2>/dev/null < "/proc/$pid/cmdline") && [ -n "$cmd" ] \
        || { unsure "$p: could not read /proc/$pid/cmdline"; continue; }
      opts=$(printf '%s\n' "$cmd" | awk '
        want == "m" { print "m " $0; want = ""; next }
        want == "c" { print "c " $0; want = ""; next }
        want == "x" { want = ""; next }
        $0 == "--maxConns" { want = "m"; next }
        /^--maxConns=/ { print "m " substr($0, 12); next }
        $0 == "--config" || $0 == "-f" { want = "c"; next }
        /^--config=/ { print "c " substr($0, 10); next }
        $0 == "--configExpand" { want = "x"; next }
        /^--configExpand=/ { next }
        (/^--?(maxC|conf)/ && !/^--(configsvr|configdb)(=|$)/) || /^-f./ { print "bad option at argument " NR }
        END { if (want != "") print "bad option without a value" }')
      flag=; conf=; bad=
      while IFS= read -r line; do
        case "$line" in
          "m "*) if [ -z "$flag" ] || [ "$flag" = "${line#m }" ]; then flag=${line#m }; else bad="$bad; conflicting --maxConns"; fi ;;
          "c "*) if [ -z "$conf" ] || [ "$conf" = "${line#c }" ]; then conf=${line#c }; else bad="$bad; more than one configuration file"; fi ;;
          "bad "*) bad="$bad; ${line#bad }" ;;
        esac
      done <<EOF
$opts
EOF
      [ -z "$bad" ] || { unsure "$p: command line not understood (${bad#; })"; continue; }
      case "$flag" in
        "") ;;
        *[!0123456789]*|??????????*) unsure "$p: --maxConns value $flag is not a whole number this block can compare"; continue ;;
      esac
      # Configuration file, read through /proc/PID/root so a containerized process's own file is read: net.maxIncomingConnections; comment lines and comments after a value do not count
      file='unset'
      if [ -n "$conf" ]; then
        case "$conf" in
          /*) ;;
          *) unsure "$p: configuration file path $conf is relative; read it yourself"; continue ;;
        esac
        [ -r "/proc/$pid/root$conf" ] || { unsure "$p: cannot read configuration file $conf through /proc/$pid/root (try again as a user that can)"; continue; }
        file=$(awk '
          { line = $0; sub(/\r$/, "", line) }
          line ~ /^ *\t/ { amb = amb " tab-indented line " NR; next }
          { if (match(line, /(^| |\t)#/)) line = substr(line, 1, RSTART - 1); sub(/( |\t)+$/, "", line) }
          line ~ /__(exec|rest)/ { amb = amb " expansion directive line " NR }
          line == "" { next }
          { match(line, /^ */); ind = RLENGTH }
          ind == 0 { innet = 0 }
          ind == 0 && line == "net:" { if (seen) amb = amb " second net mapping line " NR; seen = 1; innet = 1; child = -1; next }
          innet && child < 0 { child = ind }
          innet && ind == child && line ~ /^ *maxIncomingConnections:/ {
            v = line; sub(/^ *maxIncomingConnections:[ ]*/, "", v)
            if (v !~ /^[0123456789]+$/ || length(v) > 9) amb = amb " value not a whole number line " NR
            else if (n != "") amb = amb " repeated key line " NR
            else n = v
            next }
          line ~ /maxIncomingConnections/ { amb = amb " unrecognized form line " NR }
          END { if (amb != "") print "ambiguous:" amb; else if (n != "") print "set " n; else print "unset" }' "/proc/$pid/root$conf") \
          || { unsure "$p: failed to read configuration file $conf"; continue; }
      fi
      case "$file" in
        "set "*) cap=${file#set } ;;
        unset) cap= ;;
        *) unsure "$p: configuration file $conf: $file"; continue ;;
      esac
      if [ -n "$flag" ] && [ -n "$cap" ] && [ "$flag" != "$cap" ]; then
        unsure "$p: --maxConns $flag and net.maxIncomingConnections $cap differ"; continue
      fi
      [ -n "$cap" ] || cap=$flag
      if [ -z "$cap" ]; then
        finding "$p: neither net.maxIncomingConnections nor --maxConns is set, so no cap of your choosing applies"; continue
      fi
      case "$cap" in
        0?*) unsure "$p: connection cap $cap has a leading zero, and the cited pages do not say how MongoDB reads it; read it yourself"; continue ;;
      esac
      if [ "$cap" -eq 0 ]; then unsure "$p: connection cap 0 has no documented meaning"; continue; fi
      [ -n "$nofile" ] || { unsure "$p: connection cap $cap set, but the open-file limit needed to compare it is unknown"; continue; }
      if [ $((cap * 10)) -gt $((nofile * 4)) ]; then
        finding "$p: connection cap $cap exceeds (RLIMIT_NOFILE / 2) * 0.8 for soft limit $nofile, so MongoDB uses the default instead"
      else
        echo "$p: connection cap $cap is within (RLIMIT_NOFILE / 2) * 0.8 for soft limit $nofile"
      fi
    done
    [ "$found" -eq 1 ] || { echo "INCONCLUSIVE: no running mongod or mongos process found"; exit 3; }
    exit "$result"
  }
)
```

Read every line. For each running `mongod` and `mongos`, the block reports a finding (status 1) when neither `--maxConns` on its command line nor `net.maxIncomingConnections` in the configuration file named by its `--config` or `-f` option sets a cap. It also reports a finding when a cap is above `(RLIMIT_NOFILE / 2) * 0.8` for the process's soft open-file limit, since MongoDB then uses the default instead, and when the soft `Max open files` or `Max processes` limit is under 64000. A cap no higher than that bound, with both soft limits at 64000 or more, is the fixed state (status 0). The block counts a commented-out line as unset, and it accepts the key only as a direct child of a block-style `net:` mapping, with or without a trailing comment. It reads the configuration file through `/proc/PID/root`, so a process in a container is judged by its own file, not a host file at the same path. It treats these as inconclusive (status 3): `ps` exiting non-zero (which also happens when no matching process runs), an unreadable `/proc` entry or configuration file, a relative configuration path, and an unrecognized option, including a single-dash `-maxConns` or `-config` form. It also treats these as inconclusive: a cap written with a leading zero, a flow-style or quoted form, a duplicate key or `net` mapping, an expansion directive, and a `--maxConns` that differs from the file. The block reads the soft limits because those are the limits enforced for the process, and it reads `/proc/PID/limits`, the per-process limits object MongoDB documents for Linux only. See [recommended ulimit settings](https://www.mongodb.com/docs/v8.0/reference/ulimit/#recommended-ulimit-settings), [the /proc file system](https://www.mongodb.com/docs/v8.0/reference/ulimit/#proc-file-system) and the [maxIncomingConnections option](https://www.mongodb.com/docs/v8.0/reference/configuration-options/#mongodb-setting-net.maxIncomingConnections).

REASONED: limits of this block, by reading the cited pages rather than by a run. It reads the configuration file as it is now, so a file edited after the process started can differ from what the process loaded; restart the service after any change before you rely on the result. It does not read the operating system's connection tracking threshold, above which the setting has no effect, or the hard limits. The `-u` limit is matched to the `Max processes` line of `/proc/PID/limits`, the Linux name for that limit; the MongoDB page does not name the line. Reading the file through `/proc/PID/root` is Linux behaviour that this guide relies on; the MongoDB pages do not describe it. The MongoDB pages cited here do not say which source wins when `--maxConns` and the file disagree, or how a value with a leading zero is read, so the block does not choose.

REASONED: manual enforcement check from the cited configuration reference; no deployment was available to run it. To test the cap itself, use an isolated test deployment. Set `net.maxIncomingConnections` to a small value N, below the Linux bound, restart the service, and hold N + 1 `mongosh` sessions open to it at the same time, for example the connection block's `tls` mode in N + 1 terminals. Then remove the setting, restart, and repeat. Without the cap, all N + 1 sessions connect. With the cap, at least one must fail to connect, because each session needs a connection and the server accepts at most N simultaneous connections. Other connections to the same server, such as those between replica-set members, can make a session fail before the last one; that does not change the comparison. Because a value above the Linux bound is replaced by the default, a configuration file that shows the setting does not prove that the running process enforces it. See the [maxIncomingConnections option](https://www.mongodb.com/docs/v8.0/reference/configuration-options/#mongodb-setting-net.maxIncomingConnections).

## 5. Enable Enterprise auditing with deliberate event coverage

MongoDB Enterprise provides an auditing facility for `mongod` and `mongos`; MongoDB Community has no equivalent, and the diagnostic log is not a substitute. Without a configured destination, no audit records are produced. Configure a destination on every process, including each shard and config-server member, since one unaudited process leaves a gap. See [MongoDB 9.0 auditing](https://www.mongodb.com/docs/v9.0/core/auditing/).

```yaml
auditLog:
  destination: file
  format: JSON
  path: /var/log/mongodb/audit.json
```

A failed audit write can terminate the process, so confirm the destination is writable during deployment validation. Omitting a filter records every auditable event; a filter such as `auditLog.filter: '{"atype": "authenticate"}'` records only that event type and deliberately excludes the rest. See [configure auditing](https://www.mongodb.com/docs/v9.0/tutorial/configure-auditing/) and [audit filters](https://www.mongodb.com/docs/v9.0/tutorial/configure-audit-filters/).

Recording successful authorization checks is a separate decision. In MongoDB 9.0 and 8.0, `auditAuthorizationSuccess` defaults to `false`, so `authCheck` events are logged only for authorization failures. Other auditable events, such as authentication, schema (DDL), and replica-set changes, do not depend on this setting and are recorded when auditing is enabled and the filter permits them. Enabling successful `authCheck` events carries a performance cost:

```yaml
setParameter:
  auditAuthorizationSuccess: true
```

Set it only where the accountability requirement justifies the overhead. If runtime audit configuration is enabled, leave this parameter out of the configuration file: the server fails to start when it is present. See the [auditAuthorizationSuccess parameter](https://www.mongodb.com/docs/v9.0/reference/parameters/#mongodb-parameter-param.auditAuthorizationSuccess).

## 6. Redact document values from the diagnostic log

`redactClientLogData` is a MongoDB Enterprise feature; MongoDB Community does not offer it. Without redaction, logged operations can carry document field values into the diagnostic log, where a reader who is not a database user can see them. The documented startup routes are the `--redactClientLogData` flag or the configuration setting; use the configuration setting to keep redaction in the node's configuration file:

```yaml
security:
  redactClientLogData: true
```

Redaction replaces the values accompanying a log message with `###`. Metadata such as error and operation codes, line numbers, and source-file names remain visible, and the documentation scopes redaction to the diagnostic log; do not rely on it for the audit log. MongoDB documents using it together with encryption at rest and TLS. If you run `mongot`, use 9.0.9, 8.3.18, 8.0.40 or later: before those releases the server's slow query log for `mongot` searches bypasses this setting and records content in cleartext ([CVE-2026-141619](https://www.mongodb.com/resources/products/alerts), score 2.1). See the [redactClientLogData parameter](https://www.mongodb.com/docs/v9.0/reference/parameters/), the [mongod flag reference](https://www.mongodb.com/docs/v9.0/reference/program/mongod/), and the [log-redaction example](https://www.mongodb.com/docs/v9.0/administration/monitoring/).

## 7. Encrypt the storage engine with a managed key

MongoDB Enterprise 3.2 introduced native encryption for the WiredTiger storage engine; MongoDB Community has no native equivalent and depends on host or filesystem encryption. `security.enableEncryption` defaults to `false` (see the [encryption configuration options](https://www.mongodb.com/docs/v9.0/reference/configuration-options/)). Native encryption cannot encrypt existing data: enable it on a fresh member and populate it through initial sync or the documented migration, rather than restarting a populated data directory with the flag set. See [encryption at rest](https://www.mongodb.com/docs/v9.0/core/security-encryption-at-rest/).

For a local key file:

```yaml
security:
  enableEncryption: true
  encryptionKeyFile: /etc/mongodb/storage-master.key
```

This key encrypts storage and is unrelated to `security.keyFile`, which authenticates cluster members in section 2. The local key procedure does not support key rotation. See the [encryption configuration options](https://www.mongodb.com/docs/v9.0/reference/configuration-options/).

MongoDB recommends a KMIP key server over a local key file. Keep `enableEncryption: true` and replace the key file with a `security.kmip` block:

```yaml
security:
  enableEncryption: true
  kmip:
    serverName: kmip.example.internal
    port: 5696
    serverCAFile: /etc/mongodb/kmip-ca.pem
    clientCertificateFile: /etc/mongodb/kmip-client.pem
```

The client PEM holds the client certificate and its private key. Supply `security.kmip.keyIdentifier` only to adopt an existing key when first enabling encryption; otherwise MongoDB requests a new key from the server. See the [configure encryption procedure](https://www.mongodb.com/docs/v9.0/tutorial/configure-encryption/).

## 8. Encrypt selected fields with client-side field level encryption

Transport TLS and storage encryption still leave ordinary field values readable by a sufficiently privileged database or host user. Client-side field level encryption (CSFLE) encrypts chosen fields in the driver before they reach the server; there is no `mongod` switch. Explicit CSFLE is available in MongoDB Community, Enterprise Advanced, and Atlas, while automatic encryption requires Enterprise or Atlas. Automatic decryption is available in Community. See [CSFLE](https://www.mongodb.com/docs/v9.0/core/csfle/) and [manual encryption](https://www.mongodb.com/docs/v9.0/core/csfle/fundamentals/manual-encryption/).

Automatic CSFLE configures the client with an `autoEncryption` object naming the key-vault namespace, the KMS providers, and a local `schemaMap` that marks the encrypted fields. Supply that schema locally: a schema fetched only from the server lets a compromised server drop the encryption requirement and induce plaintext writes. For the Community explicit path, set `bypassAutoEncryption: true` and call `ClientEncryption.encrypt()` before writing, encrypting query values explicitly as well. A randomized algorithm does not support equality matching on the field; the deterministic variant does, at the cost of revealing which stored values are equal. Consider a server-side `$jsonSchema` that rejects plaintext writes to the encrypted fields, and keep master-key access separate from ordinary database access.

Two flaws can defeat automatic client-side encryption. Duplicate keys in the encryption schema could leave encrypted fields stored in plaintext before 9.0.7, 8.3.16, 8.0.37 and 7.0.48 (CVE-2026-120813, score 8.2); it takes someone who can deliver a crafted schema to the client, such as a man in the middle or an untrusted server. With automatic CSFLE or Queryable Encryption, query analysis could send sensitive plaintext to the server before 9.0.9, 8.3.18, 8.0.40 and 7.0.50 (CVE-2026-141638, score 2.1). Upgrade the query analysis component on every client too, not only `mongod`: the [Automatic Encryption Shared Library](https://www.mongodb.com/docs/manual/core/queryable-encryption/install-library/) (`crypt_shared`) or `mongocryptd` (this guide's reading; the alerts give server release numbers only). The 9.0 release notes deprecate `mongocryptd`. See the [MongoDB alerts](https://www.mongodb.com/resources/products/alerts).

See the [automatic-encryption schemas](https://www.mongodb.com/docs/v9.0/core/csfle/fundamentals/automatic-encryption/), [CSFLE client options](https://www.mongodb.com/docs/v9.0/core/csfle/reference/csfle-options-clients/), and [CSFLE encryption algorithms](https://www.mongodb.com/docs/v9.0/core/csfle/fundamentals/encryption-algorithms/).

## 9. Query encrypted fields with Queryable Encryption

Queryable Encryption (QE) encrypts fields in the driver while still allowing the server to run supported queries against the ciphertext. Equality queries became generally available in MongoDB 7.0, range queries in MongoDB 8.0, and prefix, suffix and substring queries on string fields in MongoDB 9.0; the 6.0 public preview is incompatible with the generally available format and is not a production baseline. As with CSFLE, automatic encryption requires Enterprise or Atlas, while explicit QE and automatic decryption are available in Community. See the [7.0 GA release notes](https://www.mongodb.com/docs/v9.0/release-notes/7.0/), the [8.0 range-query release notes](https://www.mongodb.com/docs/v9.0/release-notes/8.0/) and the [9.0 release notes](https://www.mongodb.com/docs/manual/release-notes/9.0/). For its scope and editions, see [Queryable Encryption](https://www.mongodb.com/docs/v9.0/core/queryable-encryption/) and the [QE manual encryption edition split](https://www.mongodb.com/docs/v9.0/core/queryable-encryption/fundamentals/manual-encryption/).

QE requires a new encrypted collection created with an `encryptedFields` definition; an existing collection cannot have QE turned on in place, and one collection cannot combine CSFLE and QE. Automatic clients set `autoEncryption` with the key-vault namespace, the KMS providers, and a local `encryptedFieldsMap`. For the Community explicit path, set `bypassQueryAnalysis: true` and drive `ClientEncryption` directly. QE supports replica sets and sharded clusters, not standalones. Do not carry forward legacy `rangePreview` recipes; that option was removed in 8.0. MongoDB 9.0 also removes `prefixPreview`, `suffixPreview` and `substringPreview`, and 9.0 drivers cannot query fields encrypted for that 8.2 and 8.3 preview; plan the [documented migration](https://www.mongodb.com/docs/manual/release-notes/9.0-compatibility/) before you upgrade. See the [QE limitations](https://www.mongodb.com/docs/v9.0/core/queryable-encryption/reference/limitations/), [QE client options](https://www.mongodb.com/docs/v9.0/core/queryable-encryption/reference/qe-options-clients/) and the [8.0 compatibility notes](https://www.mongodb.com/docs/v9.0/release-notes/8.0-compatibility/). For explicit encryption, see the [manual-encryption reference](https://www.mongodb.com/docs/v9.0/core/queryable-encryption/fundamentals/manual-encryption/).

## Common mistakes

- `bindIp: 0.0.0.0` set to fix a connection problem, with `authorization` still unset; this is the classic leaked-database configuration.
- Authorization enabled but every service sharing the `admin` account.
- TLS on the server while the connection string still says `tls=false` because a container healthcheck was easier that way.
- Appending another `net` or `security` mapping instead of merging settings.
- Leaving `transitionToAuth: true` after a migration.
- Treating a trusted TLS certificate as an authenticated, least-privilege MongoDB user.
- Issuing application certificates with cluster-member attributes.
- Treating a timeout or `listDatabases` output as proof of collection authorization.
- Assuming MongoDB Community offers Enterprise auditing, `redactClientLogData`, or native storage encryption.
- Enabling storage encryption on a populated data directory and assuming the existing files become encrypted.
- Trusting a server-supplied CSFLE schema, which a compromised server can weaken to induce plaintext writes.
- Combining CSFLE and Queryable Encryption on one collection, carrying a legacy `rangePreview` recipe into 8.0 or later, or carrying a `prefixPreview`, `suffixPreview` or `substringPreview` recipe into 9.0.

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- Official MongoDB Docker images (7.0, 8.0 and 8.3; pinned commit 0a29f3374c7fa7c38cfe280363b754f898e0a5eb): the Linux entrypoint turns arguments starting with `-` into `mongod`. That pinned Linux entrypoint, for `mongod`, reads both `MONGO_INITDB_ROOT_*` credentials with `file_env` (so `_FILE` works), adds `--auth` when both are set and exits when only one is, and adds `--bind_ip_all` when neither the arguments nor a file named by `--config` (not `-f`) sets `bindIp` or a true `bindIpAll`. Those pinned images' commands are the Linux `CMD ["mongod"]` and the Windows images' `CMD ["mongod", "--bind_ip_all"]`. Official MongoDB Docker images `docker-entrypoint.sh` sources (1 of 3): https://github.com/docker-library/mongo/blob/0a29f3374c7fa7c38cfe280363b754f898e0a5eb/8.3/docker-entrypoint.sh#L4-L6 and https://github.com/docker-library/mongo/blob/0a29f3374c7fa7c38cfe280363b754f898e0a5eb/8.3/docker-entrypoint.sh#L71-L87. Official MongoDB Docker images `docker-entrypoint.sh` sources (2 of 3): https://github.com/docker-library/mongo/blob/0a29f3374c7fa7c38cfe280363b754f898e0a5eb/8.3/docker-entrypoint.sh#L247-L270 and https://github.com/docker-library/mongo/blob/0a29f3374c7fa7c38cfe280363b754f898e0a5eb/8.3/docker-entrypoint.sh#L186. Official MongoDB Docker images `docker-entrypoint.sh` sources (3 of 3): https://github.com/docker-library/mongo/blob/0a29f3374c7fa7c38cfe280363b754f898e0a5eb/8.3/docker-entrypoint.sh#L402-L413. Official MongoDB Docker images `Dockerfile` sources: https://github.com/docker-library/mongo/blob/0a29f3374c7fa7c38cfe280363b754f898e0a5eb/8.3/Dockerfile#L122-L125 and https://github.com/docker-library/mongo/blob/0a29f3374c7fa7c38cfe280363b754f898e0a5eb/8.3/windows/windowsservercore-ltsc2022/Dockerfile#L67
- Official MongoDB 9.0 Linux image (pinned commit 81c08853947d9521436f113008e72ae9d2a481e3; read, not run): https://github.com/docker-library/mongo/blob/81c08853947d9521436f113008e72ae9d2a481e3/9.0/docker-entrypoint.sh#L248-L271, https://github.com/docker-library/mongo/blob/81c08853947d9521436f113008e72ae9d2a481e3/9.0/docker-entrypoint.sh#L404-L413 and https://github.com/docker-library/mongo/blob/81c08853947d9521436f113008e72ae9d2a481e3/9.0/Dockerfile#L122-L125
- MongoDB server fix for SERVER-130169, the ticket of CVE-2026-120807 (read in source, not run; checked December 2026): https://github.com/mongodb/mongo/commit/7b37f88ce37ea72b40b665f3cb0c021ab7e35057
- MongoDB 9.0 bind source repository (tag r9.0.9), `enforceUserClusterSeparation` is on by default (read in source, not run; checked December 2026): https://github.com/mongodb/mongo/blob/r9.0.9/src/mongo/db/auth/auth_options.idl#L25-L31
- MongoDB localhost exception (checked December 2026): https://www.mongodb.com/docs/manual/core/localhost-exception/
- MongoDB query analysis components (checked December 2026): https://www.mongodb.com/docs/manual/core/queryable-encryption/install-library/
- MongoDB record CVE-2026-115930, mongosh (checked December 2026): https://www.cve.org/CVERecord?id=CVE-2026-115930
- `--bind_ip_all` sets `net.bindIp` to `*`, which binds `0.0.0.0`, and `::` as well only when `net.ipv6` is true (by `--ipv6` or a configuration file) (pinned tags r9.0.9 and r8.0.40, checked December 2026; the same code in r8.3.18, and in r8.0.32, r7.0.43, r8.2.12 and r8.3.11 by earlier checks). The `--bind_ip_all` sources at tag r9.0.9: https://github.com/mongodb/mongo/blob/r9.0.9/src/mongo/db/server_options_base.cpp#L93-L100 and https://github.com/mongodb/mongo/blob/r9.0.9/src/mongo/db/server_options_server_helpers.cpp#L347-L353. The `--bind_ip_all` sources at tag r8.0.40: https://github.com/mongodb/mongo/blob/r8.0.40/src/mongo/db/server_options_base.cpp#L125-L132 and https://github.com/mongodb/mongo/blob/r8.0.40/src/mongo/db/server_options_server_helpers.cpp#L404-L410
- MongoDB security checklist and Community authentication support: https://www.mongodb.com/docs/manual/administration/security-checklist/
- MongoDB release lifecycle schedule: https://www.mongodb.com/legal/support-policy/lifecycles
- Enable access control and bootstrap the administrator: https://www.mongodb.com/docs/manual/tutorial/enable-authentication/
- Configuration-file startup and network, TLS, and security options: https://www.mongodb.com/docs/manual/reference/configuration-options/
- mongod options and authorization: https://www.mongodb.com/docs/manual/reference/program/mongod/
- mongos options and internal authentication: https://www.mongodb.com/docs/manual/reference/program/mongos/
- Authenticate the current shell with db.auth(): https://www.mongodb.com/docs/manual/reference/method/db.auth/
- Create users, restrict SCRAM mechanisms, and protect credential transport: https://www.mongodb.com/docs/manual/reference/method/db.createuser/
- Create custom roles and understand their scope: https://www.mongodb.com/docs/manual/reference/method/db.createrole/
- Privilege actions for collection operations: https://www.mongodb.com/docs/manual/reference/privilege-actions/
- Built-in role capabilities for database, collection, and index operations: https://www.mongodb.com/docs/compass/connect/required-access/
- Collection creation and insert privilege: https://www.mongodb.com/docs/manual/reference/command/create/
- Update users and apply authentication restrictions: https://www.mongodb.com/docs/manual/reference/method/db.updateuser/
- Configure TLS and client-certificate validation: https://www.mongodb.com/docs/manual/tutorial/configure-ssl/
- Internal membership authentication and certificate requirements: https://www.mongodb.com/docs/manual/core/security-internal-authentication/
- Configure x.509 membership authentication: https://www.mongodb.com/docs/manual/tutorial/configure-x509-member-authentication/
- Keyfile setup, permissions, existing-cluster transition, and "Enforcing internal authentication also enforces user access control": https://www.mongodb.com/docs/manual/tutorial/enforce-keyfile-access-control-in-existing-replica-set/
- Register and authenticate x.509 client identities: https://www.mongodb.com/docs/manual/tutorial/configure-x509-client-authentication/
- x.509 certificate requirements and client/member separation: https://www.mongodb.com/docs/manual/core/security-x.509/
- mongosh connection, TLS, authentication, and password-prompt options: https://www.mongodb.com/docs/mongodb-shell/reference/options/
- Connection-string TLS options and SCRAM negotiation: https://www.mongodb.com/docs/manual/reference/connection-string-options/
- Connectivity probe using ping: https://www.mongodb.com/docs/manual/reference/command/ping/
- Authenticated identities reported by connectionStatus: https://www.mongodb.com/docs/manual/reference/command/connectionstatus/
- Collection read command: https://www.mongodb.com/docs/manual/reference/command/find/
- Collection insert command and write results: https://www.mongodb.com/docs/manual/reference/command/insert/
- Collection update command and write results: https://www.mongodb.com/docs/manual/reference/command/update/
- Collection delete command: https://www.mongodb.com/docs/manual/reference/command/delete/
- MongoDB authorization and authentication error codes: https://www.mongodb.com/docs/manual/reference/error-codes/
- listDatabases privilege-dependent behavior: https://www.mongodb.com/docs/manual/reference/command/listdatabases/
- Replica-set status and required privilege: https://www.mongodb.com/docs/manual/reference/command/replsetgetstatus/
- MongoDB 8.0 Enterprise auditing (checked December 2026): https://www.mongodb.com/docs/v8.0/core/auditing/ and, for MongoDB 9.0, https://www.mongodb.com/docs/v9.0/core/auditing/
- MongoDB 8.0 audit event definitions (authCheck and authenticate results) (checked December 2026): https://www.mongodb.com/docs/v8.0/reference/audit-message/mongo/ and, for MongoDB 9.0, https://www.mongodb.com/docs/v9.0/reference/audit-message/mongo/
- MongoDB 8.0 configure auditing and destinations (checked December 2026): https://www.mongodb.com/docs/v8.0/tutorial/configure-auditing/ and, for MongoDB 9.0, https://www.mongodb.com/docs/v9.0/tutorial/configure-auditing/
- MongoDB 8.0 audit filters (checked December 2026): https://www.mongodb.com/docs/v8.0/tutorial/configure-audit-filters/ and, for MongoDB 9.0, https://www.mongodb.com/docs/v9.0/tutorial/configure-audit-filters/
- MongoDB 8.0 server parameters (auditAuthorizationSuccess, redactClientLogData) (checked December 2026): https://www.mongodb.com/docs/v8.0/reference/parameters/ and, for MongoDB 9.0, https://www.mongodb.com/docs/v9.0/reference/parameters/
- MongoDB 8.0 mongod redactClientLogData flag (checked December 2026): https://www.mongodb.com/docs/v8.0/reference/program/mongod/ and, for MongoDB 9.0, https://www.mongodb.com/docs/v9.0/reference/program/mongod/
- MongoDB 8.0 encryption at rest (checked December 2026): https://www.mongodb.com/docs/v8.0/core/security-encryption-at-rest/ and, for MongoDB 9.0, https://www.mongodb.com/docs/v9.0/core/security-encryption-at-rest/
- MongoDB 8.0 encryption configuration options (checked December 2026): https://www.mongodb.com/docs/v8.0/reference/configuration-options/ and, for MongoDB 9.0, https://www.mongodb.com/docs/v9.0/reference/configuration-options/
- MongoDB 8.0 configure encryption and KMIP procedure (checked December 2026): https://www.mongodb.com/docs/v8.0/tutorial/configure-encryption/ and, for MongoDB 9.0, https://www.mongodb.com/docs/v9.0/tutorial/configure-encryption/
- MongoDB 8.0 client-side field level encryption (checked December 2026): https://www.mongodb.com/docs/v8.0/core/csfle/ and, for MongoDB 9.0, https://www.mongodb.com/docs/v9.0/core/csfle/
- MongoDB 8.0 CSFLE manual (explicit) encryption (checked December 2026): https://www.mongodb.com/docs/v8.0/core/csfle/fundamentals/manual-encryption/ and, for MongoDB 9.0, https://www.mongodb.com/docs/v9.0/core/csfle/fundamentals/manual-encryption/
- MongoDB 8.0 CSFLE automatic-encryption schemas (checked December 2026): https://www.mongodb.com/docs/v8.0/core/csfle/fundamentals/automatic-encryption/ and, for MongoDB 9.0, https://www.mongodb.com/docs/v9.0/core/csfle/fundamentals/automatic-encryption/
- MongoDB 8.0 CSFLE client options (checked December 2026): https://www.mongodb.com/docs/v8.0/core/csfle/reference/csfle-options-clients/ and, for MongoDB 9.0, https://www.mongodb.com/docs/v9.0/core/csfle/reference/csfle-options-clients/
- MongoDB 8.0 Queryable Encryption (checked December 2026): https://www.mongodb.com/docs/v8.0/core/queryable-encryption/ and, for MongoDB 9.0, https://www.mongodb.com/docs/v9.0/core/queryable-encryption/
- MongoDB 8.0 Queryable Encryption 7.0 GA release notes (checked December 2026): https://www.mongodb.com/docs/v8.0/release-notes/7.0/ and, for MongoDB 9.0, https://www.mongodb.com/docs/v9.0/release-notes/7.0/
- MongoDB 8.0 Queryable Encryption limitations (checked December 2026): https://www.mongodb.com/docs/v8.0/core/queryable-encryption/reference/limitations/ and, for MongoDB 9.0, https://www.mongodb.com/docs/v9.0/core/queryable-encryption/reference/limitations/
- MongoDB 8.0 Queryable Encryption client options (checked December 2026): https://www.mongodb.com/docs/v8.0/core/queryable-encryption/reference/qe-options-clients/ and, for MongoDB 9.0, https://www.mongodb.com/docs/v9.0/core/queryable-encryption/reference/qe-options-clients/
- MongoDB 8.0 Queryable Encryption manual encryption (edition split) (checked December 2026): https://www.mongodb.com/docs/v8.0/core/queryable-encryption/fundamentals/manual-encryption/ and, for MongoDB 9.0, https://www.mongodb.com/docs/v9.0/core/queryable-encryption/fundamentals/manual-encryption/
- MongoDB 8.0 Queryable Encryption supported operations (range BSON types) (checked December 2026): https://www.mongodb.com/docs/v8.0/core/queryable-encryption/reference/supported-operations/ and, for MongoDB 9.0, https://www.mongodb.com/docs/v9.0/core/queryable-encryption/reference/supported-operations/
- MongoDB 8.0 log-redaction example (checked December 2026): https://www.mongodb.com/docs/v8.0/administration/monitoring/ and, for MongoDB 9.0, https://www.mongodb.com/docs/v9.0/administration/monitoring/
- MongoDB 8.0 CSFLE encryption algorithms (checked December 2026): https://www.mongodb.com/docs/v8.0/core/csfle/fundamentals/encryption-algorithms/ and, for MongoDB 9.0, https://www.mongodb.com/docs/v9.0/core/csfle/fundamentals/encryption-algorithms/
- MongoDB 8.0 release notes (Queryable Encryption range queries) (checked December 2026): https://www.mongodb.com/docs/v8.0/release-notes/8.0/ and, for MongoDB 9.0, https://www.mongodb.com/docs/v9.0/release-notes/8.0/
- MongoDB 8.0 compatibility notes (rangePreview removal) (checked December 2026): https://www.mongodb.com/docs/v8.0/release-notes/8.0-compatibility/ and, for MongoDB 9.0, https://www.mongodb.com/docs/v9.0/release-notes/8.0-compatibility/
- MongoDB 8.0 net.maxIncomingConnections setting, defaults and Linux bound (checked December 2026): https://www.mongodb.com/docs/v8.0/reference/configuration-options/ and, for MongoDB 9.0, https://www.mongodb.com/docs/v9.0/reference/configuration-options/
- MongoDB 8.0 mongod --maxConns option (checked December 2026): https://www.mongodb.com/docs/v8.0/reference/program/mongod/ and, for MongoDB 9.0, https://www.mongodb.com/docs/v9.0/reference/program/mongod/
- MongoDB 8.0 UNIX ulimit settings and /proc limits (checked December 2026): https://www.mongodb.com/docs/v8.0/reference/ulimit/ and, for MongoDB 9.0, https://www.mongodb.com/docs/v9.0/reference/ulimit/
- MongoDB 8.0 TLS configuration page, which does not mention `mongot`, and the 9.0 page, which does (checked December 2026): https://www.mongodb.com/docs/v8.0/tutorial/configure-ssl/ and, for MongoDB 9.0, https://www.mongodb.com/docs/v9.0/tutorial/configure-ssl/
- MongoDB alerts, with the affected versions of each CVE (checked December 2026; titles, scores and version ranges read, descriptions cut short on the page): https://www.mongodb.com/resources/products/alerts
- MongoDB 9.0 release notes, 9.0.0 to 9.0.9 (checked December 2026): https://www.mongodb.com/docs/manual/release-notes/9.0/
- MongoDB 8.3 release notes, 8.3.18 and earlier (checked December 2026): https://www.mongodb.com/docs/manual/release-notes/8.3/
- MongoDB 9.0 compatibility changes, preview string queries removed (checked December 2026): https://www.mongodb.com/docs/manual/release-notes/9.0-compatibility/
- Bash file-creation mask: https://www.gnu.org/software/bash/manual/html_node/Bourne-Shell-Builtins.html
- Bash redirection and noclobber behavior: https://www.gnu.org/software/bash/manual/bash.html


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- bind: MongoDB bind source (r9.0.9)
- bind-8: MongoDB bind source (r8.0.40)
- v9: MongoDB documentation (9.0)
- v8: MongoDB documentation (8.0)
- fix-130169: MongoDB server fix for ticket (SERVER-130169)
- docker9: Official MongoDB 9.0 Docker image (81c08853947d9521436f113008e72ae9d2a481e3)
- docker: Official MongoDB Docker images (0a29f3374c7fa7c38cfe280363b754f898e0a5eb)
- docs: MongoDB documentation (unknown)
- shell: mongosh documentation (unknown)
- bash: Bash documentation (unknown)

Claims (full source mapping in the JSON block below):

- lifecycle (REASONED; docs): Use supported releases and security patches; 4.2 reached end of life on April 30, 2023. Examples use tls options rather than older ssl names.
- private-listener (REASONED; docs): Configure port 27017 and loopback bindIp; widen only to required private addresses with firewall restrictions.
- authorization (REASONED; docs): Enable security.authorization on mongod; a reachable listener with authorization off exposes data.
- docker-bind (REASONED; docker): Linux 7.0, 8.0 and 8.3 images default to mongod and add --bind_ip_all unless arguments or a --config file set binding; a bind only in a -f file does not stop the addition.
- docker-auth (REASONED; docker, docs): Linux entrypoint adds --auth only with both root credential variables or their _FILE forms; one alone exits. With neither credential nor explicit authorization/internal-authentication settings, authorization is off.
- wildcard-ipv6 (REASONED; bind, bind-8): --bind_ip_all listens on all IPv4 addresses; IPv6 is added only when net.ipv6 is true through --ipv6 or configuration.
- docker-windows (REASONED; docker): Windows images run mongod --bind_ip_all without the Linux entrypoint; root credential variables do not enable authorization.
- config-startup (REASONED; docs, docker): mongod reads a configuration file only through --config or -f; mounting alone is insufficient. Supply --config for the image bind check, use required container addresses, and publish privately.
- bootstrap (REASONED; docs): On loopback, the localhost exception permits the first admin only with no existing users or roles; it is not recovery. Create the SCRAM-SHA-256 userAdminAnyDatabase user, then authenticate the current shell.
- credential-transport (REASONED; docs): passwordPrompt() avoids password command text but does not encrypt createUser transport; reconnect as admin over TLS before creating application users.
- application-identity (REASONED; docs): Use a separate application identity; its creation database is its authentication database. read is database-wide; readWrite includes collection and index management permissions.
- collection-role (REASONED; docs): The custom role grants find, insert and update on one collection, with no deletion, collection dropping or index management; insert still permits creating that named non-capped collection.
- role-scope (REASONED; docs): createRole requires privileges and roles; a role outside admin can grant and inherit only within its database. Use a separate deployment identity for provisioning.
- scram-user-default (REASONED; docs): Omitting user mechanisms normally creates both SCRAM-SHA-1 and SCRAM-SHA-256 credentials; the example explicitly restricts the user to SCRAM-SHA-256.
- scram-negotiation (REASONED; docs): Omitting authMechanism permits fallback from SCRAM-SHA-256 to SCRAM-SHA-1; explicitly select SCRAM-SHA-256 and check driver compatibility.
- client-source (REASONED; docs): authenticationRestrictions.clientSource checks the source MongoDB sees, including NAT or proxy effects; it restricts authentication, not TCP reachability.
- server-address (REASONED; docs): authenticationRestrictions.serverAddress checks the accepting listener address; include required alternate and failover paths. Preserve recovery access because incompatible inherited restrictions can prevent login.
- human-mfa (REASONED; docs): Community supports SCRAM and x.509, without a wire-protocol TOTP dialogue; a machine certificate is not human MFA. Protect human host and admin-UI paths with MFA.
- pem-file (REASONED; bash, docs): Initial PEM creation uses an unused path in a protected directory, umask 077, noclobber, service-account ownership and mode 600; this is not a rotation procedure.
- tls-server (REASONED; docs): Merge requireTLS, certificateKeyFile and CAFile into the existing net mapping; SANs must cover client hostnames. Restart the configured service and confirm TLS before widening access.
- tls-mixed-modes (REASONED; docs): allowTLS and preferTLS accept plaintext and TLS; use them only for transition and finish with requireTLS.
- tls-client-certificates (REASONED; docs): With the shown CA configuration, certificates are required unless allowConnectionsWithoutCertificates is true; presented certificates are still validated. False also requires SCRAM clients to present certificates and does not assign roles.
- mongot (REASONED; v9, v8): The MongoDB 9.0 TLS page requires allowConnectionsWithoutCertificates: true for mongot, and the 8.0 page does not mention mongot; check topology before requiring certificates.
- membership-x509 (REASONED; docs): Configure internal authentication on every member, config server and router. Production x.509 membership uses clusterAuthMode: x509 and a protected clusterFile for outgoing authentication, retaining TLS.
- membership-certificates (REASONED; docs): Default x.509 membership needs matching O, OU and DC attributes with at least one populated, a common CA and matching SANs; EKU, if present, must cover serverAuth/clientAuth as used. Separate application membership attributes.
- membership-keyfile (REASONED; docs, bash): The alternative generates one shared key with openssl rand -base64 756, service-account ownership and mode 400; securely distribute it to all members and routers, set keyFile and clusterAuthMode: keyFile, and retain TLS.
- keyfile-rotation (REASONED; docs): Unix keyfiles require no group/world permissions and service-account readability; multiple rotation keys are allowed but every member must share a common key.
- transition-auth (REASONED; docs): transitionToAuth: true permits unauthenticated operations without enforcing user access controls; keep it false in the final state and use vendor procedures for existing-cluster migration.
- mongos-access-control (REASONED; docs): Keep authorization enabled on mongod; security.authorization is unavailable on mongos, where internal authentication enables client access control.
- member-source (REASONED; docs): clusterIpSourceAllowlist, introduced in 5.0, restricts internal authentication only when authentication is enabled; include every member/router source after NAT. It does not restrict application accounts or TCP reachability.
- scram-client (REASONED; shell): mongosh selects the user creation database and SCRAM-SHA-256 over TLS on 27017; final --password prompts without placing the password in argv.
- driver-tls (REASONED; docs): Enable driver TLS and CA trust with certificate and hostname validation; tlsCAFile is not supported by every driver. Do not ship tlsAllowInvalidCertificates.
- x509-identity (REASONED; docs, shell): Register the exact RFC2253 subject in $external with the application role and use MONGODB-X509; without a username mongosh uses the certificate subject. TLS validation alone does not authenticate a MongoDB user.
- x509-client-certificate (REASONED; docs): Application certificates must be current, satisfy CA requirements and contain digitalSignature and clientAuth; keep subjects and membership attributes separate from server/member certificates to avoid internal privileges.
- x509-source (REASONED; docs): Apply source restrictions separately to the $external subject; restrictions on a SCRAM identity do not transfer to the certificate identity.
- local-guards (DEMONSTRATED; bash, docs): Recorded local placeholder and JavaScript guard tests rejected invalid inputs before database access; shell argument tracing did not verify MongoDB behavior. Tool versions are unrecorded. The shell guard tests covered an earlier form whose refusals exited with status 1; the current form was not re-run.
- verify-listeners (REASONED; docs): Guide advice: inspect all database/router listeners and configured ports. Unintended wildcard/public binds are exposed. Private binds require separate firewall checks; the recorded netlink refusal establishes nothing about listeners.
- verify-dispatch (REASONED; shell, bash): Guide advice: use the whole guarded six-value connection block, real certificate hostname and application PEM. --norc prevents shell startup authentication. Guards assume normal Bash builtins and cannot distinguish inherited exact marker/count arguments.
- verify-plaintext (REASONED; docs, shell): Plaintext ping succeeds when plaintext is accepted and must fail under requireTLS while a same-endpoint authenticated TLS control succeeds; timeout/refusal alone is inconclusive and ping does not prove authorization.
- verify-anonymous (REASONED; docs, shell): With a valid client certificate but no authenticated MongoDB identity, an existing collection read succeeds with authorization off and fails Unauthorized (13) with it on. Guide advice: pair with an authenticated read and inspect connectionStatus.
- verify-listdatabases (REASONED; docs): listDatabases depends on privileges and authorizedDatabases and cannot prove collection authorization; empty output, timeout or unrelated errors are not authorization denials.
- verify-role-allow (REASONED; docs, shell): Guide advice: in a disposable fixture, the application role must insert, update and read its own probe document; check result counts and contents with fresh IDs and valid documents.
- verify-role-read-denial (REASONED; docs, shell): The application role must deny reads of an unrelated existing collection with Unauthorized (13); database-wide readWrite is the exposed comparison.
- verify-role-insert-denial (REASONED; docs, shell): The application role must deny inserts into the unrelated collection with Unauthorized (13); database-wide readWrite permits them. Guide advice: test each denial separately. The script stops at its first unexpected result.
- verify-role-delete-denial (REASONED; docs, shell): The application role must deny deletion from its own collection with Unauthorized (13); database-wide readWrite permits it. The deployment identity cleans up probe documents afterward.
- verify-client-source (REASONED; docs, shell): With TLS reachability proven from both sources, valid credentials work from both before restriction; afterward only the permitted source authenticates and reads. TLS failures/timeouts do not prove clientSource enforcement.
- verify-server-address (REASONED; docs, shell): Guide advice: hold source, credentials and client certificate constant. Both reachable listener addresses authenticate before serverAddress restriction, then only the allowed listener does. Permitted-listener tests alone cannot detect an omitted restriction.
- verify-x509 (REASONED; docs, shell): Guide advice: the same trusted non-member certificate must fail x.509 authentication before subject registration and succeed afterward with only assigned roles; inspect the exact $external identity and repeat role checks.
- verify-missing-certificate (REASONED; docs, shell): Certificate-less TLS ping can succeed when allowConnectionsWithoutCertificates is true. Guide advice: false must reject it while a registered-certificate control succeeds. Guide advice: repeat anonymous collection access with a valid certificate to test authorization separately.
- verify-membership (REASONED; docs): Guide advice: in an isolated cluster compare valid and invalid membership credentials; correlate replSetGetStatus with explicit authentication failures, since unhealthy members alone do not prove enforcement. Guide advice: include router/shard/config-server paths.
- verify-member-source (REASONED; docs): Guide advice: compare permitted and excluded member source addresses against an isolated deployment lacking clusterIpSourceAllowlist; hold application TLS constant and correlate member health with authentication failures.
- verify-audit-destination (REASONED; v9, v8): Without a destination no audit records appear. Guide advice: with one, correlate failed authentication and collection-creation records with identity, operation and time. A file alone does not prove coverage; an authentication-only filter excludes other events.
- verify-audit-authorization (REASONED; v9, v8): The unauthorized read produces failed authCheck result 13 regardless of auditAuthorizationSuccess; the permitted read produces successful authCheck only when true. Inspect getParameter and compare off/on, accounting for performance cost.
- verify-redaction (REASONED; v9, v8): Guide advice: at verbosity 1, compare a logged canary with redaction off/on. The matching entry remains while values become ### and metadata remains. A missing entry is inconclusive. Guide advice: restore prior verbosity.
- verify-storage (REASONED; v9, v8): Disposable encrypted data copies require the correct key configuration and a working reader; an unencrypted fixture reopens without a key. Inspect key-manager initialization; a missing key or wrong KMIP identity prevents startup, and strings cannot prove encryption.
- verify-csfle (REASONED; v9, v8): Guide advice: use separate clients to compare plaintext and encrypted field bytes by retained _id. A key-authorized client recovers the value. Community explicitly encrypts before writing; the automatic-encryption client silently decrypts and cannot serve as the exposed control.
- verify-csfle-schema (REASONED; v9, v8): A plaintext write to a server-side $jsonSchema requiring encryption is rejected; denied reads alone do not demonstrate field encryption.
- verify-qe-ciphertext (REASONED; v9, v8): Guide advice: compare ordinary and encryptedFields collections through distinct clients: plaintext versus ciphertext without decryption, original value with keys. Community encrypts explicitly. Reject plaintext writes to declared encrypted fields.
- verify-qe-equality (REASONED; v9, v8): An encryptedFields field without queryType is encrypted but not queryable. Guide advice: set equality on the encrypted string field and confirm the configured client matches an encrypted equality query.
- verify-qe-range (REASONED; v9, v8): Test range separately with queryType: range on int, long, double, decimal or date, not a string, and documents inside/outside the interval; missing results or connection errors do not establish confidentiality.
- audit-destination (REASONED; v9, v8): Enterprise auditing covers mongod and mongos; Community has no equivalent and diagnostic logs are not a substitute. Configure a destination on every process; the example selects a JSON file.
- audit-write (REASONED; v9, v8): A failed audit write can terminate the process; validate that the destination is writable.
- audit-filter (REASONED; v9, v8): Omitting auditLog.filter permits all auditable event types, but successful authCheck events still require auditAuthorizationSuccess: true; an authenticate-only filter excludes other event types.
- audit-success-default (REASONED; v9, v8): In MongoDB 9.0 and 8.0, auditAuthorizationSuccess defaults false, so authCheck records only authorization failures; enabling it adds successful checks at a performance cost. With runtime audit configuration enabled, the server fails to start if the parameter is in the configuration file.
- diagnostic-redaction (REASONED; v9, v8): Enterprise-only redactClientLogData uses a startup flag or security.redactClientLogData; document values become ### while metadata remains. Its documented scope is diagnostic logs, not audit logs. MongoDB advises using it with TLS and storage encryption.
- storage-encryption (REASONED; v9, v8): Enterprise 3.2 introduced native WiredTiger encryption; Community depends on host/filesystem encryption. security.enableEncryption defaults false.
- storage-migration (REASONED; v9, v8): Native encryption does not encrypt existing data in place; use a fresh member and initial sync or the documented migration.
- storage-local-key (REASONED; v9, v8): security.encryptionKeyFile supplies the storage master key, unrelated to membership keyFile; local key management does not support rotation.
- storage-kmip (REASONED; v9, v8): Prefer KMIP to a local key file; retain enableEncryption and configure serverName, port 5696, serverCAFile and clientCertificateFile containing the client certificate and private key.
- storage-key-identifier (REASONED; v9, v8): Set security.kmip.keyIdentifier only to adopt an existing key when first enabling encryption; otherwise MongoDB requests a new key.
- csfle-editions (REASONED; v9, v8): CSFLE encrypts fields in the driver before the server, with no mongod switch; explicit encryption and automatic decryption work in Community, while automatic encryption requires Enterprise or Atlas.
- csfle-schema (REASONED; v9, v8): Automatic CSFLE autoEncryption names the key vault, KMS providers and local schemaMap; relying only on a server-fetched schema lets a compromised server induce plaintext writes.
- csfle-explicit (REASONED; v9, v8): Community explicit CSFLE sets bypassAutoEncryption: true and calls ClientEncryption.encrypt() before writing and for query values; keep master-key access separate from database access.
- csfle-algorithms (REASONED; v9, v8): Randomized encryption does not support equality matching; deterministic encryption does but reveals equal stored values. A server-side $jsonSchema can reject plaintext writes.
- qe-releases (REASONED; v9, v8, docs): QE equality queries became GA in 7.0, range queries in 8.0 and prefix, suffix and substring queries on string fields in 9.0; the incompatible 6.0 public preview is not a production baseline.
- qe-editions (REASONED; v9, v8): QE encrypts fields in the driver for supported ciphertext queries; automatic encryption requires Enterprise or Atlas, while Community supports explicit encryption and automatic decryption.
- qe-collection (REASONED; v9, v8): QE requires a new encryptedFields collection, cannot be enabled in place, and cannot share a collection with CSFLE.
- qe-client (REASONED; v9, v8): Automatic QE uses autoEncryption with key-vault namespace, KMS providers and local encryptedFieldsMap; Community explicit QE uses bypassQueryAnalysis: true and ClientEncryption.
- qe-topology (REASONED; v9, v8): QE supports replica sets and sharded clusters, not standalone servers.
- qe-range-preview (REASONED; v9, v8): rangePreview was removed in 8.0; do not carry legacy rangePreview recipes forward.
- audit-other-events (REASONED; v9, v8): With MongoDB 9.0 and 8.0 Enterprise/Atlas auditing enabled and the filter permitting them, authentication, schema (DDL) and replica-set events are recorded independently of auditAuthorizationSuccess.
- connection-cap (REASONED; v9, v8): net.maxIncomingConnections caps simultaneous connections that mongos or mongod accepts and has no effect above the OS's configured maximum connection tracking threshold; too low a value may cause errors during normal operation. The mongod reference documents --maxConns for mongod only, saying errors will occur. Guide advice: the cap adds to the private bind, firewalls and authorization.
- connection-default (REASONED; v9, v8): At the time of writing, the MongoDB 9.0 reference marks the setting changed in 8.1, 8.0.16 and 7.0.31, and the 9.0 and 8.0 references give defaults of (RLIMIT_NOFILE / 2) * 0.8 on Linux and 1,000,000 on Windows; on Linux a value above that bound is replaced by the default.
- connection-mongos-sizing (REASONED; v9, v8): For a mongos whose client creates multiple connections and lets them time out rather than closing them, set the cap slightly above the client's maximum connections or the maximum connection-pool size.
- open-file-limits (REASONED; v9, v8): Each incoming connection uses two file descriptors and a thread. MongoDB 9.0 and 8.0 documentation recommends open-files and processes/threads limits of 64000 for mongod and mongos, warns at startup below 64000 open files, and states that low limits can lead to failed connections and loss of service.
- open-file-systemd (REASONED; v9, v8): Package-manager service files already contain the recommended limits; another systemd service sets LimitNOFILE=64000 and LimitNPROC=64000 in its Service section, and changed limits apply only after the process restarts.
- verify-connection-limits (REASONED; v9, v8): Guide advice: per running mongod and mongos, read the cap from --maxConns and the --config or -f file, and soft Max open files and Max processes from /proc/PID/limits. Unset cap, cap above (RLIMIT_NOFILE / 2) * 0.8, or a soft limit under 64000 is exposed; else fixed. A commented-out line counts as unset; unreadable input or an unrecognized form is inconclusive.
- verify-connection-cap (REASONED; v9, v8): Guide advice: in an isolated fixture with the cap N below the Linux bound, hold N + 1 mongosh sessions open; all connect without the cap and at least one must fail with it. A value above the bound is replaced by the default, so a configuration file alone does not prove enforcement.
- qe-string-preview (REASONED; docs): MongoDB 9.0 removes the prefixPreview, suffixPreview and substringPreview query types of the 8.2 and 8.3 preview; 9.0 drivers cannot query fields encrypted for that preview, so plan the documented migration before an upgrade.
- release-coverage (REASONED; docs, v9, v8): The guide covers 9.0.9 and 8.0.40, the newest 8.0 release. MongoDB calls 8.0 a major release and 8.3 a minor release; for 8.3.18, the highest 8.x release, only the bind code, release notes and alerts were read.
- fixed-releases (REASONED; docs, v9, v8): Run at least 9.0.9, 8.3.18, 8.0.40 or 7.0.50 on self-managed servers: they hold the fixes for CVE-2026-118383, -141644, -147581, -147582, -147583 and -141622 where the alerts list that line. 8.0.39 and 7.0.49 are marked Atlas Only. Guide advice: move 8.2 (no range listed, so unknown) to 8.3.18, then 9.0.9 if wanted.
- mongosh-ca (REASONED; docs): mongosh before 2.14.0 trusts certificates from recoverable intermediate CAs (CVE-2026-115930); an npm install uses the host's Node.js, which is updated separately.
- docker-nine (REASONED; docker9): The 9.0 Linux image adds auth only with both initdb credentials, adds bind_ip_all when no bind address is set, and defaults to mongod. No 9.0 Windows image was read.
- cluster-guard-condition (REASONED; fix-130169, v9): The SERVER-130169 fix changes the X.509 check that runs when a cluster extension value is set and enforceUserClusterSeparation is on, as it is unless turned off; the CVE record names no setting.
- authorization-case (REASONED; v9, v8, docs): From 9.0.0, 8.3.9, 8.2.13, 8.0.30 and 7.0.41, mongod rejects any security.authorization value other than enabled or disabled at startup; earlier releases silently ignore incorrect case and leave authorization disabled (CVE-2026-82067).
- localhost-exception-fix (REASONED; docs, v9, v8): Before 9.0.7, 8.3.16, 8.0.37 and 7.0.48 the localhost exception could give unauthorized administrative access (CVE-2026-120815, ticket of the $external fix); its text names no user condition. Guide advice: upgrade, and set enableLocalhostAuthBypass to false once an admin exists.
- x509-fixes (REASONED; docs): Before 9.0.7, 8.3.16, 8.0.37 and 7.0.48 the X.509 cluster-membership guard could fail open (CVE-2026-120807) and the macOS TLS client could skip certificate validation over IPv6 (CVE-2026-120808). Before 9.0.9, 8.3.18, 8.0.40 and 7.0.50, certificate-embedded roles bypass inherited authentication restrictions (CVE-2026-141618).
- encryption-log-fixes (REASONED; docs): CSFLE schema duplicate keys could store plaintext before 9.0.7, 8.3.16, 8.0.37 and 7.0.48 (CVE-2026-120813); query analysis could send plaintext before 9.0.9, 8.3.18, 8.0.40 and 7.0.50 (CVE-2026-141638); the mongot slow query log bypasses redactClientLogData before 9.0.9, 8.3.18 and 8.0.40 (CVE-2026-141619).

````json
{
  "schema": 1,
  "checked": "2026-12-26",
  "documentation_checked": "2026-09",
  "body_sha256": "7df01d6797cd9b0636bc693adf3ab6401cda2bbd2b0acf311592a216a88b0df3",
  "components": {
    "bind": {
      "name": "MongoDB bind source",
      "basis": "r9.0.9",
      "sources": {
        "s35fa51a43e19": "https://github.com/mongodb/mongo/blob/r9.0.9/src/mongo/db/server_options_base.cpp#L93-L100",
        "s014167534bcb": "https://github.com/mongodb/mongo/blob/r9.0.9/src/mongo/db/server_options_server_helpers.cpp#L347-L353"
      }
    },
    "bind-8": {
      "name": "MongoDB bind source",
      "basis": "r8.0.40",
      "sources": {
        "scab38b7cba10": "https://github.com/mongodb/mongo/blob/r8.0.40/src/mongo/db/server_options_base.cpp#L125-L132",
        "sf2ffd3de22b1": "https://github.com/mongodb/mongo/blob/r8.0.40/src/mongo/db/server_options_server_helpers.cpp#L404-L410"
      }
    },
    "v9": {
      "name": "MongoDB documentation",
      "basis": "9.0",
      "sources": {
        "s222c381ab565": "https://github.com/mongodb/mongo/blob/r9.0.9/src/mongo/db/auth/auth_options.idl#L25-L31",
        "s49f4b5de50a6": "https://www.mongodb.com/docs/v9.0/core/auditing/",
        "s0e5901681c1d": "https://www.mongodb.com/docs/v9.0/reference/audit-message/mongo/",
        "sc3e0cd4291ea": "https://www.mongodb.com/docs/v9.0/tutorial/configure-auditing/",
        "s424757b4d5f9": "https://www.mongodb.com/docs/v9.0/tutorial/configure-audit-filters/",
        "safb7f12ed4e2": "https://www.mongodb.com/docs/v9.0/reference/parameters/",
        "s8dbac4b45995": "https://www.mongodb.com/docs/v9.0/reference/program/mongod/",
        "sdc535b2891d0": "https://www.mongodb.com/docs/v9.0/core/security-encryption-at-rest/",
        "s2fd9750db558": "https://www.mongodb.com/docs/v9.0/reference/configuration-options/",
        "s6e12164dd2f5": "https://www.mongodb.com/docs/v9.0/tutorial/configure-encryption/",
        "s70c6d20e82a3": "https://www.mongodb.com/docs/v9.0/core/csfle/",
        "sae6d9cc57074": "https://www.mongodb.com/docs/v9.0/core/csfle/fundamentals/manual-encryption/",
        "s28d9ea9d03cc": "https://www.mongodb.com/docs/v9.0/core/csfle/fundamentals/automatic-encryption/",
        "s7bdc5ade86a4": "https://www.mongodb.com/docs/v9.0/core/csfle/reference/csfle-options-clients/",
        "sc75079c3a217": "https://www.mongodb.com/docs/v9.0/core/queryable-encryption/",
        "s64d45611477a": "https://www.mongodb.com/docs/v9.0/release-notes/7.0/",
        "s5b533fc3d59b": "https://www.mongodb.com/docs/v9.0/core/queryable-encryption/reference/limitations/",
        "s8f2ae20510ce": "https://www.mongodb.com/docs/v9.0/core/queryable-encryption/reference/qe-options-clients/",
        "s3f35baf3c56b": "https://www.mongodb.com/docs/v9.0/core/queryable-encryption/fundamentals/manual-encryption/",
        "scefc450f6568": "https://www.mongodb.com/docs/v9.0/core/queryable-encryption/reference/supported-operations/",
        "s6f04c78a445d": "https://www.mongodb.com/docs/v9.0/administration/monitoring/",
        "saa22d1fe22e1": "https://www.mongodb.com/docs/v9.0/core/csfle/fundamentals/encryption-algorithms/",
        "se21a1443d389": "https://www.mongodb.com/docs/v9.0/release-notes/8.0/",
        "sf54776c57568": "https://www.mongodb.com/docs/v9.0/release-notes/8.0-compatibility/",
        "s7f418b334e32": "https://www.mongodb.com/docs/v9.0/reference/ulimit/",
        "s5dd9eeec2329": "https://www.mongodb.com/docs/v9.0/tutorial/configure-ssl/"
      }
    },
    "v8": {
      "name": "MongoDB documentation",
      "basis": "8.0",
      "sources": {
        "s6f1f3f56616d": "https://www.mongodb.com/docs/v8.0/core/auditing/",
        "s9e86819e68db": "https://www.mongodb.com/docs/v8.0/reference/audit-message/mongo/",
        "seedf77aa3e73": "https://www.mongodb.com/docs/v8.0/tutorial/configure-auditing/",
        "s9fcdc05982a6": "https://www.mongodb.com/docs/v8.0/tutorial/configure-audit-filters/",
        "s1f3040d0fe4c": "https://www.mongodb.com/docs/v8.0/reference/parameters/",
        "s4ffa7b653364": "https://www.mongodb.com/docs/v8.0/reference/program/mongod/",
        "s3b7dabf8f41b": "https://www.mongodb.com/docs/v8.0/core/security-encryption-at-rest/",
        "see769a1a1e2b": "https://www.mongodb.com/docs/v8.0/reference/configuration-options/",
        "sf88108a9609d": "https://www.mongodb.com/docs/v8.0/tutorial/configure-encryption/",
        "sdd8ad5fe92b2": "https://www.mongodb.com/docs/v8.0/core/csfle/",
        "s23650ad42657": "https://www.mongodb.com/docs/v8.0/core/csfle/fundamentals/manual-encryption/",
        "s2a52e3acf56a": "https://www.mongodb.com/docs/v8.0/core/csfle/fundamentals/automatic-encryption/",
        "s2876af0be5e7": "https://www.mongodb.com/docs/v8.0/core/csfle/reference/csfle-options-clients/",
        "se39572dfb8ad": "https://www.mongodb.com/docs/v8.0/core/queryable-encryption/",
        "s1b94cb5e8305": "https://www.mongodb.com/docs/v8.0/release-notes/7.0/",
        "s1d229cb03243": "https://www.mongodb.com/docs/v8.0/core/queryable-encryption/reference/limitations/",
        "se55ecf8e7f85": "https://www.mongodb.com/docs/v8.0/core/queryable-encryption/reference/qe-options-clients/",
        "s47b976aa1f45": "https://www.mongodb.com/docs/v8.0/core/queryable-encryption/fundamentals/manual-encryption/",
        "sd08442f8ff38": "https://www.mongodb.com/docs/v8.0/core/queryable-encryption/reference/supported-operations/",
        "sc9621a9507cc": "https://www.mongodb.com/docs/v8.0/administration/monitoring/",
        "sb5d5b8d3dfa1": "https://www.mongodb.com/docs/v8.0/core/csfle/fundamentals/encryption-algorithms/",
        "s43213b00956d": "https://www.mongodb.com/docs/v8.0/release-notes/8.0/",
        "s09f3af996812": "https://www.mongodb.com/docs/v8.0/release-notes/8.0-compatibility/",
        "s92684a640f70": "https://www.mongodb.com/docs/v8.0/reference/ulimit/",
        "scb41ee1728ec": "https://www.mongodb.com/docs/v8.0/tutorial/configure-ssl/"
      }
    },
    "fix-130169": {
      "name": "MongoDB server fix for ticket",
      "basis": "SERVER-130169",
      "sources": {
        "sa7364b490493": "https://github.com/mongodb/mongo/commit/7b37f88ce37ea72b40b665f3cb0c021ab7e35057"
      }
    },
    "docker9": {
      "name": "Official MongoDB 9.0 Docker image",
      "basis": "81c08853947d9521436f113008e72ae9d2a481e3",
      "sources": {
        "s5ce82762becb": "https://github.com/docker-library/mongo/blob/81c08853947d9521436f113008e72ae9d2a481e3/9.0/docker-entrypoint.sh#L248-L271",
        "sc982e74c5b95": "https://github.com/docker-library/mongo/blob/81c08853947d9521436f113008e72ae9d2a481e3/9.0/docker-entrypoint.sh#L404-L413",
        "see53e42e82b5": "https://github.com/docker-library/mongo/blob/81c08853947d9521436f113008e72ae9d2a481e3/9.0/Dockerfile#L122-L125"
      }
    },
    "docker": {
      "name": "Official MongoDB Docker images",
      "basis": "0a29f3374c7fa7c38cfe280363b754f898e0a5eb",
      "sources": {
        "s9904167cc177": "https://github.com/docker-library/mongo/blob/0a29f3374c7fa7c38cfe280363b754f898e0a5eb/8.3/docker-entrypoint.sh#L4-L6",
        "s2b2b907c62f6": "https://github.com/docker-library/mongo/blob/0a29f3374c7fa7c38cfe280363b754f898e0a5eb/8.3/docker-entrypoint.sh#L247-L270",
        "s24121291cdc4": "https://github.com/docker-library/mongo/blob/0a29f3374c7fa7c38cfe280363b754f898e0a5eb/8.3/docker-entrypoint.sh#L186",
        "s1f17de6c0e57": "https://github.com/docker-library/mongo/blob/0a29f3374c7fa7c38cfe280363b754f898e0a5eb/8.3/docker-entrypoint.sh#L402-L413",
        "sec084eaf4f47": "https://github.com/docker-library/mongo/blob/0a29f3374c7fa7c38cfe280363b754f898e0a5eb/8.3/Dockerfile#L122-L125",
        "s794426369608": "https://github.com/docker-library/mongo/blob/0a29f3374c7fa7c38cfe280363b754f898e0a5eb/8.3/windows/windowsservercore-ltsc2022/Dockerfile#L67",
        "sb1af26c1c65f": "https://github.com/docker-library/mongo/blob/0a29f3374c7fa7c38cfe280363b754f898e0a5eb/8.3/docker-entrypoint.sh#L71-L87"
      }
    },
    "docs": {
      "name": "MongoDB documentation",
      "basis": "unknown",
      "sources": {
        "s688e372a556e": "https://www.cve.org/CVERecord?id=CVE-2026-115930",
        "s9a6ed5848d56": "https://www.mongodb.com/docs/manual/core/queryable-encryption/install-library/",
        "sd6874b60c600": "https://www.mongodb.com/docs/manual/core/localhost-exception/",
        "s8c3f376f412d": "https://www.mongodb.com/docs/manual/administration/security-checklist/",
        "sc8c1c4250459": "https://www.mongodb.com/legal/support-policy/lifecycles",
        "see7bce37d0f5": "https://www.mongodb.com/docs/manual/tutorial/enable-authentication/",
        "s22791f6f25b1": "https://www.mongodb.com/docs/manual/reference/configuration-options/",
        "s1f0c41f45f41": "https://www.mongodb.com/docs/manual/reference/program/mongod/",
        "sa7d56fbc7a01": "https://www.mongodb.com/docs/manual/reference/program/mongos/",
        "s5a6380eab815": "https://www.mongodb.com/docs/manual/reference/method/db.auth/",
        "sc1181cf8dff3": "https://www.mongodb.com/docs/manual/reference/method/db.createuser/",
        "s80531f5cd47d": "https://www.mongodb.com/docs/manual/reference/method/db.createrole/",
        "sbe43794c8d1c": "https://www.mongodb.com/docs/manual/reference/privilege-actions/",
        "sfb89d8101c88": "https://www.mongodb.com/docs/compass/connect/required-access/",
        "sa8e4a8275384": "https://www.mongodb.com/docs/manual/reference/command/create/",
        "s6a592c920ac2": "https://www.mongodb.com/docs/manual/reference/method/db.updateuser/",
        "sa9e55b825b2a": "https://www.mongodb.com/docs/manual/tutorial/configure-ssl/",
        "sb527c92150ce": "https://www.mongodb.com/docs/manual/core/security-internal-authentication/",
        "s2862bf749970": "https://www.mongodb.com/docs/manual/tutorial/configure-x509-member-authentication/",
        "s2093f0ae077e": "https://www.mongodb.com/docs/manual/tutorial/enforce-keyfile-access-control-in-existing-replica-set/",
        "s85f35d70e6ed": "https://www.mongodb.com/docs/manual/tutorial/configure-x509-client-authentication/",
        "s0b650ef2f8d8": "https://www.mongodb.com/docs/manual/core/security-x.509/",
        "s48d0e6640a2c": "https://www.mongodb.com/docs/manual/reference/connection-string-options/",
        "seee0e2f961d6": "https://www.mongodb.com/docs/manual/reference/command/ping/",
        "s6eb89ab49dad": "https://www.mongodb.com/docs/manual/reference/command/connectionstatus/",
        "sb59a2357999d": "https://www.mongodb.com/docs/manual/reference/command/find/",
        "s4012eeed7cf2": "https://www.mongodb.com/docs/manual/reference/command/insert/",
        "s051aa306cd4c": "https://www.mongodb.com/docs/manual/reference/command/update/",
        "s181c6bd1f977": "https://www.mongodb.com/docs/manual/reference/command/delete/",
        "s9a8c112b4424": "https://www.mongodb.com/docs/manual/reference/error-codes/",
        "s6fe5567c6b9f": "https://www.mongodb.com/docs/manual/reference/command/listdatabases/",
        "sc4c49175cea4": "https://www.mongodb.com/docs/manual/reference/command/replsetgetstatus/",
        "s2efc4960f9f5": "https://www.mongodb.com/resources/products/alerts",
        "sef76e19bb7c9": "https://www.mongodb.com/docs/manual/release-notes/9.0/",
        "s7de19e7e19e5": "https://www.mongodb.com/docs/manual/release-notes/8.3/",
        "s73d5c2f57a1f": "https://www.mongodb.com/docs/manual/release-notes/9.0-compatibility/"
      }
    },
    "shell": {
      "name": "mongosh documentation",
      "basis": "unknown",
      "sources": {
        "s5ed633d4d270": "https://www.mongodb.com/docs/mongodb-shell/reference/options/"
      }
    },
    "bash": {
      "name": "Bash documentation",
      "basis": "unknown",
      "sources": {
        "sa2bb528509ad": "https://www.gnu.org/software/bash/manual/html_node/Bourne-Shell-Builtins.html",
        "s9900e479e21e": "https://www.gnu.org/software/bash/manual/bash.html"
      }
    }
  },
  "claims": {
    "lifecycle": {"text": "Use supported releases and security patches; 4.2 reached end of life on April 30, 2023. Examples use tls options rather than older ssl names.", "components": ["docs"], "sources": ["docs:sc8c1c4250459", "docs:s22791f6f25b1"], "status": "REASONED"},
    "private-listener": {"text": "Configure port 27017 and loopback bindIp; widen only to required private addresses with firewall restrictions.", "components": ["docs"], "sources": ["docs:s22791f6f25b1", "docs:s8c3f376f412d"], "status": "REASONED"},
    "authorization": {"text": "Enable security.authorization on mongod; a reachable listener with authorization off exposes data.", "components": ["docs"], "sources": ["docs:see7bce37d0f5", "docs:s22791f6f25b1", "docs:s1f0c41f45f41"], "status": "REASONED"},
    "docker-bind": {"text": "Linux 7.0, 8.0 and 8.3 images default to mongod and add --bind_ip_all unless arguments or a --config file set binding; a bind only in a -f file does not stop the addition.", "components": ["docker"], "sources": ["docker:s9904167cc177", "docker:s24121291cdc4", "docker:s1f17de6c0e57", "docker:sec084eaf4f47"], "status": "REASONED"},
    "docker-auth": {"text": "Linux entrypoint adds --auth only with both root credential variables or their _FILE forms; one alone exits. With neither credential nor explicit authorization/internal-authentication settings, authorization is off.", "components": ["docker", "docs"], "sources": ["docker:s2b2b907c62f6", "docs:s22791f6f25b1", "docs:s1f0c41f45f41", "docker:sb1af26c1c65f"], "status": "REASONED"},
    "wildcard-ipv6": {"text": "--bind_ip_all listens on all IPv4 addresses; IPv6 is added only when net.ipv6 is true through --ipv6 or configuration.", "components": ["bind", "bind-8"], "sources": ["bind:s35fa51a43e19", "bind:s014167534bcb", "bind-8:scab38b7cba10", "bind-8:sf2ffd3de22b1"], "status": "REASONED"},
    "docker-windows": {"text": "Windows images run mongod --bind_ip_all without the Linux entrypoint; root credential variables do not enable authorization.", "components": ["docker"], "sources": ["docker:s794426369608"], "status": "REASONED"},
    "config-startup": {"text": "mongod reads a configuration file only through --config or -f; mounting alone is insufficient. Supply --config for the image bind check, use required container addresses, and publish privately.", "components": ["docs", "docker"], "sources": ["docs:s22791f6f25b1", "docker:s24121291cdc4", "docker:s1f17de6c0e57", "docs:s8c3f376f412d"], "status": "REASONED"},
    "bootstrap": {"text": "On loopback, the localhost exception permits the first admin only with no existing users or roles; it is not recovery. Create the SCRAM-SHA-256 userAdminAnyDatabase user, then authenticate the current shell.", "components": ["docs"], "sources": ["docs:see7bce37d0f5", "docs:sc1181cf8dff3", "docs:s5a6380eab815"], "status": "REASONED"},
    "credential-transport": {"text": "passwordPrompt() avoids password command text but does not encrypt createUser transport; reconnect as admin over TLS before creating application users.", "components": ["docs"], "sources": ["docs:sc1181cf8dff3", "docs:sa9e55b825b2a"], "status": "REASONED"},
    "application-identity": {"text": "Use a separate application identity; its creation database is its authentication database. read is database-wide; readWrite includes collection and index management permissions.", "components": ["docs"], "sources": ["docs:sc1181cf8dff3", "docs:sfb89d8101c88", "docs:s8c3f376f412d"], "status": "REASONED"},
    "collection-role": {"text": "The custom role grants find, insert and update on one collection, with no deletion, collection dropping or index management; insert still permits creating that named non-capped collection.", "components": ["docs"], "sources": ["docs:s80531f5cd47d", "docs:sbe43794c8d1c", "docs:sa8e4a8275384"], "status": "REASONED"},
    "role-scope": {"text": "createRole requires privileges and roles; a role outside admin can grant and inherit only within its database. Use a separate deployment identity for provisioning.", "components": ["docs"], "sources": ["docs:s80531f5cd47d", "docs:sbe43794c8d1c"], "status": "REASONED"},
    "scram-user-default": {"text": "Omitting user mechanisms normally creates both SCRAM-SHA-1 and SCRAM-SHA-256 credentials; the example explicitly restricts the user to SCRAM-SHA-256.", "components": ["docs"], "sources": ["docs:sc1181cf8dff3"], "status": "REASONED"},
    "scram-negotiation": {"text": "Omitting authMechanism permits fallback from SCRAM-SHA-256 to SCRAM-SHA-1; explicitly select SCRAM-SHA-256 and check driver compatibility.", "components": ["docs"], "sources": ["docs:s48d0e6640a2c"], "status": "REASONED"},
    "client-source": {"text": "authenticationRestrictions.clientSource checks the source MongoDB sees, including NAT or proxy effects; it restricts authentication, not TCP reachability.", "components": ["docs"], "sources": ["docs:s6a592c920ac2"], "status": "REASONED"},
    "server-address": {"text": "authenticationRestrictions.serverAddress checks the accepting listener address; include required alternate and failover paths. Preserve recovery access because incompatible inherited restrictions can prevent login.", "components": ["docs"], "sources": ["docs:s6a592c920ac2"], "status": "REASONED"},
    "human-mfa": {"text": "Community supports SCRAM and x.509, without a wire-protocol TOTP dialogue; a machine certificate is not human MFA. Protect human host and admin-UI paths with MFA.", "components": ["docs"], "sources": ["docs:s8c3f376f412d", "docs:s0b650ef2f8d8"], "status": "REASONED"},
    "pem-file": {"text": "Initial PEM creation uses an unused path in a protected directory, umask 077, noclobber, service-account ownership and mode 600; this is not a rotation procedure.", "components": ["bash", "docs"], "sources": ["bash:sa2bb528509ad", "bash:s9900e479e21e", "docs:sa9e55b825b2a"], "status": "REASONED"},
    "tls-server": {"text": "Merge requireTLS, certificateKeyFile and CAFile into the existing net mapping; SANs must cover client hostnames. Restart the configured service and confirm TLS before widening access.", "components": ["docs"], "sources": ["docs:s22791f6f25b1", "docs:sa9e55b825b2a"], "status": "REASONED"},
    "tls-mixed-modes": {"text": "allowTLS and preferTLS accept plaintext and TLS; use them only for transition and finish with requireTLS.", "components": ["docs"], "sources": ["docs:s22791f6f25b1"], "status": "REASONED"},
    "tls-client-certificates": {"text": "With the shown CA configuration, certificates are required unless allowConnectionsWithoutCertificates is true; presented certificates are still validated. False also requires SCRAM clients to present certificates and does not assign roles.", "components": ["docs"], "sources": ["docs:sa9e55b825b2a"], "status": "REASONED"},
    "mongot": {"text": "The MongoDB 9.0 TLS page requires allowConnectionsWithoutCertificates: true for mongot, and the 8.0 page does not mention mongot; check topology before requiring certificates.", "components": ["v9", "v8"], "sources": ["v9:s5dd9eeec2329", "v8:scb41ee1728ec"], "status": "REASONED"},
    "membership-x509": {"text": "Configure internal authentication on every member, config server and router. Production x.509 membership uses clusterAuthMode: x509 and a protected clusterFile for outgoing authentication, retaining TLS.", "components": ["docs"], "sources": ["docs:sb527c92150ce", "docs:s2862bf749970"], "status": "REASONED"},
    "membership-certificates": {"text": "Default x.509 membership needs matching O, OU and DC attributes with at least one populated, a common CA and matching SANs; EKU, if present, must cover serverAuth/clientAuth as used. Separate application membership attributes.", "components": ["docs"], "sources": ["docs:sb527c92150ce", "docs:s2862bf749970"], "status": "REASONED"},
    "membership-keyfile": {"text": "The alternative generates one shared key with openssl rand -base64 756, service-account ownership and mode 400; securely distribute it to all members and routers, set keyFile and clusterAuthMode: keyFile, and retain TLS.", "components": ["docs", "bash"], "sources": ["docs:s2093f0ae077e", "bash:sa2bb528509ad", "bash:s9900e479e21e"], "status": "REASONED"},
    "keyfile-rotation": {"text": "Unix keyfiles require no group/world permissions and service-account readability; multiple rotation keys are allowed but every member must share a common key.", "components": ["docs"], "sources": ["docs:s2093f0ae077e"], "status": "REASONED"},
    "transition-auth": {"text": "transitionToAuth: true permits unauthenticated operations without enforcing user access controls; keep it false in the final state and use vendor procedures for existing-cluster migration.", "components": ["docs"], "sources": ["docs:s22791f6f25b1", "docs:s2093f0ae077e"], "status": "REASONED"},
    "mongos-access-control": {"text": "Keep authorization enabled on mongod; security.authorization is unavailable on mongos, where internal authentication enables client access control.", "components": ["docs"], "sources": ["docs:s1f0c41f45f41", "docs:sa7d56fbc7a01", "docs:s2093f0ae077e"], "status": "REASONED"},
    "member-source": {"text": "clusterIpSourceAllowlist, introduced in 5.0, restricts internal authentication only when authentication is enabled; include every member/router source after NAT. It does not restrict application accounts or TCP reachability.", "components": ["docs"], "sources": ["docs:s22791f6f25b1"], "status": "REASONED"},
    "scram-client": {"text": "mongosh selects the user creation database and SCRAM-SHA-256 over TLS on 27017; final --password prompts without placing the password in argv.", "components": ["shell"], "sources": ["shell:s5ed633d4d270"], "status": "REASONED"},
    "driver-tls": {"text": "Enable driver TLS and CA trust with certificate and hostname validation; tlsCAFile is not supported by every driver. Do not ship tlsAllowInvalidCertificates.", "components": ["docs"], "sources": ["docs:s48d0e6640a2c"], "status": "REASONED"},
    "x509-identity": {"text": "Register the exact RFC2253 subject in $external with the application role and use MONGODB-X509; without a username mongosh uses the certificate subject. TLS validation alone does not authenticate a MongoDB user.", "components": ["docs", "shell"], "sources": ["docs:s85f35d70e6ed", "shell:s5ed633d4d270"], "status": "REASONED"},
    "x509-client-certificate": {"text": "Application certificates must be current, satisfy CA requirements and contain digitalSignature and clientAuth; keep subjects and membership attributes separate from server/member certificates to avoid internal privileges.", "components": ["docs"], "sources": ["docs:s0b650ef2f8d8"], "status": "REASONED"},
    "x509-source": {"text": "Apply source restrictions separately to the $external subject; restrictions on a SCRAM identity do not transfer to the certificate identity.", "components": ["docs"], "sources": ["docs:s6a592c920ac2", "docs:s85f35d70e6ed"], "status": "REASONED"},
    "local-guards": {"text": "Recorded local placeholder and JavaScript guard tests rejected invalid inputs before database access; shell argument tracing did not verify MongoDB behavior. Tool versions are unrecorded. The shell guard tests covered an earlier form whose refusals exited with status 1; the current form was not re-run.", "components": ["bash", "docs"], "sources": ["bash:s9900e479e21e", "docs:sb59a2357999d"], "status": "DEMONSTRATED", "evidence": "Placeholder tests rejected unchanged tokens, embedded `REPLACE_WITH_` values, angle brackets, empty values, example hosts, shortened assignments, an omitted assignment with ordinary inherited arguments, and a wrong argument count under a modified `IFS`. The JavaScript probe guards also rejected unchanged placeholders before database access."},
    "verify-listeners": {"text": "Guide advice: inspect all database/router listeners and configured ports. Unintended wildcard/public binds are exposed. Private binds require separate firewall checks; the recorded netlink refusal establishes nothing about listeners.", "components": ["docs"], "sources": ["docs:s8c3f376f412d", "docs:s22791f6f25b1"], "status": "REASONED", "verify": [1]},
    "verify-dispatch": {"text": "Guide advice: use the whole guarded six-value connection block, real certificate hostname and application PEM. --norc prevents shell startup authentication. Guards assume normal Bash builtins and cannot distinguish inherited exact marker/count arguments.", "components": ["shell", "bash"], "sources": ["shell:s5ed633d4d270", "bash:s9900e479e21e"], "status": "REASONED", "verify": [2]},
    "verify-plaintext": {"text": "Plaintext ping succeeds when plaintext is accepted and must fail under requireTLS while a same-endpoint authenticated TLS control succeeds; timeout/refusal alone is inconclusive and ping does not prove authorization.", "components": ["docs", "shell"], "sources": ["docs:s22791f6f25b1", "docs:seee0e2f961d6", "shell:s5ed633d4d270"], "status": "REASONED", "verify": [2]},
    "verify-anonymous": {"text": "With a valid client certificate but no authenticated MongoDB identity, an existing collection read succeeds with authorization off and fails Unauthorized (13) with it on. Guide advice: pair with an authenticated read and inspect connectionStatus.", "components": ["docs", "shell"], "sources": ["docs:s6eb89ab49dad", "docs:sb59a2357999d", "docs:sbe43794c8d1c", "docs:s9a8c112b4424", "shell:s5ed633d4d270"], "status": "REASONED", "verify": [2]},
    "verify-listdatabases": {"text": "listDatabases depends on privileges and authorizedDatabases and cannot prove collection authorization; empty output, timeout or unrelated errors are not authorization denials.", "components": ["docs"], "sources": ["docs:s6fe5567c6b9f", "docs:s9a8c112b4424"], "status": "REASONED"},
    "verify-role-allow": {"text": "Guide advice: in a disposable fixture, the application role must insert, update and read its own probe document; check result counts and contents with fresh IDs and valid documents.", "components": ["docs", "shell"], "sources": ["docs:sb59a2357999d", "docs:s4012eeed7cf2", "docs:s051aa306cd4c", "docs:sbe43794c8d1c", "shell:s5ed633d4d270"], "status": "REASONED", "verify": [2]},
    "verify-role-read-denial": {"text": "The application role must deny reads of an unrelated existing collection with Unauthorized (13); database-wide readWrite is the exposed comparison.", "components": ["docs", "shell"], "sources": ["docs:sb59a2357999d", "docs:sbe43794c8d1c", "docs:sfb89d8101c88", "docs:s9a8c112b4424", "shell:s5ed633d4d270"], "status": "REASONED", "verify": [2]},
    "verify-role-insert-denial": {"text": "The application role must deny inserts into the unrelated collection with Unauthorized (13); database-wide readWrite permits them. Guide advice: test each denial separately. The script stops at its first unexpected result.", "components": ["docs", "shell"], "sources": ["docs:s4012eeed7cf2", "docs:sbe43794c8d1c", "docs:sfb89d8101c88", "docs:s9a8c112b4424", "shell:s5ed633d4d270"], "status": "REASONED", "verify": [2]},
    "verify-role-delete-denial": {"text": "The application role must deny deletion from its own collection with Unauthorized (13); database-wide readWrite permits it. The deployment identity cleans up probe documents afterward.", "components": ["docs", "shell"], "sources": ["docs:s181c6bd1f977", "docs:sbe43794c8d1c", "docs:sfb89d8101c88", "docs:s9a8c112b4424", "shell:s5ed633d4d270"], "status": "REASONED", "verify": [2]},
    "verify-client-source": {"text": "With TLS reachability proven from both sources, valid credentials work from both before restriction; afterward only the permitted source authenticates and reads. TLS failures/timeouts do not prove clientSource enforcement.", "components": ["docs", "shell"], "sources": ["docs:s6a592c920ac2", "docs:s6eb89ab49dad", "shell:s5ed633d4d270"], "status": "REASONED", "verify": [2]},
    "verify-server-address": {"text": "Guide advice: hold source, credentials and client certificate constant. Both reachable listener addresses authenticate before serverAddress restriction, then only the allowed listener does. Permitted-listener tests alone cannot detect an omitted restriction.", "components": ["docs", "shell"], "sources": ["docs:s6a592c920ac2", "docs:s6eb89ab49dad", "shell:s5ed633d4d270"], "status": "REASONED", "verify": [2]},
    "verify-x509": {"text": "Guide advice: the same trusted non-member certificate must fail x.509 authentication before subject registration and succeed afterward with only assigned roles; inspect the exact $external identity and repeat role checks.", "components": ["docs", "shell"], "sources": ["docs:s85f35d70e6ed", "docs:s0b650ef2f8d8", "docs:s6eb89ab49dad", "shell:s5ed633d4d270"], "status": "REASONED", "verify": [2]},
    "verify-missing-certificate": {"text": "Certificate-less TLS ping can succeed when allowConnectionsWithoutCertificates is true. Guide advice: false must reject it while a registered-certificate control succeeds. Guide advice: repeat anonymous collection access with a valid certificate to test authorization separately.", "components": ["docs", "shell"], "sources": ["docs:sa9e55b825b2a", "docs:seee0e2f961d6", "docs:s85f35d70e6ed", "shell:s5ed633d4d270"], "status": "REASONED", "verify": [2]},
    "verify-membership": {"text": "Guide advice: in an isolated cluster compare valid and invalid membership credentials; correlate replSetGetStatus with explicit authentication failures, since unhealthy members alone do not prove enforcement. Guide advice: include router/shard/config-server paths.", "components": ["docs"], "sources": ["docs:sb527c92150ce", "docs:sc4c49175cea4"], "status": "REASONED"},
    "verify-member-source": {"text": "Guide advice: compare permitted and excluded member source addresses against an isolated deployment lacking clusterIpSourceAllowlist; hold application TLS constant and correlate member health with authentication failures.", "components": ["docs"], "sources": ["docs:s22791f6f25b1", "docs:sc4c49175cea4"], "status": "REASONED"},
    "verify-audit-destination": {"text": "Without a destination no audit records appear. Guide advice: with one, correlate failed authentication and collection-creation records with identity, operation and time. A file alone does not prove coverage; an authentication-only filter excludes other events.", "components": ["v9", "v8"], "sources": ["v9:s49f4b5de50a6", "v9:s0e5901681c1d", "v9:s424757b4d5f9", "v8:s6f1f3f56616d", "v8:s9e86819e68db", "v8:s9fcdc05982a6"], "status": "REASONED"},
    "verify-audit-authorization": {"text": "The unauthorized read produces failed authCheck result 13 regardless of auditAuthorizationSuccess; the permitted read produces successful authCheck only when true. Inspect getParameter and compare off/on, accounting for performance cost.", "components": ["v9", "v8"], "sources": ["v9:s0e5901681c1d", "v9:safb7f12ed4e2", "v8:s9e86819e68db", "v8:s1f3040d0fe4c"], "status": "REASONED"},
    "verify-redaction": {"text": "Guide advice: at verbosity 1, compare a logged canary with redaction off/on. The matching entry remains while values become ### and metadata remains. A missing entry is inconclusive. Guide advice: restore prior verbosity.", "components": ["v9", "v8"], "sources": ["v9:safb7f12ed4e2", "v9:s6f04c78a445d", "v8:s1f3040d0fe4c", "v8:sc9621a9507cc"], "status": "REASONED"},
    "verify-storage": {"text": "Disposable encrypted data copies require the correct key configuration and a working reader; an unencrypted fixture reopens without a key. Inspect key-manager initialization; a missing key or wrong KMIP identity prevents startup, and strings cannot prove encryption.", "components": ["v9", "v8"], "sources": ["v9:sdc535b2891d0", "v9:s6e12164dd2f5", "v8:s3b7dabf8f41b", "v8:sf88108a9609d"], "status": "REASONED", "verify": [3]},
    "verify-csfle": {"text": "Guide advice: use separate clients to compare plaintext and encrypted field bytes by retained _id. A key-authorized client recovers the value. Community explicitly encrypts before writing; the automatic-encryption client silently decrypts and cannot serve as the exposed control.", "components": ["v9", "v8"], "sources": ["v9:s70c6d20e82a3", "v9:sae6d9cc57074", "v9:s7bdc5ade86a4", "v8:sdd8ad5fe92b2", "v8:s23650ad42657", "v8:s2876af0be5e7"], "status": "REASONED"},
    "verify-csfle-schema": {"text": "A plaintext write to a server-side $jsonSchema requiring encryption is rejected; denied reads alone do not demonstrate field encryption.", "components": ["v9", "v8"], "sources": ["v9:s28d9ea9d03cc", "v9:s7bdc5ade86a4", "v8:s2a52e3acf56a", "v8:s2876af0be5e7"], "status": "REASONED"},
    "verify-qe-ciphertext": {"text": "Guide advice: compare ordinary and encryptedFields collections through distinct clients: plaintext versus ciphertext without decryption, original value with keys. Community encrypts explicitly. Reject plaintext writes to declared encrypted fields.", "components": ["v9", "v8"], "sources": ["v9:sc75079c3a217", "v9:s5b533fc3d59b", "v9:s3f35baf3c56b", "v8:se39572dfb8ad", "v8:s1d229cb03243", "v8:s47b976aa1f45"], "status": "REASONED"},
    "verify-qe-equality": {"text": "An encryptedFields field without queryType is encrypted but not queryable. Guide advice: set equality on the encrypted string field and confirm the configured client matches an encrypted equality query.", "components": ["v9", "v8"], "sources": ["v9:sc75079c3a217", "v9:scefc450f6568", "v8:se39572dfb8ad", "v8:sd08442f8ff38"], "status": "REASONED"},
    "verify-qe-range": {"text": "Test range separately with queryType: range on int, long, double, decimal or date, not a string, and documents inside/outside the interval; missing results or connection errors do not establish confidentiality.", "components": ["v9", "v8"], "sources": ["v9:scefc450f6568", "v8:sd08442f8ff38"], "status": "REASONED"},
    "audit-destination": {"text": "Enterprise auditing covers mongod and mongos; Community has no equivalent and diagnostic logs are not a substitute. Configure a destination on every process; the example selects a JSON file.", "components": ["v9", "v8"], "sources": ["v9:s49f4b5de50a6", "v9:sc3e0cd4291ea", "v8:s6f1f3f56616d", "v8:seedf77aa3e73"], "status": "REASONED"},
    "audit-write": {"text": "A failed audit write can terminate the process; validate that the destination is writable.", "components": ["v9", "v8"], "sources": ["v9:s49f4b5de50a6", "v9:sc3e0cd4291ea", "v8:s6f1f3f56616d", "v8:seedf77aa3e73"], "status": "REASONED"},
    "audit-filter": {"text": "Omitting auditLog.filter permits all auditable event types, but successful authCheck events still require auditAuthorizationSuccess: true; an authenticate-only filter excludes other event types.", "components": ["v9", "v8"], "sources": ["v9:s424757b4d5f9", "v9:safb7f12ed4e2", "v8:s9fcdc05982a6", "v8:s1f3040d0fe4c"], "status": "REASONED"},
    "audit-success-default": {"text": "In MongoDB 9.0 and 8.0, auditAuthorizationSuccess defaults false, so authCheck records only authorization failures; enabling it adds successful checks at a performance cost. With runtime audit configuration enabled, the server fails to start if the parameter is in the configuration file.", "components": ["v9", "v8"], "sources": ["v9:safb7f12ed4e2", "v9:s0e5901681c1d", "v8:s1f3040d0fe4c", "v8:s9e86819e68db"], "status": "REASONED"},
    "diagnostic-redaction": {"text": "Enterprise-only redactClientLogData uses a startup flag or security.redactClientLogData; document values become ### while metadata remains. Its documented scope is diagnostic logs, not audit logs. MongoDB advises using it with TLS and storage encryption.", "components": ["v9", "v8"], "sources": ["v9:safb7f12ed4e2", "v9:s8dbac4b45995", "v9:s6f04c78a445d", "v8:s1f3040d0fe4c", "v8:s4ffa7b653364", "v8:sc9621a9507cc"], "status": "REASONED"},
    "storage-encryption": {"text": "Enterprise 3.2 introduced native WiredTiger encryption; Community depends on host/filesystem encryption. security.enableEncryption defaults false.", "components": ["v9", "v8"], "sources": ["v9:sdc535b2891d0", "v9:s2fd9750db558", "v8:s3b7dabf8f41b", "v8:see769a1a1e2b"], "status": "REASONED"},
    "storage-migration": {"text": "Native encryption does not encrypt existing data in place; use a fresh member and initial sync or the documented migration.", "components": ["v9", "v8"], "sources": ["v9:sdc535b2891d0", "v9:s6e12164dd2f5", "v8:s3b7dabf8f41b", "v8:sf88108a9609d"], "status": "REASONED"},
    "storage-local-key": {"text": "security.encryptionKeyFile supplies the storage master key, unrelated to membership keyFile; local key management does not support rotation.", "components": ["v9", "v8"], "sources": ["v9:s2fd9750db558", "v9:s6e12164dd2f5", "v8:see769a1a1e2b", "v8:sf88108a9609d"], "status": "REASONED"},
    "storage-kmip": {"text": "Prefer KMIP to a local key file; retain enableEncryption and configure serverName, port 5696, serverCAFile and clientCertificateFile containing the client certificate and private key.", "components": ["v9", "v8"], "sources": ["v9:sdc535b2891d0", "v9:s2fd9750db558", "v9:s6e12164dd2f5", "v8:s3b7dabf8f41b", "v8:see769a1a1e2b", "v8:sf88108a9609d"], "status": "REASONED"},
    "storage-key-identifier": {"text": "Set security.kmip.keyIdentifier only to adopt an existing key when first enabling encryption; otherwise MongoDB requests a new key.", "components": ["v9", "v8"], "sources": ["v9:s6e12164dd2f5", "v8:sf88108a9609d"], "status": "REASONED"},
    "csfle-editions": {"text": "CSFLE encrypts fields in the driver before the server, with no mongod switch; explicit encryption and automatic decryption work in Community, while automatic encryption requires Enterprise or Atlas.", "components": ["v9", "v8"], "sources": ["v9:s70c6d20e82a3", "v9:sae6d9cc57074", "v8:sdd8ad5fe92b2", "v8:s23650ad42657"], "status": "REASONED"},
    "csfle-schema": {"text": "Automatic CSFLE autoEncryption names the key vault, KMS providers and local schemaMap; relying only on a server-fetched schema lets a compromised server induce plaintext writes.", "components": ["v9", "v8"], "sources": ["v9:s28d9ea9d03cc", "v9:s7bdc5ade86a4", "v8:s2a52e3acf56a", "v8:s2876af0be5e7"], "status": "REASONED"},
    "csfle-explicit": {"text": "Community explicit CSFLE sets bypassAutoEncryption: true and calls ClientEncryption.encrypt() before writing and for query values; keep master-key access separate from database access.", "components": ["v9", "v8"], "sources": ["v9:sae6d9cc57074", "v9:s7bdc5ade86a4", "v8:s23650ad42657", "v8:s2876af0be5e7"], "status": "REASONED"},
    "csfle-algorithms": {"text": "Randomized encryption does not support equality matching; deterministic encryption does but reveals equal stored values. A server-side $jsonSchema can reject plaintext writes.", "components": ["v9", "v8"], "sources": ["v9:saa22d1fe22e1", "v9:s28d9ea9d03cc", "v8:sb5d5b8d3dfa1", "v8:s2a52e3acf56a"], "status": "REASONED"},
    "qe-releases": {"text": "QE equality queries became GA in 7.0, range queries in 8.0 and prefix, suffix and substring queries on string fields in 9.0; the incompatible 6.0 public preview is not a production baseline.", "components": ["v9", "v8", "docs"], "sources": ["v9:s64d45611477a", "v9:se21a1443d389", "v9:s5b533fc3d59b", "v8:s1b94cb5e8305", "v8:s43213b00956d", "v8:s1d229cb03243", "docs:sef76e19bb7c9"], "status": "REASONED"},
    "qe-editions": {"text": "QE encrypts fields in the driver for supported ciphertext queries; automatic encryption requires Enterprise or Atlas, while Community supports explicit encryption and automatic decryption.", "components": ["v9", "v8"], "sources": ["v9:sc75079c3a217", "v9:s3f35baf3c56b", "v8:se39572dfb8ad", "v8:s47b976aa1f45"], "status": "REASONED"},
    "qe-collection": {"text": "QE requires a new encryptedFields collection, cannot be enabled in place, and cannot share a collection with CSFLE.", "components": ["v9", "v8"], "sources": ["v9:s5b533fc3d59b", "v8:s1d229cb03243"], "status": "REASONED"},
    "qe-client": {"text": "Automatic QE uses autoEncryption with key-vault namespace, KMS providers and local encryptedFieldsMap; Community explicit QE uses bypassQueryAnalysis: true and ClientEncryption.", "components": ["v9", "v8"], "sources": ["v9:s8f2ae20510ce", "v9:s3f35baf3c56b", "v8:se55ecf8e7f85", "v8:s47b976aa1f45"], "status": "REASONED"},
    "qe-topology": {"text": "QE supports replica sets and sharded clusters, not standalone servers.", "components": ["v9", "v8"], "sources": ["v9:s5b533fc3d59b", "v8:s1d229cb03243"], "status": "REASONED"},
    "qe-range-preview": {"text": "rangePreview was removed in 8.0; do not carry legacy rangePreview recipes forward.", "components": ["v9", "v8"], "sources": ["v9:sf54776c57568", "v8:s09f3af996812"], "status": "REASONED"},
    "audit-other-events": {"text": "With MongoDB 9.0 and 8.0 Enterprise/Atlas auditing enabled and the filter permitting them, authentication, schema (DDL) and replica-set events are recorded independently of auditAuthorizationSuccess.", "components": ["v9", "v8"], "sources": ["v9:s49f4b5de50a6", "v9:s0e5901681c1d", "v9:safb7f12ed4e2", "v8:s6f1f3f56616d", "v8:s9e86819e68db", "v8:s1f3040d0fe4c"], "status": "REASONED"},
    "connection-cap": {"text": "net.maxIncomingConnections caps simultaneous connections that mongos or mongod accepts and has no effect above the OS's configured maximum connection tracking threshold; too low a value may cause errors during normal operation. The mongod reference documents --maxConns for mongod only, saying errors will occur. Guide advice: the cap adds to the private bind, firewalls and authorization.", "components": ["v9", "v8"], "sources": ["v9:s2fd9750db558", "v9:s8dbac4b45995", "v8:see769a1a1e2b", "v8:s4ffa7b653364"], "status": "REASONED"},
    "connection-default": {"text": "At the time of writing, the MongoDB 9.0 reference marks the setting changed in 8.1, 8.0.16 and 7.0.31, and the 9.0 and 8.0 references give defaults of (RLIMIT_NOFILE / 2) * 0.8 on Linux and 1,000,000 on Windows; on Linux a value above that bound is replaced by the default.", "components": ["v9", "v8"], "sources": ["v9:s2fd9750db558", "v8:see769a1a1e2b"], "status": "REASONED"},
    "connection-mongos-sizing": {"text": "For a mongos whose client creates multiple connections and lets them time out rather than closing them, set the cap slightly above the client's maximum connections or the maximum connection-pool size.", "components": ["v9", "v8"], "sources": ["v9:s2fd9750db558", "v8:see769a1a1e2b"], "status": "REASONED"},
    "open-file-limits": {"text": "Each incoming connection uses two file descriptors and a thread. MongoDB 9.0 and 8.0 documentation recommends open-files and processes/threads limits of 64000 for mongod and mongos, warns at startup below 64000 open files, and states that low limits can lead to failed connections and loss of service.", "components": ["v9", "v8"], "sources": ["v9:s7f418b334e32", "v8:s92684a640f70"], "status": "REASONED"},
    "open-file-systemd": {"text": "Package-manager service files already contain the recommended limits; another systemd service sets LimitNOFILE=64000 and LimitNPROC=64000 in its Service section, and changed limits apply only after the process restarts.", "components": ["v9", "v8"], "sources": ["v9:s7f418b334e32", "v8:s92684a640f70"], "status": "REASONED"},
    "verify-connection-limits": {"text": "Guide advice: per running mongod and mongos, read the cap from --maxConns and the --config or -f file, and soft Max open files and Max processes from /proc/PID/limits. Unset cap, cap above (RLIMIT_NOFILE / 2) * 0.8, or a soft limit under 64000 is exposed; else fixed. A commented-out line counts as unset; unreadable input or an unrecognized form is inconclusive.", "components": ["v9", "v8"], "sources": ["v9:s2fd9750db558", "v9:s8dbac4b45995", "v9:s7f418b334e32", "v8:see769a1a1e2b", "v8:s4ffa7b653364", "v8:s92684a640f70"], "status": "REASONED", "verify": [4]},
    "verify-connection-cap": {"text": "Guide advice: in an isolated fixture with the cap N below the Linux bound, hold N + 1 mongosh sessions open; all connect without the cap and at least one must fail with it. A value above the bound is replaced by the default, so a configuration file alone does not prove enforcement.", "components": ["v9", "v8"], "sources": ["v9:s2fd9750db558", "v8:see769a1a1e2b"], "status": "REASONED"},
    "qe-string-preview": {"text": "MongoDB 9.0 removes the prefixPreview, suffixPreview and substringPreview query types of the 8.2 and 8.3 preview; 9.0 drivers cannot query fields encrypted for that preview, so plan the documented migration before an upgrade.", "components": ["docs"], "sources": ["docs:s73d5c2f57a1f"], "status": "REASONED"},
    "release-coverage": {"text": "The guide covers 9.0.9 and 8.0.40, the newest 8.0 release. MongoDB calls 8.0 a major release and 8.3 a minor release; for 8.3.18, the highest 8.x release, only the bind code, release notes and alerts were read.", "components": ["docs", "v9", "v8"], "sources": ["docs:sef76e19bb7c9", "docs:s7de19e7e19e5", "v9:se21a1443d389", "v8:s43213b00956d"], "status": "REASONED"},
    "fixed-releases": {"text": "Run at least 9.0.9, 8.3.18, 8.0.40 or 7.0.50 on self-managed servers: they hold the fixes for CVE-2026-118383, -141644, -147581, -147582, -147583 and -141622 where the alerts list that line. 8.0.39 and 7.0.49 are marked Atlas Only. Guide advice: move 8.2 (no range listed, so unknown) to 8.3.18, then 9.0.9 if wanted.", "components": ["docs", "v9", "v8"], "sources": ["docs:s2efc4960f9f5", "docs:sef76e19bb7c9", "docs:s7de19e7e19e5", "v9:se21a1443d389", "v8:s43213b00956d"], "status": "REASONED"},
    "mongosh-ca": {"text": "mongosh before 2.14.0 trusts certificates from recoverable intermediate CAs (CVE-2026-115930); an npm install uses the host's Node.js, which is updated separately.", "components": ["docs"], "sources": ["docs:s688e372a556e"], "status": "REASONED"},
    "docker-nine": {"text": "The 9.0 Linux image adds auth only with both initdb credentials, adds bind_ip_all when no bind address is set, and defaults to mongod. No 9.0 Windows image was read.", "components": ["docker9"], "sources": ["docker9:s5ce82762becb", "docker9:sc982e74c5b95", "docker9:see53e42e82b5"], "status": "REASONED"},
    "cluster-guard-condition": {"text": "The SERVER-130169 fix changes the X.509 check that runs when a cluster extension value is set and enforceUserClusterSeparation is on, as it is unless turned off; the CVE record names no setting.", "components": ["fix-130169", "v9"], "sources": ["fix-130169:sa7364b490493", "v9:s222c381ab565"], "status": "REASONED"},
    "authorization-case": {"text": "From 9.0.0, 8.3.9, 8.2.13, 8.0.30 and 7.0.41, mongod rejects any security.authorization value other than enabled or disabled at startup; earlier releases silently ignore incorrect case and leave authorization disabled (CVE-2026-82067).", "components": ["v9", "v8", "docs"], "sources": ["v9:s2fd9750db558", "v8:see769a1a1e2b", "docs:s2efc4960f9f5"], "status": "REASONED"},
    "localhost-exception-fix": {"text": "Before 9.0.7, 8.3.16, 8.0.37 and 7.0.48 the localhost exception could give unauthorized administrative access (CVE-2026-120815, ticket of the $external fix); its text names no user condition. Guide advice: upgrade, and set enableLocalhostAuthBypass to false once an admin exists.", "components": ["docs", "v9", "v8"], "sources": ["docs:s2efc4960f9f5", "docs:sef76e19bb7c9", "docs:s7de19e7e19e5", "v9:se21a1443d389", "v8:s43213b00956d", "docs:sd6874b60c600"], "status": "REASONED"},
    "x509-fixes": {"text": "Before 9.0.7, 8.3.16, 8.0.37 and 7.0.48 the X.509 cluster-membership guard could fail open (CVE-2026-120807) and the macOS TLS client could skip certificate validation over IPv6 (CVE-2026-120808). Before 9.0.9, 8.3.18, 8.0.40 and 7.0.50, certificate-embedded roles bypass inherited authentication restrictions (CVE-2026-141618).", "components": ["docs"], "sources": ["docs:s2efc4960f9f5"], "status": "REASONED"},
    "encryption-log-fixes": {"text": "CSFLE schema duplicate keys could store plaintext before 9.0.7, 8.3.16, 8.0.37 and 7.0.48 (CVE-2026-120813); query analysis could send plaintext before 9.0.9, 8.3.18, 8.0.40 and 7.0.50 (CVE-2026-141638); the mongot slow query log bypasses redactClientLogData before 9.0.9, 8.3.18 and 8.0.40 (CVE-2026-141619).", "components": ["docs"], "sources": ["docs:s2efc4960f9f5", "docs:s9a6ed5848d56"], "status": "REASONED"}
  }
}
````
<!-- version-basis:end -->
