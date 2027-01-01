# MySQL and MariaDB: TLS and authentication

MySQL and MariaDB are relational databases that applications use to store their data. This guide helps your AI assistant make sure a server is configured securely: a private bind address, TLS required, scoped accounts with anonymous access removed, password validation enabled, file loading restricted, and clients connecting with verification.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/mysql.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against MySQL reference 8.4, 8.0, 9.7, and 26.7, MySQL Docker package mysql-8.4.9, and MariaDB package source mariadb-11.8.9; 2 further sources are pinned to a commit and 1 carries no recorded version. Metadata reviewed 2026-09-26; documentation checked September 2026. The guide records 58 claims: 2 demonstrated by a check that ran; 56 reasoned from cited sources and any earlier-form run (not a live demonstration of the shipped form).

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

The dates above are the guide's own; passages marked November or December 2026 were checked then.

Default posture: keep the server on `127.0.0.1` and open it to remote clients only deliberately, with TLS required. Oracle documents MySQL's `bind_address` default as `*`; do not assume a package has already restricted it. [MySQL server variables](https://dev.mysql.com/doc/refman/8.4/en/server-system-variables.html#sysvar_bind_address).

## 1. Server TLS

MySQL can generate missing certificate/key files at startup under its documented auto-generation conditions. Inspect the effective settings:

```sql
SHOW GLOBAL VARIABLES LIKE '%ssl%';
```

