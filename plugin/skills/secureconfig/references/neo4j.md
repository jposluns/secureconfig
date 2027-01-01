# Neo4j: listen address, initial password, and TLS on Bolt and HTTPS

Neo4j is a graph database that stores data as connected nodes and relationships, queried over Bolt or HTTP. This guide helps your AI assistant configure it securely, including the initial password changed before remote access, a deliberate bind, TLS with plain HTTP off, and roles on Enterprise Edition only.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/neo4j.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against Neo4j Enterprise 5.26, Packaged Neo4j 5, Neo4j password setting minimum 5.3, Neo4j LOAD minimum 5.13, Neo4j CIDR LOAD minimum 5.16, Cypher Shell timeout minimum 2025.12, Neo4j server timeout exception 4.2 through 5.2, and Neo4j 5 error-obfuscation fix 5.26.21, plus 6 more recorded bases; 1 further source is pinned to a commit and 5 carry no recorded version. Metadata reviewed 2026-09-26; documentation checked September 2026. The guide records 76 claims: 1 demonstrated by a check that ran; 75 reasoned from cited sources and any earlier-form run (not a live demonstration of the shipped form).

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

The dates above are the guide's own; passages marked October, November or December 2026 were checked then.

A packaged Neo4j 5 listens on `localhost` only by default and ships with authentication on, but with the well-known `neo4j`/`neo4j` credential, Bolt TLS at `DISABLED`, and plaintext HTTP enabled instead of HTTPS. Setting `server.default_listen_address=0.0.0.0` on such an install to "make it reachable" therefore exposes a database with a guessable password over plaintext. These defaults remain documented at the time of writing. The official Docker image is the exception: its entrypoint sets `server.default_listen_address=0.0.0.0` by default, so publishing a container port exposes the listener immediately, subject to the host's port binding and firewall. Do not assume the packaged loopback boundary protects a published container port. Docker's `NEO4J_AUTH=neo4j/REPLACE_WITH_LONG_RANDOM_VALUE` initializes authentication for a NEW database; it does not rotate an existing database's password. Supply credentials through the execution environment or secret-management mechanism, never as literal command-line arguments, and never use `NEO4J_AUTH=none`, which disables authentication. See [network connectors](https://neo4j.com/docs/operations-manual/5/configuration/connectors/), [Docker authentication](https://neo4j.com/docs/operations-manual/current/docker/introduction/), [Docker configuration](https://neo4j.com/docs/operations-manual/current/docker/configuration/), and the [official Neo4j 5 entrypoint](https://raw.githubusercontent.com/neo4j/docker-neo4j/5359427c4f51d0d51cce5b048757a2c21e6f377e/docker-image-src/5/coredb/docker-entrypoint.sh).

Examples use current configuration names, also used in Neo4j 5 except where a newer option is explicitly marked. Neo4j 4.x names differ. Configuration belongs in `neo4j.conf` unless another file is named.

## 1. Change the initial password before allowing remote access

For a packaged, isolated first start, block network access and retain the loopback listen address. Start with authentication enabled, then change the initial password through prompts:

```bash
(
  unset NEO4J_PASSWORD || { echo "cannot clear NEO4J_PASSWORD"; exit 2; }
  cypher-shell -a bolt://localhost:7687 -u neo4j --change-password
)
```

Enter the initial password and its long, randomly generated replacement at the prompts. This plaintext loopback connection is only for isolated bootstrap before TLS setup. Use certificate-verified TLS for an already configured remote server.

The documented `neo4j-admin dbms set-initial-password` interface is intended for one-time use before the database's first start, not password rotation. Its `--require-password-change=false` option avoids requiring another change at first login. It takes a positional password. The documentation warns that typing a password into the command stores it in shell history. Secret-store substitution and disabling shell history do not remove that password from process arguments such as `/proc/<pid>/cmdline`; there is no documented stdin or password-file option to substitute here. Cypher Shell provides the prompted alternative. For automation, it also documents `NEO4J_PASSWORD`: supply it through the execution environment, never expand it into `-p`. Environment delivery does not protect against every form of local process inspection. See [initial-password configuration](https://neo4j.com/docs/operations-manual/current/configuration/set-initial-password/) and [Cypher Shell](https://neo4j.com/docs/operations-manual/current/cypher-shell/).

