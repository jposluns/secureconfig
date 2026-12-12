# Nextcloud: closing the installer, trusted domains, TLS behind a proxy, brute-force protection, two-factor, app passwords and link shares

Nextcloud Server is a self-hosted file sync and collaboration platform that also holds calendars, contacts and shared links, and it is usually reachable from the internet. This guide helps your AI assistant check that a deployment is configured securely: close the web installer before the server is reachable, pin the host names it answers to, terminate TLS and declare the reverse proxy, keep the data directory and `config.php` out of reach, keep brute-force protection on, enforce two-factor and app passwords, and enforce link-share passwords and expiry.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/nextcloud.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against Nextcloud Server v35.0.3; 1 further source is pinned to a commit. Metadata reviewed 2026-12-02; documentation checked December 2026. The guide records 31 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach Maintainer Prime as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

An exposed Nextcloud that has not been installed yet is an admin takeover waiting for its first visitor. The web installer takes an admin login and password from the request and creates that account, and unless its input supplies `trusted_domains`, it seeds that list with the request's host name, normally its `Host` header. Version 35 narrows that window: the web installer runs only while a `CAN_INSTALL` file exists in the config directory, and otherwise shows an "installation forbidden" page. Once installed, the fight moves to the host-name check, TLS and the proxy headers, the brute-force throttle (which only works if Nextcloud sees the real client address), two-factor enforcement, client tokens, and public link shares. This guide pins Nextcloud Server v35.0.3 and the documentation at the matching `stable35` commit, and covers a tarball install behind Apache or nginx. It does not cover the official Docker image or the All-in-One distribution. [Web installer gate](https://github.com/nextcloud/server/blob/v35.0.3/core/Controller/SetupController.php#L35-L68) (`canInstallFileExists`, lines 48-51), [installer config and admin creation](https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Setup.php#L360-L392) (`getInsecureServerHost` as the default trusted domain, lines 363-368), [admin account and install flag](https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Setup.php#L430-L488).

## 1. Close the installer window before the server is reachable

The web installer's `run()` first checks for `config/CAN_INSTALL`; without it the request gets the installation-forbidden page (`displaySetupForbidden()`, line 49) and nothing is installed. With it, a POST carrying `install=true` calls `Setup::install()`, which writes `passwordsalt`, `secret`, `trusted_domains`, `datadirectory` and `dbtype` into `config.php`. It then creates the admin account with `createUser($username, $password)` from the submitted `adminlogin` and `adminpass`, and adds that account to the `admin` group. At the end it sets `installed` to true and deletes `CAN_INSTALL` when the release channel is not `git`. [Web installer gate](https://github.com/nextcloud/server/blob/v35.0.3/core/Controller/SetupController.php#L35-L68) (lines 48-55), [CAN_INSTALL checks](https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Setup.php#L693-L699), [installer config write](https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Setup.php#L360-L392) (lines 379-392), [admin account and install flag](https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Setup.php#L430-L488) (`createUser`, line 437; `admin` group, lines 459-462; `installed`, line 485; `CAN_INSTALL` removal, lines 486-488).

An `autoconfig.php` file in the config directory is merged into the installer's input, and when it supplies `dbtype`, `directory` and `adminlogin` the installer runs without a form. Treat that file as a credential and make sure it is deleted, which `finishSetup()` does after a successful run. [Autoconfig handling](https://github.com/nextcloud/server/blob/v35.0.3/core/Controller/SetupController.php#L116-L152).

The safest path is to install from the command line, as the web server user, before the web server is reachable from the network. `occ maintenance:install` takes `--admin-user`, `--data-dir` and the database options, and prompts with hidden input for any password you do not pass, so leave `--admin-pass` and `--database-pass` off the command line:

```bash
sudo -E -u www-data php /var/www/nextcloud/occ maintenance:install \
  --database mysql --database-name nextcloud --database-user nextcloud \
  --admin-user REPLACE_WITH_ADMIN_NAME --data-dir /srv/nextcloud-data
```

