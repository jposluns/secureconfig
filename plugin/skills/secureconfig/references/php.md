# PHP and Laravel: TLS and authentication

PHP is a scripting language for building websites and web apps, and Laravel is a framework written in it. This guide helps your AI assistant configure them securely, including a private php-fpm listener, hardened session cookies, password hashing with login rate limiting, production php.ini settings, and debug mode off.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/php.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against PHP native configuration 8.x, PHP production template 8.4 and 8.3, Laravel v13.49.0 and v12.78.0, Laravel documentation 13.x and 12.x, Laravel application skeleton v13.11.0 and v12.12.2, fail2ban 1.1.1, curl manual 7.75.0, and Laravel Fortify source v1.45.0, plus 1 more recorded basis; 3 further sources carry no recorded version. Metadata reviewed 2026-12-26; documentation checked September 2026. The guide records 89 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

PHP normally runs behind a web server (Apache with php-fpm or mod_php, nginx or Caddy with php-fpm), so TLS terminates there: follow [apache.md](apache.md), [nginx.md](nginx.md), or [caddy.md](caddy.md) with a certificate from [free-certificates.md](free-certificates.md). The PHP-specific exposures are the php-fpm FastCGI socket (the PHP manual: "An exposed FastCGI endpoint allows arbitrary code execution"), session cookies that PHP ships without `Secure`, `HttpOnly`, or `SameSite` (all three default off), `APP_DEBUG=true` left on in production, and cURL calls with certificate checks turned off.

