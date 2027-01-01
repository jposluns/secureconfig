# Admin panels: phpMyAdmin, pgAdmin, mongo-express, Grafana, Prometheus

phpMyAdmin, pgAdmin, mongo-express, Adminer, Grafana, Prometheus and RedisInsight are browser tools for managing databases or watching system metrics. This guide helps your AI assistant keep them secure, including no public exposure, access only through private paths or a login proxy with TLS and MFA, and default credentials replaced.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/admin-uis.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against phpMyAdmin (no recorded version), Grafana v13.4.0, Prometheus v3.17.0, pgAdmin 9.20, mongo-express v1.0.2, Adminer v6.3.4, RedisInsight 3.8.0, and Apache htpasswd 2.4, plus 3 more recorded bases; 3 further sources are pinned to a commit and 4 carry no recorded version. Metadata reviewed 2026-12-28; documentation checked September 2026. The guide records 35 claims: 1 demonstrated by a check that ran; 34 reasoned from cited sources and any earlier-form run (not a live demonstration of the shipped form).

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

Database and monitoring panels are the most-scanned targets on the internet, and several ship with known default credentials. One rule dominates everything tool-specific below: **an admin panel is never reachable from the public internet.** Bind it to loopback and reach it through SSH port forwarding, a VPN or tailnet ([tailscale.md](tailscale.md)), or Cloudflare Access ([cloudflare.md](cloudflare.md)); anything public sits behind a TLS proxy with its own authentication ([nginx.md](nginx.md), [caddy.md](caddy.md)) plus MFA ([mfa.md](mfa.md)).