Replace `www-data` and the paths with your own. If you use the web installer instead, reach it only over loopback or an SSH tunnel, finish it, and confirm `CAN_INSTALL` is gone before opening the port. [Install command options](https://github.com/nextcloud/server/blob/v35.0.3/core/Command/Maintenance/Install.php#L53-L74), [hidden password prompts](https://github.com/nextcloud/server/blob/v35.0.3/core/Command/Maintenance/Install.php#L156-L173), [command-line installation](https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/installation/command_line_installation.rst#L34-L50).

## 2. Set `trusted_domains` deliberately, and keep `overwritehost` empty unless you need it

`trusted_domains` lists the host names users may log in through, and the sample configuration says it "prevents host header poisoning". Entries may be exact names, names with a port (which then disallows every other port), `*` wildcards, or IP addresses. The installer seeds the list with the host name of the request that ran it, so check the list after any web install. [trusted_domains](https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L70-L93), [installer config and admin creation](https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Setup.php#L360-L392).

In `config.php`:

```php
'trusted_domains' => [
  'cloud.example.com',
],
'overwrite.cli.url' => 'https://cloud.example.com',
```

The matcher turns each `*` into `[-\.a-zA-Z0-9]*` and compares case-insensitively, so `*.example.com` admits every subdomain and a bare `*` admits any host; avoid both. It always trusts `localhost`, `127.0.0.1` and `[::1]`. A request whose host is not trusted gets the "Access through untrusted domain" page, which tells the administrator to edit `trusted_domains`. [Trusted-domain matching](https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Security/TrustedDomainHelper.php#L58-L93) (localhost, lines 72-75; wildcards, lines 80-91), [untrusted-domain page](https://github.com/nextcloud/server/blob/v35.0.3/core/templates/untrustedDomain.php#L10-L15), [trusted domains in the installation guide](https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/installation/installation_wizard.rst#L157-L192).

`overwritehost` switches that check off. When it is non-empty, `isTrustedDomain()` returns true for every host before it reads `trusted_domains`. Leave it empty unless your proxy needs it, and if you set it, make the proxy refuse any `Host` it does not serve. [Trusted-domain matching](https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Security/TrustedDomainHelper.php#L58-L93) (lines 59-62), [overwrite settings](https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L724-L777).

The code that renders the untrusted-domain page, and the HTTP status it sends, live in `lib/OC.php`, which this guide did not read; `lib/base.php` at v35.0.3 only loads it. The Verify step therefore keys on the page text, not on a status code. [lib/base.php loader](https://github.com/nextcloud/server/blob/v35.0.3/lib/base.php#L9-L12).

## 3. Terminate TLS, redirect HTTP, send HSTS, and declare the proxy

Nextcloud does not terminate TLS itself; the web server or reverse proxy in front does. The hardening guide says to require HTTPS on production servers and never allow unencrypted HTTP, to redirect all HTTP traffic to HTTPS, and to send `Strict-Transport-Security`, for example `max-age=15552000; includeSubDomains`. The admin overview's security-header check warns when HSTS is missing or below 15552000 seconds. [HTTPS, redirect and HSTS](https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/installation/harden_server.rst#L255-L313), [HSTS setup check](https://github.com/nextcloud/server/blob/v35.0.3/apps/settings/lib/SetupChecks/SecurityHeaders.php#L99-L110).

Behind a TLS-terminating proxy, Nextcloud needs to know three things:

```php
'trusted_proxies' => ['10.0.0.5'],
'forwarded_for_headers' => ['HTTP_X_FORWARDED_FOR'],
'overwriteprotocol' => 'https',
```

- `trusted_proxies` lists the proxy addresses or CIDR ranges and defaults to empty. Only when `REMOTE_ADDR` matches it does `getRemoteAddress()` read the client address from `forwarded_for_headers`, walking the header from the right and skipping trusted proxies. [trusted_proxies and forwarded_for_headers](https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L2688-L2716), [client address resolution](https://github.com/nextcloud/server/blob/v35.0.3/lib/private/AppFramework/Http/Request.php#L541-L581).
- `forwarded_for_headers` defaults to `HTTP_X_FORWARDED_FOR`. The sample warns that a wrong setting lets clients spoof their IP address, bypassing access controls and making logs unreliable. [trusted_proxies and forwarded_for_headers](https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L2688-L2716).
- `overwriteprotocol` makes generated URLs use `https`. Without it, Nextcloud honours `X-Forwarded-Proto` only from a trusted proxy and otherwise falls back to the `HTTPS` server variable, then `http`. `overwritecondaddr` limits the overwrite to matching proxy addresses. [Server protocol detection](https://github.com/nextcloud/server/blob/v35.0.3/lib/private/AppFramework/Http/Request.php#L583-L621), [overwrite settings](https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L724-L777).

The admin overview reports an error when `trusted_proxies` is empty while an `X-Forwarded-Host` header arrives, and a warning when a request from an address listed individually in `trusted_proxies` (other than `127.0.0.1`) still resolves to that same address. [Forwarded-for setup check](https://github.com/nextcloud/server/blob/v35.0.3/apps/settings/lib/SetupChecks/ForwardedForHeaders.php#L44-L84), [reverse proxy configuration](https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/configuration_server/reverse_proxy_configuration.rst#L19-L52).

## 4. Keep the data directory and `config.php` out of reach

The data directory holds every user's files, and with SQLite the database too. It defaults to `data/` inside the Nextcloud directory, which is inside the web root, and the hardening guide highly recommends placing it outside the web root. [datadirectory](https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L104-L110), [data directory outside the web root](https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/installation/harden_server.rst#L189-L194).

On Apache, Nextcloud protects the data directory by writing a `.htaccess` there with `Require all denied`, and the root `.htaccess` answers 404 for `build`, `tests`, `config`, `lib`, `3rdparty` and `templates`, and for `occ`, `console`, similar names and dot files other than `.well-known`. Confirm from outside that these paths are refused; the Verify step does this for the data directory. Keep `check_for_working_htaccess` at its default `true` so the checks run. [Data-directory .htaccess](https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Setup.php#L649-L680), [root .htaccess deny rules](https://github.com/nextcloud/server/blob/v35.0.3/.htaccess#L141-L171), [htaccess and permission checks](https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L1060-L1092).

nginx never reads `.htaccess`, so on nginx the same paths must be denied in the server block. The documented nginx configuration is included from separate sample files (`nginx-root.conf.sample`, or `nginx-subdir.conf.sample` for a subdirectory install) that this guide does not reproduce; use it as published for your release, and confirm that `config/`, `data/` and the other directories above are refused. The Verify step tests the data directory from outside. [nginx configuration](https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/installation/nginx.rst#L26-L76).

The admin overview's "Data directory protected" check fetches `.ncdata` from the data directory's URL. If the response is below 400 and contains the marker `# Nextcloud data directory`, it reports that the data directory is probably accessible from the internet. [Data-directory setup check](https://github.com/nextcloud/server/blob/v35.0.3/apps/settings/lib/SetupChecks/DataDirectoryProtected.php#L47-L72), [admin account and install flag](https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Setup.php#L430-L488) (the `.ncdata` marker, lines 469-475).

`config.php` holds the instance `secret`, which Nextcloud uses to encrypt data, and the database password. Keep it readable only by the web server user and its group (`configfilemode` defaults to `0640`, "writable by user, readable by group"), and never world-readable. [secret](https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L70-L93), [dbpassword](https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L153-L157), [configfilemode](https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L2828-L2833).

## 5. Keep brute-force protection and rate limiting on, and feed them the real client address

`auth.bruteforce.protection.enabled` defaults to `true`, and the sample warns that disabling it is discouraged. Keep `auth.bruteforce.protection.testing` at `false`: in testing mode attempts are still recorded and requests still end with 429 at the maximum delay, but requests do not wait. `auth.bruteforce.max-attempts` defaults to 10, and above it requests end with "429 Too Many Requests". `ratelimit.protection.enabled` also defaults to `true`. [Brute-force and rate-limit settings](https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L442-L493).

The throttler doubles its delay with each recorded attempt and throws `MaxDelayReached` once attempts in the last 30 minutes exceed `max-attempts`; the middleware turns that into a 429 response. It throttles by client address, so behind a proxy it needs `trusted_proxies` and `forwarded_for_headers` set as in step 3, or every user shares the proxy's address. [Throttler delay and maximum](https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Security/Bruteforce/Throttler.php#L143-L254), [429 response](https://github.com/nextcloud/server/blob/v35.0.3/lib/private/AppFramework/Middleware/Security/BruteForceMiddleware.php#L106-L136), [brute-force configuration](https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/configuration_server/bruteforce_configuration.rst#L74-L169).

The `bruteforcesettings` app manages an allow-list of addresses exempt from the throttle. Keep it empty or narrow; a broad range there switches the protection off for everyone in it. To inspect one address, `occ security:bruteforce:attempts` prints `bypass-listed`, `attempts` and `delay`, and `occ security:bruteforce:reset` clears it. Rate limiting keys anonymous requests by address subnet and signed-in requests by account. [Brute-force configuration](https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/configuration_server/bruteforce_configuration.rst#L74-L169), [attempts command](https://github.com/nextcloud/server/blob/v35.0.3/core/Command/Security/BruteforceAttempts.php#L29-L75), [occ security commands](https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/occ_system.rst#L464-L490), [rate limiter](https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Security/RateLimiting/Limiter.php#L37-L83).

## 6. Enforce two-factor authentication

Two-factor enforcement is stored in `config.php` as `twofactor_enforced` (the string `'true'`), `twofactor_enforced_groups` and `twofactor_enforced_excluded_groups`. Turn it on for everyone, run as the web server user:

```bash
sudo -E -u www-data php /var/www/nextcloud/occ twofactorauth:enforce --on
```

`--group` limits enforcement to named groups and `--exclude` exempts groups. If any enforced group is listed, only its members are enforced and the excluded list is ignored; with no enforced groups, everyone except excluded-group members is enforced. Running the command with no option prints the current state, such as "Two-factor authentication is enforced for all users". Enable at least one provider, such as TOTP or WebAuthn, before enforcing, and keep any excluded group small and reviewed. [Enforcement state and logic](https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Authentication/TwoFactorAuth/MandatoryTwoFactor.php#L26-L89), [twofactorauth:enforce](https://github.com/nextcloud/server/blob/v35.0.3/core/Command/TwoFactorAuth/Enforce.php#L28-L90), [two-factor enforcement](https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/configuration_user/two_factor-auth.rst#L51-L70), [occ two-factor commands](https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/occ_users.rst#L471-L488), [running occ as the web user](https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/occ_command.rst#L12-L30).

## 7. Require app passwords for clients

Desktop, mobile and WebDAV clients sign in through `logClientIn()`. When the password is not an app token and either `token_auth_enforced` is true or the account has two-factor turned on, the login is refused with `PasswordLoginForbiddenException` and recorded as a failed attempt. Set `token_auth_enforced` to `true` so every client must use an app password, which users create and revoke as device-specific passwords in their own settings. [token_auth_enforced](https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L421-L428), [client login checks](https://github.com/nextcloud/server/blob/v35.0.3/lib/private/User/Session.php#L396-L514) (lines 421-424), [devices, sessions and app passwords](https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/user_manual/session_management.rst#L21-L50).

```php
'token_auth_enforced' => true,
```

App-password tokens are stored as a SHA-512 hash of the token and the instance `secret`, and the login password a token carries is encrypted to a per-token RSA key. A leaked `config.php` plus database therefore weakens these protections, which is one more reason to protect `config.php` as in step 4. [Token storage](https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Authentication/Token/PublicKeyTokenProvider.php#L415-L490).

## 8. Enforce link-share passwords and expiry

Public links are reachable by anyone holding the URL. Under Administration settings, Sharing, check "Enforce password protection" and "Set default expiration date for shares via link or email" with "Enforce expiration date". With password enforcement on, creating or updating a link share without a password fails with "Passwords are enforced for link and mail shares". Groups listed in `shareapi_enforce_links_password_excluded_groups` are exempt, so keep that list empty or reviewed. The default link expiry is `shareapi_expire_after_n_days`, 7 days unless changed. [Sharing settings](https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/configuration_files/file_sharing_configuration.rst#L36-L75), [password enforcement on shares](https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Share20/Manager.php#L136-L154), [link-share enforcement settings](https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Share20/Manager.php#L1828-L1857).

The underlying app-config key names for the two enforcement switches come from a `ConfigLexicon` class this guide did not read, so set them through the admin page rather than by guessing key names.

## 9. Keep the network exposure small

Only the web server or proxy should face the network, on 443 and on 80 for the redirect. The nginx page shows PHP-FPM listening on a UNIX socket or on `127.0.0.1:9000`, and recommends the socket when FPM runs on the same host as nginx. Keep FPM on one of those and never on a public address; that FPM runs PHP for anyone who can reach it is this guide's inference, not the cited page's. [nginx configuration](https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/installation/nginx.rst#L26-L76).

Nextcloud fetches remote URLs for federation, webcal subscriptions and similar features. Its HTTP client refuses local and private addresses, on every request and every redirect, unless `allow_local_remote_servers` is true. The sample text says it defaults to `false` and the client reads it with a `false` default, although the sample line itself shows `true` as an example. Keep it `false`, and keep `debug` at its default `false`. [allow_local_remote_servers](https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L849-L854), [local-address guard](https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Http/Client/Client.php#L159-L181), [redirect guard](https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Http/Client/Client.php#L55-L68), [debug](https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L2806-L2813).

## Exposure rules

- The instance was installed from the command line or over a private channel, `CAN_INSTALL` is gone, and no `autoconfig.php` remains.
- `trusted_domains` lists only the public names, with no bare `*`, and `overwritehost` is empty or backed by a proxy that refuses other hosts.
- HTTPS is required, HTTP redirects to it, HSTS is sent, and `trusted_proxies`, `forwarded_for_headers` and `overwriteprotocol` match the proxy.
- The data directory is outside the web root or demonstrably not served, deny rules cover `config/` and `data/` on nginx, and `config.php` is not world-readable.
- Brute-force protection and rate limiting are on, testing mode is off, and the allow-list is empty or narrow.
- Two-factor is enforced, with any excluded group small and reviewed.
- `token_auth_enforced` is true, so clients use app passwords.
- Link shares require a password and an enforced expiry date.
- PHP-FPM is on a socket or loopback, `allow_local_remote_servers` is false, and `debug` is false.

## Verify

REASONED: Verification preparation. No Nextcloud instance was stood up for this guide, because the authoring environment has no network access and its rules forbid opening a listener, so nothing below was observed against a running server; every expected outcome is REASONED from the cited v35.0.3 source and the stable35 documentation. Run each check against a test deployment you control first, then against production, changing only the control under test. The blocks exit 0 for a pass or an observation they cannot classify, 1 for a finding, 2 when a guard refuses, and 3 when a check is inconclusive.

### Inventory the PHP-FPM listener

REASONED: No Nextcloud or PHP-FPM instance runs here. Run this on the Nextcloud host. `ss` inventories binds in this network namespace only, not firewalls or NAT, and a failed inventory proves nothing. A port 9000 listener on loopback, or none because FPM uses a UNIX socket, is the fixed state; a port 9000 listener on any other address is a finding.

```bash
# REASONED: no Nextcloud or PHP-FPM instance runs in the authoring environment; local listener inventory only.
(
  set +e
  if ! command -v ss > /dev/null 2>&1; then
    echo "ss is not installed; install iproute2 (or use lsof -iTCP -sTCP:LISTEN); not probing"
    exit 2
  fi
  listeners=$(ss -H -tln 2>/dev/null)
  rc=$?
  if [ "$rc" -ne 0 ]; then
    echo "ss exited $rc; the listener inventory is inconclusive"
    exit 3
  fi
  match=$(printf '%s\n' "$listeners" | grep -E ':9000([[:space:]]|$)')
  if [ -z "$match" ]; then
    echo "no TCP listener on port 9000 in this namespace; FPM may use a UNIX socket (the fixed state), another port, or another host"
    exit 0
  fi
  printf '%s\n' "$match"
  others=$(printf '%s\n' "$match" | grep -Fv -e '127.0.0.1:9000' -e '[::1]:9000')
  if [ -n "$others" ]; then
    echo "FINDING (REASONED): a port 9000 listener (PHP-FPM's usual TCP port) is bound beyond loopback; bind it to 127.0.0.1 or use a UNIX socket"
    exit 1
  fi
  echo "expected fixed result: the port 9000 listener is on loopback only"
  exit 0
)
```

### Confirm the installer is closed, TLS and HSTS are on, HTTP redirects, untrusted hosts are refused and the data directory is not served

REASONED: No Nextcloud instance runs here. This block sends four unauthenticated GET requests and no credential. First, `status.php` over HTTPS with certificate validation: it answers JSON with an `installed` field [status.php fields](https://github.com/nextcloud/server/blob/v35.0.3/status.php#L25-L46), so `"installed":false` is a FINDING, and a completed fetch also confirms TLS. Second, the same response's headers are checked for `Strict-Transport-Security`. Third, plain HTTP to the same host should answer 301 or 308 to an `https://` URL, and a 200 is a FINDING.

REASONED: Fourth and fifth, the block requests the login page with the made-up `Host: untrusted-host-check.invalid`; a fixed server answers the "Access through untrusted domain" page, while a 200 without that text means the host was trusted, which is a FINDING (check for a bare `*` or a set `overwritehost`). Then `/data/.ncdata`: a body holding `# Nextcloud data directory` is a FINDING, as the admin overview's own check treats it. If your data directory is outside the web root, that request simply gets 404. Paste the whole block and substitute the two values inside the single quotes.

```bash
# REASONED: no Nextcloud instance runs in the authoring environment; unauthenticated GET requests only, no credential.
(
  set +x
  set +e
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_NEXTCLOUD_BASE_URL' 'REPLACE_WITH_CA_BUNDLE'
  if [ "${1-}" != PASTE_WHOLE_BLOCK ]; then
    echo "paste the whole block, including its set -- line; not probing"; exit 2
  fi
  shift
  if [ "$#" -ne 2 ]; then
    echo "the set -- line needs exactly 2 values; not probing"; exit 2
  fi
  for arg in "$@"; do
    # guard-conventions: allow C5-NON-ASCII-TARGET not a host: this loop checks both values in turn; the URL, value 1, becomes base, which passes the non-ASCII guard below before any probe
    case "$arg" in
      *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
        echo "substitute every placeholder inside the quotes; not probing"; exit 2 ;;
      *[[:cntrl:]]*)
        echo "control character in input; not probing"; exit 2 ;;
    esac
  done
  base=$1
  ca=$2
  case "$(LC_ALL=C; case "$base" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the URL holds a non-ASCII character: give its host's ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$base" in
    https://*) ;;
    *) echo "an https:// base URL is required; not probing"; exit 2 ;;
  esac
  case "$base" in
    *'@'*|*'?'*|*'#'*|*' '*)
      echo "use a base URL without credentials, query, fragment or spaces; not probing"; exit 2 ;;
  esac
  case "$ca" in
    /*) ;;
    *) echo "an absolute CA bundle path is required; not probing"; exit 2 ;;
  esac
  if [ ! -f "$ca" ] || [ ! -r "$ca" ]; then
    echo "the CA bundle is not a readable file; not probing"; exit 2
  fi
  base=${base%/}
  plain="http://${base#https://}"
  rc=0
  note_inconclusive() { if [ "$rc" -eq 0 ]; then rc=3; fi; }
  case "$base" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
      echo "substitute every placeholder inside the quotes; not probing"; exit 2 ;;
    *)
      status_out=$(curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
        --cacert "$ca" -D - \
        -w '\nHTTPSTATUS:%{http_code} exit=%{exitcode} err=%{errormsg}' \
        "$base/status.php")
      plain_out=$(curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
        -o /dev/null \
        -w 'http=%{http_code} redirect=%{redirect_url} exit=%{exitcode} err=%{errormsg}' \
        "$plain/")
      host_out=$(curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
        --cacert "$ca" -H 'Host: untrusted-host-check.invalid' \
        -w '\nHTTPSTATUS:%{http_code} exit=%{exitcode} err=%{errormsg}' \
        "$base/index.php/login")
      data_out=$(curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
        --cacert "$ca" \
        -w '\nHTTPSTATUS:%{http_code} exit=%{exitcode} err=%{errormsg}' \
        "$base/data/.ncdata") ;;
  esac
  line=$(printf '%s\n' "$status_out" | tail -n 1)
  echo "status.php: $line"
  case "$line" in
    'HTTPSTATUS:200 exit=0 '*)
      if printf '%s\n' "$status_out" | grep -q '"installed":false'; then
        echo "FINDING (REASONED): status.php reports installed=false; whoever reaches the installer while CAN_INSTALL exists sets the admin account"
        rc=1
      elif printf '%s\n' "$status_out" | grep -q '"installed":true'; then
        echo "expected fixed result: installed=true, and TLS verified against your CA bundle"
      else
        echo "inconclusive: no installed field in the status.php response"
        note_inconclusive
      fi
      if printf '%s\n' "$status_out" | grep -qi '^strict-transport-security:'; then
        echo "expected fixed result: Strict-Transport-Security is sent"
      else
        echo "FINDING (REASONED): no Strict-Transport-Security header on the HTTPS response"
        rc=1
      fi ;;
    *)
      echo "inconclusive: status.php did not answer 200 over verified TLS"
      note_inconclusive ;;
  esac
  echo "plain HTTP: $plain_out"
  case "$plain_out" in
    'http=301 redirect=https://'*|'http=308 redirect=https://'*)
      echo "expected fixed result: plain HTTP redirects permanently to HTTPS" ;;
    'http=200 '*)
      echo "FINDING (REASONED): plain HTTP serves content instead of redirecting to HTTPS"
      rc=1 ;;
    'http=000 '*)
      echo "nothing answered on plain HTTP; that is acceptable if port 80 is closed on purpose, but this block cannot tell a closed port from a filtered or wrong one" ;;
    *)
      echo "unclassified plain-HTTP answer; judge it against the redirect rule in step 3" ;;
  esac
  line=$(printf '%s\n' "$host_out" | tail -n 1)
  echo "untrusted Host: $line"
  if printf '%s\n' "$host_out" | grep -q 'Access through untrusted domain'; then
    echo "expected fixed result: an unlisted Host gets the untrusted-domain page"
  else
    case "$line" in
      'HTTPSTATUS:200 exit=0 '*)
        echo "FINDING (REASONED): an unlisted Host was served without the untrusted-domain page; look for a bare * in trusted_domains or a set overwritehost"
        rc=1 ;;
      *' exit=0 '*)
        echo "the request did not reach the untrusted-domain page; a proxy that refuses unknown hosts also blocks this, but this block cannot classify the answer" ;;
      *)
        echo "inconclusive: the untrusted-Host request failed"
        note_inconclusive ;;
    esac
  fi
  line=$(printf '%s\n' "$data_out" | tail -n 1)
  echo "data/.ncdata: $line"
  if printf '%s\n' "$data_out" | grep -q '# Nextcloud data directory'; then
    echo "FINDING (REASONED): the data directory is served from the web root; deny it in the web server or move it outside the web root"
    rc=1
  else
    case "$line" in
      *' exit=0 '*) echo "expected fixed result: the data directory marker was not served" ;;
      *) echo "inconclusive: the data-directory request failed"; note_inconclusive ;;
    esac
  fi
  exit "$rc"
)
```

### Read the security settings in config.php on the host

REASONED: No Nextcloud instance runs here. Run this on the Nextcloud host as root or as the web server user; it only reads `config.php` and sends nothing. Nextcloud writes `config.php` as a PHP array with one `'key' => value,` line per scalar setting, so the block matches those lines. A missing key means the default from `config.sample.php` applies, which is `false` for `token_auth_enforced` and `true` for brute-force protection.

```bash
# REASONED: no Nextcloud instance runs in the authoring environment; reads config.php on the host only, sends nothing.
(
  set +x
  set +e
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_PATH_TO_CONFIG_PHP'
  if [ "${1-}" != PASTE_WHOLE_BLOCK ]; then
    echo "paste the whole block, including its set -- line; not reading"; exit 2
  fi
  shift
  if [ "$#" -ne 1 ]; then
    echo "the set -- line needs exactly 1 value; not reading"; exit 2
  fi
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the path to config.php, value 1, an absolute local path that its own case checks and that goes only to test, cat and stat on this host, never in a URL or host name
  case "$1" in
    *REPLACE_WITH_*|"") echo "substitute the path inside the quotes; not reading"; exit 2 ;;
    *[[:cntrl:]]*) echo "control character in input; not reading"; exit 2 ;;
    /*) ;;
    *) echo "an absolute path to config.php is required; not reading"; exit 2 ;;
  esac
  cfg=$1
  if [ ! -f "$cfg" ] || [ ! -r "$cfg" ]; then
    echo "config.php is not a readable file here (run as root or the web server user); not reading"; exit 2
  fi
  text=$(cat -- "$cfg") || { echo "inconclusive: reading config.php failed"; exit 3; }
  rc=0
  has() { printf '%s\n' "$text" | grep -Eq "^[[:space:]]*'$1'[[:space:]]*=>[[:space:]]*$2[[:space:]]*,?[[:space:]]*\$"; }
  if has 'twofactor_enforced' "'true'"; then
    echo "expected fixed result: two-factor is enforced (check excluded groups with occ twofactorauth:enforce)"
  else
    echo "FINDING (REASONED): twofactor_enforced is not 'true'; two-factor is not enforced"; rc=1
  fi
  if has 'token_auth_enforced' 'true'; then
    echo "expected fixed result: token_auth_enforced is true; clients must use app passwords"
  else
    echo "FINDING (REASONED): token_auth_enforced is not true; clients without two-factor can sign in with the login password"; rc=1
  fi
  if has 'auth\.bruteforce\.protection\.enabled' 'false'; then
    echo "FINDING (REASONED): brute-force protection is disabled"; rc=1
  fi
  if has 'auth\.bruteforce\.protection\.testing' 'true'; then
    echo "FINDING (REASONED): brute-force protection is in testing mode, so requests are not delayed"; rc=1
  fi
  if has 'allow_local_remote_servers' 'true'; then
    echo "FINDING (REASONED): allow_local_remote_servers is true; outbound requests may reach local and private addresses"; rc=1
  fi
  if has 'debug' 'true'; then
    echo "FINDING (REASONED): debug is true"; rc=1
  fi
  if printf '%s\n' "$text" | grep -Eq "=>[[:space:]]*'\*'[[:space:]]*,?[[:space:]]*\$"; then
    echo "FINDING (REASONED): an array entry is a bare '*', most likely in trusted_domains, which trusts every host"; rc=1
  fi
  if has 'overwritehost' "'.+'"; then
    echo "REVIEW: overwritehost is set, so Nextcloud trusts every Host header; confirm the proxy refuses hosts it does not serve"
  fi
  mode=$(stat -c '%a' -- "$cfg" 2>/dev/null) || { echo "inconclusive: could not read the file mode"; [ "$rc" -eq 0 ] && rc=3; exit "$rc"; }
  case "$mode" in
    *[4567]) echo "FINDING (REASONED): config.php mode $mode is world-readable; it holds secret and the database password"; rc=1 ;;
    *) echo "expected fixed result: config.php mode $mode is not world-readable" ;;
  esac
  exit "$rc"
)
```

### Confirm clients cannot sign in with the login password

REASONED: No Nextcloud instance runs here, so no client sign-in was attempted. On a test deployment, use a throwaway account that is in a group excluded from two-factor enforcement and has no second factor enabled, because `logClientIn()` also refuses the login password for any account with two-factor enforced or enabled, whatever `token_auth_enforced` says. Add the server in a WebDAV or desktop client and give the account's login password: with `token_auth_enforced` true, `logClientIn()` throws `PasswordLoginForbiddenException` and the client is refused, and with it false the client signs in. Then create a device-specific password for the account and confirm the client signs in with it. Delete the account and remove the exclusion afterwards.

### Confirm two-factor enforcement from occ

REASONED: No Nextcloud instance runs here. On the host, run `sudo -E -u www-data php /var/www/nextcloud/occ twofactorauth:enforce` with no option, adjusting the user and path. The fixed state prints "Two-factor authentication is enforced for all users", possibly followed by ", except members of" and the excluded groups, or a group form whose groups and exceptions you have reviewed; the exposed state prints "Two-factor authentication is not enforced".

### Confirm link shares need a password and an expiry date

REASONED: No Nextcloud instance runs here, so no share was created. As a test user outside any excluded group, create a public link to a test file and try to save it without a password. With enforcement on the server refuses it with "Passwords are enforced for link and mail shares", and with enforcement off the link is created. Then confirm the expiry date is pre-filled and cannot be removed or moved past the enforced limit.

### Verification scope

REASONED: whole Verify section, summarizing the units above. No Nextcloud instance, PHP-FPM pool, web server or network access was available while writing this guide, so no check ran against a service, and every outcome is REASONED from the v35.0.3 source and stable35 documentation cited in each step. The checks cover the installer flag, TLS, HSTS, the HTTP redirect, the untrusted-Host page, the data-directory marker, the FPM bind and the `config.php` settings. They do not cover nginx deny rules for `config/` and other directories beyond `data/`, the brute-force allow-list contents, rate-limit behaviour under load, or the untrusted-domain page's HTTP status, which lives in source this guide did not read. The untrusted-domain page text is translated, so on an instance whose language is not English the text match fails and the result must be judged by hand; the `/data/.ncdata` probe tests only the default data path.

## Sources (checked December 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

Repository sources are the Nextcloud server repository at tag `v35.0.3` and the Nextcloud documentation repository at commit `040413a08e8a7bea0b3712ae1b6e16929fd2a7a0` on its `stable35` branch; line numbers in the prose above are at those revisions and appear in each URL's fragment.

- Nextcloud web installer gate and form handling (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/core/Controller/SetupController.php#L35-L68
- Nextcloud installer autoconfig handling (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/core/Controller/SetupController.php#L116-L152
- Nextcloud installer config write and default trusted domain (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Setup.php#L360-L392
- Nextcloud installer admin account, data marker and install flag (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Setup.php#L430-L488
- Nextcloud data-directory .htaccess writer (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Setup.php#L649-L680
- Nextcloud CAN_INSTALL checks (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Setup.php#L693-L699
- Nextcloud maintenance:install options (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/core/Command/Maintenance/Install.php#L53-L74
- Nextcloud maintenance:install hidden password prompts (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/core/Command/Maintenance/Install.php#L156-L173
- Nextcloud lib/base.php loader (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/lib/base.php#L9-L12
- Nextcloud status.php fields (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/status.php#L25-L46
- Nextcloud untrusted-domain page (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/core/templates/untrustedDomain.php#L10-L15
- Nextcloud trusted-domain matching (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Security/TrustedDomainHelper.php#L58-L93
- Nextcloud sample config: secret and trusted_domains (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L70-L93
- Nextcloud sample config: datadirectory (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L104-L110
- Nextcloud sample config: dbpassword (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L153-L157
- Nextcloud sample config: token_auth_enforced (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L421-L428
- Nextcloud sample config: brute-force and rate-limit settings (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L442-L493
- Nextcloud sample config: overwrite settings (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L724-L777
- Nextcloud sample config: allow_local_remote_servers (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L849-L854
- Nextcloud sample config: htaccess, permission and read-only checks (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L1060-L1092
- Nextcloud sample config: trusted_proxies and forwarded_for_headers (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L2688-L2716
- Nextcloud sample config: debug (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L2806-L2813
- Nextcloud sample config: configfilemode (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L2828-L2833
- Nextcloud client address resolution (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/lib/private/AppFramework/Http/Request.php#L541-L581
- Nextcloud server protocol detection (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/lib/private/AppFramework/Http/Request.php#L583-L621
- Nextcloud root .htaccess deny rules (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/.htaccess#L141-L171
- Nextcloud data-directory setup check (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/apps/settings/lib/SetupChecks/DataDirectoryProtected.php#L47-L72
- Nextcloud HSTS setup check (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/apps/settings/lib/SetupChecks/SecurityHeaders.php#L99-L110
- Nextcloud forwarded-for setup check (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/apps/settings/lib/SetupChecks/ForwardedForHeaders.php#L44-L84
- Nextcloud brute-force throttler (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Security/Bruteforce/Throttler.php#L143-L254
- Nextcloud brute-force middleware 429 response (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/lib/private/AppFramework/Middleware/Security/BruteForceMiddleware.php#L106-L136
- Nextcloud security:bruteforce:attempts command (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/core/Command/Security/BruteforceAttempts.php#L29-L75
- Nextcloud rate limiter (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Security/RateLimiting/Limiter.php#L37-L83
- Nextcloud mandatory two-factor state and logic (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Authentication/TwoFactorAuth/MandatoryTwoFactor.php#L26-L89
- Nextcloud twofactorauth:enforce command (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/core/Command/TwoFactorAuth/Enforce.php#L28-L90
- Nextcloud client login checks (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/lib/private/User/Session.php#L396-L514
- Nextcloud app-password token storage (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Authentication/Token/PublicKeyTokenProvider.php#L415-L490
- Nextcloud share password enforcement (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Share20/Manager.php#L136-L154
- Nextcloud link-share enforcement settings (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Share20/Manager.php#L1828-L1857
- Nextcloud HTTP client local-address guard (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Http/Client/Client.php#L159-L181
- Nextcloud HTTP client redirect guard (v35.0.3): https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Http/Client/Client.php#L55-L68
- Nextcloud documentation, command-line installation (stable35 commit 040413a08e8a7bea0b3712ae1b6e16929fd2a7a0): https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/installation/command_line_installation.rst#L34-L50
- Nextcloud documentation, trusted domains (stable35 commit 040413a08e8a7bea0b3712ae1b6e16929fd2a7a0): https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/installation/installation_wizard.rst#L157-L192
- Nextcloud documentation, HTTPS, redirect and HSTS (stable35 commit 040413a08e8a7bea0b3712ae1b6e16929fd2a7a0): https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/installation/harden_server.rst#L255-L313
- Nextcloud documentation, data directory outside the web root (stable35 commit 040413a08e8a7bea0b3712ae1b6e16929fd2a7a0): https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/installation/harden_server.rst#L189-L194
- Nextcloud documentation, nginx configuration and PHP-FPM upstream (stable35 commit 040413a08e8a7bea0b3712ae1b6e16929fd2a7a0): https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/installation/nginx.rst#L26-L76
- Nextcloud documentation, reverse proxy configuration (stable35 commit 040413a08e8a7bea0b3712ae1b6e16929fd2a7a0): https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/configuration_server/reverse_proxy_configuration.rst#L19-L52
- Nextcloud documentation, brute-force protection (stable35 commit 040413a08e8a7bea0b3712ae1b6e16929fd2a7a0): https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/configuration_server/bruteforce_configuration.rst#L74-L169
- Nextcloud documentation, two-factor enforcement (stable35 commit 040413a08e8a7bea0b3712ae1b6e16929fd2a7a0): https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/configuration_user/two_factor-auth.rst#L51-L70
- Nextcloud documentation, occ two-factor commands (stable35 commit 040413a08e8a7bea0b3712ae1b6e16929fd2a7a0): https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/occ_users.rst#L471-L488
- Nextcloud documentation, occ security commands (stable35 commit 040413a08e8a7bea0b3712ae1b6e16929fd2a7a0): https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/occ_system.rst#L464-L490
- Nextcloud documentation, running occ as the web server user (stable35 commit 040413a08e8a7bea0b3712ae1b6e16929fd2a7a0): https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/occ_command.rst#L12-L30
- Nextcloud documentation, sharing settings (stable35 commit 040413a08e8a7bea0b3712ae1b6e16929fd2a7a0): https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/configuration_files/file_sharing_configuration.rst#L36-L75
- Nextcloud documentation, devices, sessions and app passwords (stable35 commit 040413a08e8a7bea0b3712ae1b6e16929fd2a7a0): https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/user_manual/session_management.rst#L21-L50

<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- nextcloud: Nextcloud Server (v35.0.3)
- nextcloud-docs: Nextcloud documentation (stable35) (040413a08e8a7bea0b3712ae1b6e16929fd2a7a0)

Claims (full source mapping in the JSON block below):

- install-gate (REASONED; nextcloud): The web installer runs only while config/CAN_INSTALL exists: SetupController::run() shows the installation_forbidden page when canInstallFileExists() is false, and otherwise installs when the POST carries install=true.
- install-admin (REASONED; nextcloud): Setup::install() creates the admin account with createUser() from the submitted adminlogin and adminpass, adds it to the admin group, sets installed to true and deletes CAN_INSTALL outside the git channel.
- install-trusted (REASONED; nextcloud): Unless trusted_domains is supplied, the installer seeds it with getInsecureServerHost(), the request's own host, and writes passwordsalt, secret, trusted_domains, datadirectory and dbtype to config.php, plus overwrite.cli.url when it is not already set.
- install-autoconfig (REASONED; nextcloud): An autoconfig.php in the config directory is merged into installer input; with dbtype, directory and adminlogin set the install runs without a form, and finishSetup() deletes the file afterwards.
- install-cli (REASONED; nextcloud, nextcloud-docs): occ maintenance:install takes --admin-user, --data-dir and database options and prompts with hidden input for an admin or database password not given on the command line; the documented form runs it as the web server user.
- td-match (REASONED; nextcloud, nextcloud-docs): trusted_domains accepts exact names, names with a port, * wildcards and IP addresses; the matcher turns * into [-.a-zA-Z0-9]*, compares case-insensitively and always trusts localhost, 127.0.0.1 and [::1].
- td-overwritehost (REASONED; nextcloud): A non-empty overwritehost makes isTrustedDomain() return true for every host before trusted_domains is read, so it disables the host-name check.
- td-page (REASONED; nextcloud, nextcloud-docs): An untrusted host gets the template headed Access through untrusted domain, which tells the administrator to edit trusted_domains; the code that sends it is in lib/OC.php, which lib/base.php only loads and this guide did not read.
- tls-docs (REASONED; nextcloud-docs, nextcloud): The hardening guide requires HTTPS on production servers, a redirect of all HTTP traffic to HTTPS, and a Strict-Transport-Security header such as max-age=15552000; includeSubDomains, which the security-header setup check also tests.
- proxy-ip (REASONED; nextcloud, nextcloud-docs): getRemoteAddress() reads forwarded_for_headers, default HTTP_X_FORWARDED_FOR, only when REMOTE_ADDR matches trusted_proxies, which defaults to empty; the sample warns a wrong setting lets clients spoof their IP address.
- proxy-proto (REASONED; nextcloud): getServerProtocol() uses overwriteprotocol when set and overwritecondaddr matches, otherwise X-Forwarded-Proto only from a trusted proxy, otherwise the HTTPS server variable, falling back to http.
- proxy-check (REASONED; nextcloud, nextcloud-docs): The forwarded-for setup check errors when trusted_proxies is empty while an X-Forwarded-Host header arrives, and warns when a request from an address listed individually in trusted_proxies (other than 127.0.0.1) still resolves to that same address.
- data-default (REASONED; nextcloud, nextcloud-docs): datadirectory defaults to data/ inside the Nextcloud directory, and the hardening guide highly recommends placing the data directory outside the web root.
- data-htaccess (REASONED; nextcloud): On Apache the installer writes a data-directory .htaccess with Require all denied, and the root .htaccess answers 404 for build, tests, config, lib, 3rdparty and templates, and for occ, console and dot files other than .well-known.
- data-nginx (REASONED; nextcloud-docs): The nginx page includes its server block from a separate sample file not reproduced here, and recommends a UNIX socket or TCP such as 127.0.0.1:9000 for the PHP-FPM upstream.
- data-check (REASONED; nextcloud): The data-directory setup check fetches .ncdata from the data directory URL and reports the directory as probably reachable when the answer is below 400 and holds the marker # Nextcloud data directory, which the installer writes.
- bf-defaults (REASONED; nextcloud, nextcloud-docs): auth.bruteforce.protection.enabled defaults to true, testing mode defaults to false and skips the waits, max-attempts defaults to 10 with 429 Too Many Requests beyond it, and ratelimit.protection.enabled defaults to true.
- bf-throttle (REASONED; nextcloud, nextcloud-docs): The throttler doubles its delay per attempt and throws MaxDelayReached once attempts in 30 minutes exceed max-attempts, which the middleware returns as 429; it keys on the client address, so proxy settings decide whose attempts count.
- bf-occ (REASONED; nextcloud, nextcloud-docs): occ security:bruteforce:attempts prints bypass-listed, attempts and delay for an address, the bruteforcesettings app manages the exempt allow-list, and the rate limiter keys anonymous requests by address subnet and signed-in ones by account.
- mfa-enforce (REASONED; nextcloud, nextcloud-docs): Enforcement is stored as twofactor_enforced ('true'), twofactor_enforced_groups and twofactor_enforced_excluded_groups; listed enforced groups override the excluded list, and with none everyone outside excluded groups is enforced.
- mfa-occ (REASONED; nextcloud, nextcloud-docs): occ twofactorauth:enforce takes --on, --off, --group and --exclude, and with no option prints the state, for example Two-factor authentication is enforced for all users or Two-factor authentication is not enforced.
- token-enforced (REASONED; nextcloud, nextcloud-docs): logClientIn() refuses a non-token password with PasswordLoginForbiddenException when token_auth_enforced is true or the account has two-factor on; token_auth_enforced defaults to false.
- token-storage (REASONED; nextcloud): App-password tokens are stored as a SHA-512 hash of the token and the instance secret, and the login password a token carries is encrypted with a per-token RSA public key.
- share-enforce (REASONED; nextcloud, nextcloud-docs): With link-password enforcement on, saving a link or mail share without a password fails with Passwords are enforced for link and mail shares; shareapi_enforce_links_password_excluded_groups exempts groups, and default link expiry is 7 days.
- ssrf-local (REASONED; nextcloud): The HTTP client refuses local and private hosts on every request method and redirect unless allow_local_remote_servers is true; the sample text and the code both default it to false, though the sample line shows true.
- debug-default (REASONED; nextcloud): debug defaults to false.
- verify-fpm (REASONED; nextcloud-docs): ss inventories this namespace only; a port 9000 listener beyond loopback is treated as an exposed PHP-FPM, and none or loopback only is the fixed state, since the documented FPM upstream is a UNIX socket or 127.0.0.1:9000.
- verify-status (REASONED; nextcloud, nextcloud-docs): status.php answers JSON with installed without authentication, so installed false over HTTPS is a FINDING and a verified fetch confirms TLS; the same response is checked for Strict-Transport-Security.
- verify-host (REASONED; nextcloud): A request with an unlisted Host should get the Access through untrusted domain page; a 200 without it means the host was trusted, from a bare * or a set overwritehost, and is a FINDING.
- verify-data (REASONED; nextcloud): GET /data/.ncdata returning the # Nextcloud data directory marker is a FINDING, mirroring the admin overview's own data-directory check; a 403 or 404 is the fixed state.
- verify-config (REASONED; nextcloud): Nextcloud stores these settings as key =&gt; value lines in config.php, so the host check reads twofactor_enforced, token_auth_enforced, the brute-force keys, allow_local_remote_servers, debug and overwritehost, and flags a world-readable file, since config.php holds secret and dbpassword and configfilemode defaults to 0640.

````json
{
  "schema": 1,
  "checked": "2026-12-02",
  "documentation_checked": "2026-12",
  "body_sha256": "be3c70deecd659208377c2d5b8653487879b4342031bb4c63dd669b211a25b2a",
  "components": {
    "nextcloud": {
      "name": "Nextcloud Server",
      "basis": "v35.0.3",
      "sources": {
        "s32dc544a37e0": "https://github.com/nextcloud/server/blob/v35.0.3/core/Controller/SetupController.php#L35-L68",
        "s2cf4d8b33248": "https://github.com/nextcloud/server/blob/v35.0.3/core/Controller/SetupController.php#L116-L152",
        "s32c14d95427e": "https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Setup.php#L360-L392",
        "s1f884c97c5d8": "https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Setup.php#L430-L488",
        "s3133a4229591": "https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Setup.php#L649-L680",
        "s993372afb008": "https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Setup.php#L693-L699",
        "s32c4ff4b9bbb": "https://github.com/nextcloud/server/blob/v35.0.3/core/Command/Maintenance/Install.php#L53-L74",
        "s48346ed81eea": "https://github.com/nextcloud/server/blob/v35.0.3/core/Command/Maintenance/Install.php#L156-L173",
        "s56b0f95a80ea": "https://github.com/nextcloud/server/blob/v35.0.3/lib/base.php#L9-L12",
        "s126d603ce167": "https://github.com/nextcloud/server/blob/v35.0.3/status.php#L25-L46",
        "s40b9e9633ff5": "https://github.com/nextcloud/server/blob/v35.0.3/core/templates/untrustedDomain.php#L10-L15",
        "sdc9015b3277e": "https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Security/TrustedDomainHelper.php#L58-L93",
        "s5ad91da41641": "https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L70-L93",
        "sb2a35880a498": "https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L104-L110",
        "s811250e1327e": "https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L153-L157",
        "s07cb5e8184db": "https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L421-L428",
        "sf0348b4eb6b5": "https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L442-L493",
        "sf83ffe2bbb85": "https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L724-L777",
        "s8a2ba66e6386": "https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L849-L854",
        "sca77378db88f": "https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L1060-L1092",
        "sd949a1438cc3": "https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L2688-L2716",
        "s205fa36e1fd9": "https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L2806-L2813",
        "s0589d4270645": "https://github.com/nextcloud/server/blob/v35.0.3/config/config.sample.php#L2828-L2833",
        "s94c2bc10b62a": "https://github.com/nextcloud/server/blob/v35.0.3/lib/private/AppFramework/Http/Request.php#L541-L581",
        "s4e0fb1f2dd86": "https://github.com/nextcloud/server/blob/v35.0.3/lib/private/AppFramework/Http/Request.php#L583-L621",
        "s7af0d63d8d6e": "https://github.com/nextcloud/server/blob/v35.0.3/.htaccess#L141-L171",
        "s5a9471a6fe23": "https://github.com/nextcloud/server/blob/v35.0.3/apps/settings/lib/SetupChecks/DataDirectoryProtected.php#L47-L72",
        "sa3df6251b33a": "https://github.com/nextcloud/server/blob/v35.0.3/apps/settings/lib/SetupChecks/SecurityHeaders.php#L99-L110",
        "s1d045072242e": "https://github.com/nextcloud/server/blob/v35.0.3/apps/settings/lib/SetupChecks/ForwardedForHeaders.php#L44-L84",
        "s9ab90293f549": "https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Security/Bruteforce/Throttler.php#L143-L254",
        "s9b0259a10b65": "https://github.com/nextcloud/server/blob/v35.0.3/lib/private/AppFramework/Middleware/Security/BruteForceMiddleware.php#L106-L136",
        "se9f8e76432ea": "https://github.com/nextcloud/server/blob/v35.0.3/core/Command/Security/BruteforceAttempts.php#L29-L75",
        "s02661c0d6a6c": "https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Security/RateLimiting/Limiter.php#L37-L83",
        "s1b0c80e83087": "https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Authentication/TwoFactorAuth/MandatoryTwoFactor.php#L26-L89",
        "seb66ed73feca": "https://github.com/nextcloud/server/blob/v35.0.3/core/Command/TwoFactorAuth/Enforce.php#L28-L90",
        "s02b1109873d7": "https://github.com/nextcloud/server/blob/v35.0.3/lib/private/User/Session.php#L396-L514",
        "s9cb1172ef337": "https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Authentication/Token/PublicKeyTokenProvider.php#L415-L490",
        "s936466bcafa9": "https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Share20/Manager.php#L136-L154",
        "sc34e44fdcadc": "https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Share20/Manager.php#L1828-L1857",
        "s3f695774c095": "https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Http/Client/Client.php#L159-L181",
        "s95812ab4d2d4": "https://github.com/nextcloud/server/blob/v35.0.3/lib/private/Http/Client/Client.php#L55-L68"
      }
    },
    "nextcloud-docs": {
      "name": "Nextcloud documentation (stable35)",
      "basis": "040413a08e8a7bea0b3712ae1b6e16929fd2a7a0",
      "sources": {
        "s2fee1671dbfe": "https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/installation/command_line_installation.rst#L34-L50",
        "s053c44118f43": "https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/installation/installation_wizard.rst#L157-L192",
        "sb433b1a41e05": "https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/installation/harden_server.rst#L255-L313",
        "sc0d785d1970c": "https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/installation/harden_server.rst#L189-L194",
        "s5d95c65654ff": "https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/installation/nginx.rst#L26-L76",
        "sa78d56172adf": "https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/configuration_server/reverse_proxy_configuration.rst#L19-L52",
        "s18c5a7824a6a": "https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/configuration_server/bruteforce_configuration.rst#L74-L169",
        "sff65fd8baf5e": "https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/configuration_user/two_factor-auth.rst#L51-L70",
        "s9a256ba1be80": "https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/occ_users.rst#L471-L488",
        "s60d8a710ea7f": "https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/occ_system.rst#L464-L490",
        "s92f7dc5fc81c": "https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/occ_command.rst#L12-L30",
        "s061fe4fe2e6a": "https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/admin_manual/configuration_files/file_sharing_configuration.rst#L36-L75",
        "sd098263e79c3": "https://github.com/nextcloud/documentation/blob/040413a08e8a7bea0b3712ae1b6e16929fd2a7a0/user_manual/session_management.rst#L21-L50"
      }
    }
  },
  "claims": {
    "install-gate": {"text": "The web installer runs only while config/CAN_INSTALL exists: SetupController::run() shows the installation_forbidden page when canInstallFileExists() is false, and otherwise installs when the POST carries install=true.", "components": ["nextcloud"], "sources": ["nextcloud:s32dc544a37e0", "nextcloud:s993372afb008"], "status": "REASONED"},
    "install-admin": {"text": "Setup::install() creates the admin account with createUser() from the submitted adminlogin and adminpass, adds it to the admin group, sets installed to true and deletes CAN_INSTALL outside the git channel.", "components": ["nextcloud"], "sources": ["nextcloud:s1f884c97c5d8"], "status": "REASONED"},
    "install-trusted": {"text": "Unless trusted_domains is supplied, the installer seeds it with getInsecureServerHost(), the request's own host, and writes passwordsalt, secret, trusted_domains, datadirectory and dbtype to config.php, plus overwrite.cli.url when it is not already set.", "components": ["nextcloud"], "sources": ["nextcloud:s32c14d95427e"], "status": "REASONED"},
    "install-autoconfig": {"text": "An autoconfig.php in the config directory is merged into installer input; with dbtype, directory and adminlogin set the install runs without a form, and finishSetup() deletes the file afterwards.", "components": ["nextcloud"], "sources": ["nextcloud:s2cf4d8b33248", "nextcloud:s32dc544a37e0"], "status": "REASONED"},
    "install-cli": {"text": "occ maintenance:install takes --admin-user, --data-dir and database options and prompts with hidden input for an admin or database password not given on the command line; the documented form runs it as the web server user.", "components": ["nextcloud", "nextcloud-docs"], "sources": ["nextcloud:s32c4ff4b9bbb", "nextcloud:s48346ed81eea", "nextcloud-docs:s2fee1671dbfe"], "status": "REASONED"},
    "td-match": {"text": "trusted_domains accepts exact names, names with a port, * wildcards and IP addresses; the matcher turns * into [-.a-zA-Z0-9]*, compares case-insensitively and always trusts localhost, 127.0.0.1 and [::1].", "components": ["nextcloud", "nextcloud-docs"], "sources": ["nextcloud:s5ad91da41641", "nextcloud:sdc9015b3277e", "nextcloud-docs:s053c44118f43"], "status": "REASONED"},
    "td-overwritehost": {"text": "A non-empty overwritehost makes isTrustedDomain() return true for every host before trusted_domains is read, so it disables the host-name check.", "components": ["nextcloud"], "sources": ["nextcloud:sdc9015b3277e", "nextcloud:sf83ffe2bbb85"], "status": "REASONED"},
    "td-page": {"text": "An untrusted host gets the template headed Access through untrusted domain, which tells the administrator to edit trusted_domains; the code that sends it is in lib/OC.php, which lib/base.php only loads and this guide did not read.", "components": ["nextcloud", "nextcloud-docs"], "sources": ["nextcloud:s40b9e9633ff5", "nextcloud:s56b0f95a80ea", "nextcloud-docs:s053c44118f43"], "status": "REASONED"},
    "tls-docs": {"text": "The hardening guide requires HTTPS on production servers, a redirect of all HTTP traffic to HTTPS, and a Strict-Transport-Security header such as max-age=15552000; includeSubDomains, which the security-header setup check also tests.", "components": ["nextcloud-docs", "nextcloud"], "sources": ["nextcloud-docs:sb433b1a41e05", "nextcloud:sa3df6251b33a"], "status": "REASONED"},
    "proxy-ip": {"text": "getRemoteAddress() reads forwarded_for_headers, default HTTP_X_FORWARDED_FOR, only when REMOTE_ADDR matches trusted_proxies, which defaults to empty; the sample warns a wrong setting lets clients spoof their IP address.", "components": ["nextcloud", "nextcloud-docs"], "sources": ["nextcloud:s94c2bc10b62a", "nextcloud:sd949a1438cc3", "nextcloud-docs:sa78d56172adf"], "status": "REASONED"},
    "proxy-proto": {"text": "getServerProtocol() uses overwriteprotocol when set and overwritecondaddr matches, otherwise X-Forwarded-Proto only from a trusted proxy, otherwise the HTTPS server variable, falling back to http.", "components": ["nextcloud"], "sources": ["nextcloud:s4e0fb1f2dd86", "nextcloud:sf83ffe2bbb85"], "status": "REASONED"},
    "proxy-check": {"text": "The forwarded-for setup check errors when trusted_proxies is empty while an X-Forwarded-Host header arrives, and warns when a request from an address listed individually in trusted_proxies (other than 127.0.0.1) still resolves to that same address.", "components": ["nextcloud", "nextcloud-docs"], "sources": ["nextcloud:s1d045072242e", "nextcloud-docs:sa78d56172adf"], "status": "REASONED"},
    "data-default": {"text": "datadirectory defaults to data/ inside the Nextcloud directory, and the hardening guide highly recommends placing the data directory outside the web root.", "components": ["nextcloud", "nextcloud-docs"], "sources": ["nextcloud:sb2a35880a498", "nextcloud-docs:sc0d785d1970c"], "status": "REASONED"},
    "data-htaccess": {"text": "On Apache the installer writes a data-directory .htaccess with Require all denied, and the root .htaccess answers 404 for build, tests, config, lib, 3rdparty and templates, and for occ, console and dot files other than .well-known.", "components": ["nextcloud"], "sources": ["nextcloud:s3133a4229591", "nextcloud:s7af0d63d8d6e", "nextcloud:sca77378db88f"], "status": "REASONED"},
    "data-nginx": {"text": "The nginx page includes its server block from a separate sample file not reproduced here, and recommends a UNIX socket or TCP such as 127.0.0.1:9000 for the PHP-FPM upstream.", "components": ["nextcloud-docs"], "sources": ["nextcloud-docs:s5d95c65654ff"], "status": "REASONED"},
    "data-check": {"text": "The data-directory setup check fetches .ncdata from the data directory URL and reports the directory as probably reachable when the answer is below 400 and holds the marker # Nextcloud data directory, which the installer writes.", "components": ["nextcloud"], "sources": ["nextcloud:s5a9471a6fe23", "nextcloud:s1f884c97c5d8"], "status": "REASONED"},
    "bf-defaults": {"text": "auth.bruteforce.protection.enabled defaults to true, testing mode defaults to false and skips the waits, max-attempts defaults to 10 with 429 Too Many Requests beyond it, and ratelimit.protection.enabled defaults to true.", "components": ["nextcloud", "nextcloud-docs"], "sources": ["nextcloud:sf0348b4eb6b5", "nextcloud-docs:s18c5a7824a6a"], "status": "REASONED"},
    "bf-throttle": {"text": "The throttler doubles its delay per attempt and throws MaxDelayReached once attempts in 30 minutes exceed max-attempts, which the middleware returns as 429; it keys on the client address, so proxy settings decide whose attempts count.", "components": ["nextcloud", "nextcloud-docs"], "sources": ["nextcloud:s9ab90293f549", "nextcloud:s9b0259a10b65", "nextcloud-docs:s18c5a7824a6a"], "status": "REASONED"},
    "bf-occ": {"text": "occ security:bruteforce:attempts prints bypass-listed, attempts and delay for an address, the bruteforcesettings app manages the exempt allow-list, and the rate limiter keys anonymous requests by address subnet and signed-in ones by account.", "components": ["nextcloud", "nextcloud-docs"], "sources": ["nextcloud:se9f8e76432ea", "nextcloud-docs:s60d8a710ea7f", "nextcloud-docs:s18c5a7824a6a", "nextcloud:s02661c0d6a6c"], "status": "REASONED"},
    "mfa-enforce": {"text": "Enforcement is stored as twofactor_enforced ('true'), twofactor_enforced_groups and twofactor_enforced_excluded_groups; listed enforced groups override the excluded list, and with none everyone outside excluded groups is enforced.", "components": ["nextcloud", "nextcloud-docs"], "sources": ["nextcloud:s1b0c80e83087", "nextcloud-docs:sff65fd8baf5e"], "status": "REASONED"},
    "mfa-occ": {"text": "occ twofactorauth:enforce takes --on, --off, --group and --exclude, and with no option prints the state, for example Two-factor authentication is enforced for all users or Two-factor authentication is not enforced.", "components": ["nextcloud", "nextcloud-docs"], "sources": ["nextcloud:seb66ed73feca", "nextcloud-docs:s9a256ba1be80", "nextcloud-docs:s92f7dc5fc81c"], "status": "REASONED"},
    "token-enforced": {"text": "logClientIn() refuses a non-token password with PasswordLoginForbiddenException when token_auth_enforced is true or the account has two-factor on; token_auth_enforced defaults to false.", "components": ["nextcloud", "nextcloud-docs"], "sources": ["nextcloud:s02b1109873d7", "nextcloud:s07cb5e8184db", "nextcloud-docs:sd098263e79c3"], "status": "REASONED"},
    "token-storage": {"text": "App-password tokens are stored as a SHA-512 hash of the token and the instance secret, and the login password a token carries is encrypted with a per-token RSA public key.", "components": ["nextcloud"], "sources": ["nextcloud:s9cb1172ef337"], "status": "REASONED"},
    "share-enforce": {"text": "With link-password enforcement on, saving a link or mail share without a password fails with Passwords are enforced for link and mail shares; shareapi_enforce_links_password_excluded_groups exempts groups, and default link expiry is 7 days.", "components": ["nextcloud", "nextcloud-docs"], "sources": ["nextcloud:s936466bcafa9", "nextcloud:sc34e44fdcadc", "nextcloud-docs:s061fe4fe2e6a"], "status": "REASONED"},
    "ssrf-local": {"text": "The HTTP client refuses local and private hosts on every request method and redirect unless allow_local_remote_servers is true; the sample text and the code both default it to false, though the sample line shows true.", "components": ["nextcloud"], "sources": ["nextcloud:s3f695774c095", "nextcloud:s95812ab4d2d4", "nextcloud:s8a2ba66e6386"], "status": "REASONED"},
    "debug-default": {"text": "debug defaults to false.", "components": ["nextcloud"], "sources": ["nextcloud:s205fa36e1fd9"], "status": "REASONED"},
    "verify-fpm": {"text": "ss inventories this namespace only; a port 9000 listener beyond loopback is treated as an exposed PHP-FPM, and none or loopback only is the fixed state, since the documented FPM upstream is a UNIX socket or 127.0.0.1:9000.", "components": ["nextcloud-docs"], "sources": ["nextcloud-docs:s5d95c65654ff"], "status": "REASONED", "verify": [1]},
    "verify-status": {"text": "status.php answers JSON with installed without authentication, so installed false over HTTPS is a FINDING and a verified fetch confirms TLS; the same response is checked for Strict-Transport-Security.", "components": ["nextcloud", "nextcloud-docs"], "sources": ["nextcloud:s126d603ce167", "nextcloud-docs:sb433b1a41e05"], "status": "REASONED", "verify": [2]},
    "verify-host": {"text": "A request with an unlisted Host should get the Access through untrusted domain page; a 200 without it means the host was trusted, from a bare * or a set overwritehost, and is a FINDING.", "components": ["nextcloud"], "sources": ["nextcloud:s40b9e9633ff5", "nextcloud:sdc9015b3277e"], "status": "REASONED", "verify": [2]},
    "verify-data": {"text": "GET /data/.ncdata returning the # Nextcloud data directory marker is a FINDING, mirroring the admin overview's own data-directory check; a 403 or 404 is the fixed state.", "components": ["nextcloud"], "sources": ["nextcloud:s5a9471a6fe23", "nextcloud:s1f884c97c5d8"], "status": "REASONED", "verify": [2]},
    "verify-config": {"text": "Nextcloud stores these settings as key => value lines in config.php, so the host check reads twofactor_enforced, token_auth_enforced, the brute-force keys, allow_local_remote_servers, debug and overwritehost, and flags a world-readable file, since config.php holds secret and dbpassword and configfilemode defaults to 0640.", "components": ["nextcloud"], "sources": ["nextcloud:s1b0c80e83087", "nextcloud:s07cb5e8184db", "nextcloud:sf0348b4eb6b5", "nextcloud:s8a2ba66e6386", "nextcloud:s205fa36e1fd9", "nextcloud:sdc9015b3277e", "nextcloud:s5ad91da41641", "nextcloud:s811250e1327e", "nextcloud:s0589d4270645"], "status": "REASONED", "verify": [3]}
  }
}
````
<!-- version-basis:end -->