The auto-generated server certificate does not carry your deployment hostname, so the identity-verifying client below (`--ssl-mode=VERIFY_IDENTITY`) rejects it. Install a certificate covering the hostname clients connect to, such as `db.example.com`. [MySQL certificate generation](https://dev.mysql.com/doc/refman/8.4/en/creating-ssl-rsa-files-using-mysql.html).

To use your own certificate ([free-certificates.md](free-certificates.md) or [self-signed.md](self-signed.md)) and refuse cleartext TCP connections, set these options in `/etc/mysql/mysql.conf.d/mysqld.cnf`, or the equivalent for your packaging:

```ini
[mysqld]
bind_address = 127.0.0.1
mysqlx_bind_address = 127.0.0.1
require_secure_transport = ON
tls_version = TLSv1.2,TLSv1.3
ssl_ca = /etc/mysql/certs/ca.pem
ssl_cert = /etc/mysql/certs/server-cert.pem
ssl_key = /etc/mysql/certs/server-key.pem
```

Widen the bind addresses only deliberately. Omit `mysqlx_bind_address` on MariaDB. The TLS version list requires a compatible TLS library; MySQL supports TLSv1.3 from 8.0.16 with OpenSSL 1.1.1 or later. MariaDB's TLSv1.3 support also depends on its TLS library. Restart after applying this startup configuration. [MySQL secure connections](https://dev.mysql.com/doc/mysql-secure-deployment-guide/8.0/en/secure-deployment-secure-connections.html), [MariaDB TLS variables](https://mariadb.com/docs/server/security/encryption/data-in-transit-encryption/ssltls-system-variables).

Global `require_secure_transport` permits Unix sockets, but MySQL account-level `REQUIRE SSL` takes precedence and prevents that account from connecting through a Unix socket. [MySQL transport requirements](https://dev.mysql.com/doc/refman/8.4/en/server-system-variables.html#sysvar_require_secure_transport).

MariaDB introduced `require_secure_transport` in 10.5.2. MariaDB 11.4 changed automatic TLS setup and client verification; its zero-configuration behavior requires compatible server and client versions and authentication plugins. Do not assume older clients receive the same protection. Explicit CA-based configuration remains useful across mixed deployments. [MariaDB transport requirements](https://mariadb.com/docs/server/server-management/variables-and-modes/server-system-variables#require_secure_transport), [MariaDB automatic TLS](https://mariadb.com/docs/server/security/encryption/data-in-transit-encryption/zero-configuration-ssl).

MySQL 8.0, 8.4, 9.7 and 26.7 enable the X Plugin by default. It has a separate listener: `mysqlx_port` defaults to `33060`, and `mysqlx_bind_address` defaults to `*`, every interface. The classic protocol's `bind_address` does not restrict it. Set both bind addresses, as above, or disable an unused X Plugin with `mysqlx = OFF`. These X Plugin options require a restart. [MySQL 8.0 X Plugin options](https://dev.mysql.com/doc/refman/8.0/en/x-plugin-options-system-variables.html), [MySQL 8.4 X Plugin options](https://dev.mysql.com/doc/refman/8.4/en/x-plugin-options-system-variables.html), [MySQL 9.7 X Plugin options](https://dev.mysql.com/doc/refman/9.7/en/x-plugin-options-system-variables.html), [MySQL 26.7 X Plugin options](https://dev.mysql.com/doc/refman/26.7/en/x-plugin-options-system-variables.html).

MariaDB does not implement MySQL's X Protocol. Omit MySQL-specific X Plugin options: an unknown option can prevent MariaDB from starting. [MariaDB protocol differences](https://mariadb.com/docs/server/reference/clientserver-protocol/mariadb-protocol-differences-with-mysql), [MariaDB startup troubleshooting](https://mariadb.com/docs/server/server-management/starting-and-stopping-mariadb/what-to-do-if-mariadb-doesnt-start).

The official Docker images start wider. The MySQL images (8.4, 9.7 and innovation at the pinned commit) install Oracle's Docker server package, whose `my.cnf` (checked in the 8.4.9, 9.7.2 and 26.7.0 sources) sets no bind address. The MySQL images' `bind_address` and `mysqlx_bind_address` therefore keep their `*` defaults (in 8.4, 9.7 and 26.7 alike) and the classic and X Protocol ports (3306 and 33060 by default) listen on every address, unless an argument or an option file (such as one mounted in `/etc/mysql/conf.d/`) changes that: the matching bind address, `skip_networking`, or `mysqlx=OFF` for the X Protocol port. The MariaDB images (10.6 through 13.1) comment out every `bind-address` line in the Ubuntu variants' configuration, including the package's `127.0.0.1`, and the UBI variants' packaged configuration leaves it commented, so unless an argument or an option file sets a bind address or `skip_networking`, the server listens on the IPv4 wildcard address, and on the IPv6 one where the container has IPv6. When either entrypoint initializes a new data directory, the root host (`MYSQL_ROOT_HOST`; on MariaDB, `MARIADB_ROOT_HOST` or `MYSQL_ROOT_HOST`; `_FILE` forms accepted) is `%` when neither the variable nor its `_FILE` form supplies a value. A `_FILE` naming an empty file leaves the root host empty at that initialization, and then no remote root account is created, unless on MariaDB the `MARIADB_` form, which takes precedence, supplies a value. Either entrypoint, when it initializes a new data directory with any non-empty root host value other than `localhost`, creates a root account for that host (`root@'%'` by default) with `GRANT ALL ON *.* ... WITH GRANT OPTION` (MariaDB also grants `PROXY`) and the root password. Initialization requires a root password (on MariaDB, or its hash), a random one, or the empty-password variable (`MYSQL_ALLOW_EMPTY_PASSWORD`; MariaDB also accepts `MARIADB_ALLOW_EMPTY_ROOT_PASSWORD`). With none of the others set, any non-empty value of that variable, even `no`, lets initialization proceed, and the remote root account is created with an empty password. Set a root password or a random one, set the root host to `localhost` unless remote root is needed, never set the empty-password variable, and publish the ports only to host loopback or a private network.

## 2. Per-account requirements

Require TLS, or a client certificate, at the account level as a second control. For existing accounts:

```sql
ALTER USER 'app'@'10.0.0.10' REQUIRE SSL;
-- Alternatively, for an existing batch account using mutual TLS:
ALTER USER 'batch'@'10.0.0.11' REQUIRE X509;
```

Use the source address the database actually sees. MySQL deprecates `%` and `_` wildcards in account host values; prefer explicit addresses and use a deliberate network range only when required. [MySQL account names](https://dev.mysql.com/doc/refman/8.4/en/account-names.html), [MySQL account requirements](https://dev.mysql.com/doc/refman/8.4/en/alter-user.html).

### Create a scoped runtime account

A compromised application should reach only the tables and operations it needs. Create a separate runtime account for the application's source host; keep migrations and account administration in separate accounts.

The SQL below is an administrative template. Replace secret placeholders with generated secrets satisfying the configured policy, and enter password-bearing SQL through an authenticated client's input. Never put it in a shell command or a client `-e` argument. Client login passwords use the interactive `-p` prompt with no value.

MySQL 8.0/8.4:

```sql
CREATE USER 'app'@'10.0.0.10'
  IDENTIFIED WITH caching_sha2_password BY 'REPLACE_WITH_RANDOM_SECRET'
  REQUIRE SSL;

GRANT SELECT, INSERT, UPDATE, DELETE
  ON app.orders TO 'app'@'10.0.0.10';
```

Remove operations the application does not need. Repeat grants for individual required tables. Do not substitute `*.*`, `ALL PRIVILEGES`, or `WITH GRANT OPTION`. Creating this account does not remove an existing `'app'@'%'` account or its privileges; review and retire the old account after cutover. [MySQL CREATE USER](https://dev.mysql.com/doc/refman/8.4/en/create-user.html), [MySQL GRANT](https://dev.mysql.com/doc/refman/8.4/en/grant.html).

For MariaDB 10.4+ deployments whose clients support `ed25519`, install the authentication plugin once if absent, then create the account:

```sql
INSTALL SONAME 'auth_ed25519';

CREATE USER 'app'@'10.0.0.10'
  IDENTIFIED VIA ed25519 USING PASSWORD('REPLACE_WITH_RANDOM_SECRET')
  REQUIRE SSL;

GRANT SELECT, INSERT, UPDATE, DELETE
  ON app.orders TO 'app'@'10.0.0.10';
```

Check connector compatibility before migration. MariaDB added the `PASSWORD()` form for `ed25519` in 10.4. Its ordinary `IDENTIFIED BY` behavior is not MySQL's `caching_sha2_password` default. [MariaDB ed25519](https://mariadb.com/docs/server/reference/plugins/authentication-plugins/authentication-plugin-ed25519), [MariaDB CREATE USER](https://mariadb.com/docs/server/reference/sql-statements/account-management-sql-statements/create-user), [MariaDB GRANT](https://mariadb.com/docs/server/reference/sql-statements/account-management-sql-statements/grant).

### Remove anonymous access and installation leftovers

Anonymous accounts and leftover test-schema grants can provide access outside the application's intended account boundary. On a new installation, use the vendor's interactive hardening utility.

MySQL:

```bash
mysql_secure_installation
```

MariaDB:

```bash
mariadb-secure-installation
```

Select removal of anonymous users, unused remote root accounts, and the disposable `test` database and associated access grants. On an existing deployment, first confirm that the database is disposable and preserve a working administrative access path. The utilities prompt for credentials and choices; do not add a password argument. [MySQL hardening utility](https://dev.mysql.com/doc/refman/8.4/en/mysql-secure-installation.html), [MariaDB hardening utility](https://mariadb.com/docs/server/clients-and-utilities/deployment-tools/mariadb-secure-installation).

Inventory before and after, through an administrative session:

```sql
SELECT User, Host
FROM mysql.user
WHERE User = '' OR User = 'root';

SELECT User, Host, Db
FROM mysql.db
WHERE User = '' OR Db LIKE 'test%';
```

Inspect the rows individually. The second query intentionally includes similarly named application databases; it is an inventory, not a deletion list. Removing `test` alone does not establish that grants permitting future `test_...` databases have disappeared. Do not edit grant tables directly. [MySQL grant tables](https://dev.mysql.com/doc/refman/8.4/en/grant-tables.html), [MySQL cleanup behavior](https://dev.mysql.com/doc/refman/8.4/en/mysql-secure-installation.html).

Initial accounts depend on installation method. MariaDB 10.4+ normally supports local root administration through Unix-socket authentication; do not replace it with password authentication merely to follow an older checklist. In MariaDB 10.4+, `mysql.user` is a compatibility view, suitable for this inventory. [MariaDB installation guidance](https://mariadb.com/docs/server/clients-and-utilities/deployment-tools/mariadb-secure-installation), [MariaDB user view](https://mariadb.com/docs/server/reference/system-tables/the-mysql-database-tables/mysql-user-table).

### Roles and inherited privileges

Where several accounts share privileges, use a role instead of the direct table grant.

MySQL 8.0/8.4:

```sql
CREATE ROLE app_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON app.orders TO app_runtime;
GRANT app_runtime TO 'app'@'10.0.0.10';
SET DEFAULT ROLE app_runtime TO 'app'@'10.0.0.10';
```

MariaDB:

```sql
CREATE ROLE app_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON app.orders TO app_runtime;
GRANT app_runtime TO 'app'@'10.0.0.10';
SET DEFAULT ROLE app_runtime FOR 'app'@'10.0.0.10';
```

Assignment and activation are separate. MariaDB uses `FOR` and permits one current role, including inherited privileges; MySQL supports multiple active roles. Do not give the application role administration rights. [MySQL roles](https://dev.mysql.com/doc/refman/8.4/en/roles.html), [MariaDB default roles](https://mariadb.com/docs/server/reference/sql-statements/account-management-sql-statements/set-default-role), [MariaDB role activation](https://mariadb.com/docs/server/reference/sql-statements/account-management-sql-statements/set-role).

Withhold `FILE`, `SUPER`, account-management privileges, and unnecessary global privileges. On MySQL, withhold administrative dynamic privileges such as `SYSTEM_VARIABLES_ADMIN` and `ROLE_ADMIN`; on 8.4, this also includes `SET_ANY_DEFINER` and `ALLOW_NONEXISTENT_DEFINER`. The older `SET_USER_ID` privilege was removed in MySQL 8.4. MariaDB's corresponding definer privilege is `SET USER`, available from 10.5. [MySQL privileges](https://dev.mysql.com/doc/refman/8.4/en/privileges-provided.html), [MySQL 8.4 changes](https://dev.mysql.com/doc/refman/8.4/en/mysql-nutshell.html), [MariaDB privileges](https://mariadb.com/docs/server/reference/sql-statements/account-management-sql-statements/grant#set-user).

On MariaDB 10.11+, also inspect privileges inherited by every account through `PUBLIC`:

```sql
SHOW GRANTS FOR PUBLIC;
```

Revoke an unintended grant at the scope where it was granted. For example, if this specific table grant exists:

```sql
REVOKE SELECT ON app.orders FROM PUBLIC;
```

This affects all users. First preserve intentional access with explicit grants. A table-level revoke does not remove a broader database-level grant. [MariaDB PUBLIC privileges](https://mariadb.com/docs/server/security/user-account-management/roles/system-users-roles-and-privileges), [MariaDB GRANT and version availability](https://mariadb.com/docs/server/reference/sql-statements/account-management-sql-statements/grant).

### Authentication versions

Account hygiene also follows [authentication.md](authentication.md). MySQL 8.0 and 8.4 default to `caching_sha2_password` for new accounts, but existing accounts retain their configured authentication plugin. `mysql_native_password` was deprecated in 8.0.34, disabled by default in 8.4, and removed in 9.0. [MySQL 8.0 authentication](https://dev.mysql.com/doc/refman/8.0/en/caching-sha2-pluggable-authentication.html), [MySQL 8.4 authentication](https://dev.mysql.com/doc/refman/8.4/en/caching-sha2-pluggable-authentication.html), [native authentication lifecycle](https://dev.mysql.com/doc/refman/8.4/en/native-pluggable-authentication.html).

For an existing MySQL account, coordinate the password and client cutover:

```sql
ALTER USER 'app'@'10.0.0.10'
  IDENTIFIED WITH caching_sha2_password BY 'REPLACE_WITH_NEW_RANDOM_SECRET';
```

Use an administrative session for this migration. [MySQL ALTER USER](https://dev.mysql.com/doc/refman/8.4/en/alter-user.html).

MariaDB now documents a server-side `caching_sha2_password` plugin in Community Server 12.1 and Enterprise Server 11.8. This does not make MySQL authentication syntax, defaults, or older MariaDB deployments interchangeable. [MariaDB SHA-256 authentication](https://mariadb.com/docs/server/reference/plugins/authentication-plugins/authentication-plugin-sha-256).

### Validate passwords and prevent reuse

Reject weak replacement passwords and prevent recent passwords from being reused. These controls complement the account's authentication plugin.

On MySQL 8.4, inspect the existing validation implementation first:

```sql
SHOW GLOBAL VARIABLES LIKE 'validate_password%';
```

Some Oracle packages enable the component automatically. If an older validation plugin is installed, follow the documented transition before using component settings. The component uses dotted names such as `validate_password.length`; the older plugin uses different names. MySQL 8.0 also provides the component. [Component installation](https://dev.mysql.com/doc/refman/8.4/en/validate-password-installation.html), [component migration](https://dev.mysql.com/doc/refman/8.4/en/validate-password-transitioning.html), [MySQL 8.0 component](https://dev.mysql.com/doc/refman/8.0/en/validate-password.html).

Install the component once if absent, then set the policy:

```sql
INSTALL COMPONENT 'file://component_validate_password';

SET PERSIST validate_password.length = 16;
SET PERSIST validate_password.policy = 'MEDIUM';

SET PERSIST password_history = 6;
SET PERSIST password_reuse_interval = 365;
```

The length and reuse values are example policy choices, not vendor defaults. `MEDIUM` checks length and configured character-class requirements. `SET PERSIST` applies values now and retains them across restarts. [Validation variables](https://dev.mysql.com/doc/refman/8.4/en/validate-password-options-variables.html), [persistent settings](https://dev.mysql.com/doc/refman/8.4/en/set-variable.html).

Account-specific history settings override global policy. For an existing named administrative account:

```sql
ALTER USER 'operator'@'10.0.0.20'
  PASSWORD HISTORY DEFAULT
  PASSWORD REUSE INTERVAL DEFAULT
  PASSWORD REQUIRE CURRENT;
```

`PASSWORD REQUIRE CURRENT` protects ordinary self-service password changes; privileged administrators can reset passwords without supplying the old password. Where organizational policy requires expiration:

```sql
ALTER USER 'operator'@'10.0.0.20'
  PASSWORD EXPIRE INTERVAL 180 DAY;
```

Do not apply unattended expiration to application accounts without a working rotation process. For externally authenticated MySQL accounts, password management belongs in the external identity system. [MySQL password management](https://dev.mysql.com/doc/refman/8.4/en/password-management.html).

MariaDB uses different plugins. On MariaDB 10.11/11.4, install each absent plugin once:

```sql
INSTALL SONAME 'simple_password_check';
INSTALL SONAME 'password_reuse_check';

SET GLOBAL simple_password_check_minimal_length = 16;
SET GLOBAL password_reuse_check_interval = 365;
SET GLOBAL strict_password_validation = ON;
```

Persist their settings in the server option file:

```ini
[mariadb]
simple_password_check_minimal_length = 16
password_reuse_check_interval = 365
strict_password_validation = ON
secure_timestamp = replication
```

MariaDB's reuse plugin provides a time-based policy, not MySQL's `PASSWORD HISTORY 6` syntax. Its interval defaults to zero, meaning unlimited retention, not disabled checking. Keep strict validation enabled so supplying password hashes cannot bypass the installed validators. [Simple Password Check](https://mariadb.com/docs/server/reference/plugins/password-validation-plugins/simple-password-check-plugin), [reuse interval](https://mariadb.com/docs/server/reference/plugins/password-validation-plugins/password_reuse_check_interval).

Reuse checking appeared in MariaDB 10.7. Run the latest release of a supported MariaDB line; when checked in December 2026 those were 13.1.2 (rolling) and, on the long term support lines, 12.3.4, 11.8.10, 11.4.14 and 10.11.20. Upgrading from the reuse plugin's older storage format invalidates previously recorded reuse history, so reuse protection starts again from the upgrade; that older format could not tell some username and password pairs apart, a fixed flaw ([MDEV-28838](https://jira.mariadb.org/browse/MDEV-28838)). MariaDB also supports the per-account expiration statement above when policy requires it. [Password Reuse Check](https://mariadb.com/docs/server/reference/plugins/password-validation-plugins/password-reuse-check-plugin), [MariaDB password expiry](https://mariadb.com/docs/server/security/user-account-management/user-password-expiry).

For MariaDB password expiration and temporal controls to resist session-clock tampering, set `secure_timestamp` to `YES` or `replication`, as in the option file above. The default `NO` lets any user use `SET TIMESTAMP` to advance the session clock before changing a password, recording a future last-change time and evading expiration. `YES` pins timestamps to the system clock; `replication` permits only replication threads to adjust them. Use `replication` on replicas, since `YES` can cause discrepancies with statement-based replication. This is a startup-only setting: restart and check the effective value before relying on expiration. Review existing password-change timestamps for prior tampering. [MariaDB password expiry bypass](https://mariadb.com/docs/server/security/user-account-management/user-password-expiry), [MariaDB secure_timestamp](https://mariadb.com/docs/server/server-management/variables-and-modes/server-system-variables#secure_timestamp).

The account, role, and password controls above are Community-available. Plugin examples require the relevant installed libraries and compatible clients.

MFA: MySQL 8.0.27 and later support up to three authentication factors per account; internal credential-storage plugins cannot supply factors 2 and 3. The device plugin is FIDO from 8.0.27, deprecated as of 8.0.35 and removed in 8.4. WebAuthn replaces it from 8.2 onward, including 8.4 LTS. Both server-side device plugins are Enterprise-only. On Community builds, `REQUIRE X509` adds possession of a machine-held certificate to password authentication, but does not establish MFA for a person; put human access paths behind MFA per [mfa.md](mfa.md). [MySQL MFA](https://dev.mysql.com/doc/refman/8.0/en/multifactor-authentication.html), [FIDO](https://dev.mysql.com/doc/refman/8.0/en/fido-pluggable-authentication.html), [WebAuthn](https://dev.mysql.com/doc/refman/8.4/en/webauthn-pluggable-authentication.html), [8.4 removals](https://dev.mysql.com/doc/refman/8.4/en/mysql-nutshell.html).

## 3. File-loading restrictions

File-loading features can expose files readable by the client or database service. Disable `LOCAL` loading unless an identified import workflow requires it:

```ini
[mysqld]
local_infile = OFF

[mysql]
local-infile = 0
```

The server and client settings protect different ends of the connection. Configure application connectors separately; the command-line client's option group does not configure application libraries. MySQL 8.4 already disables server-side `local_infile` by default, but an explicit setting documents the policy. [MySQL LOCAL security](https://dev.mysql.com/doc/refman/8.4/en/load-data-local-security.html).

For MySQL 8.0/8.4, disable the server-file operations governed by `secure_file_priv` when unnecessary:

```ini
[mysqld]
secure_file_priv = NULL
```

`NULL` disables these operations; an empty value removes the restriction. If imports or exports are required, use an existing restricted directory instead. Restart after changing this startup-only setting. [MySQL file restrictions](https://dev.mysql.com/doc/refman/8.4/en/server-system-variables.html#sysvar_secure_file_priv).

For MariaDB, use a dedicated existing directory, readable and writable only as needed by the service and authorized operators:

```ini
[mysqld]
local_infile = OFF
secure_file_priv = /var/lib/mysql-files
```

MariaDB documents a pathname restriction, not MySQL's `NULL` disable value. Do not copy that value across products. Its `secure_file_priv` setting also requires a restart, and its server-side `local_infile` default is `ON`. [MariaDB server variables](https://mariadb.com/docs/server/server-management/variables-and-modes/server-system-variables#secure_file_priv).

Continue withholding `FILE` from runtime accounts. `LOAD DATA LOCAL` does not require MySQL's `FILE` privilege, so withholding it does not replace disabling local loading. These are core/free controls; test import, restore, and MySQL Shell loading workflows before rollout because some require `LOCAL`. [MySQL LOAD DATA](https://dev.mysql.com/doc/refman/8.4/en/load-data.html), [MariaDB LOAD DATA](https://mariadb.com/docs/server/reference/sql-statements/data-manipulation/inserting-loading-data/load-data-into-tables-or-index/load-data-infile).

## 4. Client side

Require server identity verification in addition to encryption.

Paste each shell block whole. Substitute inside the single quotes on its `set --` line; values containing a literal apostrophe need correct shell escaping. Use absolute paths for certificate files. The guards assume ordinary shell builtins and do not protect a fragment pasted from below the guards.

For the MySQL client:

```bash
(
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_DATABASE_HOST' 'REPLACE_WITH_CA_FILE'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block; not connecting"; exit 2; }
  shift
  [ "$#" -eq 2 ] || { echo "supply exactly 2 values; not connecting"; exit 2; }
  case "$1$2" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
      echo "replace every placeholder; not connecting"; exit 2 ;;
    *)
      [ -n "$1" ] || { echo "argument 1 is empty; not connecting"; exit 2; }
      [ -n "$2" ] || { echo "argument 2 is empty; not connecting"; exit 2; }
      [ -f "$2" ] || { echo "CA must be a regular file"; exit 2; }
      [ -r "$2" ] || { echo "CA must be readable"; exit 2; }
      mysql --protocol=TCP --host="$1" --port=3306 --user=app -p \
        --ssl-mode=VERIFY_IDENTITY --ssl-ca="$2"
      ;;
  esac
)
```

`--ssl-mode=REQUIRED` encrypts without certificate verification. `VERIFY_CA` verifies the certificate chain; `VERIFY_IDENTITY` also checks the hostname. Connector options in application code follow the same distinction. [MySQL encrypted connections](https://dev.mysql.com/doc/refman/8.4/en/using-encrypted-connections.html).

For MariaDB clients, use `mariadb` and replace `--ssl-mode=VERIFY_IDENTITY` with `--ssl --ssl-verify-server-cert`, retaining the CA option and guards. Do not assume MySQL-specific flags are accepted. [MariaDB client options](https://mariadb.com/docs/server/clients-and-utilities/mariadb-client/mariadb-command-line-client).

The existing `batch` account's `REQUIRE X509` also needs a client certificate and key. With the MySQL client:

```bash
(
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_DATABASE_HOST' 'REPLACE_WITH_CA_FILE' 'REPLACE_WITH_CLIENT_CERT_FILE' 'REPLACE_WITH_CLIENT_KEY_FILE'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block; not connecting"; exit 2; }
  shift
  [ "$#" -eq 4 ] || { echo "supply exactly 4 values; not connecting"; exit 2; }
  case "$1$2$3$4" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
      echo "replace every placeholder; not connecting"; exit 2 ;;
    *)
      [ -n "$1" ] || { echo "argument 1 is empty; not connecting"; exit 2; }
      [ -n "$2" ] || { echo "argument 2 is empty; not connecting"; exit 2; }
      [ -n "$3" ] || { echo "argument 3 is empty; not connecting"; exit 2; }
      [ -n "$4" ] || { echo "argument 4 is empty; not connecting"; exit 2; }
      [ -f "$2" ] || { echo "CA must be a regular file"; exit 2; }
      [ -r "$2" ] || { echo "CA must be readable"; exit 2; }
      [ -f "$3" ] || { echo "certificate must be a regular file"; exit 2; }
      [ -r "$3" ] || { echo "certificate must be readable"; exit 2; }
      [ -f "$4" ] || { echo "key must be a regular file"; exit 2; }
      [ -r "$4" ] || { echo "key must be readable"; exit 2; }
      mysql --protocol=TCP --host="$1" --port=3306 --user=batch -p \
        --ssl-mode=VERIFY_IDENTITY --ssl-ca="$2" \
        --ssl-cert="$3" --ssl-key="$4"
      ;;
  esac
)
```

Apply the same MariaDB client substitution when appropriate. Restrict access to the private key. A CA file alone does not satisfy `REQUIRE X509`. [MySQL client certificates](https://dev.mysql.com/doc/refman/8.4/en/using-encrypted-connections.html), [MariaDB certificate options](https://mariadb.com/docs/server/clients-and-utilities/mariadb-client/mariadb-command-line-client).

## 5. Audit logging

An audit trail records who connected and which account and schema changes were made. This section covers MariaDB's audit plugin only. It does not cover MySQL Enterprise Audit: the MySQL documentation pages for it could not be retrieved when this section was written, so this guide states nothing about its availability, options or defaults.

MariaDB's audit plugin, `server_audit`, records server activity, including connections, queries and table access. Install, load and enable it as MariaDB's audit plugin documentation describes. This guide gives no install, load or enable statement: the documentation page it checked is an index of subpages, and the variable names that turn logging on and select events are not spelled out in full on the pages it checked. [MariaDB audit plugin](https://mariadb.com/docs/server/reference/plugins/mariadb-audit-plugin).

From reading the plugin source at MariaDB 11.8.9: logging is off by default, and an empty event set, the default, logs every event class. The classes are `CONNECT`, `QUERY`, `TABLE`, `QUERY_DDL`, `QUERY_DML`, `QUERY_DCL` and `QUERY_DML_NO_SELECT`. `CONNECT` records connections, including failed attempts as `FAILED_CONNECT`; `QUERY_DCL` covers account and privilege statements such as `CREATE USER`, `GRANT` and `REVOKE`. `server_audit_incl_users` and `server_audit_excl_users` take comma-separated lists of users to monitor or to exclude; leave the exclusion list empty unless policy requires otherwise.

By default the plugin writes to a file named `server_audit.log` (syslog is the alternative output on non-Windows builds), and `server_audit_file_path` sets the path to the log file. If the file cannot be created, the plugin turns logging off and reports the error in the `server_audit_last_error` status variable. Keep the log readable only by the service and authorized operators: it records query text, and the source masks password text only in recognized forms, such as `IDENTIFIED BY` in `CREATE USER`, `ALTER USER` and `GRANT`. Source for this paragraph and the previous one: [MariaDB 11.8.9 audit plugin source](https://github.com/MariaDB/server/blob/mariadb-11.8.9/plugin/server_audit/server_audit.c).

## 6. Verify

REASONED: service scope for every check in this section, from the authoring limitations recorded in this paragraph and the vendor documentation cited at each check below. Service behavior below is **REASONED, not demonstrated**. The authoring environment has a read-only filesystem, no MySQL/MariaDB client or server binaries, no Docker/Podman runtime, and no supplied writable deployment or database credentials. No available authorized environment could reproduce the exposed and fixed service states.

DEMONSTRATED: the local shell and guard checks recorded in this paragraph, re-run at marking time: all seven blocks passed bash -n (Bash 5.3.9) and ShellCheck 0.11.0, guard-only runs under bash -u rejected 25 invalid cases across the five guarded blocks with their not-connecting messages, and each guard dispatched one valid case to a local stub command; no database client or server ran. The bash -n, ShellCheck and guard-only runs recorded in this paragraph, at marking time and originally, covered the five guarded blocks in an earlier form, whose guard refusals exited with status 1 where those of the current form exit with status 2, and the listener block also before its `ss` presence check and its status 3 for a failed `ss`. The current form of all seven blocks is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes, and that of the listener block also by local bash -n and stub runs with `ss` present, failing and missing. That earlier form of the two section 6 blocks with a positive control also exited with status 1 after a failed positive control, where the current form exits with status 3. At marking time, all seven shell blocks passed `bash -n` and ShellCheck. Guard-only execution under `bash -u` rejected 119 tested invalid-input cases across the five guarded blocks, including an empty value in every argument position, embedded placeholders, angle brackets, example hostnames, missing/wrong markers, and incorrect argument counts. Each guard also accepted one valid dispatch case. These tests exercised guards only; no database behavior was simulated.

DEMONSTRATED: the in-memory INI parse recorded in this paragraph, re-run at marking time against both states: all five INI fragments parsed with Python 3.14.4 configparser in strict mode (`ConfigParser(strict=True)`, other arguments at their defaults). The control fragments in that marking-time re-run against both states used the same parser and options: a control fragment repeating `require_secure_transport` under `[mysqld]` was rejected with DuplicateOptionError, and a control fragment placing that option before any section header was rejected with MissingSectionHeaderError. Vendor option acceptance stays with the reasoned native checks, as stated. All five INI fragments parsed with an in-memory INI parser. This checks basic structure, not vendor option acceptance. Native configuration parsing and restart behavior remain REASONED because the server binaries and writable deployment are unavailable.

DEMONSTRATED: the scanner-classification evidence recorded in this paragraph, re-run at marking time against both states: the shipped roster was confirmed to omit mysql, mariadb and ss; an in-memory scan with those names added accepted this guide as shipped (seven fences, eleven probes, five guard fences, no finding). The same marking-time re-run against both states re-observed the deliberately unguarded probe control, with an injected unguarded mysql probe line before the first guard reported as C2-PROBE-OUTSIDE-GUARD at the injected line. The scanner self-test passed (1190 cases) in that marking-time re-run against both states. The snapshot's C2 scanner does not classify `mysql`, `mariadb`, or `ss` as probes. A supplemental in-memory check added those command names, accepted these guarded blocks, and detected a deliberately unguarded probe before the guard. No gate or repository file was changed.

### TLS and account requirements (REASONED: TLS/account comparisons from cited vendor documentation; no writable deployment, clients, credentials or certificates.)

**REASONED: missing a writable deployment, compatible clients, known-good credentials, and deployment certificates.** In November 2026, stub-client runs of the two connection blocks below under LC_ALL unset and C.UTF-8 refused a non-ASCII host with exit 2 and the punycode message before any probe, and gave the same output as before for ASCII and xn-- values and the placeholders.

Through an administrative session, inspect both global and account requirements:

```sql
SHOW GLOBAL VARIABLES LIKE 'require_secure_transport';
SELECT User, Host, ssl_type FROM mysql.user;
```

The fixed configuration must report secure transport enabled and the intended accounts' TLS requirements. In an exposed test deployment with both controls removed, these observations differ. Account requirements and global requirements must be assessed separately; one does not demonstrate the other. [MySQL transport enforcement](https://dev.mysql.com/doc/refman/8.4/en/server-system-variables.html#sysvar_require_secure_transport), [MySQL grant-table fields](https://dev.mysql.com/doc/refman/8.4/en/grant-tables.html).

At the interactive client prompt, `\s` displays this session's SSL cipher. It does not establish server-wide enforcement or hostname verification. [MySQL client commands](https://dev.mysql.com/doc/refman/8.4/en/mysql-commands.html).

Run the following from the application's permitted source host. Replace the product with `mysql` or `mariadb`. Both commands use the same host, port, account, and known-good password.

```bash
(
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_PRODUCT' 'REPLACE_WITH_DATABASE_HOST' 'REPLACE_WITH_CA_FILE'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block; not connecting"; exit 2; }
  shift
  [ "$#" -eq 3 ] || { echo "supply exactly 3 values; not connecting"; exit 2; }
  case "$(LC_ALL=C; case "$2" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not connecting"; exit 2 ;;
    *) echo "could not switch to the C locale; not connecting"; exit 2 ;;
  esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the product name, mysql or mariadb
  case "$1" in *REPLACE_WITH_*) echo "replace every placeholder; not connecting"; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the CA file path
  case "$3" in *REPLACE_WITH_*) echo "replace every placeholder; not connecting"; exit 2 ;; esac
  case "$1$2$3" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
      echo "replace every placeholder; not connecting"; exit 2 ;;
    *)
      [ -n "$1" ] || { echo "argument 1 is empty; not connecting"; exit 2; }
      [ -n "$2" ] || { echo "argument 2 is empty; not connecting"; exit 2; }
      [ -n "$3" ] || { echo "argument 3 is empty; not connecting"; exit 2; }
      [ -f "$3" ] || { echo "CA must be a regular file"; exit 2; }
      [ -r "$3" ] || { echo "CA must be readable"; exit 2; }
      case "$1" in
        mysql)
          mysql --protocol=TCP --host="$2" --port=3306 --user=app -p \
            --connect-timeout=5 --ssl-mode=VERIFY_IDENTITY --ssl-ca="$3" \
            -e "SELECT 1; SELECT CURRENT_USER(); SHOW SESSION STATUS LIKE 'Ssl_cipher';" \
            || { echo "positive control failed; stop"; exit 3; }
          if mysql --protocol=TCP --host="$2" --port=3306 --user=app -p \
            --connect-timeout=5 --ssl-mode=DISABLED -e 'SELECT 1;'
          then
            echo "FAIL: cleartext connection succeeded"; exit 1
          else
            echo "inspect the refusal and requirements; failure alone is not a pass"
          fi
          ;;
        mariadb)
          mariadb --protocol=TCP --host="$2" --port=3306 --user=app -p \
            --connect-timeout=5 --ssl --ssl-verify-server-cert --ssl-ca="$3" \
            -e "SELECT 1; SELECT CURRENT_USER(); SHOW SESSION STATUS LIKE 'Ssl_cipher';" \
            || { echo "positive control failed; stop"; exit 3; }
          if mariadb --protocol=TCP --host="$2" --port=3306 --user=app -p \
            --connect-timeout=5 --disable-ssl -e 'SELECT 1;'
          then
            echo "FAIL: cleartext connection succeeded"; exit 1
          else
            echo "inspect the refusal and requirements; failure alone is not a pass"
          fi
          ;;
        *) echo "product must be mysql or mariadb"; exit 2 ;;
      esac
      ;;
  esac
)
```

The positive control must succeed, identify the intended account through `CURRENT_USER()`, and show a nonempty session cipher. Enter the same known-good password when prompted; then inspect the server's refusal.

MySQL error 1045 is generic access denial, not standalone proof of TLS enforcement. Error 3159 specifically identifies global secure-transport enforcement. A timeout, wrong password, unknown option, certificate-loading error, or authentication-plugin failure is inconclusive. The block deliberately does not print a pass merely because the negative command failed. [Password prompting](https://dev.mysql.com/doc/refman/8.4/en/connection-options.html), [1045 definition](https://dev.mysql.com/doc/mysql-errors/8.4/en/server-error-reference.html#error_er_access_denied_error), [3159 definition](https://dev.mysql.com/doc/mysql-errors/8.4/en/server-error-reference.html#error_er_secure_transport_required).

In an isolated exposed-state test, both TLS restrictions are absent and the same cleartext request must succeed. If `caching_sha2_password` instead needs an unavailable RSA exchange after its cache is cleared, that failure does not demonstrate TLS policy. Repeat the positive control and resolve authentication prerequisites before drawing a conclusion. [MySQL authentication exchange](https://dev.mysql.com/doc/refman/8.4/en/caching-sha2-pluggable-authentication.html).

For server identity, repeat the positive connection against the same reachable endpoint using a valid but unrelated CA file, or a test hostname resolving to that endpoint but absent from its certificate. Expect certificate verification failure; restore the correct CA and hostname and require success. [MySQL certificate verification](https://dev.mysql.com/doc/refman/8.4/en/using-encrypted-connections.html).

For the existing `batch` account, compare a connection with its valid client certificate to an otherwise matched connection without one. Run from its permitted source host, using the same known-good password at both prompts. This MySQL client block disables option-file and login-path loading so the negative cannot inherit a certificate. [MySQL option-file controls](https://dev.mysql.com/doc/refman/8.4/en/option-file-options.html).

```bash
(
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_DATABASE_HOST' 'REPLACE_WITH_CA_FILE' 'REPLACE_WITH_CLIENT_CERT_FILE' 'REPLACE_WITH_CLIENT_KEY_FILE'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block; not connecting"; exit 2; }
  shift
  [ "$#" -eq 4 ] || { echo "supply exactly 4 values; not connecting"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not connecting"; exit 2 ;;
    *) echo "could not switch to the C locale; not connecting"; exit 2 ;;
  esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the CA file path
  case "$2" in *REPLACE_WITH_*) echo "replace every placeholder; not connecting"; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the client certificate file path
  case "$3" in *REPLACE_WITH_*) echo "replace every placeholder; not connecting"; exit 2 ;; esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the client key file path
  case "$4" in *REPLACE_WITH_*) echo "replace every placeholder; not connecting"; exit 2 ;; esac
  case "$1$2$3$4" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
      echo "replace every placeholder; not connecting"; exit 2 ;;
    *)
      [ -n "$1" ] || { echo "argument 1 is empty; not connecting"; exit 2; }
      [ -n "$2" ] || { echo "argument 2 is empty; not connecting"; exit 2; }
      [ -n "$3" ] || { echo "argument 3 is empty; not connecting"; exit 2; }
      [ -n "$4" ] || { echo "argument 4 is empty; not connecting"; exit 2; }
      [ -f "$2" ] || { echo "CA must be a regular file"; exit 2; }
      [ -r "$2" ] || { echo "CA must be readable"; exit 2; }
      [ -f "$3" ] || { echo "certificate must be a regular file"; exit 2; }
      [ -r "$3" ] || { echo "certificate must be readable"; exit 2; }
      [ -f "$4" ] || { echo "key must be a regular file"; exit 2; }
      [ -r "$4" ] || { echo "key must be readable"; exit 2; }
      mysql --no-defaults --no-login-paths --protocol=TCP --host="$1" --port=3306 --user=batch -p \
        --ssl-mode=VERIFY_IDENTITY --ssl-ca="$2" \
        --ssl-cert="$3" --ssl-key="$4" --connect-timeout=5 \
        -e "SELECT 1; SELECT CURRENT_USER(); SHOW SESSION STATUS LIKE 'Ssl_cipher';" \
        || { echo "certificate positive control failed; stop"; exit 3; }
      if mysql --no-defaults --no-login-paths --protocol=TCP \
        --host="$1" --port=3306 --user=batch -p --connect-timeout=5 \
        --ssl-mode=VERIFY_IDENTITY --ssl-ca="$2" -e 'SELECT 1;'
      then
        echo "FAIL: connection without a client certificate succeeded"; exit 1
      else
        echo "inspect the certificate requirement and refusal; failure alone is not a pass"
      fi
      ;;
  esac
)
```

The certificate-bearing positive must succeed as the intended `batch` account with a nonempty cipher. In an isolated baseline where that same account has only `REQUIRE SSL`, the certificate-free command must also succeed. After enforcing `REQUIRE X509` (or `SUBJECT`/`ISSUER`, which imply X509), that same command must be rejected for lacking the required client certificate while the positive still succeeds. Inspect the effective account requirement and refusal; generic error 1045 alone does not establish the cause. Wrong credentials, connectivity failures, or failed server-certificate verification are inconclusive. A missing-certificate test distinguishes certificate-required policy from SSL-only policy; to test a specific subject or issuer restriction, also use a valid certificate with a non-matching subject or issuer and require rejection. [MySQL account certificate requirements](https://dev.mysql.com/doc/refman/8.4/en/create-user.html#create-user-tls).

For MariaDB, adapt the whole block using `mariadb --no-defaults`, omit MySQL's `--no-login-paths`, and replace `--ssl-mode=VERIFY_IDENTITY` with `--ssl --ssl-verify-server-cert` in both commands. Retain the CA, certificate/key positive, certificate-free negative, password prompts, and guards. [MariaDB client options](https://mariadb.com/docs/server/clients-and-utilities/mariadb-client/mariadb-command-line-client).

### Listeners (REASONED: listener comparison from cited MySQL documentation; no server namespace or writable configuration.)

**REASONED: missing access to the database server's network namespace and its writable listener configuration.**

REASONED: the listener block's statuses, from its own commands. The block exits 2 for a refusal, including when `ss` is not installed, 3 if `ss` runs and fails, and otherwise 0, and its last line says that it leaves every listener for you to judge. In November 2026, stub-client runs of the listener block under LC_ALL unset and C.UTF-8 refused a non-ASCII host with exit 2 and the punycode message before any probe, and gave the same output as before for ASCII and xn-- values and the placeholders.

Run on the database server, using its actual `hostname` output:

```bash
(
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_DATABASE_SERVER_HOSTNAME'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block; not connecting"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "supply exactly 1 value; not connecting"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not connecting"; exit 2 ;;
    *) echo "could not switch to the C locale; not connecting"; exit 2 ;;
  esac
  case "$1" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
      echo "replace every placeholder; not connecting"; exit 2 ;;
    *)
      [ -n "$1" ] || { echo "argument 1 is empty; not connecting"; exit 2; }
      [ "$(hostname)" = "$1" ] || { echo "run on the named database server"; exit 2; }
      command -v ss >/dev/null || { echo "ss is not installed here; not listing sockets"; exit 2; }
      ss -tlnp || { echo "ss -tlnp exit $?: the listener list did not print; inconclusive"; exit 3; }
      echo "block exit 0; no listener above is classified, so judge every listener yourself"
      exit 0
      ;;
  esac
)
```

Read every listener, including configured nondefault ports. In the exposed state, classic protocol or X Protocol listens on an unintended interface. In the fixed loopback deployment, classic protocol remains available on loopback, and X Protocol is either loopback-only or disabled. For deliberate remote access, require only the intended private interfaces. Pair this observation with a successful connection from the permitted location; no listener at all can mean a stopped service. [MySQL listener configuration](https://dev.mysql.com/doc/refman/8.4/en/server-system-variables.html#sysvar_bind_address), [X Plugin listener configuration](https://dev.mysql.com/doc/refman/8.4/en/x-plugin-options-system-variables.html).

### Scoped grants and cleanup (REASONED: grant/cleanup comparisons from cited vendor documentation; no writable deployment, credentials or fixtures.)

**REASONED: missing a writable deployment, administrative credentials, and disposable tables for exposed/fixed comparisons.**

As an administrator, inspect the runtime account:

```sql
SHOW GRANTS FOR 'app'@'10.0.0.10';
```

On MySQL, always check the server-wide role settings, even if the account uses direct grants:

```sql
SELECT @@GLOBAL.mandatory_roles, @@GLOBAL.activate_all_roles_on_login;
```

`SHOW GRANTS FOR 'app'@'10.0.0.10'` omits mandatory roles and does not expand role privileges. Combine its explicitly granted roles with every existing role in `@@GLOBAL.mandatory_roles`. Mandatory roles are treated as granted to every account; they still require activation. With `activate_all_roles_on_login=ON`, all granted roles, including mandatory roles, activate at login. Otherwise, only default roles activate at login; the session can activate other granted roles with `SET ROLE`. [MySQL roles and activation](https://dev.mysql.com/doc/refman/8.4/en/roles.html).

Expand the full combined list with `SHOW GRANTS ... USING`, preserving each role's host part. If `app_runtime` is the only granted role and there are no mandatory roles:

```sql
SHOW GRANTS FOR 'app'@'10.0.0.10' USING 'app_runtime'@'%';
```

When other explicit or mandatory roles exist, append all of them as comma-separated role names in that same `USING` clause. Inspect inherited roles too. The resulting privileges describe access available with those roles activated, not necessarily the roles active in a particular session. Plain `SHOW GRANTS` in the application's own session includes mandatory role assignments, but still needs `USING` to expand role privileges. [MySQL SHOW GRANTS](https://dev.mysql.com/doc/refman/8.4/en/show-grants.html).

In MariaDB, inspect each granted role and recursively inspect roles it inherits:

```sql
SHOW GRANTS FOR app_runtime;
```

MariaDB permits one current role plus its inherited privileges; do not use MySQL's multiple-role activation or `SHOW GRANTS ... USING` audit there. Also repeat `SHOW GRANTS FOR PUBLIC` on MariaDB 10.11+, since its grants apply to every account independently of the selected role. A `USAGE ON *.*` line denotes no privileges; it is not equivalent to a global data-access grant. [MariaDB SHOW GRANTS](https://mariadb.com/docs/server/reference/sql-statements/administrative-sql-statements/show/show-grants), [MariaDB roles](https://mariadb.com/docs/server/security/user-account-management/roles/roles_overview), [MariaDB role activation](https://mariadb.com/docs/server/reference/sql-statements/account-management-sql-statements/set-role), [MariaDB PUBLIC privileges](https://mariadb.com/docs/server/security/user-account-management/roles/system-users-roles-and-privileges).

For a behavioral comparison, use an isolated fixture with existing, populated `app.orders` and `app.private_probe` tables. From a fresh application connection:

```sql
SELECT CURRENT_USER();
SELECT CURRENT_ROLE();
SELECT 1 FROM app.orders LIMIT 1;
SELECT 1 FROM app.private_probe LIMIT 1;
```

The positive read of `orders` must succeed. With an exposed broad read grant, the second table read succeeds too; with the scoped grant, it must receive a privilege denial. A nonexistent table or failed login is not the expected denial. Repeat the reads in the same disposable MySQL session after `SET ROLE ALL;`, and inspect `CURRENT_ROLE()` again, so an inactive mandatory or granted role cannot hide broader access. On MariaDB, repeat with each granted role activated individually using `SET ROLE role_name;`, substituting its actual name. Repeat required application operations on disposable fixtures, and inspect grants for unnecessary operations and inherited privileges. [MySQL table privileges](https://dev.mysql.com/doc/refman/8.4/en/grant.html).

Repeat the two installation inventories from section 2 before and after cleanup. The fixed inventory has no anonymous accounts, no unused remote root accounts, and no unintended anonymous or test-schema grants. Deliberately retained administrative accounts and similarly named application databases must remain identifiable. Preserve a successful administrative login and the runtime positive control across cleanup. [MySQL cleanup behavior](https://dev.mysql.com/doc/refman/8.4/en/mysql-secure-installation.html), [MariaDB cleanup behavior](https://mariadb.com/docs/server/clients-and-utilities/deployment-tools/mariadb-secure-installation).

### File-loading restrictions (REASONED: loading comparisons from cited vendor documentation; no writable deployment, files or import table.)

**REASONED: missing a writable deployment, client/server fixture files, and a disposable import table.**

Inspect effective server settings after restart:

```sql
SHOW GLOBAL VARIABLES LIKE 'local_infile';
SHOW GLOBAL VARIABLES LIKE 'secure_file_priv';
```

Expect `local_infile` to be `OFF`. Expect MySQL's `secure_file_priv` to be SQL `NULL` under the disable policy, or the deliberately selected directory under an import policy. MariaDB must report the configured restricted directory.

For behavioral tests, prepare a disposable one-column integer table named `app.import_probe` and files containing one integer per line. Use a dedicated test account with the table privileges needed for these tests. First prove that ordinary insertion works:

```sql
INSERT INTO app.import_probe VALUES (1);
```

With a known-readable client fixture, replace the path and run:

```sql
LOAD DATA LOCAL INFILE '/REPLACE_WITH_CLIENT_FIXTURE_PATH'
  INTO TABLE app.import_probe;
```

In the isolated exposed state, enable `LOCAL` on both client and server and require this exact load to succeed. To test the server control, keep that client enabled and disable only server `local_infile`; require a local-loading-disabled error. To test the client control, keep the isolated server enabled and reconnect with the client setting disabled. Do not configure a permitted local-load directory exception for that test. The ordinary insertion must still succeed. Restore both disabled settings afterward. [MySQL LOCAL controls and errors](https://dev.mysql.com/doc/refman/8.4/en/load-data-local-security.html), [MariaDB LOCAL loading](https://mariadb.com/docs/server/reference/sql-statements/data-manipulation/inserting-loading-data/load-data-into-tables-or-index/load-data-infile).

For server-file restrictions, use a dedicated test account with `FILE` and the necessary table privilege; never grant `FILE` to the runtime account:

```sql
LOAD DATA INFILE '/var/lib/mysql-files/probe.tsv'
  INTO TABLE app.import_probe;
```

For MySQL, first require this known-readable file to load under a policy permitting that directory; after restarting with `secure_file_priv = NULL`, the same statement must be refused while ordinary insertion still works.

For MariaDB, retain successful loading from the permitted directory and attempt the same statement with a known-readable fixture outside it. That outside-directory load must succeed in the isolated unrestricted baseline and fail under the directory restriction. Missing files, operating-system permission failures, and missing SQL privileges do not demonstrate `secure_file_priv`. [MySQL server-file policy](https://dev.mysql.com/doc/refman/8.4/en/server-system-variables.html#sysvar_secure_file_priv), [MariaDB server-file policy](https://mariadb.com/docs/server/server-management/variables-and-modes/server-system-variables#secure_file_priv).

### Password validation and reuse (REASONED: password comparisons from cited vendor documentation; no writable deployment, validation libraries or disposable account.)

**REASONED: missing a writable deployment, installed validation libraries, and a disposable password-managed account.**

On MySQL, inspect policy and account overrides:

```sql
SHOW GLOBAL VARIABLES LIKE 'validate_password.%';

SHOW GLOBAL VARIABLES
WHERE Variable_name IN ('password_history', 'password_reuse_interval');

SELECT User, Host, Password_reuse_history, Password_reuse_time,
       Password_require_current, password_lifetime
FROM mysql.user
WHERE User = 'operator' AND Host = '10.0.0.20';
```

Require the selected global values and account inheritance settings. MySQL's nullable account history fields distinguish inherited policy from explicit overrides. Repeat after restart to check persistence. [MySQL password management](https://dev.mysql.com/doc/refman/8.4/en/password-management.html), [MySQL grant-table fields](https://dev.mysql.com/doc/refman/8.4/en/grant-tables.html).

On MariaDB:

```sql
SHOW PLUGINS;

SHOW GLOBAL VARIABLES
WHERE Variable_name IN (
  'simple_password_check_minimal_length',
  'password_reuse_check_interval',
  'strict_password_validation',
  'secure_timestamp'
);
```

Require both validation plugins to be active and the selected values to survive restart. Require `secure_timestamp` to report `REPLICATION` for the example configuration, or `YES` for a deliberate non-replica policy; `NO` leaves the expiration bypass open. Confirm the installed reuse plugin is version 2.0: `SELECT PLUGIN_VERSION FROM information_schema.PLUGINS WHERE PLUGIN_NAME = 'password_reuse_check';` must return 2.0. [MariaDB validation plugin](https://mariadb.com/docs/server/reference/plugins/password-validation-plugins/simple-password-check-plugin), [MariaDB reuse plugin](https://mariadb.com/docs/server/reference/plugins/password-validation-plugins/password-reuse-check-plugin).

For behavioral checks, provision a disposable `policy_probe` account with the same authentication plugin and inherited policy as the account being tested. Through an administrative session, use the applicable statement repeatedly.

MySQL:

```sql
ALTER USER 'policy_probe'@'10.0.0.20'
  IDENTIFIED WITH caching_sha2_password BY 'REPLACE_WITH_TEST_PASSWORD';
```

MariaDB:

```sql
ALTER USER 'policy_probe'@'10.0.0.20'
  IDENTIFIED VIA ed25519 USING PASSWORD('REPLACE_WITH_TEST_PASSWORD');
```

In the isolated exposed state without validation, a deliberately weak test value such as `x` is accepted. With validation enabled, it must be rejected while a fresh generated password satisfying the policy succeeds.

For reuse, set two distinct policy-compliant test passwords in sequence, then attempt the first again. Without reuse protection the third change succeeds; with protection enabled and history recorded under that policy, it must fail. A third fresh password must succeed. Keep the authentication plugin unchanged throughout, and do not use production credentials. These tests distinguish validation and history enforcement from a general inability to change passwords. [MySQL validation behavior](https://dev.mysql.com/doc/refman/8.4/en/validate-password.html), [MySQL password reuse](https://dev.mysql.com/doc/refman/8.4/en/password-management.html), [MariaDB password changes](https://mariadb.com/docs/server/reference/plugins/authentication-plugins/authentication-plugin-ed25519), [MariaDB reuse behavior](https://mariadb.com/docs/server/reference/plugins/password-validation-plugins/password-reuse-check-plugin).

Verification scope:

| Check scope | Status | Deployment comparison and prerequisites |
| --- | --- | --- |
| Service checks | REASONED from the cited MySQL and MariaDB documentation and MariaDB source; not demonstrated | Provide isolated writable MySQL 8.4 and MariaDB 10.11/11.4 deployments, compatible clients, administrative access, certificates, files, and disposable accounts/tables. Demonstrate exposed and fixed outcomes for TLS and account requirements, listeners, scoped grants, cleanup, file loading, password policies, and MariaDB audit logging; run restart tests. Record versions, requests, positive controls, refusals, and observed outcomes. |
| Native configuration checks | Not run; retained local work | Run native configuration checks with the applicable MySQL 8.4 and MariaDB 10.11/11.4 binaries and fixtures. |

### Audit logging (REASONED: MariaDB audit-plugin status and comparison from the cited 11.8.9 plugin source; no MariaDB server in the authoring environment and no writable deployment.)

**REASONED: missing a MariaDB server with the audit plugin installed, administrative credentials, a disposable account, and read access to the audit log.**

Through an administrative session on MariaDB:

```sql
SHOW GLOBAL STATUS LIKE 'server_audit%';
SHOW GLOBAL VARIABLES LIKE 'server_audit%';
```

In the fixed state, `server_audit_active` reports `ON`, `server_audit_current_log` names the expected file, `server_audit_writes_failed` is `0`, and `server_audit_last_error` is empty. `server_audit_incl_users` and `server_audit_excl_users` are both empty unless a list is deliberate, and the row for the plugin's event set is empty or includes both `CONNECT` and `QUERY_DCL`. The source describes the include list as a "Comma separated list of users to monitor", so a non-empty include list narrows the log to the users it names. Its event filter is `events == 0 || (events & MASK)`, so an empty set logs every class and a non-empty set logs only the classes it names. Every one of those rows must be present and read as stated. A missing row, a different value, an error from either statement, a session that did not connect, or output you did not read in full is not the fixed state. These statements show the running server's values, not the configuration it will start with next time, so repeat them after a restart before reading them as the fixed state. In the exposed state, either no `server_audit` rows appear because the plugin is not installed, or `server_audit_active` reports `OFF`, which is what the 11.8.9 source's logging-off default leaves. A log path the plugin cannot create also leaves logging off, with the error in `server_audit_last_error`. [MariaDB 11.8.9 audit plugin source](https://github.com/MariaDB/server/blob/mariadb-11.8.9/plugin/server_audit/server_audit.c).

For a behavioral comparison, make one login attempt for a disposable account with a wrong password, then, as the administrator, create and drop a second disposable account. With logging on and an event set that is empty or includes `CONNECT` and `QUERY_DCL`, the log gains a `FAILED_CONNECT` record for the attempt and `QUERY` records for both statements; with logging off, it gains neither. Only the presence of all three new records counts as the fixed state. A missing record while `server_audit_active` is `ON` points to the event or user settings. An unreadable log file, or a login that fails for a reason other than the password, is inconclusive, never the fixed state. [MariaDB 11.8.9 audit plugin source](https://github.com/MariaDB/server/blob/mariadb-11.8.9/plugin/server_audit/server_audit.c).

## Common mistakes

- Creating `'app'@'%'` with a weak password to fix a connection error, then never tightening access.
- Creating a narrower account but leaving an older broad account usable.
- Skipping `require_secure_transport` because "the network is internal"; internal networks are where lateral movement happens.
- Shipping a client with `--ssl-mode=DISABLED` to silence certificate errors instead of installing the CA ([self-signed.md](self-signed.md)).
- Treating error 1045, a timeout, or a password prompt as proof of TLS enforcement.
- Binding `bind_address` to loopback but leaving the separately enabled MySQL X Plugin exposed. Set `mysqlx_bind_address` too, or disable an unused X Plugin.
- On MariaDB deployments using systemd socket activation, assuming `bind_address` controls sockets created by `mariadb.socket`. Configure the socket unit's listening addresses, or disable socket activation, and inspect effective listeners. [MariaDB systemd socket activation](https://mariadb.com/docs/server/server-management/starting-and-stopping-mariadb/systemd/configuring).
- Copying MySQL's `secure_file_priv = NULL`, dotted validation settings, or role activation syntax into MariaDB.
- Assuming global password policy overrides account-specific settings.
- Treating schema-name hiding as the access boundary. MySQL normally limits `SHOW DATABASES` according to privileges, and global privileges can broaden visibility. Reduce grants and remove unintended test access. [MySQL SHOW DATABASES](https://dev.mysql.com/doc/refman/8.4/en/show-databases.html).

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- Official MySQL Docker images (8.4, 9.7 and innovation, with identical entrypoints; shown for 8.4; pinned commit 2f988f198f35d25b1454fa2504a0e4c348100549): the `mysql-community-server-minimal` install and `my.cnf` edits (socket and `!includedir /etc/mysql/conf.d/`, no bind), `EXPOSE 3306 33060` and `CMD ["mysqld"]`. The entrypoint topics of the same images (shown for 8.4; pinned commit 2f988f198f35d25b1454fa2504a0e4c348100549) are the entrypoint's `file_env` helper, which reads `<VAR>_FILE`, its password requirement, `file_env 'MYSQL_ROOT_HOST' '%'`, and the `root@'${MYSQL_ROOT_HOST}'` account with `GRANT ALL ... WITH GRANT OPTION`, created only when a new data directory is initialized. Item sources (1 of 4; shown for 8.4; pinned commit 2f988f198f35d25b1454fa2504a0e4c348100549): https://github.com/docker-library/mysql/blob/2f988f198f35d25b1454fa2504a0e4c348100549/8.4/Dockerfile.oracle#L61-L89 and https://github.com/docker-library/mysql/blob/2f988f198f35d25b1454fa2504a0e4c348100549/8.4/Dockerfile.oracle#L120-L123. Item sources (2 of 4; shown for 8.4; pinned commit 2f988f198f35d25b1454fa2504a0e4c348100549): https://github.com/docker-library/mysql/blob/2f988f198f35d25b1454fa2504a0e4c348100549/8.4/docker-entrypoint.sh#L28-L43 and https://github.com/docker-library/mysql/blob/2f988f198f35d25b1454fa2504a0e4c348100549/8.4/docker-entrypoint.sh#L138-L147. Item sources (3 of 4; shown for 8.4; pinned commit 2f988f198f35d25b1454fa2504a0e4c348100549): https://github.com/docker-library/mysql/blob/2f988f198f35d25b1454fa2504a0e4c348100549/8.4/docker-entrypoint.sh#L223-L240 and https://github.com/docker-library/mysql/blob/2f988f198f35d25b1454fa2504a0e4c348100549/8.4/docker-entrypoint.sh#L276-L285. Item sources (4 of 4; shown for 8.4; pinned commit 2f988f198f35d25b1454fa2504a0e4c348100549): https://github.com/docker-library/mysql/blob/2f988f198f35d25b1454fa2504a0e4c348100549/8.4/docker-entrypoint.sh#L380-L390
- MySQL's Docker server package `my.cnf`, which sets no bind address (pinned tag mysql-8.4.9; the same in mysql-9.7.2 and mysql-26.7.0): https://github.com/mysql/mysql-server/blob/mysql-8.4.9/packaging/rpm-docker/my.cnf.in and https://github.com/mysql/mysql-server/blob/mysql-8.4.9/packaging/rpm-docker/mysql.spec.in#L298
- Official MariaDB Docker images (10.6 through 13.1, Ubuntu and UBI; shown for 11.8; pinned commit 1a4c8e99f7816c8d97df11eee52098522dc770cf): the Ubuntu build comments out every `bind-address` line and runs `CMD ["mariadbd"]`, and the UBI build installs the `MariaDB-server` package and copies in `docker.cnf`. The entrypoint topics of the same images (shown for 11.8; pinned commit 1a4c8e99f7816c8d97df11eee52098522dc770cf) are the entrypoint's `file_env` helper, password requirement, `MARIADB_`/`MYSQL_` variable merging, root host default `%` and `root@'${MARIADB_ROOT_HOST}'` account. Item sources (1 of 6; shown for 11.8; pinned commit 1a4c8e99f7816c8d97df11eee52098522dc770cf): https://github.com/MariaDB/mariadb-docker/blob/1a4c8e99f7816c8d97df11eee52098522dc770cf/11.8/Dockerfile#L125-L127 and https://github.com/MariaDB/mariadb-docker/blob/1a4c8e99f7816c8d97df11eee52098522dc770cf/11.8/Dockerfile#L141-L144. Item sources (2 of 6; shown for 11.8; pinned commit 1a4c8e99f7816c8d97df11eee52098522dc770cf): https://github.com/MariaDB/mariadb-docker/blob/1a4c8e99f7816c8d97df11eee52098522dc770cf/11.8-ubi/Dockerfile#L37 and https://github.com/MariaDB/mariadb-docker/blob/1a4c8e99f7816c8d97df11eee52098522dc770cf/11.8-ubi/Dockerfile#L96. Item sources (3 of 6; shown for 11.8; pinned commit 1a4c8e99f7816c8d97df11eee52098522dc770cf): https://github.com/MariaDB/mariadb-docker/blob/1a4c8e99f7816c8d97df11eee52098522dc770cf/docker.cnf and https://github.com/MariaDB/mariadb-docker/blob/1a4c8e99f7816c8d97df11eee52098522dc770cf/11.8/docker-entrypoint.sh#L25-L40. Item sources (4 of 6; shown for 11.8; pinned commit 1a4c8e99f7816c8d97df11eee52098522dc770cf): https://github.com/MariaDB/mariadb-docker/blob/1a4c8e99f7816c8d97df11eee52098522dc770cf/11.8/docker-entrypoint.sh#L44-L52 and https://github.com/MariaDB/mariadb-docker/blob/1a4c8e99f7816c8d97df11eee52098522dc770cf/11.8/docker-entrypoint.sh#L168-L170. Item sources (5 of 6; shown for 11.8; pinned commit 1a4c8e99f7816c8d97df11eee52098522dc770cf): https://github.com/MariaDB/mariadb-docker/blob/1a4c8e99f7816c8d97df11eee52098522dc770cf/11.8/docker-entrypoint.sh#L269 and https://github.com/MariaDB/mariadb-docker/blob/1a4c8e99f7816c8d97df11eee52098522dc770cf/11.8/docker-entrypoint.sh#L287-L288. Item sources (6 of 6; shown for 11.8; pinned commit 1a4c8e99f7816c8d97df11eee52098522dc770cf): https://github.com/MariaDB/mariadb-docker/blob/1a4c8e99f7816c8d97df11eee52098522dc770cf/11.8/docker-entrypoint.sh#L394-L409
- MariaDB packaged `bind-address` (Debian `127.0.0.1`, RPM commented out) and the unset bind that listens on the IPv4 wildcard and, where available, the IPv6 one (pinned tag mariadb-11.8.9; the packaged settings, the `*` handling and the bind loop are the same at every shipped version, 10.6.28 through 13.1.1). Item sources (1 of 2; pinned tag mariadb-11.8.9): https://github.com/MariaDB/server/blob/mariadb-11.8.9/debian/additions/mariadb.conf.d/50-server.cnf#L27, https://github.com/MariaDB/server/blob/mariadb-11.8.9/support-files/rpm/server.cnf#L40 and https://github.com/MariaDB/server/blob/mariadb-11.8.9/sql/mysqld.cc#L2436-L2439. Item sources (2 of 2; pinned tag mariadb-11.8.9): https://github.com/MariaDB/server/blob/mariadb-11.8.9/sql/mysqld.cc#L2482-L2493 and https://github.com/MariaDB/server/blob/mariadb-11.8.9/sql/mysqld.cc#L2540-L2552
- MySQL 9.7 and 26.7 `bind_address` and `mysqlx_bind_address` defaults (`*`), with the X Plugin enabled by default. Item sources: https://dev.mysql.com/doc/refman/9.7/en/server-system-variables.html#sysvar_bind_address, https://dev.mysql.com/doc/refman/26.7/en/server-system-variables.html#sysvar_bind_address, https://dev.mysql.com/doc/refman/9.7/en/x-plugin-options-system-variables.html and https://dev.mysql.com/doc/refman/26.7/en/x-plugin-options-system-variables.html
- `skip_networking` stops TCP listening: the MySQL manual, the X Plugin creating no TCP listener when it is `ON` (pinned tag mysql-8.4.9; the same in mysql-9.7.2 and mysql-26.7.0), and the MariaDB manual. Item sources: https://dev.mysql.com/doc/refman/8.4/en/server-system-variables.html#sysvar_skip_networking, https://github.com/mysql/mysql-server/blob/mysql-8.4.9/plugin/x/src/ngs/socket_acceptors_task.cc#L145-L163 and https://mariadb.com/docs/server/server-management/variables-and-modes/server-system-variables#skip_networking
- MySQL encrypted connections: https://dev.mysql.com/doc/refman/8.4/en/using-encrypted-connections.html
- MySQL secure deployment and TLS protocol support: https://dev.mysql.com/doc/mysql-secure-deployment-guide/8.0/en/secure-deployment-secure-connections.html
- MySQL automatic certificate generation: https://dev.mysql.com/doc/refman/8.4/en/creating-ssl-rsa-files-using-mysql.html
- MySQL server variables, including bind_address, require_secure_transport, and secure_file_priv: https://dev.mysql.com/doc/refman/8.4/en/server-system-variables.html
- MySQL 8.0 X Plugin options and defaults: https://dev.mysql.com/doc/refman/8.0/en/x-plugin-options-system-variables.html
- MySQL 8.4 X Plugin options and defaults: https://dev.mysql.com/doc/refman/8.4/en/x-plugin-options-system-variables.html
- MySQL CREATE USER: https://dev.mysql.com/doc/refman/8.4/en/create-user.html
- MySQL ALTER USER: https://dev.mysql.com/doc/refman/8.4/en/alter-user.html
- MySQL GRANT: https://dev.mysql.com/doc/refman/8.4/en/grant.html
- MySQL account names and host matching: https://dev.mysql.com/doc/refman/8.4/en/account-names.html
- MySQL roles: https://dev.mysql.com/doc/refman/8.4/en/roles.html
- MySQL privileges: https://dev.mysql.com/doc/refman/8.4/en/privileges-provided.html
- MySQL 8.4 changes and removals: https://dev.mysql.com/doc/refman/8.4/en/mysql-nutshell.html
- MySQL installation hardening: https://dev.mysql.com/doc/refman/8.4/en/mysql-secure-installation.html
- MySQL grant tables: https://dev.mysql.com/doc/refman/8.4/en/grant-tables.html
- MySQL SHOW GRANTS: https://dev.mysql.com/doc/refman/8.4/en/show-grants.html
- MySQL 8.0 caching SHA-2 authentication: https://dev.mysql.com/doc/refman/8.0/en/caching-sha2-pluggable-authentication.html
- MySQL 8.4 caching SHA-2 authentication: https://dev.mysql.com/doc/refman/8.4/en/caching-sha2-pluggable-authentication.html
- MySQL native authentication lifecycle: https://dev.mysql.com/doc/refman/8.4/en/native-pluggable-authentication.html
- MySQL 8.0 password validation component: https://dev.mysql.com/doc/refman/8.0/en/validate-password.html
- MySQL password validation behavior: https://dev.mysql.com/doc/refman/8.4/en/validate-password.html
- MySQL validation component installation: https://dev.mysql.com/doc/refman/8.4/en/validate-password-installation.html
- MySQL validation component migration: https://dev.mysql.com/doc/refman/8.4/en/validate-password-transitioning.html
- MySQL validation variables: https://dev.mysql.com/doc/refman/8.4/en/validate-password-options-variables.html
- MySQL variable assignment and persistence: https://dev.mysql.com/doc/refman/8.4/en/set-variable.html
- MySQL password management: https://dev.mysql.com/doc/refman/8.4/en/password-management.html
- MySQL LOCAL loading security: https://dev.mysql.com/doc/refman/8.4/en/load-data-local-security.html
- MySQL LOAD DATA syntax and privileges: https://dev.mysql.com/doc/refman/8.4/en/load-data.html
- MySQL option-file syntax and groups: https://dev.mysql.com/doc/refman/8.4/en/option-files.html
- MySQL option-file command-line controls: https://dev.mysql.com/doc/refman/8.4/en/option-file-options.html
- MySQL connection options and password prompting: https://dev.mysql.com/doc/refman/8.4/en/connection-options.html
- MySQL client options: https://dev.mysql.com/doc/refman/8.4/en/mysql-command-options.html
- MySQL interactive client commands: https://dev.mysql.com/doc/refman/8.4/en/mysql-commands.html
- MySQL server errors: https://dev.mysql.com/doc/mysql-errors/8.4/en/server-error-reference.html
- MySQL session cipher status: https://dev.mysql.com/doc/refman/8.4/en/server-status-variables.html#statvar_Ssl_cipher
- MySQL SHOW VARIABLES: https://dev.mysql.com/doc/refman/8.4/en/show-variables.html
- MySQL SELECT syntax: https://dev.mysql.com/doc/refman/8.4/en/select.html
- MySQL INSERT syntax: https://dev.mysql.com/doc/refman/8.4/en/insert.html
- MySQL SHOW DATABASES semantics: https://dev.mysql.com/doc/refman/8.4/en/show-databases.html
- MySQL multifactor authentication: https://dev.mysql.com/doc/refman/8.0/en/multifactor-authentication.html
- MySQL FIDO authentication: https://dev.mysql.com/doc/refman/8.0/en/fido-pluggable-authentication.html
- MySQL WebAuthn authentication: https://dev.mysql.com/doc/refman/8.4/en/webauthn-pluggable-authentication.html
- MariaDB TLS overview: https://mariadb.com/docs/server/security/encryption/data-in-transit-encryption/secure-connections-overview
- MariaDB TLS configuration: https://mariadb.com/docs/server/security/encryption/data-in-transit-encryption/securing-connections-for-client-and-server
- MariaDB automatic TLS requirements: https://mariadb.com/docs/server/security/encryption/data-in-transit-encryption/zero-configuration-ssl
- MariaDB TLS variables: https://mariadb.com/docs/server/security/encryption/data-in-transit-encryption/ssltls-system-variables
- MariaDB server variables: https://mariadb.com/docs/server/server-management/variables-and-modes/server-system-variables
- MariaDB ed25519 authentication: https://mariadb.com/docs/server/reference/plugins/authentication-plugins/authentication-plugin-ed25519
- MariaDB SHA-256 authentication availability: https://mariadb.com/docs/server/reference/plugins/authentication-plugins/authentication-plugin-sha-256
- MariaDB CREATE USER: https://mariadb.com/docs/server/reference/sql-statements/account-management-sql-statements/create-user
- MariaDB ALTER USER: https://mariadb.com/docs/server/reference/sql-statements/account-management-sql-statements/alter-user
- MariaDB GRANT and privilege availability: https://mariadb.com/docs/server/reference/sql-statements/account-management-sql-statements/grant
- MariaDB roles overview: https://mariadb.com/docs/server/security/user-account-management/roles/roles_overview
- MariaDB SHOW GRANTS: https://mariadb.com/docs/server/reference/sql-statements/administrative-sql-statements/show/show-grants
- MariaDB SET DEFAULT ROLE: https://mariadb.com/docs/server/reference/sql-statements/account-management-sql-statements/set-default-role
- MariaDB SET ROLE: https://mariadb.com/docs/server/reference/sql-statements/account-management-sql-statements/set-role
- MariaDB PUBLIC role: https://mariadb.com/docs/server/security/user-account-management/roles/system-users-roles-and-privileges
- MariaDB installation hardening: https://mariadb.com/docs/server/clients-and-utilities/deployment-tools/mariadb-secure-installation
- MariaDB mysql.user compatibility view: https://mariadb.com/docs/server/reference/system-tables/the-mysql-database-tables/mysql-user-table
- MariaDB mysql.db grant table: https://mariadb.com/docs/server/reference/system-tables/the-mysql-database-tables/mysql-db-table
- MariaDB Simple Password Check: https://mariadb.com/docs/server/reference/plugins/password-validation-plugins/simple-password-check-plugin
- MariaDB Password Reuse Check and version notes: https://mariadb.com/docs/server/reference/plugins/password-validation-plugins/password-reuse-check-plugin
- MDEV-28838, the reuse plugin mixed user name and password in its stored value (checked December 2026): https://jira.mariadb.org/browse/MDEV-28838
- MariaDB stable supported lines when checked in December 2026, 13.1 (rolling) and 12.3, 11.8, 11.4 and 10.11 (long term support): https://downloads.mariadb.org/rest-api/mariadb/
- MariaDB latest releases 13.1.2 and 12.3.4 when checked in December 2026: https://downloads.mariadb.org/rest-api/mariadb/13.1/ ; https://downloads.mariadb.org/rest-api/mariadb/12.3/
- MariaDB latest releases 11.8.10, 11.4.14 and 10.11.20 when checked in December 2026: https://downloads.mariadb.org/rest-api/mariadb/11.8/ ; https://downloads.mariadb.org/rest-api/mariadb/11.4/ ; https://downloads.mariadb.org/rest-api/mariadb/10.11/
- MariaDB password reuse interval: https://mariadb.com/docs/server/reference/plugins/password-validation-plugins/password_reuse_check_interval
- MariaDB secure_timestamp and session-clock restrictions: https://mariadb.com/docs/server/server-management/variables-and-modes/server-system-variables#secure_timestamp
- MariaDB password expiry: https://mariadb.com/docs/server/security/user-account-management/user-password-expiry
- MariaDB LOAD DATA: https://mariadb.com/docs/server/reference/sql-statements/data-manipulation/inserting-loading-data/load-data-into-tables-or-index/load-data-infile
- MariaDB client options: https://mariadb.com/docs/server/clients-and-utilities/mariadb-client/mariadb-command-line-client
- MariaDB protocol differences: https://mariadb.com/docs/server/reference/clientserver-protocol/mariadb-protocol-differences-with-mysql
- MariaDB startup troubleshooting: https://mariadb.com/docs/server/server-management/starting-and-stopping-mariadb/what-to-do-if-mariadb-doesnt-start
- MariaDB systemd socket activation: https://mariadb.com/docs/server/server-management/starting-and-stopping-mariadb/systemd/configuring
- MariaDB audit plugin overview (checked November 2026): https://mariadb.com/docs/server/reference/plugins/mariadb-audit-plugin
- MariaDB audit plugin `server_audit` defaults, event classes, status variables, log-file failure handling and password masking (pinned tag mariadb-11.8.9) (checked November 2026): https://github.com/MariaDB/server/blob/mariadb-11.8.9/plugin/server_audit/server_audit.c


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- mysql: MySQL reference (8.4)
- mysql8: MySQL reference (8.0)
- mysql9: MySQL reference (9.7)
- mysql26: MySQL reference (26.7)
- package: MySQL Docker package (mysql-8.4.9)
- mpackage: MariaDB package source (mariadb-11.8.9)
- image: MySQL image source (2f988f198f35d25b1454fa2504a0e4c348100549)
- maria: MariaDB documentation (unknown)
- mimage: MariaDB image source (1a4c8e99f7816c8d97df11eee52098522dc770cf)

Claims (full source mapping in the JSON block below):

- classic-bind (REASONED; mysql): MySQL bind_address defaults to *; restrict classic TCP 3306 to loopback or deliberate private interfaces.
- server-tls (REASONED; mysql8, maria): Configure CA/certificate/key, require_secure_transport and TLSv1.2/TLSv1.3, then restart; TLSv1.3 needs compatible libraries, MySQL 8.0.16+/OpenSSL 1.1.1+.
- auto-cert (REASONED; mysql): MySQL can generate missing TLS files under documented conditions; generated server certificates lack the deployment hostname and fail VERIFY_IDENTITY.
- socket (REASONED; mysql): Global require_secure_transport permits Unix sockets; MySQL account REQUIRE SSL takes precedence and disallows that account's socket connection.
- maria-tls (REASONED; maria): MariaDB require_secure_transport dates from 10.5.2; 11.4 automatic TLS needs compatible clients and plugins, so mixed deployments may still need explicit CA settings.
- x-listener (REASONED; mysql8, mysql, mysql9, mysql26): MySQL 8.0/8.4/9.7/26.7 enable X Plugin with separate wildcard 33060; bind it separately or set mysqlx=OFF and restart.
- maria-protocol (REASONED; maria): MariaDB has no MySQL X Protocol. Guide advice: omit X Plugin options. Unknown options can prevent startup.
- image-listeners (REASONED; image, package, mysql, mysql9, mysql26): Pinned MySQL images install Docker packages with no bind setting, retaining wildcard classic/X listeners unless arguments or option files restrict them.
- mimage-listeners (REASONED; mimage, mpackage): Pinned MariaDB 10.6-13.1 Ubuntu images comment out bind-address; UBI leaves it commented, enabling IPv4 wildcard and IPv6 where available.
- skip-networking (REASONED; package, mysql, maria): skip_networking stops TCP listeners, including MySQL X; mounted options and mysqlx=OFF can restrict image exposure.
- image-root (REASONED; image, mimage): New-directory initialization defaults root host to %, accepting _FILE; empty files suppress remote root unless MariaDB's preferred variable supplies a value.
- image-root-grants (REASONED; image, mimage): A nonempty non-localhost root host gets ALL on `*.*` WITH GRANT OPTION; MariaDB also grants PROXY. Guide advice: prefer localhost and private publication.
- image-empty-password (REASONED; image, mimage): Initialization needs a password/hash, random password or empty-password opt-in; any nonempty opt-in, even no, can create passwordless remote root.
- account-tls (REASONED; mysql, maria): REQUIRE SSL or X509 independently constrains existing accounts; match the source address seen by the server and avoid deprecated MySQL host wildcards.
- runtime (REASONED; mysql, maria): Use separate table-scoped runtime accounts and migration administrators; MySQL caching_sha2_password and MariaDB ed25519 examples require compatible clients.
- password-input (REASONED; mysql, maria): Enter password-bearing SQL through authenticated client input, never shell or -e arguments; use an empty -p prompt for login.
- maria-ed25519 (REASONED; maria): MariaDB 10.4+ supports ed25519 PASSWORD() form; install the plugin and check connectors; ordinary IDENTIFIED BY is not MySQL's default.
- cleanup (REASONED; mysql, maria): Interactive hardening removes anonymous users, unused remote root and disposable test access; inventory grants and preserve administrative access.
- maria-root (REASONED; maria): MariaDB 10.4+ normally supports socket-authenticated local root; mysql.user is a compatibility view, not a table to edit directly.
- roles (REASONED; mysql, maria): Role assignment and activation differ; MariaDB default-role syntax uses FOR and one current role; MySQL supports multiple active roles.
- admin-privileges (REASONED; mysql, maria): Withhold FILE, SUPER and account/global administration; MySQL 8.4 replaces SET_USER_ID with newer definer privileges; MariaDB SET USER dates from 10.5.
- maria-public (REASONED; maria): MariaDB 10.11+ PUBLIC grants apply to all users; inspect and revoke at their granted scope while preserving intended access.
- mysql-auth (REASONED; mysql8, mysql): MySQL 8.0/8.4 default new accounts to caching_sha2_password; existing plugins persist. Native passwords deprecated in 8.0.34, disabled in 8.4, removed in 9.0.
- maria-sha2 (REASONED; maria): MariaDB documents server caching_sha2_password in Community 12.1 and Enterprise 11.8; syntax/defaults are not interchangeable with MySQL.
- validation (REASONED; mysql8, mysql): MySQL 8.0/8.4 validation component uses dotted settings; inspect installation and migrate old plugins before applying MEDIUM and example length values.
- mysql-reuse (REASONED; mysql): SET PERSIST retains example password history/reuse policy across restart; account-specific settings override globals.
- password-current (REASONED; mysql): PASSWORD REQUIRE CURRENT governs ordinary self-service changes, not privileged resets; external accounts use their identity system's policy.
- expiry (REASONED; mysql, maria): Use account expiration only with a working rotation process; MariaDB supports expiration too.
- maria-validation (REASONED; maria): Install MariaDB Simple Password Check and reuse plugins; persist their distinct settings and strict validation so supplied hashes cannot bypass validators.
- maria-reuse (REASONED; maria): MariaDB reuse checking dates from 10.7. Guide advice: use plugin 2.0. Interval zero retains history indefinitely; the format upgrade invalidated earlier history.
- timestamp (REASONED; maria): MariaDB secure_timestamp defaults NO, permitting session-clock expiration bypass; restart with YES or replication, choosing replication on replicas.
- mfa (REASONED; mysql8, mysql): MySQL 8.0.27+ supports up to three factors, with restrictions on later factors; Enterprise FIDO is deprecated from 8.0.35 and removed in 8.4; WebAuthn replaces it from 8.2.
- machine-cert (REASONED; mysql): Community REQUIRE X509 adds a machine-held certificate to password authentication, not human MFA; protect human entrypoints separately.
- local-loading (REASONED; mysql, maria): Disable LOCAL on server and clients separately; MySQL 8.4 server default is OFF, MariaDB's is ON; CLI option groups do not configure application libraries.
- server-files (REASONED; mysql, maria): MySQL secure_file_priv=NULL disables governed operations; empty removes restriction. MariaDB uses a directory, not NULL; both require restart.
- file-privilege (REASONED; mysql, maria): Withhold FILE from runtime users, but LOAD DATA LOCAL does not require MySQL FILE; test import/restore workflows before disabling LOCAL.
- client-identity (REASONED; mysql, maria): MySQL REQUIRED encrypts, VERIFY_CA checks chain, VERIFY_IDENTITY adds hostname; MariaDB uses --ssl --ssl-verify-server-cert with CA trust.
- client-cert (REASONED; mysql, maria): X509 accounts also need the client certificate and protected key; CA trust alone is insufficient.
- verify-transport (REASONED; mysql, maria): Matched TLS success identifies CURRENT_USER and a cipher; plaintext must succeed without restrictions and fail after enforcement. Error 3159 is specific; 1045 alone is not.
- verify-server-cert (REASONED; mysql): Wrong trusted identity or unrelated CA must fail verification while the correct CA/hostname succeeds against the same endpoint.
- verify-client-cert (REASONED; mysql, maria): With option-file inheritance disabled, SSL-only permits certificate-free login; X509 rejects it while the certificate-bearing control succeeds; test subject/issuer separately.
- verify-listeners (REASONED; mysql): Inspect all classic/X listeners and nondefault ports; fixed interfaces retain permitted-client success. A stopped service is not proof of restriction.
- socket-activation (REASONED; maria): MariaDB systemd socket activation can bypass bind_address selection. Guide advice: configure the socket unit or disable activation and inspect listeners.
- verify-roles (REASONED; mysql): MySQL SHOW GRANTS omits mandatory roles and unexpanded role privileges; combine mandatory/explicit roles with USING and test SET ROLE ALL.
- verify-maria-roles (REASONED; maria): MariaDB requires recursive role inspection and each role activated separately; PUBLIC applies independently, and USAGE ON `*.*` grants no data privileges.
- verify-grants (REASONED; mysql, maria): Existing orders read stays allowed while private_probe changes from success under broad grants to privilege denial; test each available role.
- verify-cleanup (REASONED; mysql, maria): Before/after inventories must remove unintended anonymous, remote-root and test grants while preserving administrative and runtime positive controls.
- verify-local (REASONED; mysql, maria): Disable LOCAL separately at client and server, keeping the other side enabled; a readable fixture loads in the exposed state, is refused fixed, and ordinary insertion succeeds.
- verify-server-files (REASONED; mysql, maria): MySQL NULL must refuse a previously successful readable-file load; MariaDB must deny an outside-directory fixture while permitting the allowed directory.
- verify-policy (REASONED; mysql, maria): Read global policy and account overrides, then repeat after restart; MariaDB plugins must be active, the reuse plugin version 2.0, and secure_timestamp REPLICATION or deliberate YES.
- verify-weak (REASONED; mysql, maria): Weak password accepted without validation must be rejected with validation while a fresh compliant password succeeds under the same auth plugin.
- verify-reuse (REASONED; mysql, maria): After two compliant passwords, reuse of the first must fail only with recorded protection; a third fresh password must succeed.
- visibility (REASONED; mysql): SHOW DATABASES visibility follows privileges and can broaden through global grants; hiding names is not an access boundary.
- maria-audit (REASONED; maria, mpackage): MariaDB server_audit records connections, queries and table access. From 11.8.9 source reading, logging defaults off, an empty event set logs every class, and output defaults to file server_audit.log. Install, load and enable syntax is not given. MySQL Enterprise Audit is not covered.
- maria-audit-file (REASONED; mpackage): From 11.8.9 source reading, an uncreatable server_audit log file turns logging off and sets server_audit_last_error; the log holds query text with only recognized password forms masked, so restrict access to it.
- verify-maria-audit (REASONED; mpackage): Fixed MariaDB shows server_audit_active ON, zero write failures, empty last error, include and exclude lists empty unless deliberate, and an event set empty or holding CONNECT and QUERY_DCL; a wrong-password login yields FAILED_CONNECT and CREATE/DROP USER yield QUERY records only while logging is on. Not observed.
- local-guards (DEMONSTRATED; mysql, maria): Historical invalid-input and valid-dispatch checks tested guards only, in an earlier form whose guard refusals exited with status 1; the current form was not re-run, and no database behavior was simulated.
- local-ini (DEMONSTRATED; mysql, maria): Historical in-memory INI parsing checked structure only; native configuration acceptance and restart behavior remain unobserved.

````json
{
  "schema": 1,
  "checked": "2026-09-26",
  "documentation_checked": "2026-09",
  "body_sha256": "60bc32ff7c10debfc43c3072db7ce829df59b48b674b5aca27f6ec8ca59e7687",
  "components": {
    "mysql": {
      "name": "MySQL reference",
      "basis": "8.4",
      "sources": {
        "s5735e0088e90": "https://dev.mysql.com/doc/refman/8.4/en/server-system-variables.html",
        "s02467be75571": "https://dev.mysql.com/doc/refman/8.4/en/creating-ssl-rsa-files-using-mysql.html",
        "sf426889734dd": "https://dev.mysql.com/doc/refman/8.4/en/x-plugin-options-system-variables.html",
        "sa8e974b8e0d7": "https://dev.mysql.com/doc/refman/8.4/en/server-system-variables.html#sysvar_skip_networking",
        "sac4976c6bd73": "https://dev.mysql.com/doc/refman/8.4/en/alter-user.html",
        "scb682cfeeeca": "https://dev.mysql.com/doc/refman/8.4/en/account-names.html",
        "s4009a8e12cba": "https://dev.mysql.com/doc/refman/8.4/en/create-user.html",
        "sd25a34fe4ed0": "https://dev.mysql.com/doc/refman/8.4/en/grant.html",
        "s156681123604": "https://dev.mysql.com/doc/refman/8.4/en/connection-options.html",
        "sdde2cdb741bf": "https://dev.mysql.com/doc/refman/8.4/en/mysql-secure-installation.html",
        "sa14ee7281ad5": "https://dev.mysql.com/doc/refman/8.4/en/grant-tables.html",
        "s952465620b96": "https://dev.mysql.com/doc/refman/8.4/en/roles.html",
        "s43872576f07a": "https://dev.mysql.com/doc/refman/8.4/en/privileges-provided.html",
        "s06deabf43b11": "https://dev.mysql.com/doc/refman/8.4/en/mysql-nutshell.html",
        "s2155b7025770": "https://dev.mysql.com/doc/refman/8.4/en/caching-sha2-pluggable-authentication.html",
        "sb70c5dad340c": "https://dev.mysql.com/doc/refman/8.4/en/native-pluggable-authentication.html",
        "sd2bc0b9cb818": "https://dev.mysql.com/doc/refman/8.4/en/validate-password-installation.html",
        "saeede1fe7252": "https://dev.mysql.com/doc/refman/8.4/en/validate-password-transitioning.html",
        "s84a5e3838b24": "https://dev.mysql.com/doc/refman/8.4/en/validate-password-options-variables.html",
        "s79d05dce135c": "https://dev.mysql.com/doc/refman/8.4/en/set-variable.html",
        "sf95e18b15977": "https://dev.mysql.com/doc/refman/8.4/en/password-management.html",
        "s807a77fa8872": "https://dev.mysql.com/doc/refman/8.4/en/webauthn-pluggable-authentication.html",
        "s09db2b328d11": "https://dev.mysql.com/doc/refman/8.4/en/load-data-local-security.html",
        "s58e2db31fec2": "https://dev.mysql.com/doc/refman/8.4/en/option-files.html",
        "s37e2128d2672": "https://dev.mysql.com/doc/refman/8.4/en/load-data.html",
        "s2170f2fa1a36": "https://dev.mysql.com/doc/refman/8.4/en/using-encrypted-connections.html",
        "s3005ba5afda3": "https://dev.mysql.com/doc/mysql-errors/8.4/en/server-error-reference.html",
        "sf55a7efb90a1": "https://dev.mysql.com/doc/refman/8.4/en/server-status-variables.html#statvar_Ssl_cipher",
        "seadf3241ca81": "https://dev.mysql.com/doc/refman/8.4/en/option-file-options.html",
        "se2551ca67504": "https://dev.mysql.com/doc/refman/8.4/en/show-grants.html",
        "sd3caefce406e": "https://dev.mysql.com/doc/refman/8.4/en/validate-password.html",
        "s72c17cae9130": "https://dev.mysql.com/doc/refman/8.4/en/show-databases.html"
      }
    },
    "mysql8": {
      "name": "MySQL reference",
      "basis": "8.0",
      "sources": {
        "se7e8af620a73": "https://dev.mysql.com/doc/mysql-secure-deployment-guide/8.0/en/secure-deployment-secure-connections.html",
        "s5db5340a55f1": "https://dev.mysql.com/doc/refman/8.0/en/x-plugin-options-system-variables.html",
        "se2dd61ae3974": "https://dev.mysql.com/doc/refman/8.0/en/caching-sha2-pluggable-authentication.html",
        "scc31c12f1f93": "https://dev.mysql.com/doc/refman/8.0/en/validate-password.html",
        "sa937d1361fe1": "https://dev.mysql.com/doc/refman/8.0/en/multifactor-authentication.html",
        "s909bd51d0626": "https://dev.mysql.com/doc/refman/8.0/en/fido-pluggable-authentication.html"
      }
    },
    "mysql9": {
      "name": "MySQL reference",
      "basis": "9.7",
      "sources": {
        "sf91257729cc8": "https://dev.mysql.com/doc/refman/9.7/en/x-plugin-options-system-variables.html",
        "s64801c5527fc": "https://dev.mysql.com/doc/refman/9.7/en/server-system-variables.html#sysvar_bind_address"
      }
    },
    "mysql26": {
      "name": "MySQL reference",
      "basis": "26.7",
      "sources": {
        "seedc84a3066a": "https://dev.mysql.com/doc/refman/26.7/en/x-plugin-options-system-variables.html",
        "sf51fbc6f0ff1": "https://dev.mysql.com/doc/refman/26.7/en/server-system-variables.html#sysvar_bind_address"
      }
    },
    "package": {
      "name": "MySQL Docker package",
      "basis": "mysql-8.4.9",
      "sources": {
        "sc4b86a122d43": "https://github.com/mysql/mysql-server/blob/mysql-8.4.9/packaging/rpm-docker/my.cnf.in",
        "scf03124d3cd4": "https://github.com/mysql/mysql-server/blob/mysql-8.4.9/plugin/x/src/ngs/socket_acceptors_task.cc#L145-L163"
      }
    },
    "mpackage": {
      "name": "MariaDB package source",
      "basis": "mariadb-11.8.9",
      "sources": {
        "s6443a34ade90": "https://github.com/MariaDB/server/blob/mariadb-11.8.9/debian/additions/mariadb.conf.d/50-server.cnf#L27",
        "s4fda00559270": "https://github.com/MariaDB/server/blob/mariadb-11.8.9/sql/mysqld.cc#L2436-L2439",
        "sbd05d481e581": "https://github.com/MariaDB/server/blob/mariadb-11.8.9/sql/mysqld.cc#L2482-L2493",
        "s4afb7d28204b": "https://github.com/MariaDB/server/blob/mariadb-11.8.9/sql/mysqld.cc#L2540-L2552",
        "sb92c4a37622f": "https://github.com/MariaDB/server/blob/mariadb-11.8.9/support-files/rpm/server.cnf#L40",
        "s99459f1be1cd": "https://github.com/MariaDB/server/blob/mariadb-11.8.9/plugin/server_audit/server_audit.c"
      }
    },
    "image": {
      "name": "MySQL image source",
      "basis": "2f988f198f35d25b1454fa2504a0e4c348100549",
      "sources": {
        "s7554ea4715fb": "https://github.com/docker-library/mysql/blob/2f988f198f35d25b1454fa2504a0e4c348100549/8.4/Dockerfile.oracle#L61-L89",
        "s0a0474927ded": "https://github.com/docker-library/mysql/blob/2f988f198f35d25b1454fa2504a0e4c348100549/8.4/docker-entrypoint.sh#L138-L147",
        "s01efe3052035": "https://github.com/docker-library/mysql/blob/2f988f198f35d25b1454fa2504a0e4c348100549/8.4/docker-entrypoint.sh#L276-L285",
        "s20a475be2b96": "https://github.com/docker-library/mysql/blob/2f988f198f35d25b1454fa2504a0e4c348100549/8.4/docker-entrypoint.sh#L223-L240",
        "s2b7b9e5f4c61": "https://github.com/docker-library/mysql/blob/2f988f198f35d25b1454fa2504a0e4c348100549/8.4/docker-entrypoint.sh#L380-L390",
        "se676b35ed40f": "https://github.com/docker-library/mysql/blob/2f988f198f35d25b1454fa2504a0e4c348100549/8.4/docker-entrypoint.sh#L28-L43"
      }
    },
    "maria": {
      "name": "MariaDB documentation",
      "basis": "unknown",
      "sources": {
        "s3b01f389dd01": "https://mariadb.com/docs/server/security/encryption/data-in-transit-encryption/ssltls-system-variables",
        "saedca564ea11": "https://mariadb.com/docs/server/server-management/variables-and-modes/server-system-variables",
        "s3c643ec089e3": "https://mariadb.com/docs/server/security/encryption/data-in-transit-encryption/zero-configuration-ssl",
        "sbfabc23dbaf0": "https://mariadb.com/docs/server/reference/clientserver-protocol/mariadb-protocol-differences-with-mysql",
        "sa80a8ed71629": "https://mariadb.com/docs/server/server-management/starting-and-stopping-mariadb/what-to-do-if-mariadb-doesnt-start",
        "s528037737579": "https://mariadb.com/docs/server/server-management/variables-and-modes/server-system-variables#skip_networking",
        "s3243686162ad": "https://mariadb.com/docs/server/reference/sql-statements/account-management-sql-statements/alter-user",
        "s1e467414669c": "https://mariadb.com/docs/server/reference/plugins/authentication-plugins/authentication-plugin-ed25519",
        "s7c876d9fdf39": "https://mariadb.com/docs/server/reference/sql-statements/account-management-sql-statements/create-user",
        "scff3a7165e15": "https://mariadb.com/docs/server/reference/sql-statements/account-management-sql-statements/grant",
        "s368aa92bc449": "https://mariadb.com/docs/server/clients-and-utilities/mariadb-client/mariadb-command-line-client",
        "sad2488929b7b": "https://mariadb.com/docs/server/clients-and-utilities/deployment-tools/mariadb-secure-installation",
        "s390f967a4b54": "https://mariadb.com/docs/server/reference/system-tables/the-mysql-database-tables/mysql-user-table",
        "s565ef2474582": "https://mariadb.com/docs/server/reference/sql-statements/account-management-sql-statements/set-default-role",
        "s4790add18739": "https://mariadb.com/docs/server/reference/sql-statements/account-management-sql-statements/set-role",
        "s475fb165ca34": "https://mariadb.com/docs/server/security/user-account-management/roles/system-users-roles-and-privileges",
        "s441eb805b2fc": "https://mariadb.com/docs/server/reference/plugins/authentication-plugins/authentication-plugin-sha-256",
        "s80ac7714220c": "https://mariadb.com/docs/server/security/user-account-management/user-password-expiry",
        "s9e17c3adbc4f": "https://mariadb.com/docs/server/reference/plugins/password-validation-plugins/simple-password-check-plugin",
        "sf9fb4aa4058e": "https://mariadb.com/docs/server/reference/plugins/password-validation-plugins/password-reuse-check-plugin",
        "sc20911721ab4": "https://mariadb.com/docs/server/reference/plugins/password-validation-plugins/password_reuse_check_interval",
        "sf1dfed44f8b4": "https://mariadb.com/docs/server/server-management/variables-and-modes/server-system-variables#secure_timestamp",
        "se84c2903d176": "https://mariadb.com/docs/server/reference/sql-statements/data-manipulation/inserting-loading-data/load-data-into-tables-or-index/load-data-infile",
        "s141c472ec645": "https://mariadb.com/docs/server/server-management/starting-and-stopping-mariadb/systemd/configuring",
        "sf8dd7e9be0a6": "https://mariadb.com/docs/server/security/user-account-management/roles/roles_overview",
        "sc0f88b0f035f": "https://mariadb.com/docs/server/reference/sql-statements/administrative-sql-statements/show/show-grants",
        "s38f56f9ab3a3": "https://mariadb.com/docs/server/reference/system-tables/the-mysql-database-tables/mysql-db-table",
        "s8e7831afbb27": "https://mariadb.com/docs/server/reference/plugins/mariadb-audit-plugin"
      }
    },
    "mimage": {
      "name": "MariaDB image source",
      "basis": "1a4c8e99f7816c8d97df11eee52098522dc770cf",
      "sources": {
        "sccf5a83a982a": "https://github.com/MariaDB/mariadb-docker/blob/1a4c8e99f7816c8d97df11eee52098522dc770cf/11.8/Dockerfile#L125-L127",
        "sda3814070b7b": "https://github.com/MariaDB/mariadb-docker/blob/1a4c8e99f7816c8d97df11eee52098522dc770cf/docker.cnf",
        "s737f66e148d0": "https://github.com/MariaDB/mariadb-docker/blob/1a4c8e99f7816c8d97df11eee52098522dc770cf/11.8/docker-entrypoint.sh#L44-L52",
        "s88c31f952d76": "https://github.com/MariaDB/mariadb-docker/blob/1a4c8e99f7816c8d97df11eee52098522dc770cf/11.8/docker-entrypoint.sh#L269",
        "sad402b095652": "https://github.com/MariaDB/mariadb-docker/blob/1a4c8e99f7816c8d97df11eee52098522dc770cf/11.8/docker-entrypoint.sh#L287-L288",
        "s192c8bb1613e": "https://github.com/MariaDB/mariadb-docker/blob/1a4c8e99f7816c8d97df11eee52098522dc770cf/11.8/docker-entrypoint.sh#L394-L409",
        "s7594bc3fbc3b": "https://github.com/MariaDB/mariadb-docker/blob/1a4c8e99f7816c8d97df11eee52098522dc770cf/11.8/docker-entrypoint.sh#L168-L170",
        "s2bc107ec67a2": "https://github.com/MariaDB/mariadb-docker/blob/1a4c8e99f7816c8d97df11eee52098522dc770cf/11.8/docker-entrypoint.sh#L25-L40"
      }
    }
  },
  "claims": {
    "classic-bind": {"text": "MySQL bind_address defaults to *; restrict classic TCP 3306 to loopback or deliberate private interfaces.", "components": ["mysql"], "sources": ["mysql:s5735e0088e90"], "status": "REASONED"},
    "server-tls": {"text": "Configure CA/certificate/key, require_secure_transport and TLSv1.2/TLSv1.3, then restart; TLSv1.3 needs compatible libraries, MySQL 8.0.16+/OpenSSL 1.1.1+.", "components": ["mysql8", "maria"], "sources": ["mysql8:se7e8af620a73", "maria:s3b01f389dd01"], "status": "REASONED"},
    "auto-cert": {"text": "MySQL can generate missing TLS files under documented conditions; generated server certificates lack the deployment hostname and fail VERIFY_IDENTITY.", "components": ["mysql"], "sources": ["mysql:s02467be75571"], "status": "REASONED"},
    "socket": {"text": "Global require_secure_transport permits Unix sockets; MySQL account REQUIRE SSL takes precedence and disallows that account's socket connection.", "components": ["mysql"], "sources": ["mysql:s5735e0088e90"], "status": "REASONED"},
    "maria-tls": {"text": "MariaDB require_secure_transport dates from 10.5.2; 11.4 automatic TLS needs compatible clients and plugins, so mixed deployments may still need explicit CA settings.", "components": ["maria"], "sources": ["maria:saedca564ea11", "maria:s3c643ec089e3"], "status": "REASONED"},
    "x-listener": {"text": "MySQL 8.0/8.4/9.7/26.7 enable X Plugin with separate wildcard 33060; bind it separately or set mysqlx=OFF and restart.", "components": ["mysql8", "mysql", "mysql9", "mysql26"], "sources": ["mysql8:s5db5340a55f1", "mysql:sf426889734dd", "mysql9:sf91257729cc8", "mysql26:seedc84a3066a"], "status": "REASONED"},
    "maria-protocol": {"text": "MariaDB has no MySQL X Protocol. Guide advice: omit X Plugin options. Unknown options can prevent startup.", "components": ["maria"], "sources": ["maria:sbfabc23dbaf0", "maria:sa80a8ed71629"], "status": "REASONED"},
    "image-listeners": {"text": "Pinned MySQL images install Docker packages with no bind setting, retaining wildcard classic/X listeners unless arguments or option files restrict them.", "components": ["image", "package", "mysql", "mysql9", "mysql26"], "sources": ["image:s7554ea4715fb", "package:sc4b86a122d43", "mysql:s5735e0088e90", "mysql:sf426889734dd", "mysql9:s64801c5527fc", "mysql26:sf51fbc6f0ff1"], "status": "REASONED"},
    "mimage-listeners": {"text": "Pinned MariaDB 10.6-13.1 Ubuntu images comment out bind-address; UBI leaves it commented, enabling IPv4 wildcard and IPv6 where available.", "components": ["mimage", "mpackage"], "sources": ["mimage:sccf5a83a982a", "mimage:sda3814070b7b", "mpackage:s6443a34ade90", "mpackage:s4fda00559270", "mpackage:sbd05d481e581", "mpackage:s4afb7d28204b", "mpackage:sb92c4a37622f"], "status": "REASONED"},
    "skip-networking": {"text": "skip_networking stops TCP listeners, including MySQL X; mounted options and mysqlx=OFF can restrict image exposure.", "components": ["package", "mysql", "maria"], "sources": ["package:scf03124d3cd4", "mysql:sa8e974b8e0d7", "maria:s528037737579"], "status": "REASONED"},
    "image-root": {"text": "New-directory initialization defaults root host to %, accepting _FILE; empty files suppress remote root unless MariaDB's preferred variable supplies a value.", "components": ["image", "mimage"], "sources": ["image:s01efe3052035", "mimage:s737f66e148d0", "mimage:s88c31f952d76", "image:s20a475be2b96", "image:se676b35ed40f", "mimage:s192c8bb1613e", "mimage:s2bc107ec67a2"], "status": "REASONED"},
    "image-root-grants": {"text": "A nonempty non-localhost root host gets ALL on `*.*` WITH GRANT OPTION; MariaDB also grants PROXY. Guide advice: prefer localhost and private publication.", "components": ["image", "mimage"], "sources": ["mimage:s192c8bb1613e", "image:s01efe3052035"], "status": "REASONED"},
    "image-empty-password": {"text": "Initialization needs a password/hash, random password or empty-password opt-in; any nonempty opt-in, even no, can create passwordless remote root.", "components": ["image", "mimage"], "sources": ["image:s2b7b9e5f4c61", "mimage:s7594bc3fbc3b", "mimage:s192c8bb1613e", "image:s0a0474927ded", "image:s01efe3052035", "mimage:sad402b095652"], "status": "REASONED"},
    "account-tls": {"text": "REQUIRE SSL or X509 independently constrains existing accounts; match the source address seen by the server and avoid deprecated MySQL host wildcards.", "components": ["mysql", "maria"], "sources": ["mysql:sac4976c6bd73", "mysql:scb682cfeeeca", "maria:s3243686162ad"], "status": "REASONED"},
    "runtime": {"text": "Use separate table-scoped runtime accounts and migration administrators; MySQL caching_sha2_password and MariaDB ed25519 examples require compatible clients.", "components": ["mysql", "maria"], "sources": ["mysql:s4009a8e12cba", "mysql:sd25a34fe4ed0", "maria:s1e467414669c", "maria:s7c876d9fdf39", "maria:scff3a7165e15"], "status": "REASONED"},
    "password-input": {"text": "Enter password-bearing SQL through authenticated client input, never shell or -e arguments; use an empty -p prompt for login.", "components": ["mysql", "maria"], "sources": ["mysql:s156681123604", "maria:s368aa92bc449"], "status": "REASONED"},
    "maria-ed25519": {"text": "MariaDB 10.4+ supports ed25519 PASSWORD() form; install the plugin and check connectors; ordinary IDENTIFIED BY is not MySQL's default.", "components": ["maria"], "sources": ["maria:s1e467414669c"], "status": "REASONED"},
    "cleanup": {"text": "Interactive hardening removes anonymous users, unused remote root and disposable test access; inventory grants and preserve administrative access.", "components": ["mysql", "maria"], "sources": ["mysql:sdde2cdb741bf", "mysql:sa14ee7281ad5", "maria:sad2488929b7b"], "status": "REASONED"},
    "maria-root": {"text": "MariaDB 10.4+ normally supports socket-authenticated local root; mysql.user is a compatibility view, not a table to edit directly.", "components": ["maria"], "sources": ["maria:sad2488929b7b", "maria:s390f967a4b54"], "status": "REASONED"},
    "roles": {"text": "Role assignment and activation differ; MariaDB default-role syntax uses FOR and one current role; MySQL supports multiple active roles.", "components": ["mysql", "maria"], "sources": ["mysql:s952465620b96", "maria:s565ef2474582", "maria:s4790add18739"], "status": "REASONED"},
    "admin-privileges": {"text": "Withhold FILE, SUPER and account/global administration; MySQL 8.4 replaces SET_USER_ID with newer definer privileges; MariaDB SET USER dates from 10.5.", "components": ["mysql", "maria"], "sources": ["mysql:s43872576f07a", "mysql:s06deabf43b11", "maria:scff3a7165e15"], "status": "REASONED"},
    "maria-public": {"text": "MariaDB 10.11+ PUBLIC grants apply to all users; inspect and revoke at their granted scope while preserving intended access.", "components": ["maria"], "sources": ["maria:s475fb165ca34", "maria:scff3a7165e15"], "status": "REASONED"},
    "mysql-auth": {"text": "MySQL 8.0/8.4 default new accounts to caching_sha2_password; existing plugins persist. Native passwords deprecated in 8.0.34, disabled in 8.4, removed in 9.0.", "components": ["mysql8", "mysql"], "sources": ["mysql8:se2dd61ae3974", "mysql:s2155b7025770", "mysql:sb70c5dad340c"], "status": "REASONED"},
    "maria-sha2": {"text": "MariaDB documents server caching_sha2_password in Community 12.1 and Enterprise 11.8; syntax/defaults are not interchangeable with MySQL.", "components": ["maria"], "sources": ["maria:s441eb805b2fc"], "status": "REASONED"},
    "validation": {"text": "MySQL 8.0/8.4 validation component uses dotted settings; inspect installation and migrate old plugins before applying MEDIUM and example length values.", "components": ["mysql8", "mysql"], "sources": ["mysql8:scc31c12f1f93", "mysql:sd2bc0b9cb818", "mysql:saeede1fe7252", "mysql:s84a5e3838b24"], "status": "REASONED"},
    "mysql-reuse": {"text": "SET PERSIST retains example password history/reuse policy across restart; account-specific settings override globals.", "components": ["mysql"], "sources": ["mysql:s79d05dce135c", "mysql:sf95e18b15977"], "status": "REASONED"},
    "password-current": {"text": "PASSWORD REQUIRE CURRENT governs ordinary self-service changes, not privileged resets; external accounts use their identity system's policy.", "components": ["mysql"], "sources": ["mysql:sf95e18b15977"], "status": "REASONED"},
    "expiry": {"text": "Use account expiration only with a working rotation process; MariaDB supports expiration too.", "components": ["mysql", "maria"], "sources": ["mysql:sf95e18b15977", "maria:s80ac7714220c"], "status": "REASONED"},
    "maria-validation": {"text": "Install MariaDB Simple Password Check and reuse plugins; persist their distinct settings and strict validation so supplied hashes cannot bypass validators.", "components": ["maria"], "sources": ["maria:s9e17c3adbc4f", "maria:sf9fb4aa4058e", "maria:saedca564ea11"], "status": "REASONED"},
    "maria-reuse": {"text": "MariaDB reuse checking dates from 10.7. Guide advice: use plugin 2.0. Interval zero retains history indefinitely; the format upgrade invalidated earlier history.", "components": ["maria"], "sources": ["maria:sf9fb4aa4058e", "maria:sc20911721ab4"], "status": "REASONED"},
    "timestamp": {"text": "MariaDB secure_timestamp defaults NO, permitting session-clock expiration bypass; restart with YES or replication, choosing replication on replicas.", "components": ["maria"], "sources": ["maria:sf1dfed44f8b4", "maria:s80ac7714220c"], "status": "REASONED"},
    "mfa": {"text": "MySQL 8.0.27+ supports up to three factors, with restrictions on later factors; Enterprise FIDO is deprecated from 8.0.35 and removed in 8.4; WebAuthn replaces it from 8.2.", "components": ["mysql8", "mysql"], "sources": ["mysql8:sa937d1361fe1", "mysql8:s909bd51d0626", "mysql:s807a77fa8872", "mysql:s06deabf43b11"], "status": "REASONED"},
    "machine-cert": {"text": "Community REQUIRE X509 adds a machine-held certificate to password authentication, not human MFA; protect human entrypoints separately.", "components": ["mysql"], "sources": ["mysql:s4009a8e12cba"], "status": "REASONED"},
    "local-loading": {"text": "Disable LOCAL on server and clients separately; MySQL 8.4 server default is OFF, MariaDB's is ON; CLI option groups do not configure application libraries.", "components": ["mysql", "maria"], "sources": ["mysql:s09db2b328d11", "maria:saedca564ea11", "mysql:s58e2db31fec2"], "status": "REASONED"},
    "server-files": {"text": "MySQL secure_file_priv=NULL disables governed operations; empty removes restriction. MariaDB uses a directory, not NULL; both require restart.", "components": ["mysql", "maria"], "sources": ["mysql:s5735e0088e90", "maria:saedca564ea11"], "status": "REASONED"},
    "file-privilege": {"text": "Withhold FILE from runtime users, but LOAD DATA LOCAL does not require MySQL FILE; test import/restore workflows before disabling LOCAL.", "components": ["mysql", "maria"], "sources": ["mysql:s37e2128d2672", "maria:se84c2903d176"], "status": "REASONED"},
    "client-identity": {"text": "MySQL REQUIRED encrypts, VERIFY_CA checks chain, VERIFY_IDENTITY adds hostname; MariaDB uses --ssl --ssl-verify-server-cert with CA trust.", "components": ["mysql", "maria"], "sources": ["mysql:s2170f2fa1a36", "maria:s368aa92bc449"], "status": "REASONED"},
    "client-cert": {"text": "X509 accounts also need the client certificate and protected key; CA trust alone is insufficient.", "components": ["mysql", "maria"], "sources": ["mysql:s2170f2fa1a36", "maria:s368aa92bc449"], "status": "REASONED"},
    "verify-transport": {"text": "Matched TLS success identifies CURRENT_USER and a cipher; plaintext must succeed without restrictions and fail after enforcement. Error 3159 is specific; 1045 alone is not.", "components": ["mysql", "maria"], "sources": ["mysql:s5735e0088e90", "mysql:s3005ba5afda3", "mysql:sf55a7efb90a1", "maria:s368aa92bc449"], "status": "REASONED", "verify": [1]},
    "verify-server-cert": {"text": "Wrong trusted identity or unrelated CA must fail verification while the correct CA/hostname succeeds against the same endpoint.", "components": ["mysql"], "sources": ["mysql:s2170f2fa1a36"], "status": "REASONED", "verify": [1]},
    "verify-client-cert": {"text": "With option-file inheritance disabled, SSL-only permits certificate-free login; X509 rejects it while the certificate-bearing control succeeds; test subject/issuer separately.", "components": ["mysql", "maria"], "sources": ["mysql:s4009a8e12cba", "mysql:seadf3241ca81", "maria:s368aa92bc449"], "status": "REASONED", "verify": [2]},
    "verify-listeners": {"text": "Inspect all classic/X listeners and nondefault ports; fixed interfaces retain permitted-client success. A stopped service is not proof of restriction.", "components": ["mysql"], "sources": ["mysql:s5735e0088e90", "mysql:sf426889734dd"], "status": "REASONED", "verify": [3]},
    "socket-activation": {"text": "MariaDB systemd socket activation can bypass bind_address selection. Guide advice: configure the socket unit or disable activation and inspect listeners.", "components": ["maria"], "sources": ["maria:s141c472ec645"], "status": "REASONED"},
    "verify-roles": {"text": "MySQL SHOW GRANTS omits mandatory roles and unexpanded role privileges; combine mandatory/explicit roles with USING and test SET ROLE ALL.", "components": ["mysql"], "sources": ["mysql:s952465620b96", "mysql:se2551ca67504"], "status": "REASONED"},
    "verify-maria-roles": {"text": "MariaDB requires recursive role inspection and each role activated separately; PUBLIC applies independently, and USAGE ON `*.*` grants no data privileges.", "components": ["maria"], "sources": ["maria:sf8dd7e9be0a6", "maria:sc0f88b0f035f", "maria:s4790add18739", "maria:s475fb165ca34"], "status": "REASONED"},
    "verify-grants": {"text": "Existing orders read stays allowed while private_probe changes from success under broad grants to privilege denial; test each available role.", "components": ["mysql", "maria"], "sources": ["mysql:sd25a34fe4ed0", "maria:scff3a7165e15"], "status": "REASONED"},
    "verify-cleanup": {"text": "Before/after inventories must remove unintended anonymous, remote-root and test grants while preserving administrative and runtime positive controls.", "components": ["mysql", "maria"], "sources": ["mysql:sdde2cdb741bf", "mysql:sa14ee7281ad5", "maria:sad2488929b7b", "maria:s38f56f9ab3a3"], "status": "REASONED"},
    "verify-local": {"text": "Disable LOCAL separately at client and server, keeping the other side enabled; a readable fixture loads in the exposed state, is refused fixed, and ordinary insertion succeeds.", "components": ["mysql", "maria"], "sources": ["mysql:s09db2b328d11", "mysql:s37e2128d2672", "maria:se84c2903d176"], "status": "REASONED"},
    "verify-server-files": {"text": "MySQL NULL must refuse a previously successful readable-file load; MariaDB must deny an outside-directory fixture while permitting the allowed directory.", "components": ["mysql", "maria"], "sources": ["mysql:s5735e0088e90", "maria:saedca564ea11"], "status": "REASONED"},
    "verify-policy": {"text": "Read global policy and account overrides, then repeat after restart; MariaDB plugins must be active, the reuse plugin version 2.0, and secure_timestamp REPLICATION or deliberate YES.", "components": ["mysql", "maria"], "sources": ["mysql:sf95e18b15977", "mysql:sa14ee7281ad5", "maria:s9e17c3adbc4f", "maria:sf9fb4aa4058e", "maria:sf1dfed44f8b4"], "status": "REASONED"},
    "verify-weak": {"text": "Weak password accepted without validation must be rejected with validation while a fresh compliant password succeeds under the same auth plugin.", "components": ["mysql", "maria"], "sources": ["mysql:sd3caefce406e", "maria:s9e17c3adbc4f", "maria:s1e467414669c"], "status": "REASONED"},
    "verify-reuse": {"text": "After two compliant passwords, reuse of the first must fail only with recorded protection; a third fresh password must succeed.", "components": ["mysql", "maria"], "sources": ["mysql:sf95e18b15977", "maria:sf9fb4aa4058e"], "status": "REASONED"},
    "visibility": {"text": "SHOW DATABASES visibility follows privileges and can broaden through global grants; hiding names is not an access boundary.", "components": ["mysql"], "sources": ["mysql:s72c17cae9130"], "status": "REASONED"},
    "maria-audit": {"text": "MariaDB server_audit records connections, queries and table access. From 11.8.9 source reading, logging defaults off, an empty event set logs every class, and output defaults to file server_audit.log. Install, load and enable syntax is not given. MySQL Enterprise Audit is not covered.", "components": ["maria", "mpackage"], "sources": ["maria:s8e7831afbb27", "mpackage:s99459f1be1cd"], "status": "REASONED"},
    "maria-audit-file": {"text": "From 11.8.9 source reading, an uncreatable server_audit log file turns logging off and sets server_audit_last_error; the log holds query text with only recognized password forms masked, so restrict access to it.", "components": ["mpackage"], "sources": ["mpackage:s99459f1be1cd"], "status": "REASONED"},
    "verify-maria-audit": {"text": "Fixed MariaDB shows server_audit_active ON, zero write failures, empty last error, include and exclude lists empty unless deliberate, and an event set empty or holding CONNECT and QUERY_DCL; a wrong-password login yields FAILED_CONNECT and CREATE/DROP USER yield QUERY records only while logging is on. Not observed.", "components": ["mpackage"], "sources": ["mpackage:s99459f1be1cd"], "status": "REASONED"},
    "local-guards": {"text": "Historical invalid-input and valid-dispatch checks tested guards only, in an earlier form whose guard refusals exited with status 1; the current form was not re-run, and no database behavior was simulated.", "components": ["mysql", "maria"], "sources": ["mysql:s156681123604", "maria:s368aa92bc449"], "status": "DEMONSTRATED", "evidence": "Each guard also accepted one valid dispatch case. These tests exercised guards only; no database behavior was simulated."},
    "local-ini": {"text": "Historical in-memory INI parsing checked structure only; native configuration acceptance and restart behavior remain unobserved.", "components": ["mysql", "maria"], "sources": ["mysql:s58e2db31fec2", "maria:sa80a8ed71629"], "status": "DEMONSTRATED", "evidence": "All five INI fragments parsed with an in-memory INI parser. This checks basic structure, not vendor option acceptance."}
  }
}
````
<!-- version-basis:end -->