**Did you use the mongo-express block from release 1.1.4 or earlier of this guide?** If `docker run --env-file` or systemd `EnvironmentFile=` loaded it, check now: each comment became part of its value, and with `--env-file` mongo-express answered without a login. Docker Compose as run stripped the comments. See [how to check and repair](#if-you-used-the-earlier-mongo-express-block). If you checked mongo-express with one request without a login, run the three logins below.

## mongo-express

On 28 December 2026, v1.0.2 is the newest release not named a candidate. GitHub's Latest label is on v1.1.0-rc-4, a candidate by name, so do not run it; a v1.0.3-rc pre-release exists too. The official Docker image's `latest` and `1.0.2` tags both give you v1.0.2. The run of 27 December 2026 that tried these login variables, and the run of 28 December that tried the three logins below, record that image's digest as `sha256:1b23d7976f0210dbec74045c209e52fbb26d29b2e873d6c6fa3d3f0ae32c2a64`. That release turns the web login on only when `ME_CONFIG_BASICAUTH` is `true`, and it does not read `ME_CONFIG_BASICAUTH_ENABLED`.

- Docker image: it sets `ME_CONFIG_BASICAUTH=true` itself, so the login is on, but with the widely-scanned `admin`:`pass` until you set both credentials. The vendor's Dockerfile also gives it a fixed session secret, so set your own `ME_CONFIG_SITE_SESSIONSECRET`, and publish it with `-p 127.0.0.1:8081:8081`.
- Install from source: the login is off until you set the flag. Do not start it with both `-u` and `-p`, because v1.0.2 then turns the web login off again.

The README on the project's `master` branch calls `ME_CONFIG_BASICAUTH` deprecated and names `ME_CONFIG_BASICAUTH_ENABLED` instead, so set both. Set your own non-empty credentials, keep it private, and VERIFY the login with the three requests below the settings block. After a change of the settings file, remove the container and create it again; `docker restart` keeps the old values.

Keep each comment on its own line: some readers, such as `docker run --env-file` and systemd `EnvironmentFile=`, take a comment written after a value as part of the value.

```
# the flag v1.0.2 reads
ME_CONFIG_BASICAUTH=true
# the name the master branch README gives, which v1.0.2 does not read
ME_CONFIG_BASICAUTH_ENABLED=true
# otherwise defaults to admin
ME_CONFIG_BASICAUTH_USERNAME=<your-admin>
# otherwise defaults to pass
ME_CONFIG_BASICAUTH_PASSWORD=<long random value>
# the official image ships a fixed session secret, so set your own
ME_CONFIG_SITE_SESSIONSECRET=<another long random value>
```

Try three logins: with none, with `admin:pass`, and with your own name. `admin:pass` is the public default, no secret, so the `admin:pass` line names it; never write your own password into a command. The last line asks for your password, so run it in a terminal yourself. Without a 200 there, the first two answers prove nothing yet. The answers must be 401, 401 and 200, and fewer than three answers is no pass. One request without a login is not enough, since it is rejected while `admin`:`pass` still works:

```bash
curl -q -sS --noproxy '*' -m 10 -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8081/
# guard-conventions: allow C3-USER-ARGV admin:pass is the public default this check tries, not a secret
curl -q -sS --noproxy '*' -m 10 -o /dev/null -w '%{http_code}\n' --user admin:pass http://127.0.0.1:8081/
curl -q -sS --noproxy '*' -m 10 -o /dev/null -w '%{http_code}\n' --user REPLACE_WITH_YOUR_NAME http://127.0.0.1:8081/
```

Any other result than 401, 401 and 200 is a failure, `000` and `404` too: not running, another port, or a base path that was set. On `200` from the `admin:pass` line, stop the container, correct the settings, remove and create it again, and run all three again.

Docker's page for the image marks it deprecated because its maintainers are inactive, and lists no supported tags. Expect no fixes, for mongo-express or for the Node.js 18 and Alpine 3.18 base it is built on. The project itself says to use mongo-express only privately, for development; as this guide's advice, do not run it beside production data.

These control only the web login; MongoDB credentials go in `ME_CONFIG_MONGODB_URL` ([mongodb.md](mongodb.md) hardens the database itself). That value holds the database password, which `docker inspect` shows to anyone who may use Docker.

### If you used the earlier mongo-express block

Affected: a file in the earlier form loaded by `docker run --env-file` or by systemd `EnvironmentFile=`, both of which kept the comment as part of the value. With `--env-file` on a runner, mongo-express then answered a request without any login. Under systemd only the variable was seen, not mongo-express running. Docker Compose as run (`env_file:` and a `.env` file) stripped the comments.

To see whether a container is affected, run this. It prints only the names of the variables whose value begins with `#` or holds a blank and a `#`, never a value. Exit status 1 means affected, 0 means none found, and 2 means it was not checked. A value you meant to look like that is listed too.

```bash
( c=REPLACE_WITH_CONTAINER_NAME
  env=$(docker container inspect -f '{{range .Config.Env}}{{printf "%q\n" .}}{{end}}' "$c") || { echo "NOT CHECKED: docker container inspect failed" >&2; exit 2; }
  printf '%s\n' "$env" | awk '{ i = index($0, "="); v = substr($0, i + 1); if (i && (substr(v, 1, 1) == "#" || index(v, " #") || index(v, "\\t#"))) { print substr($0, 2, i - 2); found = 1 } } END { exit found }' )
```

For a systemd unit, this reads the environment of its running main process in the same way.

```bash
( u=REPLACE_WITH_UNIT_NAME
  pid=$(systemctl show -p MainPID --value "$u") || pid=0
  [ "${pid:-0}" -gt 0 ] || { echo "NOT CHECKED: no running process for $u" >&2; exit 2; }
  env=$(sudo cat "/proc/$pid/environ" | tr '\n\0' ' \n') && [ "${env#*=}" != "$env" ] || { echo "NOT CHECKED: the environment could not be read" >&2; exit 2; }
  printf '%s\n' "$env" | awk '{ i = index($0, "="); v = substr($0, i + 1); if (i && (substr(v, 1, 1) == "#" || index(v, " #") || index(v, "\t#"))) { print substr($0, 1, i - 1); found = 1 } } END { exit found }' )
```

Both checks show the container or process as it is now. A container removed or made again since, or a unit restarted since its file changed, does not show how it ran before, so if you cannot tell that the earlier file was never loaded, treat the setup as affected.

If it is affected:

1. Take it off the network: stop the container or unit.
2. Before anything starts again, keep it closed to others, container or unit: publish or bind it on `127.0.0.1` only, and close every proxy or tunnel route to it. Correct the file, then remove the container and create it again. `docker restart` keeps the old values: on a runner, restarted containers behaved as before. For a unit, correct the file and restart the unit, since systemd reads the file at each start.
3. Run the check again (status 0). Then try three logins: with none, with `admin:pass`, and with your own name. `admin:pass` is the public default, no secret, so the `admin:pass` line names it; never write your own password into a command. The last line asks for your password, so run it in a terminal yourself. Without a 200 there, the first two answers prove nothing yet. The answers must be 401, 401 and 200, and fewer than three answers is no pass:

```bash
curl -q -sS --noproxy '*' -m 10 -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8081/
# guard-conventions: allow C3-USER-ARGV admin:pass is the public default this check tries, not a secret
curl -q -sS --noproxy '*' -m 10 -o /dev/null -w '%{http_code}\n' --user admin:pass http://127.0.0.1:8081/
curl -q -sS --noproxy '*' -m 10 -o /dev/null -w '%{http_code}\n' --user REPLACE_WITH_YOUR_NAME http://127.0.0.1:8081/
```

Any other result than 401, 401 and 200 is a failure, `000` and `404` too: not running, another port, or a base path that was set. On `200` from the `admin:pass` line, stop the container or unit, correct the settings, remove and create the container or restart the unit, and run all three again.

4. If it was reachable by others, treat the database as open for that time. Look for changed data and database users, then change the password in `ME_CONFIG_MONGODB_URL`, the web login password and any secret the database holds. Create the container anew or restart the unit once more, so that it reads the new values.
5. Only then make it reachable again.

## Grafana

- First sign-in uses `admin`/`admin` and prompts for a new password; set a strong one immediately and create individual accounts for everyone else.
- Disable anonymous access if it was enabled, and prefer SSO with MFA enforced at the identity provider.
- Update Grafana to the latest release, 13.4.1 when this was checked in December 2026, and keep it updated. Releases before 13.4.1 can have a flaw rated critical, CVE-2026-142621, that could let a Viewer, or an anonymous visitor where anonymous access is on with the Viewer role, crash the server and possibly run code in it. Leave user signup off, its default.
- Replace the shipped `secret_key` before adding any data source. Grafana v13.4.0's `defaults.ini` ships a fixed `secret_key` value under `[security]`, commented `# used for signing`, so by this guide's reading every install that does not override it shares that value. Grafana's configuration reference says `secret_key` is used for signing some data source settings like secrets and passwords and cannot be changed without requiring an update to data source settings to re-encode them. Its database-encryption page calls the `secret_key` attribute the key encryption key that encrypts Grafana's data encryption keys, so treat it as an encryption key, not only a signing key. Set your own long random value once, before the first data source, either as `secret_key` under `[security]` or as `GF_SECURITY_SECRET_KEY` (the documented `GF_<SECTION NAME>_<KEY>` override form) to keep it out of `grafana.ini`, and do not change it afterwards without that re-encoding. The same `defaults.ini` also ships that identical value as `secret_key` under `[secrets_manager.encryption.secret_key.v1]`, commented `# Used to encrypt data keys`. The pages this guide cites do not document that section or what changing its key does to existing data, so this guide gives no setting for it: know that it is there, and take its handling from Grafana's documentation for your release before you rely on the `[security]` change alone.
- Native HTTPS in `grafana.ini`:

```ini
[server]
protocol  = https
# bind loopback (Grafana's default http_addr is empty as of v13.4.0, which means all interfaces); reach it via a tunnel or proxy
http_addr = 127.0.0.1
cert_file = /etc/grafana/grafana.crt
cert_key  = /etc/grafana/grafana.key
```

Grafana v13.4.0's `defaults.ini` leaves `enabled` under `[nats]` empty, which its comment and the v13.4.0 code say means the NATS message bus is disabled. If you enable the bus, `listen_address` binds `cluster_port` (6222), and the comment says an empty `listen_address`, the value v13.4.0 ships, is `0.0.0.0`. That default bind widened after v13.3.1, whose `defaults.ini` still shipped `enabled = false` and `listen_address = 127.0.0.1`, as v13.2.2's did. This guide did not check v13.3.2 or v13.3.3. If you enabled the bus on a release before v13.4.0 and relied on that loopback default, check the bind address after you upgrade. The v13.4.0 comments say `cluster_port` opens only when the instance can have peers: discovery is on, and the database is MySQL or Postgres or `listen_address` is set. They also say `discovery_enabled` ships on, and that turning it off runs a single standalone node with no clustering and no cluster port. Without cluster TLS, they say, the route credential between instances crosses the network in clear text. As this guide's advice, for a single instance with the bus on, set `discovery_enabled = false`; if you keep discovery on with SQLite, leave `listen_address` empty, because setting it opens `cluster_port`. Only when several Grafana instances share the bus, set `listen_address` to a private address, and use cluster TLS or firewall rules that limit `cluster_port` to your Grafana instances. Leave `client_listen` at its shipped `false`: turned on, it opens `client_port` with no TLS or authentication, on loopback unless you change `client_listen_address`.

## Prometheus

No authentication at all by default, and it listens on `0.0.0.0:9090` by default (as of v3.17.0). Give it a web configuration file and bind it to loopback, starting with `--web.listen-address=127.0.0.1:9090 --web.config.file=web.yml`:

```yaml
basic_auth_users:
  admin: $2b$12$REPLACE_WITH_BCRYPT_HASH    # htpasswd -nB -C 12 admin, hash part (Apache httpd 2.4.69 bare -B defaults to bcrypt cost 5; by this guide's comparison, below OWASP's minimum 10 for legacy bcrypt)
```

The same file carries TLS (`tls_server_config` with `cert_file` and `key_file`; see the Prometheus TLS guide below). Validate with `promtool check web-config web.yml`. With TLS set there and no `--web.external-url`, Prometheus since v3.16.0 builds links back to itself as `https`, the host's own name and the listen port. If you reach it through a proxy or tunnel, set `--web.external-url` to the address you open. Exporters and Alertmanager need the same treatment; see [observability-components.md](observability-components.md).

Leave `--web.enable-admin-api` and `--web.enable-lifecycle` off; both default to `false` as of v3.17.0. The first enables the TSDB admin APIs under `/api/v1/admin/tsdb/`, which create snapshots, delete series and clean tombstones; the second enables `/-/reload` and `/-/quit`, which reload the configuration and shut Prometheus down over HTTP. Prometheus documents sending `SIGHUP` to the process as the other way to trigger a reload, so a configuration reload does not need the lifecycle flag. Update Prometheus to the latest release, v3.17.0 when this was checked in December 2026, and keep it updated: its changelog lists security fixes, one of them for an open redirect in the `/graph` redirect.

## phpMyAdmin and pgAdmin

Neither belongs on a public vhost. Serve them only behind the proxy-level TLS and authentication of your web server guide, restrict by source IP where the proxy supports it, and keep them updated; both are perennial exploit targets. pgAdmin in server mode has its own login; treat its accounts per [authentication.md](authentication.md). Update pgAdmin to the latest release, 9.20 when this was checked in December 2026, and keep it updated: its release notes fix server mode flaws that let a session skip the second factor, and a Kerberos login bypass.

In phpMyAdmin's own configuration file (`config.inc.php` for a plain installation; other layouts are below), as its current documentation describes these settings (titled 5.2.4-dev when checked in November 2026), set an encryption key for cookie authentication, keep arbitrary-server login and passwordless login off, and turn root login off, since `AllowRoot` defaults to `true`:

```php
$cfg['blowfish_secret'] = sodium_hex2bin('REPLACE_WITH_64_HEX_DIGITS');   // hexadecimal form of 32 random bytes: the documentation says the key must be 32 bytes long
$cfg['AllowArbitraryServer'] = false;              // the default; enabling it may allow users access to MySQL servers behind your firewall
$cfg['Servers'][$i]['AllowRoot'] = false;          // in each server's block; the default is true
$cfg['Servers'][$i]['AllowNoPassword'] = false;    // the default; keep it
```

The name `blowfish_secret` is historical: the documentation says the cookie authentication mode uses the Sodium extension to encrypt the cookies with this key. Generate your own key, for example with `openssl rand -hex 32`, which prints the key on your terminal (this guide's advice; the cited pages give no generation command), and never copy either example key printed in phpMyAdmin's documentation, a 64-digit hexadecimal key and a 32-character string: those values are public, so a cookie encrypted with them is not protected. After the initial setup, remove the `setup` directory, and the `test` directory unless you are developing, from the phpMyAdmin installation, as its installation documentation advises.

Put these lines in the configuration file phpMyAdmin loads last. The same installation documentation describes two other layouts. For the official Docker image, `PMA_ARBITRARY` allows entering a database server hostname on the login form (see `AllowArbitraryServer`), so leave it unset. In that image, `/etc/phpmyadmin/config.user.inc.php` is loaded after the configuration generated from environment variables and can override any configuration variable, so that is the file for these lines. `PMA_CONFIG_BASE64` and `PMA_USER_CONFIG_BASE64` replace `config.inc.php` and `config.user.inc.php` with their decoded contents. The page does not say whether a `config.inc.php` replaced through `PMA_CONFIG_BASE64` still loads `config.user.inc.php`, so if you set that variable, or mount your own `config.inc.php` into the container, the Verify check below does not read the file that applies. For the Debian and Ubuntu packages, the configuration file is maintained in `/etc/phpmyadmin` and may differ from the official documentation. If a file you edit includes or requires another file, by this guide's reading a value set in that file can apply instead of yours.

## Adminer

Adminer is database management in a single PHP file, and a filename like `adminer.php` or `adminer-<version>.php` is not an access control; renaming it or hiding the directory does not satisfy the never-public rule, since scanners enumerate those paths. It has no built-in account store of its own: by default the login form takes the database server's own address, username, and password, so an internet-reachable Adminer is a public interface for logging in to your database from the Adminer host. Because Adminer connects to the database server-side, that exposes the database to internet login attempts even when the database itself is not reachable from the internet, and older versions carry their own exploit history. The rule at the top of this guide applies without exception: keep it off a public vhost, reach it privately or behind the proxy's TLS, authentication, and MFA, restrict by source IP where you can, keep it updated (v6.3.4, the latest release checked, fixes two published advisories), and delete the file (and any other copy) from the docroot when you are not using it.

## RedisInsight and similar tools

As this guide's advice, keep them on loopback or a private network and reach them through the tunnels above. When in doubt, apply the generic pattern: loopback bind, TLS proxy, proxy or SSO authentication, MFA.

RedisInsight 3.8.0's default server configuration uses `RI_APP_HOST` with a fallback of `0.0.0.0` and `RI_APP_PORT` with a fallback of `5540`; its default `excludeAuthRoutes` is an empty list. The cited `SingleUserAuthMiddleware.use` creates a default session if absent, assigns default session metadata and calls `next()`; `WindowAuthMiddleware.use` checks a window ID through `WindowAuthService` and throws on rejection. These cited files do not establish the complete inbound authentication policy or which routes use these middleware; they do not establish either the absence of authentication or login and dashboard pages both returning 200. RedisInsight is therefore omitted from the Verify list asserting those two 200 responses.

## Verify

REASONED: the panel sources below support the host-side listener inventory in this paragraph, and Docker's pinned documentation supports explicit publish addresses and Linux firewall rules for publication. Docker documents IPv6-to-IPv4 mapping when no host IP is given, the bridge is IPv4-only and `--userland-proxy=true` (the default). The cited Moby port-mapping source starts the userland proxy conditionally and listens on bound TCP sockets even without a proxy; these cited sources do not establish NAT publication without a host listener. As this guide's assessment, a socket listing alone does not prove reachability. This host-side inventory is prose rather than part of the block below, because it runs on the panel's host and the block runs from outside your network. On the panel's host, run `ss -tlnp` and read every panel listener: each should be loopback (127.0.0.1) or a deliberately chosen private address. Also inspect the actual published addresses and ports (`docker ps` and the port mappings), and from outside your network probe any public backend mapping too: a protected frontend does not prove a separately published backend port is closed. No panel deployment or external test network is available in the authoring environment, so no listing is recorded.

REASONED: host-side configuration checks for the Prometheus admin and lifecycle flags, Grafana's `[security]` `secret_key` and phpMyAdmin's settings, from the pinned Prometheus v3.17.0 and Grafana v13.4.0 sources and phpMyAdmin's current documentation cited below; the commands are general tooling, and no panel deployment is available in the authoring environment, so no run is recorded. Each check names its fixed state and the places it reads. Some of these commands print whole command lines, any secret passed as an argument among them, so keep their output private. Any other result is inconclusive, never a pass: empty output, an error, a process or file that is not found, a count printed after an error, or a setting that may come from a place the check does not read. Prometheus: on its host, `ps -ww -o args= -C prometheus` prints each running Prometheus command line in full; without `-ww`, `ps` can cut a line at the terminal width and drop trailing flags. `--web.enable-admin-api` or `--web.enable-lifecycle` anywhere in a printed line is the exposed state. The fixed state is one or more printed Prometheus command lines, each complete and none containing either flag. If you cannot tell that a line is complete, `tr '\0' ' ' < /proc/REPLACE_WITH_PROMETHEUS_PID/cmdline` prints that process's arguments with no width limit; a line you cannot confirm as complete is inconclusive. Empty output only means no process of that name was found (it may be stopped, renamed or in a container, where your container tooling shows its arguments instead), so it proves nothing. This check reads only the command line, where the pinned `main.go` lines declare both flags. Grafana: `grep -c '^secret_key *= *[^ ]' grafana.ini` counts set `secret_key` lines without printing their values; lines commented out with `;` or `#` do not count. Run it on the `grafana.ini` the running Grafana loads: `tr '\0' ' ' < /proc/REPLACE_WITH_GRAFANA_PID/cmdline` shows any configuration-file argument it was started with, and a count from a file you cannot tie to the running process is inconclusive. As root, `tr '\0' '\n' < /proc/REPLACE_WITH_GRAFANA_PID/environ | grep -c '^GF_SECURITY_SECRET_KEY=.'` counts a non-empty environment override, also without printing it. Both counts at 0 is the exposed state, running on the value shipped in `defaults.ini`. The fixed state is an environment count of 1, or a `grafana.ini` count of 1 or more, once you confirm where you set it that the value is your own and not the one in `defaults.ini`; for `grafana.ini`, also confirm in your editor that a counted line sits under `[security]`, because other sections, such as external image storage, also have a `secret_key`. A `No such file` or permission error from either command is inconclusive; the `/proc` command then still prints 0, and that 0 is not a reading. These counts read only that `grafana.ini` and the process environment; a `secret_key` set in any other file reads as 0 here, the exposed reading, until you check that file the same way. This check does not cover the `[secrets_manager.encryption.secret_key.v1]` key described above. phpMyAdmin: the checks below read one file, called FILE here. For the official Docker image, FILE is `/etc/phpmyadmin/config.user.inc.php`, read inside the container by putting `docker exec REPLACE_WITH_PMA_CONTAINER` before each command; otherwise it is `config.inc.php` in the directory that holds your configuration, which for the Debian and Ubuntu packages is `/etc/phpmyadmin`. `grep -nE '^[[:space:]]*\$cfg.*(AllowArbitraryServer|AllowRoot|AllowNoPassword)' FILE` prints only lines that begin with `$cfg`, after any spaces or tabs, so lines commented out with `//` or `#` do not count; check by eye that no printed line sits inside a `/* ... */` block. The fixed state is all three settings printed, each as `false`, with an `AllowRoot` line for every server block. No `AllowRoot` line, or any of the three printed as `true`, is the exposed state. A missing `AllowArbitraryServer` or `AllowNoPassword` line is inconclusive, not the default, because a layer this grep does not read can set it. Next, `grep -cE '(include|require)' FILE` must print 0. A higher count is inconclusive: `grep -nE` with the same pattern shows those lines, and any of them that is not a comment means settings can come from a file this check does not read, so the whole phpMyAdmin reading stays inconclusive until you run the same greps on each included file and none of them sets these settings or the key to another value. For the Docker image, also run `docker exec REPLACE_WITH_PMA_CONTAINER sh -c 'echo "PMA_ARBITRARY=[${PMA_ARBITRARY-unset}]"'`: only `PMA_ARBITRARY=[unset]` is the fixed state, any other printed value, including an empty one, is the exposed state, and no output or an error is inconclusive. Also run `docker exec REPLACE_WITH_PMA_CONTAINER sh -c 'b=${PMA_CONFIG_BASE64+set}; echo "PMA_CONFIG_BASE64=[${b:-unset}]"'`, which prints whether the variable is set, never its contents. Only `PMA_CONFIG_BASE64=[unset]` is the fixed state. `PMA_CONFIG_BASE64=[set]`, even for an empty value, is inconclusive: the decoded contents then replace `config.inc.php`, this check does not read them, and the cited page does not say whether that file still loads FILE. No output or an error is inconclusive. A `config.inc.php` you mount into the container (see your `docker run` options or Compose file) is the same case and is also inconclusive. So in the Docker image this check reads only FILE, `PMA_ARBITRARY` and whether `PMA_CONFIG_BASE64` is set; it does not read the image's generated or replaced `config.inc.php`. The cited page does not say how the image numbers the server blocks it generates from environment variables, so there an `AllowRoot` line counts only once you confirm it applies to every server the login form offers. Then `grep -cE '^[[:space:]]*\$cfg\[.blowfish_secret.\][[:space:]]*=[[:space:]]*sodium_hex2bin\(.[0-9a-fA-F]{64}.\)' FILE` counts uncommented key lines in the form shown above, without printing the key. The second count, `grep -ciF 'f16ce59f45714194371b48fe362072dc3b019da7861558cd4ad29e4d6fb13851' FILE`, counts lines holding the hexadecimal example key printed in phpMyAdmin's documentation. The third count, `grep -cF 'JOFw435365IScA&Q!cDugr!lSfuAz*OW' FILE`, counts lines holding the 32-character string example key printed on the same page. The fixed state is exactly 1 from the first count and 0 from each of the other two. A second or third count of 1 or more is the exposed state, since both example keys are public. A first count of 0 is never the fixed state: no such line or an unreplaced placeholder is the exposed state, and a key in any other form, such as a plain string, is inconclusive until you set your own key in the form shown above and rerun all three counts. A first count of 2 or more is inconclusive until you check by eye which line applies. No grep can tell whether a key was copied from anywhere else, so generate it as described above. Last, in the phpMyAdmin installation directory, `ls -d config.inc.php setup test` must list `config.inc.php`, which shows you are in the right directory, and report `No such file` for both `setup` and `test`. A listed `setup` or `test` directory is the exposed state, and an unlisted `config.inc.php` makes this part inconclusive, as it is for layouts that keep `config.inc.php` elsewhere. The cited pages do not name the installation directory inside the Docker image, so this check does not cover `setup` and `test` there, and that part reads inconclusive.

REASONED: following block; panel sources below support the anonymous front-page/data-route checks and the authenticated data-route positive control, with the listener inventory and published-backend inspection in the section's first paragraph; that inspection follows the pinned Docker sources and this guide's assessment that a protected frontend or absent socket does not prove backend isolation. No panel deployment or external test network is available in the authoring environment; no live run is recorded. The comments give expected denial, exposure and inconclusive outcomes. The two `curl` checks take one panel's host name and protected path on a guarded `set --` line and refuse example.com, example.net, example.org and their subdomains. The block records each outcome and exits once: 2 if its guard refuses or curl is not installed, 3 if a request fails or the protected route answers 404 or a server error, and otherwise 0. A 401 or 403 is the pass (mongo-express also needs the three logins further down); any other answer is printed for you to judge, because only its body or Location shows a dashboard or a login, so the block reports no finding itself and its last line says so. Run the `ss` listener inventory and the published address and port inspection (`docker ps` and the port mappings) on the panel's host. Run the two `curl` checks, their authenticated positive control and any probe of a published backend port from a second network against each panel's real hostname; a 200 that renders a dashboard, or any content past the login, without credentials is a finding, while a proxy, DNS, or TLS error is inconclusive, not a pass. The block's earlier form, which lowercased the host with `tr` before refusing reserved names, was checked on 2026-10-31 with bash -n and with curl stubs and no network, covering each status, a failed or inconclusive first request followed by a passing second one, and an inherited `readonly`, `declare -i` or `set -e`. Those stub runs covered the refusals of a missing marker, too few or too many values, a host name that is empty or a placeholder or has a scheme, port, trailing dot, `@`, `?`, `%`, `#` or space, an example.com, example.net or example.org host including `App.Example.COM`, and a path that is empty or a placeholder or has a leading slash or space, each with no curl call. ShellCheck 0.11.0 passed on that earlier form in the project's gate suite, and no run of a form before it is recorded. The next form, which matches reserved names in any letter case through bash's `nocasematch` option instead of `tr`, was covered by the gate suite's bash -n and ShellCheck 0.11.0 passes and by stub runs on 2026-10-31 with curl stubs and no network. Those runs refused example.com, example.net, example.org and their subdomains in lower, upper and mixed case, including `App.Example.COM`, each with no curl call, also with `tr` absent from PATH and under an inherited `nocasematch`, `readonly`, `declare -i` or `set -e`, and did not refuse a host name outside those domains. Under dash, which lacks bash's `shopt`, stub runs of that form refused reserved and other host names alike with status 2 and its message that the block needs bash, with no curl call. The current form adds a `command -v curl` guard before the first request, which refuses with status 2 and no request when curl is not installed; no run of the current form is recorded, and that guard was not run.

```bash
# From OUTSIDE your network, with client proxies disabled so a proxy cannot answer for the panel. Read the
# BODY, not just the status: a login page and a dashboard can both be 200. Run the block once per panel.
(                                       # a subshell, so your own script arguments are untouched and one exit status covers the whole block
  set +e                                # errexit off, so a request that fails is recorded below instead of ending the block
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_PANEL_HOST' 'REPLACE_WITH_PROTECTED_PATH'   # the panel's public host name (no scheme, user name, port, path, query, fragment, percent sign or trailing dot), then a route you know returns real data when authorized, without its leading slash: replace inside the quotes, keeping them
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 2 ] || { echo "the set -- line needs exactly 2 values; not probing"; exit 2; }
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
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the protected path, value 2, a path that its own case checks for a leading slash, white space and control characters and that goes only into the probe URL's path, after the literal / that follows the host name, never in a host name
  case "$2" in
    ""|*REPLACE_WITH_*|/*|*[[:space:][:cntrl:]]*) echo "substitute a protected path, without its leading slash, inside the quotes on the set -- line above; not probing"; exit 2 ;;
  esac
  command -v curl >/dev/null || { echo "curl is not installed here; not probing"; exit 2; }
  set -- "$1" "$2" 0                    # the 3rd value is the block's status so far: 3 (inconclusive) outranks 0; the block classifies no finding (see its last line)
  set -- "$1" "$2" "$3" "$(if curl -q -g -sS --noproxy '*' -i -w '\n%{http_code}' "https://$1/"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "$3" "${4##*$'\n'}" "${4%$'\n'*}"        # curl's exit status, then the response with the HTTP code on its last line
  set -- "$1" "$2" "$3" "$4" "${5%$'\n'*}" "${5##*$'\n'}"   # curl's exit status, the response, then the HTTP code
  printf '%s\n' "$5"
  #   PASS: a denial from whatever protects this panel - the panel's own 401/403, the reverse proxy's, or a
  #   Cloudflare Access challenge - or a redirect into that layer's login (which may be an external identity
  #   provider). FINDING: a 200 that renders the dashboard or app content. An arbitrary redirect is inconclusive.
  case "$4:$6" in
    0:401|0:403) ;;
    0:*) echo "unclassified: HTTP $6 from the front page is not a 401 or 403 denial, so read it against the comment above" ;;
    *) echo "curl exit $4: the front-page request failed; inconclusive"; set -- "$1" "$2" 3 ;;
  esac
  # SPA panels (Grafana, a phpMyAdmin/Adminer login shell) return 200 for BOTH the login page and
  # the dashboard, so also request a route you know returns real data when authorized, and require it be denied
  # without credentials:
  set -- "$1" "$2" "$3" "$(if curl -q -g -sS --noproxy '*' -i -w '\n%{http_code}' "https://$1/$2"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "$3" "${4##*$'\n'}" "${4%$'\n'*}"        # curl's exit status, then the response with the HTTP code on its last line
  set -- "$1" "$2" "$3" "$4" "${5%$'\n'*}" "${5##*$'\n'}"   # curl's exit status, the response, then the HTTP code
  printf '%s\n' "$5"
  #   Confirm that route returns data WITH valid auth first (a positive control); a 404 or a server error is
  #   inconclusive, not a pass, and the guard above refuses an unsubstituted placeholder.
  case "$4:$6" in
    0:401|0:403) ;;
    0:404|0:5??) echo "HTTP $6 from the protected route is a 404 or a server error: inconclusive, not a pass"; set -- "$1" "$2" 3 ;;
    0:*) echo "unclassified: HTTP $6 from the protected route is not a 401 or 403 denial, so read it against the comments above" ;;
    *) echo "curl exit $4: the protected-route request failed; inconclusive"; set -- "$1" "$2" 3 ;;
  esac
  echo "block exit $3; a front-page answer other than 401 or 403, and a protected-route answer other than 401, 403, 404 or a server error, are not classified, so judge them yourself: a 200 that renders the dashboard or app content is a finding, and a redirect passes only into your login layer"
  exit "$3"
)
```

DEMONSTRATED: following block; on 28 December 2026, on a throwaway runner, this block ran as printed, with the name filled in, against mongo-express 1.0.2 from the official image, with no terminal, and pasted into bash on a terminal with bracketed paste off and on. With no login settings of its own it answered 401, 200 and 401 all three ways. With its own pair it answered 401, 401 and 200 where the password was typed, and 401, 401 and 401 with no terminal. An earlier run of the same three requests showed that a `docker restart` after an edit of the settings file keeps the old answers, and that removing and creating the container gives the new ones. For mongo-express the block above is not enough, since `admin`:`pass` passes it: on the panel's host, also run these three logins. Never write your own password into a command. The last line asks for your password, so run it in a terminal yourself. Without a 200 there, the first two answers prove nothing yet. The answers must be 401, 401 and 200; anything else is a failure, and fewer than three answers is no pass.

```bash
curl -q -sS --noproxy '*' -m 10 -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8081/
# guard-conventions: allow C3-USER-ARGV admin:pass is the public default this check tries, not a secret
curl -q -sS --noproxy '*' -m 10 -o /dev/null -w '%{http_code}\n' --user admin:pass http://127.0.0.1:8081/
curl -q -sS --noproxy '*' -m 10 -o /dev/null -w '%{http_code}\n' --user REPLACE_WITH_YOUR_NAME http://127.0.0.1:8081/
```

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- mongo-express README on the `master` branch, which names `ME_CONFIG_BASICAUTH_ENABLED` and calls `ME_CONFIG_BASICAUTH` deprecated (checked December 2026): https://github.com/mongo-express/mongo-express
- mongo-express releases, with v1.0.2 the newest not named a candidate, v1.0.3-rc a pre-release and GitHub's Latest label on v1.1.0-rc-4 (checked December 2026): https://github.com/mongo-express/mongo-express/releases
- mongo-express v1.0.2 login variables it reads (checked December 2026): https://github.com/mongo-express/mongo-express/blob/v1.0.2/config.default.js#L28-L30
- mongo-express v1.0.2 reads a flag as on only when its whole value is `true` (checked December 2026): https://github.com/mongo-express/mongo-express/blob/v1.0.2/config.default.js#L99-L101
- mongo-express v1.0.2 login switch and the `admin` and `pass` fallbacks (checked December 2026): https://github.com/mongo-express/mongo-express/blob/v1.0.2/config.default.js#L156-L164
- mongo-express v1.0.2 MongoDB connection string from `ME_CONFIG_MONGODB_URL` (checked December 2026): https://github.com/mongo-express/mongo-express/blob/v1.0.2/config.default.js#L11
- mongo-express v1.0.2 turns the web login off when started with a user name and a password (checked December 2026): https://github.com/mongo-express/mongo-express/blob/v1.0.2/app.js#L106-L132
- mongo-express v1.0.2 README, the default login is not safe (checked December 2026): https://github.com/mongo-express/mongo-express/blob/v1.0.2/README.md#L60
- mongo-express v1.0.2 README, change the default login (checked December 2026): https://github.com/mongo-express/mongo-express/blob/v1.0.2/README.md#L200-L204
- mongo-express v1.0.2 README, private development use only (checked December 2026): https://github.com/mongo-express/mongo-express/blob/v1.0.2/README.md#L234
- mongo-express Docker image at 403467f350d819b404f3d5150be7776217e810b7, which installs release 1.0.2 (checked December 2026): https://github.com/mongo-express/mongo-express-docker/blob/403467f350d819b404f3d5150be7776217e810b7/1.0/18-alpine3.18/Dockerfile#L19-L20
- mongo-express Docker image at 403467f350d819b404f3d5150be7776217e810b7, the variables it sets (checked December 2026): https://github.com/mongo-express/mongo-express-docker/blob/403467f350d819b404f3d5150be7776217e810b7/1.0/18-alpine3.18/Dockerfile#L35-L39
- mongo-express Docker page, deprecated with no supported tags (checked December 2026): https://hub.docker.com/_/mongo-express
- mongo-express Docker tags, where `latest` and `1.0.2` have the same digest (checked December 2026): https://hub.docker.com/_/mongo-express/tags
- mongo-express Docker image at 403467f350d819b404f3d5150be7776217e810b7, its base image (checked December 2026): https://github.com/mongo-express/mongo-express-docker/blob/403467f350d819b404f3d5150be7776217e810b7/1.0/18-alpine3.18/Dockerfile#L9
- mongo-express v1.0.2 listens on 8081 unless `PORT` is set (checked December 2026): https://github.com/mongo-express/mongo-express/blob/v1.0.2/config.default.js#L143
- Grafana configuration and HTTPS: https://grafana.com/docs/grafana/latest/setup-grafana/configure-grafana/ and https://grafana.com/docs/grafana/latest/setup-grafana/set-up-https/
- Prometheus basic auth and TLS guides: https://prometheus.io/docs/guides/basic-auth/ and https://prometheus.io/docs/guides/tls-encryption/
- phpMyAdmin documentation: https://www.phpmyadmin.net/docs/
- pgAdmin documentation, with 9.20 as the newest release listed (checked December 2026): https://www.pgadmin.org/docs/
- pgAdmin 9.20 release notes, with the server mode second-factor fixes and the Kerberos login fix (checked December 2026): https://www.pgadmin.org/docs/pgadmin4/pgadmin-4-9.20/release_notes_9_20.html
- Adminer v6.3.4, database management in a single PHP file (login uses the database server's own credentials; checked December 2026): https://www.adminer.org/
- Adminer v6.3.4 release notes, two advisories fixed (checked December 2026): https://github.com/vrana/adminer/releases/tag/v6.3.4
- Prometheus `--web.listen-address` default `0.0.0.0:9090` (pinned tag v3.17.0, checked December 2026): https://github.com/prometheus/prometheus/blob/v3.17.0/cmd/prometheus/main.go#L457-L458
- Grafana default `http_addr` is empty (pinned tag v13.4.0, checked December 2026): https://github.com/grafana/grafana/blob/v13.4.0/conf/defaults.ini#L49-L50
- Grafana joins `http_addr` with the port into the server address (pinned tag v13.4.0, checked December 2026): https://github.com/grafana/grafana/blob/v13.4.0/pkg/api/http_server.go#L468-L472
- Grafana listens on that address with `net.Listen("tcp", ...)` (pinned tag v13.4.0, checked December 2026): https://github.com/grafana/grafana/blob/v13.4.0/pkg/api/http_server.go#L578
- Go `net.Listen` with an empty host listens on all available unicast and anycast addresses of the local system: https://pkg.go.dev/net#Listen
- Apache 2.4 `htpasswd` bcrypt default cost and `-C` override (checked October 2026): https://httpd.apache.org/docs/2.4/programs/htpasswd.html
- Apache httpd 2.4.69 htpasswd bcrypt default cost (checked October 2026): https://github.com/apache/httpd/blob/2.4.69/support/passwd_common.h#L45
- Apache httpd 2.4.69 htpasswd default cost applied (checked October 2026): https://github.com/apache/httpd/blob/2.4.69/support/passwd_common.c#L292-L295
- Apache httpd 2.4.69 htpasswd `-C` cost option (checked October 2026): https://github.com/apache/httpd/blob/2.4.69/support/passwd_common.c#L373-L383
- Apache httpd 2.4.69 htpasswd usage (checked October 2026): https://github.com/apache/httpd/blob/2.4.69/support/htpasswd.c#L100-L129
- OWASP Password Storage Cheat Sheet at 72865b1e3b5754246a101778dc00b37f9c233373, legacy bcrypt work factor (checked October 2026): https://github.com/OWASP/CheatSheetSeries/blob/72865b1e3b5754246a101778dc00b37f9c233373/cheatsheets/Password_Storage_Cheat_Sheet.md#L13
- Apache httpd 2.4.69 htpasswd zero-initialized cost (checked October 2026): https://github.com/apache/httpd/blob/2.4.69/support/htpasswd.c#L297
- RedisInsight 3.8.0 default listen host and port (checked October 2026): https://github.com/redis/RedisInsight/blob/3.8.0/redisinsight/api/config/default.ts#L99-L100
- RedisInsight 3.8.0 default authentication-route exclusions (checked October 2026): https://github.com/redis/RedisInsight/blob/3.8.0/redisinsight/api/config/default.ts#L133
- RedisInsight 3.8.0 default-session middleware (checked October 2026): https://github.com/redis/RedisInsight/blob/3.8.0/redisinsight/api/src/common/middlewares/single-user-auth.middleware.ts#L20-L49
- RedisInsight 3.8.0 window-authentication middleware (checked October 2026): https://github.com/redis/RedisInsight/blob/3.8.0/redisinsight/api/src/modules/auth/window-auth/middleware/window.auth.middleware.ts#L14-L35
- Docker explicit publish addresses, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/port-publishing.md#L33-L38
- Docker conditional IPv6-to-IPv4 userland-proxy mapping, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/port-publishing.md#L60-L62
- Docker Linux firewall rules for publication, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/packet-filtering-firewalls.md#L11-L15
- Moby port mapping at v28.3.3, conditional proxy startup and TCP listening without a proxy (checked October 2026): https://raw.githubusercontent.com/moby/moby/v28.3.3/libnetwork/drivers/bridge/port_mapping_linux.go
- Prometheus `--web.enable-lifecycle` and `--web.enable-admin-api` both default to `false` (pinned tag v3.17.0, checked December 2026): https://github.com/prometheus/prometheus/blob/v3.17.0/cmd/prometheus/main.go#L495-L499
- Prometheus external URL when the flag is unset, `https` if the web configuration file sets TLS (pinned tag v3.17.0, checked December 2026): https://github.com/prometheus/prometheus/blob/v3.17.0/cmd/prometheus/main.go#L1864-L1882
- Prometheus `--web.external-url`, used for links back to Prometheus (pinned tag v3.17.0, checked December 2026): https://github.com/prometheus/prometheus/blob/v3.17.0/cmd/prometheus/main.go#L484-L486
- Prometheus changelog, the `https` default since v3.16.0 (pinned tag v3.17.0, checked December 2026): https://github.com/prometheus/prometheus/blob/v3.17.0/CHANGELOG.md#L115
- Prometheus changelog, the security fixes of v3.17.0 (pinned tag v3.17.0, checked December 2026): https://github.com/prometheus/prometheus/blob/v3.17.0/CHANGELOG.md#L5-L8
- Prometheus TSDB admin APIs, not enabled unless `--web.enable-admin-api` is set (checked November 2026): https://prometheus.io/docs/prometheus/latest/querying/api/#tsdb-admin-apis
- Prometheus reload and quit endpoints, disabled by default and enabled by `--web.enable-lifecycle`, and `SIGHUP` reload (checked November 2026): https://prometheus.io/docs/prometheus/latest/management_api/
- Grafana shipped `secret_key` under `[security]` (pinned tag v13.4.0, checked December 2026): https://github.com/grafana/grafana/blob/v13.4.0/conf/defaults.ini#L532-L533
- Grafana shipped `secret_key` under `[secrets_manager.encryption.secret_key.v1]`, the same value (pinned tag v13.4.0, checked December 2026): https://github.com/grafana/grafana/blob/v13.4.0/conf/defaults.ini#L2690-L2692
- Grafana `[nats]` `enabled` ships empty, which the comment says means disabled (pinned tag v13.4.0, checked December 2026): https://github.com/grafana/grafana/blob/v13.4.0/conf/defaults.ini#L147-L150
- Grafana NATS `listen_address` binds `cluster_port`, empty means `0.0.0.0`, the port opens only when the instance can have peers, the route credential is clear text without cluster TLS, and `discovery_enabled` ships on and turned off gives no cluster port (pinned tag v13.4.0, checked December 2026): https://github.com/grafana/grafana/blob/v13.4.0/conf/defaults.ini#L160-L183
- Grafana v13.2.2 `[nats]` defaults, which v13.4.0 no longer ships: `enabled = false` and `listen_address = 127.0.0.1`, a loopback default the comment says only clusters on a single host (earlier tag v13.2.2, checked December 2026): https://github.com/grafana/grafana/blob/v13.2.2/conf/defaults.ini#L143-L162
- Grafana v13.3.1 `[nats]` defaults, still off and on loopback, which v13.4.0 no longer ships (earlier tag v13.3.1, checked December 2026): https://github.com/grafana/grafana/blob/v13.3.1/conf/defaults.ini#L149-L159
- Grafana code, an empty `[nats]` `enabled` falls back to this default, off (pinned tag v13.4.0, checked December 2026): https://github.com/grafana/grafana/blob/v13.4.0/pkg/setting/setting_nats.go#L172-L184
- Grafana code that reads `[nats]` `enabled` (pinned tag v13.4.0, checked December 2026): https://github.com/grafana/grafana/blob/v13.4.0/pkg/setting/setting_nats.go#L209
- Grafana code, NATS peers need discovery and a shared database or a set `listen_address` (pinned tag v13.4.0, checked December 2026): https://github.com/grafana/grafana/blob/v13.4.0/pkg/infra/nats/server.go#L92-L93
- Grafana code, an empty NATS `listen_address` becomes `0.0.0.0` on MySQL or Postgres (pinned tag v13.4.0, checked December 2026): https://github.com/grafana/grafana/blob/v13.4.0/pkg/infra/nats/cluster_auth.go#L126-L133
- Grafana `[nats]` `client_listen` ships `false` (pinned tag v13.4.0, checked December 2026): https://github.com/grafana/grafana/blob/v13.4.0/conf/defaults.ini#L207-L214
- Grafana code, the NATS client port has no TLS or authentication and opens only with `client_listen` (pinned tag v13.4.0, checked December 2026): https://github.com/grafana/grafana/blob/v13.4.0/pkg/infra/nats/server.go#L135-L140
- Grafana advisory CVE-2026-88965, signup and pending invitations, with fixed releases (checked December 2026): https://grafana.com/security/security-advisories/cve-2026-88965/
- Grafana advisory CVE-2026-142621, SQL expressions and who can use the flaw (checked December 2026): https://grafana.com/security/security-advisories/cve-2026-142621/
- Grafana 13.4.1 release page (tag v13.4.1), dated 22 December 2026, which names CVE-2026-142621 in its notes and showed GitHub's Latest label on 28 December 2026 (checked December 2026): https://github.com/grafana/grafana/releases/tag/v13.4.1
- Grafana database encryption, `secret_key` as the key encryption key (checked November 2026): https://grafana.com/docs/grafana/latest/setup-grafana/configure-security/configure-database-encryption/
- phpMyAdmin `blowfish_secret`, a 32-byte key for cookie encryption (documentation titled 5.2.4-dev, checked November 2026): https://docs.phpmyadmin.net/en/latest/config.html#cfg_blowfish_secret
- phpMyAdmin `AllowArbitraryServer`, default `false` (documentation titled 5.2.4-dev, checked November 2026): https://docs.phpmyadmin.net/en/latest/config.html#cfg_AllowArbitraryServer
- phpMyAdmin `AllowRoot`, default `true`, and `AllowNoPassword`, default `false` (documentation titled 5.2.4-dev, checked November 2026): https://docs.phpmyadmin.net/en/latest/config.html#cfg_Servers_AllowRoot
- phpMyAdmin securing an installation, removing the setup and test directories; the same page documents the Docker image's `PMA_ARBITRARY`, `PMA_CONFIG_BASE64`, `PMA_USER_CONFIG_BASE64` and `config.user.inc.php`, and the Debian `/etc/phpmyadmin` layout (documentation titled 5.2.4-dev, checked November 2026): https://docs.phpmyadmin.net/en/latest/setup.html#securing-your-phpmyadmin-installation


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- phpmyadmin: phpMyAdmin (unknown)
- grafana-pin: Grafana (v13.4.0)
- prometheus-pin: Prometheus (v3.17.0)
- pgadmin: pgAdmin (9.20)
- mongo: mongo-express (v1.0.2)
- mongo-image: mongo-express Docker image (403467f350d819b404f3d5150be7776217e810b7)
- mongo-docs: mongo-express docs (unknown)
- grafana: Grafana docs (unknown)
- prometheus: Prometheus docs (unknown)
- adminer: Adminer (v6.3.4)
- redisinsight: RedisInsight (3.8.0)
- go: Go net (unknown)
- htpasswd: Apache htpasswd (2.4)
- httpd-source: Apache httpd htpasswd source (2.4.69)
- engine-pinned: Docker Engine networking documentation (4e9a5751518ed8223a8dcde53693badddd72604f)
- moby-pinned: Moby port mapping source (v28.3.3)
- owasp-source: OWASP Password Storage Cheat Sheet (72865b1e3b5754246a101778dc00b37f9c233373)
- grafana-release: Grafana release notes (v13.4.1)

Claims (full source mapping in the JSON block below):

- private (REASONED; grafana, prometheus, phpmyadmin, pgadmin, adminer, redisinsight): Keep panels private; public front doors need proxy TLS, authentication and MFA. RedisInsight 3.8.0 config defaults to 0.0.0.0:5540 via RI_APP_HOST/RI_APP_PORT, with empty excludeAuthRoutes; cited session/window middleware does not establish complete inbound authentication or login/dashboard 200 responses. Keeping RedisInsight and similar tools on loopback or a private network is this guide's advice.
- mongo-enable (REASONED; mongo, mongo-image, mongo-docs): mongo-express v1.0.2 turns the web login on only when ME_CONFIG_BASICAUTH is true and does not read ME_CONFIG_BASICAUTH_ENABLED, the name its master README gives. The Docker image installs v1.0.2 and sets ME_CONFIG_BASICAUTH=true; from source the login is off. Guide advice: set both flags, do not run the v1.1.0 candidates, and verify.
- mongo-cli (REASONED; mongo): From source, mongo-express v1.0.2 turns the web login off when started with both a user name (-u) and a password (-p). Guide advice: do not start it with both.
- mongo-credentials (REASONED; mongo): mongo-express v1.0.2 falls back to admin and pass when the login credentials are unset. Its README calls that default obviously not safe and says not to keep the default basicAuth values. Guide advice: set your own nonempty BASICAUTH_USERNAME and BASICAUTH_PASSWORD.
- mongo-session-secret (REASONED; mongo-image): The official image of mongo-express v1.0.2 sets ME_CONFIG_SITE_SESSIONSECRET to the fixed string secret.
- mongo-database (REASONED; mongo): At mongo-express v1.0.2, web Basic auth is separate from MongoDB credentials in ME_CONFIG_MONGODB_URL.
- mongo-deprecated (REASONED; mongo-docs, mongo-image, mongo): Docker's page marks the mongo-express image deprecated for maintainer inactivity, with no supported tags. It is built on Node.js 18 and Alpine 3.18. The v1.0.2 README says to use it only privately for development. Guide advice: expect no fixes, and do not run it beside production data.
- grafana-admin (REASONED; grafana): First login uses admin/admin and prompts for replacement. Guide advice: use strong credentials and individual accounts.
- grafana-anonymous (REASONED; grafana): Guide advice: disable Grafana anonymous access if enabled.
- grafana-update (REASONED; grafana, grafana-release): Grafana 13.4.1 of 22 December 2026 names CVE-2026-142621, rated critical: a Viewer, or an anonymous visitor with that role, could crash the server and possibly run code. Guide advice: update to the latest release and keep updating. Keep signup off.
- grafana-mfa (REASONED; grafana): Guide advice: prefer SSO with MFA at the identity provider.
- grafana-bind (REASONED; grafana-pin, go): Empty http_addr joins the port and binds all interfaces. Guide advice: set 127.0.0.1.
- grafana-tls (REASONED; grafana): Native HTTPS uses server protocol=https, cert_file and cert_key.
- grafana-secret-key (REASONED; grafana-pin, grafana): Grafana v13.4.0 defaults.ini ships one fixed secret_key value under security and again under secrets_manager.encryption.secret_key.v1. Grafana docs: secret_key signs data source secrets, is the key encryption key, and cannot change without re-encoding; GF_SECURITY_SECRET_KEY is the documented override form. Guide advice: set your own value before adding data sources.
- grafana-nats (REASONED; grafana-pin): Grafana v13.4.0 ships NATS off and listen_address empty, 0.0.0.0 on MySQL or Postgres; v13.3.1 shipped 127.0.0.1. cluster_port 6222 opens only with discovery on (shipped on) and MySQL, Postgres or a set listen_address; its credential is cleartext without cluster TLS. Guide advice: one instance, discovery off; several, a private address and cluster TLS or firewall rules.
- grafana-nats-client (REASONED; grafana-pin): Grafana v13.4.0 ships client_listen false. Turned on, it opens the NATS client port with no TLS or authentication, on 127.0.0.1 unless client_listen_address is set. Guide advice: leave it off.
- prometheus-auth (REASONED; prometheus): Authentication defaults off; web.config.file supplies basic_auth_users with bcrypt hashes.
- prometheus-bcrypt (REASONED; prometheus, htpasswd, httpd-source, owasp-source): Guide advice: use htpasswd -nB -C 12. Apache httpd 2.4.69 bare -B defaults to bcrypt cost 5, by this guide's comparison below OWASP's minimum work factor of 10 for legacy bcrypt.
- prometheus-bind (REASONED; prometheus-pin): Default 0.0.0.0:9090. Guide advice: set --web.listen-address=127.0.0.1:9090.
- prometheus-tls (REASONED; prometheus): web.yml tls_server_config cert_file/key_file enable TLS. Guide advice: validate with promtool check web-config.
- prometheus-external-url (REASONED; prometheus-pin): Prometheus since v3.16.0 builds an unset external URL as https, the host's own name and the listen port when the web configuration file sets TLS. Guide advice: set --web.external-url when you reach it through a proxy or tunnel.
- prometheus-update (REASONED; prometheus-pin): The Prometheus v3.17.0 changelog lists security fixes, one for an open redirect in the /graph redirect. Guide advice: update to the latest release, v3.17.0 when checked.
- prometheus-admin (REASONED; prometheus-pin, prometheus): --web.enable-admin-api and --web.enable-lifecycle default to false at v3.17.0. Prometheus docs: the admin flag enables TSDB admin APIs (snapshot, delete series, clean tombstones); the lifecycle flag enables /-/reload and /-/quit; SIGHUP also triggers a reload. Guide advice: leave both off.
- database-panels (REASONED; phpmyadmin, pgadmin): Guide advice: keep phpMyAdmin/pgAdmin behind proxy TLS/auth, restrict source IPs where supported and keep updated.
- phpmyadmin-config (REASONED; phpmyadmin): phpMyAdmin docs (titled 5.2.4-dev when checked): AllowArbitraryServer defaults false and may allow access to MySQL servers behind the firewall; AllowRoot defaults true; AllowNoPassword defaults false; cookie auth uses a 32-byte blowfish_secret with Sodium; remove the setup directory after initial setup. Guide advice: set these values.
- pgadmin-login (REASONED; pgadmin): pgAdmin server mode has its own accounts/login.
- pgadmin-update (REASONED; pgadmin): pgAdmin 9.20 release notes fix server mode flaws that let a session skip the second factor, and a Kerberos login bypass. Guide advice: update to the latest release, 9.20 when checked.
- adminer-login (REASONED; adminer): Adminer uses database credentials, not a separate account store; server-side connections expose even private databases to login attempts.
- adminer-file (REASONED; adminer): Renaming Adminer is no access control. Adminer's site says to consider IP allowlisting, web-server password protection or security plugins such as OTP, that you can delete Adminer if not needed, and to update whenever Adminer reports a new version. Guide advice: require private access or proxy TLS/auth/MFA, updates and removal of unused copies.
- adminer-update (REASONED; adminer): Adminer v6.3.4 release notes list two fixed advisories. Guide advice: keep Adminer updated.
- verify-listeners (REASONED; grafana-pin, prometheus-pin, engine-pinned, moby-pinned): Inventory sockets and Docker publications; as this guide's assessment, a protected frontend or absent socket does not prove backend isolation or reachability. Docker documents explicit publish addresses and IPv6-to-IPv4 proxying when no host IP is given, the bridge is IPv4-only and --userland-proxy=true (default). The cited sources do not establish NAT publication without a host listener; the cited Moby TCP path listens even without a proxy.
- verify-login (REASONED; mongo, grafana, prometheus, phpmyadmin, pgadmin, adminer): Guide advice: anonymous dashboard data is a finding; require denial or verified login challenge. Guide advice: arbitrary redirects and DNS/TLS/proxy errors are inconclusive.
- verify-data (REASONED; mongo, grafana, prometheus, phpmyadmin, pgadmin, adminer): A 200 login shell proves nothing; require a known data route to succeed authorized and deny anonymous access; 404/server errors are inconclusive.
- verify-mongo-login (DEMONSTRATED; mongo): Three requests, with no login, with admin:pass and with your own name, tell the default pair from your own; the answers must be 401, 401 and 200, and fewer than three is no pass. One request without a login cannot.
- verify-panel-config (REASONED; prometheus-pin, grafana-pin, phpmyadmin): Fixed only when a complete Prometheus command line lacks both flags, Grafana's security secret_key or GF_SECURITY_SECRET_KEY holds your own value, and phpMyAdmin's last-loaded file sets all three settings false and a 64-hex key other than the documented example, with no include and no setup or test directory. Empty output, errors or unread layers are inconclusive.

````json
{
  "schema": 1,
  "checked": "2026-12-28",
  "documentation_checked": "2026-09",
  "body_sha256": "9640c6a66ee96b7ec5af8aa24fff915556dc405fcafce15a3dc17c9998c51d1f",
  "components": {
    "phpmyadmin": {
      "name": "phpMyAdmin",
      "basis": "unknown",
      "sources": {
        "s5f6c8965c539": "https://www.phpmyadmin.net/docs/",
        "s9b1fa5dbac84": "https://docs.phpmyadmin.net/en/latest/config.html#cfg_blowfish_secret",
        "s66533ae1ddac": "https://docs.phpmyadmin.net/en/latest/config.html#cfg_AllowArbitraryServer",
        "s11836033d438": "https://docs.phpmyadmin.net/en/latest/config.html#cfg_Servers_AllowRoot",
        "sdd23d21feb80": "https://docs.phpmyadmin.net/en/latest/setup.html#securing-your-phpmyadmin-installation"
      }
    },
    "grafana-pin": {
      "name": "Grafana",
      "basis": "v13.4.0",
      "sources": {
        "sc92a8d35e017": "https://github.com/grafana/grafana/blob/v13.4.0/conf/defaults.ini#L49-L50",
        "sf51eb33dcde6": "https://github.com/grafana/grafana/blob/v13.4.0/pkg/api/http_server.go#L468-L472",
        "s9c4178823ec7": "https://github.com/grafana/grafana/blob/v13.4.0/pkg/api/http_server.go#L578",
        "s50bfb01e9293": "https://github.com/grafana/grafana/blob/v13.4.0/conf/defaults.ini#L532-L533",
        "s22b3959c8470": "https://github.com/grafana/grafana/blob/v13.4.0/conf/defaults.ini#L2690-L2692",
        "s06257ce22ff8": "https://github.com/grafana/grafana/blob/v13.4.0/conf/defaults.ini#L147-L150",
        "s0be99cab8854": "https://github.com/grafana/grafana/blob/v13.4.0/conf/defaults.ini#L160-L183",
        "s681164ac99c2": "https://github.com/grafana/grafana/blob/v13.2.2/conf/defaults.ini#L143-L162",
        "s4ad98db28158": "https://github.com/grafana/grafana/blob/v13.3.1/conf/defaults.ini#L149-L159",
        "s1bf7bf62d71d": "https://github.com/grafana/grafana/blob/v13.4.0/pkg/setting/setting_nats.go#L172-L184",
        "s20dffe81aa0d": "https://github.com/grafana/grafana/blob/v13.4.0/pkg/setting/setting_nats.go#L209",
        "s551cd31ebeb9": "https://github.com/grafana/grafana/blob/v13.4.0/pkg/infra/nats/server.go#L92-L93",
        "s96c53db2e237": "https://github.com/grafana/grafana/blob/v13.4.0/pkg/infra/nats/cluster_auth.go#L126-L133",
        "s32e4397c6cf9": "https://github.com/grafana/grafana/blob/v13.4.0/pkg/infra/nats/server.go#L135-L140",
        "s5ece64a3d1fc": "https://github.com/grafana/grafana/blob/v13.4.0/conf/defaults.ini#L207-L214"
      }
    },
    "prometheus-pin": {
      "name": "Prometheus",
      "basis": "v3.17.0",
      "sources": {
        "s0eda3fe39eb2": "https://github.com/prometheus/prometheus/blob/v3.17.0/cmd/prometheus/main.go#L457-L458",
        "sd6585e9c91d2": "https://github.com/prometheus/prometheus/blob/v3.17.0/cmd/prometheus/main.go#L495-L499",
        "sedecef979c4e": "https://github.com/prometheus/prometheus/blob/v3.17.0/cmd/prometheus/main.go#L1864-L1882",
        "s912eb3478257": "https://github.com/prometheus/prometheus/blob/v3.17.0/cmd/prometheus/main.go#L484-L486",
        "s9b598f15db9a": "https://github.com/prometheus/prometheus/blob/v3.17.0/CHANGELOG.md#L115",
        "s1597664ee802": "https://github.com/prometheus/prometheus/blob/v3.17.0/CHANGELOG.md#L5-L8"
      }
    },
    "pgadmin": {
      "name": "pgAdmin",
      "basis": "9.20",
      "sources": {
        "s2f7e33714435": "https://www.pgadmin.org/docs/",
        "s129e43e2f6e5": "https://www.pgadmin.org/docs/pgadmin4/pgadmin-4-9.20/release_notes_9_20.html"
      }
    },
    "mongo": {
      "name": "mongo-express",
      "basis": "v1.0.2",
      "sources": {
        "s2b42028cd30b": "https://github.com/mongo-express/mongo-express/blob/v1.0.2/config.default.js#L28-L30",
        "s3fbeea9b2347": "https://github.com/mongo-express/mongo-express/blob/v1.0.2/config.default.js#L99-L101",
        "sbbf0d1dd39d4": "https://github.com/mongo-express/mongo-express/blob/v1.0.2/config.default.js#L156-L164",
        "s2837d11e5597": "https://github.com/mongo-express/mongo-express/blob/v1.0.2/config.default.js#L11",
        "s9c558ed79e44": "https://github.com/mongo-express/mongo-express/blob/v1.0.2/app.js#L106-L132",
        "sc27dcdd1843d": "https://github.com/mongo-express/mongo-express/blob/v1.0.2/README.md#L60",
        "s0d76f3d7e836": "https://github.com/mongo-express/mongo-express/blob/v1.0.2/README.md#L200-L204",
        "s6470058ebce0": "https://github.com/mongo-express/mongo-express/blob/v1.0.2/README.md#L234"
      }
    },
    "mongo-image": {
      "name": "mongo-express Docker image",
      "basis": "403467f350d819b404f3d5150be7776217e810b7",
      "sources": {
        "s15b7604c259e": "https://github.com/mongo-express/mongo-express-docker/blob/403467f350d819b404f3d5150be7776217e810b7/1.0/18-alpine3.18/Dockerfile#L19-L20",
        "s6b3d65002286": "https://github.com/mongo-express/mongo-express-docker/blob/403467f350d819b404f3d5150be7776217e810b7/1.0/18-alpine3.18/Dockerfile#L35-L39",
        "se96c07a199e0": "https://github.com/mongo-express/mongo-express-docker/blob/403467f350d819b404f3d5150be7776217e810b7/1.0/18-alpine3.18/Dockerfile#L9"
      }
    },
    "mongo-docs": {
      "name": "mongo-express docs",
      "basis": "unknown",
      "sources": {
        "s69ec4eee2c85": "https://github.com/mongo-express/mongo-express",
        "sffd50e75a0a1": "https://github.com/mongo-express/mongo-express/releases",
        "sd3d1dacef82d": "https://hub.docker.com/_/mongo-express",
        "sa67b310818ed": "https://hub.docker.com/_/mongo-express/tags"
      }
    },
    "grafana": {
      "name": "Grafana docs",
      "basis": "unknown",
      "sources": {
        "s99b8b35588c2": "https://grafana.com/security/security-advisories/cve-2026-142621/",
        "s7aa447405cc5": "https://grafana.com/docs/grafana/latest/setup-grafana/configure-grafana/",
        "sc241e0772095": "https://grafana.com/docs/grafana/latest/setup-grafana/set-up-https/",
        "s7ba916b84371": "https://grafana.com/docs/grafana/latest/setup-grafana/configure-security/configure-database-encryption/",
        "s38deb5d2b3dd": "https://grafana.com/security/security-advisories/cve-2026-88965/"
      }
    },
    "prometheus": {
      "name": "Prometheus docs",
      "basis": "unknown",
      "sources": {
        "scce074c47e9c": "https://prometheus.io/docs/guides/basic-auth/",
        "sc48b506cc29a": "https://prometheus.io/docs/guides/tls-encryption/",
        "s2fc9ee617804": "https://prometheus.io/docs/prometheus/latest/querying/api/#tsdb-admin-apis",
        "s2615a67d25b6": "https://prometheus.io/docs/prometheus/latest/management_api/"
      }
    },
    "adminer": {
      "name": "Adminer",
      "basis": "v6.3.4",
      "sources": {
        "sb5eda9397b18": "https://www.adminer.org/",
        "sddc61a7f1926": "https://github.com/vrana/adminer/releases/tag/v6.3.4"
      }
    },
    "redisinsight": {
      "name": "RedisInsight",
      "basis": "3.8.0",
      "sources": {
        "s6b8fb1c9bbbc": "https://github.com/redis/RedisInsight/blob/3.8.0/redisinsight/api/config/default.ts#L99-L100",
        "s7ba57be16bb3": "https://github.com/redis/RedisInsight/blob/3.8.0/redisinsight/api/config/default.ts#L133",
        "sddf9b5ee80b9": "https://github.com/redis/RedisInsight/blob/3.8.0/redisinsight/api/src/common/middlewares/single-user-auth.middleware.ts#L20-L49",
        "s5e6e219b4b65": "https://github.com/redis/RedisInsight/blob/3.8.0/redisinsight/api/src/modules/auth/window-auth/middleware/window.auth.middleware.ts#L14-L35"
      }
    },
    "go": {
      "name": "Go net",
      "basis": "unknown",
      "sources": {
        "s37204ff1b27c": "https://pkg.go.dev/net#Listen"
      }
    },
    "htpasswd": {
      "name": "Apache htpasswd",
      "basis": "2.4",
      "sources": {
        "scde9004bb967": "https://httpd.apache.org/docs/2.4/programs/htpasswd.html"
      }
    },
    "httpd-source": {
      "name": "Apache httpd htpasswd source",
      "basis": "2.4.69",
      "sources": {
        "sfed14ba2991a": "https://github.com/apache/httpd/blob/2.4.69/support/htpasswd.c#L297",
        "sf711558bdf3c": "https://github.com/apache/httpd/blob/2.4.69/support/passwd_common.h#L45",
        "s4aa0f7f341fb": "https://github.com/apache/httpd/blob/2.4.69/support/passwd_common.c#L292-L295",
        "s4ec6b9b216dc": "https://github.com/apache/httpd/blob/2.4.69/support/passwd_common.c#L373-L383",
        "s6952d96564d9": "https://github.com/apache/httpd/blob/2.4.69/support/htpasswd.c#L100-L129"
      }
    },
    "engine-pinned": {
      "name": "Docker Engine networking documentation",
      "basis": "4e9a5751518ed8223a8dcde53693badddd72604f",
      "sources": {
        "sb3dacfbaf7e1": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/port-publishing.md#L33-L38",
        "s1c82ff316a7e": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/port-publishing.md#L60-L62",
        "sc244607b20e4": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/packet-filtering-firewalls.md#L11-L15"
      }
    },
    "moby-pinned": {
      "name": "Moby port mapping source",
      "basis": "v28.3.3",
      "sources": {
        "seaf4197aafaa": "https://raw.githubusercontent.com/moby/moby/v28.3.3/libnetwork/drivers/bridge/port_mapping_linux.go"
      }
    },
    "owasp-source": {
      "name": "OWASP Password Storage Cheat Sheet",
      "basis": "72865b1e3b5754246a101778dc00b37f9c233373",
      "sources": {
        "s4531e65b6502": "https://github.com/OWASP/CheatSheetSeries/blob/72865b1e3b5754246a101778dc00b37f9c233373/cheatsheets/Password_Storage_Cheat_Sheet.md#L13"
      }
    },
    "grafana-release": {
      "name": "Grafana release notes",
      "basis": "v13.4.1",
      "sources": {
        "s96d3cadb9146": "https://github.com/grafana/grafana/releases/tag/v13.4.1"
      }
    }
  },
  "claims": {
    "private": {"text": "Keep panels private; public front doors need proxy TLS, authentication and MFA. RedisInsight 3.8.0 config defaults to 0.0.0.0:5540 via RI_APP_HOST/RI_APP_PORT, with empty excludeAuthRoutes; cited session/window middleware does not establish complete inbound authentication or login/dashboard 200 responses. Keeping RedisInsight and similar tools on loopback or a private network is this guide's advice.", "components": ["grafana", "prometheus", "phpmyadmin", "pgadmin", "adminer", "redisinsight"], "sources": ["grafana:s7aa447405cc5", "prometheus:scce074c47e9c", "phpmyadmin:s5f6c8965c539", "pgadmin:s2f7e33714435", "adminer:sb5eda9397b18", "redisinsight:s6b8fb1c9bbbc", "redisinsight:s7ba57be16bb3", "redisinsight:sddf9b5ee80b9", "redisinsight:s5e6e219b4b65"], "status": "REASONED"},
    "mongo-enable": {"text": "mongo-express v1.0.2 turns the web login on only when ME_CONFIG_BASICAUTH is true and does not read ME_CONFIG_BASICAUTH_ENABLED, the name its master README gives. The Docker image installs v1.0.2 and sets ME_CONFIG_BASICAUTH=true; from source the login is off. Guide advice: set both flags, do not run the v1.1.0 candidates, and verify.", "components": ["mongo", "mongo-image", "mongo-docs"], "sources": ["mongo:s2b42028cd30b", "mongo:s3fbeea9b2347", "mongo:sbbf0d1dd39d4", "mongo-image:s15b7604c259e", "mongo-image:s6b3d65002286", "mongo-docs:s69ec4eee2c85", "mongo-docs:sffd50e75a0a1", "mongo-docs:sa67b310818ed"], "status": "REASONED"},
    "mongo-cli": {"text": "From source, mongo-express v1.0.2 turns the web login off when started with both a user name (-u) and a password (-p). Guide advice: do not start it with both.", "components": ["mongo"], "sources": ["mongo:s9c558ed79e44"], "status": "REASONED"},
    "mongo-credentials": {"text": "mongo-express v1.0.2 falls back to admin and pass when the login credentials are unset. Its README calls that default obviously not safe and says not to keep the default basicAuth values. Guide advice: set your own nonempty BASICAUTH_USERNAME and BASICAUTH_PASSWORD.", "components": ["mongo"], "sources": ["mongo:sbbf0d1dd39d4", "mongo:sc27dcdd1843d", "mongo:s0d76f3d7e836"], "status": "REASONED"},
    "mongo-session-secret": {"text": "The official image of mongo-express v1.0.2 sets ME_CONFIG_SITE_SESSIONSECRET to the fixed string secret.", "components": ["mongo-image"], "sources": ["mongo-image:s15b7604c259e", "mongo-image:s6b3d65002286"], "status": "REASONED"},
    "mongo-database": {"text": "At mongo-express v1.0.2, web Basic auth is separate from MongoDB credentials in ME_CONFIG_MONGODB_URL.", "components": ["mongo"], "sources": ["mongo:sbbf0d1dd39d4", "mongo:s2837d11e5597"], "status": "REASONED"},
    "mongo-deprecated": {"text": "Docker's page marks the mongo-express image deprecated for maintainer inactivity, with no supported tags. It is built on Node.js 18 and Alpine 3.18. The v1.0.2 README says to use it only privately for development. Guide advice: expect no fixes, and do not run it beside production data.", "components": ["mongo-docs", "mongo-image", "mongo"], "sources": ["mongo-docs:sd3d1dacef82d", "mongo-image:se96c07a199e0", "mongo:s6470058ebce0"], "status": "REASONED"},
    "grafana-admin": {"text": "First login uses admin/admin and prompts for replacement. Guide advice: use strong credentials and individual accounts.", "components": ["grafana"], "sources": ["grafana:s7aa447405cc5"], "status": "REASONED"},
    "grafana-anonymous": {"text": "Guide advice: disable Grafana anonymous access if enabled.", "components": ["grafana"], "sources": ["grafana:s7aa447405cc5"], "status": "REASONED"},
    "grafana-update": {"text": "Grafana 13.4.1 of 22 December 2026 names CVE-2026-142621, rated critical: a Viewer, or an anonymous visitor with that role, could crash the server and possibly run code. Guide advice: update to the latest release and keep updating. Keep signup off.", "components": ["grafana", "grafana-release"], "sources": ["grafana:s99b8b35588c2", "grafana-release:s96d3cadb9146", "grafana:s38deb5d2b3dd"], "status": "REASONED"},
    "grafana-mfa": {"text": "Guide advice: prefer SSO with MFA at the identity provider.", "components": ["grafana"], "sources": ["grafana:s7aa447405cc5"], "status": "REASONED"},
    "grafana-bind": {"text": "Empty http_addr joins the port and binds all interfaces. Guide advice: set 127.0.0.1.", "components": ["grafana-pin", "go"], "sources": ["grafana-pin:sc92a8d35e017", "grafana-pin:sf51eb33dcde6", "grafana-pin:s9c4178823ec7", "go:s37204ff1b27c"], "status": "REASONED"},
    "grafana-tls": {"text": "Native HTTPS uses server protocol=https, cert_file and cert_key.", "components": ["grafana"], "sources": ["grafana:s7aa447405cc5", "grafana:sc241e0772095"], "status": "REASONED"},
    "grafana-secret-key": {"text": "Grafana v13.4.0 defaults.ini ships one fixed secret_key value under security and again under secrets_manager.encryption.secret_key.v1. Grafana docs: secret_key signs data source secrets, is the key encryption key, and cannot change without re-encoding; GF_SECURITY_SECRET_KEY is the documented override form. Guide advice: set your own value before adding data sources.", "components": ["grafana-pin", "grafana"], "sources": ["grafana-pin:s50bfb01e9293", "grafana-pin:s22b3959c8470", "grafana:s7aa447405cc5", "grafana:s7ba916b84371"], "status": "REASONED"},
    "grafana-nats": {"text": "Grafana v13.4.0 ships NATS off and listen_address empty, 0.0.0.0 on MySQL or Postgres; v13.3.1 shipped 127.0.0.1. cluster_port 6222 opens only with discovery on (shipped on) and MySQL, Postgres or a set listen_address; its credential is cleartext without cluster TLS. Guide advice: one instance, discovery off; several, a private address and cluster TLS or firewall rules.", "components": ["grafana-pin"], "sources": ["grafana-pin:s06257ce22ff8", "grafana-pin:s0be99cab8854", "grafana-pin:s681164ac99c2", "grafana-pin:s4ad98db28158", "grafana-pin:s1bf7bf62d71d", "grafana-pin:s20dffe81aa0d", "grafana-pin:s551cd31ebeb9", "grafana-pin:s96c53db2e237"], "status": "REASONED"},
    "grafana-nats-client": {"text": "Grafana v13.4.0 ships client_listen false. Turned on, it opens the NATS client port with no TLS or authentication, on 127.0.0.1 unless client_listen_address is set. Guide advice: leave it off.", "components": ["grafana-pin"], "sources": ["grafana-pin:s5ece64a3d1fc", "grafana-pin:s32e4397c6cf9"], "status": "REASONED"},
    "prometheus-auth": {"text": "Authentication defaults off; web.config.file supplies basic_auth_users with bcrypt hashes.", "components": ["prometheus"], "sources": ["prometheus:scce074c47e9c"], "status": "REASONED"},
    "prometheus-bcrypt": {"text": "Guide advice: use htpasswd -nB -C 12. Apache httpd 2.4.69 bare -B defaults to bcrypt cost 5, by this guide's comparison below OWASP's minimum work factor of 10 for legacy bcrypt.", "components": ["prometheus", "htpasswd", "httpd-source", "owasp-source"], "sources": ["prometheus:scce074c47e9c", "htpasswd:scde9004bb967", "httpd-source:sfed14ba2991a", "httpd-source:sf711558bdf3c", "httpd-source:s4aa0f7f341fb", "httpd-source:s4ec6b9b216dc", "httpd-source:s6952d96564d9", "owasp-source:s4531e65b6502"], "status": "REASONED"},
    "prometheus-bind": {"text": "Default 0.0.0.0:9090. Guide advice: set --web.listen-address=127.0.0.1:9090.", "components": ["prometheus-pin"], "sources": ["prometheus-pin:s0eda3fe39eb2"], "status": "REASONED"},
    "prometheus-tls": {"text": "web.yml tls_server_config cert_file/key_file enable TLS. Guide advice: validate with promtool check web-config.", "components": ["prometheus"], "sources": ["prometheus:sc48b506cc29a"], "status": "REASONED"},
    "prometheus-external-url": {"text": "Prometheus since v3.16.0 builds an unset external URL as https, the host's own name and the listen port when the web configuration file sets TLS. Guide advice: set --web.external-url when you reach it through a proxy or tunnel.", "components": ["prometheus-pin"], "sources": ["prometheus-pin:sedecef979c4e", "prometheus-pin:s912eb3478257", "prometheus-pin:s9b598f15db9a"], "status": "REASONED"},
    "prometheus-update": {"text": "The Prometheus v3.17.0 changelog lists security fixes, one for an open redirect in the /graph redirect. Guide advice: update to the latest release, v3.17.0 when checked.", "components": ["prometheus-pin"], "sources": ["prometheus-pin:s1597664ee802"], "status": "REASONED"},
    "prometheus-admin": {"text": "--web.enable-admin-api and --web.enable-lifecycle default to false at v3.17.0. Prometheus docs: the admin flag enables TSDB admin APIs (snapshot, delete series, clean tombstones); the lifecycle flag enables /-/reload and /-/quit; SIGHUP also triggers a reload. Guide advice: leave both off.", "components": ["prometheus-pin", "prometheus"], "sources": ["prometheus-pin:sd6585e9c91d2", "prometheus:s2fc9ee617804", "prometheus:s2615a67d25b6"], "status": "REASONED"},
    "database-panels": {"text": "Guide advice: keep phpMyAdmin/pgAdmin behind proxy TLS/auth, restrict source IPs where supported and keep updated.", "components": ["phpmyadmin", "pgadmin"], "sources": ["phpmyadmin:s5f6c8965c539", "pgadmin:s2f7e33714435"], "status": "REASONED"},
    "phpmyadmin-config": {"text": "phpMyAdmin docs (titled 5.2.4-dev when checked): AllowArbitraryServer defaults false and may allow access to MySQL servers behind the firewall; AllowRoot defaults true; AllowNoPassword defaults false; cookie auth uses a 32-byte blowfish_secret with Sodium; remove the setup directory after initial setup. Guide advice: set these values.", "components": ["phpmyadmin"], "sources": ["phpmyadmin:s9b1fa5dbac84", "phpmyadmin:s66533ae1ddac", "phpmyadmin:s11836033d438", "phpmyadmin:sdd23d21feb80"], "status": "REASONED"},
    "pgadmin-login": {"text": "pgAdmin server mode has its own accounts/login.", "components": ["pgadmin"], "sources": ["pgadmin:s2f7e33714435", "pgadmin:s129e43e2f6e5"], "status": "REASONED"},
    "pgadmin-update": {"text": "pgAdmin 9.20 release notes fix server mode flaws that let a session skip the second factor, and a Kerberos login bypass. Guide advice: update to the latest release, 9.20 when checked.", "components": ["pgadmin"], "sources": ["pgadmin:s129e43e2f6e5"], "status": "REASONED"},
    "adminer-login": {"text": "Adminer uses database credentials, not a separate account store; server-side connections expose even private databases to login attempts.", "components": ["adminer"], "sources": ["adminer:sb5eda9397b18"], "status": "REASONED"},
    "adminer-file": {"text": "Renaming Adminer is no access control. Adminer's site says to consider IP allowlisting, web-server password protection or security plugins such as OTP, that you can delete Adminer if not needed, and to update whenever Adminer reports a new version. Guide advice: require private access or proxy TLS/auth/MFA, updates and removal of unused copies.", "components": ["adminer"], "sources": ["adminer:sb5eda9397b18"], "status": "REASONED"},
    "adminer-update": {"text": "Adminer v6.3.4 release notes list two fixed advisories. Guide advice: keep Adminer updated.", "components": ["adminer"], "sources": ["adminer:sddc61a7f1926"], "status": "REASONED"},
    "verify-listeners": {"text": "Inventory sockets and Docker publications; as this guide's assessment, a protected frontend or absent socket does not prove backend isolation or reachability. Docker documents explicit publish addresses and IPv6-to-IPv4 proxying when no host IP is given, the bridge is IPv4-only and --userland-proxy=true (default). The cited sources do not establish NAT publication without a host listener; the cited Moby TCP path listens even without a proxy.", "components": ["grafana-pin", "prometheus-pin", "engine-pinned", "moby-pinned"], "sources": ["grafana-pin:sc92a8d35e017", "prometheus-pin:s0eda3fe39eb2", "engine-pinned:sb3dacfbaf7e1", "engine-pinned:s1c82ff316a7e", "engine-pinned:sc244607b20e4", "moby-pinned:seaf4197aafaa"], "status": "REASONED"},
    "verify-login": {"text": "Guide advice: anonymous dashboard data is a finding; require denial or verified login challenge. Guide advice: arbitrary redirects and DNS/TLS/proxy errors are inconclusive.", "components": ["mongo", "grafana", "prometheus", "phpmyadmin", "pgadmin", "adminer"], "sources": ["mongo:sbbf0d1dd39d4", "grafana:s7aa447405cc5", "prometheus:scce074c47e9c", "phpmyadmin:s5f6c8965c539", "pgadmin:s2f7e33714435", "adminer:sb5eda9397b18"], "status": "REASONED", "verify": [1]},
    "verify-data": {"text": "A 200 login shell proves nothing; require a known data route to succeed authorized and deny anonymous access; 404/server errors are inconclusive.", "components": ["mongo", "grafana", "prometheus", "phpmyadmin", "pgadmin", "adminer"], "sources": ["mongo:sbbf0d1dd39d4", "grafana:s7aa447405cc5", "prometheus:scce074c47e9c", "phpmyadmin:s5f6c8965c539", "pgadmin:s2f7e33714435", "adminer:sb5eda9397b18"], "status": "REASONED", "verify": [1]},
    "verify-mongo-login": {"text": "Three requests, with no login, with admin:pass and with your own name, tell the default pair from your own; the answers must be 401, 401 and 200, and fewer than three is no pass. One request without a login cannot.", "components": ["mongo"], "sources": ["mongo:sbbf0d1dd39d4", "mongo:sc27dcdd1843d", "mongo:s0d76f3d7e836"], "status": "DEMONSTRATED", "evidence": "With no login settings of its own it answered 401, 200 and 401 all three ways", "verify": [2]},
    "verify-panel-config": {"text": "Fixed only when a complete Prometheus command line lacks both flags, Grafana's security secret_key or GF_SECURITY_SECRET_KEY holds your own value, and phpMyAdmin's last-loaded file sets all three settings false and a 64-hex key other than the documented example, with no include and no setup or test directory. Empty output, errors or unread layers are inconclusive.", "components": ["prometheus-pin", "grafana-pin", "phpmyadmin"], "sources": ["prometheus-pin:sd6585e9c91d2", "grafana-pin:s50bfb01e9293", "phpmyadmin:s9b1fa5dbac84", "phpmyadmin:s11836033d438", "phpmyadmin:sdd23d21feb80"], "status": "REASONED"}
  }
}
````
<!-- version-basis:end -->