At the time of writing, the default minimum password length is 8 characters. `dbms.security.auth_minimum_password_length` was introduced in 5.3; a minimum is not a recommendation to use an eight-character password. Leave `dbms.security.auth_enabled` at its default `true`. The authentication documentation reserves disabling it for recovery with network access blocked. See [configuration changes in Neo4j 5](https://neo4j.com/docs/upgrade-migration-guide/current/version-5/changelogs/configuration-settings/) and [authentication configuration](https://neo4j.com/docs/operations-manual/current/authentication-authorization/).

## 2. Bind deliberately

`server.default_listen_address` supplies the host when a connector's listen address omits it. At the time of writing, `server.bolt.listen_address` defaults to `:7687`, `server.http.listen_address` to `:7474`, and `server.https.listen_address` to `:7473`. Keep the default `localhost` unless remote clients are deliberate, then prefer a specific private address over `0.0.0.0`. See [network connector configuration](https://neo4j.com/docs/operations-manual/5/configuration/connectors/).

Online backup is Enterprise-only. Its `server.backup.listen_address` defaults to the explicit `127.0.0.1:6362` at the time of writing, so changing the shared listen address does not widen this default; keep it off external interfaces. Community readers should not expect an online-backup listener. See [online backup](https://neo4j.com/docs/operations-manual/current/backup-restore/online-backup/) and the [configuration reference](https://neo4j.com/docs/operations-manual/current/configuration/configuration-settings/).

Firewall per [cloud-firewalls.md](cloud-firewalls.md) or [host.md](host.md), and widen access only after TLS and authentication are configured.

```properties
server.default_listen_address=REPLACE_WITH_PRIVATE_IP
```

### Enterprise cluster and monitoring listeners (Neo4j 5.26)

The version-5 vendor pages checked on 2026-09-26 identify themselves as **5.26 (LTS)**. The [ports page](https://neo4j.com/docs/operations-manual/5/configuration/ports/#_cluster) says Enterprise opens cluster ports even on a single server, whether or not it is in a multi-process configuration. Do not infer that a standalone Enterprise deployment has only the client and backup listeners. Discovery and routing have the conditions below.

| Traffic | Listen setting and default | Advertised setting and default | Condition |
| --- | --- | --- | --- |
| Discovery v1 | `server.discovery.listen_address=:5000` | `server.discovery.advertised_address=:5000` | When discovery v1 runs; deprecated since 5.23. |
| Transaction shipping and catch-up, also capable of serving backups | `server.cluster.listen_address=:6000` | `server.cluster.advertised_address=:6000` | Enterprise; also discovery v2 when selected. |
| Raft communication | `server.cluster.raft.listen_address=:7000` | `server.cluster.raft.advertised_address=:7000` | Enterprise. |
| Server-side routing over an additional Bolt connector | `server.routing.listen_address=:7688` | `server.routing.advertised_address=:7688` | Server-side routing enabled; `dbms.routing.enabled` defaults to `true`. |

All four listen defaults inherit their host from `server.default_listen_address`, whose packaged default is `localhost`. Their advertised defaults inherit `server.default_advertised_address`, also `localhost`; advertising an address does not restrict a bind. Set advertised addresses to names or private IPs reachable by the other members, and match any changed ports. See the [configuration reference](https://neo4j.com/docs/operations-manual/5/configuration/configuration-settings/#config_server.cluster.listen_address) and [cluster settings](https://neo4j.com/docs/operations-manual/5/configuration/configuration-settings/).

Discovery v2 is documented for deployment from 5.23 and uses 6000 instead of a separate 5000 listener. The 5.26 reference still defaults `dbms.cluster.discovery.version` to `V1_ONLY`; `V2_ONLY` runs only v2, while `V1_OVER_V2` and `V2_OVER_V1` run both. Do not drop 5000 from the inventory merely because the version is 5.23 or later. The selector and v2 endpoints carry introduction labels of 5.22, while the deployment instructions describe v2 from 5.23. See [the selector](https://neo4j.com/docs/operations-manual/5/configuration/configuration-settings/#config_dbms.cluster.discovery.version) and [deployment instructions](https://neo4j.com/docs/operations-manual/5/clustering/setup/deploy/#cluster-example-configure-a-three-primary-cluster).

Keep cluster ports reachable only by cluster members on a private network, with a firewall allowlist even after enabling TLS. Port 6000 permits **unauthenticated database replication** by default, and a backup client can use it too. Protecting 6362 alone does not protect this data path. For a single-server deployment without clustering, explicitly retain loopback on the cluster listeners even when client connectors need a private remote bind:

```properties
# Enterprise 5.26; discovery setting applies when v1 runs.
server.discovery.listen_address=localhost:5000
server.cluster.listen_address=localhost:6000
server.cluster.raft.listen_address=localhost:7000
server.routing.listen_address=localhost:7688
```

For a cluster, use the intended private interface instead of those loopback hosts. Enable the SSL framework's **`cluster`** scope on every member: it covers discovery, transaction shipping, Raft, and server-side routing, including 7688. The policy is disabled by default, so default cluster traffic has neither TLS encryption nor TLS client-certificate authentication. The documented default `client_auth=REQUIRE` only takes effect once the policy is enabled; a database password does not secure the unauthenticated replication endpoint. See [cluster ports](https://neo4j.com/docs/operations-manual/5/configuration/ports/#_cluster) and [intra-cluster SSL configuration](https://neo4j.com/docs/operations-manual/5/security/ssl-framework/#ssl-cluster-config).

Before enabling it, create `certificates/cluster`, its `trusted` and `revoked` directories, and install each member's own PKCS#8 PEM `private.key` and matching `public.crt`. Make the key readable only by the Neo4j service account. Populate each member's trust directory with the approved peer certificates or their trusted CA as described by the vendor; retain `trust_all=false`. Cluster certificates must include both **TLS Web Server Authentication** and **TLS Web Client Authentication** in Extended Key Usage, because each member authenticates as a client to its peers. Inspect each member's certificate with `openssl x509 -in public.crt -noout -text` and look for both usages under `X509v3 Extended Key Usage`. In `public.crt`, concatenate PEM certificates leaf first, then toward the root. See the [vendor certificate requirements](https://neo4j.com/docs/operations-manual/5/security/ssl-framework/#ssl-certificates).

Use the same policy settings on every member, with distinct private keys and certificates:

```properties
dbms.ssl.policy.cluster.enabled=true
dbms.ssl.policy.cluster.base_directory=certificates/cluster
dbms.ssl.policy.cluster.private_key=private.key
dbms.ssl.policy.cluster.public_certificate=public.crt
dbms.ssl.policy.cluster.client_auth=REQUIRE
```

This does not enable TLS on the separate 6362 backup connector, which uses the **`backup`** scope, or replace the client-facing Bolt and HTTPS policies below. See [SSL policy defaults](https://neo4j.com/docs/operations-manual/5/security/ssl-framework/#ssl-configuration) and [backup SSL](https://neo4j.com/docs/operations-manual/5/security/ssl-framework/#ssl-backup-config).

**Prometheus is separate from clustering.** Enterprise's `server.metrics.prometheus.enabled` defaults to `false`; if enabled on either a standalone server or a cluster member, `server.metrics.prometheus.endpoint` defaults to the explicit `localhost:2004`. That default does not inherit a widened shared host; an explicitly hostless `:2004` does. No Prometheus scope is listed in the SSL framework, so do not assume the cluster policy protects metrics. Keep it loopback-only or reachable only by authorized monitoring systems. Graphite's `server.metrics.graphite.server=:2003` is an outbound destination, disabled by default, not a Neo4j listener. JMX 3637 and debugging 5005 in the ports table require explicit JVM options; do not enable remote management or debugging as part of this baseline. See [Prometheus settings](https://neo4j.com/docs/operations-manual/5/configuration/configuration-settings/#config_server.metrics.prometheus.endpoint) and [monitoring ports](https://neo4j.com/docs/operations-manual/5/configuration/ports/#_graphite_monitoring).

**Docker:** at the guide's pinned entrypoint commit, the default `server.default_listen_address=0.0.0.0` applies to both editions and widens all four hostless cluster listen defaults when those listeners run. It does not override explicit listener hosts, the backup default, or the Prometheus default. Enterprise additionally defaults the four cluster advertised addresses to the container hostname and their respective ports, and maps legacy `NEO4J_causal__clustering_*` advertised-address variables to the newer names. Explicit configuration overrides Docker defaults; environment configuration then overrides file values. For a real cluster, use peer-reachable private addresses and the cluster TLS policy, and restrict container-network access as well as host publication. All three Dockerfile variants declare only `EXPOSE 7474 7473 7687`; that declaration is not a listener inventory or firewall. See the [entrypoint](https://github.com/neo4j/docker-neo4j/blob/5359427c4f51d0d51cce5b048757a2c21e6f377e/docker-image-src/5/coredb/docker-entrypoint.sh#L547-L617) and [Debian Dockerfile](https://github.com/neo4j/docker-neo4j/blob/5359427c4f51d0d51cce5b048757a2c21e6f377e/docker-image-src/5/coredb/Dockerfile-debian#L53).

For the single-server loopback overrides above, use these Docker environment entries. They are derived from the pinned entrypoint's translation rules: prefix `NEO4J_`, replace each setting underscore with `__`, and each dot with `_`. The entrypoint reverses that translation before writing the setting. See [the naming convention](https://github.com/neo4j/docker-neo4j/blob/5359427c4f51d0d51cce5b048757a2c21e6f377e/docker-image-src/5/coredb/docker-entrypoint.sh#L549-L555) and [the translation](https://github.com/neo4j/docker-neo4j/blob/5359427c4f51d0d51cce5b048757a2c21e6f377e/docker-image-src/5/coredb/docker-entrypoint.sh#L607).

| Environment name | Value |
| --- | --- |
| `NEO4J_server_discovery_listen__address` | `localhost:5000` |
| `NEO4J_server_cluster_listen__address` | `localhost:6000` |
| `NEO4J_server_cluster_raft_listen__address` | `localhost:7000` |
| `NEO4J_server_routing_listen__address` | `localhost:7688` |

## 3. TLS on Bolt and HTTPS, HTTP off

Put a PKCS#8 PEM private key and certificate ([free-certificates.md](free-certificates.md) or [self-signed.md](self-signed.md)) under each policy directory. Use the service account as owner, normally `neo4j:neo4j`, with key mode `0400` and certificate mode `0644`. Legacy PKCS#1 keys, whose PEM header labels the key type as RSA rather than the generic PKCS#8 form, are deprecated; convert them to the documented PKCS#8 format.

`server.bolt.tls_level=REQUIRED` refuses unencrypted Bolt; `OPTIONAL` continues accepting it. `server.http.enabled=false` removes the plaintext HTTP endpoint. This baseline uses server authentication through TLS and database credentials for clients. For machine clients that can hold certificates, replace `dbms.ssl.policy.bolt.client_auth=NONE` with `dbms.ssl.policy.bolt.client_auth=REQUIRE` to add mutual TLS, and configure the policy's trusted certificates and the clients' certificates and private keys. See the [SSL framework](https://neo4j.com/docs/operations-manual/current/security/ssl-framework/).

```properties
dbms.ssl.policy.bolt.enabled=true
dbms.ssl.policy.bolt.base_directory=certificates/bolt
dbms.ssl.policy.bolt.private_key=private.key
dbms.ssl.policy.bolt.public_certificate=public.crt
dbms.ssl.policy.bolt.client_auth=NONE
server.bolt.tls_level=REQUIRED

dbms.ssl.policy.https.enabled=true
dbms.ssl.policy.https.base_directory=certificates/https
dbms.ssl.policy.https.private_key=private.key
dbms.ssl.policy.https.public_certificate=public.crt
dbms.ssl.policy.https.client_auth=NONE
server.https.enabled=true
server.http.enabled=false
```

## 4. Users and roles

Use a separate account per application instead of sharing `neo4j` ([authentication.md](authentication.md)). Community Edition supports multiple native users, but every user has implied administrator privileges. It has no roles or fine-grained privilege system. A separate Community username does not create a restricted database identity. See [Manage users](https://neo4j.com/docs/operations-manual/current/authentication-authorization/manage-users/).

For native authentication, failed logins trigger `dbms.security.auth_lock_time` after `dbms.security.auth_max_failed_attempts`. At the time of writing, these defaults remain `5s` and `3`. These controls do not establish the lockout policy of an external identity provider. See [authentication configuration](https://neo4j.com/docs/operations-manual/current/authentication-authorization/).

**Enterprise-only: restrict the application's database, labels, and properties.** An application credential should expose only the data it needs. Enterprise supports built-in roles `reader`, `editor`, `publisher`, `architect`, and `admin`, plus custom roles. `editor` and `publisher` provide write capabilities; choose only the required privileges for writers. The built-in `reader` role grants broad graph reads and access across databases; it is not a database-specific application role. Create a custom role for narrower access and keep administrator credentials out of application configuration. The example permits reading two properties on `Product` nodes in the existing `neo4j` database. See [built-in roles](https://neo4j.com/docs/operations-manual/current/authentication-authorization/built-in-roles/), [database access privileges](https://neo4j.com/docs/operations-manual/current/authentication-authorization/database-administration/), and [MATCH privileges](https://neo4j.com/docs/operations-manual/current/authentication-authorization/privileges-reads/).

Run this Cypher as an administrator in an interactive session with persistent history disabled. Substitute the password there; do not pass this password-bearing statement as a Cypher Shell command-line argument. The guarded session in Verify can be used with the administrator username and `-d system`.

```cypher
CREATE ROLE catalog_reader;

CREATE USER catalog_app
SET PASSWORD 'REPLACE_WITH_LONG_RANDOM_VALUE' CHANGE NOT REQUIRED
SET HOME DATABASE neo4j;

GRANT ACCESS ON DATABASE neo4j TO catalog_reader;
GRANT MATCH {sku, name} ON GRAPH neo4j NODES Product TO catalog_reader;
GRANT ROLE catalog_reader TO catalog_app;

SHOW USER catalog_app PRIVILEGES AS COMMANDS;
```

Use a fresh application account and role. Adding a narrow role to an existing account does not remove its broader roles. Review all effective privileges, including inherited `PUBLIC` grants, before switching the application. These are current documented user, role, and privilege commands; they do not depend on newer property predicates, tags, or authentication rules. See [Manage roles](https://neo4j.com/docs/operations-manual/current/authentication-authorization/manage-roles/) and [showing user privileges](https://neo4j.com/docs/operations-manual/current/authentication-authorization/manage-privileges/).

Community Edition cannot enforce these grants. Restrict direct database access to trusted services and enforce end-user authorization in the application or a fronting service that controls the operations exposed.

MFA: native password authentication has no second-factor step. Enterprise can delegate authentication to an OIDC provider whose policy enforces MFA ([oidc-integration.md](oidc-integration.md)). Enterprise's LDAP `simple` authentication uses a username and password; that alone is not MFA. Confirm second-factor enforcement and ensure alternate native or password paths cannot bypass it ([mfa.md](mfa.md)). For services that can hold client certificates, mutual TLS adds a possession factor alongside database credentials. Put every human access path to the host and application behind MFA. See [SSO integration](https://neo4j.com/docs/operations-manual/current/authentication-authorization/sso-integration/) and [LDAP integration](https://neo4j.com/docs/operations-manual/current/authentication-authorization/ldap-integration/).

## 5. Restrict procedures, file import, and outbound requests

Authentication and roles decide who connects and what data they can touch. Enterprise can additionally restrict procedure execution and data loading, but read-only graph access does not provide those restrictions by itself. Community has no equivalent role privileges, so application controls, plugin configuration, and network egress restrictions carry the containment.

**Enterprise-only: deny capabilities the application does not need.** At the time of writing, the default `PUBLIC` role allows procedure execution, user-defined functions, and data loading. For the application above, if it needs ordinary Cypher queries but none of those capabilities, run as an administrator:

```cypher
DENY EXECUTE PROCEDURES * ON DBMS TO catalog_reader;
DENY EXECUTE FUNCTIONS * ON DBMS TO catalog_reader;
DENY LOAD ON ALL DATA TO catalog_reader;

SHOW USER catalog_app PRIVILEGES AS COMMANDS;
```

These denials affect users holding `catalog_reader`; they do not change `PUBLIC` for every user. Built-in Cypher functions remain executable. A narrower `GRANT` cannot override a matching `DENY`. If an application needs selected extensions, design explicit execution grants and review inherited `PUBLIC` privileges instead of appending exceptions to these blanket denials. See [PUBLIC privileges](https://neo4j.com/docs/operations-manual/current/authentication-authorization/built-in-roles/), [EXECUTE privileges](https://neo4j.com/docs/operations-manual/current/authentication-authorization/dbms-administration/dbms-execute-privileges/), and [GRANT and DENY semantics](https://neo4j.com/docs/operations-manual/current/authentication-authorization/manage-privileges/).

`LOAD ON ALL DATA` requires Enterprise Neo4j 5.13 or later; CIDR-specific load privileges followed in 5.16. Both are present in current documentation. See [LOAD privileges](https://neo4j.com/docs/operations-manual/current/authentication-authorization/load-privileges/) and [Neo4j 5 additions](https://neo4j.com/docs/cypher-manual/5/deprecations-additions-removals-compatibility/).

Do not grant application roles boosted execution. APOC documents that boosted procedures can bypass graph and loading restrictions. Keep these additional boundaries:

- Keep `dbms.security.procedures.unrestricted` empty unless a reviewed extension specifically requires access to internal APIs. Unrestricted extensions can bypass security, as the [configuration reference](https://neo4j.com/docs/operations-manual/current/configuration/configuration-settings/) warns. Narrow `dbms.security.procedures.allowlist` to the procedures and functions the workload needs; its default is `*` at the time of writing. This controls which extensions load, rather than providing Community with per-user execution privileges. Install only necessary plugins. See [securing extensions](https://neo4j.com/docs/operations-manual/current/security/securing-extensions/).
- If APOC is installed, put its settings in `apoc.conf`, not `neo4j.conf`, for Neo4j 5 and later. Retain `apoc.import.file.enabled=false` unless local file import is required, and keep `apoc.import.file.use_neo4j_config=true` so Neo4j's file-access and configured import-directory checks still apply. These are the defaults in the [APOC configuration reference](https://neo4j.com/docs/apoc/current/config/).
- Set `dbms.security.allow_csv_import_from_file_urls=false` when local `LOAD CSV` is unnecessary. The current [Neo4j configuration reference](https://neo4j.com/docs/operations-manual/current/configuration/configuration-settings/) directly documents its default as `true`. The APOC security overview disagrees on that default and uses an inconsistent APOC setting spelling; use the configuration references for these values and the dotted `apoc.import.file.use_neo4j_config` spelling.
- `LOAD CSV` and APOC procedures such as `apoc.load.json` and `apoc.load.jdbc` can make outbound requests, creating an SSRF risk when queries can select internal destinations. `apoc.load.jdbc` belongs to APOC Extended and requires a compatible JDBC driver; see its [vendor reference](https://neo4j.com/labs/apoc/5/overview/apoc.load/apoc.load.jdbc/). Restrict egress so queries cannot reach internal services or cloud metadata at `169.254.169.254` ([egress-metadata.md](egress-metadata.md)). Where supported, set `internal.dbms.cypher_ip_blocklist` to block internal CIDRs; check compatibility with the installed version and retain network egress restrictions. See [APOC security guidance](https://neo4j.com/docs/apoc/current/security-guidelines/) and [Protecting against SSRF](https://support.neo4j.com/s/article/8584271681427-Protecting-against-Server-Side-Request-Forgery-SSRF), the current destination of the former `https://neo4j.com/developer/kb/protecting-against-ssrf/` URL.

## 6. Bound transaction memory and set a default timeout

An authenticated client can exhaust resources with expensive queries. The following settings are available in Community and Enterprise in the current configuration reference. These values are example budgets, not vendor defaults or universal production sizing:

```ini
db.transaction.timeout=30s
db.memory.transaction.max=64m
db.memory.transaction.total.max=256m
dbms.memory.transaction.total.max=512m
```

The memory limits cover one transaction, all transactions in one database, and all transactions on the server, respectively. Size them against the configured heap and measured workload, leaving room for other heap consumers. Transactions that reach tracked memory limits are terminated. Accounting is estimated and workload-dependent, so these limits do not describe exact process memory consumption. See [transaction memory configuration](https://neo4j.com/docs/operations-manual/current/performance/memory-configuration/) and the [exact settings](https://neo4j.com/docs/operations-manual/current/configuration/configuration-settings/).

The timeout is a default, not a hard ceiling against hostile clients. A client-supplied transaction timeout can override it with a larger value. Restrict direct database access and enforce application request budgets too. The current Python driver reference specifically distinguishes servers 4.2 through 5.2 inclusive, which ignore overrides larger than the server default. See [transaction timeout behavior](https://neo4j.com/docs/operations-manual/current/database-internals/transaction-management/) and [driver timeout semantics](https://neo4j.com/docs/api/python-driver/current/api.html).

## 7. Retain security events without unnecessary query secrets

**Enterprise-only:** retain `security.log` and `query.log`. With authentication enabled, the security log records login events, administration commands, and authorization failures. Keep successful-login events as well. Configure query logging while suppressing parameter values and obfuscating literals:

```ini
dbms.security.log_successful_authentication=true
db.logs.query.enabled=VERBOSE
db.logs.query.parameter_logging_enabled=false
db.logs.query.obfuscate_literals=true
db.logs.query.early_raw_logging_enabled=false
```

At the time of writing, `VERBOSE` is already the current default and records query starts and finishes. Setting it explicitly records the intended policy. Protect and collect both logs, and review retention and rotation in `conf/server-logs.xml`. See [logging configuration and edition availability](https://neo4j.com/docs/operations-manual/current/monitoring/logging/).

When changing literal obfuscation dynamically, clear cached queries as an administrator so the change affects them immediately:

```cypher
CALL db.clearQueryCaches();
```

Update to the latest Neo4j release, then also set:

```ini
db.logs.query.obfuscate_errors=true
```

Query errors can carry literal values into `query.log` even when literals are obfuscated: Neo4j's advisory [GHSA-4j3g-rwwq-4p54](https://github.com/advisories/GHSA-4j3g-rwwq-4p54) (CVE-2026-1622) records that `obfuscate_literals` did not redact error information, a fixed flaw that let a user with access to the log files read it. Update to the latest release of your line, 5.26.35 (LTS) or 2026.11.0 when checked in December 2026, and set the value above; 2026.11.0 also has the fix for [CVE-2026-1337](https://neo4j.com/security/cve-2026-1337/), where unicode in the query log could run script in a tool that reads the log as HTML, and the advisory names no fixed 5.26 release, so on that line open the log only as plain text. Literal obfuscation alone does not sanitize error details. See the [Neo4j 5 setting](https://neo4j.com/docs/operations-manual/5/configuration/configuration-settings/#config_db.logs.query.obfuscate_errors) and the [current-series setting](https://neo4j.com/docs/operations-manual/current/configuration/configuration-settings/#config_db.logs.query.obfuscate_errors).

Obfuscation does not hide every identifier or query detail. Treat the logs as sensitive.

Community provides operational logs and optional HTTP request logging:

```ini
dbms.logs.http.enabled=true
```

Enable HTTP request logging only when an HTTP/HTTPS connector is in use. It does not provide equivalent Bolt, query, or security auditing; collect application and fronting-layer events as well. See [available log files](https://neo4j.com/docs/operations-manual/current/monitoring/logging/).

## Verify

REASONED: every service comparison in this Verify section, per the guide's cited Configure network connectors (Neo4j 5), Cypher Shell prompts, environment credentials, history, parameters, and timeouts, OpenSSL 3 TLS probe options, TLS 1.3 client-certificate validation and alerts, Transactional HTTP API deprecation and Query API availability entries and the other entries listed under Sources. During marking review (October 2026) neo4j, cypher-shell, docker and podman were still absent from the authoring environment, with no network access to obtain them; the local checks that did run are recorded in the next paragraph. **Service verification status: REASONED, not demonstrated.** The authoring environment has no Neo4j server, Cypher Shell, Docker, or Podman available, and no authorized running deployment was supplied. All service comparisons below require capabilities missing here. Run exposed/fixed comparisons only in disposable test deployments. Record server, edition, client, and plugin versions alongside results.

REASONED: local syntax, guard and fragment-parsing checks only, which observe no Neo4j service. During marking review (October 2026) they were repeated: bash -n under bash 5.3.9 and ShellCheck 0.11.0 passed all seven shell blocks. The guard checks during marking review (October 2026), with stub ss, openssl, curl and cypher-shell and no network, showed that each of the six guarded blocks refused unchanged, partial and miscounted input and example.com or angle-bracket hosts, and that each block that clears NEO4J_PASSWORD refused when it was readonly. The cluster block, during marking review (October 2026), also refused a malformed DNS name, port or URI, and with locally generated fixtures its three s_client calls reached the stub, while openssl verify accepted member.crt and rejected untrusted.crt (error 20) against ca.pem. The eight configuration fragments, during marking review (October 2026), showed no malformed lines or duplicate keys. Local validation of this revision: all seven shell blocks passed `bash -n` and ShellCheck 0.11.0. Guard-only checks exercised placeholder and malformed marker/count rejection in all six guarded blocks. Eight configuration fragments passed basic key/value parsing and duplicate-key checks. These are local syntax checks, not Neo4j configuration validation or service verification. Both generated bundles were rebuilt and the whole-corpus gate suite passed with ShellCheck 0.11.0; no Neo4j service was run. The bash -n, ShellCheck, guard and stub runs recorded in this paragraph covered an earlier form of the section 1 block and the six guarded blocks, whose refusals exited with status 1. The six guarded Verify blocks now each end with one exit status covering every probe they classify and every command that fails: 1 for a finding, 3 for an inconclusive result, 2 for a guard refusal and 0 otherwise, and each block that runs its probes ends with a line naming what it leaves you to judge. The current forms are covered by the gate suite's bash -n and ShellCheck 0.11.0 passes over every block, and in October 2026, while this change was drafted, the six guarded Verify blocks also ran with stub ss, openssl, timeout, curl and cypher-shell and no network, the two HTTPS pairs parsing their stub responses with the local python3. In November 2026, after the non-ASCII refusal was added, the six guarded Verify blocks ran again on stub clients under LC_ALL unset and C.UTF-8. A non-ASCII hostname or Bolt URI exited 2 with the punycode message before any probe, and ASCII and xn-- values and the placeholders gave the same output as before. In four of the six blocks the ASCII run stopped at a precondition the stub fixture lacked, before any stub call.

REASONED: guard behaviour only, with stub commands and no Neo4j service. During marking review (October 2026) each guarded block, pasted whole with a hostname substituted inside the quotes, reached only its stub commands, and unchanged or without its set -- line it refused. A substituted value containing one literal apostrophe made the listener block a syntax error that ran nothing, and its ss line pasted alone ran unguarded. A shadowed builtin was not tested. Those stub runs covered an earlier form of each guarded block, whose refusals exited with status 1; the current form is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes and by the drafting stub runs recorded in the preceding paragraph. For each guarded block, replace the hostname inside the single quotes and paste the whole block. The blocks assume ordinary shell builtins; do not insert a literal apostrophe into the quoted substitution. A fragment pasted below the guards is unguarded.

REASONED: per the guide's cited SSL framework and certificate-verified connection schemes entry; no Cypher Shell or Neo4j TLS service is available in the authoring environment, so a +s connection failing on an untrusted certificate (fixed) and a +ssc connection succeeding regardless (exposed) were not observed. During marking review (October 2026), with stubs, the Verify blocks passed bolt+s:// URIs to cypher-shell everywhere except the deliberate plaintext bolt:// test. Those stub runs covered an earlier form of the guarded blocks, whose refusals exited with status 1; the current form is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes and by the drafting stub runs recorded with the local checks above. Use `neo4j+s://` for certificate-verified routing connections or `bolt+s://` for a certificate-verified direct connection. The `+ssc` variants, including `neo4j+ssc://`, skip certificate verification and do not establish server identity; reserve them for development. The checks below use direct Bolt to avoid routing discovery obscuring the result. Install the signing CA in the Cypher Shell client's trust store when necessary; OpenSSL's `-CAfile` and curl's `--cacert` do not configure Cypher Shell's trust. See [TLS connection schemes](https://neo4j.com/docs/operations-manual/current/security/ssl-framework/).

### Listener inventory

```bash
(
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_NEO4J_HOST'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block; not probing"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "expected exactly one hostname; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
      echo "substitute the hostname inside the quotes; not probing"
      exit 2
      ;;
  esac
  # Run inside the Neo4j service's network namespace.
  # The hostname is a confirmation only; ss does not connect to it.
  command -v ss >/dev/null 2>&1 || { echo "ss is not installed here; not listing sockets"; exit 2; }
  set -- "$1" "$(if ss -tlnp; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "${2%$'\n'*}" "${2##*$'\n'}"     # the hostname, the listener table, then ss's exit status
  printf '%s' "$2"
  if [ "$3" != 0 ]; then
    echo "ss -tlnp exit $3: the listener table could not be read; inconclusive"; set -- 3
  elif printf '%s' "$2" | awk 'NR > 1 && $4 ~ /:7474$/ { found = 1 } END { exit !found }'; then
    echo "FINDING: a listener on port 7474, plaintext HTTP, which the fixed state leaves absent"; set -- 1
  else
    case "$?" in
      1)
        if printf '%s' "$2" | awk 'NR > 1 { found = 1 } END { exit !found }'; then
          echo "no 7474 listener"; set -- 0
        else
          case "$?" in
            1) echo "the listener table is empty, and an empty inventory is not a secure-service result; inconclusive"; set -- 3 ;;
            *) echo "awk could not read the listener list; inconclusive"; set -- 3 ;;
          esac
        fi ;;
      *) echo "awk could not read the listener list; inconclusive"; set -- 3 ;;
    esac
  fi
  echo "block exit $1; listeners other than 7474 are not classified, so judge them yourself against the expectations below"
  exit "$1"
)
```

REASONED: preceding block; the listener inventory block above and these port expectations, per the guide's cited Ports, Enterprise online backup and Configure network connectors (Neo4j 5) entries. The block requires the Neo4j service's network namespace and, for the Enterprise comparisons, a standalone Enterprise server and an Enterprise cluster, all unavailable in the authoring environment. Run the block inside that namespace; the substituted hostname identifies the deployment being inspected and does not make `ss` inspect a remote machine. During marking review (October 2026), in the authoring environment, a real ss -tlnp reported `Cannot open netlink socket: Operation not permitted`; the listener inventory could not be established from that run. No Neo4j installation is available in the authoring environment, so neither an exposed 7474 listener nor the fixed inventory was observed. During marking review (October 2026) the block ran with a stub ss and no network: it refused unchanged, partial, miscounted, example.com and angle-bracket input, and reached ss -tlnp only with neo4j-1.internal substituted. Those stub runs covered an earlier form of the block, whose refusals exited with status 1. The block now exits 1 when a listener is on port 7474, exits 3 when `ss` or `awk` fails or the table is empty, refuses with status 2 when `ss` is not installed, and otherwise exits 0, leaving the other listeners for you to judge; this form is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes and by the drafting stub runs recorded with the local checks above. Compare an exposed disposable installation with the configured state. Expect Bolt 7687 and HTTPS 7473 on the intended address after setup, with plaintext HTTP 7474 absent. If Enterprise online backup is running, confirm 6362 remains loopback-only for this baseline. This backup observation does not apply to Community. Confirm the retained listeners actually serve the positive queries below; an empty inventory is not a secure-service result. See [ports](https://neo4j.com/docs/operations-manual/current/configuration/ports/) and [online backup](https://neo4j.com/docs/operations-manual/current/backup-restore/online-backup/).

REASONED: per the guide's cited Neo4j 5.26 (LTS) Enterprise cluster and monitoring ports, cluster settings and configuration reference entries; no Enterprise standalone server, cluster or Docker host is available in the authoring environment. No listener inventory was obtained, so nothing is recorded about these ports. **REASONED, Enterprise listener comparisons:** also read every listener for 5000 (discovery v1 only), 6000, 7000, and 7688 (server-side routing), including configured replacement ports and IPv6 bindings. In the exposed disposable state, a widened shared host can expose these even on a standalone server; in the fixed single-server state, expect loopback binds. In a cluster, expect the intended private binds and peer-reachable advertised addresses, with firewall access confined to members. Under `V2_ONLY`, do not require 5000; discovery shares 6000. Check 2004 only if Prometheus is enabled, on loopback or the explicitly restricted monitoring interface. There should be no inbound Graphite 2003 listener from enabling its exporter; investigate any JMX 3637 or debugger 5005 listener against the JVM configuration. Inspect the container's namespace as well as host publication rules for Docker. These expectations follow the [5.26 ports inventory](https://neo4j.com/docs/operations-manual/5/configuration/ports/#_cluster) and [setting defaults](https://neo4j.com/docs/operations-manual/5/configuration/configuration-settings/).

### Cluster mutual TLS (REASONED: cluster policy and probe expectations follow the cited Neo4j, OpenSSL and TLS sources; no disposable Enterprise cluster is available)

**REASONED, not demonstrated: the authoring host forbids opening listeners without an isolated network namespace, and has none.** A disposable Enterprise cluster and its certificates are required. A listener inventory does not prove TLS or peer authentication. The vendor's [Nmap cipher enumeration](https://neo4j.com/docs/operations-manual/5/security/ssl-framework/#ssl-cluster-config) establishes that TLS is offered, not rejection of unauthenticated peers. The OpenSSL procedure below is reasoned from the [documented cluster mutual-authentication policy](https://neo4j.com/docs/operations-manual/5/security/ssl-framework/#ssl-cluster-config); it is not a vendor-documented cluster-port check.

REASONED: the probe targets and the values the block below takes, per the guide's cited Neo4j 5.26 ports inventory and cluster SSL policy entries; no disposable Enterprise cluster is available in the authoring environment. Run from an allowed peer location against each member and every active cluster listener: 6000, 7000, 5000 when discovery v1 runs, and 7688 when server-side routing runs, or their configured replacements. Substitute the member's certificate DNS name, cluster port, direct client Bolt TLS URI, and `none` or `require` for the members' current client_auth policy inside the quotes. The Bolt URI uses the client connector, normally 7687, not the cluster port. Install the Bolt signing CA in Cypher Shell's trust store as described above; the command assumes section 3's Bolt policy and prompts for the administrator password.

Provide `ca.pem` containing the cluster server's trusted signing CA; `member.crt` and `member.key` for a trusted test member; and `untrusted.crt` and `untrusted.key` for an otherwise valid certificate signed by a different CA absent from every member's trust directory. Both certificates need the EKUs above, current validity, and matching keys. Supply each issuing chain in `member-chain.pem` or `untrusted-chain.pem`, starting with the issuing CA; for direct root issuance, use that root certificate. Keep the private keys protected and do not add the untrusted CA to the cluster's trust directory.

Use OpenSSL 3 and a `timeout` command supporting `15s`. `-cert_chain` supplies the client chain, `-verify_hostname` and `-verify_return_error` enforce server verification, and `-ign_eof` keeps the client reading after stdin closes so a later TLS alert is visible. The time limit bounds that wait. See [OpenSSL s_client](https://docs.openssl.org/3.0/man1/openssl-s_client/) and [timeout](https://www.gnu.org/software/coreutils/manual/html_node/timeout-invocation.html).

```bash
(
  set +e                                # errexit off here, so a probe that ends nonzero is classified below instead of ending the block
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_CLUSTER_DNS_NAME' 'REPLACE_WITH_CLUSTER_PORT' 'REPLACE_WITH_BOLT_TLS_URI' 'REPLACE_WITH_none_OR_require'   # the 4th value is the members' current policy: none for client_auth=NONE, require for client_auth=REQUIRE with trust_all=false
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block; not probing"; exit 2; }
  shift
  [ "$#" -eq 4 ] || { echo "expected a DNS name, cluster port, Bolt TLS URI, and none or require; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$(LC_ALL=C; case "$3" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the URI holds a non-ASCII character: give its host's ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the cluster port, a number
  case "$2" in *REPLACE_WITH_*) echo "substitute all four values inside the quotes; not probing"; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the none or require policy answer
  case "$4" in *REPLACE_WITH_*) echo "substitute all four values inside the quotes; not probing"; exit 2 ;; esac
  case "$1|$2|$3|$4" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*)
      echo "substitute all four values inside the quotes; not probing"; exit 2 ;;
  esac
  case "$1" in
    ""|*[!abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-]*) echo "supply the member's certificate DNS name; not probing"; exit 2 ;;
  esac
  case "$2" in
    ""|*[!0123456789]*) echo "supply a numeric cluster port; not probing"; exit 2 ;;
  esac
  [ "${#2}" -le 5 ] || { echo "cluster port must be 1 through 65535; not probing"; exit 2; }
  [ "$2" -ge 1 ] || { echo "cluster port must be 1 through 65535; not probing"; exit 2; }
  [ "$2" -le 65535 ] || { echo "cluster port must be 1 through 65535; not probing"; exit 2; }
  case "$3" in
    bolt+s://?*) ;;
    *) echo "supply a direct bolt+s:// URI; not probing"; exit 2 ;;
  esac
  case "$4" in
    none|require) ;;
    *) echo "supply none (client_auth=NONE on every member) or require (client_auth=REQUIRE with trust_all=false) as the 4th value; not probing"; exit 2 ;;
  esac
  if [ -r ca.pem ] && [ -r member.crt ] && [ -r member.key ] &&
    [ -r member-chain.pem ] && [ -r untrusted.crt ] &&
    [ -r untrusted.key ] && [ -r untrusted-chain.pem ]; then :; else
    echo "provide the CA, both certificates, keys, and issuing chains; not probing"; exit 2
  fi
  unset NEO4J_PASSWORD || { echo "cannot clear NEO4J_PASSWORD; not probing"; exit 2; }
  set -- "$1" "$2" "$3" "$4" 0          # the 5th value is the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 0
  # Each probe below reads as: alert (a received fatal TLS alert), held (a completed handshake, no alert,
  # and the connection still open when the 15s wait expired, exit 124), closed (a completed handshake,
  # no alert, then a clean end, exit 0), failed (a completed handshake, no alert, then any other exit
  # status, such as a reset), or neither. The probe's exit status is kept beside its reading.

  echo "(a) No client certificate"
  set -- "$1" "$2" "$3" "$4" "$5" "$(if timeout 15s openssl s_client -connect "$1:$2" -servername "$1" \
    -verify_hostname "$1" -verify_return_error -CAfile ca.pem \
    -state -brief -ign_eof </dev/null 2>&1; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "$3" "$4" "$5" "${6%$'\n'*}" "${6##*$'\n'}"   # the status, the probe's output, then its exit status
  printf '%s\n' "$6"
  printf 'no-client exit=%s\n' "$7"
  case "$6" in
    *'alert read:fatal'*|*'sslv3 alert '*|*'tlsv1 alert '*|*'tlsv13 alert '*) set -- "$1" "$2" "$3" "$4" "$5" alert "$7" ;;
    *'CONNECTION ESTABLISHED'*)
      case "$7" in
        124) set -- "$1" "$2" "$3" "$4" "$5" held "$7" ;;
        0) set -- "$1" "$2" "$3" "$4" "$5" closed "$7" ;;
        *) set -- "$1" "$2" "$3" "$4" "$5" failed "$7" ;;
      esac ;;
    *) set -- "$1" "$2" "$3" "$4" "$5" neither "$7" ;;
  esac
  case "$4:$6" in
    require:alert) echo "(a) $6, as $4 should give; correlate a generic alert with the member's logs" ;;
    none:held|none:closed) echo "(a) $6, as $4 should give; this shows only that the client_auth=NONE baseline behaved as declared, not that mutual TLS works" ;;
    *:failed) echo "(a) failed: the handshake completed, then the client exited $7 without a received alert or an expired 15s wait, an operational failure such as a reset rather than a certificate rejection; inconclusive"; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
    require:held) echo "FINDING: (a) completed the handshake without a client certificate and was not rejected within 15s"; set -- "$1" "$2" "$3" "$4" 1 ;;
    require:closed) echo "(a) closed: the connection ended after the handshake without a received alert, so correlate it with the member's logs; inconclusive"; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
    none:alert) echo "(a) alert under none, where the baseline should complete the handshake; inconclusive"; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
    *) echo "(a) neither a received alert nor a completed handshake: a refusal, DNS failure, reset, local key-loading failure or timeout alone proves nothing about mutual TLS; inconclusive"; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
  esac

  echo "(b) Certificate from an untrusted CA"
  set -- "$1" "$2" "$3" "$4" "$5" "$(if timeout 15s openssl s_client -connect "$1:$2" -servername "$1" \
    -verify_hostname "$1" -verify_return_error -CAfile ca.pem \
    -cert untrusted.crt -key untrusted.key -cert_chain untrusted-chain.pem \
    -state -brief -ign_eof </dev/null 2>&1; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "$3" "$4" "$5" "${6%$'\n'*}" "${6##*$'\n'}"   # the status, the probe's output, then its exit status
  printf '%s\n' "$6"
  printf 'untrusted-client exit=%s\n' "$7"
  case "$6" in
    *'alert read:fatal'*|*'sslv3 alert '*|*'tlsv1 alert '*|*'tlsv13 alert '*) set -- "$1" "$2" "$3" "$4" "$5" alert "$7" ;;
    *'CONNECTION ESTABLISHED'*)
      case "$7" in
        124) set -- "$1" "$2" "$3" "$4" "$5" held "$7" ;;
        0) set -- "$1" "$2" "$3" "$4" "$5" closed "$7" ;;
        *) set -- "$1" "$2" "$3" "$4" "$5" failed "$7" ;;
      esac ;;
    *) set -- "$1" "$2" "$3" "$4" "$5" neither "$7" ;;
  esac
  case "$4:$6" in
    require:alert) echo "(b) $6, as $4 should give; correlate a generic alert with the member's logs" ;;
    none:held|none:closed) echo "(b) $6, as $4 should give; this shows only that the client_auth=NONE baseline behaved as declared, not that mutual TLS works" ;;
    *:failed) echo "(b) failed: the handshake completed, then the client exited $7 without a received alert or an expired 15s wait, an operational failure such as a reset rather than a certificate rejection; inconclusive"; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
    require:held) echo "FINDING: (b) completed the handshake with a certificate from an untrusted CA and was not rejected within 15s"; set -- "$1" "$2" "$3" "$4" 1 ;;
    require:closed) echo "(b) closed: the connection ended after the handshake without a received alert, so correlate it with the member's logs; inconclusive"; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
    none:alert) echo "(b) alert under none, where the baseline should complete the handshake; inconclusive"; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
    *) echo "(b) neither a received alert nor a completed handshake: a refusal, DNS failure, reset, local key-loading failure or timeout alone proves nothing about mutual TLS; inconclusive"; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
  esac

  echo "(c) Trusted member certificate"
  set -- "$1" "$2" "$3" "$4" "$5" "$(if timeout 15s openssl s_client -connect "$1:$2" -servername "$1" \
    -verify_hostname "$1" -verify_return_error -CAfile ca.pem \
    -cert member.crt -key member.key -cert_chain member-chain.pem \
    -state -brief -ign_eof </dev/null 2>&1; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "$3" "$4" "$5" "${6%$'\n'*}" "${6##*$'\n'}"   # the status, the probe's output, then its exit status
  printf '%s\n' "$6"
  printf 'trusted-client exit=%s\n' "$7"
  case "$6" in
    *'alert read:fatal'*|*'sslv3 alert '*|*'tlsv1 alert '*|*'tlsv13 alert '*) set -- "$1" "$2" "$3" "$4" "$5" alert "$7" ;;
    *'CONNECTION ESTABLISHED'*)
      case "$7" in
        124) set -- "$1" "$2" "$3" "$4" "$5" held "$7" ;;
        0) set -- "$1" "$2" "$3" "$4" "$5" closed "$7" ;;
        *) set -- "$1" "$2" "$3" "$4" "$5" failed "$7" ;;
      esac ;;
    *) set -- "$1" "$2" "$3" "$4" "$5" neither "$7" ;;
  esac
  case "$6" in
    held|closed) echo "(c) $6: the trusted member completed the handshake, as both policies should give" ;;
    failed) echo "(c) failed: the handshake completed, then the client exited $7 without a received alert or an expired 15s wait, an operational failure such as a reset; inconclusive"; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
    *) echo "(c) $6: the trusted member did not complete the handshake, so the positive control failed; inconclusive"; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3 ;;
  esac

  echo "(d) Cluster status: enter the administrator password at the prompt"
  if cypher-shell -a "$3" -u neo4j -d system 'SHOW SERVERS;'; then
    echo "(d) unclassified observation: the expected members must show state Enabled and health Available, and missing or unavailable members invalidate the positive control"
  else
    echo "cypher-shell exit $?: SHOW SERVERS did not complete, so the positive control failed; inconclusive"; [ "$5" = 1 ] || set -- "$1" "$2" "$3" "$4" 3
  fi
  echo "block exit $5; the SHOW SERVERS rows, each handshake's protocol, cipher and server verification, and the reason behind any generic alert are not classified, so judge them yourself and correlate them with the member's logs"
  exit "$5"
)
```

**REASONED outcomes:** in a disposable, network-isolated comparison, first enable cluster TLS with `client_auth=NONE` on every member: all three TLS probes should complete a handshake. Then use `client_auth=REQUIRE` with `trust_all=false` on every member: (a) must be rejected for lacking a client certificate, (b) for an untrusted issuer, and (c) must complete the handshake. This TLS-enabled baseline isolates the client-authentication control. Against the default TLS-disabled cluster policy, `s_client` cannot complete a TLS handshake; that failure is not evidence of peer authentication. See [policy settings and defaults](https://neo4j.com/docs/operations-manual/5/security/ssl-framework/#ssl-configuration).

For (a) and (b), look for a received fatal TLS alert, such as `certificate required`, `unknown ca`, `bad certificate`, or `handshake failure`; correlate generic alerts with the member's logs to establish the certificate rejection reason. For (c), require a negotiated protocol and cipher, verified server identity, and no subsequent client-certificate rejection. `Verification: OK` alone verifies only the server; in TLS 1.3 a client can print connection details before receiving the server's rejection. Inspect the full output and correlate the member's logs if acceptance is ambiguous. Refusal, DNS failure, reset, local key-loading failure, or timeout alone proves nothing about mutual TLS. Exit 124 only reports that the wait expired, even if the handshake completed first. These probes do not speak the cluster application protocol. See [TLS client-certificate validation](https://www.rfc-editor.org/rfc/rfc8446.html#section-4.4.2.4) and [TLS alerts](https://www.rfc-editor.org/rfc/rfc8446.html#section-6.2).

Run (d) in both states and after enabling the final policy on all members. The documented [`SHOW SERVERS` cluster check](https://neo4j.com/docs/operations-manual/5/clustering/setup/deploy/#cluster-example-configure-a-three-primary-cluster) must return the expected members with state `Enabled` and health `Available`. Missing or unavailable members invalidate the positive control. This checks cluster status, not every replication or routing operation; successful authorized discovery, replication, and routed-query comparisons remain REASONED from the cited cluster documentation, not observed. A closed port or failed cluster is not evidence that mutual TLS works.

### Transport, default password, and prompted bootstrap (REASONED: connector and authentication comparisons require the unavailable isolated Neo4j deployment and client tools)

**REASONED: requires an isolated fresh installation, a reachable TLS deployment, client tools, and an external test vantage, unavailable here.** Supply the signing CA as `ca.pem`. For a publicly trusted certificate only, the explicit `-CAfile ca.pem` and `--cacert ca.pem` options and the corresponding file-readability checks may be omitted if the clients' default stores already trust its issuer. Keep them for a private or self-signed CA. Run against the actual deployment hostname, including each relevant public IPv4/IPv6 path from another host.

The first password prompt below is deliberately for the public default password only. Never enter a real password into the plaintext test.

The OpenSSL command and Cypher Shell checks below assume `client_auth=NONE`. If Bolt requires mutual TLS, add `-cert client.crt -key client.key` to the guarded OpenSSL command, using a client certificate trusted by the server. Without it, the server can refuse the client even when OpenSSL prints `Verification: OK` for the server certificate. Use a certificate-capable client with its certificate configured for the remaining Bolt comparisons. Keep `-verify_hostname` and `-verify_return_error`: merely connecting with `s_client` does not enforce the required server identity checks.

```bash
(
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_NEO4J_HOST'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block; not probing"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "expected exactly one hostname; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
      echo "substitute the hostname inside the quotes; not probing"
      exit 2
      ;;
  esac
  [ -r ca.pem ] || { echo "provide the signing CA in ca.pem"; exit 2; }
  unset NEO4J_PASSWORD || { echo "cannot clear NEO4J_PASSWORD"; exit 2; }
  set +e                                # errexit off here, so a probe that ends nonzero is classified below instead of ending the block
  set -- "$1" 0                         # the 2nd value is the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 0

  if openssl s_client -connect "$1:7687" -servername "$1" \
    -verify_hostname "$1" -verify_return_error -CAfile ca.pem </dev/null; then
    echo "the TLS handshake on 7687 completed with certificate and hostname verification"
  else
    echo "s_client exit $?: the verified TLS handshake on 7687 did not complete; inconclusive"; set -- "$1" 3
  fi

  set -- "$1" "$2" "$(if curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 10 \
    -o /dev/null \
    -w 'http7474=%{http_code} exit=%{exitcode} err=%{errormsg}\n' \
    "http://$1:7474/"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "${3%%$'\n'*}" "${3##*$'\n'}"   # the status, curl's write-out line, then curl's exit status
  printf '%s\n' "$3"
  case "$4" in
    0) echo "FINDING: the 7474 endpoint answered over plaintext HTTP"; set -- "$1" 1 ;;
    7|28) echo "unclassified observation: 7474 did not answer; read err above, because a refusal or timeout counts only after confirming the intended host and path, alongside the working TLS service and the listener inventory" ;;
    *) echo "curl exit $4: neither an HTTP answer nor a refusal or timeout on 7474; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
  esac

  echo "Plaintext transport test: enter only the public default password neo4j."
  if cypher-shell -a "bolt://$1:7687" -u neo4j 'RETURN 1 AS ok;'; then
    echo "FINDING: the plaintext bolt:// query ran, so plaintext reached the service"; set -- "$1" 1
  else
    echo "plaintext test exit $?: unclassified observation: read the error above; a transport-layer failure is the pass, while an authentication error or a password-change requirement means plaintext reached the service, a finding"
  fi

  echo "Default-password test over TLS: enter neo4j at the password prompt."
  if cypher-shell -a "bolt+s://$1:7687" -u neo4j 'RETURN 1 AS ok;'; then
    echo "FINDING: the default password neo4j was accepted"; set -- "$1" 1
  else
    echo "default-password test exit $?: unclassified observation: read the error above; an authentication failure is the pass, a password-change requirement is a finding, and a transport failure or a temporary lockout is inconclusive"
  fi

  echo "Positive control over TLS: enter the rotated administrator password."
  if cypher-shell -a "bolt+s://$1:7687" -u neo4j 'RETURN 1 AS ok;'; then
    echo "the positive control returned its result over TLS"
  else
    echo "cypher-shell exit $?: the positive control over TLS failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3
  fi
  echo "block exit $2; the certificate details, the err text of a 7474 refusal or timeout, and the errors of the plaintext and default-password tests are not classified, so judge them yourself"
  exit "$2"
)
```

**REASONED comparisons:**

- With Bolt TLS `DISABLED`, the TLS handshake cannot establish the configured TLS service. With the fixed policy, certificate and hostname verification must succeed and the authenticated TLS query must return `ok=1`. A successful handshake alone does not prove that plaintext is refused.
- With plaintext Bolt accepted, the plaintext test reaches authentication: a query result, password-change requirement, or authentication error proves that plaintext reached the service. With `REQUIRED`, it must fail at the transport layer, while the TLS positive control succeeds.
- With the original HTTP endpoint exposed, the 7474 request returns an HTTP status. With the fixed policy, that endpoint must not answer. Curl exit `7` means a connection could not be established; it can also indicate a local socket or routing problem. Exit `6` is DNS failure and `28` is a timeout. These are inconclusive without evidence that the intended host and path were reached. A connection refusal is useful only after confirming the intended host and path, alongside the working TLS service and listener inventory.
- Before bootstrap rotation, the default password is accepted, including a response requiring a password change. After rotation, it must fail authentication while the replacement succeeds. Distinguish a temporary lockout from an invalid password; allow the configured lock period to expire before the positive control. During the isolated bootstrap reproduction, inspect process arguments to confirm the prompted secrets do not appear there.

The expected distinctions follow [connector TLS behavior](https://neo4j.com/docs/operations-manual/5/configuration/connectors/), [initial-password behavior](https://neo4j.com/docs/operations-manual/current/configuration/set-initial-password/), and [native authentication](https://neo4j.com/docs/operations-manual/current/authentication-authorization/).

### Interactive application and administrative checks (REASONED: Cypher Shell and the configured deployment are unavailable; session expectations follow the cited documentation)

**Requires Cypher Shell and the configured deployment, unavailable here.** This session prompts for the application password, and `--history in-memory` keeps its history out of files.

```bash
(
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_NEO4J_HOST'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block; not probing"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "expected exactly one hostname; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
      echo "substitute the hostname inside the quotes; not probing"
      exit 2
      ;;
  esac
  unset NEO4J_PASSWORD || { echo "cannot clear NEO4J_PASSWORD"; exit 2; }
  if cypher-shell -a "bolt+s://$1:7687" -u catalog_app -d neo4j --history in-memory; then
    set -- 0
  else
    echo "cypher-shell exit $?: the session failed or ended with an error, so later denials cannot be read against a working control; inconclusive"; set -- 3
  fi
  echo "block exit $1; the session's results, such as the ok=1 control and the denials below, are not classified, so judge them yourself"
  exit "$1"
)
```

For administrative work, replace the non-secret username with the administrator account. Use `-d system` for account and privilege administration and `-d neo4j` for the fixture queries. Community readers must use an existing Community account; the Enterprise setup above does not create a restricted Community account. See [Cypher Shell](https://neo4j.com/docs/operations-manual/current/cypher-shell/).

Start each application comparison with:

```cypher
RETURN 1 AS ok;
```

Expect `ok=1` in both states. Failure to connect or run this query prevents interpreting later denials as successful controls.

### Scoped graph access (REASONED: Enterprise privilege comparisons follow the cited documentation; no Enterprise runtime or seeded fixtures are available)

**REASONED, Enterprise-only: requires an Enterprise runtime and seeded fixtures, unavailable here.** In an empty disposable `neo4j` database, seed as an administrator:

```cypher
CREATE (:Product {
  sku: 'SECURECONFIG-SKU-1',
  name: 'Secureconfig test product',
  internalNote: 'SECURECONFIG_PRIVATE_PROPERTY_CANARY'
});

CREATE (:SecureconfigPrivateCanary {
  marker: 'SECURECONFIG_PRIVATE_NODE_CANARY'
});
```

As `catalog_app`, run:

```cypher
MATCH (p:Product)
RETURN p.sku, p.name, p.internalNote;

MATCH (n:SecureconfigPrivateCanary)
RETURN count(n);

CREATE (:SecureconfigWriteCanary);
```

Compare a disposable exposed account with broad read/write privileges against the fixed account holding only `catalog_reader` and the reviewed `PUBLIC` privileges.

**REASONED outcomes:** the exposed account reads the property canary, counts the unrelated node, and creates the write canary. With section 4 applied, `sku` and `name` remain readable, `internalNote` appears as `null`, the unrelated-node count is zero, and creation fails authorization. Confirm the fixtures and hidden property exist by running the reads as an administrator. Empty reads alone are insufficient. These restrictions can hide data rather than return authorization errors. See [privilege behavior](https://neo4j.com/docs/operations-manual/current/authentication-authorization/manage-privileges/) and [access-control limitations](https://neo4j.com/docs/operations-manual/current/authentication-authorization/limitations/).

Review `SHOW USER catalog_app PRIVILEGES AS COMMANDS;` as an administrator in both states. Record inherited privileges as well as the custom role.

### Procedure, function, and LOAD denials (REASONED: documented privilege comparisons need the unavailable Enterprise runtime, compatible UDF and readable CSV fixture)

**REASONED, Enterprise-only: requires an Enterprise runtime, a compatible installed UDF, and a known readable CSV fixture, unavailable here.** Test each denial independently against the same account before and after applying it:

```cypher
CALL db.labels();

RETURN apoc.text.join(['SECURECONFIG', 'UDF'], '_') AS canary;

LOAD CSV FROM 'file:///secureconfig-canary.csv' AS row
RETURN count(row);

RETURN 1 AS ok;
```

For the UDF comparison, use a compatible APOC installation with `apoc.text.join` loaded and permitted by the plugin allowlist. The function remains documented but is deprecated in Cypher 25. This fixture is for a disposable test; it is not a reason to install APOC in production. See [apoc.text.join](https://neo4j.com/docs/apoc/current/overview/apoc.text/apoc.text.join/).

Before the denials, require a successful procedure call, the UDF result `SECURECONFIG_UDF`, and the CSV's known nonzero row count. Keep file loading enabled throughout the isolated LOAD privilege comparison so a separate file setting cannot masquerade as privilege enforcement.

After each denial, require an authorization failure for the corresponding operation and a successful `RETURN 1 AS ok;`. Missing procedures, missing functions, unreadable files, and plugin allowlist failures do not demonstrate these privileges. See [db.labels](https://neo4j.com/docs/operations-manual/current/procedures/built-in-procedures/), [EXECUTE privileges](https://neo4j.com/docs/operations-manual/current/authentication-authorization/dbms-administration/dbms-execute-privileges/), [LOAD privileges](https://neo4j.com/docs/operations-manual/current/authentication-authorization/load-privileges/), and [LOAD CSV](https://neo4j.com/docs/cypher-manual/current/clauses/load-csv/).

Separately, to test the existing local-file setting, use an account whose LOAD privilege permits this fixture. The same CSV must load when `dbms.security.allow_csv_import_from_file_urls=true` and be rejected when it is `false`, while `RETURN 1 AS ok;` succeeds in both states. Do not attribute that rejection to the role denial.

### Transaction budgets (REASONED: documented budget comparisons need the unavailable runtime, calibrated workloads and concurrent clients)

**REASONED, Community and Enterprise: requires a disposable runtime, calibrated workloads, concurrent clients, and resource measurements, unavailable here.** Substitute positive integer workload sizes before submitting these queries interactively.

A candidate memory workload is:

```cypher
UNWIND range(1, REPLACE_WITH_ROW_COUNT) AS i
WITH collect({value: i}) AS rows
RETURN size(rows) AS rowCount;
```

Calibrate it with sufficient heap and larger test limits so it completes, then test each memory limit separately. For the database and server totals, use concurrent transactions and raise the other test limits enough to isolate the limit under examination. In particular, the example per-database limit can fire before the server limit on a single-database deployment.

**REASONED outcome:** a workload that completes with a larger budget is terminated with a memory-limit error when the isolated tracked limit is exceeded. A small query must still succeed. Record workload size, concurrency, heap, effective limits, and the actual error; an out-of-memory crash or timeout is not evidence of the intended memory guard. See [transaction memory limits](https://neo4j.com/docs/operations-manual/current/performance/memory-configuration/).

A candidate CPU workload for the timeout comparison is:

```cypher
UNWIND range(1, REPLACE_WITH_OUTER_COUNT) AS i
UNWIND range(1, REPLACE_WITH_INNER_COUNT) AS j
RETURN sum(i + j) AS total;
```

Calibrate a workload that completes in more than 30 seconds but less than 60 seconds under a larger test timeout. Keep memory limits from being the terminating condition. Compare a client transaction with no custom timeout under the larger server default, then under `db.transaction.timeout=30s`. The latter should terminate for timeout, while `RETURN 1 AS ok;` still succeeds.

Finally, repeat with an explicit 60-second client timeout. Cypher Shell 2025.12 or later supports adding `--transaction-timeout 60s` to the guarded interactive-session command. On current servers, that override should allow the calibrated workload to exceed the 30-second server default and complete. Record actual timings and errors; do not infer a hard server ceiling. See [transaction timeout behavior](https://neo4j.com/docs/operations-manual/current/database-internals/transaction-management/), [Cypher Shell timeout support](https://neo4j.com/docs/operations-manual/current/cypher-shell/), and [older-server exceptions](https://neo4j.com/docs/api/python-driver/current/api.html).

### Security events and query-log contents (REASONED: documented logging comparisons need unavailable Enterprise log access and a running deployment)

**REASONED, Enterprise-only: requires Enterprise log access and a running deployment, unavailable here.** Generate one failed login, one successful login, the privilege changes above, and the denied write. Correlate the account and timestamps with `security.log`. For successful-login retention, compare the event with successful-login logging disabled and enabled while keeping the authentication operation successful in both states.

In the guarded interactive session, set a non-secret parameter using the Cypher Shell command `:param {canary: 'SECURECONFIG_PARAMETER_CANARY'};`, then run:

```cypher
RETURN 'SECURECONFIG_LITERAL_CANARY' AS literal, $canary AS parameter;
```

Compare a disposable logging configuration that records parameter values and unobfuscated literals with section 7's policy. Clear cached queries as an administrator when changing literal obfuscation dynamically.

**REASONED outcome:** both queries return the expected values. Before the policy, the canaries are visible in the query log; afterward, the corresponding query events remain present but literal and parameter values are absent. Missing log events do not demonstrate obfuscation. See [query and security logging](https://neo4j.com/docs/operations-manual/current/monitoring/logging/) and [Cypher Shell parameters](https://neo4j.com/docs/operations-manual/current/cypher-shell/).

After that update, test error obfuscation separately with:

```cypher
RETURN date('SECURECONFIG_ERROR_CANARY');
```

This deliberately invalid date should produce a query error. Establish whether the error canary appears in the unprotected log, then enable error obfuscation and require the failure event to remain without that value. If the baseline does not expose the canary, the comparison is inconclusive. See [date parsing](https://neo4j.com/docs/cypher-manual/current/functions/temporal/) and [error obfuscation](https://neo4j.com/docs/operations-manual/current/configuration/configuration-settings/).

**REASONED, Community HTTP logging: requires a running HTTPS connector and log access, unavailable here.** Compare the authenticated request below with HTTP request logging disabled and enabled. The query must succeed in both states, with the corresponding request recorded when logging is enabled. This tests request logging only; it does not demonstrate Bolt or security auditing.

### HTTPS authentication (REASONED: documented Query API and legacy API comparisons need unavailable HTTPS deployment, trusted certificates and protected credentials)

**REASONED: requires HTTPS, trusted certificates, a protected credential file, and the Query API, unavailable here.** The transactional HTTP API endpoint `/db/neo4j/tx/commit` was deprecated in 5.26; deprecation does not mean every deployment has removed it. Prefer the Query API when enabled. It arrived in 5.19 and became enabled by default on self-managed installations in 5.25. See the [HTTP API deprecation](https://neo4j.com/docs/http-api/current/) and [Query API availability](https://neo4j.com/docs/query-api/current/).

Provision `neo4j-auth.header` through your secret-management mechanism as an owner-readable-only file containing the complete Authorization header for a valid database account. Do not construct it with a secret-bearing command-line argument. `ca.pem` contains the signing CA. For an interactive authenticated positive control, replacing `--header @neo4j-auth.header` with `--user neo4j` prompts for the password; remove the header-file check for that variant. Never append a password to the username. For publicly trusted certificates, the explicit CA option and file check may be omitted only when curl's default trust store suffices. Skip the HTTPS pairs when HTTPS is deliberately unavailable.

```bash
(
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_NEO4J_HOST'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block; not probing"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "expected exactly one hostname; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
      echo "substitute the hostname inside the quotes; not probing"
      exit 2
      ;;
  esac
  [ -r ca.pem ] || { echo "provide the signing CA in ca.pem"; exit 2; }
  [ -r neo4j-auth.header ] || { echo "provide the protected header file"; exit 2; }
  command -v python3 >/dev/null 2>&1 || { echo "python3 is not installed here; not probing"; exit 2; }
  set +e                                # errexit off here, so a request that ends nonzero is classified below instead of ending the block
  set -- "$1" 0                         # the 2nd value is the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 0
  set -- "$1" "$2" "$(if curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
    --cacert ca.pem -H 'Content-Type: application/json' \
    --data '{"statement":"RETURN 1 AS ok"}' \
    -w '\nhttp=%{http_code} exit=%{exitcode} err=%{errormsg}\n' \
    "https://$1:7473/db/neo4j/query/v2"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "${3%$'\n'*}" "${3##*$'\n'}"   # the status, the response with its write-out line, then curl's exit status
  printf '%s' "$3"
  # python3 parses the whole body as JSON, so text after a result fails the parse, and prints e for an errors member and r for exactly one ok=1 value; "if 1:" lets its lines be indented
  set -- "$1" "$2" "$(if printf '%s' "${3%$'\n'http=*}" | python3 -I -c 'if 1:
      import json, sys
      try: d = json.loads(sys.stdin.buffer.read())
      except (ValueError, RecursionError): d = None
      d = d if isinstance(d, dict) else {}
      t = d.get("data") if isinstance(d.get("data"), dict) else {}
      print("e" * ("errors" in d) + "r" * (json.dumps((t.get("fields"), t.get("values"))) == json.dumps((("ok",), ((1,),)))), end="")'
    then printf '\n0'; else printf '\n%s' "$?"; fi)" "$4" "${3##*http=}"   # the parsed body's marks and python3's exit status, curl's exit status, then the HTTP code
  set -- "$1" "$2" "${3%$'\n'*}" "$4" "${5%%[!0123456789]*}" "${3##*$'\n'}"   # the marks, curl's exit status, the HTTP code, then python3's exit status
  case "$4:$6:$5:$3" in
    0:0:401:*) echo "the anonymous query was refused with 401" ;;
    0:0:2??:r) echo "FINDING: the anonymous query was accepted with HTTP $5, so authentication is not enforced"; set -- "$1" 1 ;;
    0:0:2??:*) echo "HTTP $5 for the anonymous query without the ok=1 result alone (an errors member, or an empty or malformed body) is neither the 401 pass nor an accepted query, since HTTP success alone is not enough; inconclusive"; set -- "$1" 3 ;;
    0:0:*) echo "HTTP $5 for the anonymous query is neither the 401 pass nor an accepted query, and a 404 does not prove authentication enforcement; inconclusive"; set -- "$1" 3 ;;
    0:*) echo "python3 exit $6: the anonymous response could not be processed; inconclusive"; set -- "$1" 3 ;;
    *) echo "curl exit $4: the anonymous request failed, and a connection or TLS failure does not prove authentication enforcement; inconclusive"; set -- "$1" 3 ;;
  esac
  set -- "$1" "$2" "$(if curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
    --cacert ca.pem --header @neo4j-auth.header \
    -H 'Content-Type: application/json' \
    --data '{"statement":"RETURN 1 AS ok"}' \
    -w '\nhttp=%{http_code} exit=%{exitcode} err=%{errormsg}\n' \
    "https://$1:7473/db/neo4j/query/v2"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "${3%$'\n'*}" "${3##*$'\n'}"   # the status, the response with its write-out line, then curl's exit status
  printf '%s' "$3"
  set -- "$1" "$2" "$(if printf '%s' "${3%$'\n'http=*}" | python3 -I -c 'if 1:
      import json, sys
      try: d = json.loads(sys.stdin.buffer.read())
      except (ValueError, RecursionError): d = None
      d = d if isinstance(d, dict) else {}
      t = d.get("data") if isinstance(d.get("data"), dict) else {}
      print("e" * ("errors" in d) + "r" * (json.dumps((t.get("fields"), t.get("values"))) == json.dumps((("ok",), ((1,),)))), end="")'
    then printf '\n0'; else printf '\n%s' "$?"; fi)" "$4" "${3##*http=}"   # the parsed body's marks and python3's exit status, curl's exit status, then the HTTP code
  set -- "$1" "$2" "${3%$'\n'*}" "$4" "${5%%[!0123456789]*}" "${3##*$'\n'}"   # the marks, curl's exit status, the HTTP code, then python3's exit status
  case "$4:$6:$5:$3" in
    0:0:2??:e*) echo "HTTP $5 with an errors member: the authenticated query did not return ok=1, so the positive control failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
    0:0:2??:r) echo "the authenticated query returned ok=1" ;;
    0:0:*) echo "HTTP $5 without the expected ok=1 result, and a Query API 202 alone does not prove query success, so the positive control failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
    0:*) echo "python3 exit $6: the authenticated response could not be processed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
    *) echo "curl exit $4: the authenticated request failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
  esac
  echo "block exit $2; the response headers and bodies are not classified beyond the checks above, so judge them yourself"
  exit "$2"
)
```

**REASONED outcomes:** an exposed authentication-disabled test service returns the query result anonymously. With authentication enabled, the first request returns 401; the authenticated request must contain the expected `ok=1` result. A Query API 202 response alone does not prove query success: inspect the body for errors and the expected data. A 404 or connection/TLS failure does not prove authentication enforcement. See [authorization responses](https://neo4j.com/docs/query-api/current/authentication-authorization/) and [query response semantics](https://neo4j.com/docs/query-api/current/query/).

For deployments exposing the legacy transactional HTTP API, including Neo4j 5 versions predating the Query API, run this pair as well. When both APIs are enabled, test both. Its JSON uses `statements`, unlike the Query API's singular `statement`. See the [legacy query endpoint](https://neo4j.com/docs/http-api/current/query/) and [legacy authentication](https://neo4j.com/docs/http-api/current/authentication-authorization/).

```bash
(
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_NEO4J_HOST'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block; not probing"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "expected exactly one hostname; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
      echo "substitute the hostname inside the quotes; not probing"
      exit 2
      ;;
  esac
  [ -r ca.pem ] || { echo "provide the signing CA in ca.pem"; exit 2; }
  [ -r neo4j-auth.header ] || { echo "provide the protected header file"; exit 2; }
  command -v python3 >/dev/null 2>&1 || { echo "python3 is not installed here; not probing"; exit 2; }
  set +e                                # errexit off here, so a request that ends nonzero is classified below instead of ending the block
  set -- "$1" 0                         # the 2nd value is the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 0
  set -- "$1" "$2" "$(if curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
    --cacert ca.pem -H 'Content-Type: application/json' \
    --data '{"statements":[{"statement":"RETURN 1 AS ok"}]}' \
    -w '\nlegacy-no-auth=%{http_code} exit=%{exitcode} err=%{errormsg}\n' \
    "https://$1:7473/db/neo4j/tx/commit"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "${3%$'\n'*}" "${3##*$'\n'}"   # the status, the response with its write-out line, then curl's exit status
  printf '%s' "$3"
  # python3 parses the whole body as JSON, so text after a result fails the parse, and prints e for an empty errors array and r for exactly one ok=1 row; "if 1:" lets its lines be indented
  set -- "$1" "$2" "$(if printf '%s' "${3%$'\n'legacy-no-auth=*}" | python3 -I -c 'if 1:
      import json, sys
      try: d = json.loads(sys.stdin.buffer.read())
      except (ValueError, RecursionError): d = None
      d = d if isinstance(d, dict) else {}
      r = d.get("results") if isinstance(d.get("results"), list) else ()
      r = tuple((x.get("columns"), tuple(y.get("row") if isinstance(y, dict) else None for y in x.get("data")) if isinstance(x.get("data"), list) else None) if isinstance(x, dict) else None for x in r)
      print("e" * (d.get("errors") == list()) + "r" * (json.dumps(r) == json.dumps(((("ok",), ((1,),)),))), end="")'
    then printf '\n0'; else printf '\n%s' "$?"; fi)" "$4" "${3##*legacy-no-auth=}"   # the parsed body's marks and python3's exit status, curl's exit status, then the HTTP code
  set -- "$1" "$2" "${3%$'\n'*}" "$4" "${5%%[!0123456789]*}" "${3##*$'\n'}"   # the marks, curl's exit status, the HTTP code, then python3's exit status
  case "$4:$6:$5:$3" in
    0:0:401:*) echo "the anonymous legacy query was refused with 401" ;;
    0:0:2??:er) echo "FINDING: the anonymous legacy query was accepted with HTTP $5, so authentication is not enforced"; set -- "$1" 1 ;;
    0:0:2??:*) echo "HTTP $5 for the anonymous legacy query without ok=1 and an empty errors array (an error-only, empty or malformed body) is neither the 401 pass nor an accepted query, since HTTP success alone is not enough; inconclusive"; set -- "$1" 3 ;;
    0:0:*) echo "HTTP $5 for the anonymous legacy query is neither the 401 pass nor an accepted query (a missing endpoint proves nothing); inconclusive"; set -- "$1" 3 ;;
    0:*) echo "python3 exit $6: the anonymous legacy response could not be processed; inconclusive"; set -- "$1" 3 ;;
    *) echo "curl exit $4: the anonymous legacy request failed (a TLS error or connection failure proves nothing); inconclusive"; set -- "$1" 3 ;;
  esac
  set -- "$1" "$2" "$(if curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
    --cacert ca.pem --header @neo4j-auth.header \
    -H 'Content-Type: application/json' \
    --data '{"statements":[{"statement":"RETURN 1 AS ok"}]}' \
    -w '\nlegacy-auth=%{http_code} exit=%{exitcode} err=%{errormsg}\n' \
    "https://$1:7473/db/neo4j/tx/commit"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "${3%$'\n'*}" "${3##*$'\n'}"   # the status, the response with its write-out line, then curl's exit status
  printf '%s' "$3"
  set -- "$1" "$2" "$(if printf '%s' "${3%$'\n'legacy-auth=*}" | python3 -I -c 'if 1:
      import json, sys
      try: d = json.loads(sys.stdin.buffer.read())
      except (ValueError, RecursionError): d = None
      d = d if isinstance(d, dict) else {}
      r = d.get("results") if isinstance(d.get("results"), list) else ()
      r = tuple((x.get("columns"), tuple(y.get("row") if isinstance(y, dict) else None for y in x.get("data")) if isinstance(x.get("data"), list) else None) if isinstance(x, dict) else None for x in r)
      print("e" * (d.get("errors") == list()) + "r" * (json.dumps(r) == json.dumps(((("ok",), ((1,),)),))), end="")'
    then printf '\n0'; else printf '\n%s' "$?"; fi)" "$4" "${3##*legacy-auth=}"   # the parsed body's marks and python3's exit status, curl's exit status, then the HTTP code
  set -- "$1" "$2" "${3%$'\n'*}" "$4" "${5%%[!0123456789]*}" "${3##*$'\n'}"   # the marks, curl's exit status, the HTTP code, then python3's exit status
  case "$4:$6:$5:$3" in
    0:0:2??:er) echo "the authenticated legacy query returned ok=1 with an empty errors array" ;;
    0:0:*) echo "HTTP $5 without ok=1 and an empty errors array, and HTTP 200 alone does not demonstrate query success, so the positive control failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
    0:*) echo "python3 exit $6: the authenticated legacy response could not be processed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
    *) echo "curl exit $4: the authenticated legacy request failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
  esac
  echo "block exit $2; the response headers and bodies are not classified beyond the checks above, so judge them yourself"
  exit "$2"
)
```

**Requires a deployment with the legacy HTTP API, trusted certificates, and protected credentials, unavailable here.** With authentication disabled in a disposable baseline, the anonymous request returns the query result. With authentication enabled, it must return 401; the authenticated request must return `ok=1` with an empty `errors` array. HTTP 200 alone does not demonstrate query success. A missing endpoint, TLS error, connection failure, or an authentication failure without a working positive control is inconclusive. See [legacy authorization responses](https://neo4j.com/docs/http-api/current/authentication-authorization/) and [legacy query results](https://neo4j.com/docs/http-api/current/query/).

### Verification scope

REASONED: a scope summary for this Verify section, per the guide's cited Configure network connectors (Neo4j 5), Cypher Shell prompts, environment credentials, history, parameters, and timeouts, OpenSSL 3 TLS probe options, TLS 1.3 client-certificate validation and alerts, Transactional HTTP API deprecation and Query API availability entries and the other entries listed under Sources. No Neo4j service ran in the authoring environment, and the local checks that did run are recorded at the start of the Verify section. The comparisons below are REASONED from the cited Neo4j documentation and pinned sources; no service behaviour is claimed as observed.

| Check scope | Status, deployment comparison and prerequisites |
|---|---|
| Service comparisons | REASONED: the service comparisons listed in this cell, per the guide's cited Configure network connectors (Neo4j 5), OpenSSL 3 TLS probe options, TLS 1.3 client-certificate validation and alerts, Cypher Shell prompts, environment credentials, history, parameters, and timeouts, Transactional HTTP API deprecation and Query API availability entries and the other entries listed under Sources. The REASONED service comparisons listed in this cell: none ran, because the prerequisites this cell lists are absent from the authoring environment. REASONED, not demonstrated. Reproduce all Verify comparisons in disposable Community and Enterprise deployments (part 1 of 4): prompted bootstrap and process arguments; listeners, TLS, plaintext refusal, and default-password rotation. The verification step is to reproduce all Verify comparisons in disposable Community and Enterprise deployments (part 2 of 4): Enterprise standalone and cluster binds, Docker inheritance, discovery v1/v2, opt-in Prometheus, and cluster TLS rejection of untrusted peers with healthy authorized discovery, replication, and routing; scoped graph reads and denied writes; effective privileges. The verification step is to reproduce all Verify comparisons in disposable Community and Enterprise deployments (part 3 of 4): procedure/UDF/LOAD denials and the separate existing local-file setting; each memory budget and default/client timeout. The verification step is to reproduce all Verify comparisons in disposable Community and Enterprise deployments (part 4 of 4): security events, query literal/parameter/error obfuscation, Community HTTP request logging, and the Query API and legacy transactional HTTP API anonymous/authenticated pairs; mutual TLS where configured. Requires server and client runtimes, an Enterprise cluster as well as a standalone server, fixtures, compatible APOC, trusted certificates, protected credentials, concurrent workloads, log/process access, and an external network vantage. Record versions, exposed/fixed outcomes, matched positive controls, and errors. |

## Common mistakes

- `server.default_listen_address=0.0.0.0` set during installation "to test", with `neo4j`/`neo4j` still in place.
- Bolt TLS configured but left at `server.bolt.tls_level=OPTIONAL`, so `neo4j://` clients keep connecting in plaintext.
- HTTPS enabled while `server.http.enabled` stays `true`, leaving 7474 open beside 7473.
- Treating a separate Community username as a restricted account, or Enterprise's built-in `reader` as a database-specific role.
- Adding a narrow role without removing broader privileges inherited by the same account.
- Assuming read-only graph access also blocks procedures, UDFs, or data loading.
- Treating a default transaction timeout as an unoverrideable ceiling.
- Treating missing logs, empty query results, or connection failures as successful security checks.

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- Configure network connectors (Neo4j 5): https://neo4j.com/docs/operations-manual/5/configuration/connectors/
- Ports: https://neo4j.com/docs/operations-manual/current/configuration/ports/
- Set an initial password: https://neo4j.com/docs/operations-manual/current/configuration/set-initial-password/
- Exact configuration settings, defaults, editions, and error-obfuscation version (current-series error obfuscation since 2026.01.3): https://neo4j.com/docs/operations-manual/current/configuration/configuration-settings/
- Neo4j advisory GHSA-4j3g-rwwq-4p54 (CVE-2026-1622), error information not redacted by literal obfuscation; affects releases before 5.26.21 and 2026.01.3, fixed in them (checked December 2026): https://github.com/advisories/GHSA-4j3g-rwwq-4p54
- Neo4j advisory for CVE-2026-1337, unicode escaping in the query log, versions prior to 2026.01 (checked December 2026): https://neo4j.com/security/cve-2026-1337/
- Neo4j database release notes, latest releases 5.26.35 and 2026.11.0 when checked in December 2026: https://neo4j.com/release-notes/database/
- Neo4j 5 Cypher Shell options, `--history` takes a file path or `in-memory` (checked December 2026): https://neo4j.com/docs/operations-manual/5/tools/cypher-shell/
- Neo4j 5.26 (LTS), as of 2026-09-26, Enterprise cluster and monitoring ports: https://neo4j.com/docs/operations-manual/5/configuration/ports/#_cluster
- Neo4j 5.26 (LTS) cluster deployment and discovery-version conditions (discovery v2 deployment from 5.23): https://neo4j.com/docs/operations-manual/5/clustering/setup/deploy/#cluster-example-configure-a-three-primary-cluster
- OpenSSL 3 TLS probe options: https://docs.openssl.org/3.0/man1/openssl-s_client/
- TLS 1.3 client-certificate validation and alerts: https://www.rfc-editor.org/rfc/rfc8446.html
- Probe time limit and exit status: https://www.gnu.org/software/coreutils/manual/html_node/timeout-invocation.html
- Neo4j 5.26 (LTS) cluster SSL policy, certificates, and mutual authentication: https://neo4j.com/docs/operations-manual/5/security/ssl-framework/#ssl-cluster-config
- Pinned Dockerfile EXPOSE declarations, Debian: https://github.com/neo4j/docker-neo4j/blob/5359427c4f51d0d51cce5b048757a2c21e6f377e/docker-image-src/5/coredb/Dockerfile-debian#L53
- Pinned Dockerfile EXPOSE declarations, UBI 8: https://github.com/neo4j/docker-neo4j/blob/5359427c4f51d0d51cce5b048757a2c21e6f377e/docker-image-src/5/coredb/Dockerfile-ubi8#L90
- Pinned Dockerfile EXPOSE declarations, UBI 9: https://github.com/neo4j/docker-neo4j/blob/5359427c4f51d0d51cce5b048757a2c21e6f377e/docker-image-src/5/coredb/Dockerfile-ubi9#L89
- Neo4j 5.26 (LTS) configuration reference, cluster settings and advertised addresses, listener defaults, and error obfuscation since 5.26.21 (discovery selector/endpoints labelled 5.22): https://neo4j.com/docs/operations-manual/5/configuration/configuration-settings/
- Configuration changes in Neo4j 5 (minimum password length setting since 5.3): https://neo4j.com/docs/upgrade-migration-guide/current/version-5/changelogs/configuration-settings/
- SSL framework and certificate-verified connection schemes: https://neo4j.com/docs/operations-manual/current/security/ssl-framework/
- Authentication and native lockout configuration: https://neo4j.com/docs/operations-manual/current/authentication-authorization/
- Manage users and Community's implied administrator privileges: https://neo4j.com/docs/operations-manual/current/authentication-authorization/manage-users/
- Manage roles: https://neo4j.com/docs/operations-manual/current/authentication-authorization/manage-roles/
- Built-in roles and PUBLIC privileges: https://neo4j.com/docs/operations-manual/current/authentication-authorization/built-in-roles/
- Database access privileges: https://neo4j.com/docs/operations-manual/current/authentication-authorization/database-administration/
- MATCH and property-read privileges: https://neo4j.com/docs/operations-manual/current/authentication-authorization/privileges-reads/
- GRANT, DENY, and showing user privileges: https://neo4j.com/docs/operations-manual/current/authentication-authorization/manage-privileges/
- Access-control limitations and hidden properties: https://neo4j.com/docs/operations-manual/current/authentication-authorization/limitations/
- Procedure and user-defined function execution privileges: https://neo4j.com/docs/operations-manual/current/authentication-authorization/dbms-administration/dbms-execute-privileges/
- LOAD privileges (rolling documentation, checked September 2026): https://neo4j.com/docs/operations-manual/current/authentication-authorization/load-privileges/
- LOAD privilege introduction versions (LOAD ON ALL DATA since 5.13; CIDR privileges since 5.16): https://neo4j.com/docs/cypher-manual/5/deprecations-additions-removals-compatibility/
- Cypher Shell prompts, environment credentials, history, parameters, and timeouts (transaction-timeout since 2025.12): https://neo4j.com/docs/operations-manual/current/cypher-shell/
- Docker introduction and initial authentication: https://neo4j.com/docs/operations-manual/current/docker/introduction/
- Docker configuration and container listen addresses: https://neo4j.com/docs/operations-manual/current/docker/configuration/
- Official Neo4j 5 Docker entrypoint and default listen address: https://raw.githubusercontent.com/neo4j/docker-neo4j/5359427c4f51d0d51cce5b048757a2c21e6f377e/docker-image-src/5/coredb/docker-entrypoint.sh
- Single sign-on integration: https://neo4j.com/docs/operations-manual/current/authentication-authorization/sso-integration/
- LDAP integration: https://neo4j.com/docs/operations-manual/current/authentication-authorization/ldap-integration/
- Securing extensions and plugin loading: https://neo4j.com/docs/operations-manual/current/security/securing-extensions/
- APOC configuration and exact import-setting spelling: https://neo4j.com/docs/apoc/current/config/
- Protecting against SSRF, redirected from the original developer KB URL: https://support.neo4j.com/s/article/8584271681427-Protecting-against-Server-Side-Request-Forgery-SSRF
- APOC Extended JDBC outbound loading: https://neo4j.com/labs/apoc/5/overview/apoc.load/apoc.load.jdbc/
- APOC security, boosted execution, and SSRF: https://neo4j.com/docs/apoc/current/security-guidelines/
- Transaction memory limits and accounting: https://neo4j.com/docs/operations-manual/current/performance/memory-configuration/
- Transaction timeout behavior: https://neo4j.com/docs/operations-manual/current/database-internals/transaction-management/
- Driver transaction timeout overrides and older-server exceptions (server exception: 4.2 through 5.2 inclusive): https://neo4j.com/docs/api/python-driver/current/api.html
- Logging, edition availability, security events, and rotation: https://neo4j.com/docs/operations-manual/current/monitoring/logging/
- Enterprise online backup: https://neo4j.com/docs/operations-manual/current/backup-restore/online-backup/
- Transactional HTTP API deprecation (deprecated in 5.26): https://neo4j.com/docs/http-api/current/
- Legacy transactional HTTP API query payload and results: https://neo4j.com/docs/http-api/current/query/
- Legacy transactional HTTP API authentication: https://neo4j.com/docs/http-api/current/authentication-authorization/
- Query API availability (introduced in 5.19; enabled by default in 5.25): https://neo4j.com/docs/query-api/current/
- Query API authentication and authorization: https://neo4j.com/docs/query-api/current/authentication-authorization/
- Query API endpoint and response semantics: https://neo4j.com/docs/query-api/current/query/
- Built-in procedures, including db.labels and db.clearQueryCaches: https://neo4j.com/docs/operations-manual/current/procedures/built-in-procedures/
- APOC UDF test and Cypher 25 deprecation: https://neo4j.com/docs/apoc/current/overview/apoc.text/apoc.text.join/
- CREATE fixture syntax: https://neo4j.com/docs/cypher-manual/current/clauses/create/
- LOAD CSV syntax: https://neo4j.com/docs/cypher-manual/current/clauses/load-csv/
- UNWIND workload syntax: https://neo4j.com/docs/cypher-manual/current/clauses/unwind/
- Aggregating functions for fixture counts and workloads: https://neo4j.com/docs/cypher-manual/current/functions/aggregating/
- List functions, including range: https://neo4j.com/docs/cypher-manual/current/functions/list/
- Scalar functions, including size: https://neo4j.com/docs/cypher-manual/current/functions/scalar/
- Temporal date parsing for the error canary: https://neo4j.com/docs/cypher-manual/current/functions/temporal/


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- cluster: Neo4j Enterprise (5.26)
- neo5: Packaged Neo4j (5)
- password-min: Neo4j password setting minimum (5.3)
- load-min: Neo4j LOAD minimum (5.13)
- cidr-min: Neo4j CIDR LOAD minimum (5.16)
- shell-timeout: Cypher Shell timeout minimum (2025.12)
- driver-history: Neo4j server timeout exception (4.2 through 5.2)
- errors5: Neo4j 5 error-obfuscation fix (5.26.21)
- errors-current: Neo4j current error-obfuscation fix (2026.01.3)
- http-deprecated: Neo4j HTTP API deprecation (5.26)
- query-min: Neo4j Query API minimum (5.19)
- query-default: Neo4j Query API default minimum (5.25)
- cypher: Cypher UDF deprecation (25)
- docs: Neo4j documentation (unknown)
- docker: Neo4j Docker entrypoint (5359427c4f51d0d51cce5b048757a2c21e6f377e)
- ssrf: Neo4j SSRF guidance (unknown)
- apoc: APOC documentation (unknown)
- openssl: OpenSSL (3)
- tls: TLS RFC 8446 (unknown)
- timeout: timeout (unknown)

Claims (full source mapping in the JSON block below):

- packaged-bind (REASONED; neo5): Packaged Neo4j 5 defaults to localhost; a widened shared bind exposes enabled connectors.
- auth-default (REASONED; docs): Authentication defaults on with neo4j/neo4j; rotate before remote access and reserve auth disabling for isolated recovery.
- bolt-default (REASONED; docs): Bolt defaults to :7687 with TLS DISABLED; an omitted connector host inherits the shared listen address.
- http-default (REASONED; docs): Plaintext HTTP defaults enabled on :7474; HTTPS is disabled by default on :7473.
- docker-bind (REASONED; docker, docs): The pinned Docker entrypoint defaults the shared listen host to 0.0.0.0; publication and firewall determine host exposure.
- docker-auth (REASONED; docs): NEO4J_AUTH initializes a new database, does not rotate an existing password, and none disables authentication; deliver secrets outside argv.
- bootstrap (REASONED; docs): Use isolated loopback Cypher Shell --change-password prompts; set-initial-password is first-start-only and takes an exposed positional password.
- credential-input (REASONED; docs): Guide advice: unset ambient NEO4J_PASSWORD for prompts; automation may supply it through the environment, never expanded into -p, with local-inspection limits.
- password-min (REASONED; docs, password-min): Default minimum password length is 8; auth_minimum_password_length was introduced in 5.3 and does not make eight characters a recommendation.
- backup (REASONED; docs): Enterprise online backup defaults explicitly to 127.0.0.1:6362 and does not inherit a widened shared host; Community has no online-backup listener.
- discovery (REASONED; cluster): Enterprise discovery v1 listens on hostless :5000 when active and is deprecated since 5.23. Guide advice: inventory standalone servers too.
- shipping (REASONED; cluster): Enterprise transaction shipping/catch-up uses :6000, also serving backups and discovery v2; default replication is unauthenticated.
- raft (REASONED; cluster): Enterprise Raft listens on hostless :7000, including on standalone Enterprise deployments.
- routing (REASONED; cluster): Server-side routing uses additional Bolt :7688 when enabled; dbms.routing.enabled defaults true.
- advertising (REASONED; cluster): Cluster listen hosts inherit the shared localhost default; advertised addresses separately inherit localhost and must be peer-reachable with matching ports.
- discovery-version (REASONED; cluster): In 5.26 discovery defaults V1_ONLY; V2_ONLY shares 6000, mixed modes run both. Deployment docs say v2 from 5.23, while selector/endpoints are labelled 5.22.
- cluster-isolation (REASONED; cluster): Restrict cluster listeners to members with firewall allowlists; single-server overrides retain explicit loopback on 5000/6000/7000/7688.
- cluster-tls (REASONED; cluster): The disabled-by-default cluster SSL policy covers discovery, shipping, Raft and routing; client_auth=REQUIRE acts only after enabling it.
- cluster-certificates (REASONED; cluster): Use distinct protected PKCS#8 PEM keys, leaf-first certificate chains, trusted/revoked directories and both server/client EKUs; retain trust_all=false.
- backup-tls (REASONED; cluster, docs): Cluster TLS does not enable the separate backup SSL scope on 6362 or replace Bolt/HTTPS policies.
- prometheus (REASONED; cluster): Enterprise Prometheus defaults disabled and explicitly localhost:2004; hostless :2004 inherits the shared host. Cluster SSL does not establish metrics protection.
- graphite (REASONED; cluster): Graphite :2003 is a disabled-by-default outbound destination, not a Neo4j listener.
- jvm-listeners (REASONED; cluster): JMX 3637 and debugging 5005 require explicit JVM options. Guide advice: leave remote management/debugging out of the baseline.
- docker-cluster (REASONED; docker, cluster): Docker widens hostless cluster listeners but not explicit backup/Prometheus hosts; Enterprise defaults cluster advertisements to container hostname and maps legacy variables.
- docker-overrides (REASONED; docker, docs): Explicit settings override Docker defaults, then environment overrides files; NEO4J_ maps underscores to __ and dots to _ for the four loopback overrides.
- docker-expose (REASONED; docker): All three pinned Dockerfiles EXPOSE only 7474/7473/7687; EXPOSE is neither the full listener inventory nor a firewall.
- client-certificates (REASONED; docs): Use policy-specific PKCS#8 PEM keys and certificates, service ownership and modes 0400/0644; legacy PKCS#1 is deprecated.
- bolt-required (REASONED; docs): Enable the Bolt SSL policy and set tls_level=REQUIRED; OPTIONAL still accepts plaintext.
- https-policy (REASONED; docs): Enable HTTPS with its own certificate policy and disable server.http.enabled to remove plaintext HTTP.
- bolt-mtls (REASONED; docs): Client_auth=NONE uses server TLS plus database credentials; REQUIRE adds client certificates and needs trusted certificates and certificate-capable clients.
- community-users (REASONED; docs): Separate Community users all have implied administrator privileges. Guide advice: application or fronting controls must enforce end-user authorization.
- lockout (REASONED; docs): Native authentication defaults to three failed attempts and a 5s lock; these settings do not establish an external IdP lockout policy.
- enterprise-role (REASONED; docs): Built-in reader is broad across databases; custom catalog_reader grants database ACCESS and MATCH only for Product sku/name to a fresh catalog_app.
- effective-privileges (REASONED; docs): A narrow role does not remove broader roles. Guide advice: inspect effective grants including PUBLIC before switching the application.
- mfa (REASONED; docs): Native passwords lack a second factor; Enterprise OIDC can enforce IdP MFA, LDAP simple alone cannot, and alternate paths must not bypass MFA.
- public-execute (REASONED; docs): Default Enterprise PUBLIC grants procedure, UDF and data-loading access; read-only graph privileges alone do not restrict these capabilities.
- execute-denials (REASONED; docs): DENY EXECUTE PROCEDURES/FUNCTIONS blocks those capabilities for catalog_reader; built-in functions remain available and narrower grants cannot override matching denials.
- load-denial (REASONED; docs, load-min, cidr-min): DENY LOAD ON ALL DATA needs Enterprise 5.13 or later; CIDR-specific privileges arrived in 5.16.
- boosted (REASONED; apoc): The APOC security guidelines recommend avoiding boosted procedure execution in APOC. Guide advice: do not grant applications boosted execution. APOC boosted procedures can bypass graph and loading restrictions.
- plugin-loading (REASONED; docs): Keep procedures.unrestricted empty unless reviewed and narrow procedures.allowlist from its * default; loading controls do not create Community per-user privileges.
- apoc-file (REASONED; apoc): For Neo4j 5+, APOC settings belong in apoc.conf; defaults import.file.enabled=false and import.file.use_neo4j_config=true retain file/import-directory checks.
- csv-file (REASONED; docs): allow_csv_import_from_file_urls defaults true. Guide advice: disable unnecessary local LOAD CSV. Configuration references take precedence over conflicting APOC overview wording.
- outbound (REASONED; docs, apoc, ssrf): LOAD CSV and APOC HTTP/JDBC can cause SSRF; JDBC needs APOC Extended and a compatible driver. Restrict egress and use compatible cypher_ip_blocklist support.
- memory-transaction (REASONED; docs): db.memory.transaction.max=64m is an example per-transaction tracked-memory budget, not a default or exact process-memory limit.
- memory-database (REASONED; docs): db.memory.transaction.total.max=256m is an example aggregate per-database transaction budget; size against heap and workload.
- memory-server (REASONED; docs): dbms.memory.transaction.total.max=512m is an example server-wide transaction budget; tracked-limit violations terminate transactions.
- timeout (REASONED; docs, driver-history): db.transaction.timeout=30s is an example default, not a hard client ceiling; servers 4.2 through 5.2 ignore larger overrides per the driver reference.
- security-log (REASONED; docs): Enterprise security.log with authentication records logins, administration and authorization failures. Guide advice: retain successful logins with log_successful_authentication=true.
- query-log (REASONED; docs): Enterprise query logging VERBOSE is the documented current default and records starts/finishes; protect logs and review server-logs.xml rotation.
- query-secrets (REASONED; docs): Disable parameter and early raw logging and enable literal obfuscation; clearQueryCaches makes dynamic literal changes affect cached queries.
- error-obfuscation (REASONED; errors5, errors-current): A fixed flaw (CVE-2026-1622) left error information unredacted despite literal obfuscation. Guide advice: update to the latest release of your line, set obfuscate_errors, and treat obfuscated logs as sensitive.
- http-log (REASONED; docs): Community optional HTTP request logging applies only with HTTP/HTTPS and does not supply equivalent Bolt, query or security auditing.
- local-guards (DEMONSTRATED; docs): Historical guard-only checks rejected placeholders and malformed marker/count inputs in six guarded blocks; no Neo4j service behavior was demonstrated. Those checks covered an earlier form of the guarded blocks, whose refusals exited with status 1; the current form is covered by gate-suite bash -n and ShellCheck passes and drafting stub runs.
- tls-schemes (REASONED; docs): neo4j+s and bolt+s verify certificates; +ssc skips verification. Cypher Shell trust configuration is independent of OpenSSL/curl CA options.
- verify-listeners (REASONED; docs, cluster, docker): Confirm working Bolt/HTTPS, absent HTTP, Enterprise loopback backup, conditional cluster/Prometheus ports and Docker namespace/publication controls; an empty inventory is insufficient.
- verify-cluster-tls (REASONED; cluster, openssl, tls, timeout): Compare cluster TLS client_auth NONE with REQUIRE: no certificate and untrusted issuer must be rejected while a trusted member completes a verified handshake.
- cluster-probe-limits (REASONED; openssl, tls, timeout): Guide advice: inspect fatal alerts and member logs. Server Verification OK, timeout 124 or transport failure alone does not prove client acceptance or rejection.
- verify-cluster-health (REASONED; cluster, docs): SHOW SERVERS must retain expected Enabled/Available members in both states; protocol-level discovery, replication and routing comparisons remain unobserved.
- verify-bolt (REASONED; docs): Verified handshake and authenticated TLS query must succeed; plaintext must fail at transport under REQUIRED, not merely at authentication.
- verify-http-off (REASONED; docs): An exposed 7474 endpoint answers HTTP; fixed HTTP is absent, with target/path confirmation and working TLS controls needed to interpret connection failures.
- verify-password (REASONED; docs): Default password acceptance before rotation must become authentication refusal while the replacement succeeds; account for lockout and inspect prompted-secret argv.
- verify-session (REASONED; docs): The guarded session prompts for the application password and keeps history in memory, as the 5.26 shell documents.
- verify-query-control (REASONED; docs): RETURN 1 must succeed before interpreting later denials; administrative work uses system and fixture queries use neo4j.
- verify-graph (REASONED; docs): Known fixtures distinguish broad access from sku/name-only reads: hidden property null, unrelated-node count zero and write refusal, with administrator fixture controls.
- verify-procedure (REASONED; docs): An available db.labels call must succeed before the isolated EXECUTE PROCEDURES denial and fail authorization afterward while RETURN 1 succeeds.
- verify-udf (REASONED; docs, apoc, cypher): A loaded permitted apoc.text.join must return SECURECONFIG_UDF before denial and fail authorization afterward; it is deprecated in Cypher 25.
- verify-load (REASONED; docs): Guide advice: use a known readable CSV with file loading enabled to isolate LOAD denial; separately test the file-setting toggle with an account allowed to LOAD.
- verify-memory (REASONED; docs): Guide advice: calibrate a workload that completes at larger budgets; isolate each memory limit with concurrent transactions and retain a small-query control. OOM or timeout is inconclusive.
- verify-timeout (REASONED; docs, shell-timeout, driver-history): Calibrated work must time out under the 30s default but complete with a 60s override on current servers; Cypher Shell transaction-timeout needs 2025.12+.
- verify-security-log (REASONED; docs): Guide advice: correlate failed/successful logins, privilege changes and denied writes; compare successful-login logging off/on while authentication succeeds in both states.
- verify-query-log (REASONED; docs): Literal/parameter canaries disappear under the policy while query events and results remain; missing log events do not prove obfuscation.
- verify-error-log (REASONED; docs): The invalid date must expose its error canary before obfuscation and retain the failure event without it afterward; a non-exposing baseline is inconclusive.
- verify-http-log (REASONED; docs): Community HTTP logging off/on must preserve the successful authenticated HTTPS request and record it when enabled; this says nothing about Bolt auditing.
- query-api-version (REASONED; query-min, query-default, http-deprecated): Query API arrived in 5.19 and became enabled by default in 5.25; the legacy transactional API was deprecated in 5.26, not universally removed.
- verify-query-api (REASONED; docs): On HTTPS 7473 /db/neo4j/query/v2, anonymous queries work with auth disabled and return 401 when enabled; valid credentials must return ok=1, not merely HTTP 202.
- verify-legacy (REASONED; docs): When /db/neo4j/tx/commit is enabled, test its statements payload too: anonymous 401 with auth enabled and authenticated ok=1 plus empty errors; HTTP 200 alone is insufficient.

````json
{
  "schema": 1,
  "checked": "2026-09-26",
  "documentation_checked": "2026-09",
  "body_sha256": "ee549e3c97329d9d26d602e49c8d49a58539b5746df1718279db1f21d1366600",
  "components": {
    "cluster": {
      "name": "Neo4j Enterprise",
      "basis": "5.26",
      "sources": {
        "s0a9b520e7dd9": "https://neo4j.com/docs/operations-manual/5/configuration/ports/#_cluster",
        "scb82a1e6034e": "https://neo4j.com/docs/operations-manual/5/clustering/setup/deploy/#cluster-example-configure-a-three-primary-cluster",
        "s3b91bd83988a": "https://neo4j.com/docs/operations-manual/5/security/ssl-framework/#ssl-cluster-config",
        "s213150a93a9b": "https://neo4j.com/docs/operations-manual/5/configuration/configuration-settings/"
      }
    },
    "neo5": {
      "name": "Packaged Neo4j",
      "basis": "5",
      "sources": {
        "s45afc735a153": "https://neo4j.com/docs/operations-manual/5/configuration/connectors/"
      }
    },
    "password-min": {
      "name": "Neo4j password setting minimum",
      "basis": "5.3",
      "sources": {
        "s39c40121233d": "https://neo4j.com/docs/upgrade-migration-guide/current/version-5/changelogs/configuration-settings/"
      }
    },
    "load-min": {
      "name": "Neo4j LOAD minimum",
      "basis": "5.13",
      "sources": {
        "se48a10ba1e9a": "https://neo4j.com/docs/cypher-manual/5/deprecations-additions-removals-compatibility/"
      }
    },
    "cidr-min": {
      "name": "Neo4j CIDR LOAD minimum",
      "basis": "5.16",
      "sources": {
        "se48a10ba1e9a": "https://neo4j.com/docs/cypher-manual/5/deprecations-additions-removals-compatibility/"
      }
    },
    "shell-timeout": {
      "name": "Cypher Shell timeout minimum",
      "basis": "2025.12",
      "sources": {
        "s27aabf32542c": "https://neo4j.com/docs/operations-manual/current/cypher-shell/"
      }
    },
    "driver-history": {
      "name": "Neo4j server timeout exception",
      "basis": "4.2 through 5.2",
      "sources": {
        "s2508ef9d0d44": "https://neo4j.com/docs/api/python-driver/current/api.html"
      }
    },
    "errors5": {
      "name": "Neo4j 5 error-obfuscation fix",
      "basis": "5.26.21",
      "sources": {
        "s213150a93a9b": "https://neo4j.com/docs/operations-manual/5/configuration/configuration-settings/"
      }
    },
    "errors-current": {
      "name": "Neo4j current error-obfuscation fix",
      "basis": "2026.01.3",
      "sources": {
        "sf356a53bcdde": "https://neo4j.com/docs/operations-manual/current/configuration/configuration-settings/"
      }
    },
    "http-deprecated": {
      "name": "Neo4j HTTP API deprecation",
      "basis": "5.26",
      "sources": {
        "s0ac4757c97b1": "https://neo4j.com/docs/http-api/current/"
      }
    },
    "query-min": {
      "name": "Neo4j Query API minimum",
      "basis": "5.19",
      "sources": {
        "sa27cfcb0609b": "https://neo4j.com/docs/query-api/current/"
      }
    },
    "query-default": {
      "name": "Neo4j Query API default minimum",
      "basis": "5.25",
      "sources": {
        "sa27cfcb0609b": "https://neo4j.com/docs/query-api/current/"
      }
    },
    "cypher": {
      "name": "Cypher UDF deprecation",
      "basis": "25",
      "sources": {
        "s656e3faa465c": "https://neo4j.com/docs/apoc/current/overview/apoc.text/apoc.text.join/"
      }
    },
    "docs": {
      "name": "Neo4j documentation",
      "basis": "unknown",
      "sources": {
        "s45afc735a153": "https://neo4j.com/docs/operations-manual/5/configuration/connectors/",
        "s6e25ca2b57e6": "https://neo4j.com/docs/operations-manual/current/configuration/ports/",
        "s08d51abe6a73": "https://neo4j.com/docs/operations-manual/current/configuration/set-initial-password/",
        "sf356a53bcdde": "https://neo4j.com/docs/operations-manual/current/configuration/configuration-settings/",
        "s9114febb4116": "https://neo4j.com/docs/operations-manual/current/security/ssl-framework/",
        "sa684352a8ce2": "https://neo4j.com/docs/operations-manual/current/authentication-authorization/",
        "s7dcb6ce12fb7": "https://neo4j.com/docs/operations-manual/current/authentication-authorization/manage-users/",
        "scc9ead4d865a": "https://neo4j.com/docs/operations-manual/current/authentication-authorization/manage-roles/",
        "sdf6a150be16d": "https://neo4j.com/docs/operations-manual/current/authentication-authorization/built-in-roles/",
        "s39011db1efd2": "https://neo4j.com/docs/operations-manual/current/authentication-authorization/database-administration/",
        "s349a76dad225": "https://neo4j.com/docs/operations-manual/current/authentication-authorization/privileges-reads/",
        "s49e57b8da0e8": "https://neo4j.com/docs/operations-manual/current/authentication-authorization/manage-privileges/",
        "s41d90cbaf5bd": "https://neo4j.com/docs/operations-manual/current/authentication-authorization/limitations/",
        "s216b761855ea": "https://neo4j.com/docs/operations-manual/current/authentication-authorization/dbms-administration/dbms-execute-privileges/",
        "sd1cbea2cf003": "https://neo4j.com/docs/operations-manual/current/authentication-authorization/load-privileges/",
        "s27aabf32542c": "https://neo4j.com/docs/operations-manual/current/cypher-shell/",
        "s200cedac25ea": "https://neo4j.com/docs/operations-manual/5/tools/cypher-shell/",
        "sa88393321e84": "https://neo4j.com/docs/operations-manual/current/docker/introduction/",
        "s189dd64eedf0": "https://neo4j.com/docs/operations-manual/current/docker/configuration/",
        "s87f690765c5e": "https://neo4j.com/docs/operations-manual/current/authentication-authorization/sso-integration/",
        "s9868bfc264b4": "https://neo4j.com/docs/operations-manual/current/authentication-authorization/ldap-integration/",
        "sa3a72e7400b3": "https://neo4j.com/docs/operations-manual/current/security/securing-extensions/",
        "s8ae91f812f5b": "https://neo4j.com/docs/operations-manual/current/performance/memory-configuration/",
        "s85f3aab61748": "https://neo4j.com/docs/operations-manual/current/database-internals/transaction-management/",
        "s849558d7ac94": "https://neo4j.com/docs/operations-manual/current/monitoring/logging/",
        "sb0ddc8887396": "https://neo4j.com/docs/operations-manual/current/backup-restore/online-backup/",
        "s4f9d1acd790a": "https://neo4j.com/docs/http-api/current/query/",
        "s527f81176145": "https://neo4j.com/docs/http-api/current/authentication-authorization/",
        "s95e2a6b71cc7": "https://neo4j.com/docs/query-api/current/authentication-authorization/",
        "seb0695092581": "https://neo4j.com/docs/query-api/current/query/",
        "s9f0fd7367ed5": "https://neo4j.com/docs/operations-manual/current/procedures/built-in-procedures/",
        "s45b3067e825e": "https://neo4j.com/docs/cypher-manual/current/clauses/create/",
        "s915f2ec50a7d": "https://neo4j.com/docs/cypher-manual/current/clauses/load-csv/",
        "s244dc312864d": "https://neo4j.com/docs/cypher-manual/current/clauses/unwind/",
        "s30abf38e206e": "https://neo4j.com/docs/cypher-manual/current/functions/aggregating/",
        "s6afe6e03243e": "https://neo4j.com/docs/cypher-manual/current/functions/list/",
        "s8df4293b9d1d": "https://neo4j.com/docs/cypher-manual/current/functions/scalar/",
        "sbc262b364399": "https://neo4j.com/docs/cypher-manual/current/functions/temporal/"
      }
    },
    "docker": {
      "name": "Neo4j Docker entrypoint",
      "basis": "5359427c4f51d0d51cce5b048757a2c21e6f377e",
      "sources": {
        "sc85aeddf6446": "https://github.com/neo4j/docker-neo4j/blob/5359427c4f51d0d51cce5b048757a2c21e6f377e/docker-image-src/5/coredb/Dockerfile-debian#L53",
        "sf120b320c41f": "https://github.com/neo4j/docker-neo4j/blob/5359427c4f51d0d51cce5b048757a2c21e6f377e/docker-image-src/5/coredb/Dockerfile-ubi8#L90",
        "s313b08920171": "https://github.com/neo4j/docker-neo4j/blob/5359427c4f51d0d51cce5b048757a2c21e6f377e/docker-image-src/5/coredb/Dockerfile-ubi9#L89",
        "s67d863435d75": "https://raw.githubusercontent.com/neo4j/docker-neo4j/5359427c4f51d0d51cce5b048757a2c21e6f377e/docker-image-src/5/coredb/docker-entrypoint.sh"
      }
    },
    "ssrf": {
      "name": "Neo4j SSRF guidance",
      "basis": "unknown",
      "sources": {
        "sfc06984e6e27": "https://support.neo4j.com/s/article/8584271681427-Protecting-against-Server-Side-Request-Forgery-SSRF"
      }
    },
    "apoc": {
      "name": "APOC documentation",
      "basis": "unknown",
      "sources": {
        "s41842145484e": "https://neo4j.com/docs/apoc/current/config/",
        "s5667c070a781": "https://neo4j.com/labs/apoc/5/overview/apoc.load/apoc.load.jdbc/",
        "s3d201e2d8cd7": "https://neo4j.com/docs/apoc/current/security-guidelines/",
        "s656e3faa465c": "https://neo4j.com/docs/apoc/current/overview/apoc.text/apoc.text.join/"
      }
    },
    "openssl": {
      "name": "OpenSSL",
      "basis": "3",
      "sources": {
        "s00aaf106164f": "https://docs.openssl.org/3.0/man1/openssl-s_client/"
      }
    },
    "tls": {
      "name": "TLS RFC 8446",
      "basis": "unknown",
      "sources": {
        "se28608fb71a7": "https://www.rfc-editor.org/rfc/rfc8446.html"
      }
    },
    "timeout": {
      "name": "timeout",
      "basis": "unknown",
      "sources": {
        "s8844a42d0596": "https://www.gnu.org/software/coreutils/manual/html_node/timeout-invocation.html"
      }
    }
  },
  "claims": {
    "packaged-bind": {"text": "Packaged Neo4j 5 defaults to localhost; a widened shared bind exposes enabled connectors.", "components": ["neo5"], "sources": ["neo5:s45afc735a153"], "status": "REASONED"},
    "auth-default": {"text": "Authentication defaults on with neo4j/neo4j; rotate before remote access and reserve auth disabling for isolated recovery.", "components": ["docs"], "sources": ["docs:s08d51abe6a73", "docs:sa684352a8ce2"], "status": "REASONED"},
    "bolt-default": {"text": "Bolt defaults to :7687 with TLS DISABLED; an omitted connector host inherits the shared listen address.", "components": ["docs"], "sources": ["docs:s45afc735a153"], "status": "REASONED"},
    "http-default": {"text": "Plaintext HTTP defaults enabled on :7474; HTTPS is disabled by default on :7473.", "components": ["docs"], "sources": ["docs:s45afc735a153"], "status": "REASONED"},
    "docker-bind": {"text": "The pinned Docker entrypoint defaults the shared listen host to 0.0.0.0; publication and firewall determine host exposure.", "components": ["docker", "docs"], "sources": ["docker:s67d863435d75", "docs:s189dd64eedf0"], "status": "REASONED"},
    "docker-auth": {"text": "NEO4J_AUTH initializes a new database, does not rotate an existing password, and none disables authentication; deliver secrets outside argv.", "components": ["docs"], "sources": ["docs:sa88393321e84"], "status": "REASONED"},
    "bootstrap": {"text": "Use isolated loopback Cypher Shell --change-password prompts; set-initial-password is first-start-only and takes an exposed positional password.", "components": ["docs"], "sources": ["docs:s08d51abe6a73", "docs:s27aabf32542c"], "status": "REASONED"},
    "credential-input": {"text": "Guide advice: unset ambient NEO4J_PASSWORD for prompts; automation may supply it through the environment, never expanded into -p, with local-inspection limits.", "components": ["docs"], "sources": ["docs:s27aabf32542c"], "status": "REASONED"},
    "password-min": {"text": "Default minimum password length is 8; auth_minimum_password_length was introduced in 5.3 and does not make eight characters a recommendation.", "components": ["docs", "password-min"], "sources": ["docs:sa684352a8ce2", "password-min:s39c40121233d"], "status": "REASONED"},
    "backup": {"text": "Enterprise online backup defaults explicitly to 127.0.0.1:6362 and does not inherit a widened shared host; Community has no online-backup listener.", "components": ["docs"], "sources": ["docs:sf356a53bcdde", "docs:sb0ddc8887396"], "status": "REASONED"},
    "discovery": {"text": "Enterprise discovery v1 listens on hostless :5000 when active and is deprecated since 5.23. Guide advice: inventory standalone servers too.", "components": ["cluster"], "sources": ["cluster:s0a9b520e7dd9", "cluster:s213150a93a9b"], "status": "REASONED"},
    "shipping": {"text": "Enterprise transaction shipping/catch-up uses :6000, also serving backups and discovery v2; default replication is unauthenticated.", "components": ["cluster"], "sources": ["cluster:s0a9b520e7dd9", "cluster:scb82a1e6034e", "cluster:s213150a93a9b"], "status": "REASONED"},
    "raft": {"text": "Enterprise Raft listens on hostless :7000, including on standalone Enterprise deployments.", "components": ["cluster"], "sources": ["cluster:s0a9b520e7dd9", "cluster:s213150a93a9b"], "status": "REASONED"},
    "routing": {"text": "Server-side routing uses additional Bolt :7688 when enabled; dbms.routing.enabled defaults true.", "components": ["cluster"], "sources": ["cluster:s0a9b520e7dd9", "cluster:s213150a93a9b"], "status": "REASONED"},
    "advertising": {"text": "Cluster listen hosts inherit the shared localhost default; advertised addresses separately inherit localhost and must be peer-reachable with matching ports.", "components": ["cluster"], "sources": ["cluster:s213150a93a9b"], "status": "REASONED"},
    "discovery-version": {"text": "In 5.26 discovery defaults V1_ONLY; V2_ONLY shares 6000, mixed modes run both. Deployment docs say v2 from 5.23, while selector/endpoints are labelled 5.22.", "components": ["cluster"], "sources": ["cluster:scb82a1e6034e", "cluster:s213150a93a9b"], "status": "REASONED"},
    "cluster-isolation": {"text": "Restrict cluster listeners to members with firewall allowlists; single-server overrides retain explicit loopback on 5000/6000/7000/7688.", "components": ["cluster"], "sources": ["cluster:s0a9b520e7dd9", "cluster:s213150a93a9b"], "status": "REASONED"},
    "cluster-tls": {"text": "The disabled-by-default cluster SSL policy covers discovery, shipping, Raft and routing; client_auth=REQUIRE acts only after enabling it.", "components": ["cluster"], "sources": ["cluster:s3b91bd83988a", "cluster:s213150a93a9b"], "status": "REASONED"},
    "cluster-certificates": {"text": "Use distinct protected PKCS#8 PEM keys, leaf-first certificate chains, trusted/revoked directories and both server/client EKUs; retain trust_all=false.", "components": ["cluster"], "sources": ["cluster:s3b91bd83988a"], "status": "REASONED"},
    "backup-tls": {"text": "Cluster TLS does not enable the separate backup SSL scope on 6362 or replace Bolt/HTTPS policies.", "components": ["cluster", "docs"], "sources": ["cluster:s3b91bd83988a", "cluster:s213150a93a9b", "docs:s9114febb4116"], "status": "REASONED"},
    "prometheus": {"text": "Enterprise Prometheus defaults disabled and explicitly localhost:2004; hostless :2004 inherits the shared host. Cluster SSL does not establish metrics protection.", "components": ["cluster"], "sources": ["cluster:s0a9b520e7dd9", "cluster:s213150a93a9b"], "status": "REASONED"},
    "graphite": {"text": "Graphite :2003 is a disabled-by-default outbound destination, not a Neo4j listener.", "components": ["cluster"], "sources": ["cluster:s0a9b520e7dd9", "cluster:s213150a93a9b"], "status": "REASONED"},
    "jvm-listeners": {"text": "JMX 3637 and debugging 5005 require explicit JVM options. Guide advice: leave remote management/debugging out of the baseline.", "components": ["cluster"], "sources": ["cluster:s0a9b520e7dd9"], "status": "REASONED"},
    "docker-cluster": {"text": "Docker widens hostless cluster listeners but not explicit backup/Prometheus hosts; Enterprise defaults cluster advertisements to container hostname and maps legacy variables.", "components": ["docker", "cluster"], "sources": ["docker:s67d863435d75", "cluster:s213150a93a9b"], "status": "REASONED"},
    "docker-overrides": {"text": "Explicit settings override Docker defaults, then environment overrides files; NEO4J_ maps underscores to __ and dots to _ for the four loopback overrides.", "components": ["docker", "docs"], "sources": ["docker:s67d863435d75", "docs:s189dd64eedf0"], "status": "REASONED"},
    "docker-expose": {"text": "All three pinned Dockerfiles EXPOSE only 7474/7473/7687; EXPOSE is neither the full listener inventory nor a firewall.", "components": ["docker"], "sources": ["docker:sc85aeddf6446", "docker:sf120b320c41f", "docker:s313b08920171"], "status": "REASONED"},
    "client-certificates": {"text": "Use policy-specific PKCS#8 PEM keys and certificates, service ownership and modes 0400/0644; legacy PKCS#1 is deprecated.", "components": ["docs"], "sources": ["docs:s9114febb4116"], "status": "REASONED"},
    "bolt-required": {"text": "Enable the Bolt SSL policy and set tls_level=REQUIRED; OPTIONAL still accepts plaintext.", "components": ["docs"], "sources": ["docs:s45afc735a153", "docs:s9114febb4116"], "status": "REASONED"},
    "https-policy": {"text": "Enable HTTPS with its own certificate policy and disable server.http.enabled to remove plaintext HTTP.", "components": ["docs"], "sources": ["docs:s45afc735a153", "docs:s9114febb4116"], "status": "REASONED"},
    "bolt-mtls": {"text": "Client_auth=NONE uses server TLS plus database credentials; REQUIRE adds client certificates and needs trusted certificates and certificate-capable clients.", "components": ["docs"], "sources": ["docs:s9114febb4116"], "status": "REASONED"},
    "community-users": {"text": "Separate Community users all have implied administrator privileges. Guide advice: application or fronting controls must enforce end-user authorization.", "components": ["docs"], "sources": ["docs:s7dcb6ce12fb7"], "status": "REASONED"},
    "lockout": {"text": "Native authentication defaults to three failed attempts and a 5s lock; these settings do not establish an external IdP lockout policy.", "components": ["docs"], "sources": ["docs:sa684352a8ce2"], "status": "REASONED"},
    "enterprise-role": {"text": "Built-in reader is broad across databases; custom catalog_reader grants database ACCESS and MATCH only for Product sku/name to a fresh catalog_app.", "components": ["docs"], "sources": ["docs:s7dcb6ce12fb7", "docs:scc9ead4d865a", "docs:sdf6a150be16d", "docs:s39011db1efd2", "docs:s349a76dad225"], "status": "REASONED"},
    "effective-privileges": {"text": "A narrow role does not remove broader roles. Guide advice: inspect effective grants including PUBLIC before switching the application.", "components": ["docs"], "sources": ["docs:sdf6a150be16d", "docs:s49e57b8da0e8"], "status": "REASONED"},
    "mfa": {"text": "Native passwords lack a second factor; Enterprise OIDC can enforce IdP MFA, LDAP simple alone cannot, and alternate paths must not bypass MFA.", "components": ["docs"], "sources": ["docs:s87f690765c5e", "docs:s9868bfc264b4"], "status": "REASONED"},
    "public-execute": {"text": "Default Enterprise PUBLIC grants procedure, UDF and data-loading access; read-only graph privileges alone do not restrict these capabilities.", "components": ["docs"], "sources": ["docs:sdf6a150be16d", "docs:s216b761855ea", "docs:sd1cbea2cf003"], "status": "REASONED"},
    "execute-denials": {"text": "DENY EXECUTE PROCEDURES/FUNCTIONS blocks those capabilities for catalog_reader; built-in functions remain available and narrower grants cannot override matching denials.", "components": ["docs"], "sources": ["docs:s49e57b8da0e8", "docs:s216b761855ea"], "status": "REASONED"},
    "load-denial": {"text": "DENY LOAD ON ALL DATA needs Enterprise 5.13 or later; CIDR-specific privileges arrived in 5.16.", "components": ["docs", "load-min", "cidr-min"], "sources": ["docs:sd1cbea2cf003", "load-min:se48a10ba1e9a", "cidr-min:se48a10ba1e9a"], "status": "REASONED"},
    "boosted": {"text": "The APOC security guidelines recommend avoiding boosted procedure execution in APOC. Guide advice: do not grant applications boosted execution. APOC boosted procedures can bypass graph and loading restrictions.", "components": ["apoc"], "sources": ["apoc:s3d201e2d8cd7"], "status": "REASONED"},
    "plugin-loading": {"text": "Keep procedures.unrestricted empty unless reviewed and narrow procedures.allowlist from its * default; loading controls do not create Community per-user privileges.", "components": ["docs"], "sources": ["docs:sf356a53bcdde", "docs:sa3a72e7400b3"], "status": "REASONED"},
    "apoc-file": {"text": "For Neo4j 5+, APOC settings belong in apoc.conf; defaults import.file.enabled=false and import.file.use_neo4j_config=true retain file/import-directory checks.", "components": ["apoc"], "sources": ["apoc:s41842145484e"], "status": "REASONED"},
    "csv-file": {"text": "allow_csv_import_from_file_urls defaults true. Guide advice: disable unnecessary local LOAD CSV. Configuration references take precedence over conflicting APOC overview wording.", "components": ["docs"], "sources": ["docs:sf356a53bcdde"], "status": "REASONED"},
    "outbound": {"text": "LOAD CSV and APOC HTTP/JDBC can cause SSRF; JDBC needs APOC Extended and a compatible driver. Restrict egress and use compatible cypher_ip_blocklist support.", "components": ["docs", "apoc", "ssrf"], "sources": ["docs:s915f2ec50a7d", "apoc:s5667c070a781", "apoc:s3d201e2d8cd7", "ssrf:sfc06984e6e27"], "status": "REASONED"},
    "memory-transaction": {"text": "db.memory.transaction.max=64m is an example per-transaction tracked-memory budget, not a default or exact process-memory limit.", "components": ["docs"], "sources": ["docs:sf356a53bcdde", "docs:s8ae91f812f5b"], "status": "REASONED"},
    "memory-database": {"text": "db.memory.transaction.total.max=256m is an example aggregate per-database transaction budget; size against heap and workload.", "components": ["docs"], "sources": ["docs:sf356a53bcdde", "docs:s8ae91f812f5b"], "status": "REASONED"},
    "memory-server": {"text": "dbms.memory.transaction.total.max=512m is an example server-wide transaction budget; tracked-limit violations terminate transactions.", "components": ["docs"], "sources": ["docs:sf356a53bcdde", "docs:s8ae91f812f5b"], "status": "REASONED"},
    "timeout": {"text": "db.transaction.timeout=30s is an example default, not a hard client ceiling; servers 4.2 through 5.2 ignore larger overrides per the driver reference.", "components": ["docs", "driver-history"], "sources": ["docs:sf356a53bcdde", "docs:s85f3aab61748", "driver-history:s2508ef9d0d44"], "status": "REASONED"},
    "security-log": {"text": "Enterprise security.log with authentication records logins, administration and authorization failures. Guide advice: retain successful logins with log_successful_authentication=true.", "components": ["docs"], "sources": ["docs:s849558d7ac94"], "status": "REASONED"},
    "query-log": {"text": "Enterprise query logging VERBOSE is the documented current default and records starts/finishes; protect logs and review server-logs.xml rotation.", "components": ["docs"], "sources": ["docs:s849558d7ac94"], "status": "REASONED"},
    "query-secrets": {"text": "Disable parameter and early raw logging and enable literal obfuscation; clearQueryCaches makes dynamic literal changes affect cached queries.", "components": ["docs"], "sources": ["docs:s849558d7ac94", "docs:s9f0fd7367ed5"], "status": "REASONED"},
    "error-obfuscation": {"text": "A fixed flaw (CVE-2026-1622) left error information unredacted despite literal obfuscation. Guide advice: update to the latest release of your line, set obfuscate_errors, and treat obfuscated logs as sensitive.", "components": ["errors5", "errors-current"], "sources": ["errors5:s213150a93a9b", "errors-current:sf356a53bcdde"], "status": "REASONED"},
    "http-log": {"text": "Community optional HTTP request logging applies only with HTTP/HTTPS and does not supply equivalent Bolt, query or security auditing.", "components": ["docs"], "sources": ["docs:s849558d7ac94"], "status": "REASONED"},
    "local-guards": {"text": "Historical guard-only checks rejected placeholders and malformed marker/count inputs in six guarded blocks; no Neo4j service behavior was demonstrated. Those checks covered an earlier form of the guarded blocks, whose refusals exited with status 1; the current form is covered by gate-suite bash -n and ShellCheck passes and drafting stub runs.", "components": ["docs"], "sources": ["docs:s27aabf32542c"], "status": "DEMONSTRATED", "evidence": "Guard-only checks exercised placeholder and malformed marker/count rejection in all six guarded blocks."},
    "tls-schemes": {"text": "neo4j+s and bolt+s verify certificates; +ssc skips verification. Cypher Shell trust configuration is independent of OpenSSL/curl CA options.", "components": ["docs"], "sources": ["docs:s9114febb4116", "docs:s27aabf32542c"], "status": "REASONED"},
    "verify-listeners": {"text": "Confirm working Bolt/HTTPS, absent HTTP, Enterprise loopback backup, conditional cluster/Prometheus ports and Docker namespace/publication controls; an empty inventory is insufficient.", "components": ["docs", "cluster", "docker"], "sources": ["docs:s6e25ca2b57e6", "docs:sb0ddc8887396", "cluster:s0a9b520e7dd9", "cluster:s213150a93a9b", "docker:s67d863435d75"], "status": "REASONED", "verify": [1]},
    "verify-cluster-tls": {"text": "Compare cluster TLS client_auth NONE with REQUIRE: no certificate and untrusted issuer must be rejected while a trusted member completes a verified handshake.", "components": ["cluster", "openssl", "tls", "timeout"], "sources": ["cluster:s3b91bd83988a", "cluster:s213150a93a9b", "openssl:s00aaf106164f", "tls:se28608fb71a7", "timeout:s8844a42d0596"], "status": "REASONED", "verify": [2]},
    "cluster-probe-limits": {"text": "Guide advice: inspect fatal alerts and member logs. Server Verification OK, timeout 124 or transport failure alone does not prove client acceptance or rejection.", "components": ["openssl", "tls", "timeout"], "sources": ["openssl:s00aaf106164f", "tls:se28608fb71a7", "timeout:s8844a42d0596"], "status": "REASONED", "verify": [2]},
    "verify-cluster-health": {"text": "SHOW SERVERS must retain expected Enabled/Available members in both states; protocol-level discovery, replication and routing comparisons remain unobserved.", "components": ["cluster", "docs"], "sources": ["cluster:scb82a1e6034e", "docs:s27aabf32542c"], "status": "REASONED", "verify": [2]},
    "verify-bolt": {"text": "Verified handshake and authenticated TLS query must succeed; plaintext must fail at transport under REQUIRED, not merely at authentication.", "components": ["docs"], "sources": ["docs:s45afc735a153", "docs:s9114febb4116"], "status": "REASONED", "verify": [3]},
    "verify-http-off": {"text": "An exposed 7474 endpoint answers HTTP; fixed HTTP is absent, with target/path confirmation and working TLS controls needed to interpret connection failures.", "components": ["docs"], "sources": ["docs:s45afc735a153", "docs:s6e25ca2b57e6"], "status": "REASONED", "verify": [3]},
    "verify-password": {"text": "Default password acceptance before rotation must become authentication refusal while the replacement succeeds; account for lockout and inspect prompted-secret argv.", "components": ["docs"], "sources": ["docs:s08d51abe6a73", "docs:sa684352a8ce2", "docs:s27aabf32542c"], "status": "REASONED", "verify": [3]},
    "verify-session": {"text": "The guarded session prompts for the application password and keeps history in memory, as the 5.26 shell documents.", "components": ["docs"], "sources": ["docs:s27aabf32542c", "docs:s200cedac25ea"], "status": "REASONED", "verify": [4]},
    "verify-query-control": {"text": "RETURN 1 must succeed before interpreting later denials; administrative work uses system and fixture queries use neo4j.", "components": ["docs"], "sources": ["docs:s27aabf32542c"], "status": "REASONED"},
    "verify-graph": {"text": "Known fixtures distinguish broad access from sku/name-only reads: hidden property null, unrelated-node count zero and write refusal, with administrator fixture controls.", "components": ["docs"], "sources": ["docs:s349a76dad225", "docs:s49e57b8da0e8", "docs:s41d90cbaf5bd", "docs:s45b3067e825e"], "status": "REASONED"},
    "verify-procedure": {"text": "An available db.labels call must succeed before the isolated EXECUTE PROCEDURES denial and fail authorization afterward while RETURN 1 succeeds.", "components": ["docs"], "sources": ["docs:s216b761855ea", "docs:s9f0fd7367ed5"], "status": "REASONED"},
    "verify-udf": {"text": "A loaded permitted apoc.text.join must return SECURECONFIG_UDF before denial and fail authorization afterward; it is deprecated in Cypher 25.", "components": ["docs", "apoc", "cypher"], "sources": ["docs:s216b761855ea", "apoc:s656e3faa465c", "cypher:s656e3faa465c"], "status": "REASONED"},
    "verify-load": {"text": "Guide advice: use a known readable CSV with file loading enabled to isolate LOAD denial; separately test the file-setting toggle with an account allowed to LOAD.", "components": ["docs"], "sources": ["docs:sf356a53bcdde", "docs:sd1cbea2cf003", "docs:s915f2ec50a7d"], "status": "REASONED"},
    "verify-memory": {"text": "Guide advice: calibrate a workload that completes at larger budgets; isolate each memory limit with concurrent transactions and retain a small-query control. OOM or timeout is inconclusive.", "components": ["docs"], "sources": ["docs:s8ae91f812f5b", "docs:s244dc312864d", "docs:s30abf38e206e", "docs:s6afe6e03243e", "docs:s8df4293b9d1d"], "status": "REASONED"},
    "verify-timeout": {"text": "Calibrated work must time out under the 30s default but complete with a 60s override on current servers; Cypher Shell transaction-timeout needs 2025.12+.", "components": ["docs", "shell-timeout", "driver-history"], "sources": ["docs:s85f3aab61748", "docs:s244dc312864d", "docs:s30abf38e206e", "docs:s6afe6e03243e", "shell-timeout:s27aabf32542c", "driver-history:s2508ef9d0d44"], "status": "REASONED"},
    "verify-security-log": {"text": "Guide advice: correlate failed/successful logins, privilege changes and denied writes; compare successful-login logging off/on while authentication succeeds in both states.", "components": ["docs"], "sources": ["docs:s849558d7ac94"], "status": "REASONED"},
    "verify-query-log": {"text": "Literal/parameter canaries disappear under the policy while query events and results remain; missing log events do not prove obfuscation.", "components": ["docs"], "sources": ["docs:s27aabf32542c", "docs:s849558d7ac94", "docs:s9f0fd7367ed5"], "status": "REASONED"},
    "verify-error-log": {"text": "The invalid date must expose its error canary before obfuscation and retain the failure event without it afterward; a non-exposing baseline is inconclusive.", "components": ["docs"], "sources": ["docs:sf356a53bcdde", "docs:sbc262b364399"], "status": "REASONED"},
    "verify-http-log": {"text": "Community HTTP logging off/on must preserve the successful authenticated HTTPS request and record it when enabled; this says nothing about Bolt auditing.", "components": ["docs"], "sources": ["docs:s849558d7ac94"], "status": "REASONED", "verify": [5]},
    "query-api-version": {"text": "Query API arrived in 5.19 and became enabled by default in 5.25; the legacy transactional API was deprecated in 5.26, not universally removed.", "components": ["query-min", "query-default", "http-deprecated"], "sources": ["query-min:sa27cfcb0609b", "query-default:sa27cfcb0609b", "http-deprecated:s0ac4757c97b1"], "status": "REASONED"},
    "verify-query-api": {"text": "On HTTPS 7473 /db/neo4j/query/v2, anonymous queries work with auth disabled and return 401 when enabled; valid credentials must return ok=1, not merely HTTP 202.", "components": ["docs"], "sources": ["docs:s95e2a6b71cc7", "docs:seb0695092581"], "status": "REASONED", "verify": [5]},
    "verify-legacy": {"text": "When /db/neo4j/tx/commit is enabled, test its statements payload too: anonymous 401 with auth enabled and authenticated ok=1 plus empty errors; HTTP 200 alone is insufficient.", "components": ["docs"], "sources": ["docs:s4f9d1acd790a", "docs:s527f81176145"], "status": "REASONED", "verify": [6]}
  }
}
````
<!-- version-basis:end -->