**Did you use the Laravel `.env` block from release 1.1.4 or earlier of this guide?** If `docker run --env-file` or systemd `EnvironmentFile=` loaded it, check now: with `--env-file`, Laravel 13 then ran with debug on and answered with its debug page. Laravel 12 was not run: treat it as affected. Docker Compose was not run with this block. See [how to check and repair](#if-you-used-the-earlier-laravel-block).

## 1. Keep php-fpm private

`listen` is mandatory per pool. Prefer a Unix socket when the web server is on the same host; with TCP, list the allowed clients, because `listen.allowed_clients` is unset by default and then accepts any address. In containers, never publish the FPM port on the host.

Do not serve production traffic with PHP's built-in web server (`php -S`). The PHP manual warns that it "is designed to aid application development", "is not intended to be a full-featured web server" and "should not be used on a public network", and that it "runs only one single-threaded process, so PHP applications will stall if a request is blocked." The same page says that as of PHP 7.4.0 it "can be configured to fork multiple workers in order to test code that requires multiple concurrent requests", through the `PHP_CLI_SERVER_WORKERS` environment variable. Setting that variable does not lift the warnings above. Run PHP through php-fpm behind the web server as below.

```ini
; /etc/php/*/fpm/pool.d/www.conf
listen = /run/php/php-fpm.sock        ; access controlled by listen.owner, listen.group, listen.mode (default 0660)
; listen = 127.0.0.1:9000 plus listen.allowed_clients = 127.0.0.1 for the TCP alternative, loopback only
```

## 2. Plain PHP: sessions, passwords, rate limiting

```ini
session.cookie_secure = 1        ; default 0
session.cookie_httponly = 1      ; default 0
session.cookie_samesite = Lax    ; default "" (no attribute); Lax or Strict
session.use_strict_mode = 1      ; default 0; the manual calls enabling it "mandatory for general session security"
```

Call `session_regenerate_id()` after login and on privilege change. Its `delete_old_session` parameter defaults to `false`; the manual advises against destroying the old session immediately (unstable networks, hijack detection), so expire it with a timestamp instead.

Hash with `password_hash($password, PASSWORD_DEFAULT)` (bcrypt at the time of writing; `PASSWORD_ARGON2ID` needs PHP built with Argon2), check with `password_verify()`, and upgrade old hashes when `password_needs_rehash()` says so. `PASSWORD_DEFAULT` is designed to change over time, so store the hash in a column that can grow past 60 bytes (the manual suggests 255).

Guide assessment: the PHP password and session functions cited here provide no login-attempt throttling; this is not a claim about every PHP extension or application.

Guide advice: apply a proxy limiter or a fail2ban jail over a failure log written by the application or proxy, following the authentication-endpoint requirements in [authentication.md](authentication.md). Among the linked proxy guides, [nginx.md, section 4](nginx.md#4-bound-the-expensive-endpoints) documents `limit_req`; [caddy.md, section 4](caddy.md#4-bound-the-expensive-endpoints) states that stock Caddy has no rate limiter, and [apache.md](apache.md) gives no limiter configuration. fail2ban 1.1.1 documents [`filter` and `logpath`](https://github.com/fail2ban/fail2ban/blob/1.1.1/man/jail.conf.5#L187-L200); its [`nginx-limit-req` jail](https://github.com/fail2ban/fail2ban/blob/1.1.1/config/jail.conf#L378-L384) reads the nginx error log and its [filter](https://github.com/fail2ban/fail2ban/blob/1.1.1/config/filter.d/nginx-limit-req.conf#L48-L49) matches limiting or delaying entries. These sources do not establish a filter for this PHP application's login form or its log format.

Guide advice: for plain-PHP MFA, use a TOTP library or an identity layer in front whose policy requires MFA; [mfa.md](mfa.md#identity-layers-and-auth-proxies-open-source) covers identity-layer options and enforcement requirements, but its library list has no PHP TOTP library. No PHP TOTP library is pinned here.

## 3. Laravel

This section covers Laravel 13 (framework v13.49.0, application skeleton v13.11.0) and the latest Laravel 12 release (framework v12.78.0, skeleton v12.12.2), the newest at the time of writing, and says where the two differ. Laravel 13 requires PHP 8.3 or higher. [Laravel 13.x deployment](https://raw.githubusercontent.com/laravel/docs/13.x/deployment.md).

Run the newest release, v12.78.0 or v13.49.0 at the time of writing. In a container, first take [the steps before an ordinary update](docker.md#before-an-ordinary-update). Without one, back up the database and uploads first (not run). After the update, renew or restart each queue worker too, because it [does not notice changed code](https://raw.githubusercontent.com/laravel/docs/13.x/queues.md) while it runs, and [Octane and Reverb](https://raw.githubusercontent.com/laravel/docs/13.x/deployment.md) likewise (not run). v12.77.0 and v13.46.0 are the lowest versions that hold the advisory fixes ([GHSA-4829-mfp9-g3rr](https://github.com/laravel/framework/security/advisories/GHSA-4829-mfp9-g3rr)); the newest two also fix a file validation bypass and the reading of a signed URL's expiry. The file validation fix covers `$request->validate()`, form requests and the `ValidatesRequests` trait, not a direct `Validator::make($request->all(), ...)`, so validate uploads in one of the covered ways. Four of the advisories to know, on authentication, debug mode, a request flood and mail:

- Before v12.68.0 and v13.29.0, the built-in `TokenGuard`, when configured with a standard token-based API guard, could be bypassed on MySQL or MariaDB to sign in as another user without that user's API token. The advisory is rated critical and also names fixes in v11.56.1 and v10.50.4. [GHSA-f9x3-7vq9-cph6](https://github.com/laravel/framework/security/advisories/GHSA-f9x3-7vq9-cph6).
- Before v12.69.0 and v13.30.0, the debug page allowed cross-site scripting when `APP_DEBUG=true`. [GHSA-jh5r-qr3c-85q8](https://github.com/laravel/framework/security/advisories/GHSA-jh5r-qr3c-85q8).
- Before v12.74.0 and v13.38.0, a crafted JSON request from a sender with no login could use up every PHP worker and take the application offline. [GHSA-8h64-cpq2-9h2g](https://github.com/laravel/framework/security/advisories/GHSA-8h64-cpq2-9h2g).
- From v12.0.0 before v12.60.0, and from v13.0.0 through v13.9.0, a sender with no login could, under some conditions, interfere with the mail an application sends to user-supplied addresses. [GHSA-5vg9-5847-vvmq](https://github.com/laravel/framework/security/advisories/GHSA-5vg9-5847-vvmq).

Keep each comment on its own line: some readers, such as `docker run --env-file` and systemd `EnvironmentFile=`, take a comment written after a value as part of the value.

```ini
# .env stays out of source control
APP_ENV=production
# true in production exposes configuration values to end users
APP_DEBUG=false
APP_URL=https://app.example.com
# php artisan key:generate; list old keys in APP_PREVIOUS_KEYS when rotating
APP_KEY=
# config/session.php 'secure' has no default
SESSION_SECURE_COOKIE=true
# default true
SESSION_HTTP_ONLY=true
# default lax; strict for admin-only apps
SESSION_SAME_SITE=lax
```

In the v13.11.0 skeleton, [`config/session.php`](https://github.com/laravel/laravel/blob/v13.11.0/config/session.php) sets `'serialization' => 'json'` and [`config/cache.php`](https://github.com/laravel/laravel/blob/v13.11.0/config/cache.php) sets `'serializable_classes' => false`. The comments in both files tie these settings to gadget chain attacks if `APP_KEY` is leaked. On an existing site, first find code that puts objects in the session or cache. Change code that puts objects in the session. For the cache, change the code, or list its classes in `serializable_classes` instead of `false`. With `json`, the framework reads a session that was stored in PHP's format as empty: expect users to have to sign in again, and everything else in the session, such as a cart, is gone. Switching back does not restore a session that was saved in the meantime. Before you clear the cache, check that its store holds no sessions, locks or data you cannot rebuild. Make the switch on all servers together, rebuild the configuration cache, then clear the cache. Guide advice: keep `json`, and keep `false` or a short list of classes, and look for them in an application created from an older skeleton, because v12.12.2 has neither. At v13.49.0 and v12.78.0 the framework reads a missing `serialization` key as `php`, so session data goes through PHP's unserialize, and with no `serializable_classes` key the cache does not restrict classes. The class setting does not reach the APC and Memcached stores. There it gives no protection. If you rely on it, use the database or DynamoDB store, or Redis without a phpredis serializer.

Behind a proxy, name it in `bootstrap/app.php` (Laravel 13.x and 12.x docs; check the docs for your version) so `url()`, `request()->secure()`, and secure cookies see HTTPS:

```php
->withMiddleware(function (Middleware $middleware): void {
    $middleware->trustProxies(at: ['127.0.0.1', '10.0.0.0/8']);   // list only your proxies: any host in a listed range is trusted; '*' only when the app is unreachable except through the proxy
})
```

The `Middleware` type in this callback needs `use Illuminate\Foundation\Configuration\Middleware;` in `bootstrap/app.php`, the class in laravel/framework [v13.49.0](https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Foundation/Configuration/Middleware.php) and [v12.78.0](https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Foundation/Configuration/Middleware.php). The `laravel/framework` package comes with the app: the skeleton's composer.json requires `"laravel/framework": "^13.17"` at [v13.11.0](https://github.com/laravel/laravel/blob/v13.11.0/composer.json) and `"^12.0"` at [v12.12.2](https://github.com/laravel/laravel/blob/v12.12.2/composer.json). Both constraints also admit releases older than the fixes named in this section, so check the installed version.

These releases fix trusted-proxy handling:

- Before v12.76.0 and v13.46.0, an `X-Forwarded-Prefix` header from a trusted proxy could point generated URLs and password reset links at another host. `TrustHosts` does not detect this. [GHSA-mgcq-m6gm-6rf9](https://github.com/laravel/framework/security/advisories/GHSA-mgcq-m6gm-6rf9), [GHSA-584h-q53v-xhgf](https://github.com/laravel/framework/security/advisories/GHSA-584h-q53v-xhgf). The first advisory also names applications with no proxy configuration on Forge or Vapor hostnames.
- The same two releases stop that header from injecting markup through Vite asset tags. The workaround this advisory gives is to pass `headers` to `trustProxies` that omit `Request::HEADER_X_FORWARDED_PREFIX`. [GHSA-ghf7-h74p-xxrm](https://github.com/laravel/framework/security/advisories/GHSA-ghf7-h74p-xxrm).
- After v13.19.0 and before v13.45.0, trusting `'*'` let a client spoof its IP address through the left-most `X-Forwarded-For` value. The advisory lists no affected 12.x release. Guide assessment: this also weakens the per-IP login limiter below. [GHSA-hr84-34m6-4g4j](https://github.com/laravel/framework/security/advisories/GHSA-hr84-34m6-4g4j). At v13.49.0 and v12.78.0, `'*'` trusts only the address that connects to Laravel. Behind two chained proxies the client address is then the outer proxy's, so list both proxies instead.
- Before v12.73.0 and v13.43.0, an application with no trusted proxies configured, behind a web server that accepts any hostname, could take a visitor for a Forge or Vapor proxy. The visitor could then fake an IP address, get around login throttling and make an insecure request look like HTTPS. [GHSA-559m-v249-7qw2](https://github.com/laravel/framework/security/advisories/GHSA-559m-v249-7qw2).

Force HTTPS in generated URLs with `URL::forceHttps()` (or `URL::forceScheme('https')`) in a service provider's `boot()` method; both are on the `URL` facade in [v13.49.0](https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Support/Facades/URL.php) and [v12.78.0](https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Support/Facades/URL.php). Passwords: `Hash::make()` and `Hash::check()` use bcrypt by default; `HASH_DRIVER=argon2id` switches the driver, `Hash::needsRehash()` indicates whether a hash needs rehashing, and `Hash::check()` rejects hashes made with a different algorithm unless `HASH_VERIFY=false`. Rate-limit the login route in `AppServiceProvider::boot()` and attach it with the `throttle` middleware:

```php
RateLimiter::for('login', fn (Request $request) => Limit::perMinute(5)->by($request->email.$request->ip()));
Route::post('/login', [AuthController::class, 'store'])->middleware('throttle:login');   // attach the limiter to your real login route and handler
```

The first line goes in `AppServiceProvider::boot()` with `use Illuminate\Cache\RateLimiting\Limit;`, `use Illuminate\Http\Request;` and `use Illuminate\Support\Facades\RateLimiter;`, and the second goes in your routes file with `use Illuminate\Support\Facades\Route;`. These classes are in laravel/framework: `Limit` in [v13.49.0](https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Cache/RateLimiting/Limit.php) and [v12.78.0](https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Cache/RateLimiting/Limit.php), `RateLimiter` in [v13.49.0](https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Support/Facades/RateLimiter.php) and [v12.78.0](https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Support/Facades/RateLimiter.php), and `Route` in [v13.49.0](https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Support/Facades/Route.php) and [v12.78.0](https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Support/Facades/Route.php), whose docblock also names `\Illuminate\Http\Request`.

With Fortify, name your limiter in the `fortify.limiters.login` option instead. The 13.x page says Fortify then applies the `throttle` middleware to its login route itself. [Fortify 13.x](https://raw.githubusercontent.com/laravel/docs/13.x/fortify.md).

The 13.x and 12.x starter kits (React, Vue, Svelte, Livewire) authenticate through Laravel Fortify, which throttles login by username plus IP, regenerates the session ID on login, and ships TOTP two-factor authentication with recovery codes: `Features::twoFactorAuthentication(['confirm' => true, 'confirmPassword' => true])` in `config/fortify.php`. Fortify alone (`composer require laravel/fortify`, `php artisan fortify:install`) gives the same backend without views. Laravel Socialite handles OAuth login for Google, GitHub, GitLab, Slack, and others; OpenID Connect providers come through the community Socialite Providers packages. After the callback, apply the allowlist and token checks in [oidc-integration.md](oidc-integration.md), and keep the `redirect` in `config/services.php` on `https://`.

The 13.x starter kits also enable passkeys by default, through `Features::passkeys()` in `config/fortify.php`, so users can sign in with one instead of a password. A passkey sign-in does not ask for a TOTP code: at Fortify v1.45.0, the lowest version the React starter kit accepts, with laravel/passkeys v0.3.1, the passkey login route logs the user in without the two-factor challenge. A passkey can also satisfy the password confirmation that guards the two-factor settings. Guide advice: if your policy requires TOTP on every login, remove the feature; the React, Svelte and Vue kits also need the frontend references removed, or the build fails. Agent Kit, also on the 13.x page, includes no user authentication. [Starter kits 13.x](https://raw.githubusercontent.com/laravel/docs/13.x/starter-kits.md), [Fortify 13.x](https://raw.githubusercontent.com/laravel/docs/13.x/fortify.md).

For Laravel 13.x and 12.x production deployments, never commit the plaintext `.env` file. After supplying the production configuration, build the configuration and route caches as part of deployment. Once configuration is cached, Laravel does not load `.env`; call `env()` only in configuration files and read application settings through `config()`. Rebuild the caches when their inputs change. Configuration ([13.x](https://raw.githubusercontent.com/laravel/docs/13.x/configuration.md), [12.x](https://laravel.com/framework/docs/12.x/configuration)), deployment ([13.x](https://raw.githubusercontent.com/laravel/docs/13.x/deployment.md), [12.x](https://laravel.com/framework/docs/12.x/deployment)).

```bash
php artisan config:cache
php artisan route:cache
```

Restrict accepted hostnames at the web server. Laravel accepts arbitrary `Host` headers by default; enable `TrustHosts` as an additional check. Add this statement inside the existing `withMiddleware` callback, alongside `trustProxies`, and substitute the application's hostname in the anchored regular expression. `subdomains: false` prevents automatic trust of subdomains of the application URL. Trusted hosts ([13.x](https://raw.githubusercontent.com/laravel/docs/13.x/requests.md), [12.x](https://laravel.com/framework/docs/12.x/requests#configuring-trusted-hosts)).

```php
$middleware->trustHosts(at: ['^app\.example\.com$'], subdomains: false);
```

This statement goes inside the same callback, so the `Middleware` `use` line above covers it. Keep the `at` argument: in v12.78.0, `trustHosts()` applies `subdomains` only when `at` is given.

Keep Telescope and Debugbar out of the production installation. Use Telescope's documented local-only installation, including conditional provider registration, so production does not attempt to load an omitted development dependency. Debugbar's maintainer also recommends omitting it from production. Telescope local-only installation ([13.x](https://raw.githubusercontent.com/laravel/docs/13.x/telescope.md), [12.x](https://laravel.com/framework/docs/12.x/telescope#local-only-installation)), [Debugbar](https://github.com/fruitcake/laravel-debugbar).

### If you used the earlier Laravel block

Affected: a `.env` file in the earlier form loaded by `docker run --env-file` or by systemd `EnvironmentFile=`. On a runner, Laravel v13.49.0 with the earlier block and `--env-file` read `APP_DEBUG` as true and answered each page tried with 500 and its debug page, with `APP_KEY` filled in or not. Laravel 12 was not run: treat it as affected. The debug page showed the exception, the file paths of the framework, the Laravel and PHP versions and the visitor's own headers. A canary database password and `APP_KEY` were not on it for that error; another error can show more. Under systemd, with a cache built from that file, `php artisan serve` showed the debug page too. Docker Compose was not run with this block; it stripped the comments in other guides' blocks.

To see whether a container is affected, run this. It prints only the names of the variables whose value begins with `#` or holds a blank and a `#`, never a value. Exit status 1 means affected, 0 means none found, and 2 means it was not checked. A value you meant to look like that is listed too.

```bash
( c=REPLACE_WITH_CONTAINER_NAME
  env=$(docker container inspect -f '{{range .Config.Env}}{{printf "%q\n" .}}{{end}}' "$c") || { echo "NOT CHECKED: docker container inspect failed" >&2; exit 2; }
  printf '%s\n' "$env" | awk '{ i = index($0, "="); v = substr($0, i + 1); if (i && (substr(v, 1, 1) == "#" || index(v, " #") || index(v, "\\t#"))) { print substr($0, 2, i - 2); found = 1 } } END { exit found }' )
```

For a systemd unit, this check reads the file the unit loads, not the running process; `systemctl cat REPLACE_WITH_UNIT_NAME` shows the file on its `EnvironmentFile=` line. The process is not enough: on a runner, the environment of a php-fpm master did not show the variables.

```bash
( f=REPLACE_WITH_ENVIRONMENT_FILE
  sudo test -f "$f" || { echo "NOT CHECKED: $f could not be read" >&2; exit 2; }
  sudo awk '{ i = index($0, "="); k = substr($0, 1, i - 1); v = substr($0, i + 1); sub(/^(\t| )+/, "", k); sub(/(\t| )+$/, "", k); c = substr(k, 1, 1); if (i && c != "#" && c != ";" && (substr(v, 1, 1) == "#" || index(v, " #") || index(v, "\t#"))) { p = (k != ""); for (j = 1; j <= length(k); j++) if (!index("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_0123456789", substr(k, j, 1))) p = 0; print (p ? k : "a line that is not a plain name"); found = 1 } } END { exit found }' "$f" )
```

If you corrected the file earlier, status 0 is not enough: an old process or configuration cache can still have debug on, so take the steps below too.

If the check ended with status 0 and you never corrected the file, stop here. A stranger is anyone not allowed to know the app's keys; on a public site, every visitor is one. A debug page that strangers could open gave away what it showed. If they could reach the app or its database, or you cannot tell, count its keys and passwords as known. Then do the points marked **Reached** too; otherwise leave them out.

First see [what neither part covers](#what-neither-part-covers). Take [Part A](#part-a-the-app-runs-in-a-container) if every part of the app runs in a container, or [Part B](#part-b-the-app-runs-directly-on-a-server) if all run directly on a server.

#### What neither part covers

In these cases, close the public way in to the app at once and keep your own way in to the server. Delete and empty nothing, and get help before you go on:

- **Other apps share its database or Redis, or, without containers, its server.** Close this app's site or route, and the port of that database or Redis to strangers.
- **Some parts run in containers and others directly on the server.** Close every route to each part.
- **A managed platform runs the app.** Take its public address off there, and ask its support.
- **Its only code is on the server, or it keeps its queue, cache or sessions where no step looks.** Close its route.

#### Part A: the app runs in a container

Take [docker.md's closing order](docker.md#the-closing-order) from start to end, also if no stranger could reach the app, but then without its revoking and replacing of keys. These points add what PHP needs, each at its place there. None was run with Laravel, except point 5, in one container.

**Reached:** if a stranger's code may have run on the host itself, pause the containers by that order, then go by what [Part B](#part-b-the-app-runs-directly-on-a-server) says of a host taken over. On the new host, take points 3 to 8 here instead of its steps 5 to 9, with each port on `127.0.0.1` until point 8.

1. **Where it finds every container:** web, queue worker, Horizon, Octane, Reverb and scheduler all count. One with only Redis counts as a database. When it turns off cron jobs, take each host line that runs `artisan`, such as [`schedule:run`](https://raw.githubusercontent.com/laravel/docs/13.x/scheduling.md), too.
2. **Where it copies out the data:** take `storage/app`, any other folder with uploads, a database file with the files beside it, and each `.env`, which may hold the only `APP_KEY`. Start no second container of the app: a planted cache entry or waiting job can run there. Look at the copied files instead, with the database's own check.
3. **Before the first new start:**
   - **The file that each part reads:** correct `own.env`, or what the Compose file names, and any mounted `.env`. Put in the `APP_KEY` if only the old container's `.env` held it. Take the comment out of each value that the check above named, and set `APP_DEBUG=false`.
   - **The old configuration cache:** move `bootstrap/cache/config.php` out of any mounted folder.
   - **Data only in the old container:** mount a copy of the uploads at `storage/app`. Give a database file, with those beside it, its own folder, and name the new path in `DB_DATABASE`. If PHP runs as `www-data`, `docker run --rm --entrypoint id IMAGE_ID www-data` prints the owner's numbers for `sudo chown -R` on the copies.
   - **Reached, files:** take code from your source. Bring only uploads and the database file into a new folder or volume, and no `.htaccess`, `.php`, `.phtml` or `.phar` file. With Compose, first give each of the app's volumes without a name a new name, not the database's. If the whole `storage` folder is mounted, make the empty folders `framework/views`, `framework/sessions` and `framework/cache/data` in it.
   - **Reached, cache and sessions:** in the database that the new app will use, once it is copied, empty the tables `cache`, `sessions` and `password_reset_tokens`. If it uses Redis, make a new, empty one with another name, a new volume, a password and no open port. Then correct each part's `REDIS_` settings, and take the old one off the app's networks once it is copied.
   - **Reached, credentials:** set a new password for the app's role in the database itself. Put it, also in `DB_URL`, and new provider keys and a new value for every other secret, such as `REVERB_APP_SECRET` or `JWT_SECRET`, into each file. `echo "base64:$(openssl rand -base64 32)"` prints a new `APP_KEY`. If the app may hold encrypted data, such as Fortify's two-factor secrets, list the old key in [`APP_PREVIOUS_KEYS`](https://laravel.com/php/docs/13.x/encryption#gracefully-rotating-encryption-keys), which keeps it for this start.
4. **First start the web part alone,** because a planted job runs once a worker does. If one container runs all parts, give it only the web command. With Compose, name only the web service, and first see what its `depends_on` starts. Keep the project's name with `-p`, or Compose can make a new, empty database.
5. **Then clear the old cache:** run `docker exec -w REPLACE_WITH_APP_DIR REPLACE_WITH_CONTAINER_NAME php artisan config:clear`, then `docker restart REPLACE_WITH_CONTAINER_NAME`. On the runner, a new container that got an old cache showed the debug page until then.
6. **Then check it:** the check above ends with status 0. This one prints `no cache file` (`cache file present` where the start command builds it), then a line ending in `false`:

```bash
( c=REPLACE_WITH_CONTAINER_NAME
  docker exec -w REPLACE_WITH_APP_DIR "$c" sh -c 'test -f artisan || { echo "NOT CHECKED: no artisan here" >&2; exit 2; }; if [ -e "${APP_CONFIG_CACHE:-bootstrap/cache/config.php}" ]; then echo "cache file present"; else echo "no cache file"; fi'
  docker exec -w REPLACE_WITH_APP_DIR "$c" php artisan config:show app.debug )
```

7. **Reached: before you open the route:**
   - **Users:** set new passwords on known accounts, your own first, with `docker exec -it -e XDG_CONFIG_HOME=/tmp`, `php artisan tinker` and `Hash::make`, and look there for a changed e-mail address, two-factor setting or passkey. Remove accounts that neither you nor a real user made, and check who has admin rights. Empty `remember_token` in `users` and delete the [API tokens](https://raw.githubusercontent.com/laravel/docs/13.x/sanctum.md).
   - **Queues:** in the web container, run [`php artisan queue:clear`](https://raw.githubusercontent.com/laravel/docs/13.x/queues.md), or with Horizon [`horizon:clear`](https://raw.githubusercontent.com/laravel/docs/13.x/horizon.md), with `--force`, connection and `--queue=`, for each queue, then `queue:flush` for failed jobs. Your own waiting jobs go too.
   - **A listed old key still works.** Copy the database again, and have each encrypted value saved anew. Then take the old key out, make the container anew and repeat points 5 and 6. Keep the old key with the copies until all of it has been read with the new one.
8. **Then start the other parts,** or make the one container anew with its full command, each with points 5 and 6. Turn a service on again only once it starts the new container. Open the route as the order says, and turn the cron line on last.

#### Part B: the app runs directly on a server

For PHP-FPM, mod_php, systemd units or Supervisor, on a server that only this app uses. None of it was run, except what step 7 names.

**Reached: first close the site as step 1 says. Then ask: could a stranger's code have run on the server?** Signs are a new or changed `.php`, `.phtml` or `.phar` file (Laravel itself writes `.php` files in `storage/framework/views` and `bootstrap/cache`), process, cron line or database role that you cannot explain, a `.htaccess` file among the uploads, or a port of its database or Redis that strangers could reach. If you find one, or cannot rule it out, **the whole host counts as taken over.** Do not repair it:

- **Close it** in the provider's firewall, in and out, except SSH from your own address. Keep the provider's console as a second way in.
- **Copy to another machine** a database dump, the uploads and each settings file, and look at them there.
- **Revoke and replace every key that lay on it,** the TLS key and its certificate too. Keep a backup key that old backups need.
- **Build a new server,** with its site off and no part of the app started, from your source and that data, with no `.htaccess`, `.php`, `.phtml` or `.phar` file, unit, cron line or unknown database role from the old one. Do steps 5 to 9 there before it opens.
- **Keep the old server** offline, not deleted, until your data is seen on the new one.

Otherwise:

1. **Close the site.** Turn it off in the web server, reload that, and close every proxy or tunnel route to the app. If the app itself opens a port to others, close that port in the provider's firewall too. **Reached:** close an open port of its database or Redis in the provider's firewall. Leave SSH as it is.
2. **Turn off what starts parts,** and write each down. Put `#` before each cron line that runs `artisan`, such as [the scheduler's](https://raw.githubusercontent.com/laravel/docs/13.x/scheduling.md), and stop deploy tools. For a timer, path or socket, run `sudo systemctl disable --now` with its name and ending.
3. **Stop every part:** web, queue worker, Horizon, Octane, Reverb and scheduler. Leave the database and Redis running. If no stranger could reach the app, let a running scheduled task end first.
   - **A unit:** write down the file that `systemctl cat REPLACE_WITH_UNIT_NAME` shows, and its `EnvironmentFile=`. Then run `sudo systemctl disable --now REPLACE_WITH_UNIT_NAME`.
   - **A [Supervisor](https://github.com/Supervisor/supervisor/blob/4.3.0/docs/running.rst) program:** run `sudo supervisorctl stop "REPLACE_WITH_PROGRAM:*"`. Set `autostart=false` in its file, then run `sudo supervisorctl reread` and `sudo supervisorctl update`.
   - **PHP-FPM, or with mod_php the web server:** run `sudo systemctl stop` with its unit name.
   - **Look with `pgrep -af artisan`** until none is left. If one does not end, run `sudo kill` with its number.
   - **Reached:** revoke the app's provider keys.
4. **Copy** into a new folder that only you can open, outside the site, and onto another machine.
   - **Take** `storage/app`, any other folder with uploads, a database file with the files beside it, and each `.env` or `EnvironmentFile=`, which may hold the only `APP_KEY`.
   - **Dump a separate database** with its own tool. For Redis, run `SAVE` in `redis-cli` and copy its file.
   - **Go on only** when nothing failed and you have seen your data in the copies.
5. **Correct the file that each part reads.** Take the comment out of each value that the check above named, and set `APP_DEBUG=false`.
   - **Delete the old configuration cache:** `bootstrap/cache/config.php` in the app folder, or the file that `APP_CONFIG_CACHE` names. **Reached:** delete every other `.php` file in `bootstrap/cache` and `storage/framework/views` too. Laravel works without them and writes anew those it needs.
   - **If a unit or Supervisor program itself opens the app's port,** let it listen on `127.0.0.1` only. After a change to its file, run `sudo systemctl daemon-reload`, or `reread` and `update`.
6. **Reached: before any part starts:**
   - **Cache and sessions:** a planted entry can run code. Empty the tables `cache`, `sessions` and `password_reset_tokens`, the folders `storage/framework/cache/data` and `storage/framework/sessions`, and Redis, if used, with `FLUSHALL`, then `SAVE`, in `redis-cli`.
   - **Passwords:** for Redis, set a new one in its configuration file and restart it. Set a new one for the app's database role and end its old sessions. For PostgreSQL, in `sudo -u postgres psql`: `\password REPLACE_WITH_ROLE`, then `SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE usename = 'REPLACE_WITH_ROLE' AND pid <> pg_backend_pid();`. Put both into each file, also in `DB_URL`.
   - **Keys:** put new provider keys and a new value for every other secret, such as `REVERB_APP_SECRET` or `JWT_SECRET`, into each file, and the new `APP_KEY` that `echo "base64:$(openssl rand -base64 32)"` prints. If the app may hold encrypted data, such as Fortify's two-factor secrets, list the old key in [`APP_PREVIOUS_KEYS`](https://laravel.com/php/docs/13.x/encryption#gracefully-rotating-encryption-keys).
7. **Start the web part alone,** because a planted job runs once a worker does: `sudo systemctl start` or `sudo supervisorctl start` with its name from step 3. If systemd no longer finds a unit, first run `sudo systemctl link` with the file from step 3. The site stays off. Then check each part's file:
   - **The check above** ends with status 0.
   - **This command** prints a line that ends in `false`: `sudo systemd-run --wait --pipe -p User=REPLACE_WITH_USER -p WorkingDirectory=REPLACE_WITH_APP_DIR -p EnvironmentFile=REPLACE_WITH_ENVIRONMENT_FILE php artisan config:show app.debug`. For a plain `.env`, leave the last option out. On the runner, only `systemd-run -p EnvironmentFile=` was used, for `config:cache`.
8. **Reached: while the site is off,** run each `artisan` command in the form of step 7:
   - **Users:** set new passwords on known accounts, your own first, with `php artisan tinker` and `Hash::make` (`--pty` in place of `--pipe`, and `-p Environment=XDG_CONFIG_HOME=/tmp -p PrivateTmp=yes`), and look there for a changed e-mail address, two-factor setting or passkey. Remove accounts that neither you nor a real user made, and check who has admin rights. Empty `remember_token` in `users` and delete the [API tokens](https://raw.githubusercontent.com/laravel/docs/13.x/sanctum.md).
   - **Queues:** run [`queue:clear`](https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Queue/Console/ClearCommand.php), or with Horizon [`horizon:clear`](https://github.com/laravel/horizon/blob/v5.52.0/src/Console/ClearCommand.php), with `--force`, connection and `--queue=`, for each queue, then `queue:flush` for failed jobs. Your own waiting jobs go too.
   - **A listed old key still works.** Copy the database again, and have each encrypted value saved anew. Then take the old key out, restart the web part and check again. Keep the old key with the copies until all of it has been read with the new one.
9. **Start the other parts, then open.** If the app had a configuration cache, build it only now, in the form of step 7, and check again. Then run `sudo systemctl enable --now` for each unit. For Supervisor, set `autostart=true` and run `reread` and `update`. Turn on what you wrote down and know as yours, and the site last. If the app itself had the open port, put a web server in front of it. From another machine, over IPv4 and IPv6, only the site and your SSH may answer.

## 4. Client-side TLS discipline

```php
curl_setopt($ch, CURLOPT_SSL_VERIFYPEER, true);                     // the default; never set false
curl_setopt($ch, CURLOPT_SSL_VERIFYHOST, 2);                        // the default; keep 2 in production
curl_setopt($ch, CURLOPT_CAINFO, '/etc/ssl/certs/internal-ca.pem'); // internal CA instead of disabling checks
```

These calls use PHP's curl extension, which is not a Composer package and needs no `use` line. The Installation section of php.net's [cURL installation page](https://www.php.net/manual/en/curl.installation.php) gives a build flag for compiling PHP, `--with-curl[=DIR]`, not an install command.

## 5. php.ini production error and banner hardening

These settings target PHP 8.x. Defaults below mean PHP's built-in defaults; distribution packages, templates, and deployment overrides can differ. Configure the `php.ini` used by the web SAPI, then reload the relevant service. This is the plain-PHP counterpart to Laravel's `APP_DEBUG=false`.

```ini
display_errors = Off          ; built-in default On
display_startup_errors = Off  ; default On since PHP 8.0.0; previously Off
log_errors = On               ; built-in default Off
error_log = /var/log/php/app-error.log
error_reporting = E_ALL       ; built-in default since PHP 8.0.0
expose_php = Off              ; built-in default On
```

`error_reporting` selects which diagnostics PHP reports; it does not decide whether they reach the HTTP response. Keep reporting enabled while directing errors into protected logs. Pre-create the example log destination outside the document root, make it writable by the PHP worker identity, restrict access to that identity and authorized operators, and arrange rotation. An unset `error_log` uses the SAPI's logger. Configure error display before requests execute; an `ini_set()` inside a script cannot protect against a fatal error that prevents that statement from running. [PHP error configuration](https://www.php.net/manual/en/errorfunc.configuration.php).

Use the bundled `php.ini-production` as a starting point, then review its actual settings. For example, PHP 8.4's template disables both display settings and enables logging, but uses `E_ALL & ~E_DEPRECATED` and leaves `expose_php` enabled. The explicit settings above retain all diagnostic levels in logs and disable PHP's banner. [PHP 8.4 production template](https://raw.githubusercontent.com/php/php-src/d313ad6098430f4e61f0121a9e7ab392d195e4e4/php.ini-production).

`expose_php=Off` suppresses PHP's own `X-Powered-By: PHP/...` header. It does not remove headers added elsewhere or make the application unidentifiable. [Hiding PHP](https://www.php.net/manual/en/security.hiding.php).

## 6. Code execution, inclusion, and upload-directory surface

For PHP 8.x, consider an application-tested `disable_functions` list only where these process-launching functions are unnecessary. Its default is an empty list. It affects internal functions only; since PHP 8.0, disabling a function removes its definition and allows userland to redefine that name. This reduces available functionality but is not a security boundary. [PHP core directives](https://www.php.net/manual/en/ini.core.php#ini.disable-functions).

The first two settings below are conditional on application compatibility. Retain the third setting:

```ini
disable_functions = exec,system,passthru,shell_exec,proc_open,popen
allow_url_fopen = Off
allow_url_include = Off
```

`allow_url_fopen` defaults to On and enables URL-aware file wrappers; disable it where unnecessary. `allow_url_include` defaults to Off and has been deprecated since PHP 7.4. It governs URL-wrapper use by `include`, `include_once`, `require`, and `require_once`, and requires `allow_url_fopen` to be enabled. These switches are not a general network-egress policy. [Filesystem and streams configuration](https://www.php.net/manual/en/filesystem.configuration.php).

`open_basedir` defaults to NULL, with no directory restriction. If used, allow every required application, dependency, session, and temporary directory, and test the result. It disables the realpath cache and is an additional restriction, not filesystem isolation. PHP 8.3 additionally rejects `..` components when changing this setting at runtime. Retain operating-system permissions and application isolation. [PHP core directives](https://www.php.net/manual/en/ini.core.php#ini.open-basedir).

In the FPM pool configuration, restrict the main script extensions:

```ini
security.limit_extensions = .php
```

The PHP 8.x FPM default is `.php .phar`. Restricting it to `.php` still permits an uploaded `.php` file if the web server sends that file to FPM. [FPM configuration](https://www.php.net/manual/en/install.fpm.configuration.php).

Never execute PHP from upload or other writable data directories. Store such data outside the document root where possible, and enforce the exclusion in the actual web-server handler mappings. Any publicly served upload directory must serve permitted content without dispatching it to PHP; include aliases and symbolic links in that review. Keep executable application code separate from writable data. See [apache.md](apache.md), [nginx.md](nginx.md), and [caddy.md](caddy.md).

For Laravel 13.x and 12.x, the default local disk uses `storage/app/private`; the public disk uses `storage/app/public` and can be exposed through `public/storage`. That public link does not itself prevent PHP execution: the web-server rules must cover it. Laravel file storage ([13.x](https://raw.githubusercontent.com/laravel/docs/13.x/filesystem.md), [12.x](https://laravel.com/framework/docs/12.x/filesystem)).

The 13.x storage page warns never to derive the filename argument of `storeAs` or `putFileAs` from user input: a name such as `shell.php` could be executed as PHP if the file is web-accessible. Use `hashName()` or a generated identifier. The 13.x deployment page's nginx example returns 404 for `.php` paths other than `index.php`; the 12.x example has no such rule. [Storage 13.x](https://raw.githubusercontent.com/laravel/docs/13.x/filesystem.md), [deployment 13.x](https://raw.githubusercontent.com/laravel/docs/13.x/deployment.md).

Temporary signed URLs had these flaws in older Laravel releases:

- Before v12.67.0 and v13.26.0, a signed read URL for a private local file could be replayed as a `PUT` upload that overwrites files. [GHSA-gvpq-g4gw-8p4x](https://github.com/laravel/framework/security/advisories/GHSA-gvpq-g4gw-8p4x).
- Before v12.61.1 and v13.12.0, expired temporary URLs of the local filesystem driver could stay valid. [GHSA-crmm-hgp2-wgrp](https://github.com/laravel/framework/security/advisories/GHSA-crmm-hgp2-wgrp).
- Before v12.72.0 and v13.41.0, there were two more ways to get past the expiry of a signed URL. [GHSA-6rv8-qj5v-p8ch](https://github.com/laravel/framework/security/advisories/GHSA-6rv8-qj5v-p8ch), [GHSA-v5ch-g375-82r6](https://github.com/laravel/framework/security/advisories/GHSA-v5ch-g375-82r6).

## 7. Upload and request limits

Set finite limits appropriate to the application and test legitimate requests near each limit. The following retains PHP 8.x's built-in size, count, memory, and execution defaults, while explicitly choosing 60 seconds for input parsing:

```ini
upload_max_filesize = 2M
post_max_size = 8M
max_file_uploads = 20
memory_limit = 128M
max_input_vars = 1000
max_execution_time = 30
max_input_time = 60
```

`upload_max_filesize` limits each uploaded file; `post_max_size` limits the complete POST body and must exceed it, allowing room for other fields and multipart overhead. A count limit of 20 does not mean twenty maximum-sized files fit into an 8M request. If POST data exceeds `post_max_size`, PHP leaves `$_POST` and `$_FILES` empty; handle that condition as a rejected request. `memory_limit` bounds a script's allocation and should generally exceed `post_max_size`; `-1` removes that memory limit. [PHP core directives](https://www.php.net/manual/en/ini.core.php).

`max_input_vars=1000` applies separately to GET, POST, and COOKIE input; excess variables generate a warning and are truncated. It is not a general JSON-body limit. `max_execution_time` defaults to 30 seconds for web execution and 0 for CLI. It is not a portable wall-clock deadline: accounting depends on the platform and build and can exclude I/O waits. The built-in `max_input_time` default is `-1`, meaning use `max_execution_time`; 0 permits unlimited input-parsing time. The production template sets it to 60. [PHP execution and input limits](https://www.php.net/manual/en/info.configuration.php), [production template](https://raw.githubusercontent.com/php/php-src/d313ad6098430f4e61f0121a9e7ab392d195e4e4/php.ini-production).

Uploads also consume input-processing time. Test slow and multiple-file uploads, and coordinate these values with the web server's request-size and timeout limits. These settings bound individual requests; they do not replace capacity limits or rate limiting. [PHP upload pitfalls](https://www.php.net/manual/en/features.file-upload.common-pitfalls.php).

For FPM, choose a finite request termination limit. This example uses 60 seconds as an application policy, not a vendor default:

```ini
; FPM pool configuration, not php.ini
request_terminate_timeout = 60s
request_terminate_timeout_track_finished = yes
```

`request_terminate_timeout` defaults to 0, disabled, and kills the worker when the request exceeds the limit. Ordinarily it stops applying after `fastcgi_finish_request()` or during shutdown processing; `request_terminate_timeout_track_finished=yes`, default no, extends it to those phases. Test applications that perform work after sending the response. [FPM configuration](https://www.php.net/manual/en/install.fpm.configuration.php).

## 8. Session storage and lifetime beyond cookie flags

These settings govern PHP 8.x native sessions. Laravel's session subsystem uses `config/session.php`; do not assume native PHP session directives configure Laravel's session storage or lifetime.

```ini
session.gc_maxlifetime = 1440
session.cookie_lifetime = 0
session.use_only_cookies = 1
session.save_path = "/var/lib/php/app-sessions"
```

The first three values retain PHP's built-in defaults. `session.gc_maxlifetime` makes session data eligible for collection after 1440 seconds, 24 minutes. `session.cookie_lifetime=0` creates a browser-session cookie. `session.use_only_cookies=1` keeps session IDs out of GET and POST parameters; retain it. Disabling it is deprecated from PHP 8.4. [Session configuration](https://www.php.net/manual/en/session.configuration.php).

Garbage collection is probabilistic by default and is not an authentication-expiry guarantee. Enforce idle and absolute expiry using application timestamps, and arrange reliable cleanup of expired storage. Applications sharing a save location can have their data removed according to another application's shorter collection lifetime. [Session security](https://www.php.net/manual/en/session.security.ini.php), [session configuration](https://www.php.net/manual/en/session.configuration.php).

For the default `files` save handler, pre-create a private directory outside the document root for each application, writable by its PHP identity. A directory mode of 0700 is appropriate for a dedicated runtime account; session files default to 0600. Separate untrusted applications by runtime identity as well as path. Avoid a shared, world-readable session directory. [Session configuration](https://www.php.net/manual/en/session.configuration.php#ini.session.save-path).

PHP 8.x's built-in `session.sid_length` and `session.sid_bits_per_character` defaults are 32 and 4. Changing either away from its default is deprecated from PHP 8.4. Do not add new tuning overrides on those versions. Older templates differ: PHP 8.3's production template sets 26 and 5, so review inherited configuration during upgrades. [Session configuration](https://www.php.net/manual/en/session.configuration.php), [PHP 8.3 production template](https://raw.githubusercontent.com/php/php-src/b94f9f68a610e0fca5f2fea5bfa7c7d6d3d5a847/php.ini-production).

## Verify

**REASONED: deployment checks have not been demonstrated.** The authoring environment has no PHP or PHP-FPM runtime, no Docker or Podman, and no supplied PHP/Laravel deployment. The listener, TLS, cookie, authentication, banner, and error-disclosure checks require a real deployment. Expected outcomes are REASONED from the cited PHP, Laravel, curl manual, and fronting-server documentation.

REASONED: paste and probe guidance. A live PHP deployment stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. The listener, TLS and cookie comparisons also need a deployed FPM listener and HTTPS application, which were unavailable. Exposed listener: `ss -tlnp` shows a wildcard FPM TCP bind; fixed listener: `ss -xlnp` shows a Unix socket or `ss -tlnp` shows `127.0.0.1:9000`, per the guide's cited PHP FPM configuration (`listen`, `listen.allowed_clients`, `listen.owner`) (PHP 8.x). Exposed TLS: the listener block first prints no headers and `exit=60`, the cited certificate failure marker; the backend-dependent `err=` wording names the certificate failure. Fixed TLS: the first request prints response headers and `exit=0` without `-k`; that success marker is REASONED, not stated in the cited exit-code passages. The exit-code distinction follows the curl manual, exit codes 6, 7, 28 and 60 and the `exitcode` and `errormsg` write-out variables (added in curl 7.75.0) (checked October 2026) entry. The Laravel 12.x deployment (nginx example, `APP_DEBUG`) and PHP cURL constants (`CURLOPT_SSL_VERIFYPEER`, `CURLOPT_SSL_VERIFYHOST`, `CURLOPT_CAINFO`) entries back the settings in sections 3 and 4; they do not establish this probe's outcomes. A lack of headers also appears on a DNS failure (`exit=6`), a refused connection (`exit=7`), a timeout (`exit=28`) or plain HTTP on 443, so on its own it does not show a certificate failure. Exposed cookie: `Set-Cookie` omits one of Secure, HttpOnly or SameSite; fixed cookie: `Set-Cookie` includes all three, per the guide's cited PHP session runtime configuration (PHP 8.x) and Laravel 12.x `config/session.php` defaults entries. All five Verify Bash blocks passed `bash -n` and ShellCheck 0.11.0 with no output. Stubbed URL blocks printed `substitute the full HTTPS URL inside the quotes above; not probing` or `substitute the full HTTPS fixture URL inside the quotes above; not probing` for their placeholders; dummy HTTPS URLs reached `curl-stub`. With `bash -u`, empty and extra values and a missing `set --` line printed `substitute the full HTTPS URL inside the quotes above; not probing` or `substitute the full HTTPS fixture URL inside the quotes above; not probing`, `the set -- line needs exactly 1 value; not probing`, and `paste the whole block, including its set -- line; not probing`, respectively. Local marking review (October 2026, Bash 5.3.9, ShellCheck 0.11.0): the listener block passed `bash -n` and ShellCheck with empty stdout/stderr and status 0. Each Bash -u trial used scratch `ss`, `curl` and `grep` stubs; all had empty stderr and real process status 0. The bash -n, ShellCheck and stub runs recorded here covered all five Bash blocks in earlier forms, in which the listener, route, banner and body blocks left the subshell with status 0 after a guard refusal; no recorded run covered the later form that ended those four blocks with `) || echo "block exit $?"`, which kept status 0 when a block was pasted whole. The current form of all five blocks, which reports each block's result in its exit status under CONTRIBUTING.md rule 6, is covered by the project's gate suite, which runs bash -n and ShellCheck 0.11.0 over every block, and the listener block's form before its non-ASCII URL refusal is also covered by the stub runs recorded later in this paragraph. Exact stdout of the earlier form follows, with `\n` denoting each printed line feed; the earlier form printed no `block exit` line.  Placeholder: `ss-stub:-xlnp\nsubstitute the full HTTPS URL inside the quotes above; not probing\n` (no curl calls).  Empty value: `ss-stub:-xlnp\nsubstitute the full HTTPS URL inside the quotes above; not probing\n` (no curl calls).  Missing set line: `ss-stub:-xlnp\npaste the whole block, including its set -- line; not probing\n` (no curl calls).  Wrong marker: `ss-stub:-xlnp\npaste the whole block, including its set -- line; not probing\n` (no curl calls).  Extra value: `ss-stub:-xlnp\nthe set -- line needs exactly 1 value; not probing\n` (no curl calls).  Option-like value: `ss-stub:-xlnp\nuse a URL, not an option; not probing\n` (no curl calls).  Spaced URL: `ss-stub:-xlnp\nremove whitespace from the URL; not probing\n` (no curl calls).  The http:// URL: `ss-stub:-xlnp\nuse an https:// URL; not probing\n` (no curl calls).  Bare host: `ss-stub:-xlnp\nuse an https:// URL; not probing\n` (no curl calls).  Certificate with cookie present: `ss-stub:-xlnp\nhttp=000 exit=60 err=SSL certificate problem: unable to get local issuer certificate\nSet-Cookie: session=x; Secure; HttpOnly; SameSite=Lax\n`.  Certificate with cookie missing: `ss-stub:-xlnp\nhttp=000 exit=60 err=SSL certificate problem: unable to get local issuer certificate\n`.  DNS with cookie present: `ss-stub:-xlnp\nhttp=000 exit=6 err=Could not resolve host\nSet-Cookie: session=x; Secure; HttpOnly; SameSite=Lax\n`.  DNS with cookie missing: `ss-stub:-xlnp\nhttp=000 exit=6 err=Could not resolve host\n`.  Refusal with cookie present: `ss-stub:-xlnp\nhttp=000 exit=7 err=Failed to connect\nSet-Cookie: session=x; Secure; HttpOnly; SameSite=Lax\n`.  Refusal with cookie missing: `ss-stub:-xlnp\nhttp=000 exit=7 err=Failed to connect\n`.  Timeout with cookie present: `ss-stub:-xlnp\nhttp=000 exit=28 err=Operation timed out\nSet-Cookie: session=x; Secure; HttpOnly; SameSite=Lax\n`.  Timeout with cookie missing: `ss-stub:-xlnp\nhttp=000 exit=28 err=Operation timed out\n`.  Success with cookie present: `ss-stub:-xlnp\nHTTP/2 200\nhttp=200 exit=0 err=\nSet-Cookie: session=x; Secure; HttpOnly; SameSite=Lax\n`.  Success with cookie missing: `ss-stub:-xlnp\nHTTP/2 200\nhttp=200 exit=0 err=\n`.  Success with a trailing slash and cookie present: `ss-stub:-xlnp\nHTTP/2 200\nhttp=200 exit=0 err=\nSet-Cookie: session=x; Secure; HttpOnly; SameSite=Lax\n`. In each curl-stub trial, the two calls were to `https://example.test/base` and `https://example.test/base/login`; the trailing-slash trial used `https://example.test/base/` then `https://example.test/base/login`. No request reached a network. No live outcome was observed. Paste each guarded block whole. Substitute a full HTTPS URL inside the single quotes on its `set --` line; use a URL without a literal apostrophe or embedded credentials. Supply the application's base URL; the cookie request appends `/login`, and no output from it is inconclusive. The `exitcode` and `errormsg` write-out variables require curl 7.75.0 or later per the curl manual, exit codes 6, 7, 28 and 60 and the `exitcode` and `errormsg` write-out variables (added in curl 7.75.0) (checked October 2026) entry. Each block records every classified result and every failed command as it runs and exits once: 0 for a pass or a result it leaves unclassified, 1 for a finding, 2 for a guard refusal and 3 for a failed command or an inconclusive result, a finding outranking an inconclusive result. In the listener block a missing `ss` refuses only the listener part: the block prints `ss is not installed here; not listing sockets`, still runs the HTTPS and cookie requests, and exits 2 only when they found nothing and were not inconclusive. Stub runs (October 2026, Bash 5.3.9, scratch `ss` and `curl` stubs, no network, under an inherited `readonly` variable, `declare -i` variable and `set -e`) covered the listener block in an earlier form. That form's `block exit` line named the listener list, the HTTPS response headers and the Set-Cookie lines even when they were not printed, and called a Set-Cookie line without all three attributes unclassified. The listener block's form before the December 2026 closing-line change is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes, and its form before its non-ASCII URL refusal by stub runs under the same conditions, which exited 0 with `ss` and both stubbed requests passing, 3 with `ss` failing, and 2 with `ss` missing. With `ss` missing, a stubbed certificate failure (`exit=60`) gave 1, a stubbed refused connection gave 3 and the unsubstituted placeholder gave 2; with `ss` passing, a lone `Set-Cookie: x=y` gave 1, and a session cookie carrying all three attributes beside a cookie carrying none gave 0. Stub runs on 2026-12-18 (Bash, scratch logging `ss` and `curl` stubs, no network, a stub URL on the `set --` line) covered the form before the closing-line change, whose `block exit` line named the listener list even when `ss -xlnp` failed, and then the current form. Both forms exited 0 with `ss` and both stubbed requests passing, 3 with `ss` failing, 2 with `ss` missing and 3 with either request failing; no run covered `ss` failing beside a refused URL. Unless a guard ends the block early, each block ends with a `block exit` line that gives its status and names the output it leaves for the reader to judge; the listener block's `ss` check and URL guard refuse only their own part, so that block still prints the line. That line names the listener list only when `ss` succeeded, and any HTTPS response headers and Set-Cookie lines printed above only when the URL part sent its requests, and it says that, besides failed commands, the block classified only the first request's `exit=60` check and whether at least one login Set-Cookie line carries all three attributes. In the listener block `exit=60` from the first request is a finding and any other nonzero exit is inconclusive; the cookie request is inconclusive when it fails or prints no `Set-Cookie` line, and a finding when no `Set-Cookie` line carries all of Secure, HttpOnly and SameSite.

REASONED: protected-route comparison. A live PHP deployment stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available; no protected route or authorized session was available. Exposed: the same route returns protected content anonymously; fixed: it returns that content only to an authorized session and denies or redirects an anonymous request to login. Per the guide's cited Laravel 12.x Fortify and Laravel 12.x starter kits (Fortify, two-factor, rate limiting) entries. The route block passed `bash -n` and ShellCheck 0.11.0 with no output. Its scratch `bash` curl-stub run printed the placeholder guard; a dummy HTTPS URL reached `curl-stub`; `bash -u` empty, extra and missing-`set --` trials printed the substitute, exactly-one-value and paste-whole-block messages. The bash -n, ShellCheck and stub runs recorded here covered the route block in an earlier form, whose guard refusals left the subshell with status 0. Its current form exits 0 for a 401 or 403, 3 for a failed request or a status other than 401, 403, 2xx or 3xx, and 0 for a 2xx or 3xx, which it leaves for the reader to judge; that form is covered by the project's gate suite, which runs bash -n and ShellCheck 0.11.0 over every block. No route response was observed. For the protected-route check, confirm the same route returns the expected protected content to an authorized session. In an isolated exposed-state test, removing the authentication requirement must make that content accessible anonymously; restoring it must produce the documented denial or login redirect. A missing route or an unrelated error is not evidence of authentication.

REASONED: following block; FPM listener, HTTPS and cookie inspection. The guide records no PHP/PHP-FPM runtime, container runtime or supplied deployment; expectations follow its cited PHP and Laravel documentation and, for the TLS status, the curl manual entry, not a recorded run.

```bash
(                                       # the whole block in one subshell, so one exit status covers every part of it
  set +e                                # errexit off here, so a part that ends nonzero is folded into the status below instead of ending the block
  set -- 0                              # the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 2 (ss is missing or the URL part refused its input), which outranks 0
  if command -v ss >/dev/null; then
    if ss -xlnp; then   # read every listener; php-fpm: Unix socket; with TCP, ss -tlnp shows 127.0.0.1:9000 only
      set -- "$1" listed                # the 2nd value says whether ss succeeded, so the last line names the listener list only when ss printed it
    else
      echo "ss -xlnp failed; inconclusive"; set -- 3 unlisted
    fi
  else
    echo "ss is not installed here; not listing sockets"; set -- 2 unlisted
  fi
  (
    set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_HTTPS_URL'
    [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
    shift
    [ "$#" -eq 1 ] || { echo "the set -- line needs exactly 1 value; not probing"; exit 2; }
    case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
      a) ;;
      n) echo "the URL holds a non-ASCII character: give its host's ASCII (punycode, xn--) form; not probing"; exit 2 ;;
      *) echo "could not switch to the C locale; not probing"; exit 2 ;;
    esac
    case "$1" in
      *REPLACE_WITH_*|"") echo "substitute the full HTTPS URL inside the quotes above; not probing"; exit 2 ;;
      -*) echo "use a URL, not an option; not probing"; exit 2 ;;
      *[[:space:]]*) echo "remove whitespace from the URL; not probing"; exit 2 ;;
      https://*) ;;
      *) echo "use an https:// URL; not probing"; exit 2 ;;
    esac
    set -- "$1" 0                       # the 2nd value is this part's status so far, ranked as above
    set -- "$1" "$2" "$(if curl -q -g --noproxy '*' -sSI --connect-timeout 5 --max-time 20 \
      -w 'http=%{http_code} exit=%{exitcode} err=%{errormsg}\n' -- "$1"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    printf '%s' "${3%$'\n'*}"
    case "${3##*$'\n'}" in
      0) ;;
      60) echo "FINDING: exit=60, the cited certificate failure marker: the certificate did not verify"; set -- "$1" 1 ;;
      *) echo "curl exit ${3##*$'\n'} is not a certificate failure on its own (a DNS failure, refused connection, timeout or plain HTTP on 443 also prints no headers); inconclusive"; set -- "$1" 3 ;;
    esac
    set -- "$1" "$2" "$(if curl -q -g --noproxy '*' -sI --connect-timeout 5 --max-time 20 -- "${1%/}/login"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "$1" "$2" "${3##*$'\n'}" "${3%$'\n'*}"   # curl's exit status, then the login response headers
    if [ "$3" != 0 ]; then
      echo "curl exit $3: the login request failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3
    elif printf '%s' "$4" | grep -i set-cookie; then   # secure; httponly; samesite=lax
      if printf '%s' "$4" | awk '{ l = tolower($0); sub(/\r$/, "", l) } l ~ /^set-cookie:/ && l ~ /; *secure *(;|$)/ && l ~ /; *httponly *(;|$)/ && l ~ /; *samesite=/ { found = 1 } END { exit !found }'; then :; else
        case "$?" in
          1) echo "FINDING: no Set-Cookie line above carries all of Secure, HttpOnly and SameSite"; set -- "$1" 1 ;;
          *) echo "awk could not read the Set-Cookie lines; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
        esac
      fi
    else
      echo "no Set-Cookie line from the login page, which is inconclusive"; [ "$2" = 1 ] || set -- "$1" 3
    fi
    exit "$2"
  )
  case "$?:$1" in                       # fold that part's status into the block's, ranked as above; the 3rd value says whether that part sent its requests
    0:*) set -- "$1" "$2" sent ;;
    1:*) set -- 1 "$2" sent ;;
    2:0) set -- 2 "$2" refused ;;
    2:*) set -- "$1" "$2" refused ;;
    *:1) set -- 1 "$2" sent ;;
    *) set -- 3 "$2" sent ;;
  esac
  case "$2:$3" in
    listed:sent) echo "block exit $1; besides failed commands, the block classified only the first request's exit=60 check and whether at least one login Set-Cookie line carries all of Secure, HttpOnly and SameSite, so judge the listener list and any HTTPS response headers and Set-Cookie lines printed above yourself, including which one is the session cookie" ;;
    *:sent) echo "block exit $1; besides failed commands, the block classified only the first request's exit=60 check and whether at least one login Set-Cookie line carries all of Secure, HttpOnly and SameSite, so judge any HTTPS response headers and Set-Cookie lines printed above yourself, including which one is the session cookie" ;;
    listed:*) echo "block exit $1; the URL part sent no request, so judge the listener list yourself" ;;
    *) echo "block exit $1; ss printed no listener list and the URL part sent no request, so the block printed nothing for you to judge" ;;
  esac
  exit "$1"
)
```

REASONED: following block; anonymous protected-route discrimination. The guide records no PHP/PHP-FPM runtime, container runtime or supplied deployment; expectations follow its cited PHP and Laravel documentation, not a recorded run.

```bash
(
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_HTTPS_PROTECTED_URL'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "the set -- line needs exactly 1 value; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the URL holds a non-ASCII character: give its host's ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    *REPLACE_WITH_*|"") echo "substitute the full HTTPS URL inside the quotes above; not probing"; exit 2 ;;
  esac
  set -- "$1" 0 "$(if curl -q -g --noproxy '*' -sS -i --connect-timeout 5 --max-time 20 \
    -w 'http=%{http_code} exit=%{exitcode} err=%{errormsg}\n' -- "$1"; then printf '\n0'; else printf '\n%s' "$?"; fi)"   # the 2nd value is the block's status
  printf '%s' "${3%$'\n'*}"
  # This request sends no session cookie. Expect 401 or 403, or a redirect whose Location is the login
  # page, and no protected content in the response; an anonymous session Set-Cookie in the response is
  # permitted (Laravel's StartSession issues one even for a denied request). An unrelated canonical
  # redirect (for example to a trailing slash) is not a login redirect; a 200 carrying protected content
  # is a failure. TLS and cookie flags say nothing about whether a route actually refuses an
  # unauthenticated request.
  case "${3##*$'\n'}:${3%$'\n'*}" in
    0:*'http=401 exit='*|0:*'http=403 exit='*) ;;
    0:*'http=2'??' exit='*|0:*'http=3'??' exit='*) ;;
    0:*) echo "the response is neither a denial nor a redirect, and a missing route or an unrelated error is not evidence of authentication; inconclusive"; set -- "$1" 3 ;;
    *) echo "curl exit ${3##*$'\n'}: the request failed; inconclusive"; set -- "$1" 3 ;;
  esac
  echo "block exit $2; a 2xx or redirect response is not classified, so read it for protected content or a login-page Location yourself"
  exit "$2"
)
```

**REASONED: inspect the loaded configuration locally.** No PHP executable was available in the authoring environment. On the deployment host, these commands identify CLI configuration and show the production error settings. [PHP command-line options](https://www.php.net/manual/en/features.commandline.options.php).

```bash
(                                       # a subshell, so the exits below end only the subshell
  command -v php > /dev/null || { echo "no php command on this host: run this block on the PHP host; not checking"; exit 2; }
  set -- 0                              # the block's status so far: 3 (a command failed or printed nothing) or 0
  php --ini || { echo "php --ini exit $?; inconclusive"; set -- 3; }
  set -- "$1" "$(if php -i; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  if [ "${2##*$'\n'}" != 0 ]; then
    echo "php -i exit ${2##*$'\n'}; inconclusive"; set -- 3
  elif printf '%s' "${2%$'\n'*}" | grep -E '^(display_errors|display_startup_errors|log_errors|error_log|error_reporting|expose_php) =>'; then
    :
  else
    echo "php -i listed none of the error settings (grep exit $?); inconclusive"; set -- 3
  fi
  php -r 'echo "E_ALL=", E_ALL, PHP_EOL;' || { echo "php -r exit $?; inconclusive"; set -- 3; }
  echo "block exit $1; the printed values are not classified, so compare them with the expected settings below"
  exit "$1"
)
```

REASONED: preceding block; loaded CLI configuration inspection and expected error settings. The guide records no PHP/PHP-FPM runtime, container runtime or supplied deployment; expectations follow its cited PHP and Laravel documentation, not a recorded run. In the authoring environment, `php -v` exited 127 and printed `/usr/bin/bash: line 1: php: command not found`; `php` was not on the command path, and neither network package installation nor an authorized offline PHP package source was available. The block passed `bash -n` and ShellCheck 0.11.0 with no output; its scratch stubs printed `php-stub:--ini`, `grep-stub:-E ^(display_errors|display_startup_errors|log_errors|error_log|error_reporting|expose_php) =>` and `php-stub:-r echo "E_ALL=", E_ALL, PHP_EOL;`. Those runs covered this block in an earlier form, three top-level commands that left only the last command's status, that of `php -r`; its current form refuses with status 2 when no `php` command is found, exits 3 when a command fails or `php -i` lists none of the settings, and is covered by the project's gate suite, which runs bash -n and ShellCheck 0.11.0 over every block. Exposed settings show display or startup errors On, logging Off or `expose_php` On where misconfigured; fixed settings show display and startup errors Off, logging On, a protected log, `expose_php` Off and reporting matched to the installed `E_ALL`. Per the guide's cited PHP command-line inspection (`--ini`, `-i`, `-r`), PHP 8.x error configuration (`display_errors`, `display_startup_errors`, `log_errors`, `error_log`, `error_reporting`) and PHP hiding and `expose_php` entries. An effective FPM or Apache comparison still needs that deployed SAPI; a live PHP deployment stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available. No actual CLI or FPM values were observed. Expect `display_errors=Off`, `display_startup_errors=Off`, `log_errors=On`, the intended protected `error_log`, `expose_php=Off`, and `error_reporting` equal to the installed version's `E_ALL`. PHP's diagnostic values can change between versions, so compare against the printed constant rather than a copied integer. CLI inspection does not establish FPM or Apache's effective configuration: inspect that SAPI's loaded files and overrides separately, including the FPM pool settings. Do not publish a `phpinfo()` endpoint. **Banner and native PHP error disclosure**, the fixture instructions that end this paragraph, is also reasoned. No web SAPI or deployment was available. In an isolated deployment matching production, temporarily serve this controlled fixture through the intended PHP handler and proxy. Use PHP's built-in error handler, without framework bootstrapping or application error-handler overrides. Restrict access to the test operator and remove the fixture afterwards. The fixed warning text contains no secret. [PHP `trigger_error()`](https://www.php.net/manual/en/function.trigger-error.php).

```php
<?php
trigger_error('SECURECONFIG_PHP_ERROR_CANARY', E_USER_WARNING);
echo "SECURECONFIG_PHP_REACHED\n";
```

REASONED: preceding block; controlled native PHP warning fixture and header-probe lead-in. The guide records no PHP/PHP-FPM runtime, container runtime or supplied deployment; expectations follow its cited PHP and Laravel documentation, not a recorded run. In the authoring environment, `php -v` exited 127 and printed `/usr/bin/bash: line 1: php: command not found`; `php` was not on the command path, and neither network package installation nor an authorized offline PHP package source was available, so `php -l` and the CLI fixture runs could not be performed. A live PHP deployment stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available; no protected worker log was available. Exposed with display errors On, the fixture HTTP 200 response should include `SECURECONFIG_PHP_ERROR_CANARY` and `SECURECONFIG_PHP_REACHED`; fixed with display errors Off and logging On, HTTP 200 should include only `SECURECONFIG_PHP_REACHED` and the protected log should contain `SECURECONFIG_PHP_ERROR_CANARY`. Per the guide's cited PHP controlled warning fixture (`trigger_error`) and PHP 8.x error configuration (`display_errors`, `display_startup_errors`, `log_errors`, `error_log`, `error_reporting`) entries. No PHP response or log was observed. First inspect the fixture's response headers:

```bash
(
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_HTTPS_FIXTURE_URL'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "the set -- line needs exactly 1 value; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the URL holds a non-ASCII character: give its host's ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    *REPLACE_WITH_*|"") echo "substitute the full HTTPS fixture URL inside the quotes above; not probing"; exit 2 ;;
  esac
  set -- "$1" 0 "$(if curl -q -g --noproxy '*' -sS --connect-timeout 5 --max-time 20 \
        -D - -o /dev/null \
        -w '\nhttp=%{http_code} exit=%{exitcode} err=%{errormsg}\n' -- "$1"; then printf '\n0'; else printf '\n%s' "$?"; fi)"   # the 2nd value is the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 0
  printf '%s' "${3%$'\n'*}"
  case "${3##*$'\n'}:${3%$'\n'*}" in
    0:*$'\n''http=200 exit='*) ;;
    0:*) echo "the fixture did not answer HTTP 200, and this check requires a successful transfer and that 200; inconclusive"; set -- "$1" 3 "$3" ;;
    *) echo "curl exit ${3##*$'\n'}: the transfer failed; inconclusive"; set -- "$1" 3 "$3" ;;
  esac
  if [ "${3##*$'\n'}" = 0 ]; then
    if printf '%s' "${3%$'\n'*}" | grep -i '^x-powered-by: *php/' > /dev/null; then
      echo "FINDING: the response carries X-Powered-By: PHP/, the header expose_php=On sends"; set -- "$1" 1
    else
      case "$?" in 1) ;; *) echo "grep could not read the headers; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;; esac
    fi
  fi
  echo "block exit $2; with the header absent, a proxy that strips it in both states is not detected, so attribute the setting through the active SAPI configuration yourself"
  exit "$2"
)
```

REASONED: preceding block; PHP response-banner discrimination by fixture-header curl probe, and PHP banner interpretation. The guide records no PHP/PHP-FPM runtime, container runtime or supplied deployment; expectations follow its cited PHP and Laravel documentation, not a recorded run. A live PHP deployment stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available; no proxy response or active SAPI inventory was available. Exposed with `expose_php=On`: successful fixture HTTP 200 with `X-Powered-By: PHP/...` unless a proxy strips it; fixed with Off: successful HTTP 200 without PHP's header. Per the guide's cited PHP hiding and `expose_php` and PHP 8.x error configuration (`display_errors`, `display_startup_errors`, `log_errors`, `error_log`, `error_reporting`) entries. The banner block passed `bash -n` and ShellCheck 0.11.0 with no output; scratch `bash` printed its placeholder guard, a dummy HTTPS URL reached `curl-stub`, and `bash -u` empty, extra and missing-`set --` trials printed the matching guard messages. The bash -n, ShellCheck and stub runs recorded here for the banner block covered it in an earlier form, whose guard refusals left the subshell with status 0; its current form, which exits 1 when the response carries `X-Powered-By: PHP/` and 3 for a failed transfer or a status other than 200, is covered by the project's gate suite, which runs bash -n and ShellCheck 0.11.0 over every block. No response header was observed. With `expose_php=On`, the exposed-state response is expected to contain `X-Powered-By: PHP/...` unless another layer strips it. With `expose_php=Off`, it must be absent. Require a successful transfer and the fixture's expected HTTP 200 response. If the proxy strips the header in both states, this checks the externally visible response only; attribute the PHP setting through the active SAPI configuration. [PHP banner behavior](https://www.php.net/manual/en/security.hiding.php). The fixture-body inspection instruction that ends this paragraph is also reasoned. A live PHP deployment stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available; no protected worker log was available. Exposed with display errors On: the fixture HTTP 200 body includes `SECURECONFIG_PHP_ERROR_CANARY`; fixed with display errors Off and logging On: HTTP 200 body includes `SECURECONFIG_PHP_REACHED` without the warning, while the protected log receives `SECURECONFIG_PHP_ERROR_CANARY`. Per the guide's cited PHP controlled warning fixture (`trigger_error`) and PHP 8.x error configuration (`display_errors`, `display_startup_errors`, `log_errors`, `error_log`, `error_reporting`) entries. The following body block passed `bash -n` and ShellCheck 0.11.0 with no output. The following body block's scratch `bash` run printed `substitute the full HTTPS fixture URL inside the quotes above; not probing`, and a dummy HTTPS URL reached `curl-stub`. The following body block's `bash -u` empty, extra and missing-`set --` trials printed `substitute the full HTTPS fixture URL inside the quotes above; not probing`, `the set -- line needs exactly 1 value; not probing`, and `paste the whole block, including its set -- line; not probing`, respectively. The bash -n, ShellCheck and stub runs recorded here for the following body block covered it in an earlier form, whose guard refusals left the subshell with status 0; its current form, which reports its result in its exit status, is covered by the project's gate suite, which runs bash -n and ShellCheck 0.11.0 over every block. No body or log was observed. Then inspect the body from the same fixture URL:

```bash
(
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_HTTPS_FIXTURE_URL'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "the set -- line needs exactly 1 value; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the URL holds a non-ASCII character: give its host's ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    *REPLACE_WITH_*|"") echo "substitute the full HTTPS fixture URL inside the quotes above; not probing"; exit 2 ;;
  esac
  set -- "$1" 0 "$(if curl -q -g --noproxy '*' -sS --connect-timeout 5 --max-time 20 \
        -i \
        -w '\nhttp=%{http_code} exit=%{exitcode} err=%{errormsg}\n' -- "$1"; then printf '\n0'; else printf '\n%s' "$?"; fi)"   # the 2nd value is the block's status
  printf '%s' "${3%$'\n'*}"
  case "${3##*$'\n'}:${3%$'\n'*}" in
    0:*SECURECONFIG_PHP_ERROR_CANARY*) echo "FINDING: the response contains SECURECONFIG_PHP_ERROR_CANARY, so PHP displays the warning to the client"; set -- "$1" 1 ;;
    0:*SECURECONFIG_PHP_REACHED*$'\n''http=200 exit='*) ;;
    0:*) echo "the response is not HTTP 200 carrying SECURECONFIG_PHP_REACHED: a blank response, redirect, 404 or other error does not satisfy this check; inconclusive"; set -- "$1" 3 ;;
    *) echo "curl exit ${3##*$'\n'}: the transfer failed; inconclusive"; set -- "$1" 3 ;;
  esac
  echo "block exit $2; PHP diagnostics other than the marker, and the protected log entry for this request, are not classified, so check them yourself (a Laravel exception route does not print SECURECONFIG_PHP_REACHED, so there this block exits 3 and you read the response yourself)"
  exit "$2"
)
```

REASONED: preceding block; native PHP and Laravel error-disclosure discrimination by body curl probe, with response and log comparison. The guide records no PHP/PHP-FPM runtime, container runtime or supplied deployment; expectations follow its cited PHP and Laravel documentation, not a recorded run. A live PHP deployment stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available; no worker log was available. Exposed with display errors On: HTTP 200 contains the warning marker; fixed with display errors Off and logging On: HTTP 200 contains the reached marker without diagnostics and the protected log contains the warning marker. Per the guide's cited PHP controlled warning fixture (`trigger_error`) and PHP 8.x error configuration (`display_errors`, `display_startup_errors`, `log_errors`, `error_log`, `error_reporting`) entries. The body block passed `bash -n` and ShellCheck 0.11.0 with no output; scratch `bash` printed its placeholder guard, a dummy HTTPS URL reached `curl-stub`, and `bash -u` empty, extra and missing-`set --` trials printed the matching guard messages. The bash -n, ShellCheck and stub runs recorded here covered the body block in an earlier form, whose guard refusals left the subshell with status 0. Its current form exits 1 when the response contains `SECURECONFIG_PHP_ERROR_CANARY` and 3 unless it is HTTP 200 carrying `SECURECONFIG_PHP_REACHED`; that form is covered by the project's gate suite, which runs bash -n and ShellCheck 0.11.0 over every block. No HTTP or log outcome was observed. In the isolated exposed state, `display_errors=On` with `error_reporting=E_ALL` should disclose `SECURECONFIG_PHP_ERROR_CANARY` in the response. After applying section 5, the HTTP 200 body must contain `SECURECONFIG_PHP_REACHED` without the warning marker or PHP diagnostics, while the protected log receives the warning marker for that request. A blank response, redirect, 404, failed transfer, or missing log entry does not satisfy this check. This fixture tests a runtime warning; it does not exercise startup or parse errors. [PHP error configuration](https://www.php.net/manual/en/errorfunc.configuration.php).

REASONED: Laravel exception-route comparison. A live Laravel deployment stand-up opens a listener; the authoring host forbids that without an isolated network namespace, and none was available; no controlled route, authorized session or application log was available. Exposed with `APP_DEBUG=true`: the route's response shows the distinctive exception, trace or configuration values; fixed with `APP_DEBUG=false` after rebuilding cached configuration: a generic error response omits those details and the protected application log records the exception. Per the guide's cited Laravel 12.x deployment (nginx example, `APP_DEBUG`) and Laravel 12.x configuration and environment-file security entries. The related body curl block passed `bash -n` and ShellCheck 0.11.0 with no output; scratch `bash` printed its placeholder guard, a dummy HTTPS URL reached `curl-stub`, and `bash -u` empty, extra and missing-`set --` trials printed the matching guard messages. The bash -n, ShellCheck and stub runs recorded here covered the related body curl block in an earlier form, whose guard refusals left the subshell with status 0; its current form is covered by the project's gate suite, which runs bash -n and ShellCheck 0.11.0 over every block. Against a Laravel exception route that block exits 3, because the response carries no `SECURECONFIG_PHP_REACHED`, so read the response itself for this comparison. No Laravel response or log was observed. For Laravel 13.x and 12.x, repeat the body probe against a controlled route that raises an exception with a distinctive, non-secret message. In an isolated deployment, compare `APP_DEBUG=true` with `APP_DEBUG=false`, rebuilding cached configuration after each change. The protected state must show a generic error response without the exception message, trace, or configuration values; confirm the matching exception in the protected application log. The native PHP fixture alone does not establish Laravel's framework error behavior. Laravel debug mode ([13.x](https://raw.githubusercontent.com/laravel/docs/13.x/deployment.md), [12.x](https://laravel.com/framework/docs/12.x/deployment#debug-mode)).

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- PHP FPM configuration (`listen`, `listen.allowed_clients`, `listen.owner`) (PHP 8.x) (checked November 2026): https://www.php.net/manual/en/install.fpm.configuration.php
- PHP session runtime configuration (PHP 8.x): https://www.php.net/manual/en/session.configuration.php
- PHP `session_regenerate_id()`: https://www.php.net/manual/en/function.session-regenerate-id.php
- fail2ban 1.1.1 jail filter and logpath options (checked October 2026): https://github.com/fail2ban/fail2ban/blob/1.1.1/man/jail.conf.5#L187-L200
- fail2ban 1.1.1 nginx-limit-req jail and nginx limiter prerequisite (checked October 2026): https://github.com/fail2ban/fail2ban/blob/1.1.1/config/jail.conf#L378-L384
- fail2ban 1.1.1 nginx-limit-req filter expression (checked October 2026): https://github.com/fail2ban/fail2ban/blob/1.1.1/config/filter.d/nginx-limit-req.conf#L48-L49
- PHP `password_hash()`: https://www.php.net/manual/en/function.password-hash.php
- PHP cURL constants (`CURLOPT_SSL_VERIFYPEER`, `CURLOPT_SSL_VERIFYHOST`, `CURLOPT_CAINFO`): https://www.php.net/manual/en/curl.constants.php
- PHP cURL installation (the `--with-curl[=DIR]` build flag in its Installation section) (checked November 2026): https://www.php.net/manual/en/curl.installation.php
- curl manual, exit codes 6, 7, 28 and 60 and the `exitcode` and `errormsg` write-out variables (added in curl 7.75.0) (checked October 2026): https://curl.se/docs/manpage.html
- Laravel 12.x encryption (`APP_KEY`, `key:generate`, `APP_PREVIOUS_KEYS`): https://laravel.com/framework/docs/12.x/encryption
- Laravel 13.x rotating encryption keys (checked December 2026): https://laravel.com/php/docs/13.x/encryption#gracefully-rotating-encryption-keys
- Laravel 13.x encryption (`APP_KEY`, `key:generate`, `APP_PREVIOUS_KEYS`) (checked December 2026): https://raw.githubusercontent.com/laravel/docs/13.x/encryption.md
- Laravel 13.x queues (long-lived workers, Supervisor, clearing a queue) (checked December 2026): https://raw.githubusercontent.com/laravel/docs/13.x/queues.md
- Laravel 13.x Horizon (clearing its queues) (checked December 2026): https://raw.githubusercontent.com/laravel/docs/13.x/horizon.md
- laravel/framework v13.49.0 `queue:clear` source (default connection and queue, the question in production, `--force`) (checked December 2026): https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Queue/Console/ClearCommand.php
- laravel/horizon v5.52.0 `horizon:clear` source (the question in production, `--force`) (checked December 2026): https://github.com/laravel/horizon/blob/v5.52.0/src/Console/ClearCommand.php
- Supervisor 4.3.0, running it (`reread`, `update`, `start`, `restart`) (checked December 2026): https://github.com/Supervisor/supervisor/blob/4.3.0/docs/running.rst
- Laravel 13.x task scheduling (the one cron line) (checked December 2026): https://raw.githubusercontent.com/laravel/docs/13.x/scheduling.md
- Laravel 13.x Sanctum (API tokens, revoking, expiration) (checked December 2026): https://raw.githubusercontent.com/laravel/docs/13.x/sanctum.md
- Laravel 12.x requests (trusted proxies, trusted hosts): https://laravel.com/framework/docs/12.x/requests
- Laravel 13.x requests (trusted proxies, trusted hosts) (checked December 2026): https://raw.githubusercontent.com/laravel/docs/13.x/requests.md
- Laravel application skeleton v13.11.0 `config/session.php` defaults (checked December 2026): https://github.com/laravel/laravel/blob/v13.11.0/config/session.php
- Laravel 12.x `config/session.php` defaults, application skeleton v12.12.2 (checked December 2026): https://github.com/laravel/laravel/blob/v12.12.2/config/session.php
- Laravel application skeleton v13.11.0 `config/cache.php`, with `serializable_classes` (checked December 2026): https://github.com/laravel/laravel/blob/v13.11.0/config/cache.php
- Laravel application skeleton v12.12.2 `config/cache.php`, without `serializable_classes` (checked December 2026): https://github.com/laravel/laravel/blob/v12.12.2/config/cache.php
- laravel/framework v13.49.0 session serialization when the key is missing (checked December 2026): https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Session/SessionManager.php#L200-L223
- laravel/framework v13.49.0 cache serializable classes when the key is missing (checked December 2026): https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Cache/CacheManager.php#L447-L450
- laravel/framework v12.78.0 session serialization when the key is missing (checked December 2026): https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Session/SessionManager.php#L194-L217
- laravel/framework v12.78.0 cache serializable classes when the key is missing (checked December 2026): https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Cache/CacheManager.php#L448-L451
- Laravel 12.x `UrlGenerator::forceHttps()` and `forceScheme()`: https://api.laravel.com/docs/12.x/Illuminate/Routing/UrlGenerator.html
- laravel/framework v13.49.0 `Illuminate\Support\Facades\URL` facade, with `forceHttps()` and `forceScheme()` (checked December 2026): https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Support/Facades/URL.php
- laravel/framework v12.78.0 `Illuminate\Support\Facades\URL` facade, with `forceHttps()` and `forceScheme()` (checked December 2026): https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Support/Facades/URL.php
- Laravel 12.x hashing: https://laravel.com/framework/docs/12.x/hashing
- Laravel 13.x hashing (checked December 2026): https://raw.githubusercontent.com/laravel/docs/13.x/hashing.md
- Laravel 12.x routing (rate limiting): https://laravel.com/framework/docs/12.x/routing
- Laravel 13.x routing (rate limiting) (checked December 2026): https://raw.githubusercontent.com/laravel/docs/13.x/routing.md
- laravel/framework v13.49.0 `Illuminate\Foundation\Configuration\Middleware` class (checked December 2026): https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Foundation/Configuration/Middleware.php
- laravel/framework v12.78.0 `Illuminate\Foundation\Configuration\Middleware` class (checked December 2026): https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Foundation/Configuration/Middleware.php
- laravel/framework v13.49.0 `Illuminate\Cache\RateLimiting\Limit` class (checked December 2026): https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Cache/RateLimiting/Limit.php
- laravel/framework v12.78.0 `Illuminate\Cache\RateLimiting\Limit` class (checked December 2026): https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Cache/RateLimiting/Limit.php
- laravel/framework v13.49.0 `Illuminate\Support\Facades\RateLimiter` facade (checked December 2026): https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Support/Facades/RateLimiter.php
- laravel/framework v12.78.0 `Illuminate\Support\Facades\RateLimiter` facade (checked December 2026): https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Support/Facades/RateLimiter.php
- laravel/framework v13.49.0 `Illuminate\Support\Facades\Route` facade, whose docblock names `Illuminate\Http\Request` (checked December 2026): https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Support/Facades/Route.php
- laravel/framework v12.78.0 `Illuminate\Support\Facades\Route` facade, whose docblock names `Illuminate\Http\Request` (checked December 2026): https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Support/Facades/Route.php
- Laravel application skeleton v13.11.0 `composer.json`, requiring `laravel/framework` `^13.17` (checked December 2026): https://github.com/laravel/laravel/blob/v13.11.0/composer.json
- Laravel application skeleton v12.12.2 `composer.json`, requiring `laravel/framework` `^12.0` (checked December 2026): https://github.com/laravel/laravel/blob/v12.12.2/composer.json
- Laravel 12.x starter kits (Fortify, two-factor, rate limiting): https://laravel.com/framework/docs/12.x/starter-kits
- Laravel 13.x starter kits (Fortify, two-factor, passkeys, rate limiting, Agent Kit) (checked December 2026): https://raw.githubusercontent.com/laravel/docs/13.x/starter-kits.md
- Laravel 12.x Fortify: https://laravel.com/framework/docs/12.x/fortify
- Laravel 13.x Fortify (login limiter, two-factor, passkeys) (checked December 2026): https://raw.githubusercontent.com/laravel/docs/13.x/fortify.md
- Laravel v12.78.0 file cache store, the allowed classes passed to unserialize (read December 2026): https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Cache/FileStore.php#L394-L401
- Laravel v13.49.0 file cache store, the allowed classes passed to unserialize (read December 2026): https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Cache/FileStore.php#L445-L452
- Laravel v12.78.0 session store, data prepared for storage (read December 2026): https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Session/Store.php#L223-L226
- Laravel v12.78.0 session store, saving (read December 2026): https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Session/Store.php#L181-L192
- Laravel v13.49.0 session store, data prepared for storage (read December 2026): https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Session/Store.php#L228-L231
- Laravel v13.49.0 session store, saving (read December 2026): https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Session/Store.php#L186-L197
- Laravel React starter kit composer.json for 13.x, its Fortify constraint (read December 2026): https://github.com/laravel/react-starter-kit/blob/f7ff694225c3bfc8de436ef1f9b5bc3cac3443ef/composer.json
- laravel/passkeys v0.3.1 passkey login controller (read December 2026): https://github.com/laravel/passkeys-server/blob/v0.3.1/src/Http/Controllers/PasskeyLoginController.php#L43-L67
- Fortify v1.45.0 passkey routes (read December 2026): https://github.com/laravel/fortify/blob/v1.45.0/routes/routes.php#L180-L200
- Laravel security advisory, CRLF injection in the default email rule (read December 2026 from a saved copy): https://github.com/laravel/framework/security/advisories/GHSA-5vg9-5847-vvmq
- Laravel security advisory, denial of service by a crafted JSON body (read December 2026 from a saved copy): https://github.com/laravel/framework/security/advisories/GHSA-8h64-cpq2-9h2g
- laravel/framework pull request 62811, signed URL expiry reading (read December 2026): https://github.com/laravel/framework/pull/62811
- laravel/framework pull request 62714, 13.x file validation bypass (read December 2026): https://github.com/laravel/framework/pull/62714
- laravel/framework pull request 62713, 12.x file validation bypass (read December 2026): https://github.com/laravel/framework/pull/62713
- Laravel v12.78.0 trusted proxies, the calling address (read December 2026): https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Http/Middleware/TrustProxies.php#L154-L157
- Laravel v12.78.0 trusted proxies, the wildcard (read December 2026): https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Http/Middleware/TrustProxies.php#L117-L119
- Laravel v13.49.0 trusted proxies, the calling address (read December 2026): https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Http/Middleware/TrustProxies.php#L152-L155
- Laravel v13.49.0 trusted proxies, the wildcard (read December 2026): https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Http/Middleware/TrustProxies.php#L117-L119
- Laravel v12.78.0 cache manager, the Memcached driver: https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Cache/CacheManager.php#L304-L319
- Laravel v12.78.0 cache manager, the APC driver: https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Cache/CacheManager.php#L164-L169
- Laravel v13.49.0 cache manager, the Memcached driver: https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Cache/CacheManager.php#L310-L324
- Laravel v13.49.0 cache manager, the APC driver: https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Cache/CacheManager.php#L161-L166
- Laravel v13.49.0 cache manager, the allowed classes setting: https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Cache/CacheManager.php#L445-L450
- Laravel v12.78.0 session store, reading stored data (read December 2026): https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Session/Store.php#L126-L141
- Laravel v13.49.0 session store, reading stored data (read December 2026): https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Session/Store.php#L131-L146
- Laravel v12.78.0 database cache store, the allowed classes passed to unserialize (read December 2026): https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Cache/DatabaseStore.php#L540-L553
- Laravel v13.49.0 database cache store, the allowed classes passed to unserialize (read December 2026): https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Cache/DatabaseStore.php#L568-L581
- Laravel v12.78.0 DynamoDB cache store, the allowed classes passed to unserialize (read December 2026): https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Cache/DynamoDbStore.php#L513-L528
- Laravel v13.49.0 DynamoDB cache store, the allowed classes passed to unserialize (read December 2026): https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Cache/DynamoDbStore.php#L549-L564
- Laravel v12.78.0 Redis cache store, the allowed classes passed to unserialize (read December 2026): https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Cache/RedisStore.php#L495-L506
- Laravel v13.49.0 Redis cache store, the allowed classes passed to unserialize (read December 2026): https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Cache/RedisStore.php#L670-L681
- Laravel v12.78.0 Redis cache store, reads through a connection with a phpredis serializer (read December 2026): https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Cache/RedisStore.php#L531-L538
- Laravel v13.49.0 Redis cache store, reads through a connection with a phpredis serializer (read December 2026): https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Cache/RedisStore.php#L706-L713
- Laravel v12.78.0 phpredis connection, when a serializer counts as set (read December 2026): https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Redis/Connections/PacksPhpRedisValues.php#L130-L134
- Laravel v13.49.0 phpredis connection, when a serializer counts as set (read December 2026): https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Redis/Connections/PacksPhpRedisValues.php#L136-L140
- Laravel 12.x Socialite: https://laravel.com/framework/docs/12.x/socialite
- Laravel 13.x Socialite (checked December 2026): https://raw.githubusercontent.com/laravel/docs/13.x/socialite.md
- Laravel 12.x deployment (nginx example, `APP_DEBUG`): https://laravel.com/framework/docs/12.x/deployment
- Laravel 13.x deployment (PHP requirement, nginx example, `APP_DEBUG`) (checked December 2026, by comparison with the 12.x page): https://raw.githubusercontent.com/laravel/docs/13.x/deployment.md
- PHP 8.x error configuration (`display_errors`, `display_startup_errors`, `log_errors`, `error_log`, `error_reporting`): https://www.php.net/manual/en/errorfunc.configuration.php
- PHP core directives (`disable_functions`, `open_basedir`, memory and upload limits) (PHP 8.x): https://www.php.net/manual/en/ini.core.php
- PHP hiding and `expose_php`: https://www.php.net/manual/en/security.hiding.php
- PHP 8.4 bundled production template: https://raw.githubusercontent.com/php/php-src/d313ad6098430f4e61f0121a9e7ab392d195e4e4/php.ini-production
- PHP 8.3 bundled production template (older session ID overrides): https://raw.githubusercontent.com/php/php-src/b94f9f68a610e0fca5f2fea5bfa7c7d6d3d5a847/php.ini-production
- PHP filesystem and streams configuration (`allow_url_fopen`, `allow_url_include`): https://www.php.net/manual/en/filesystem.configuration.php
- PHP execution and input limits (`max_execution_time`, `max_input_time`, `max_input_vars`) (PHP 8.x): https://www.php.net/manual/en/info.configuration.php
- PHP upload-limit interactions and pitfalls: https://www.php.net/manual/en/features.file-upload.common-pitfalls.php
- PHP session security and lifetime management: https://www.php.net/manual/en/session.security.ini.php
- PHP command-line inspection (`--ini`, `-i`, `-r`) and the `-S` built-in web server option: https://www.php.net/manual/en/features.commandline.options.php
- PHP built-in web server (development use only, single-threaded unless `PHP_CLI_SERVER_WORKERS` is set) (checked November 2026): https://www.php.net/manual/en/features.commandline.webserver.php
- PHP controlled warning fixture (`trigger_error`): https://www.php.net/manual/en/function.trigger-error.php
- Laravel 12.x configuration and environment-file security: https://laravel.com/framework/docs/12.x/configuration
- Laravel 13.x configuration and environment-file security (checked December 2026, by comparison with the 12.x page): https://raw.githubusercontent.com/laravel/docs/13.x/configuration.md
- Laravel 12.x file storage (private local disk and public storage link): https://laravel.com/framework/docs/12.x/filesystem
- Laravel 13.x file storage (private local disk, public storage link, stored file names) (checked December 2026): https://raw.githubusercontent.com/laravel/docs/13.x/filesystem.md
- Laravel 12.x Telescope local-only installation: https://laravel.com/framework/docs/12.x/telescope
- Laravel 13.x Telescope local-only installation (checked December 2026): https://raw.githubusercontent.com/laravel/docs/13.x/telescope.md
- Laravel Debugbar production-installation guidance: https://github.com/fruitcake/laravel-debugbar
- laravel/framework advisory, operator injection, fixed in v12.77.0 and v13.46.0 (checked December 2026): https://github.com/laravel/framework/security/advisories/GHSA-4829-mfp9-g3rr
- laravel/framework advisory, `TokenGuard` bypass (checked December 2026): https://github.com/laravel/framework/security/advisories/GHSA-f9x3-7vq9-cph6
- laravel/framework advisory, debug page cross-site scripting (checked December 2026): https://github.com/laravel/framework/security/advisories/GHSA-jh5r-qr3c-85q8
- laravel/framework advisory, `X-Forwarded-Prefix` and password reset links (checked December 2026): https://github.com/laravel/framework/security/advisories/GHSA-mgcq-m6gm-6rf9
- laravel/framework advisory, `X-Forwarded-Prefix` and generated URLs (checked December 2026): https://github.com/laravel/framework/security/advisories/GHSA-584h-q53v-xhgf
- laravel/framework advisory, `X-Forwarded-Prefix` and Vite asset tags (checked December 2026): https://github.com/laravel/framework/security/advisories/GHSA-ghf7-h74p-xxrm
- laravel/framework advisory, IP spoofing with all proxies trusted (checked December 2026): https://github.com/laravel/framework/security/advisories/GHSA-hr84-34m6-4g4j
- laravel/framework advisory, IP spoofing through Forge and Vapor detection (checked December 2026): https://github.com/laravel/framework/security/advisories/GHSA-559m-v249-7qw2
- laravel/framework advisory, signed read URL replayed as an upload (checked December 2026): https://github.com/laravel/framework/security/advisories/GHSA-gvpq-g4gw-8p4x
- laravel/framework advisory, temporary signed URL path confusion (checked December 2026): https://github.com/laravel/framework/security/advisories/GHSA-crmm-hgp2-wgrp
- laravel/framework advisory, signed URL expiry and numeric keys (checked December 2026): https://github.com/laravel/framework/security/advisories/GHSA-6rv8-qj5v-p8ch
- laravel/framework advisory, signed URL expiry and `max_input_vars` (checked December 2026): https://github.com/laravel/framework/security/advisories/GHSA-v5ch-g375-82r6


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- php8: PHP native configuration (8.x)
- template84: PHP production template (8.4)
- template83: PHP production template (8.3)
- laravel: Laravel (v13.49.0)
- laravel12: Laravel (v12.78.0)
- laravel-docs13: Laravel documentation (13.x)
- laravel-docs12: Laravel documentation (12.x)
- skeleton13: Laravel application skeleton (v13.11.0)
- skeleton12: Laravel application skeleton (v12.12.2)
- php: PHP documentation (unknown)
- debugbar: Laravel Debugbar (unknown)
- fail2ban: fail2ban (1.1.1)
- curl: curl manual (7.75.0)
- laravel-fortify: Laravel Fortify source (v1.45.0)
- laravel-passkeys: laravel/passkeys source (v0.3.1)
- laravel-advisories: laravel/framework security advisories (unknown)

Claims (full source mapping in the JSON block below):

- fpm-private (REASONED; php8): FPM requires listen per pool; exposed FastCGI permits code execution. The PHP manual says when the web server runs on the same host, a Unix socket should be preferred, and in container setups, the FPM service should not publish its port on the host. Guide advice: use a Unix socket or loopback TCP 9000; never publish container FPM.
- fpm-clients (REASONED; php8): listen.allowed_clients defaults unset, accepting any address; explicitly allow loopback for TCP.
- fpm-socket (REASONED; php8): Unix socket access uses listen.owner, listen.group and listen.mode, default 0660.
- builtin-server (REASONED; php): The PHP manual says the built-in web server (php -S) is designed to aid application development, is not intended to be a full-featured web server and should not be used on a public network. It runs one single-threaded process unless PHP_CLI_SERVER_WORKERS (PHP 7.4.0+) forks workers for testing. Guide advice: never serve production traffic with it.
- cookie-secure (REASONED; php8): Native session.cookie_secure defaults 0. Guide advice: enable it.
- cookie-httponly (REASONED; php8): Native session.cookie_httponly defaults 0. Guide advice: enable it.
- cookie-samesite (REASONED; php8): Native session.cookie_samesite defaults empty. Guide advice: choose Lax or Strict.
- session-strict (REASONED; php8): session.use_strict_mode defaults 0; the PHP manual advises all sites to enable it.
- session-regenerate (REASONED; php): Regenerate IDs after login/privilege changes; delete_old_session defaults false. Timestamp expiry avoids immediate deletion.
- passwords (REASONED; php): PASSWORD_DEFAULT currently uses bcrypt; Argon2id needs an Argon2 build. Verify/rehash passwords and allow growing hashes, suggested 255 bytes.
- plain-auth (REASONED; php, fail2ban): Guide assessment: cited PHP password and session functions lack login-attempt throttling (no claim about every PHP extension or application). Guide advice: a proxy limiter or fail2ban jail over app/proxy failure logs (cited sources establish no filter for this login form or log format) and for plain-PHP MFA a TOTP library or an MFA-requiring identity layer in front; no PHP TOTP library is pinned.
- laravel-debug (REASONED; laravel-docs13, laravel-docs12): The Laravel deployment documentation advises APP_DEBUG=false in production; debug mode exposes configuration values. Guide advice: set APP_ENV=production and HTTPS APP_URL.
- laravel-key (REASONED; laravel-docs13, laravel-docs12): The Laravel documentation advises generating APP_KEY with artisan key:generate. Guide advice: list old keys in APP_PREVIOUS_KEYS during rotation.
- laravel-secure (REASONED; skeleton13, skeleton12): Guide advice: set SESSION_SECURE_COOKIE=true. The session secure configuration has no default.
- laravel-httponly (REASONED; skeleton13, skeleton12): SESSION_HTTP_ONLY defaults true. Guide advice: retain it.
- laravel-samesite (REASONED; skeleton13, skeleton12): SESSION_SAME_SITE defaults lax; strict suits admin-only apps.
- laravel-proxy (REASONED; laravel-docs13, laravel-docs12, laravel, laravel12): Laravel 13.x and 12.x trustProxies names proxies in bootstrap/app.php; wildcard trust requires exclusive proxy reachability.
- laravel-urls (REASONED; laravel, laravel12, laravel-docs12): URL::forceHttps() or forceScheme(https) in a provider boot method forces generated HTTPS URLs.
- laravel-hashes (REASONED; laravel-docs13, laravel-docs12): Hash::make/check default to bcrypt; HASH_DRIVER=argon2id switches it and needsRehash detects upgrades. HASH_VERIFY=false disables rejection of other algorithms.
- laravel-limiter (REASONED; laravel-docs13, laravel-docs12, laravel, laravel12): Guide advice: define a five-per-minute login limiter keyed by email plus IP; attach throttle:login to the real route.
- fortify-login (REASONED; laravel-docs13, laravel-docs12): 13.x and 12.x starter kits use Fortify, which throttles username plus IP and regenerates session IDs on login; standalone Fortify omits views.
- fortify-mfa (REASONED; laravel-docs13, laravel-docs12): Fortify twoFactorAuthentication with confirm and confirmPassword supplies TOTP and recovery codes.
- socialite (REASONED; laravel-docs13, laravel-docs12): Socialite supplies OAuth providers; community packages supply OIDC. Guide advice: use HTTPS callbacks and linked allowlist/token checks.
- laravel-cache (REASONED; laravel-docs13, laravel-docs12): Keep plaintext .env untracked, as the Laravel documentation advises. Cached config does not load .env. The documentation advises only calling the env function from within your application's configuration (config) files and running the config:cache command as part of your production deployment process. Guide advice: build config/route caches after production inputs and rebuild on changes.
- laravel-hosts (REASONED; laravel-docs13, laravel-docs12): Laravel accepts arbitrary Host headers by default; the Laravel documentation advises restricting hosts at the web server. Guide advice: add anchored TrustHosts with subdomains:false.
- debug-tools (REASONED; laravel-docs13, laravel-docs12, debugbar): The Debugbar README highly recommends not installing it in production. Guide advice: omit Telescope from production as well. Telescope local-only installation includes conditional provider registration.
- curl-peer (REASONED; php): CURLOPT_SSL_VERIFYPEER defaults true. Guide advice: retain certificate verification.
- curl-host (REASONED; php): CURLOPT_SSL_VERIFYHOST defaults 2; the PHP manual advises keeping it at 2 in production to retain hostname checks. Guide advice: use CURLOPT_CAINFO for an internal CA.
- display-errors (REASONED; php8): PHP 8.x display_errors defaults On; the PHP manual advises never using it on production systems, so set Off before execution. ini_set cannot hide a fatal error preventing it from running.
- startup-errors (REASONED; php8): display_startup_errors defaults On since PHP 8.0.0, previously Off; the PHP manual strongly recommends keeping it off except for debugging. Guide advice: set Off.
- log-errors (REASONED; php8): log_errors defaults Off; the PHP manual strongly advises error logging instead of display on production sites, to a file writable by the web server's user. Guide advice: enable it with a protected, pre-created log outside the document root and rotation. Unset error_log uses the SAPI logger.
- error-reporting (REASONED; php8): error_reporting defaults E_ALL since PHP 8.0.0. Guide advice: retain reporting into logs. Package/template/deployment overrides can differ.
- php-banner (REASONED; php8, php): expose_php defaults On; Off suppresses PHP own X-Powered-By header, not other layers or all application identification.
- production-template (REASONED; template84): PHP 8.4 production template disables display and enables logging, but uses E_ALL &amp; ~E_DEPRECATED and leaves expose_php enabled.
- disable-functions (REASONED; php8): disable_functions defaults empty. Guide advice: test the listed process-function restrictions. Since PHP 8.0 definitions disappear and userland can redefine them; internal functions only, not a security boundary.
- url-fopen (REASONED; php): allow_url_fopen defaults On. Guide advice: disable unnecessary URL wrappers after compatibility tests, not as a general egress policy.
- url-include (REASONED; php): allow_url_include defaults Off, deprecated since PHP 7.4. Guide advice: retain Off. URL includes also require allow_url_fopen.
- basedir (REASONED; php8): open_basedir defaults NULL; using it disables realpath caching. Guide advice: allow required paths, retain OS isolation and account for that. PHP 8.3 rejects runtime .. components.
- fpm-extensions (REASONED; php8): PHP 8.x FPM security.limit_extensions defaults .php .phar; the PHP manual advises limiting it to .php, which still permits uploaded PHP dispatched by the server.
- upload-execution (REASONED; php8, laravel-docs13, laravel-docs12): Guide advice: separate writable uploads from code, preferably outside the document root; server mappings must forbid PHP execution, including aliases/symlinks.
- laravel-storage (REASONED; laravel-docs13, laravel-docs12): Laravel 13.x and 12.x local disk defaults storage/app/private; public disk uses storage/app/public via public/storage, which does not itself prevent PHP execution.
- upload-size (REASONED; php8): upload_max_filesize defaults 2M per file; post_max_size must allow multipart overhead.
- post-size (REASONED; php8): post_max_size defaults 8M; excess leaves POST and FILES empty and must be rejected by the app.
- upload-count (REASONED; php8, php): max_file_uploads defaults 20; twenty maximum-sized files need not fit the POST limit.
- memory-limit (REASONED; php8): memory_limit defaults 128M; the PHP manual says it should generally be larger than post_max_size; -1 removes the bound.
- input-vars (REASONED; php8): max_input_vars defaults 1000 separately for GET, POST and COOKIE; excess is warned/truncated, not a general JSON limit.
- execution-time (REASONED; php8): max_execution_time defaults 30 for web and 0 for CLI; platform/build accounting can exclude I/O, not a portable wall-clock deadline.
- input-time (REASONED; php8, template84): max_input_time defaults -1, using max_execution_time; 0 is unlimited. Example and production template select 60 seconds.
- upload-time (REASONED; php): Test slow/multiple uploads and coordinate server size/time limits. Per-request bounds do not replace capacity controls or rate limiting.
- fpm-timeout (REASONED; php8): request_terminate_timeout defaults 0, disabled; example selects 60s as app policy and kills overlong workers.
- fpm-finished (REASONED; php8): request_terminate_timeout_track_finished defaults no; yes extends the limit past fastcgi_finish_request and into shutdown work.
- session-gc (REASONED; php8, php): Native gc_maxlifetime defaults 1440 seconds; probabilistic collection is not auth expiry. Use timestamp expiry/cleanup; shared paths can inherit shorter lifetimes.
- session-lifetime (REASONED; php8, skeleton13, skeleton12): Native cookie_lifetime defaults 0, a browser-session cookie; Laravel uses config/session.php rather than native storage/lifetime directives.
- session-only-cookies (REASONED; php8): session.use_only_cookies defaults 1 and excludes GET/POST IDs. Guide advice: retain it. Disabling it is deprecated from PHP 8.4.
- session-storage (REASONED; php8): Default files handler needs a private worker-writable directory outside the document root; dedicated-account mode 0700, default file mode 0600, separate untrusted-app identities.
- session-sid-length (REASONED; php8, template83): PHP 8.x session.sid_length defaults 32; changes are deprecated from 8.4. PHP 8.3 production template sets 26.
- session-sid-bits (REASONED; php8, template83): PHP 8.x session.sid_bits_per_character defaults 4; changes are deprecated from 8.4. PHP 8.3 production template sets 5.
- verify-listener (REASONED; php8): Guide advice: inventory all FPM listeners: Unix socket or loopback TCP 9000 only.
- verify-tls (REASONED; curl): The TLS probe distinguishes cited exit=60 certificate failure from reasoned exit=0 success without -k; linked fronting-server guides supply TLS configuration.
- verify-cookies (REASONED; php8, skeleton13, skeleton12): Guide advice: inspect login Set-Cookie for Secure, HttpOnly and SameSite=Lax.
- verify-auth (REASONED; laravel-docs13, laravel-docs12): Guide advice: anonymous protected routes must deny or redirect to login without protected content; require authorized success and isolated auth-removal control. Unrelated redirects/errors and anonymous Set-Cookie do not establish authentication.
- verify-config (REASONED; php, php8): CLI does not establish web SAPI/FPM settings. Guide advice: inspect CLI ini/settings against installed E_ALL and do not publish phpinfo.
- verify-banner (REASONED; php): Fixture should give HTTP 200; expose_php On should show PHP header unless stripped, Off must hide it. Proxy stripping in both states needs SAPI inspection.
- verify-error (REASONED; php8, php): Native warning fixture must disclose canary with display_errors On, then return reached marker without diagnostics and log the warning after hardening. Errors/missing logs/blank bodies are inconclusive; startup/parse errors untested.
- verify-laravel-error (REASONED; laravel-docs13, laravel-docs12): Guide advice: repeat body probe with controlled Laravel exception, rebuild config cache after APP_DEBUG changes, and require generic response plus protected log. Native fixture does not test framework errors.
- verify-curl-version (REASONED; curl): The exitcode and errormsg write-out variables require curl 7.75.0 or later per the curl manual.
- laravel-releases (REASONED; laravel-advisories, skeleton12, skeleton13): The lowest releases that hold the fixes of the laravel/framework advisories read are v12.77.0 and v13.46.0. Guide advice: run the newest release. The skeleton constraints ^13.17 and ^12.0 also admit older releases.
- laravel-newest (REASONED; laravel-advisories): v12.78.0 and v13.49.0, the newest at the time of writing, also fix a file validation bypass through colliding input and file keys and the reading of a signed URL expires parameter placed past max_input_vars. Guide advice: run the newest release.
- laravel-newest-scope (REASONED; laravel-advisories): The file validation fix in v12.78.0 and v13.49.0 covers $request-&gt;validate(), form requests and the ValidatesRequests trait, not a direct Validator::make($request-&gt;all(), ...) call. Guide advice: validate uploads in one of the covered ways.
- laravel-token-guard (REASONED; laravel-advisories): Before v12.68.0 and v13.29.0, TokenGuard with a standard token-based API guard could be bypassed on MySQL or MariaDB to authenticate as another user without the API token.
- laravel-debug-page (REASONED; laravel-advisories): Before v12.69.0 and v13.30.0, the debug page allowed cross-site scripting when APP_DEBUG=true.
- laravel-dos-json (REASONED; laravel-advisories): Before v12.74.0 and v13.38.0, a crafted JSON request from an unauthenticated sender could exhaust the PHP workers (GHSA-8h64-cpq2-9h2g).
- laravel-mail-crlf (REASONED; laravel-advisories): From v12.0.0 before v12.60.0, and v13.0.0 through v13.9.0, CRLF injection in the default email rule could let an unauthenticated sender interfere with outbound mail to user-supplied addresses (GHSA-5vg9-5847-vvmq).
- laravel-passkey-totp (REASONED; laravel-docs13, laravel-fortify, laravel-passkeys): At Fortify v1.45.0, which the React starter kit requires at least, with laravel/passkeys v0.3.1, the passkey login route logs the user in without the two-factor challenge. Guide advice: where policy requires TOTP on every login, remove the passkey feature.
- laravel-passkey-confirm (REASONED; laravel-docs13): The 13.x Fortify page says a passkey can satisfy the password confirmation that guards the two-factor settings. The starter kits page says the React, Svelte and Vue kits also need the frontend passkey references removed, or the build fails.
- laravel-serialization (REASONED; laravel, laravel12, skeleton12, skeleton13): The v13.11.0 skeleton sets session serialization to json and cache serializable_classes to false, against APP_KEY-leak gadget chains; v12.12.2 has neither. At v13.49.0 and v12.78.0 a missing key means php sessions and unrestricted cache classes. Guide advice: keep json, and keep false or a short list of classes.
- laravel-serialization-switch (REASONED; laravel, laravel12): With session serialization json, the framework reads a session stored in PHP format as empty, so expect users to have to sign in again and everything else in the session, such as a cart, is gone. The next save writes over it, so switching back does not restore a session saved in the meantime.
- laravel-serialization-prepare (REASONED; laravel, laravel12): Guide advice: on an existing site, first find code that puts objects in the session or cache. Change code that puts objects in the session. For the cache, change the code, or list its classes in serializable_classes instead of false.
- laravel-serialization-order (REASONED; laravel, laravel12): Guide advice: before clearing the cache, check that its store holds no sessions, locks or data you cannot rebuild. Make the switch on all servers together, rebuild the configuration cache, then clear the cache.
- laravel-serializable-list (REASONED; laravel, laravel12): The cache serializable_classes setting is passed to unserialize, so it can also be a list of allowed classes. The APC and Memcached stores are built without it. There it gives no protection. If you rely on it, use the database or DynamoDB store, or Redis without a phpredis serializer.
- laravel-prefix-header (REASONED; laravel-advisories): Before v12.76.0 and v13.46.0, X-Forwarded-Prefix from a trusted proxy could point generated URLs and password reset links at another host, which TrustHosts does not detect, and could inject markup through Vite asset tags.
- laravel-prefix-forge (REASONED; laravel-advisories): GHSA-mgcq-m6gm-6rf9 also names applications with no proxy configuration served on Forge or Vapor hostnames.
- laravel-ip-spoofing (REASONED; laravel-advisories): After v13.19.0 and before v13.45.0, trusting all proxies let a client spoof its IP address. Before v12.73.0 and v13.43.0, so could a visitor where no trusted proxies were configured and the web server accepted any hostname.
- laravel-proxy-chain (REASONED; laravel, laravel12): At v13.49.0 and v12.78.0, trusting '*' trusts only the address that connects, so behind two chained proxies the client address is the outer proxy's. Guide advice: list both proxies, and only your proxies, as any host in a listed range is trusted.
- fortify-limiter (REASONED; laravel-docs13): The 13.x Fortify page says that with a custom login limiter configured, Fortify applies the throttle middleware to its login route itself.
- fortify-passkeys (REASONED; laravel-docs13, laravel-fortify, laravel-passkeys): The 13.x starter kits enable passkeys by default for sign-in instead of a password, and at Fortify v1.45.0 with laravel/passkeys v0.3.1 a passkey sign-in does not ask for a TOTP code. Guide advice: where policy requires TOTP on every login, remove the feature. Agent Kit includes no user authentication.
- laravel-hosts-at (REASONED; laravel12): In v12.78.0, trustHosts applies subdomains only when at is given. Guide advice: keep the at argument.
- laravel-upload-names (REASONED; laravel-docs13, laravel-docs12): The 13.x storage page warns never to derive the storeAs or putFileAs filename from user input. The 13.x nginx example returns 404 for .php paths other than index.php; the 12.x example has no such rule.
- laravel-signed-urls (REASONED; laravel-advisories): A signed read URL for a private local file could be replayed as an upload before v12.67.0 and v13.26.0. Signed URL expiry could be bypassed before v12.72.0 and v13.41.0, and for local temporary URLs before v12.61.1 and v13.12.0.

````json
{
  "schema": 1,
  "checked": "2026-12-26",
  "documentation_checked": "2026-09",
  "body_sha256": "f71e6361626191ea246cfdbb2e0e41b34e0492664983cb1eba2f43f1888dddb3",
  "components": {
    "php8": {
      "name": "PHP native configuration",
      "basis": "8.x",
      "sources": {
        "s89c799077b82": "https://www.php.net/manual/en/errorfunc.configuration.php",
        "s5a3f7bde8338": "https://www.php.net/manual/en/info.configuration.php",
        "sc9e417e2ad6f": "https://www.php.net/manual/en/ini.core.php",
        "s2e692b7c86a6": "https://www.php.net/manual/en/install.fpm.configuration.php",
        "s000e155a7b25": "https://www.php.net/manual/en/session.configuration.php"
      }
    },
    "template84": {
      "name": "PHP production template",
      "basis": "8.4",
      "sources": {
        "sd72e3d69551f": "https://raw.githubusercontent.com/php/php-src/d313ad6098430f4e61f0121a9e7ab392d195e4e4/php.ini-production"
      }
    },
    "template83": {
      "name": "PHP production template",
      "basis": "8.3",
      "sources": {
        "sea3d3a4ea486": "https://raw.githubusercontent.com/php/php-src/b94f9f68a610e0fca5f2fea5bfa7c7d6d3d5a847/php.ini-production"
      }
    },
    "laravel": {
      "name": "Laravel",
      "basis": "v13.49.0",
      "sources": {
        "s98e7a72d619a": "https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Cache/DatabaseStore.php#L568-L581",
        "s71ffbee52e43": "https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Cache/DynamoDbStore.php#L549-L564",
        "s1580d055dfdc": "https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Cache/RedisStore.php#L670-L681",
        "s5f64f77e4734": "https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Cache/RedisStore.php#L706-L713",
        "s7c10c11f494b": "https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Redis/Connections/PacksPhpRedisValues.php#L136-L140",
        "sb1d07fed4ada": "https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Cache/FileStore.php#L445-L452",
        "s90e3e5502d4e": "https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Session/Store.php#L228-L231",
        "s62350db797b4": "https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Session/Store.php#L186-L197",
        "s7b56b9b479bf": "https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Http/Middleware/TrustProxies.php#L152-L155",
        "saf17e76780a0": "https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Http/Middleware/TrustProxies.php#L117-L119",
        "s6af16e9a5803": "https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Cache/CacheManager.php#L310-L324",
        "sa6bf6a49e888": "https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Cache/CacheManager.php#L161-L166",
        "s44237572f1bb": "https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Cache/CacheManager.php#L445-L450",
        "s0ddacaf03013": "https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Session/Store.php#L131-L146",
        "s9d1beb60522c": "https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Session/SessionManager.php#L200-L223",
        "sc3f08e36527d": "https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Cache/CacheManager.php#L447-L450",
        "s2129142afd3d": "https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Cache/RateLimiting/Limit.php",
        "s4f80aec2e375": "https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Foundation/Configuration/Middleware.php",
        "sc434f14ca99e": "https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Support/Facades/RateLimiter.php",
        "s4d64133802a6": "https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Support/Facades/Route.php",
        "sbb0f6a3e5822": "https://github.com/laravel/framework/blob/v13.49.0/src/Illuminate/Support/Facades/URL.php"
      }
    },
    "laravel12": {
      "name": "Laravel",
      "basis": "v12.78.0",
      "sources": {
        "sa634c3059f6c": "https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Cache/DatabaseStore.php#L540-L553",
        "sb0c1f533608f": "https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Cache/DynamoDbStore.php#L513-L528",
        "sa90cee63db68": "https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Cache/RedisStore.php#L495-L506",
        "sad89f2474613": "https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Cache/RedisStore.php#L531-L538",
        "s248af1c64ff4": "https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Redis/Connections/PacksPhpRedisValues.php#L130-L134",
        "s3b7f4f8ca139": "https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Cache/FileStore.php#L394-L401",
        "sb527b9a350ad": "https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Session/Store.php#L223-L226",
        "s6b399bad1cb1": "https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Session/Store.php#L181-L192",
        "s0e27b2a19276": "https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Http/Middleware/TrustProxies.php#L154-L157",
        "s6c13fbc20037": "https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Http/Middleware/TrustProxies.php#L117-L119",
        "s7f3e8d9bc2b5": "https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Cache/CacheManager.php#L304-L319",
        "sb9bb4e95ceb9": "https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Cache/CacheManager.php#L164-L169",
        "s21ed0dc4ea14": "https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Session/Store.php#L126-L141",
        "se120e18ca7b1": "https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Session/SessionManager.php#L194-L217",
        "sc185f593a91d": "https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Cache/CacheManager.php#L448-L451",
        "s70548a8767b5": "https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Cache/RateLimiting/Limit.php",
        "saf2a188c39c6": "https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Foundation/Configuration/Middleware.php",
        "sde08000e186e": "https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Support/Facades/RateLimiter.php",
        "s4299b99c3841": "https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Support/Facades/Route.php",
        "sf4a841047b38": "https://github.com/laravel/framework/blob/v12.78.0/src/Illuminate/Support/Facades/URL.php"
      }
    },
    "laravel-docs13": {
      "name": "Laravel documentation",
      "basis": "13.x",
      "sources": {
        "safc7d22d6f68": "https://github.com/laravel/react-starter-kit/blob/f7ff694225c3bfc8de436ef1f9b5bc3cac3443ef/composer.json",
        "se6b334831181": "https://raw.githubusercontent.com/laravel/docs/13.x/configuration.md",
        "sf934afe0676b": "https://raw.githubusercontent.com/laravel/docs/13.x/deployment.md",
        "s6e49d70f63b7": "https://raw.githubusercontent.com/laravel/docs/13.x/encryption.md",
        "s7fd907602b2f": "https://raw.githubusercontent.com/laravel/docs/13.x/filesystem.md",
        "s96bb9e319052": "https://raw.githubusercontent.com/laravel/docs/13.x/fortify.md",
        "s203cf33fcf5f": "https://raw.githubusercontent.com/laravel/docs/13.x/hashing.md",
        "s4e2763019d7a": "https://raw.githubusercontent.com/laravel/docs/13.x/requests.md",
        "safaef8b2f7b9": "https://raw.githubusercontent.com/laravel/docs/13.x/routing.md",
        "s0d1bb93db672": "https://raw.githubusercontent.com/laravel/docs/13.x/socialite.md",
        "s3cea8db7fc8f": "https://raw.githubusercontent.com/laravel/docs/13.x/starter-kits.md",
        "sf6ff6c3bebd0": "https://raw.githubusercontent.com/laravel/docs/13.x/telescope.md"
      }
    },
    "laravel-docs12": {
      "name": "Laravel documentation",
      "basis": "12.x",
      "sources": {
        "sf0448f3d4665": "https://api.laravel.com/docs/12.x/Illuminate/Routing/UrlGenerator.html",
        "s4e846bd588a8": "https://laravel.com/framework/docs/12.x/configuration",
        "s6510c1aa8d96": "https://laravel.com/framework/docs/12.x/deployment",
        "sb3e2d08bd07d": "https://laravel.com/framework/docs/12.x/encryption",
        "s879d69d64852": "https://laravel.com/framework/docs/12.x/filesystem",
        "sc58ba221e3cd": "https://laravel.com/framework/docs/12.x/fortify",
        "sdf4ba04ddcda": "https://laravel.com/framework/docs/12.x/hashing",
        "s517839d232ec": "https://laravel.com/framework/docs/12.x/requests",
        "s248fef722141": "https://laravel.com/framework/docs/12.x/routing",
        "s003198079bdd": "https://laravel.com/framework/docs/12.x/socialite",
        "sb3e846095c54": "https://laravel.com/framework/docs/12.x/starter-kits",
        "sd7d2287b5d35": "https://laravel.com/framework/docs/12.x/telescope"
      }
    },
    "skeleton13": {
      "name": "Laravel application skeleton",
      "basis": "v13.11.0",
      "sources": {
        "sc90857f51ca9": "https://github.com/laravel/laravel/blob/v13.11.0/composer.json",
        "s8c78b83b0189": "https://github.com/laravel/laravel/blob/v13.11.0/config/cache.php",
        "s07b640be1020": "https://github.com/laravel/laravel/blob/v13.11.0/config/session.php"
      }
    },
    "skeleton12": {
      "name": "Laravel application skeleton",
      "basis": "v12.12.2",
      "sources": {
        "sc8aa1735b122": "https://github.com/laravel/laravel/blob/v12.12.2/composer.json",
        "s879a14527e06": "https://github.com/laravel/laravel/blob/v12.12.2/config/cache.php",
        "s2e0b2eefb3b0": "https://github.com/laravel/laravel/blob/v12.12.2/config/session.php"
      }
    },
    "php": {
      "name": "PHP documentation",
      "basis": "unknown",
      "sources": {
        "s09fdbeba0867": "https://www.php.net/manual/en/curl.constants.php",
        "s5840a5a0a848": "https://www.php.net/manual/en/features.commandline.options.php",
        "s9aaf20593939": "https://www.php.net/manual/en/features.commandline.webserver.php",
        "s3cbc65590d52": "https://www.php.net/manual/en/features.file-upload.common-pitfalls.php",
        "s6f3e55d536e7": "https://www.php.net/manual/en/filesystem.configuration.php",
        "s50f85ff4fbd1": "https://www.php.net/manual/en/function.password-hash.php",
        "s625cd1d40655": "https://www.php.net/manual/en/function.session-regenerate-id.php",
        "s2f1c806d037c": "https://www.php.net/manual/en/function.trigger-error.php",
        "s7b2c2c19835d": "https://www.php.net/manual/en/security.hiding.php",
        "s8664dc56a028": "https://www.php.net/manual/en/session.security.ini.php"
      }
    },
    "debugbar": {
      "name": "Laravel Debugbar",
      "basis": "unknown",
      "sources": {
        "s7099781fdf4a": "https://github.com/fruitcake/laravel-debugbar"
      }
    },
    "fail2ban": {
      "name": "fail2ban",
      "basis": "1.1.1",
      "sources": {
        "s0470655e109b": "https://github.com/fail2ban/fail2ban/blob/1.1.1/man/jail.conf.5#L187-L200",
        "s9b3b926fe020": "https://github.com/fail2ban/fail2ban/blob/1.1.1/config/jail.conf#L378-L384",
        "sdb5f6f355db6": "https://github.com/fail2ban/fail2ban/blob/1.1.1/config/filter.d/nginx-limit-req.conf#L48-L49"
      }
    },
    "curl": {
      "name": "curl manual",
      "basis": "7.75.0",
      "sources": {
        "s2b2686afaf41": "https://curl.se/docs/manpage.html"
      }
    },
    "laravel-fortify": {
      "name": "Laravel Fortify source",
      "basis": "v1.45.0",
      "sources": {
        "sab7e96041091": "https://github.com/laravel/fortify/blob/v1.45.0/routes/routes.php#L180-L200"
      }
    },
    "laravel-passkeys": {
      "name": "laravel/passkeys source",
      "basis": "v0.3.1",
      "sources": {
        "saf26c26fdde9": "https://github.com/laravel/passkeys-server/blob/v0.3.1/src/Http/Controllers/PasskeyLoginController.php#L43-L67"
      }
    },
    "laravel-advisories": {
      "name": "laravel/framework security advisories",
      "basis": "unknown",
      "sources": {
        "s61f37dc96fc9": "https://github.com/laravel/framework/security/advisories/GHSA-5vg9-5847-vvmq",
        "s8d2eaa95bea7": "https://github.com/laravel/framework/security/advisories/GHSA-8h64-cpq2-9h2g",
        "s0c2210108fe6": "https://github.com/laravel/framework/pull/62811",
        "s2a568fd63b2f": "https://github.com/laravel/framework/pull/62714",
        "s5042c8901f6f": "https://github.com/laravel/framework/pull/62713",
        "s6672ceb2f2fd": "https://github.com/laravel/framework/security/advisories/GHSA-4829-mfp9-g3rr",
        "s6272331efe89": "https://github.com/laravel/framework/security/advisories/GHSA-559m-v249-7qw2",
        "sda07d0bc1ae1": "https://github.com/laravel/framework/security/advisories/GHSA-584h-q53v-xhgf",
        "sa287183bdc91": "https://github.com/laravel/framework/security/advisories/GHSA-6rv8-qj5v-p8ch",
        "s82f71cc733db": "https://github.com/laravel/framework/security/advisories/GHSA-crmm-hgp2-wgrp",
        "s5cd314aa62ac": "https://github.com/laravel/framework/security/advisories/GHSA-f9x3-7vq9-cph6",
        "sa2a6a421b729": "https://github.com/laravel/framework/security/advisories/GHSA-ghf7-h74p-xxrm",
        "sa2f66dde72b9": "https://github.com/laravel/framework/security/advisories/GHSA-gvpq-g4gw-8p4x",
        "sa01791d99361": "https://github.com/laravel/framework/security/advisories/GHSA-hr84-34m6-4g4j",
        "s0660da79d290": "https://github.com/laravel/framework/security/advisories/GHSA-jh5r-qr3c-85q8",
        "scf4bfb2152bb": "https://github.com/laravel/framework/security/advisories/GHSA-mgcq-m6gm-6rf9",
        "sd3177f39702a": "https://github.com/laravel/framework/security/advisories/GHSA-v5ch-g375-82r6"
      }
    }
  },
  "claims": {
    "fpm-private": {"text": "FPM requires listen per pool; exposed FastCGI permits code execution. The PHP manual says when the web server runs on the same host, a Unix socket should be preferred, and in container setups, the FPM service should not publish its port on the host. Guide advice: use a Unix socket or loopback TCP 9000; never publish container FPM.", "components": ["php8"], "sources": ["php8:s2e692b7c86a6"], "status": "REASONED"},
    "fpm-clients": {"text": "listen.allowed_clients defaults unset, accepting any address; explicitly allow loopback for TCP.", "components": ["php8"], "sources": ["php8:s2e692b7c86a6"], "status": "REASONED"},
    "fpm-socket": {"text": "Unix socket access uses listen.owner, listen.group and listen.mode, default 0660.", "components": ["php8"], "sources": ["php8:s2e692b7c86a6"], "status": "REASONED"},
    "builtin-server": {"text": "The PHP manual says the built-in web server (php -S) is designed to aid application development, is not intended to be a full-featured web server and should not be used on a public network. It runs one single-threaded process unless PHP_CLI_SERVER_WORKERS (PHP 7.4.0+) forks workers for testing. Guide advice: never serve production traffic with it.", "components": ["php"], "sources": ["php:s9aaf20593939", "php:s5840a5a0a848"], "status": "REASONED"},
    "cookie-secure": {"text": "Native session.cookie_secure defaults 0. Guide advice: enable it.", "components": ["php8"], "sources": ["php8:s000e155a7b25"], "status": "REASONED"},
    "cookie-httponly": {"text": "Native session.cookie_httponly defaults 0. Guide advice: enable it.", "components": ["php8"], "sources": ["php8:s000e155a7b25"], "status": "REASONED"},
    "cookie-samesite": {"text": "Native session.cookie_samesite defaults empty. Guide advice: choose Lax or Strict.", "components": ["php8"], "sources": ["php8:s000e155a7b25"], "status": "REASONED"},
    "session-strict": {"text": "session.use_strict_mode defaults 0; the PHP manual advises all sites to enable it.", "components": ["php8"], "sources": ["php8:s000e155a7b25"], "status": "REASONED"},
    "session-regenerate": {"text": "Regenerate IDs after login/privilege changes; delete_old_session defaults false. Timestamp expiry avoids immediate deletion.", "components": ["php"], "sources": ["php:s625cd1d40655"], "status": "REASONED"},
    "passwords": {"text": "PASSWORD_DEFAULT currently uses bcrypt; Argon2id needs an Argon2 build. Verify/rehash passwords and allow growing hashes, suggested 255 bytes.", "components": ["php"], "sources": ["php:s50f85ff4fbd1"], "status": "REASONED"},
    "plain-auth": {"text": "Guide assessment: cited PHP password and session functions lack login-attempt throttling (no claim about every PHP extension or application). Guide advice: a proxy limiter or fail2ban jail over app/proxy failure logs (cited sources establish no filter for this login form or log format) and for plain-PHP MFA a TOTP library or an MFA-requiring identity layer in front; no PHP TOTP library is pinned.", "components": ["php", "fail2ban"], "sources": ["php:s50f85ff4fbd1", "php:s8664dc56a028", "fail2ban:s0470655e109b", "fail2ban:s9b3b926fe020", "fail2ban:sdb5f6f355db6"], "status": "REASONED"},
    "laravel-debug": {"text": "The Laravel deployment documentation advises APP_DEBUG=false in production; debug mode exposes configuration values. Guide advice: set APP_ENV=production and HTTPS APP_URL.", "components": ["laravel-docs13", "laravel-docs12"], "sources": ["laravel-docs13:se6b334831181", "laravel-docs12:s4e846bd588a8", "laravel-docs13:sf934afe0676b", "laravel-docs12:s6510c1aa8d96"], "status": "REASONED"},
    "laravel-key": {"text": "The Laravel documentation advises generating APP_KEY with artisan key:generate. Guide advice: list old keys in APP_PREVIOUS_KEYS during rotation.", "components": ["laravel-docs13", "laravel-docs12"], "sources": ["laravel-docs13:s6e49d70f63b7", "laravel-docs12:sb3e2d08bd07d"], "status": "REASONED"},
    "laravel-secure": {"text": "Guide advice: set SESSION_SECURE_COOKIE=true. The session secure configuration has no default.", "components": ["skeleton13", "skeleton12"], "sources": ["skeleton13:s07b640be1020", "skeleton12:s2e0b2eefb3b0"], "status": "REASONED"},
    "laravel-httponly": {"text": "SESSION_HTTP_ONLY defaults true. Guide advice: retain it.", "components": ["skeleton13", "skeleton12"], "sources": ["skeleton13:s07b640be1020", "skeleton12:s2e0b2eefb3b0"], "status": "REASONED"},
    "laravel-samesite": {"text": "SESSION_SAME_SITE defaults lax; strict suits admin-only apps.", "components": ["skeleton13", "skeleton12"], "sources": ["skeleton13:s07b640be1020", "skeleton12:s2e0b2eefb3b0"], "status": "REASONED"},
    "laravel-proxy": {"text": "Laravel 13.x and 12.x trustProxies names proxies in bootstrap/app.php; wildcard trust requires exclusive proxy reachability.", "components": ["laravel-docs13", "laravel-docs12", "laravel", "laravel12"], "sources": ["laravel-docs13:s4e2763019d7a", "laravel-docs12:s517839d232ec", "laravel:s4f80aec2e375", "laravel12:saf2a188c39c6"], "status": "REASONED"},
    "laravel-urls": {"text": "URL::forceHttps() or forceScheme(https) in a provider boot method forces generated HTTPS URLs.", "components": ["laravel", "laravel12", "laravel-docs12"], "sources": ["laravel:sbb0f6a3e5822", "laravel12:sf4a841047b38", "laravel-docs12:sf0448f3d4665"], "status": "REASONED"},
    "laravel-hashes": {"text": "Hash::make/check default to bcrypt; HASH_DRIVER=argon2id switches it and needsRehash detects upgrades. HASH_VERIFY=false disables rejection of other algorithms.", "components": ["laravel-docs13", "laravel-docs12"], "sources": ["laravel-docs13:s203cf33fcf5f", "laravel-docs12:sdf4ba04ddcda"], "status": "REASONED"},
    "laravel-limiter": {"text": "Guide advice: define a five-per-minute login limiter keyed by email plus IP; attach throttle:login to the real route.", "components": ["laravel-docs13", "laravel-docs12", "laravel", "laravel12"], "sources": ["laravel-docs13:safaef8b2f7b9", "laravel-docs12:s248fef722141", "laravel:s2129142afd3d", "laravel:sc434f14ca99e", "laravel:s4d64133802a6", "laravel12:s70548a8767b5", "laravel12:sde08000e186e", "laravel12:s4299b99c3841"], "status": "REASONED"},
    "fortify-login": {"text": "13.x and 12.x starter kits use Fortify, which throttles username plus IP and regenerates session IDs on login; standalone Fortify omits views.", "components": ["laravel-docs13", "laravel-docs12"], "sources": ["laravel-docs13:s96bb9e319052", "laravel-docs12:sc58ba221e3cd", "laravel-docs13:s3cea8db7fc8f", "laravel-docs12:sb3e846095c54"], "status": "REASONED"},
    "fortify-mfa": {"text": "Fortify twoFactorAuthentication with confirm and confirmPassword supplies TOTP and recovery codes.", "components": ["laravel-docs13", "laravel-docs12"], "sources": ["laravel-docs13:s96bb9e319052", "laravel-docs12:sc58ba221e3cd", "laravel-docs13:s3cea8db7fc8f", "laravel-docs12:sb3e846095c54"], "status": "REASONED"},
    "socialite": {"text": "Socialite supplies OAuth providers; community packages supply OIDC. Guide advice: use HTTPS callbacks and linked allowlist/token checks.", "components": ["laravel-docs13", "laravel-docs12"], "sources": ["laravel-docs13:s0d1bb93db672", "laravel-docs12:s003198079bdd"], "status": "REASONED"},
    "laravel-cache": {"text": "Keep plaintext .env untracked, as the Laravel documentation advises. Cached config does not load .env. The documentation advises only calling the env function from within your application's configuration (config) files and running the config:cache command as part of your production deployment process. Guide advice: build config/route caches after production inputs and rebuild on changes.", "components": ["laravel-docs13", "laravel-docs12"], "sources": ["laravel-docs13:se6b334831181", "laravel-docs12:s4e846bd588a8", "laravel-docs13:sf934afe0676b", "laravel-docs12:s6510c1aa8d96"], "status": "REASONED"},
    "laravel-hosts": {"text": "Laravel accepts arbitrary Host headers by default; the Laravel documentation advises restricting hosts at the web server. Guide advice: add anchored TrustHosts with subdomains:false.", "components": ["laravel-docs13", "laravel-docs12"], "sources": ["laravel-docs13:s4e2763019d7a", "laravel-docs12:s517839d232ec"], "status": "REASONED"},
    "debug-tools": {"text": "The Debugbar README highly recommends not installing it in production. Guide advice: omit Telescope from production as well. Telescope local-only installation includes conditional provider registration.", "components": ["laravel-docs13", "laravel-docs12", "debugbar"], "sources": ["laravel-docs13:sf6ff6c3bebd0", "laravel-docs12:sd7d2287b5d35", "debugbar:s7099781fdf4a"], "status": "REASONED"},
    "curl-peer": {"text": "CURLOPT_SSL_VERIFYPEER defaults true. Guide advice: retain certificate verification.", "components": ["php"], "sources": ["php:s09fdbeba0867"], "status": "REASONED"},
    "curl-host": {"text": "CURLOPT_SSL_VERIFYHOST defaults 2; the PHP manual advises keeping it at 2 in production to retain hostname checks. Guide advice: use CURLOPT_CAINFO for an internal CA.", "components": ["php"], "sources": ["php:s09fdbeba0867"], "status": "REASONED"},
    "display-errors": {"text": "PHP 8.x display_errors defaults On; the PHP manual advises never using it on production systems, so set Off before execution. ini_set cannot hide a fatal error preventing it from running.", "components": ["php8"], "sources": ["php8:s89c799077b82"], "status": "REASONED"},
    "startup-errors": {"text": "display_startup_errors defaults On since PHP 8.0.0, previously Off; the PHP manual strongly recommends keeping it off except for debugging. Guide advice: set Off.", "components": ["php8"], "sources": ["php8:s89c799077b82"], "status": "REASONED"},
    "log-errors": {"text": "log_errors defaults Off; the PHP manual strongly advises error logging instead of display on production sites, to a file writable by the web server's user. Guide advice: enable it with a protected, pre-created log outside the document root and rotation. Unset error_log uses the SAPI logger.", "components": ["php8"], "sources": ["php8:s89c799077b82"], "status": "REASONED"},
    "error-reporting": {"text": "error_reporting defaults E_ALL since PHP 8.0.0. Guide advice: retain reporting into logs. Package/template/deployment overrides can differ.", "components": ["php8"], "sources": ["php8:s89c799077b82"], "status": "REASONED"},
    "php-banner": {"text": "expose_php defaults On; Off suppresses PHP own X-Powered-By header, not other layers or all application identification.", "components": ["php8", "php"], "sources": ["php8:sc9e417e2ad6f", "php:s7b2c2c19835d"], "status": "REASONED"},
    "production-template": {"text": "PHP 8.4 production template disables display and enables logging, but uses E_ALL & ~E_DEPRECATED and leaves expose_php enabled.", "components": ["template84"], "sources": ["template84:sd72e3d69551f"], "status": "REASONED"},
    "disable-functions": {"text": "disable_functions defaults empty. Guide advice: test the listed process-function restrictions. Since PHP 8.0 definitions disappear and userland can redefine them; internal functions only, not a security boundary.", "components": ["php8"], "sources": ["php8:sc9e417e2ad6f"], "status": "REASONED"},
    "url-fopen": {"text": "allow_url_fopen defaults On. Guide advice: disable unnecessary URL wrappers after compatibility tests, not as a general egress policy.", "components": ["php"], "sources": ["php:s6f3e55d536e7"], "status": "REASONED"},
    "url-include": {"text": "allow_url_include defaults Off, deprecated since PHP 7.4. Guide advice: retain Off. URL includes also require allow_url_fopen.", "components": ["php"], "sources": ["php:s6f3e55d536e7"], "status": "REASONED"},
    "basedir": {"text": "open_basedir defaults NULL; using it disables realpath caching. Guide advice: allow required paths, retain OS isolation and account for that. PHP 8.3 rejects runtime .. components.", "components": ["php8"], "sources": ["php8:sc9e417e2ad6f"], "status": "REASONED"},
    "fpm-extensions": {"text": "PHP 8.x FPM security.limit_extensions defaults .php .phar; the PHP manual advises limiting it to .php, which still permits uploaded PHP dispatched by the server.", "components": ["php8"], "sources": ["php8:s2e692b7c86a6"], "status": "REASONED"},
    "upload-execution": {"text": "Guide advice: separate writable uploads from code, preferably outside the document root; server mappings must forbid PHP execution, including aliases/symlinks.", "components": ["php8", "laravel-docs13", "laravel-docs12"], "sources": ["php8:s2e692b7c86a6", "laravel-docs13:s7fd907602b2f", "laravel-docs12:s879d69d64852"], "status": "REASONED"},
    "laravel-storage": {"text": "Laravel 13.x and 12.x local disk defaults storage/app/private; public disk uses storage/app/public via public/storage, which does not itself prevent PHP execution.", "components": ["laravel-docs13", "laravel-docs12"], "sources": ["laravel-docs13:s7fd907602b2f", "laravel-docs12:s879d69d64852"], "status": "REASONED"},
    "upload-size": {"text": "upload_max_filesize defaults 2M per file; post_max_size must allow multipart overhead.", "components": ["php8"], "sources": ["php8:sc9e417e2ad6f"], "status": "REASONED"},
    "post-size": {"text": "post_max_size defaults 8M; excess leaves POST and FILES empty and must be rejected by the app.", "components": ["php8"], "sources": ["php8:sc9e417e2ad6f"], "status": "REASONED"},
    "upload-count": {"text": "max_file_uploads defaults 20; twenty maximum-sized files need not fit the POST limit.", "components": ["php8", "php"], "sources": ["php8:sc9e417e2ad6f", "php:s3cbc65590d52"], "status": "REASONED"},
    "memory-limit": {"text": "memory_limit defaults 128M; the PHP manual says it should generally be larger than post_max_size; -1 removes the bound.", "components": ["php8"], "sources": ["php8:sc9e417e2ad6f"], "status": "REASONED"},
    "input-vars": {"text": "max_input_vars defaults 1000 separately for GET, POST and COOKIE; excess is warned/truncated, not a general JSON limit.", "components": ["php8"], "sources": ["php8:s5a3f7bde8338"], "status": "REASONED"},
    "execution-time": {"text": "max_execution_time defaults 30 for web and 0 for CLI; platform/build accounting can exclude I/O, not a portable wall-clock deadline.", "components": ["php8"], "sources": ["php8:s5a3f7bde8338"], "status": "REASONED"},
    "input-time": {"text": "max_input_time defaults -1, using max_execution_time; 0 is unlimited. Example and production template select 60 seconds.", "components": ["php8", "template84"], "sources": ["php8:s5a3f7bde8338", "template84:sd72e3d69551f"], "status": "REASONED"},
    "upload-time": {"text": "Test slow/multiple uploads and coordinate server size/time limits. Per-request bounds do not replace capacity controls or rate limiting.", "components": ["php"], "sources": ["php:s3cbc65590d52"], "status": "REASONED"},
    "fpm-timeout": {"text": "request_terminate_timeout defaults 0, disabled; example selects 60s as app policy and kills overlong workers.", "components": ["php8"], "sources": ["php8:s2e692b7c86a6"], "status": "REASONED"},
    "fpm-finished": {"text": "request_terminate_timeout_track_finished defaults no; yes extends the limit past fastcgi_finish_request and into shutdown work.", "components": ["php8"], "sources": ["php8:s2e692b7c86a6"], "status": "REASONED"},
    "session-gc": {"text": "Native gc_maxlifetime defaults 1440 seconds; probabilistic collection is not auth expiry. Use timestamp expiry/cleanup; shared paths can inherit shorter lifetimes.", "components": ["php8", "php"], "sources": ["php8:s000e155a7b25", "php:s8664dc56a028"], "status": "REASONED"},
    "session-lifetime": {"text": "Native cookie_lifetime defaults 0, a browser-session cookie; Laravel uses config/session.php rather than native storage/lifetime directives.", "components": ["php8", "skeleton13", "skeleton12"], "sources": ["php8:s000e155a7b25", "skeleton13:s07b640be1020", "skeleton12:s2e0b2eefb3b0"], "status": "REASONED"},
    "session-only-cookies": {"text": "session.use_only_cookies defaults 1 and excludes GET/POST IDs. Guide advice: retain it. Disabling it is deprecated from PHP 8.4.", "components": ["php8"], "sources": ["php8:s000e155a7b25"], "status": "REASONED"},
    "session-storage": {"text": "Default files handler needs a private worker-writable directory outside the document root; dedicated-account mode 0700, default file mode 0600, separate untrusted-app identities.", "components": ["php8"], "sources": ["php8:s000e155a7b25"], "status": "REASONED"},
    "session-sid-length": {"text": "PHP 8.x session.sid_length defaults 32; changes are deprecated from 8.4. PHP 8.3 production template sets 26.", "components": ["php8", "template83"], "sources": ["php8:s000e155a7b25", "template83:sea3d3a4ea486"], "status": "REASONED"},
    "session-sid-bits": {"text": "PHP 8.x session.sid_bits_per_character defaults 4; changes are deprecated from 8.4. PHP 8.3 production template sets 5.", "components": ["php8", "template83"], "sources": ["php8:s000e155a7b25", "template83:sea3d3a4ea486"], "status": "REASONED"},
    "verify-listener": {"text": "Guide advice: inventory all FPM listeners: Unix socket or loopback TCP 9000 only.", "components": ["php8"], "sources": ["php8:s2e692b7c86a6"], "status": "REASONED", "verify": [1]},
    "verify-tls": {"text": "The TLS probe distinguishes cited exit=60 certificate failure from reasoned exit=0 success without -k; linked fronting-server guides supply TLS configuration.", "components": ["curl"], "sources": ["curl:s2b2686afaf41"], "status": "REASONED", "verify": [1]},
    "verify-cookies": {"text": "Guide advice: inspect login Set-Cookie for Secure, HttpOnly and SameSite=Lax.", "components": ["php8", "skeleton13", "skeleton12"], "sources": ["php8:s000e155a7b25", "skeleton13:s07b640be1020", "skeleton12:s2e0b2eefb3b0"], "status": "REASONED", "verify": [1]},
    "verify-auth": {"text": "Guide advice: anonymous protected routes must deny or redirect to login without protected content; require authorized success and isolated auth-removal control. Unrelated redirects/errors and anonymous Set-Cookie do not establish authentication.", "components": ["laravel-docs13", "laravel-docs12"], "sources": ["laravel-docs13:s96bb9e319052", "laravel-docs12:sc58ba221e3cd"], "status": "REASONED", "verify": [2]},
    "verify-config": {"text": "CLI does not establish web SAPI/FPM settings. Guide advice: inspect CLI ini/settings against installed E_ALL and do not publish phpinfo.", "components": ["php", "php8"], "sources": ["php:s5840a5a0a848", "php8:s89c799077b82", "php8:s2e692b7c86a6"], "status": "REASONED", "verify": [3]},
    "verify-banner": {"text": "Fixture should give HTTP 200; expose_php On should show PHP header unless stripped, Off must hide it. Proxy stripping in both states needs SAPI inspection.", "components": ["php"], "sources": ["php:s7b2c2c19835d", "php:s2f1c806d037c"], "status": "REASONED", "verify": [4]},
    "verify-error": {"text": "Native warning fixture must disclose canary with display_errors On, then return reached marker without diagnostics and log the warning after hardening. Errors/missing logs/blank bodies are inconclusive; startup/parse errors untested.", "components": ["php8", "php"], "sources": ["php8:s89c799077b82", "php:s2f1c806d037c"], "status": "REASONED", "verify": [5]},
    "verify-laravel-error": {"text": "Guide advice: repeat body probe with controlled Laravel exception, rebuild config cache after APP_DEBUG changes, and require generic response plus protected log. Native fixture does not test framework errors.", "components": ["laravel-docs13", "laravel-docs12"], "sources": ["laravel-docs13:se6b334831181", "laravel-docs12:s4e846bd588a8", "laravel-docs13:sf934afe0676b", "laravel-docs12:s6510c1aa8d96"], "status": "REASONED", "verify": [5]},
    "verify-curl-version": {"text": "The exitcode and errormsg write-out variables require curl 7.75.0 or later per the curl manual.", "components": ["curl"], "sources": ["curl:s2b2686afaf41"], "status": "REASONED", "verify": [1, 2, 4, 5]},
    "laravel-releases": {"text": "The lowest releases that hold the fixes of the laravel/framework advisories read are v12.77.0 and v13.46.0. Guide advice: run the newest release. The skeleton constraints ^13.17 and ^12.0 also admit older releases.", "components": ["laravel-advisories", "skeleton12", "skeleton13"], "sources": ["laravel-advisories:s6672ceb2f2fd", "skeleton13:sc90857f51ca9", "skeleton12:sc8aa1735b122"], "status": "REASONED"},
    "laravel-newest": {"text": "v12.78.0 and v13.49.0, the newest at the time of writing, also fix a file validation bypass through colliding input and file keys and the reading of a signed URL expires parameter placed past max_input_vars. Guide advice: run the newest release.", "components": ["laravel-advisories"], "sources": ["laravel-advisories:s5042c8901f6f", "laravel-advisories:s2a568fd63b2f", "laravel-advisories:s0c2210108fe6"], "status": "REASONED"},
    "laravel-newest-scope": {"text": "The file validation fix in v12.78.0 and v13.49.0 covers $request->validate(), form requests and the ValidatesRequests trait, not a direct Validator::make($request->all(), ...) call. Guide advice: validate uploads in one of the covered ways.", "components": ["laravel-advisories"], "sources": ["laravel-advisories:s5042c8901f6f", "laravel-advisories:s2a568fd63b2f"], "status": "REASONED"},
    "laravel-token-guard": {"text": "Before v12.68.0 and v13.29.0, TokenGuard with a standard token-based API guard could be bypassed on MySQL or MariaDB to authenticate as another user without the API token.", "components": ["laravel-advisories"], "sources": ["laravel-advisories:s5cd314aa62ac"], "status": "REASONED"},
    "laravel-debug-page": {"text": "Before v12.69.0 and v13.30.0, the debug page allowed cross-site scripting when APP_DEBUG=true.", "components": ["laravel-advisories"], "sources": ["laravel-advisories:s0660da79d290"], "status": "REASONED"},
    "laravel-dos-json": {"text": "Before v12.74.0 and v13.38.0, a crafted JSON request from an unauthenticated sender could exhaust the PHP workers (GHSA-8h64-cpq2-9h2g).", "components": ["laravel-advisories"], "sources": ["laravel-advisories:s8d2eaa95bea7"], "status": "REASONED"},
    "laravel-mail-crlf": {"text": "From v12.0.0 before v12.60.0, and v13.0.0 through v13.9.0, CRLF injection in the default email rule could let an unauthenticated sender interfere with outbound mail to user-supplied addresses (GHSA-5vg9-5847-vvmq).", "components": ["laravel-advisories"], "sources": ["laravel-advisories:s61f37dc96fc9"], "status": "REASONED"},
    "laravel-passkey-totp": {"text": "At Fortify v1.45.0, which the React starter kit requires at least, with laravel/passkeys v0.3.1, the passkey login route logs the user in without the two-factor challenge. Guide advice: where policy requires TOTP on every login, remove the passkey feature.", "components": ["laravel-docs13", "laravel-fortify", "laravel-passkeys"], "sources": ["laravel-fortify:sab7e96041091", "laravel-passkeys:saf26c26fdde9", "laravel-docs13:safc7d22d6f68"], "status": "REASONED"},
    "laravel-passkey-confirm": {"text": "The 13.x Fortify page says a passkey can satisfy the password confirmation that guards the two-factor settings. The starter kits page says the React, Svelte and Vue kits also need the frontend passkey references removed, or the build fails.", "components": ["laravel-docs13"], "sources": ["laravel-docs13:s96bb9e319052", "laravel-docs13:s3cea8db7fc8f"], "status": "REASONED"},
    "laravel-serialization": {"text": "The v13.11.0 skeleton sets session serialization to json and cache serializable_classes to false, against APP_KEY-leak gadget chains; v12.12.2 has neither. At v13.49.0 and v12.78.0 a missing key means php sessions and unrestricted cache classes. Guide advice: keep json, and keep false or a short list of classes.", "components": ["laravel", "laravel12", "skeleton12", "skeleton13"], "sources": ["skeleton13:s07b640be1020", "skeleton13:s8c78b83b0189", "skeleton12:s2e0b2eefb3b0", "skeleton12:s879a14527e06", "laravel:s9d1beb60522c", "laravel:sc3f08e36527d", "laravel12:se120e18ca7b1", "laravel12:sc185f593a91d"], "status": "REASONED"},
    "laravel-serialization-switch": {"text": "With session serialization json, the framework reads a session stored in PHP format as empty, so expect users to have to sign in again and everything else in the session, such as a cart, is gone. The next save writes over it, so switching back does not restore a session saved in the meantime.", "components": ["laravel", "laravel12"], "sources": ["laravel:s0ddacaf03013", "laravel12:s21ed0dc4ea14", "laravel:s62350db797b4", "laravel:s90e3e5502d4e", "laravel12:s6b399bad1cb1", "laravel12:sb527b9a350ad"], "status": "REASONED"},
    "laravel-serialization-prepare": {"text": "Guide advice: on an existing site, first find code that puts objects in the session or cache. Change code that puts objects in the session. For the cache, change the code, or list its classes in serializable_classes instead of false.", "components": ["laravel", "laravel12"], "sources": ["laravel:s0ddacaf03013", "laravel12:s21ed0dc4ea14", "laravel:s62350db797b4", "laravel:s90e3e5502d4e", "laravel12:s6b399bad1cb1", "laravel12:sb527b9a350ad", "laravel:s44237572f1bb", "laravel:sa6bf6a49e888", "laravel:s6af16e9a5803", "laravel12:sb9bb4e95ceb9", "laravel12:s7f3e8d9bc2b5", "laravel:sb1d07fed4ada", "laravel12:s3b7f4f8ca139", "laravel12:sc185f593a91d"], "status": "REASONED"},
    "laravel-serialization-order": {"text": "Guide advice: before clearing the cache, check that its store holds no sessions, locks or data you cannot rebuild. Make the switch on all servers together, rebuild the configuration cache, then clear the cache.", "components": ["laravel", "laravel12"], "sources": ["laravel:s0ddacaf03013", "laravel12:s21ed0dc4ea14", "laravel:s62350db797b4", "laravel:s90e3e5502d4e", "laravel12:s6b399bad1cb1", "laravel12:sb527b9a350ad", "laravel:s44237572f1bb", "laravel:sa6bf6a49e888", "laravel:s6af16e9a5803", "laravel12:sb9bb4e95ceb9", "laravel12:s7f3e8d9bc2b5", "laravel:sb1d07fed4ada", "laravel12:s3b7f4f8ca139", "laravel12:sc185f593a91d"], "status": "REASONED"},
    "laravel-serializable-list": {"text": "The cache serializable_classes setting is passed to unserialize, so it can also be a list of allowed classes. The APC and Memcached stores are built without it. There it gives no protection. If you rely on it, use the database or DynamoDB store, or Redis without a phpredis serializer.", "components": ["laravel", "laravel12"], "sources": ["laravel:s44237572f1bb", "laravel:sa6bf6a49e888", "laravel:s6af16e9a5803", "laravel12:sb9bb4e95ceb9", "laravel12:s7f3e8d9bc2b5", "laravel:sb1d07fed4ada", "laravel12:s3b7f4f8ca139", "laravel12:sc185f593a91d", "laravel:s98e7a72d619a", "laravel:s71ffbee52e43", "laravel:s1580d055dfdc", "laravel:s5f64f77e4734", "laravel:s7c10c11f494b", "laravel12:sa634c3059f6c", "laravel12:sb0c1f533608f", "laravel12:sa90cee63db68", "laravel12:sad89f2474613", "laravel12:s248af1c64ff4"], "status": "REASONED"},
    "laravel-prefix-header": {"text": "Before v12.76.0 and v13.46.0, X-Forwarded-Prefix from a trusted proxy could point generated URLs and password reset links at another host, which TrustHosts does not detect, and could inject markup through Vite asset tags.", "components": ["laravel-advisories"], "sources": ["laravel-advisories:scf4bfb2152bb", "laravel-advisories:sda07d0bc1ae1", "laravel-advisories:sa2a6a421b729"], "status": "REASONED"},
    "laravel-prefix-forge": {"text": "GHSA-mgcq-m6gm-6rf9 also names applications with no proxy configuration served on Forge or Vapor hostnames.", "components": ["laravel-advisories"], "sources": ["laravel-advisories:scf4bfb2152bb"], "status": "REASONED"},
    "laravel-ip-spoofing": {"text": "After v13.19.0 and before v13.45.0, trusting all proxies let a client spoof its IP address. Before v12.73.0 and v13.43.0, so could a visitor where no trusted proxies were configured and the web server accepted any hostname.", "components": ["laravel-advisories"], "sources": ["laravel-advisories:sa01791d99361", "laravel-advisories:s6272331efe89"], "status": "REASONED"},
    "laravel-proxy-chain": {"text": "At v13.49.0 and v12.78.0, trusting '*' trusts only the address that connects, so behind two chained proxies the client address is the outer proxy's. Guide advice: list both proxies, and only your proxies, as any host in a listed range is trusted.", "components": ["laravel", "laravel12"], "sources": ["laravel:saf17e76780a0", "laravel:s7b56b9b479bf", "laravel12:s6c13fbc20037", "laravel12:s0e27b2a19276"], "status": "REASONED"},
    "fortify-limiter": {"text": "The 13.x Fortify page says that with a custom login limiter configured, Fortify applies the throttle middleware to its login route itself.", "components": ["laravel-docs13"], "sources": ["laravel-docs13:s96bb9e319052"], "status": "REASONED"},
    "fortify-passkeys": {"text": "The 13.x starter kits enable passkeys by default for sign-in instead of a password, and at Fortify v1.45.0 with laravel/passkeys v0.3.1 a passkey sign-in does not ask for a TOTP code. Guide advice: where policy requires TOTP on every login, remove the feature. Agent Kit includes no user authentication.", "components": ["laravel-docs13", "laravel-fortify", "laravel-passkeys"], "sources": ["laravel-docs13:s3cea8db7fc8f", "laravel-docs13:s96bb9e319052", "laravel-fortify:sab7e96041091", "laravel-passkeys:saf26c26fdde9", "laravel-docs13:safc7d22d6f68"], "status": "REASONED"},
    "laravel-hosts-at": {"text": "In v12.78.0, trustHosts applies subdomains only when at is given. Guide advice: keep the at argument.", "components": ["laravel12"], "sources": ["laravel12:saf2a188c39c6"], "status": "REASONED"},
    "laravel-upload-names": {"text": "The 13.x storage page warns never to derive the storeAs or putFileAs filename from user input. The 13.x nginx example returns 404 for .php paths other than index.php; the 12.x example has no such rule.", "components": ["laravel-docs13", "laravel-docs12"], "sources": ["laravel-docs13:s7fd907602b2f", "laravel-docs13:sf934afe0676b", "laravel-docs12:s6510c1aa8d96"], "status": "REASONED"},
    "laravel-signed-urls": {"text": "A signed read URL for a private local file could be replayed as an upload before v12.67.0 and v13.26.0. Signed URL expiry could be bypassed before v12.72.0 and v13.41.0, and for local temporary URLs before v12.61.1 and v13.12.0.", "components": ["laravel-advisories"], "sources": ["laravel-advisories:sa2f66dde72b9", "laravel-advisories:s82f71cc733db", "laravel-advisories:sa287183bdc91", "laravel-advisories:sd3177f39702a"], "status": "REASONED"}
  }
}
````
<!-- version-basis:end -->
