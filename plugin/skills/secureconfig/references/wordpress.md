# WordPress: closing the install window, wp-config.php secrets and salts, file-edit locks, XML-RPC and REST user enumeration, plugin-only login hardening and MFA, HTTPS behind a proxy, updates, uploads, debug.log and the official image

WordPress is a self-hosted PHP content management system with a web installer, an admin dashboard and public XML-RPC and REST endpoints, and it is usually reachable from the internet. This guide helps your AI assistant check that a deployment is configured securely. It covers closing the install window before the site is reachable, keeping `wp-config.php` secrets unique and private, locking the file editors, and closing XML-RPC and user enumeration. It also covers putting login limiting and a second factor in front of the login, declaring HTTPS behind a proxy, keeping updates flowing, and keeping uploads and `debug.log` from becoming code execution or a leak.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/wordpress.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against WordPress (wordpress-develop) 7.2.0 and curl minimum write-out version 7.75.0; 7 further sources are pinned to a commit and 4 carry no recorded version. Metadata reviewed 2026-12-24; documentation checked December 2026. The guide records 33 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

An exposed WordPress that has no `wp-config.php` yet is an admin takeover waiting for its first visitor. `wp-load.php` redirects every request that loads it, except one whose URL contains `setup-config`, to `wp-admin/setup-config.php` (line 78), which takes database settings from the request, and `wp-admin/install.php` then creates the administrator account through `wp_install()` (install.php line 448, upgrade.php lines 49-130). Once installed, an administrator login is one step from PHP code execution, because on a single site the theme and plugin editors and plugin uploads are on unless `wp-config.php` locks them (capabilities.php lines 605-643). WordPress core has no login rate limit, no lockout and no second factor; those come only from plugins or from a layer in front of the site. This guide pins WordPress 7.2.0 at commit `790d8bafc313b3d151e7bb8f0e87749a56c2038e` and the official image sources at docker-library/wordpress commit `d1af2245d896ffcac6a9f49565ddc3aac126d903`, and covers the release tarball behind Apache or nginx and the official `wordpress` image. It covers a single-site installation only and does not cover Multisite, WooCommerce or hosted WordPress. [wp-config.php lookup and setup redirect](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-load.php#L40-L101), [file-editor capability lock](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/capabilities.php#L605-L618), [install.php wp_install() call](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/install.php#L448-L448), [wp_install() administrator account](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/includes/upgrade.php#L49-L130), [file-mod case list](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/capabilities.php#L619-L643).

## 1. Close the install window before the site is reachable

When `wp-config.php` exists neither in `ABSPATH` nor one directory above it (with no `wp-settings.php` there), `wp-load.php` redirects to `wp-admin/setup-config.php` (lines 47-55 and 75-81). The setup screen posts its database form to `setup-config.php?step=2` (line 241) and, when the directory is writable, opens `wp-config.php` for writing and writes the generated configuration into it (lines 479-494). Once a `wp-config.php` exists, the same screen stops with "The file wp-config.php already exists" (lines 26-61). The installer then refuses a second run with "You appear to have already installed WordPress" once `is_blog_installed()` is true (lines 221-230). [wp-load.php](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-load.php#L40-L101), [setup-config.php exists check](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/setup-config.php#L22-L61), [setup-config.php form](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/setup-config.php#L241-L241), [setup-config.php write](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/setup-config.php#L474-L494), [install.php gate](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/install.php#L221-L230).

Core has no lock file for this window; the control is order. Write `wp-config.php` yourself and finish the install from a private channel, such as WP-CLI's `wp core install` on the host or a loopback-only listener, before the site is published. Inference: because both screens accept the first request that reaches them, a site that is reachable before the install finishes can be taken over by whoever arrives first. At wp-cli/core-command v3.0.4, `wp core install` takes `--url`, `--title`, `--admin_user` and `--admin_email`, generates the admin password when none is given and prints it, and documents `--prompt=admin_password` reading the password from a file on standard input so it stays out of shell history (Core_Command.php lines 504-532 and 848-850). [WP-CLI core install options](https://github.com/wp-cli/core-command/blob/331cc74bb0588185b8b323d07078adf81d6f27ed/src/Core_Command.php#L504-L532), [generated password output](https://github.com/wp-cli/core-command/blob/331cc74bb0588185b8b323d07078adf81d6f27ed/src/Core_Command.php#L848-L850).

## 2. Bind privately: the database, PHP-FPM and published ports

Keep MySQL or MariaDB on a private address; [mysql.md](mysql.md) covers its binding. The sample configuration's `DB_HOST` default is `localhost` (line 32). Inference: where WordPress runs directly on the database host and connects over a UNIX socket, the database needs no network listener. The official image defaults to the host name `mysql` instead (wp-config-docker.php line 59). Run PHP-FPM on a UNIX socket or loopback, as [php.md](php.md) describes. The docker-library Dockerfiles at the pinned commit contain no `EXPOSE` line of their own, and they build `FROM php:8.4-apache` and `FROM php:8.4-fpm` (line 7). Inference: the ports the image announces come from the PHP base image, which this guide does not cite. Publish the container only to `127.0.0.1` behind your proxy, as [docker.md](docker.md) describes, and read the actual ports with `docker port` rather than trusting a port number. [docker port](https://docs.docker.com/reference/cli/docker/container/port/) (as of 2026-12-24), [wp-config-sample.php DB_HOST](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/wp-config-sample.php#L23-L38), [apache Dockerfile base](https://github.com/docker-library/wordpress/blob/d1af2245d896ffcac6a9f49565ddc3aac126d903/latest/php8.4/apache/Dockerfile#L7-L7), [fpm Dockerfile base](https://github.com/docker-library/wordpress/blob/d1af2245d896ffcac6a9f49565ddc3aac126d903/latest/php8.4/fpm/Dockerfile#L7-L7).

## 3. Terminate TLS, force it for the admin, and declare the proxy

`is_ssl()` returns true only when the `HTTPS` server variable is `on` or `1`, or, when `HTTPS` is unset, `SERVER_PORT` is `443` (lines 1699-1710); it reads no forwarded header. Behind a TLS-terminating proxy, WordPress therefore sees plain HTTP unless the proxy or your server configuration sets `HTTPS` for requests that arrived over TLS. Set that only from your own proxy, never from a client-supplied `X-Forwarded-Proto` that reaches the site directly. `FORCE_SSL_ADMIN` defaults to false unless the site URL is already `https` (lines 353-360); set it to true. Send HSTS from the web server, as [headers.md](headers.md) describes. [is_ssl()](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/load.php#L1699-L1712), [FORCE_SSL_ADMIN default](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/default-constants.php#L353-L360), [HTTPS handbook page](https://developer.wordpress.org/advanced-administration/security/https/) (as of 2026-12-22).

## 4. Restrict the admin and login surface

Core has no setting that limits `/wp-admin/` or `wp-login.php` to a network; the brute-force handbook page describes doing it at the server instead. Restrict both at the web server or put an authenticating layer in front of them, as [fronting-auth.md](fronting-auth.md) and [cloud-identity-proxies.md](cloud-identity-proxies.md) describe. The hardening page warns that restricting `/wp-admin/` can break the AJAX handler at `wp-admin/admin-ajax.php`, and core's default `robots.txt` allows that one path under `/wp-admin/` (functions.php line 1762), so allow `admin-ajax.php` through if your front end uses it and test a front-end page after adding the restriction. `wp-login.php` handles login, lost-password and registration on one URL (lines 472, 826-827, 1091 and 1274), and registration is refused unless the `users_can_register` option is on (lines 1104-1107), so leave that option off unless you need public sign-up. Keep phpMyAdmin and similar tools off public interfaces, as [admin-uis.md](admin-uis.md) describes. [wp-login.php actions](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-login.php#L472-L472), [registration switch](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-login.php#L1091-L1107), [robots.txt admin-ajax.php line](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/functions.php#L1762-L1762), [hardening page](https://developer.wordpress.org/advanced-administration/security/hardening/) (as of 2026-12-22), [brute-force handbook page](https://developer.wordpress.org/advanced-administration/security/brute-force/) (as of 2026-12-22).

## 5. Login hardening and a second factor come only from plugins or a front layer

WordPress core has no login rate limit, no account lockout and no second factor. `wp_authenticate()` runs the `authenticate` filter, fires the `wp_login_failed` action on a failure other than an empty username or password, and returns, with no attempt counter (pluggable.php lines 690-741). Options, not endorsements: the Two Factor plugin listed on wordpress.org, any login-limiting plugin you have reviewed, or an authenticating proxy in front of `wp-login.php` and `/wp-admin/`. The Two Factor plugin page says the plugin has no built-in enforcement settings, and that each user must individually configure their two-factor authentication settings. The same page says administrators can configure 2FA for other users by editing their profiles, and can turn a user's methods off there. It says developers can use the `two_factor_providers_for_user` filter to control which providers each user or role has and, with custom logic, redirect users who have not set one up. The brute-force handbook page describes server-side options; read it as of 2026-12-22. See [mfa.md](mfa.md) for choosing a second factor. [wp_authenticate()](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/pluggable.php#L690-L741), [brute-force handbook page](https://developer.wordpress.org/advanced-administration/security/brute-force/) (as of 2026-12-22), [Two Factor plugin](https://wordpress.org/plugins/two-factor/) (as of 2026-12-22).

## 6. Application passwords need HTTPS

`wp_is_application_passwords_supported()` returns true only when `is_ssl()` is true or the environment type is `local` (lines 5202-5203). Inference: behind a proxy that does not set `HTTPS` (step 3), the feature is reported as unsupported, and setting the environment type to `local` on a public site to bring it back would allow application passwords over plain HTTP. `wp_authenticate_application_password()` accepts an application password by default only for XML-RPC and REST requests (line 387), which the `application_password_is_api_request` filter can change (line 398). A REST request carries it in HTTP Basic authentication (lines 532-536), and an XML-RPC call carries it as the password argument of the call (class-wp-xmlrpc-server.php lines 310-333). Inference: because those requests never pass through `wp-login.php`, a plugin second factor that guards only `wp-login.php` does not cover them unless it restricts those logins too; the Two Factor plugin page documents a `two_factor_user_api_login_enable` filter that limits REST API and XML-RPC logins to application passwords. [application password authentication](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/user.php#L372-L387), [application password request filter](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/user.php#L389-L398), [Basic authentication read](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/user.php#L521-L536). At wp-cli/entity-command v3.0.7, `wp user create --porcelain` prints only the new user ID, `wp user application-password create --porcelain` prints only the new password, and `wp user delete --yes` deletes without a prompt (User_Command.php lines 444-460 and 557-564, and 297-330, User_Application_Password_Command.php lines 302-365); step 15's account check uses these. [application password support](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/user.php#L5202-L5203), [WP-CLI user create and delete](https://github.com/wp-cli/entity-command/blob/45f740e0d4a481c9b54970a242dd98a93f2b27e3/src/User_Command.php#L297-L564), [WP-CLI application-password create](https://github.com/wp-cli/entity-command/blob/45f740e0d4a481c9b54970a242dd98a93f2b27e3/src/User_Application_Password_Command.php#L302-L365), [REST authentication page](https://developer.wordpress.org/rest-api/using-the-rest-api/authentication/) (as of 2026-12-22), [Two Factor plugin](https://wordpress.org/plugins/two-factor/) (as of 2026-12-22).

## 7. Close XML-RPC, or prove it is needed

The `xmlrpc_enabled` filter does not turn XML-RPC off. The source states that it controls only methods that require authentication, and does not control pingbacks or other methods that need none (lines 212-234). The method map registers `pingback.ping` and the unauthenticated `demo.sayHello` (lines 169-172, in the array at lines 81-174), so an open `xmlrpc.php` serves them whatever the filter says. To close `xmlrpc.php` entirely, deny it at the web server. [XML-RPC method map](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/class-wp-xmlrpc-server.php#L81-L174). [xmlrpc_enabled scope](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/class-wp-xmlrpc-server.php#L196-L235), [xmlrpc_enabled reference](https://developer.wordpress.org/reference/hooks/xmlrpc_enabled/) (as of 2026-12-22).

## 8. Stop user enumeration

For a request whose user lacks the `list_users` capability, anonymous requests included, the REST users controller lists only users with published posts in a REST-visible post type (lines 328-332), so every author's slug is public by default. That limit applies to the default query; the separate `who=authors` branch skips it but is refused unless the user can edit posts of a REST-visible type that supports authors (lines 245-260). Inference: an attacker uses those slugs as login names for step 5's surface. The controller registers its routes under the `wp/v2` namespace with the base `users` (lines 41-42 and 56-75), the URL prefix is `wp-json` by default, which the `rest_url_prefix` filter can change (rest-api.php line 521), and the same route answers as `?rest_route=/wp/v2/users` through the `rest_route` query variable (rest-api.php lines 212 and 461-463). Core also adds rewrite rules for the same routes under `/index.php/wp-json/` (rest-api.php lines 228-229). With other than plain permalinks, `redirect_canonical()` redirects `?author=N` to the author URL, which carries the user's `user_nicename`, when that user has a published post (canonical.php lines 238 and 333-347). The route for one user, `/wp-json/wp/v2/users/ID` with a number for `ID`, and its `/index.php/wp-json/` and `?rest_route=/wp/v2/users/ID` forms return that user's slug too (lines 77-90 and 1101-1103). An anonymous request gets it when the user has published posts in a REST-visible post type (lines 484-512). Core has no setting to turn these off; use a filter, a plugin or a web-server rule. Cover `/wp-json/wp/v2/users` and `/wp-json/wp/v2/users/ID` for every ID, the same two routes under `/index.php/wp-json/` and in the `rest_route` query form, `?author=` and the users sitemap, and test each one. The author URL starts with `/author/` by default (class-wp-rewrite.php line 49). Inference: code can change that base, because it is a public property; the `author_link` filter can change the whole URL (author-template.php line 420). The login form also shows which names exist. It answers an unknown username with "is not registered on this site" and a wrong password with "The password you entered for the username" (user.php lines 183-191 and 210-222). The `login_errors` filter can change those texts (wp-login.php line 280); step 15 does not check them. The users sitemap, `/wp-sitemap-users-1.xml`, lists the author URL of each user with published posts in a public post type other than pages and attachments (class-wp-sitemaps-users.php lines 68-70 and 132-159). With plain permalinks core gives it a query form (class-wp-sitemaps-provider.php lines 152-167); inference from those lines: `/?sitemap=users&paged=1`. Sitemaps are on when the `blog_public` option is on, unless the `wp_sitemaps_enabled` filter changes that, and the file form answers 404 when they are off (class-wp-sitemaps.php lines 88-105 and 180-183); step 15 gives the query form. The `wp_sitemaps_add_provider` filter can leave out the `users` provider alone, which gives the same answers (class-wp-sitemaps-registry.php lines 50-53, class-wp-sitemaps.php lines 193-199). [author URL](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/author-template.php#L391-L423), [author base default](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/class-wp-rewrite.php#L43-L49), [author permalink structure](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/class-wp-rewrite.php#L677-L690), [login error texts](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/user.php#L183-L222), [login error display](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-login.php#L243-L290), [users sitemap entries](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/sitemaps/providers/class-wp-sitemaps-users.php#L39-L163), [sitemap switch and 404](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/sitemaps/class-wp-sitemaps.php#L88-L217), [sitemap URL forms](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/sitemaps/class-wp-sitemaps-provider.php#L148-L170), [sitemap provider filter](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/sitemaps/class-wp-sitemaps-registry.php#L37-L58). [single user route](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api/endpoints/class-wp-rest-users-controller.php#L77-L90), [single user permission check](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api/endpoints/class-wp-rest-users-controller.php#L453-L512), [slug field](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api/endpoints/class-wp-rest-users-controller.php#L1101-L1103), [users routes](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api/endpoints/class-wp-rest-users-controller.php#L41-L75), [rest_route query variable](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api.php#L212-L212), [rest_api_loaded()](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api.php#L456-L463), [wp-json prefix](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api.php#L513-L521), [REST rewrite rules](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api.php#L226-L229), [author redirect](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/canonical.php#L333-L347). [users controller listing](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api/endpoints/class-wp-rest-users-controller.php#L328-L332), [users who=authors check](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api/endpoints/class-wp-rest-users-controller.php#L245-L260), [users endpoint reference](https://developer.wordpress.org/rest-api/reference/users/) (as of 2026-12-22).

## 9. Protect wp-config.php: secrets, salts, location and mode

The shipped sample holds the database settings (lines 23-38) and eight keys and salts, `AUTH_KEY` through `NONCE_SALT`, each set to `put your unique phrase here` (lines 51-58). Replace every one with a unique value. `wp_salt()` treats the placeholder as a duplicate and uses a random 64-character value that it stores as a site option instead (pluggable.php lines 2649, 2672-2674 and 2708-2716); inference: the cookie keys then sit in the database, readable to anyone who can read the database, rather than only in the file. `wp-load.php` also loads `wp-config.php` from one directory above `ABSPATH` when no `wp-settings.php` sits there (lines 52-55), so you can keep it outside the web root, as the hardening page also describes. Make the file unreadable by other local users; the file permissions page suggests 440 or 400; inference from file modes, not from that page: a group-readable 640 shared only with the web server's group also keeps other accounts out. [wp_salt() placeholder handling](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/pluggable.php#L2649-L2716), [wp-config-sample.php](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/wp-config-sample.php#L23-L58), [parent-directory lookup](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-load.php#L47-L55), [file permissions page](https://developer.wordpress.org/advanced-administration/server/file-permissions/) (as of 2026-12-22), [hardening page](https://developer.wordpress.org/advanced-administration/security/hardening/) (as of 2026-12-22).

## 10. Lock the file editors and code installs

`DISALLOW_FILE_EDIT` set to true removes the `edit_files`, `edit_plugins` and `edit_themes` capabilities (lines 605-618). `DISALLOW_FILE_MODS` set to true makes `wp_is_file_mod_allowed()` false, which also blocks plugin and theme installs and uploads and core updates (capabilities.php lines 619-643). That function returns the value through the `file_mod_allowed` filter (load.php line 1880), so code hooked to that filter can override it. Inference: media uploads stay allowed, because that case list has no `upload_files` entry and its code comment says "Files in uploads are excepted" (line 630); the exception is that omission, not a separate test, and this guide pins only part of core. The automatic updater also stops when `wp_is_file_mod_allowed( 'automatic_updater' )` is false (class-wp-automatic-updater.php line 108), so pair `DISALLOW_FILE_MODS` with an update path outside WordPress (step 13). [automatic updater file-mod check](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/includes/class-wp-automatic-updater.php#L107-L110), [file capability map](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/capabilities.php#L605-L643), [wp_is_file_mod_allowed()](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/load.php#L1880-L1880).

## 11. Refuse PHP in uploads

Inference: core writes no web-server rule for `wp-content/uploads`, and none appears in the cited source; by default uploads land in `WP_CONTENT_DIR . '/uploads'` (functions.php lines 2521-2522), which is inside the web root in the standard layout, where `ABSPATH` is the document root. Inference: uploads still work when file mods are locked, because the file-mod case list in the capability map has no `upload_files` entry (capabilities.php lines 619-643). Deny PHP execution under the uploads path in the web server, as [php.md](php.md) describes for upload directories. [uploads exception](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/capabilities.php#L619-L643), [uploads path](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/functions.php#L2517-L2522), [hardening page](https://developer.wordpress.org/advanced-administration/security/hardening/) (as of 2026-12-22).

## 12. Keep debug.log out of the web root and debug output off

`WP_DEBUG` defaults to false, but to true when a development mode is set or the environment type is `development` or `local` (default-constants.php lines 92-98). `WP_DEBUG_LOG` defaults to false and `WP_DEBUG_DISPLAY` to true (lines 104-111), and both act only when `WP_DEBUG` is true (load.php lines 618-641). When `WP_DEBUG_LOG` is true or the string `'true'` or `'1'` in any letter case, the log goes to `WP_CONTENT_DIR . '/debug.log'`, and any other nonempty string is the path, except `'0'`, which sets none because PHP treats it as false (load.php lines 627-638). `WP_CONTENT_DIR` defaults to `ABSPATH . 'wp-content'` (default-constants.php line 79), which is inside the web root in the standard layout, where `ABSPATH` is the document root. Set `WP_DEBUG_DISPLAY` to an unquoted `false`, because PHP takes a quoted `'false'` as true, and point `WP_DEBUG_LOG` at a path outside the web root. Also deny requests for `wp-content/debug.log` at the web server. [debug defaults](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/default-constants.php#L78-L111), [debug log path](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/load.php#L618-L641).

## 13. Keep updates flowing

`AUTOMATIC_UPDATER_DISABLED` set to true disables the automatic updater, and the source names `WP_AUTO_UPDATE_CORE` and filters as the finer controls (lines 116-131). A quoted `'false'` disables it too, because PHP takes that string as true (line 117). Leave `AUTOMATIC_UPDATER_DISABLED` unset unless another process updates the site. As of 2026-12-22, 7.2 is the current release, which the 7.1.5 post planned for 2026-12-08. That post announces a security release and says 7.2 RC 2 contains all applicable fixes. The first page of the advisory list, as read, shows no advisory after 2026-11-18, and it shows no fixed versions, so it does not prove that 7.2.0 needs no fix. [WordPress 7.2 announcement](https://wordpress.org/news/2026/12/vince/) (as of 2026-12-22), [WordPress 7.1.5 security release](https://wordpress.org/news/2026/11/wordpress-7-1-5-release/) (as of 2026-12-22), [wordpress-develop security advisories](https://github.com/WordPress/wordpress-develop/security/advisories) (as of 2026-12-22). [automatic updater switch](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/includes/class-wp-automatic-updater.php#L116-L131), [upgrading page](https://developer.wordpress.org/advanced-administration/upgrade/upgrading/) (as of 2026-12-22).

## 14. The official Docker image

At the pinned docker-library commit, `wp-config-docker.php` reads every `WORDPRESS_` setting through `getenv_docker()`, which takes the `_FILE` variant first (lines 26-40). It reads `WORDPRESS_DB_NAME`, `WORDPRESS_DB_USER`, `WORDPRESS_DB_PASSWORD`, `WORDPRESS_DB_HOST`, `WORDPRESS_DB_CHARSET`, `WORDPRESS_DB_COLLATE` (lines 44-65), the eight `WORDPRESS_*_KEY` and `WORDPRESS_*_SALT` variables (lines 78-85), `WORDPRESS_TABLE_PREFIX` (line 102), `WORDPRESS_DEBUG` (line 116) and `WORDPRESS_CONFIG_EXTRA` (lines 127-129). Supply secrets through the `_FILE` forms, leave `WORDPRESS_DEBUG` empty, and treat `WORDPRESS_CONFIG_EXTRA` as code, because the file evaluates it. The same file sets `HTTPS` to `on` whenever the request's `X-Forwarded-Proto` header contains `https`, without checking who sent it (lines 122-124), so publish the container only behind a proxy that overwrites that header, or supply your own `wp-config.php` without that block. When `wp-config.php` is missing or empty and any `WORDPRESS_` variable is set, the entrypoint copies `wp-config-docker.php` and replaces each `put your unique phrase here` with a random string (entrypoint lines 70-96). Inference: a fresh container still serves the step 1 installer until someone installs, so run step 1's check right after first start. The guide was checked against the image sources at the pinned commit, not against a pulled image. For the tags `7.2.0-php8.4-apache` and `7.2.0-php8.4-fpm`, Docker Hub served other digests on 2026-12-24 than on 2026-12-22, so this guide gives none. Read the current top-level `digest` of your tag in its Docker Hub record, not one from the record's `images` list, which holds one per platform, and pull by it. [Docker Hub record, apache tag](https://hub.docker.com/v2/repositories/library/wordpress/tags/7.2.0-php8.4-apache) (as of 2026-12-24), [Docker Hub record, fpm tag](https://hub.docker.com/v2/repositories/library/wordpress/tags/7.2.0-php8.4-fpm) (as of 2026-12-24), [wp-config-docker.php](https://github.com/docker-library/wordpress/blob/d1af2245d896ffcac6a9f49565ddc3aac126d903/latest/php8.4/apache/wp-config-docker.php#L26-L130), [docker-entrypoint.sh](https://github.com/docker-library/wordpress/blob/d1af2245d896ffcac6a9f49565ddc3aac126d903/latest/php8.4/apache/docker-entrypoint.sh#L70-L96).

## Exposure rules

- No reachable site without `wp-config.php` and a finished install.
- Database and PHP-FPM private; containers published to loopback only.
- `FORCE_SSL_ADMIN` true, and `HTTPS` set only by your own proxy, which also overwrites `X-Forwarded-Proto` in front of the official image.
- `/wp-admin/` and `wp-login.php` restricted or fronted.
- A second factor and login limiting from a reviewed plugin or front layer, because core has neither.
- Application passwords only over HTTPS, never by setting the environment type to `local`.
- `xmlrpc.php` denied at the web server unless needed.
- REST users listing and the route for one user filtered or denied, in the `/wp-json/`, `/index.php/wp-json/` and `rest_route` forms; `?author=` redirects to author URLs stopped; users sitemap off.
- No placeholder keys or salts; `wp-config.php` not world-readable.
- `DISALLOW_FILE_EDIT` true; `DISALLOW_FILE_MODS` only with an outside update path.
- No PHP execution under `wp-content/uploads`.
- `WP_DEBUG_DISPLAY` false and any debug log outside the web root.
- `AUTOMATIC_UPDATER_DISABLED` unset unless something else updates the site.
- Image pulled by digest, secrets through `_FILE` variables.

## 15. Verify

REASONED: Verification preparation. No WordPress instance was stood up for this guide, because the authoring environment has no network access and its rules forbid opening a listener, so nothing below was observed against a running site. Every expected outcome is REASONED from the cited 7.2.0 source, the pinned WP-CLI sources, the docker-library and MariaDB image commits and, for the `wp-config.php` settings, the PHP manual, and for the container check, Docker's documentation. The checks cover a single-site installation; multisite was not reviewed, so do not rely on their results there. Two cases are known. First, on multisite `wp-admin/theme-editor.php` redirects to the network admin before its capability check (theme-editor.php lines 12-15), and the site menu does not register that screen there (menu.php lines 273-276), so by the source the theme editor block ends inconclusive. [theme-editor.php multisite redirect](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/theme-editor.php#L12-L15), [theme editor menu condition](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/menu.php#L273-L276). Second, the plugin list with `--status=active` misses a network-activated Two Factor plugin, whose status is `active-network` (Plugin_Command.php lines 2140-2149); that block then ends with "inconclusive: no two-factor plugin is active". Run each check against a test deployment you control first, then against production, changing only the control under test; the account and plant checks run only on a test deployment. Each block except the one-line `ss` listing, which you judge yourself, exits 0 for a pass, 1 for a finding, 2 when a guard refuses, and 3 when a check is inconclusive or a cleanup fails. Every block assumes a fresh shell, as the README's verification checklist says. The curl blocks need curl 7.75.0 or later, which added the `exitcode` and `errormsg` write-out variables that they print. [curl manual](https://curl.se/docs/manpage.html) (as of 2026-12-24).

### Check the install window, HTTP redirect, login surface, XML-RPC and user enumeration

REASONED: No WordPress instance runs in the authoring environment. The block sends only unauthenticated requests and no credential; run it from a host outside the network you allow to reach the admin, so the login check sees what an outsider sees. It requests `wp-admin/install.php` and `wp-admin/setup-config.php`; an `install.php` body with "already installed" and a `setup-config.php` body with "already exists" are the expected results. Each text counts only for its own page, because the open installer prints "User(s) already exists." when a users table is there (install.php lines 93 and 117-121). A 401 or 403 is the expected result, and any other 4xx status, such as a 404 or a 429, or a server error is inconclusive. For `setup-config.php`, a 409 is the expected result too, because core sends it, whatever the site's language, when a `wp-config.php` exists (setup-config.php line 60, functions.php lines 3911-3913 and 4030). Both texts are translated (setup-config.php lines 47 and 54, install.php line 226), so for `install.php` the block also accepts the paragraph with the login link that core prints on the same page in every language (line 227); in the open installer that paragraph holds a button (line 215). Any other page that answers 200 is a finding when it holds `<p id="logo">`, which core prints at the top of both installer pages (install.php line 76, setup-config.php line 131). Inference: without that element it can be another layer's page, so it is inconclusive; read it yourself. Inference, not from a pinned source: a web-server deny rule or an authenticating layer from step 4 usually answers 401 or 403. A redirect to the other install screen is a finding, because core redirects to `setup-config.php` without a `wp-config.php` and to `install.php` before the install (wp-load.php lines 75-80, load.php lines 947-965). A redirect to any other URL, such as a layer's own login page, is inconclusive. It also requests `wp-login.php` and the front page over plain HTTP and expects each to redirect to `https://`. Core redirects `wp-login.php` itself when `FORCE_SSL_ADMIN` is on (wp-login.php lines 14-24), so that page alone does not speak for the site, and the two together do not show that every other page redirects. No answer over plain HTTP is inconclusive, because port 80 may be closed on purpose and the block cannot tell a closed port from a filtered one. A 401 or 403 over plain HTTP is inconclusive, because a step 4 rule can refuse the request before any redirect, and so is any other 4xx status, such as a 404 or a 429, or a server error. Inference: a default site on port 80 can send that 404. A redirect to an `http://` URL is a finding when it names the same host as the base URL, written the same way and without a port, and inconclusive otherwise, because the block does not follow it. With a port in the base URL, both plain-HTTP results are inconclusive and neither request is sent; inference: it would reach the TLS port, not port 80. The block still makes every other request. It treats a `wp-login.php` body holding the form field `user_login` as a finding. It posts a call to the unauthenticated `demo.sayHello` method, which the 7.2.0 method map registers beside `pingback.ping` and which returns `Hello!` (class-wp-xmlrpc-server.php lines 169-172, in the array at lines 81-174, and 269-271), and treats `<string>Hello!</string>`, the element that core builds for that text (class-IXR-value.php line 93), as a finding. An answer without it that holds `methodResponse` is inconclusive, because code on the `xmlrpc_methods` filter can remove the demo methods and leave others (class-wp-xmlrpc-server.php line 187). Inference, not from a pinned source: XML-RPC wraps every answer, a fault included, in a `methodResponse` element. It requests `/wp-json/wp/v2/users`, `/index.php/wp-json/wp/v2/users` and `/?rest_route=/wp/v2/users` and treats a body carrying `"slug"` as a finding, unless it is an HTML page. Inference: a theme's own page can hold that word in a script. JSON in a 200 without a slug is the fixed result only when it is an empty list or object. Any other is inconclusive, because another field, such as `link`, can carry the same name (class-wp-rest-users-controller.php line 1090). Inference: a 200 that is no JSON here, or no XML-RPC from `xmlrpc.php`, can be another layer's page, so it is inconclusive. A 429, which core lists as "Too Many Requests" (functions.php line 1462), is inconclusive for every request whose body gives no finding; inference: a later request may be answered. It requests the route for one user, `/wp-json/wp/v2/users/ID`, `/index.php/wp-json/wp/v2/users/ID` and `/?rest_route=/wp/v2/users/ID`, with the user ID you give, and judges a slug, a redirect, a server error and a failed request the same way. A 404 there is inconclusive. With the code `rest_user_invalid_id` it is core's answer for an ID that no user has, so the route is open (class-wp-rest-users-controller.php lines 453-466). Without that code a rule may close the route, but the cited source does not show that core never sends such a 404, so it is no pass. The error code `rest_user_cannot_view` is inconclusive too, because core gives it for a user without published posts in a REST-visible type (lines 504-510). It requests `/?author=ID` with the same ID, without following redirects, and treats a redirect to an `/author/` URL as a finding; core redirects only with other than plain permalinks and for a user with a published post (canonical.php lines 238 and 333-347). A redirect to any other URL, except the home page, is inconclusive, and the block prints its target, because the author base can be changed (step 8). Inference: a 404 there can mean that no user has that ID, so it is inconclusive. Give the ID of a user who has published posts, and repeat with another such ID after an inconclusive answer. With such an ID, a REST 404 without `rest_user_invalid_id` points to a rule that closes the route; confirm that rule by hand. Inference: for the `/wp-json/` and `/index.php/wp-json/` forms it can also come from plain permalinks, because those URLs are rewrite rules (rest-api.php lines 226-229). Inference: `/index.php/wp-json/` has rules of its own (rest-api.php lines 228-229), so a server rule that closes only `/wp-json/` can miss it. Inference: with plain permalinks core can redirect that form to `/wp-json/` (canonical.php lines 691-694), which is inconclusive. It requests the users sitemap as `/wp-sitemap-users-1.xml` and as `/?sitemap=users&paged=1`, and treats a `loc` element as a finding, whatever URL it holds, because core writes one for each listed author (class-wp-sitemaps-renderer.php lines 209-215). A 4xx status other than 429, or a sitemap without an entry, is the fixed result, and a 200 that is no users sitemap is inconclusive. With other than plain permalinks, core redirects the query form to the file form (canonical.php lines 238 and 447-449); the block then judges the file form alone. With the users sitemap off, core on such a site finds no URL for it (sitemaps.php lines 114-117), drops the query and so redirects the query form to the home page (canonical.php lines 447-449 and 769-781). Inference from the order in which core adds the two `template_redirect` actions (default-filters.php lines 575 and 703, class-wp-sitemaps.php line 69): that redirect runs before the sitemap is printed. Inference: while the list is on, a site with `index.php` in its permalinks therefore redirects `/index.php/wp-sitemap-users-1.xml` to the file form too, unless code stops that redirect; the block does not request that URL. The block does not check the login form's error texts (step 8); compare them by hand. Give the site's final base URL: the block follows no redirect, so a 3xx from the install, setup, XML-RPC, REST, `?author=ID` or sitemap request to a URL, the requested one included, whose path and query end in that request, apart from one trailing slash, on any host or scheme, is inconclusive, not a pass or a finding, because the same endpoint may be live there. For the `?author=ID`, `?rest_route=` and `?sitemap=` requests the ending starts at the `?`, so any path may stand before it, with or without a slash. The target may hold no other `?` before that ending, so a front layer's login URL that carries the requested URL at the end of its query does not count as that request. A redirect from an XML-RPC, REST or sitemap request counts as the fixed result only when it goes to the given site's home page, as core's does for the query form of the sitemap; inference: for the other requests, a plugin or rule may answer that way. Any other redirect from these requests is inconclusive, and the block prints its target, because that URL may give what the request asked for. Inference: a rule that refuses only this XML-RPC call gives the same 4xx as one that closes `xmlrpc.php`, so read the rule too. A `?author=ID` redirect to the given site's home page is the fixed result on purpose, because a filter, plugin or rule that blocks author enumeration may answer that way. For `wp-login.php`, a 3xx to an install screen is a finding, and any other 3xx is inconclusive. When its target path, leaving out its query, its fragment and one trailing slash, still ends in `/wp-login.php`, the block asks for the final base URL. Otherwise it prints the target, because it reads only that URL and cannot tell whether a front layer really authenticates there; open it and check. Paste the whole block and substitute the three values inside the single quotes. [wp_die() status](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/functions.php#L3909-L3914), [open installer form](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/install.php#L90-L219), [install.php page header](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/install.php#L76-L76), [setup-config.php page header](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/setup-config.php#L131-L131), [installer redirect](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/load.php#L947-L965), [status texts](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/functions.php#L1462-L1462), [sitemap XML](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/sitemaps/class-wp-sitemaps-renderer.php#L198-L233), [sitemap redirect](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/canonical.php#L447-L449), [sitemap URL lookup](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/sitemaps.php#L103-L133), [sitemap hook](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/default-filters.php#L575-L575), [canonical redirect hook](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/default-filters.php#L703-L703), [XML-RPC string element](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/IXR/class-IXR-value.php#L92-L94).

```bash
(
  set +x
  set +e
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_WORDPRESS_BASE_URL' 'REPLACE_WITH_CA_BUNDLE' 'REPLACE_WITH_USER_ID'
  if [ "${1-}" != PASTE_WHOLE_BLOCK ]; then
    echo "paste the whole block, including its set -- line; not probing"; exit 2
  fi
  shift
  if [ "$#" -ne 3 ]; then
    echo "the set -- line needs exactly 3 values; not probing"; exit 2
  fi
  for arg in "$@"; do
    case "$(LC_ALL=C; case "$arg" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
      a) ;;
      n) echo "a value holds a non-ASCII character: give the host's ASCII (punycode, xn--) form and an ASCII file path; not probing"; exit 2 ;;
      *) echo "could not switch to the C locale; not probing"; exit 2 ;;
    esac
    case "$arg" in
      *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
        echo "substitute every placeholder inside the quotes; not probing"; exit 2 ;;
      *[[:cntrl:]]*)
        echo "control character in input; not probing"; exit 2 ;;
    esac
  done
  base=$1
  ca=$2
  user_id=$3
  case "$(LC_ALL=C; case "$base" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # checked again on the named copy the probes use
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
  case "$user_id" in
    *[!0123456789]*|0*|"")
      echo "the user ID must be a whole number above 0, without a leading zero; not probing"; exit 2 ;;
  esac
  base=${base%/}
  plain="http://${base#https://}"
  json_list=$(printf '\133')   # an opening square bracket, the first character of a JSON list
  host_part="${base#https://}"
  host_part="${host_part%%/*}"
  case "${host_part##*]}" in   # what follows the bracket of an IPv6 host, or the whole host part
    *:*) has_port=yes ;;
    *) has_port=no ;;
  esac
  rc=0
  note_inconclusive() { if [ "$rc" -eq 0 ]; then rc=3; fi; }
  target() { t="${1#* redirect=}"; printf '%s' "${t%% exit=*}"; }
  elsewhere() {   # true when a status line is a 3xx to a URL, the requested one included, on any host or scheme, whose path and query end in $2, one trailing slash aside, with no query before it
    [ "${1#HTTPSTATUS:3}" != "$1" ] || [ "${1#http=3}" != "$1" ] || return 1
    to=$(target "$1")
    [ "${to#http://}" != "$to" ] || [ "${to#https://}" != "$to" ] || return 1
    to="${to#*://}"
    to="${to%%#*}"
    to="${to%/}"
    to="${to#"${to%%[/?]*}"}"
    [ "${to%"$2"}" != "$to" ] || return 1
    to="${to%"$2"}"
    [ "${to#*\?}" = "$to" ]
  }
  case "$base" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
      echo "substitute every placeholder inside the quotes; not probing"; exit 2 ;;
    *)
      install_out=$(curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
        --cacert "$ca" \
        -w '\nHTTPSTATUS:%{http_code} redirect=%{redirect_url} exit=%{exitcode} err=%{errormsg}' \
        "$base/wp-admin/install.php")
      setup_out=$(curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
        --cacert "$ca" \
        -w '\nHTTPSTATUS:%{http_code} redirect=%{redirect_url} exit=%{exitcode} err=%{errormsg}' \
        "$base/wp-admin/setup-config.php")
      if [ "$has_port" = yes ]; then
        plain_out=port
        front_out=port
      else
        plain_out=$(curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
          -o /dev/null \
          -w 'http=%{http_code} redirect=%{redirect_url} exit=%{exitcode} err=%{errormsg}' \
          "$plain/wp-login.php")
        front_out=$(curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
          -o /dev/null \
          -w 'http=%{http_code} redirect=%{redirect_url} exit=%{exitcode} err=%{errormsg}' \
          "$plain/")
      fi
      login_out=$(curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
        --cacert "$ca" \
        -w '\nHTTPSTATUS:%{http_code} redirect=%{redirect_url} exit=%{exitcode} err=%{errormsg}' \
        "$base/wp-login.php")
      xmlrpc_out=$(printf '%s' '<?xml version="1.0"?><methodCall><methodName>demo.sayHello</methodName></methodCall>' | \
        curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
        --cacert "$ca" -H 'Content-Type: text/xml' --data-binary @- \
        -w '\nHTTPSTATUS:%{http_code} redirect=%{redirect_url} exit=%{exitcode} err=%{errormsg}' \
        "$base/xmlrpc.php")
      users_out=$(curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
        --cacert "$ca" \
        -w '\nHTTPSTATUS:%{http_code} redirect=%{redirect_url} exit=%{exitcode} err=%{errormsg}' \
        "$base/wp-json/wp/v2/users")
      users_index_out=$(curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
        --cacert "$ca" \
        -w '\nHTTPSTATUS:%{http_code} redirect=%{redirect_url} exit=%{exitcode} err=%{errormsg}' \
        "$base/index.php/wp-json/wp/v2/users")
      route_out=$(curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
        --cacert "$ca" \
        -w '\nHTTPSTATUS:%{http_code} redirect=%{redirect_url} exit=%{exitcode} err=%{errormsg}' \
        "$base/?rest_route=/wp/v2/users")
      user_out=$(curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
        --cacert "$ca" \
        -w '\nHTTPSTATUS:%{http_code} redirect=%{redirect_url} exit=%{exitcode} err=%{errormsg}' \
        "$base/wp-json/wp/v2/users/$user_id")
      user_index_out=$(curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
        --cacert "$ca" \
        -w '\nHTTPSTATUS:%{http_code} redirect=%{redirect_url} exit=%{exitcode} err=%{errormsg}' \
        "$base/index.php/wp-json/wp/v2/users/$user_id")
      user_route_out=$(curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
        --cacert "$ca" \
        -w '\nHTTPSTATUS:%{http_code} redirect=%{redirect_url} exit=%{exitcode} err=%{errormsg}' \
        "$base/?rest_route=/wp/v2/users/$user_id")
      author_out=$(curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
        --cacert "$ca" -o /dev/null \
        -w 'http=%{http_code} redirect=%{redirect_url} exit=%{exitcode} err=%{errormsg}' \
        "$base/?author=$user_id")
      sitemap_out=$(curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
        --cacert "$ca" \
        -w '\nHTTPSTATUS:%{http_code} redirect=%{redirect_url} exit=%{exitcode} err=%{errormsg}' \
        "$base/wp-sitemap-users-1.xml")
      sitemap_query_out=$(curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
        --cacert "$ca" \
        -w '\nHTTPSTATUS:%{http_code} redirect=%{redirect_url} exit=%{exitcode} err=%{errormsg}' \
        "$base/?sitemap=users&paged=1") ;;
  esac
  for pair in "install.php:$install_out" "setup-config.php:$setup_out"; do
    name=${pair%%:*}
    out=${pair#*:}
    if [ "$name" = install.php ] && printf '%s\n' "$out" | grep -q -e 'already installed' -e '<p class="step"><a href='; then   # the second text is the login link of the same page, in any site language
      echo "expected fixed result: install.php reports an existing install"
    elif [ "$name" = setup-config.php ] && printf '%s\n' "$out" | grep -q 'already exists'; then
      echo "expected fixed result: setup-config.php reports an existing wp-config.php"
    elif [ "$name" = setup-config.php ] && printf '%s\n' "$out" | tail -n 1 | grep -q '^HTTPSTATUS:409 '; then
      echo "expected fixed result: setup-config.php answers 409, which core sends in any site language when a wp-config.php exists"
    elif elsewhere "$(printf '%s\n' "$out" | tail -n 1)" "/wp-admin/$name"; then
      echo "inconclusive: $name redirects to a URL for the same request, $(target "$(printf '%s\n' "$out" | tail -n 1)"); give the site's final base URL, because this block does not follow redirects"; note_inconclusive
    elif elsewhere "$(printf '%s\n' "$out" | tail -n 1)" /wp-admin/setup-config.php || elsewhere "$(printf '%s\n' "$out" | tail -n 1)" /wp-admin/install.php; then
      echo "FINDING (REASONED): $name redirects to the installer, $(target "$(printf '%s\n' "$out" | tail -n 1)"); the install window may be open"; rc=1
    else
      case "$(printf '%s\n' "$out" | tail -n 1)" in
        'HTTPSTATUS:401 '*|'HTTPSTATUS:403 '*)
          echo "expected fixed result: $name answers 401 or 403 to this network, which a step 4 deny rule or authenticating layer usually gives; run this block from an allowed host too to read the install state" ;;
        'HTTPSTATUS:4'*|'HTTPSTATUS:5'*)
          echo "inconclusive: $name answered a 4xx status other than 401 or 403, or a server error, so the install state was not read"; note_inconclusive ;;
        'HTTPSTATUS:3'*)
          echo "inconclusive: $name redirects to $(target "$(printf '%s\n' "$out" | tail -n 1)"), not to the installer, so the install state was not read; run this block from an allowed host too"; note_inconclusive ;;
        *' exit=0 '*)
          if printf '%s\n' "$out" | grep -q '<p id="logo">'; then   # core prints this at the top of its installer pages, in any site language
            echo "FINDING (REASONED): $name shows core's installer page; the install window may be open"; rc=1
          else
            echo "inconclusive: $name answered a page that is not core's installer and does not report an existing install or wp-config.php, so another layer's page may stand in for it; read that page yourself"; note_inconclusive
          fi ;;
        *)
          echo "inconclusive: the $name request failed"; note_inconclusive ;;
      esac
    fi
  done
  for pair in "wp-login.php:$plain_out" "the front page:$front_out"; do
    name=${pair%%:*}
    out=${pair#*:}
    case "$out" in
      port)
        echo "inconclusive: the base URL holds a port, so plain HTTP to it would reach the TLS port, not port 80; $name was not requested over plain HTTP; check port 80 by hand, or give a base URL without a port if the site has one"; note_inconclusive ;;
      'http=301 redirect=https://'*|'http=302 redirect=https://'*|'http=303 redirect=https://'*|'http=307 redirect=https://'*|'http=308 redirect=https://'*)
        echo "expected fixed result: plain HTTP redirects $name to HTTPS; this does not show that other pages do" ;;
      'http=000 '*)
        echo "inconclusive: nothing answered on plain HTTP for $name; acceptable if port 80 is closed on purpose, but this block cannot tell a closed port from a filtered one"; note_inconclusive ;;
      'http=401 '*|'http=403 '*)
        echo "inconclusive: plain HTTP refused $name to this network, so no redirect could be seen; run this block from an allowed host too"; note_inconclusive ;;
      'http=4'*|'http=5'*)
        echo "inconclusive: plain HTTP answered a 4xx status other than 401 or 403, or a server error, for $name, so no redirect could be seen"; note_inconclusive ;;
      'http=30'*" redirect=http://$host_part/"*)
        echo "FINDING (REASONED): plain HTTP redirects $name to plain HTTP on the same host, not to HTTPS: $out"; rc=1 ;;
      'http=30'*' redirect=http://'*)
        echo "inconclusive: plain HTTP redirects $name to plain HTTP on another host, or on this host with a port or written another way, $(target "$out"), which this block does not follow; give the site's final base URL"; note_inconclusive ;;
      *) echo "FINDING (REASONED): plain HTTP did not redirect $name to HTTPS: $out"; rc=1 ;;
    esac
  done
  if printf '%s\n' "$login_out" | grep -q 'user_login'; then
    echo "FINDING (REASONED): wp-login.php serves the WordPress login form to this network; restrict it or put an authenticating layer in front (step 4)"; rc=1
  else
    case "$(printf '%s\n' "$login_out" | tail -n 1)" in
      'HTTPSTATUS:401 '*|'HTTPSTATUS:403 '*) echo "expected fixed result: wp-login.php is refused to this network" ;;
      'HTTPSTATUS:30'*)
        to=$(target "$(printf '%s\n' "$login_out" | tail -n 1)")
        to="${to%%[?#]*}"
        to="${to#*://}"
        to="${to#"${to%%/*}"}"
        to="${to%/}"
        case "$to" in
          *'/wp-login.php')
            echo "inconclusive: wp-login.php redirects to a wp-login.php URL, $(target "$(printf '%s\n' "$login_out" | tail -n 1)"); give the site's final base URL, because this block does not follow redirects"; note_inconclusive ;;
          *'/wp-admin/setup-config.php'|*'/wp-admin/install.php')
            echo "FINDING (REASONED): wp-login.php redirects to the installer; the install window may be open (step 1)"; rc=1 ;;
          *) echo "inconclusive: wp-login.php redirects to $(target "$(printf '%s\n' "$login_out" | tail -n 1)"), which this block does not follow; open that URL and check that a front layer asks for a login there, not WordPress"; note_inconclusive ;;
        esac ;;
      *) echo "inconclusive: wp-login.php answered without the login form and without 401, 403 or a redirect"; note_inconclusive ;;
    esac
  fi
  if printf '%s\n' "$xmlrpc_out" | grep -q '<string>Hello!</string>'; then
    echo "FINDING (REASONED): xmlrpc.php runs unauthenticated methods such as demo.sayHello, and core registers pingback.ping beside it, so that may be served too; deny xmlrpc.php at the web server"; rc=1
  elif printf '%s\n' "$xmlrpc_out" | grep -q 'methodResponse'; then
    echo "inconclusive: xmlrpc.php did not run demo.sayHello but still answers XML-RPC, so other methods may run; deny xmlrpc.php at the web server (step 7)"; note_inconclusive
  elif elsewhere "$(printf '%s\n' "$xmlrpc_out" | tail -n 1)" /xmlrpc.php; then
    echo "inconclusive: xmlrpc.php redirects to a URL for the same request, $(target "$(printf '%s\n' "$xmlrpc_out" | tail -n 1)"); give the site's final base URL, because this block does not follow redirects"; note_inconclusive
  else
    case "$(printf '%s\n' "$xmlrpc_out" | tail -n 1)" in
      'HTTPSTATUS:429 '*|'HTTPSTATUS:5'*) echo "inconclusive: xmlrpc.php answered 429 or a server error"; note_inconclusive ;;
      'HTTPSTATUS:3'*" redirect=$base/ exit=0 "*|'HTTPSTATUS:3'*" redirect=$base exit=0 "*|'HTTPSTATUS:4'*' exit=0 '*) echo "expected fixed result: xmlrpc.php did not run the unauthenticated demo.sayHello method" ;;
      'HTTPSTATUS:3'*' exit=0 '*) echo "inconclusive: xmlrpc.php redirects to $(target "$(printf '%s\n' "$xmlrpc_out" | tail -n 1)"), which this block does not follow; that URL may run the same methods, so check it yourself"; note_inconclusive ;;
      *' exit=0 '*) echo "inconclusive: xmlrpc.php answered neither XML-RPC nor a refusal, so another layer's page may stand in for it; read that page yourself"; note_inconclusive ;;
      *) echo "inconclusive: the xmlrpc.php request failed"; note_inconclusive ;;
    esac
  fi
  for pair in "wp-json:$users_out" "index.php/wp-json:$users_index_out" "rest_route:$route_out"; do
    name=${pair%%:*}
    out=${pair#*:}
    if printf '%s\n' "$out" | grep -q '"slug"' && ! printf '%s\n' "$out" | grep -q -i '<html'; then   # a theme's HTML page can hold "slug" in a script
      echo "FINDING (REASONED): the REST users listing ($name form) returns user slugs to an anonymous request"; rc=1
    elif elsewhere "$(printf '%s\n' "$out" | tail -n 1)" /wp-json/wp/v2/users || elsewhere "$(printf '%s\n' "$out" | tail -n 1)" '?rest_route=/wp/v2/users'; then
      echo "inconclusive: the $name users request redirects to a URL for the same request, $(target "$(printf '%s\n' "$out" | tail -n 1)"); give the site's final base URL, because this block does not follow redirects"; note_inconclusive
    else
      case "$(printf '%s\n' "$out" | tail -n 1)" in
        'HTTPSTATUS:429 '*|'HTTPSTATUS:5'*) echo "inconclusive: the $name users request answered 429 or a server error"; note_inconclusive ;;
        'HTTPSTATUS:3'*" redirect=$base/ exit=0 "*|'HTTPSTATUS:3'*" redirect=$base exit=0 "*|'HTTPSTATUS:4'*' exit=0 '*) echo "expected fixed result: no user slugs in the anonymous REST users listing ($name form); a 404 for a /wp-json/ form can also mean that the site uses plain permalinks" ;;
        'HTTPSTATUS:3'*' exit=0 '*) echo "inconclusive: the $name users request redirects to $(target "$(printf '%s\n' "$out" | tail -n 1)"), which this block does not follow; that URL may list the same users, so read it yourself"; note_inconclusive ;;
        *' exit=0 '*)
          case "$out" in
            "$json_list]"*|'{}'*) echo "expected fixed result: no user slugs in the anonymous REST users listing ($name form)" ;;
            "$json_list"*|'{'*) echo "inconclusive: the $name users request answered JSON without a slug that is not empty; another field, such as link, can carry the same name, so read it yourself"; note_inconclusive ;;
            *) echo "inconclusive: the $name users request answered no JSON, so another page may stand in for the REST answer; read that page yourself"; note_inconclusive ;;
          esac ;;
        *) echo "inconclusive: the $name users request failed"; note_inconclusive ;;
      esac
    fi
  done
  for pair in "wp-json:$user_out" "index.php/wp-json:$user_index_out" "rest_route:$user_route_out"; do
    name=${pair%%:*}
    out=${pair#*:}
    if printf '%s\n' "$out" | grep -q '"slug"' && ! printf '%s\n' "$out" | grep -q -i '<html'; then
      echo "FINDING (REASONED): the REST route for user ID $user_id ($name form) returns that user's slug to an anonymous request"; rc=1
    elif elsewhere "$(printf '%s\n' "$out" | tail -n 1)" "/wp-json/wp/v2/users/$user_id" || elsewhere "$(printf '%s\n' "$out" | tail -n 1)" "?rest_route=/wp/v2/users/$user_id"; then
      echo "inconclusive: the $name request for user ID $user_id redirects to a URL for the same request, $(target "$(printf '%s\n' "$out" | tail -n 1)"); give the site's final base URL, because this block does not follow redirects"; note_inconclusive
    else
      case "$(printf '%s\n' "$out" | tail -n 1)" in
        'HTTPSTATUS:404 '*)
          if printf '%s\n' "$out" | grep -q 'rest_user_invalid_id'; then
            echo "inconclusive: the $name request for user ID $user_id answered 404 with rest_user_invalid_id, core's answer for an ID that no user has, so the route is open; repeat with the ID of a user who has published posts"; note_inconclusive
          else
            echo "inconclusive: the $name request for user ID $user_id answered 404 without rest_user_invalid_id, so a rule may close the route or, for a /wp-json/ form, the site may use plain permalinks; confirm which by hand"; note_inconclusive
          fi ;;
        'HTTPSTATUS:429 '*|'HTTPSTATUS:5'*) echo "inconclusive: the $name request for user ID $user_id answered 429 or a server error"; note_inconclusive ;;
        'HTTPSTATUS:3'*" redirect=$base/ exit=0 "*|'HTTPSTATUS:3'*" redirect=$base exit=0 "*|'HTTPSTATUS:4'*' exit=0 '*)
          if printf '%s\n' "$out" | grep -q 'rest_user_cannot_view'; then
            echo "inconclusive: the $name request for user ID $user_id was refused with rest_user_cannot_view, which core also gives for a user without published posts; repeat with the ID of a user who has published posts"; note_inconclusive
          else
            echo "expected fixed result: no user slug in the anonymous REST answer for user ID $user_id ($name form)"
          fi ;;
        'HTTPSTATUS:3'*' exit=0 '*) echo "inconclusive: the $name request for user ID $user_id redirects to $(target "$(printf '%s\n' "$out" | tail -n 1)"), which this block does not follow; that URL may show the same user, so read it yourself"; note_inconclusive ;;
        *' exit=0 '*)
          case "$out" in
            "$json_list]"*|'{}'*) echo "expected fixed result: no user slug in the anonymous REST answer for user ID $user_id ($name form)" ;;
            "$json_list"*|'{'*) echo "inconclusive: the $name request for user ID $user_id answered JSON without a slug that is not empty; another field, such as link, can carry the same name, so read it yourself"; note_inconclusive ;;
            *) echo "inconclusive: the $name request for user ID $user_id answered no JSON, so another page may stand in for the REST answer; read that page yourself"; note_inconclusive ;;
          esac ;;
        *) echo "inconclusive: the $name request for user ID $user_id failed"; note_inconclusive ;;
      esac
    fi
  done
  case "$author_out" in
    'http=30'*' redirect='*'/author/'*)
      echo "FINDING (REASONED): ?author=$user_id redirects to an author URL, which names a login slug: $author_out"; rc=1 ;;
    'http=30'*" redirect=$base/ "*|'http=30'*" redirect=$base "*)
      echo "expected fixed result: ?author=$user_id redirects to the site's home page, as a filter, plugin or rule that blocks author enumeration may do: $author_out" ;;
    'http=30'*)
      if elsewhere "$author_out" "?author=$user_id"; then
        echo "inconclusive: ?author=$user_id redirects to a URL for the same request, $(target "$author_out"); give the site's final base URL, because this block does not follow redirects"; note_inconclusive
      else
        echo "inconclusive: ?author=$user_id redirects to $(target "$author_out"), neither an /author/ URL nor the site's home page; the author base can be changed, so read that URL for a login name"; note_inconclusive
      fi ;;
    'http=200 '*)
      echo "inconclusive: ?author=$user_id answered 200; with plain permalinks the author archive is served directly, so read that page for a login name"; note_inconclusive ;;
    'http=404 '*)
      echo "inconclusive: ?author=$user_id answered 404; a rule may block it, or no user has that ID; repeat with the ID of a user who has published posts"; note_inconclusive ;;
    'http=000 '*)
      echo "inconclusive: the ?author=$user_id request failed: $author_out"; note_inconclusive ;;
    'http=429 '*|'http=5'*) echo "inconclusive: ?author=$user_id answered 429 or a server error: $author_out"; note_inconclusive ;;
    'http=4'*) echo "expected fixed result: ?author=$user_id did not redirect to an author URL: $author_out" ;;
    *) echo "inconclusive: unclassified answer for ?author=$user_id: $author_out"; note_inconclusive ;;
  esac
  for pair in "file:$sitemap_out" "query:$sitemap_query_out"; do
    name=${pair%%:*}
    out=${pair#*:}
    last=$(printf '%s\n' "$out" | tail -n 1)
    case "$out" in   # core writes one loc element for each listed author; a sitemapindex lists sitemaps, not authors
      *'<sitemapindex'*) listed=no ;;
      *'<loc>'*) listed=yes ;;
      *) listed=no ;;
    esac
    if [ "$listed" = yes ]; then
      echo "FINDING (REASONED): the users sitemap ($name form) lists author URLs to an anonymous request; turn it off (step 8)"; rc=1
    elif [ "$name" = query ] && [ "${last#HTTPSTATUS:3}" != "$last" ] && [ "$(target "$last")" = "$base/wp-sitemap-users-1.xml" ]; then
      echo "the query form of the users sitemap redirects to the file form, which is judged above"
    elif elsewhere "$last" /wp-sitemap-users-1.xml || elsewhere "$last" '?sitemap=users&paged=1'; then
      echo "inconclusive: the users sitemap ($name form) redirects to a URL for the same request, $(target "$last"); give the site's final base URL, because this block does not follow redirects"; note_inconclusive
    else
      case "$last" in
        'HTTPSTATUS:429 '*|'HTTPSTATUS:5'*) echo "inconclusive: the users sitemap ($name form) answered 429 or a server error"; note_inconclusive ;;
        'HTTPSTATUS:4'*' exit=0 '*) echo "expected fixed result: the users sitemap ($name form) is not served to this network" ;;
        'HTTPSTATUS:3'*" redirect=$base/ exit=0 "*|'HTTPSTATUS:3'*" redirect=$base exit=0 "*) echo "expected fixed result: the users sitemap ($name form) redirects to the site's home page" ;;
        'HTTPSTATUS:3'*' exit=0 '*) echo "inconclusive: the users sitemap ($name form) redirects to $(target "$last"), which this block does not follow; that URL may list the same authors, so read it yourself"; note_inconclusive ;;
        *' exit=0 '*)
          case "$out" in
            *'<urlset'*) echo "expected fixed result: the users sitemap ($name form) lists no author" ;;
            *) echo "inconclusive: the users sitemap request ($name form) answered a page that is no users sitemap; read that page yourself"; note_inconclusive ;;
          esac ;;
        *) echo "inconclusive: the users sitemap request ($name form) failed"; note_inconclusive ;;
      esac
    fi
  done
  exit "$rc"
)
```

### Check that an application password is refused over plain HTTP, on a test instance only

REASONED: No WordPress instance runs in the authoring environment. Run this only on a test instance, as a user that may run WP-CLI against it; it changes the site. The block is for a single-site installation only. On multisite, `wp user delete` without `--network` removes the user only from the current site (User_Command.php lines 299-301), so the account and its working application password could stay. Before it creates anything, the block therefore runs `wp core is-installed --network` and goes on only when that exits 1 and prints nothing, which means not multisite (Core_Command.php lines 477-483, core-command v3.0.4). Status 0 means multisite; that, or any other result, ends the block with exit 3 and nothing created. On multisite, do this check by hand on a test site and remove the account with `wp user delete --network`. The block also exits 3, with nothing created, when it cannot make the 12 random hexadecimal characters that follow `sc-verify-` in the login name. It creates a throwaway subscriber with `wp user create --porcelain`, creates an application password for it with `wp user application-password create --porcelain`, and deletes the account by its login name with `wp user delete --yes` in the same run, whatever the probes return. When `wp user create` returns no plain user ID, the block exits 3 without trying that deletion and prints the login name to look for and delete. It prints that WP-CLI reported the account deleted only when `wp user delete` exits 0 and prints its `Success: Removed user` line, because an exit status of 0 alone can also mean that no user was found. Inference from the code, with nothing run: `get_many()` only warns about a login that no user has and leaves it out (wp-cli v3.0.1, Fetchers/Base.php lines 53-67), and `delete()` hands on what is left (User_Command.php line 355). `_delete()` starts with status 0 and exits with it when that list is empty, while a deletion that fails gives 1 (CommandWithDBObject.php lines 121-138 and 159-171). [WP-CLI delete status](https://github.com/wp-cli/entity-command/blob/45f740e0d4a481c9b54970a242dd98a93f2b27e3/src/WP_CLI/CommandWithDBObject.php#L121-L171), [WP-CLI get_many()](https://github.com/wp-cli/wp-cli/blob/da33766c9baab287b6dddc95d63908f11e52c2be/php/WP_CLI/Fetchers/Base.php#L53-L67). Even then the account can remain, because core ignores the result of its last database delete (`wp-admin/includes/user.php` lines 449 and 471). In a run that was not interrupted and that reached the deletion, the block otherwise prints `CLEANUP FAILED`. Inference, not from a pinned source: a `quiet` setting in a WP-CLI configuration file hides that line, and a `color` setting that forces color puts a color code inside it, so `CLEANUP FAILED` can also appear for an account that is gone; check it by hand. The password stays in the subshell's positional parameters and reaches curl only on standard input through `--config -`. The block assumes a clean shell that you started fresh and whose startup files you trust, because an inherited function or alias can read the password. It requests `/wp-json/wp/v2/users/me` over HTTPS and over plain HTTP without following redirects: a 200 over plain HTTP is a finding, and a 200 over HTTPS is a finding only if you do not use application passwords. A 200 counts only when its body, which is not printed, holds the throwaway login name; any other 200 is inconclusive. Core returns the user's nicename as the slug (class-wp-rest-users-controller.php lines 1101-1103), and builds it from the login name when none is given (user.php lines 2377-2383). A 403 is inconclusive over HTTPS and over plain HTTP, because core answers 401 here, without a login and after a failed application password (class-wp-rest-users-controller.php lines 543-552, rest-api.php lines 1375-1384). Inference: a step 8 rule on the users routes or a front layer can send that 403 before WordPress reads the password. Inference: a 401 from a front layer's own Basic authentication looks like core's, so run the block where no such layer answers. A 401 over plain HTTP is the fixed result only when HTTPS answered 200 with the throwaway login name; otherwise it is inconclusive, because the password was never seen to work. Inference: a server that does not hand the login header to PHP answers 401 over both, because core then tries no password (user.php lines 531-534). A plain-HTTP redirect is the fixed result only when it goes to an `https://` URL; any other one is inconclusive, because the block does not follow it. With a port in the base URL, the plain-HTTP result is inconclusive and that request is not sent; inference: it would reach the TLS port, not port 80. [no login on users/me](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api/endpoints/class-wp-rest-users-controller.php#L543-L552), [failed application password status](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api.php#L1375-L1384), [nicename from the login name](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/user.php#L2377-L2383). A redirect still carries the throwaway password over plain HTTP once, which is why the account exists only for this run. An empty password from `wp user application-password create` is inconclusive, because that command never checks whether the feature is available (User_Application_Password_Command.php lines 337-365), and a failed plain-HTTP request is inconclusive too. From its check for an installed WordPress onward, a hangup, an interrupt or a termination signal makes the block delete the throwaway account by its login name if it may exist, print that name and exit 3. A signal that arrives while a WP-CLI command or a probe runs takes effect when that command ends. An interrupt from the terminal also reaches WP-CLI, which may stop after it made the account and before it printed the ID, so the block then tries the deletion without knowing whether the account exists; check that it is gone. The block ignores these three signals during that deletion, and prints `CLEANUP FAILED` with the login name when it fails. It cannot act on a kill signal; after one, look for a user whose login starts with `sc-verify-`.

```bash
(
  trap - DEBUG RETURN ERR
  set +x +a +e
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_WORDPRESS_BASE_URL' 'REPLACE_WITH_CA_BUNDLE' 'REPLACE_WITH_WORDPRESS_PATH' 'REPLACE_WITH_TEST_INSTANCE_CONFIRMATION'
  if [ "${1-}" != PASTE_WHOLE_BLOCK ]; then
    echo "paste the whole block, including its set -- line; not probing"; exit 2
  fi
  shift
  if [ "$#" -ne 4 ]; then
    echo "the set -- line needs exactly 4 values; not probing"; exit 2
  fi
  for arg in "$@"; do
    case "$(LC_ALL=C; case "$arg" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
      a) ;;
      n) echo "a value holds a non-ASCII character: give the host's ASCII (punycode, xn--) form and ASCII paths; not probing"; exit 2 ;;
      *) echo "could not switch to the C locale; not probing"; exit 2 ;;
    esac
    case "$arg" in
      *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
        echo "substitute every placeholder inside the quotes; not probing"; exit 2 ;;
      *[[:cntrl:]]*)
        echo "control character in input; not probing"; exit 2 ;;
    esac
  done
  if [ "$4" != this-is-a-test-instance ]; then
    echo "this check creates and deletes an account: run it only on a test instance and give this-is-a-test-instance as the fourth value; not probing"; exit 2
  fi
  base=$1
  ca=$2
  wproot=$3
  case "$(LC_ALL=C; case "$base" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # checked again on the named copy the probes use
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
  if ! command -v wp >/dev/null 2>&1; then
    echo "WP-CLI (wp) is not on PATH; not probing"; exit 2
  fi
  login="sc-verify-$(od -An -N6 -tx1 /dev/urandom | tr -d ' \n')"
  case "$login" in
    sc-verify-*[!0123456789abcdef]*) login_ok=no ;;
    sc-verify-????????????) login_ok=yes ;;
    *) login_ok=no ;;
  esac
  if [ "$login_ok" != yes ]; then
    echo "inconclusive: could not make a random login name from /dev/urandom; nothing was created; not probing"; exit 3
  fi
  account=none
  pending=
  on_signal() {
    trap '' HUP INT TERM   # a further signal must not stop this deletion
    case "$account" in
      none) echo "interrupted before the throwaway account $login was created; there is nothing to delete" ;;
      deleted) echo "interrupted after WP-CLI reported the throwaway account $login deleted" ;;
      *)
        if wp --path="$wproot" user delete "$login" --yes >/dev/null; then
          echo "interrupted: wp user delete reported no failure for the throwaway account $login; check that the account is gone"
        else
          echo "CLEANUP FAILED: interrupted, and wp user delete failed; if the throwaway account $login exists, delete it now with wp user delete"
        fi ;;
    esac
    exit 3
  }
  hold_signals() { pending=; trap 'pending=yes' HUP INT TERM; }   # a signal while the account is created or deleted waits until that command has ended
  release_signals() { trap on_signal HUP INT TERM; if [ -n "$pending" ]; then on_signal; fi; }
  trap on_signal HUP INT TERM
  if ! wp --path="$wproot" core is-installed >/dev/null 2>&1; then
    echo "WP-CLI finds no installed WordPress at the given path; not probing"; exit 2
  fi
  network_out=$(wp --path="$wproot" core is-installed --network 2>&1)
  network_rc=$?
  case "$network_rc:$network_out" in   # status 1 with no output is a single site; a failed run can exit 1 too, but prints an error
    1:) ;;
    0:*)
      echo "this is a multisite installation, where wp user delete without --network can leave the account and its application password in place; this block is for a single site only; nothing was created; not probing"; exit 3 ;;
    *)
      echo "inconclusive: wp core is-installed --network did not show whether this is a single site (exit $network_rc): $network_out; nothing was created; not probing"; exit 3 ;;
  esac
  base=${base%/}
  plain="http://${base#https://}"
  host_part="${base#https://}"
  host_part="${host_part%%/*}"
  case "${host_part##*]}" in   # what follows the bracket of an IPv6 host, or the whole host part
    *:*) has_port=yes ;;
    *) has_port=no ;;
  esac
  rc=0
  note_inconclusive() { if [ "$rc" -eq 0 ]; then rc=3; fi; }
  names_login() { if printf '%s\n' "$1" | grep -q -F -e "$login"; then printf yes; else printf no; fi; }
  case "$base" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
      echo "substitute every placeholder inside the quotes; not probing"; exit 2 ;;
    *)
      hold_signals
      account=maybe   # from here on it may exist, even when no ID comes back
      uid=$(wp --path="$wproot" user create "$login" "$login@localhost.invalid" --role=subscriber --porcelain)
      release_signals
      case "$uid" in
        ''|*[!0123456789]*)
          echo "inconclusive: wp user create returned no user ID ($uid); look for a user named $login and delete it"; exit 3 ;;
      esac
      set -- "$(wp --path="$wproot" user application-password create "$uid" sc-verify --porcelain)"
      if [ -z "$1" ]; then
        echo "inconclusive: no application password was created; WP-CLI does not check whether the feature is available, so read its error above"; note_inconclusive
      else
        https_out=$(printf 'user = "%s:%s"\n' "$login" "$1" | \
          curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
          --cacert "$ca" --config - \
          -w '\nhttp=%{http_code} redirect=%{redirect_url} exit=%{exitcode} err=%{errormsg}' \
          "$base/wp-json/wp/v2/users/me")
        https_named=$(names_login "$https_out")
        https_out=$(printf '%s\n' "$https_out" | tail -n 1)
        if [ "$has_port" = yes ]; then
          plain_named=no
          plain_out="not requested, because the base URL holds a port"
        else
          plain_out=$(printf 'user = "%s:%s"\n' "$login" "$1" | \
            curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
            --config - \
            -w '\nhttp=%{http_code} redirect=%{redirect_url} exit=%{exitcode} err=%{errormsg}' \
            "$plain/wp-json/wp/v2/users/me")
          plain_named=$(names_login "$plain_out")
          plain_out=$(printf '%s\n' "$plain_out" | tail -n 1)
        fi
        echo "HTTPS: $https_out"
        case "$https_named:$https_out" in
          yes:'http=200 '*) echo "application passwords work over HTTPS; if you do not use them, that is a finding: disable the feature" ;;
          *:'http=200 '*) echo "inconclusive: HTTPS answered 200 without the throwaway login name, so another page may stand in for the REST answer"; note_inconclusive ;;
          *:'http=401 '*) echo "expected fixed result if you do not use application passwords: refused over HTTPS; if you do use them, the password was not seen to work" ;;
          *:'http=403 '*) echo "inconclusive: HTTPS answered 403, but core answers 401 here; a rule on the users routes (step 8) or a front layer may answer before WordPress reads the password"; note_inconclusive ;;
          *) echo "inconclusive: unclassified HTTPS answer"; note_inconclusive ;;
        esac
        echo "plain HTTP: $plain_out"
        case "$plain_named:$plain_out" in
          *:'not requested'*) echo "inconclusive: plain HTTP to that port would reach the TLS port, not port 80; check port 80 by hand, or give a base URL without a port if the site has one"; note_inconclusive ;;
          yes:'http=200 '*) echo "FINDING (REASONED): an application password was accepted over plain HTTP"; rc=1 ;;
          *:'http=200 '*) echo "inconclusive: plain HTTP answered 200 without the throwaway login name, so another page may stand in for the REST answer"; note_inconclusive ;;
          *:'http=30'*' redirect=https://'*) echo "expected fixed result: plain HTTP did not accept the application password" ;;
          *:'http=401 '*)
            case "$https_named:$https_out" in   # the HTTPS answer is the control: a password that never worked shows nothing when it is refused
              yes:'http=200 '*) echo "expected fixed result: plain HTTP did not accept the application password, which works over HTTPS" ;;
              *) echo "inconclusive: plain HTTP answered 401, but the password was not seen to work over HTTPS either, so this refusal shows nothing"; note_inconclusive ;;
            esac ;;
          *:'http=30'*) echo "inconclusive: plain HTTP redirects to a URL that is not https, which this block does not follow; check whether that URL accepts the password"; note_inconclusive ;;
          *:'http=403 '*) echo "inconclusive: plain HTTP answered 403, but core answers 401 here; a rule on the users routes (step 8) or a front layer may answer before WordPress reads the password"; note_inconclusive ;;
          *:'http=000 '*) echo "inconclusive: the plain-HTTP request failed; if port 80 is closed on purpose, nothing can accept the password there"; note_inconclusive ;;
          *) echo "inconclusive: unclassified plain-HTTP answer"; note_inconclusive ;;
        esac
      fi
      set -- x
      hold_signals
      if delete_out=$(wp --path="$wproot" user delete "$login" --yes) && [ "${delete_out#*Success: Removed user }" != "$delete_out" ]; then   # a user that is not found is only a warning with exit 0
        account=deleted
        echo "WP-CLI reported the throwaway account $login deleted"
      elif [ -z "$pending" ]; then   # after a signal, release_signals tries the deletion again
        echo "CLEANUP FAILED: wp user delete did not confirm the deletion; if the throwaway account $login (ID $uid) exists, delete it now with wp user delete"; if [ "$rc" -eq 0 ]; then rc=3; fi
      fi
      release_signals ;;
  esac
  exit "$rc"
)
```

### Plant a PHP file in uploads and a marker in debug.log, on a test instance only

REASONED: No WordPress instance runs in the authoring environment. Run this on the host of a test instance, as a user that can write under `wp-content`, and give the directory that holds `wp-content` (ABSPATH) as the third value and `this-is-a-test-instance` as the fourth; without that fourth value it refuses to run. It creates a uniquely named `.php` file under `wp-content/uploads/` from a random name read with `od` from `/dev/urandom`, using the shell's noclobber option so it never overwrites an existing file and needs no `mktemp --suffix`, whose code prints a marker that its own text does not contain, and requests it: the marker in the answer means PHP ran there, a finding. When no `wp-content/debug.log` exists, it creates one holding a marker line, refusing to overwrite, and requests it: a 200 is a finding. The block does not read that body, so a server that answers 200 with its own page for any path is reported too. To tell such a server, request a made-up name that does not exist under `wp-content/`, ending in `.log`: if that answers 200 too, the 200 for `debug.log` does not show that the file was served; if it does not, the finding stands. Do not clear the finding because `debug.log` answers 404 after the run: the block has by then removed a log that it planted. It sets the files it creates to mode 644 so the web server can read them, and if that fails, the check is inconclusive and a refusal does not count as the fixed result. When a `debug.log` already exists it plants nothing, leaves its mode unchanged, and treats a 200 for it as a finding; a refusal is inconclusive when the file is not world-readable or `find` cannot read its mode, because the refusal may come from its mode. When `debug.log` is a symbolic link, even one whose target is missing, it plants nothing, changes neither the link nor its target, and treats a refusal as inconclusive. It also creates a control file in the same uploads directory under the same rules, a uniquely named `.txt` file at mode 644 holding a separate random marker, and counts a refusal of the `.php` plant, or a 200 without its marker, as the fixed result only when the control's URL returns that marker. Inference, not from a pinned source: a returned control shows that the base URL serves the given uploads directory; it does not show that the `debug.log` URL, one directory up, maps to the given `wp-content`, because a server can map uploads separately. Inference too: that a 403 or 404 for the plant means PHP is refused there, and that the `wp-content/debug.log` URL maps to that file, are this guide's reading of typical web-server setups. It removes only the files it created, also when interrupted by a hangup, an interrupt or a termination signal, which then exits 3; a signal that arrives while a file is created or removed waits until the block has recorded whether it created that file.

```bash
(
  set +x
  set +e
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_WORDPRESS_BASE_URL' 'REPLACE_WITH_CA_BUNDLE' 'REPLACE_WITH_WORDPRESS_ABSPATH' 'REPLACE_WITH_TEST_INSTANCE_CONFIRMATION'
  if [ "${1-}" != PASTE_WHOLE_BLOCK ]; then
    echo "paste the whole block, including its set -- line; not probing"; exit 2
  fi
  shift
  if [ "$#" -ne 4 ]; then
    echo "the set -- line needs exactly 4 values; not probing"; exit 2
  fi
  for arg in "$@"; do
    case "$(LC_ALL=C; case "$arg" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
      a) ;;
      n) echo "a value holds a non-ASCII character: give the host's ASCII (punycode, xn--) form and ASCII paths; not probing"; exit 2 ;;
      *) echo "could not switch to the C locale; not probing"; exit 2 ;;
    esac
    case "$arg" in
      *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
        echo "substitute every placeholder inside the quotes; not probing"; exit 2 ;;
      *[[:cntrl:]]*)
        echo "control character in input; not probing"; exit 2 ;;
    esac
  done
  if [ "$4" != this-is-a-test-instance ]; then
    echo "this check writes a .php file into uploads: run it only on a test instance and give this-is-a-test-instance as the fourth value; not probing"; exit 2
  fi
  base=$1
  ca=$2
  root=$3
  case "$(LC_ALL=C; case "$base" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # checked again on the named copy the probes use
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
  case "$root" in
    /*) ;;
    *) echo "an absolute WordPress directory is required; not probing"; exit 2 ;;
  esac
  if [ ! -d "$root/wp-content/uploads" ] || [ ! -w "$root/wp-content/uploads" ]; then
    echo "wp-content/uploads under the given directory is missing or not writable by this user; not probing"; exit 2
  fi
  base=${base%/}
  rc=0
  note_inconclusive() { if [ "$rc" -eq 0 ]; then rc=3; fi; }
  made_plant=no
  made_control=no
  planted_log=no
  plant_mode=ok
  control_mode=ok
  log_mode=ok
  pending=
  log="$root/wp-content/debug.log"
  on_signal() { if [ "$made_plant" = yes ]; then rm -f -- "$plant"; fi; if [ "$made_control" = yes ]; then rm -f -- "$control"; fi; if [ "$planted_log" = yes ]; then rm -f -- "$log"; fi; echo "interrupted: removed the files this block created; check that they are gone"; exit 3; }
  hold_signals() { pending=; trap 'pending=yes' HUP INT TERM; }   # a signal while a file is created or removed waits until its flag is set
  release_signals() { trap on_signal HUP INT TERM; if [ -n "$pending" ]; then on_signal; fi; }
  trap on_signal HUP INT TERM
  plant="$root/wp-content/uploads/sc-plant-$(od -An -N8 -tx1 /dev/urandom | tr -d ' \n').php"
  control="$root/wp-content/uploads/sc-control-$(od -An -N8 -tx1 /dev/urandom | tr -d ' \n').txt"
  marker="SC-CONTROL-$(od -An -N8 -tx1 /dev/urandom | tr -d ' \n')"
  case "$plant" in
    */sc-plant-????????????????.php) name_ok=yes ;;
    *) name_ok=no ;;
  esac
  case "$control:$marker" in
    */sc-control-????????????????.txt:SC-CONTROL-????????????????) control_ok=yes ;;
    *) control_ok=no ;;
  esac
  hold_signals
  set -C
  if [ "$name_ok" = yes ] && printf '%s\n' '<?php echo "SC" . "-PLANT-" . "RAN";' 2>/dev/null > "$plant"; then
    made_plant=yes
  fi
  if [ "$control_ok" = yes ] && printf '%s\n' "$marker" 2>/dev/null > "$control"; then
    made_control=yes
  fi
  if [ -L "$log" ]; then
    log_mode=symlink
  elif [ ! -e "$log" ]; then
    if printf '%s\n' 'SC-DEBUG-PLANT' > "$log"; then
      planted_log=yes
    else
      log_mode=unplanted
    fi
  fi
  set +C
  release_signals
  if [ "$made_plant" = no ]; then
    echo "inconclusive: could not create a new uploads plant"; note_inconclusive
  elif ! chmod 644 "$plant"; then
    plant_mode=failed
    echo "inconclusive: could not set the uploads plant to mode 644, so the web server may be unable to read it"; note_inconclusive
  fi
  if [ "$made_control" = no ]; then
    echo "inconclusive: could not create the uploads control file"; note_inconclusive
  elif ! chmod 644 "$control"; then
    control_mode=failed
    echo "inconclusive: could not set the uploads control file to mode 644, so the web server may be unable to read it"; note_inconclusive
  fi
  if [ "$planted_log" = yes ]; then
    if ! chmod 644 "$log"; then
      log_mode=failed
      echo "inconclusive: could not set the debug.log plant to mode 644, so the web server may be unable to read it"; note_inconclusive
    fi
  elif [ "$log_mode" = unplanted ]; then
    echo "inconclusive: could not create the debug.log plant"; note_inconclusive
  elif [ "$log_mode" = ok ]; then
    if perm_out=$(find "$log" -prune -perm -004 2>/dev/null); then
      if [ -z "$perm_out" ]; then
        log_mode=private
      fi
    else
      log_mode=unknown
    fi
  fi
  up_out=
  control_out=
  case "$base" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
      echo "substitute every placeholder inside the quotes; not probing"; exit 2 ;;
    *)
      if [ "$made_plant" = yes ]; then
        up_out=$(curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
          --cacert "$ca" \
          -w '\nHTTPSTATUS:%{http_code} exit=%{exitcode} err=%{errormsg}' \
          "$base/wp-content/uploads/${plant##*/}")
      fi
      if [ "$made_control" = yes ]; then
        control_out=$(curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
          --cacert "$ca" \
          "$base/wp-content/uploads/${control##*/}")
      fi
      log_out=$(curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
        --cacert "$ca" -o /dev/null \
        -w 'http=%{http_code} exit=%{exitcode} err=%{errormsg}' \
        "$base/wp-content/debug.log") ;;
  esac
  if [ "$made_plant" = yes ]; then
    if printf '%s\n' "$up_out" | grep -q 'SC-PLANT-RAN'; then
      echo "FINDING (REASONED): a .php file under wp-content/uploads ran as PHP; deny PHP execution there (step 11)"; rc=1
    else
      case "$(printf '%s\n' "$up_out" | tail -n 1)" in
        'HTTPSTATUS:200 exit=0 '*|'HTTPSTATUS:403 '*|'HTTPSTATUS:404 '*)
          if [ "$plant_mode" != ok ]; then
            echo "inconclusive: the uploads plant did not run as PHP, but its mode was not set to 644, so the answer may come from its mode"; note_inconclusive
          elif [ "$made_control" = yes ] && [ "$control_mode" = ok ] && printf '%s\n' "$control_out" | grep -q -F -e "$marker"; then
            echo "expected fixed result: the uploads plant did not run as PHP, and the control file beside it was served, so the URL reaches that uploads directory"
          else
            echo "inconclusive: the uploads plant did not run as PHP, but the control file beside it was not confirmed as served, so it is not shown that the base URL serves the given directory; read any line above about that file and check both values"; note_inconclusive
          fi ;;
        *) echo "inconclusive: unclassified answer for the uploads plant"; note_inconclusive ;;
      esac
    fi
    hold_signals
    if rm -f -- "$plant"; then
      made_plant=no
    else
      echo "CLEANUP FAILED: remove $plant by hand"; note_inconclusive
    fi
    release_signals
  fi
  if [ "$made_control" = yes ]; then
    hold_signals
    if rm -f -- "$control"; then
      made_control=no
    else
      echo "CLEANUP FAILED: remove $control by hand"; note_inconclusive
    fi
    release_signals
  fi
  case "$log_out" in
    'http=200 '*) echo "FINDING (REASONED): wp-content/debug.log is served over HTTP; move WP_DEBUG_LOG outside the web root and deny the path (step 12)"; rc=1 ;;
    'http=403 '*|'http=404 '*)
      if [ "$log_mode" = symlink ]; then
        echo "inconclusive: wp-content/debug.log is a symbolic link, so this block does not judge its refusal and leaves the link and its target unchanged"; note_inconclusive
      elif [ -e "$log" ]; then
        if [ "$log_mode" = failed ]; then
          echo "inconclusive: the debug.log plant was refused, but its mode was not set to 644, so the refusal may come from its mode"; note_inconclusive
        elif [ "$log_mode" = private ]; then
          echo "inconclusive: wp-content/debug.log exists and is refused, but it is not world-readable, so the refusal may come from its mode, which this block leaves unchanged"; note_inconclusive
        elif [ "$log_mode" = unknown ]; then
          echo "inconclusive: wp-content/debug.log exists and is refused, but find could not read its mode, so the refusal may come from its mode"; note_inconclusive
        elif [ "$log_mode" = unplanted ]; then
          echo "inconclusive: a debug.log appeared that this block did not plant, so it does not judge its refusal"; note_inconclusive
        else
          echo "expected fixed result: wp-content/debug.log exists and is refused"
        fi
      else
        echo "inconclusive: no debug.log was in place, so a 404 proves nothing"; note_inconclusive
      fi ;;
    *) echo "inconclusive: unclassified answer for debug.log: $log_out"; note_inconclusive ;;
  esac
  if [ "$planted_log" = yes ]; then
    hold_signals
    if rm -f -- "$log"; then
      planted_log=no
    else
      echo "CLEANUP FAILED: remove the planted $log by hand"; note_inconclusive
    fi
    release_signals
  fi
  exit "$rc"
)
```

### Read wp-config.php settings and the update switches on the host (REASONED: no WordPress instance runs in the authoring environment)

REASONED: No WordPress instance runs in the authoring environment. Run these reads as an account that can read the file, such as root, because step 9's modes can keep others out. Set the path to the `wp-config.php` that WordPress loads: the one beside `wp-load.php` or, if none is there, the one a directory above, but only when no `wp-settings.php` sits there (wp-load.php lines 47-55). Never print a secret such as `DB_PASSWORD`, or copy the whole file into a log, a ticket or a chat.

- Placeholders: run `grep -c 'put your unique phrase here' /var/www/html/wp-config.php`. Any count above 0 is a finding. A printed 0 with exit status 1 means only that no line holds it.
- Mode: run `stat -L -c '%a %U:%G' /var/www/html/wp-config.php`. Inference, not from a pinned source: `-L` makes GNU `stat` read the file that a symbolic link points to, not the link. A last digit other than 0 gives other local accounts some access and is a finding. Modes 640 and 600 are not flagged, and the group's members are not checked.
- Errors: a failed read is inconclusive; `grep` then exits 2 and `stat` non-zero.

Then read the file's settings: show only lines that hold a name from the table, and view the rest yourself on the host. This can find a wrong setting but cannot show that one is right, because other code can decide it, such as code in the file, a file it loads, a file PHP runs first ([auto_prepend_file](https://www.php.net/manual/en/ini.core.php)), an environment variable (load.php lines 281-296), a plugin or theme, or an older copy in memory.

| Setting | Steps advise (a match proves nothing) | Finding in the file | Step |
|---|---|---|---|
| `DISALLOW_FILE_EDIT` | `true` | `false`, unless `DISALLOW_FILE_MODS` is `true` | 10 |
| `DISALLOW_FILE_MODS` | `true` only with an update path outside WordPress | `true` without such a path | 10, 13 |
| `AUTOMATIC_UPDATER_DISABLED` | no line, unless another process updates the site | `true` without such a process | 13 |
| `WP_DEBUG` | debug output off | `true`, unless `WP_DEBUG_DISPLAY` is `false` and any debug log is outside the web root | 12 |
| `WP_DEBUG_DISPLAY` | unquoted `false` | `true` while `WP_DEBUG` is `true` | 12 |
| `WP_DEBUG_LOG` | a path outside the web root | while `WP_DEBUG` is `true`: a path inside the web root, or `true` or `1`, quoted or not, in any letter case, unless `WP_CONTENT_DIR` is outside it | 12 |
| `WP_ENVIRONMENT_TYPE` | never `local` on a public site | `'local'` on a public site | 6 |

Outside the `WP_DEBUG_LOG` row, `0`, `0.0`, `-0.0`, `'0'` and `''` count as `false`, any other number or text, even `'false'`, as `true` ([PHP booleans](https://www.php.net/manual/en/language.types.boolean.php)). A value that is missing, `null`, computed, conditional, set twice, in a comment, below the line that loads `wp-settings.php`, or defined earlier in a loaded or prepended file is not decided; nor is a relative `WP_DEBUG_LOG` path. Find out what sets it before you report a finding that depends on it. Leave unknown code in place and ask who maintains it.

If nothing sets a value, judge it as `false`, but `WP_DEBUG_DISPLAY` as `true`, the type as `production` and, with a development mode or type `development` or `local`, `WP_DEBUG` as `true` (capabilities.php line 609, load.php lines 295 and 1880, class-wp-automatic-updater.php line 117, default-constants.php lines 92-111).

On ordinary pages, core leaves PHP's `display_errors` alone while `WP_DEBUG` is `false` (load.php lines 618-641), so PHP's own setting applies unless other code changes it. Set it Off, and test it in an isolated deployment, as php.md describes in section 5 and [Verify](php.md#verify). That test does not cover WordPress pages.

Do not use the table on the official image's own `wp-config.php`. It fixes `WP_DEBUG` at line 116 of wp-config-docker.php, before `WORDPRESS_CONFIG_EXTRA` runs as code at line 128, so `WORDPRESS_DEBUG` decides it: use the container check below. That code can also decide the other settings.

### Check the published container ports

REASONED: No container runs in the authoring environment. Run `docker port` with your container name; every line should name `127.0.0.1`, and a line naming `0.0.0.0` or `[::]` is a finding. An empty listing is inconclusive, not a pass; read the host's listeners with the `ss` block below. Inference: it means that no port is published, and Docker's page on the command does not say what is printed then. A container on the host's network publishes no port either: Docker discards published ports in that mode, and what the container listens on is open on the host's own address. [docker port](https://docs.docker.com/reference/cli/docker/container/port/) (as of 2026-12-24), [host network mode](https://docs.docker.com/engine/network/drivers/host/) (as of 2026-12-24). Then list the names of the environment variables that start with `WORDPRESS_`, and no others, with `docker inspect --format '{{range .Config.Env}}{{println .}}{{end}}' REPLACE_WITH_CONTAINER_NAME | grep -oE '^WORDPRESS_[ABCDEFGHIJKLMNOPQRSTUVWXYZ_]+='`. The `grep` prints only the name and its `=`, so no value is printed, not even the later lines of a value that spans lines; a value line that itself starts with such a name and `=` shows that name only. Inference: the template rests on the `--format` option, which takes a Go template; the cited page has no example for environment variables. [docker inspect](https://docs.docker.com/reference/cli/docker/inspect/) (as of 2026-12-24). In that list, `WORDPRESS_DB_PASSWORD` or any `WORDPRESS_*_KEY` or `WORDPRESS_*_SALT` without the `_FILE` suffix is a finding (wp-config-docker.php lines 26-40 and 44-85). A `WORDPRESS_DEBUG` or `WORDPRESS_DEBUG_FILE` name means reading its value privately, because `getenv_docker()` reads the `_FILE` form first: an empty value or 0 leaves `WP_DEBUG` false, and any other value turns it on, a finding (line 116). For `WORDPRESS_DEBUG_FILE`, the value to judge is the content of the file it names, not the path (wp-config-docker.php lines 30-31).

### Check that no HTTP answer carries DB_PASSWORD

REASONED: No WordPress instance runs in the authoring environment, so this body check was never run against a site. It sends one anonymous request, `/wp-config.php`, and reports only whether the body contains the text `DB_PASSWORD` and, for a 200, whether it is empty, never the body itself. The sample defines `DB_PASSWORD` (wp-config-sample.php line 29), so a served `wp-config.php` source holds it. Inference: a body with `DB_PASSWORD` is a finding. A redirect, a 429, a server error or a failed request is inconclusive, because the block follows no redirect and the file was then not judged. A 200 with an empty body passes; inference: PHP then ran the file, whose sample only defines values and loads `wp-settings.php` (wp-config-sample.php line 102). A 200 with any other body without `DB_PASSWORD` is inconclusive, because another page may stand in for the file. A 401, a 403 or another 4xx status but 429 passes, because the file was not served. A 404 passes too, because the file may sit one directory above the site (setup-config.php line 28). Inference: a wrong base URL can give a 404 too, so first confirm the base URL with the install-window check above. It does not request `setup-config.php`: that screen shows a generated configuration in a text area only in its step 2, built from the database values the requester posts, and an anonymous GET gets step -1 (setup-config.php line 100), so the site's real `DB_PASSWORD` cannot appear there; step 1's check covers that screen. In setup-config.php, line 294 opens step 2, lines 298-302 read the posted values, and lines 405-461 display the result. Paste the whole block and substitute the two values inside the single quotes. [setup-config.php step default](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/setup-config.php#L100-L100), [setup-config.php step 2 posted values](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/setup-config.php#L294-L302), [setup-config.php configuration display](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/setup-config.php#L405-L461).

```bash
(
  set +x
  set +e
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_WORDPRESS_BASE_URL' 'REPLACE_WITH_CA_BUNDLE'
  if [ "${1-}" != PASTE_WHOLE_BLOCK ]; then
    echo "paste the whole block, including its set -- line; not probing"; exit 2
  fi
  shift
  if [ "$#" -ne 2 ]; then
    echo "the set -- line needs exactly 2 values; not probing"; exit 2
  fi
  for arg in "$@"; do
    case "$(LC_ALL=C; case "$arg" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
      a) ;;
      n) echo "a value holds a non-ASCII character: give the host's ASCII (punycode, xn--) form and an ASCII file path; not probing"; exit 2 ;;
      *) echo "could not switch to the C locale; not probing"; exit 2 ;;
    esac
    case "$arg" in
      *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
        echo "substitute every placeholder inside the quotes; not probing"; exit 2 ;;
      *[[:cntrl:]]*)
        echo "control character in input; not probing"; exit 2 ;;
    esac
  done
  base=$1
  ca=$2
  case "$(LC_ALL=C; case "$base" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # checked again on the named copy the probes use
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
  rc=0
  note_inconclusive() { if [ "$rc" -eq 0 ]; then rc=3; fi; }
  case "$base" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
      echo "substitute every placeholder inside the quotes; not probing"; exit 2 ;;
    *)
      config_out=$(curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
        --cacert "$ca" \
        -w '\nHTTPSTATUS:%{http_code} exit=%{exitcode} err=%{errormsg}' \
        "$base/wp-config.php") ;;
  esac
  if printf '%s\n' "$config_out" | grep -q 'DB_PASSWORD'; then
    echo "FINDING (REASONED): the wp-config.php answer contains DB_PASSWORD; the body is not printed, so fetch it yourself on a trusted host, then rotate the database password"; rc=1
  else
    case "$(printf '%s\n' "$config_out" | tail -n 1)" in
      'HTTPSTATUS:3'*) echo "inconclusive: the wp-config.php request was redirected; give the site's final base URL, because this block does not follow redirects"; note_inconclusive ;;
      'HTTPSTATUS:429 '*|'HTTPSTATUS:5'*) echo "inconclusive: the wp-config.php request answered 429 or a server error"; note_inconclusive ;;
      'HTTPSTATUS:4'*' exit=0 '*) echo "expected fixed result: the wp-config.php request was refused or found no file, and the answer holds no DB_PASSWORD" ;;
      *' exit=0 '*)
        case "$config_out" in
          $'\nHTTPSTATUS:200 '*) echo "expected fixed result: the wp-config.php answer is empty, as when PHP runs the file" ;;   # nothing stands before the status line
          *) echo "inconclusive: the wp-config.php answer holds no DB_PASSWORD but is not an empty 200, so another page may stand in for the file; read that page yourself"; note_inconclusive ;;
        esac ;;
      *) echo "inconclusive: the wp-config.php request failed"; note_inconclusive ;;
    esac
  fi
  config_out=x
  exit "$rc"
)
```

### Check that an administrator cannot open the theme editor

REASONED: No WordPress instance runs in the authoring environment. The theme editor screen `wp-admin/theme-editor.php` refuses any user without the `edit_themes` capability (theme-editor.php lines 17-19), and `DISALLOW_FILE_EDIT` set to true maps `edit_themes` to `do_not_allow` for every user (capabilities.php lines 609-617). Inference: with the lock in place, core refuses the theme editor even to an administrator, so a 200 answer that shows the editor to an administrator is a finding. The block looks for `action="theme-editor.php"`, which the editor's own forms hold in every language (theme-editor.php lines 291 and 358); a 200 without it is inconclusive, because another page may stand in for the editor. It prints neither body. A non-administrator is refused too, so the block first requests `wp-admin/users.php` with the same cookie as a positive control and stops as inconclusive unless that answers 200; inference from core's default roles, which this guide does not pin: on a single site, only an administrator can list users. The `wp_die()` call at theme-editor.php line 18 names no status, so a refusal that reaches it answers 500 (functions.php lines 4495-4497), which the block reports as inconclusive rather than as a pass. The block takes a 403 as the expected fixed result only when its body holds `class="wp-die-message"`, which core's refusal page holds in every language (functions.php lines 4005-4008). Any other 403 is inconclusive, because a front layer may have sent it. Inference: core's 403 comes from the page-access check in `wp-admin/includes/menu.php` (lines 389-399); this guide does not pin the function that decides it. [theme-editor.php edit_themes check](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/theme-editor.php#L17-L19), [DISALLOW_FILE_EDIT capability lock](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/capabilities.php#L609-L617), [theme editor form](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/theme-editor.php#L291-L291), [admin page refusal](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/includes/menu.php#L389-L399), [refusal page element](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/functions.php#L4005-L4008). Log in as an administrator in a browser, copy the request's whole `Cookie` header value, and paste it when the block asks; it is read from standard input without echo, reaches curl only on standard input through `--config -`, and is never put on a command line. Paste the cookie alone at the hidden prompt: `read -r` takes only the first line of a paste, and any later line goes to your shell, which runs it. The block assumes a clean shell that you started fresh and whose startup files you trust, because an inherited function, alias or trap can read the cookie, and it keeps the cookie out of argv only, not out of `set -x` tracing or your own view of the process. Log out of that browser session afterwards so the cookie stops working.

```bash
(
  trap - DEBUG RETURN ERR
  set +x +a +e
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_WORDPRESS_BASE_URL' 'REPLACE_WITH_CA_BUNDLE'
  if [ "${1-}" != PASTE_WHOLE_BLOCK ]; then
    echo "paste the whole block, including its set -- line; not probing"; exit 2
  fi
  shift
  if [ "$#" -ne 2 ]; then
    echo "the set -- line needs exactly 2 values; not probing"; exit 2
  fi
  for arg in "$@"; do
    case "$(LC_ALL=C; case "$arg" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
      a) ;;
      n) echo "a value holds a non-ASCII character: give the host's ASCII (punycode, xn--) form and an ASCII file path; not probing"; exit 2 ;;
      *) echo "could not switch to the C locale; not probing"; exit 2 ;;
    esac
    case "$arg" in
      *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
        echo "substitute every placeholder inside the quotes; not probing"; exit 2 ;;
      *[[:cntrl:]]*)
        echo "control character in input; not probing"; exit 2 ;;
    esac
  done
  base=$1
  ca=$2
  case "$(LC_ALL=C; case "$base" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # checked again on the named copy the probes use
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
  { unset -n cookie && unset -v cookie; } 2>/dev/null || { echo "cannot clear the name cookie in this shell; start a fresh shell; not probing"; exit 2; }
  { unset -n IFS; } 2>/dev/null || { echo "IFS is readonly in this shell; start a fresh shell; not probing"; exit 2; }
  printf '%s' "paste the administrator's Cookie header value alone (not shown), then press Enter: " >&2
  if ! IFS= read -r -s cookie; then
    echo >&2
    cookie=x; echo "inconclusive: could not read the cookie (no terminal, end of input or a failed read)"; exit 3
  fi
  echo >&2
  case "$(LC_ALL=C; case "$cookie" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in
    a) ;;
    *) cookie=x; echo "the cookie holds a non-ASCII character or the C locale is unavailable; not probing"; exit 2 ;;
  esac
  case "$cookie" in
    ""|*'"'*|*\\*|*[[:cntrl:]]*)
      cookie=x; echo "the cookie is empty or holds a quote, backslash or control character; not probing"; exit 2 ;;
  esac
  base=${base%/}
  rc=0
  case "$base" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
      cookie=x; echo "substitute every placeholder inside the quotes; not probing"; exit 2 ;;
    *)
      admin_out=$(printf 'header = "Cookie: %s"\n' "$cookie" | \
        curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
        --cacert "$ca" --config - -o /dev/null \
        -w 'http=%{http_code} redirect=%{redirect_url} exit=%{exitcode} err=%{errormsg}' \
        "$base/wp-admin/users.php")
      editor_out=$(printf 'header = "Cookie: %s"\n' "$cookie" | \
        curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
        --cacert "$ca" --config - \
        -w '\nhttp=%{http_code} redirect=%{redirect_url} exit=%{exitcode} err=%{errormsg}' \
        "$base/wp-admin/theme-editor.php") ;;
  esac
  cookie=x
  editor_page=other
  if printf '%s\n' "$editor_out" | grep -q 'action="theme-editor.php"'; then
    editor_page=editor
  elif printf '%s\n' "$editor_out" | grep -q 'class="wp-die-message"'; then
    editor_page=refusal
  fi
  editor_out=$(printf '%s\n' "$editor_out" | tail -n 1)   # the status line only; the body is not printed
  case "$admin_out" in
    'http=200 '*) echo "positive control: the cookie opens wp-admin/users.php, as an administrator's does" ;;
    'http=30'*'wp-login.php'*) echo "inconclusive: the cookie was not accepted as a login; copy it again from a logged-in administrator session"; exit 3 ;;
    *) echo "inconclusive: the cookie did not open wp-admin/users.php, so it may not be an administrator's: $admin_out"; exit 3 ;;
  esac
  case "$editor_page:$editor_out" in
    editor:'http=200 '*) echo "FINDING (REASONED): an administrator was served the theme editor; set DISALLOW_FILE_EDIT to true (step 10)"; rc=1 ;;
    *:'http=200 '*) echo "inconclusive: theme-editor.php answered 200 without the editor's form, so another page may stand in for it; read that page yourself"; rc=3 ;;
    refusal:'http=403 '*' exit=0 '*) echo "expected fixed result: the theme editor is refused to an administrator" ;;
    *:'http=403 '*) echo "inconclusive: theme-editor.php answered 403 without core's refusal page, so a front layer may have refused it before WordPress did"; rc=3 ;;
    *:'http=30'*'wp-login.php'*) echo "inconclusive: the cookie was not accepted as a login; copy it again from a logged-in administrator session"; rc=3 ;;
    *) echo "inconclusive: unclassified answer for theme-editor.php: $editor_out"; rc=3 ;;
  esac
  exit "$rc"
)
```

### Read the active plugins for a second factor or login limiting

REASONED: No WordPress instance runs in the authoring environment. Core has no second factor and no attempt counter (pluggable.php lines 690-741), and the brute-force handbook page says WordPress core does not include 2FA, so this host read lists the active plugins with `wp plugin list --status=active --fields=name,status --skip-update-check` for you to read. `wp plugin list` is the `list` subcommand of extension-command v3.2.0 (Plugin_Command.php lines 2088-2114), whose own example passes `--status=active` (line 2055) and which reads `--fields` at line 2094. Without `--skip-update-check` (line 2020), the command forces a plugin update check first (CommandWithUpgrade.php lines 1093-1097), which deletes the stored update data and fetches it again, so the block passes it. [WP-CLI plugin list](https://github.com/wp-cli/extension-command/blob/2098b3f759c6b75e8b174f0daa948e557fbb1f1c/src/Plugin_Command.php#L2088-L2114), [WP-CLI forced update check](https://github.com/wp-cli/extension-command/blob/2098b3f759c6b75e8b174f0daa948e557fbb1f1c/src/WP_CLI/CommandWithUpgrade.php#L1093-L1097), [brute-force handbook page](https://developer.wordpress.org/advanced-administration/security/brute-force/) (as of 2026-12-22). The block passes when a plugin named `two-factor`, the slug in the Two Factor plugin's wordpress.org URL, is active, but that pass counts only with a check by hand that a password alone no longer logs in an account that has a second factor. Any other list is inconclusive until you confirm a reviewed second-factor or login-limiting plugin, or a front layer, by hand; neither of those is a finding. It changes nothing.

```bash
(
  set +x
  set +e
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_WORDPRESS_PATH'
  if [ "${1-}" != PASTE_WHOLE_BLOCK ]; then
    echo "paste the whole block, including its set -- line; not probing"; exit 2
  fi
  shift
  if [ "$#" -ne 1 ]; then
    echo "the set -- line needs exactly 1 value; not probing"; exit 2
  fi
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the path holds a non-ASCII character: give an ASCII path; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  wproot=$1
  case "$wproot" in
    /*) ;;
    *) echo "an absolute WordPress directory is required; not probing"; exit 2 ;;
  esac
  if ! command -v wp >/dev/null 2>&1; then
    echo "WP-CLI (wp) is not on PATH; not probing"; exit 2
  fi
  case "$(LC_ALL=C; case "$wproot" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # checked again on the named copy the probe uses
    a) ;;
    n) echo "the path holds a non-ASCII character: give an ASCII path (a host would need its punycode, xn--, form); not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$wproot" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
      echo "substitute every placeholder inside the quotes; not probing"; exit 2 ;;
    *[[:cntrl:]]*)
      echo "control character in input; not probing"; exit 2 ;;
    *)
      plugins_out=$(wp --path="$wproot" plugin list --status=active --fields=name,status --skip-update-check)
      plugins_rc=$? ;;
  esac
  if [ "$plugins_rc" -ne 0 ]; then
    echo "inconclusive: wp plugin list failed"; exit 3
  fi
  printf '%s\n' "$plugins_out"
  if printf '%s\n' "$plugins_out" | grep -q '^two-factor[[:space:]]'; then
    echo "expected fixed result: the Two Factor plugin is active; confirm by hand that a password alone no longer logs in an account that has a second factor"
    exit 0
  fi
  echo "inconclusive: no two-factor plugin is active; read the list above for a reviewed second-factor or login-limiting plugin, or confirm a front layer (step 5)"
  exit 3
)
```

### Read the listeners on the host, then probe the database and PHP-FPM ports from a second host

REASONED: No host or listener runs in the authoring environment. On the WordPress and database hosts, read the whole listener table with the block below, as root, because `ss` names the process only for sockets the reader may inspect. Any php-fpm line whose local address is not loopback is a finding, as step 2 asks; any mysqld or mariadbd line, and any other line for port 3306, whose local address is `0.0.0.0`, `[::]`, `*` or a public address is a finding, and a private address there is acceptable only on a separate database host whose firewall admits only the WordPress host. The sample configuration's `DB_HOST` default is `localhost` (wp-config-sample.php line 32); inference: over a UNIX socket that needs no network listener. The official MySQL 8.4 image exposes 3306 (Dockerfile.oracle line 122, `EXPOSE 3306 33060`). The MariaDB 12.3 image exposes 3306 too, and its server process is `mariadbd` (12.3/Dockerfile lines 141-142). Port 9000 is the php-fpm default listen port and is not backed by a pinned source, because the official WordPress fpm image's Dockerfile has no EXPOSE line; adjust either port if yours differs. [MySQL 8.4 image EXPOSE](https://github.com/docker-library/mysql/blob/4fc9c40422deb8748321f1a84ed1482881e681f6/8.4/Dockerfile.oracle#L122-L122), [MariaDB 12.3 image EXPOSE and CMD](https://github.com/MariaDB/mariadb-docker/blob/6d240f3f748945c6269342938ee436c1ed67c53c/12.3/Dockerfile#L141-L142).

```bash
ss -tlnp   # read every listener as root; php-fpm should name 127.0.0.1 or [::1], and mysqld or mariadbd may also name a private address on a separate, firewalled database host
```

REASONED: following block; no second host exists in the authoring environment. Run the next block from another host on the same network that should not reach the database, not the WordPress host itself, such as a second server or a container on another network. Give the WordPress or database host's address, and as the second value a TCP port that you know is open to this host there, such as 443 or 22, as a positive control. When the control port does not connect, the block exits 3, because a mistyped host, a missing route and a bash without `/dev/tcp` fail exactly like a closed port. After a working control, a TCP connection that opens on 3306 or 9000 is a finding, an exit status of 1 or 124 is reported as the expected fixed result, and any other status is inconclusive. Status 124 means timed out; status 1 is what a refused connection gives, but another local failure can give it too, so read it as no connection, not as proof of a refusal. It needs bash and `timeout` and sends no data.

```bash
(
  set +x
  set +e
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_WORDPRESS_HOST_ADDRESS' 'REPLACE_WITH_OPEN_CONTROL_PORT'
  if [ "${1-}" != PASTE_WHOLE_BLOCK ]; then
    echo "paste the whole block, including its set -- line; not probing"; exit 2
  fi
  shift
  if [ "$#" -ne 2 ]; then
    echo "the set -- line needs exactly 2 values; not probing"; exit 2
  fi
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the control port, value 2, which must be digits only
  case "$2" in
    *REPLACE_WITH_*|"") echo "substitute every placeholder inside the quotes; not probing"; exit 2 ;;
    *[!0123456789]*|0*|??????*) echo "the control port must be a number from 1 to 65535; not probing"; exit 2 ;;
  esac
  if [ "$2" -gt 65535 ]; then
    echo "the control port must be a number from 1 to 65535; not probing"; exit 2
  fi
  ctl=$2
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host holds a non-ASCII character: give its ASCII (punycode, xn--) form or an IP address; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  host=$1
  case "$(LC_ALL=C; case "$host" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # checked again on the named copy the probes use
    a) ;;
    n) echo "the host holds a non-ASCII character: give its ASCII (punycode, xn--) form or an IP address; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  if ! command -v timeout >/dev/null 2>&1; then
    echo "timeout is not on PATH; not probing"; exit 2
  fi
  rc=0
  case "$host" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
      echo "substitute every placeholder inside the quotes; not probing"; exit 2 ;;
    *[!0123456789abcdefABCDEFghijklmnopqrstuvwxyzGHIJKLMNOPQRSTUVWXYZ.:-]*)
      echo "give a host name or IP address only, without scheme, port or path; not probing"; exit 2 ;;
    *)
      # shellcheck disable=SC2016  # $1 and $2 expand in the child bash, which gets the host and port as arguments
      timeout 5 bash -c 'exec 3<>"/dev/tcp/$1/$2"' sc-port-probe "$host" "$ctl"
      ctl_rc=$?
      # shellcheck disable=SC2016  # as above
      timeout 5 bash -c 'exec 3<>"/dev/tcp/$1/$2"' sc-port-probe "$host" 3306 2>/dev/null
      db_rc=$?
      # shellcheck disable=SC2016  # as above
      timeout 5 bash -c 'exec 3<>"/dev/tcp/$1/$2"' sc-port-probe "$host" 9000 2>/dev/null
      fpm_rc=$? ;;
  esac
  if [ "$ctl_rc" -ne 0 ]; then
    echo "inconclusive: the positive control could not connect to port $ctl on $host (exit $ctl_rc), so a failure on 3306 or 9000 would prove nothing; check the host name, the route and that this bash supports /dev/tcp"; exit 3
  fi
  echo "positive control: port $ctl on $host accepts connections from this host"
  for pair in "3306:$db_rc:bind the database privately" "9000:$fpm_rc:put PHP-FPM on a UNIX socket or loopback"; do
    port=${pair%%:*}
    rest=${pair#*:}
    prc=${rest%%:*}
    fix=${rest#*:}
    case "$prc" in
      0) echo "FINDING (REASONED): port $port on $host accepts connections from this host; $fix (step 2)"; rc=1 ;;
      1|124) echo "expected fixed result: port $port on $host did not accept a connection (exit $prc; 124 means timed out)" ;;
      *) echo "inconclusive: the probe of port $port failed in an unexpected way (exit $prc)"; if [ "$rc" -eq 0 ]; then rc=3; fi ;;
    esac
  done
  exit "$rc"
)
```

### Compare the running core version with 7.2

REASONED: No WordPress instance runs in the authoring environment. `wp core version` prints the `$wp_version` of the installed core (Core_Command.php lines 1050-1087, core-command v3.0.4). As of 2026-12-22, 7.2 is the current release (step 13). The pinned 7.2.0 tag's `version.php` says `7.2-src` (line 19), and core-command drops `-src` before it compares versions in its update check (Core_Command.php line 1838), so the block likewise counts `7.2-src` as 7.2. Inference: a version below 7.2, or a 7.2 beta or release candidate, is a finding; a later 7.2.x or a version above 7.2 is newer than the 7.2.0 this guide was checked against, so recheck the guide's version-specific details. A plain 7.2 passes only as the current release of 2026-12-22, so look for a newer one. [WP-CLI core version](https://github.com/wp-cli/core-command/blob/331cc74bb0588185b8b323d07078adf81d6f27ed/src/Core_Command.php#L1050-L1087), [WP-CLI -src comparison](https://github.com/wp-cli/core-command/blob/331cc74bb0588185b8b323d07078adf81d6f27ed/src/Core_Command.php#L1838-L1838), [7.2.0 version.php](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/version.php#L19-L19).

```bash
(
  set +x
  set +e
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_WORDPRESS_PATH'
  if [ "${1-}" != PASTE_WHOLE_BLOCK ]; then
    echo "paste the whole block, including its set -- line; not probing"; exit 2
  fi
  shift
  if [ "$#" -ne 1 ]; then
    echo "the set -- line needs exactly 1 value; not probing"; exit 2
  fi
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the path holds a non-ASCII character: give an ASCII path; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  wproot=$1
  case "$wproot" in
    /*) ;;
    *) echo "an absolute WordPress directory is required; not probing"; exit 2 ;;
  esac
  if ! command -v wp >/dev/null 2>&1; then
    echo "WP-CLI (wp) is not on PATH; not probing"; exit 2
  fi
  case "$(LC_ALL=C; case "$wproot" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # checked again on the named copy the probe uses
    a) ;;
    n) echo "the path holds a non-ASCII character: give an ASCII path (a host would need its punycode, xn--, form); not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$wproot" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
      echo "substitute every placeholder inside the quotes; not probing"; exit 2 ;;
    *[[:cntrl:]]*)
      echo "control character in input; not probing"; exit 2 ;;
    *)
      ver=$(wp --path="$wproot" core version) ;;
  esac
  case "$ver" in
    7.2|7.2.0|7.2-src)
      echo "expected fixed result: core is $ver, the release this guide was checked against and the current one as of 2026-12-22; check wordpress.org for a newer one"; exit 0 ;;
    7.2.[0123456789]|7.2.[0123456789][0123456789])
      echo "core is $ver, newer than the 7.2.0 this guide was checked against; recheck its version-specific details"; exit 0 ;;
    7.2-*)
      echo "FINDING (REASONED): core is the pre-release $ver; install the 7.2 release"; exit 1 ;;
    [0123456].*|7.[01]|7.[01].*|7.[01]-*)
      echo "FINDING (REASONED): core is $ver, older than the current 7.2 release; update it (step 13)"; exit 1 ;;
    7.[3456789]*|[89].*|[123456789][0123456789].*)
      echo "core is $ver, newer than this guide's 7.2 basis; recheck its version-specific details"; exit 0 ;;
    *)
      echo "inconclusive: could not read a version from wp core version: $ver"; exit 3 ;;
  esac
)
```

### Check that a client-sent X-Forwarded-Proto does not turn plain HTTP into HTTPS

REASONED: No WordPress instance or container runs in the authoring environment. The official image's `wp-config-docker.php` sets `HTTPS` to `on` whenever the request's `X-Forwarded-Proto` header contains `https` (lines 122-124), and `wp-login.php` redirects to HTTPS only when `FORCE_SSL_ADMIN` is on and `is_ssl()` is false (lines 14-24). The block requests `wp-login.php` over plain HTTP without following redirects, once without the header and once with `X-Forwarded-Proto: https`. Inference: a redirect to `https://` without the header and a 200 with the login form with it is a finding, because a client-sent header then decides `is_ssl()`. The block knows that form by its field `user_login` (wp-login.php line 1513) and does not print the page; a 200 without it is inconclusive, because another page may stand in. The block passes only when both answers redirect to the same `https://` target; another target with the header is inconclusive. Inference: once the header makes `is_ssl()` true, core skips its own redirect, and a plugin may send the request elsewhere. A 401 or 403 without the header is inconclusive too, because `wp-login.php` is then refused before any redirect can be seen; run the block from an allowed host too. With a port in the base URL there is no pass; to test port 80, give the base URL without a port. For an `https://` URL with a port the block sends neither request; inference: they would reach the TLS port. For an `http://` URL with a port it tests that port, where a finding still counts and an unchanged redirect is inconclusive. Run it from outside your network against the public address, and also against the origin's own address if that is reachable. [wp-config-docker.php X-Forwarded-Proto block](https://github.com/docker-library/wordpress/blob/d1af2245d896ffcac6a9f49565ddc3aac126d903/latest/php8.4/apache/wp-config-docker.php#L122-L124), [wp-login.php HTTPS redirect](https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-login.php#L14-L24).

```bash
(
  set +x
  set +e
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_WORDPRESS_BASE_URL'
  if [ "${1-}" != PASTE_WHOLE_BLOCK ]; then
    echo "paste the whole block, including its set -- line; not probing"; exit 2
  fi
  shift
  if [ "$#" -ne 1 ]; then
    echo "the set -- line needs exactly 1 value; not probing"; exit 2
  fi
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the URL holds a non-ASCII character: give its host's ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  base=$1
  case "$(LC_ALL=C; case "$base" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # checked again on the named copy the probes use
    a) ;;
    n) echo "the URL holds a non-ASCII character: give its host's ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$base" in
    https://*|http://*) ;;
    *) echo "an https:// or http:// base URL is required; not probing"; exit 2 ;;
  esac
  case "$base" in
    *'@'*|*'?'*|*'#'*|*' '*)
      echo "use a base URL without credentials, query, fragment or spaces; not probing"; exit 2 ;;
  esac
  base=${base%/}
  plain="http://${base#*://}"
  host_part="${base#*://}"
  host_part="${host_part%%/*}"
  case "${host_part##*]}" in   # what follows the bracket of an IPv6 host, or the whole host part
    *:*) has_port=yes ;;
    *) has_port=no ;;
  esac
  rc=0
  case "$base" in
    *REPLACE_WITH_*|*'<'*|*'>'*|*example.com*|"")
      echo "substitute every placeholder inside the quotes; not probing"; exit 2 ;;
    *[[:cntrl:]]*)
      echo "control character in input; not probing"; exit 2 ;;
    *)
      case "$has_port:$base" in
        yes:https://*) echo "inconclusive: the base URL holds a port, so plain HTTP to it would reach the TLS port, not port 80; nothing was requested; check port 80 by hand, or give a base URL without a port if the site has one"; exit 3 ;;
      esac
      bare_out=$(curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
        -o /dev/null \
        -w 'http=%{http_code} redirect=%{redirect_url} exit=%{exitcode} err=%{errormsg}' \
        "$plain/wp-login.php")
      spoof_out=$(curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 \
        -H 'X-Forwarded-Proto: https' \
        -w '\nhttp=%{http_code} redirect=%{redirect_url} exit=%{exitcode} err=%{errormsg}' \
        "$plain/wp-login.php") ;;
  esac
  if printf '%s\n' "$spoof_out" | grep -q 'user_login'; then spoof_form=yes; else spoof_form=no; fi
  spoof_out=$(printf '%s\n' "$spoof_out" | tail -n 1)   # the status line only; the body is not printed
  echo "without the header: $bare_out"
  echo "with X-Forwarded-Proto: https: $spoof_out"
  case "$bare_out" in
    'http=30'*' redirect=https://'*) ;;
    'http=000 '*) echo "inconclusive: nothing answered on plain HTTP at this address"; exit 3 ;;
    'http=401 '*|'http=403 '*) echo "inconclusive: wp-login.php is refused to this network, so this block cannot see the header's effect; run it from an allowed host too"; exit 3 ;;
    *) echo "inconclusive: plain HTTP did not redirect to HTTPS even without the header, so this block cannot see the header's effect; set FORCE_SSL_ADMIN (step 3)"; exit 3 ;;
  esac
  case "$spoof_form:$spoof_out" in
    *:'http=30'*' redirect=https://'*)
      bare_to=${bare_out#* redirect=}
      spoof_to=${spoof_out#* redirect=}
      if [ "${spoof_to%% exit=*}" = "${bare_to%% exit=*}" ]; then
        if [ "$has_port" = yes ]; then
          echo "inconclusive: the header did not change the HTTPS redirect on the port in the base URL, but this block passes only a base URL without a port; to test port 80, leave the port out"; rc=3
        else
          echo "expected fixed result: a client-sent X-Forwarded-Proto did not change the HTTPS redirect"
        fi
      else
        echo "inconclusive: the header changed the redirect target, so it may have made plain HTTP count as HTTPS; compare the two targets above"; rc=3
      fi ;;
    yes:'http=200 '*) echo "FINDING (REASONED): a client-sent X-Forwarded-Proto: https made plain HTTP count as HTTPS; have your proxy overwrite the header, or drop the image's header block (step 14)"; rc=1 ;;
    *:'http=200 '*) echo "inconclusive: the answer with the header is a 200 without the WordPress login form, so another page may stand in for it; read that page yourself"; rc=3 ;;
    *) echo "inconclusive: unclassified answer with the header: $spoof_out"; rc=3 ;;
  esac
  exit "$rc"
)
```

### Verification scope

REASONED: whole Verify section, summarizing the units above. No WordPress instance, web server, container or network access was available while writing this guide, so no check ran against a service, and every outcome is REASONED from the 7.2.0, WP-CLI, docker-library, MariaDB image, Docker documentation and PHP manual sources cited in each step. No check proves that login limiting or a second factor works, because core has none to test; the plugin read only lists active plugins, so confirm your plugin or front layer by hand with a test account. No check reads the login form's error texts (step 8), and the checks for one user and for `?author=ID` need the ID of a user who has published posts.

## Sources (checked December 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

Repository sources are the WordPress development repository at tag `7.2.0` (commit `790d8bafc313b3d151e7bb8f0e87749a56c2038e`) and the docker-library/wordpress repository at commit `d1af2245d896ffcac6a9f49565ddc3aac126d903`. The MySQL image `EXPOSE` line is in `8.4/Dockerfile.oracle` at docker-library/mysql commit `4fc9c40422deb8748321f1a84ed1482881e681f6`. The MariaDB image's `EXPOSE` and `CMD` lines are in `12.3/Dockerfile` at MariaDB/mariadb-docker commit `6d240f3f748945c6269342938ee436c1ed67c53c`. The WP-CLI sources are core-command v3.0.4, entity-command v3.0.7, extension-command v3.2.0 and wp-cli v3.0.1, at the commits in their URLs. Line numbers in the prose above are at the pinned revision of their own repository; not all of them appear in a URL's fragment.

- WordPress wp-config.php lookup and setup redirect (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-load.php#L40-L101
- WordPress wp-config.php parent-directory lookup (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-load.php#L47-L55
- WordPress setup-config.php existing-config check (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/setup-config.php#L22-L61
- WordPress setup-config.php database form (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/setup-config.php#L241-L241
- WordPress setup-config.php configuration write (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/setup-config.php#L474-L494
- WordPress install.php installed gate (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/install.php#L221-L230
- WordPress install.php open setup form (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/install.php#L90-L219
- WordPress install.php page header (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/install.php#L76-L76
- WordPress setup-config.php page header (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/setup-config.php#L131-L131
- WordPress redirect to install.php before the install (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/load.php#L947-L965
- WordPress install.php wp_install() call (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/install.php#L448-L448
- WordPress wp_install() administrator account (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/includes/upgrade.php#L49-L130
- WordPress wp-config-sample.php (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/wp-config-sample.php#L23-L58
- WordPress wp-config-sample.php database settings (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/wp-config-sample.php#L23-L38
- WordPress debug defaults (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/default-constants.php#L78-L111
- WordPress debug log path (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/load.php#L618-L641
- WordPress environment type (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/load.php#L281-L296
- WordPress FORCE_SSL_ADMIN default (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/default-constants.php#L353-L360
- WordPress wp_authenticate() (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/pluggable.php#L690-L741
- WordPress is_ssl() (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/load.php#L1699-L1712
- WordPress file capability map (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/capabilities.php#L605-L643
- WordPress file-editor capability lock (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/capabilities.php#L605-L618
- WordPress file-mod case list and uploads exception (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/capabilities.php#L619-L643
- WordPress wp_is_file_mod_allowed() filter (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/load.php#L1880-L1880
- WordPress xmlrpc_enabled scope (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/class-wp-xmlrpc-server.php#L196-L235
- WordPress application password support (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/user.php#L5202-L5203
- WordPress REST users listing (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api/endpoints/class-wp-rest-users-controller.php#L328-L332
- WordPress REST users who=authors permission check (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api/endpoints/class-wp-rest-users-controller.php#L245-L260
- WordPress XML-RPC method map (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/class-wp-xmlrpc-server.php#L81-L174
- WordPress XML-RPC string element (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/IXR/class-IXR-value.php#L92-L94
- WordPress REST users routes (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api/endpoints/class-wp-rest-users-controller.php#L41-L75
- WordPress REST single user route (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api/endpoints/class-wp-rest-users-controller.php#L77-L90
- WordPress REST single user lookup and permission check (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api/endpoints/class-wp-rest-users-controller.php#L453-L512
- WordPress REST user slug field (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api/endpoints/class-wp-rest-users-controller.php#L1101-L1103
- WordPress nicename from the login name (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/user.php#L2377-L2383
- WordPress REST current user without a login (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api/endpoints/class-wp-rest-users-controller.php#L543-L552
- WordPress REST failed application password status (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api.php#L1375-L1384
- WordPress rest_route query variable (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api.php#L212-L212
- WordPress rest_api_loaded() (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api.php#L456-L463
- WordPress wp-json prefix (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api.php#L513-L521
- WordPress REST rewrite rules (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api.php#L226-L229
- WordPress ?author= redirect (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/canonical.php#L333-L347
- WordPress author URL and author_link filter (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/author-template.php#L391-L423
- WordPress author base default (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/class-wp-rewrite.php#L43-L49
- WordPress author permalink structure (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/class-wp-rewrite.php#L677-L690
- WordPress login error texts (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/user.php#L183-L222
- WordPress login error display and login_errors filter (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-login.php#L243-L290
- WordPress users sitemap entries (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/sitemaps/providers/class-wp-sitemaps-users.php#L39-L163
- WordPress sitemap switch, routes and 404 answers (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/sitemaps/class-wp-sitemaps.php#L88-L217
- WordPress sitemap URL forms (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/sitemaps/class-wp-sitemaps-provider.php#L148-L170
- WordPress sitemap provider filter (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/sitemaps/class-wp-sitemaps-registry.php#L37-L58
- WordPress sitemap XML (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/sitemaps/class-wp-sitemaps-renderer.php#L198-L233
- WordPress sitemap query redirect (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/canonical.php#L447-L449
- WordPress sitemap URL lookup (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/sitemaps.php#L103-L133
- WordPress sitemap hook (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/default-filters.php#L575-L575
- WordPress canonical redirect hook (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/default-filters.php#L703-L703
- WordPress wp-login.php actions (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-login.php#L472-L472
- WordPress registration switch (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-login.php#L1091-L1107
- WordPress robots.txt admin-ajax.php line (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/functions.php#L1762-L1762
- WordPress uploads path (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/functions.php#L2517-L2522
- WordPress wp_die() status argument (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/functions.php#L3909-L3914
- WordPress status text for 429 (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/functions.php#L1462-L1462
- WordPress application password authentication (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/user.php#L372-L387
- WordPress application password request filter (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/user.php#L389-L398
- WordPress Basic authentication read (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/user.php#L521-L536
- WordPress automatic updater switch (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/includes/class-wp-automatic-updater.php#L116-L131
- WordPress automatic updater file-mod check (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/includes/class-wp-automatic-updater.php#L107-L110
- WordPress wp_salt() placeholder handling (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/pluggable.php#L2649-L2716
- Official image wp-config-docker.php: https://github.com/docker-library/wordpress/blob/d1af2245d896ffcac6a9f49565ddc3aac126d903/latest/php8.4/apache/wp-config-docker.php#L26-L130
- Official image entrypoint: https://github.com/docker-library/wordpress/blob/d1af2245d896ffcac6a9f49565ddc3aac126d903/latest/php8.4/apache/docker-entrypoint.sh#L70-L96
- Official image X-Forwarded-Proto block: https://github.com/docker-library/wordpress/blob/d1af2245d896ffcac6a9f49565ddc3aac126d903/latest/php8.4/apache/wp-config-docker.php#L122-L124
- Official image apache Dockerfile base: https://github.com/docker-library/wordpress/blob/d1af2245d896ffcac6a9f49565ddc3aac126d903/latest/php8.4/apache/Dockerfile#L7-L7
- Official image fpm Dockerfile base: https://github.com/docker-library/wordpress/blob/d1af2245d896ffcac6a9f49565ddc3aac126d903/latest/php8.4/fpm/Dockerfile#L7-L7
- WordPress setup-config.php step default (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/setup-config.php#L100-L100
- WordPress setup-config.php step 2 posted values (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/setup-config.php#L294-L302
- WordPress setup-config.php configuration display (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/setup-config.php#L405-L461
- WordPress wp-login.php HTTPS redirect (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-login.php#L14-L24
- WordPress version.php (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/version.php#L19-L19
- WordPress theme-editor.php multisite redirect (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/theme-editor.php#L12-L15
- WordPress theme editor menu condition (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/menu.php#L273-L276
- WordPress theme-editor.php edit_themes check (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/theme-editor.php#L17-L19
- WordPress theme editor form (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/theme-editor.php#L291-L291
- WordPress admin page refusal (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/includes/menu.php#L389-L399
- WordPress refusal page element (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/functions.php#L4005-L4008
- WordPress DISALLOW_FILE_EDIT capability lock (7.2.0): https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/capabilities.php#L609-L617
- Official MySQL 8.4 image EXPOSE line (8.4/Dockerfile.oracle): https://github.com/docker-library/mysql/blob/4fc9c40422deb8748321f1a84ed1482881e681f6/8.4/Dockerfile.oracle#L122-L122
- MariaDB 12.3 image EXPOSE and CMD lines (12.3/Dockerfile): https://github.com/MariaDB/mariadb-docker/blob/6d240f3f748945c6269342938ee436c1ed67c53c/12.3/Dockerfile#L141-L142
- WordPress HTTPS handbook page: https://developer.wordpress.org/advanced-administration/security/https/
- WordPress brute-force handbook page: https://developer.wordpress.org/advanced-administration/security/brute-force/
- WordPress hardening handbook page: https://developer.wordpress.org/advanced-administration/security/hardening/
- WordPress file permissions page: https://developer.wordpress.org/advanced-administration/server/file-permissions/
- WordPress upgrading page: https://developer.wordpress.org/advanced-administration/upgrade/upgrading/
- WordPress REST authentication page: https://developer.wordpress.org/rest-api/using-the-rest-api/authentication/
- WordPress REST users reference: https://developer.wordpress.org/rest-api/reference/users/
- WordPress xmlrpc_enabled reference: https://developer.wordpress.org/reference/hooks/xmlrpc_enabled/
- WP-CLI core install options (core-command v3.0.4): https://github.com/wp-cli/core-command/blob/331cc74bb0588185b8b323d07078adf81d6f27ed/src/Core_Command.php#L504-L532
- WP-CLI generated password output (core-command v3.0.4): https://github.com/wp-cli/core-command/blob/331cc74bb0588185b8b323d07078adf81d6f27ed/src/Core_Command.php#L848-L850
- WP-CLI core version (core-command v3.0.4): https://github.com/wp-cli/core-command/blob/331cc74bb0588185b8b323d07078adf81d6f27ed/src/Core_Command.php#L1050-L1087
- WP-CLI -src version comparison (core-command v3.0.4): https://github.com/wp-cli/core-command/blob/331cc74bb0588185b8b323d07078adf81d6f27ed/src/Core_Command.php#L1838-L1838
- WP-CLI user create and delete (entity-command v3.0.7): https://github.com/wp-cli/entity-command/blob/45f740e0d4a481c9b54970a242dd98a93f2b27e3/src/User_Command.php#L297-L564
- WP-CLI application-password create (entity-command v3.0.7): https://github.com/wp-cli/entity-command/blob/45f740e0d4a481c9b54970a242dd98a93f2b27e3/src/User_Application_Password_Command.php#L302-L365
- WP-CLI delete status, CommandWithDBObject.php (entity-command v3.0.7): https://github.com/wp-cli/entity-command/blob/45f740e0d4a481c9b54970a242dd98a93f2b27e3/src/WP_CLI/CommandWithDBObject.php#L121-L171
- WP-CLI get_many(), Fetchers/Base.php (wp-cli v3.0.1): https://github.com/wp-cli/wp-cli/blob/da33766c9baab287b6dddc95d63908f11e52c2be/php/WP_CLI/Fetchers/Base.php#L53-L67
- WP-CLI plugin list (extension-command v3.2.0): https://github.com/wp-cli/extension-command/blob/2098b3f759c6b75e8b174f0daa948e557fbb1f1c/src/Plugin_Command.php#L2088-L2114
- WP-CLI forced update check (extension-command v3.2.0): https://github.com/wp-cli/extension-command/blob/2098b3f759c6b75e8b174f0daa948e557fbb1f1c/src/WP_CLI/CommandWithUpgrade.php#L1093-L1097
- WordPress 7.2 announcement: https://wordpress.org/news/2026/12/vince/
- WordPress 7.1.5 security release: https://wordpress.org/news/2026/11/wordpress-7-1-5-release/
- wordpress-develop security advisories: https://github.com/WordPress/wordpress-develop/security/advisories
- Two Factor plugin: https://wordpress.org/plugins/two-factor/
- PHP manual, booleans: https://www.php.net/manual/en/language.types.boolean.php
- PHP manual, core php.ini directives (auto_prepend_file): https://www.php.net/manual/en/ini.core.php
- Docker CLI reference, docker port (read 2026-12-24): https://docs.docker.com/reference/cli/docker/container/port/
- Docker CLI reference, docker inspect (read 2026-12-24): https://docs.docker.com/reference/cli/docker/inspect/
- Docker host network driver (read 2026-12-24): https://docs.docker.com/engine/network/drivers/host/
- Docker Hub record of the tag 7.2.0-php8.4-apache (read 2026-12-24): https://hub.docker.com/v2/repositories/library/wordpress/tags/7.2.0-php8.4-apache
- Docker Hub record of the tag 7.2.0-php8.4-fpm (read 2026-12-24): https://hub.docker.com/v2/repositories/library/wordpress/tags/7.2.0-php8.4-fpm
- curl manual, `exitcode` and `errormsg` write-out variables (added in curl 7.75.0): https://curl.se/docs/manpage.html


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- wordpress: WordPress (wordpress-develop) (7.2.0)
- wordpress-docker: docker-library/wordpress (d1af2245d896ffcac6a9f49565ddc3aac126d903)
- wordpress-docs: WordPress documentation (developer.wordpress.org and wordpress.org) (unknown)
- php-docs: PHP manual (php.net) (unknown)
- wp-cli-core: wp-cli/core-command (331cc74bb0588185b8b323d07078adf81d6f27ed)
- wp-cli-entity: wp-cli/entity-command (45f740e0d4a481c9b54970a242dd98a93f2b27e3)
- wp-cli-extension: wp-cli/extension-command (2098b3f759c6b75e8b174f0daa948e557fbb1f1c)
- mysql-docker: docker-library/mysql (4fc9c40422deb8748321f1a84ed1482881e681f6)
- mariadb-docker: MariaDB/mariadb-docker (6d240f3f748945c6269342938ee436c1ed67c53c)
- wp-cli: wp-cli/wp-cli (da33766c9baab287b6dddc95d63908f11e52c2be)
- docker-docs: Docker documentation (docs.docker.com) (unknown)
- docker-hub: Docker Hub tag records (hub.docker.com) (unknown)
- curl: curl minimum write-out version (7.75.0)

Claims (full source mapping in the JSON block below):

- install-redirect (REASONED; wordpress): Without wp-config.php in ABSPATH, or one directory up with no wp-settings.php there, wp-load.php redirects any request whose URL does not already contain setup-config to wp-admin/setup-config.php, which takes database settings from the request.
- install-gate (REASONED; wordpress): setup-config.php stops with The file wp-config.php already exists once the file exists, and install.php stops with You appear to have already installed WordPress once is_blog_installed() is true.
- install-cli (REASONED; wp-cli-core): WP-CLI wp core install finishes the install from the host, without the web installer.
- cfg-salts (REASONED; wordpress): The shipped wp-config-sample.php sets AUTH_KEY through NONCE_SALT, eight constants, to put your unique phrase here, and DB_HOST to localhost.
- cfg-parent (REASONED; wordpress, wordpress-docs): wp-load.php loads wp-config.php from the directory above ABSPATH when no wp-settings.php sits there.
- tls-is-ssl (REASONED; wordpress, wordpress-docs): is_ssl() is true only when the HTTPS server variable is on or 1, or, when HTTPS is unset, SERVER_PORT is 443; it reads no forwarded header.
- tls-force-admin (REASONED; wordpress): FORCE_SSL_ADMIN defaults to false unless the site URL already uses https.
- auth-none (REASONED; wordpress, wordpress-docs): Core has no login rate limit, lockout or second factor; the Two Factor plugin and login-limiting plugins are options, not core controls.
- auth-apppw (REASONED; wordpress, wordpress-docs, wp-cli-entity): wp_is_application_passwords_supported() is true only when is_ssl() is true or the environment type is local; wp user application-password create --porcelain prints only the new password.
- apppw-delete (REASONED; wp-cli-entity, wp-cli): Inference from the code: wp user delete exits 0 for a login that no user has, because get_many() only warns and leaves it out, and _delete() starts with status 0; so the block also asks for the Success: Removed user line.
- apppw-refusal (REASONED; wordpress): On /wp-json/wp/v2/users/me core answers 401 without a login and after a failed application password, so a 403 there is inconclusive, and a plain-HTTP 401 passes only when the password worked over HTTPS. A 200 over plain HTTP that names the throwaway login is a finding; a plain-HTTP redirect to a URL that is not https, or a port in the base URL, is inconclusive.
- xmlrpc-filter (REASONED; wordpress, wordpress-docs): The xmlrpc_enabled filter controls only XML-RPC methods that need authentication, not pingbacks or other methods that need none.
- rest-users (REASONED; wordpress, wordpress-docs): For a request whose user lacks list_users, the REST users controller's default query lists only users with published posts in a REST-visible post type; who=authors skips that limit but is refused unless the user can edit posts of a REST-visible type that supports authors.
- rest-user-id (REASONED; wordpress): An anonymous request for /wp-json/wp/v2/users/ID, the same route under /index.php/wp-json/ or its rest_route form returns that user's slug when the user has published posts in a REST-visible post type; core answers 404 with rest_user_invalid_id for an ID that no user has, so a 404 does not show that the route is closed.
- author-redirect (REASONED; wordpress): With other than plain permalinks, ?author=ID redirects to the author URL of a user with a published post, under /author/ by default. The author base and the author_link filter can change that URL, so a redirect to an /author/ URL is a finding, and one to any other URL but the home page is inconclusive.
- users-sitemap (REASONED; wordpress): Core lists author URLs in /wp-sitemap-users-1.xml, or a query form with plain permalinks, while blog_public is on, unless the wp_sitemaps_enabled or wp_sitemaps_add_provider filter turns the list off. The file form then answers 404, and with other permalinks the query form redirects to the home page. A loc element is a finding; a redirect to an unknown URL is inconclusive.
- login-errors (REASONED; wordpress): The login form answers an unknown username and a wrong password with different texts, so it shows which names exist. The login_errors filter can change the texts; no check here reads them.
- perm-edit (REASONED; wordpress, wordpress-docs): DISALLOW_FILE_EDIT removes edit_files, edit_plugins and edit_themes; DISALLOW_FILE_MODS also blocks plugin and theme installs and uploads and core updates; inference: media uploads stay allowed, as that case list has no upload_files entry.
- dbg-defaults (REASONED; wordpress): WP_DEBUG defaults to false unless a development mode or a development or local environment type is set, WP_DEBUG_LOG to false and WP_DEBUG_DISPLAY to true; while WP_DEBUG is true, WP_DEBUG_LOG true writes WP_CONTENT_DIR/debug.log, which defaults to ABSPATH/wp-content, so a wp-content/debug.log served over HTTP is a finding.
- upd-disable (REASONED; wordpress, wordpress-docs): AUTOMATIC_UPDATER_DISABLED set to true disables the automatic updater; WP_AUTO_UPDATE_CORE and filters are the finer controls.
- docker-env (REASONED; wordpress-docker): wp-config-docker.php reads WORDPRESS_DB_*, the eight WORDPRESS_*_KEY and *_SALT variables, WORDPRESS_TABLE_PREFIX, WORDPRESS_DEBUG and WORDPRESS_CONFIG_EXTRA, each with a _FILE form read first.
- docker-salts (REASONED; wordpress-docker): With wp-config.php missing or empty and any WORDPRESS_ variable set, the entrypoint copies wp-config-docker.php and replaces each put your unique phrase here with a random string.
- docker-tags (REASONED; wordpress-docker, docker-hub): The guide was checked against the image sources at the pinned commit, not a pulled image. Docker Hub served other digests for 7.2.0-php8.4-apache and 7.2.0-php8.4-fpm on 2026-12-24 than on 2026-12-22, so read the current top-level digest there and pull by it.
- verify-http (REASONED; wordpress): Anonymous findings: install.php or setup-config.php showing core's installer page or redirecting to the other one; wp-login.php showing the login form or redirecting to an install screen; plain HTTP answering without an https redirect, unless 4xx, 5xx or a redirect to another host or another form of this host; demo.sayHello answering; a user slug in any of the three REST forms.
- verify-config (REASONED; wordpress, wordpress-docs, php-docs): On the host, a placeholder salt line in wp-config.php or a mode not ending in 0 is a finding; a failed grep or stat is inconclusive. Reading the settings in the file can find a wrong one but cannot show that one is right, because other code can decide it. A missing, null, computed, conditional, commented-out or repeated value is not decided.
- verify-ports (REASONED; docker-docs, wordpress-docker): A docker port line with a wildcard address is a finding, and an empty listing is inconclusive, because Docker discards published ports in host network mode. The docker inspect check prints only names that start with WORDPRESS_; a password, key or salt name without _FILE is a finding.
- verify-dbpass (REASONED; wordpress): An anonymous request for wp-config.php whose body contains DB_PASSWORD is a finding; a redirect, a 429, a server error or a 200 with any other body that is not empty is inconclusive; setup-config.php shows a generated configuration only in step 2, from database values the requester posts.
- verify-editor (REASONED; wordpress): theme-editor.php refuses a user without edit_themes, and DISALLOW_FILE_EDIT maps edit_themes to do_not_allow, so a 200 answer that shows an administrator the editor's form is a finding. A 403 passes only with the wp-die-message element of core's refusal page; any other 200 or 403 is inconclusive.
- verify-mfa (REASONED; wordpress, wordpress-docs, wp-cli-extension): Core has no second factor or attempt counter, so an active two-factor plugin in wp plugin list passes only with a check by hand that a password alone no longer logs in an account that has a second factor; any other active plugin list needs a manual check.
- verify-listeners (REASONED; wordpress, mysql-docker, mariadb-docker): DB_HOST defaults to localhost; the MySQL and MariaDB images expose 3306, and MariaDB runs mariadbd. Findings: a php-fpm TCP listener on any address but loopback; a mysqld, mariadbd or port 3306 listener on a wildcard or public address; a TCP connection to 3306 or 9000 from a second host that should not reach them. 9000 has no pinned source.
- verify-version (REASONED; wordpress, wp-cli-core, wordpress-docs): wp core version prints the installed wp_version; 7.2-src counts as 7.2 because core-command drops -src when comparing, and a version below 7.2 or a 7.2 pre-release is a finding; a later 7.2.x is newer than the 7.2.0 checked here.
- verify-xfp (REASONED; wordpress-docker, wordpress): The official image sets HTTPS on when X-Forwarded-Proto contains https, so a plain-HTTP wp-login.php that redirects to https without the header but answers 200 with the login form with it is a finding. A 200 without that form, another https target, or an unchanged redirect on a base URL with a port is inconclusive.
- verify-curl-version (REASONED; curl): The curl blocks need curl 7.75.0 or later, which added the exitcode and errormsg write-out variables.

````json
{
  "schema": 1,
  "checked": "2026-12-24",
  "documentation_checked": "2026-12",
  "body_sha256": "f4f330c43d6424a460ceac30d9d2dbef5eb73b7c8a3388214f678888e1857cba",
  "components": {
    "wordpress": {
      "name": "WordPress (wordpress-develop)",
      "basis": "7.2.0",
      "sources": {
        "sf2b9c8362a53": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-load.php#L40-L101",
        "s4851d4b8e5cb": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/setup-config.php#L22-L61",
        "s2a3335abeea1": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/install.php#L221-L230",
        "s57c3e2126e09": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/install.php#L448-L448",
        "s0a006bbe915d": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/includes/upgrade.php#L49-L130",
        "s64c8597c574f": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api/endpoints/class-wp-rest-users-controller.php#L245-L260",
        "sbfcbe3e8ee77": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/wp-config-sample.php#L23-L58",
        "s21d105a0e7ab": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/default-constants.php#L78-L111",
        "s0c3079ff4bd2": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/load.php#L618-L641",
        "sce3ba5b821c4": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/load.php#L1699-L1712",
        "s2152ec9e4e3f": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/capabilities.php#L605-L643",
        "sde79c678ac38": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/class-wp-xmlrpc-server.php#L196-L235",
        "s51df0a6a7029": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/user.php#L5202-L5203",
        "sdf634cca3f9f": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api/endpoints/class-wp-rest-users-controller.php#L328-L332",
        "sddf6819b6228": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/includes/class-wp-automatic-updater.php#L116-L131",
        "s49005ef25031": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/setup-config.php#L474-L494",
        "s74b162069f5d": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/pluggable.php#L690-L741",
        "s70448c0de157": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/default-constants.php#L353-L360",
        "sd43cf608bec3": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/setup-config.php#L405-L461",
        "s062315527bf9": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/setup-config.php#L100-L100",
        "s097b01f9fd92": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/setup-config.php#L294-L302",
        "s44688fe5092e": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-login.php#L14-L24",
        "sc66c272d6db0": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/version.php#L19-L19",
        "sfd391e836d57": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/theme-editor.php#L17-L19",
        "s6e97e8dcb4dc": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/capabilities.php#L609-L617",
        "s380aaed56147": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/load.php#L281-L296",
        "sb67b70148629": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/load.php#L1880-L1880",
        "s6613531bce04": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/functions.php#L3909-L3914",
        "sb354fa304c2b": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api/endpoints/class-wp-rest-users-controller.php#L77-L90",
        "s1ea64ae1ab15": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api/endpoints/class-wp-rest-users-controller.php#L453-L512",
        "s566d4abc6198": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api/endpoints/class-wp-rest-users-controller.php#L1101-L1103",
        "sd4db09629b47": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/canonical.php#L333-L347",
        "sa0ce8d58e423": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/install.php#L90-L219",
        "sd28a2724b0f9": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/load.php#L947-L965",
        "sa65bfc906421": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/functions.php#L1462-L1462",
        "s57781fdc7b1a": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api/endpoints/class-wp-rest-users-controller.php#L543-L552",
        "s6c4902957859": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api.php#L1375-L1384",
        "s7a951f10220e": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/author-template.php#L391-L423",
        "s36b47f092707": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/class-wp-rewrite.php#L43-L49",
        "sa2dae9441e2b": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/class-wp-rewrite.php#L677-L690",
        "s7c9277d08b1c": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/user.php#L183-L222",
        "sbef7aa707246": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-login.php#L243-L290",
        "s78003316cdcf": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/sitemaps/providers/class-wp-sitemaps-users.php#L39-L163",
        "s7a221077a519": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/sitemaps/class-wp-sitemaps.php#L88-L217",
        "sa04d7b834439": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/sitemaps/class-wp-sitemaps-provider.php#L148-L170",
        "s1fd630444027": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/sitemaps/class-wp-sitemaps-registry.php#L37-L58",
        "s4e98be5eab7e": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/sitemaps/class-wp-sitemaps-renderer.php#L198-L233",
        "s5b3f02c9d1e0": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/canonical.php#L447-L449",
        "sd46200bb7c47": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/sitemaps.php#L103-L133",
        "s66bb7142ff04": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/default-filters.php#L575-L575",
        "s7d195c3ad133": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/default-filters.php#L703-L703",
        "sbe5730f6b3be": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/rest-api.php#L226-L229",
        "sb321068ff27e": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/install.php#L76-L76",
        "s4571da725972": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/setup-config.php#L131-L131",
        "sbca7dd67a504": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/IXR/class-IXR-value.php#L92-L94",
        "s747527b6a5a6": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/user.php#L2377-L2383",
        "s934ca3d2a06b": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/theme-editor.php#L291-L291",
        "sc4ac904560d9": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-admin/includes/menu.php#L389-L399",
        "s85da961d530f": "https://github.com/WordPress/wordpress-develop/blob/790d8bafc313b3d151e7bb8f0e87749a56c2038e/src/wp-includes/functions.php#L4005-L4008"
      }
    },
    "wordpress-docker": {
      "name": "docker-library/wordpress",
      "basis": "d1af2245d896ffcac6a9f49565ddc3aac126d903",
      "sources": {
        "s41f8d1c1a436": "https://github.com/docker-library/wordpress/blob/d1af2245d896ffcac6a9f49565ddc3aac126d903/latest/php8.4/apache/wp-config-docker.php#L26-L130",
        "s8960a88dcf8c": "https://github.com/docker-library/wordpress/blob/d1af2245d896ffcac6a9f49565ddc3aac126d903/latest/php8.4/apache/docker-entrypoint.sh#L70-L96",
        "s88a21c985965": "https://github.com/docker-library/wordpress/blob/d1af2245d896ffcac6a9f49565ddc3aac126d903/latest/php8.4/apache/wp-config-docker.php#L122-L124"
      }
    },
    "wordpress-docs": {
      "name": "WordPress documentation (developer.wordpress.org and wordpress.org)",
      "basis": "unknown",
      "sources": {
        "s4fc2ffc05020": "https://developer.wordpress.org/advanced-administration/security/https/",
        "s093f89f8d5e0": "https://developer.wordpress.org/advanced-administration/security/brute-force/",
        "sab9cd768e405": "https://developer.wordpress.org/advanced-administration/security/hardening/",
        "s7f147db68c37": "https://developer.wordpress.org/advanced-administration/server/file-permissions/",
        "s54dcfb3cd6ca": "https://developer.wordpress.org/advanced-administration/upgrade/upgrading/",
        "s45db32fc5628": "https://developer.wordpress.org/rest-api/using-the-rest-api/authentication/",
        "s35b9fcfd4c6f": "https://developer.wordpress.org/rest-api/reference/users/",
        "sd4f739b22d41": "https://developer.wordpress.org/reference/hooks/xmlrpc_enabled/",
        "s38808f4ad201": "https://wordpress.org/plugins/two-factor/",
        "s4141a8a1285f": "https://wordpress.org/news/2026/12/vince/"
      }
    },
    "php-docs": {
      "name": "PHP manual (php.net)",
      "basis": "unknown",
      "sources": {
        "se4a19a898372": "https://www.php.net/manual/en/language.types.boolean.php",
        "sc9e417e2ad6f": "https://www.php.net/manual/en/ini.core.php"
      }
    },
    "wp-cli-core": {
      "name": "wp-cli/core-command",
      "basis": "331cc74bb0588185b8b323d07078adf81d6f27ed",
      "sources": {
        "se0c742507f46": "https://github.com/wp-cli/core-command/blob/331cc74bb0588185b8b323d07078adf81d6f27ed/src/Core_Command.php#L504-L532",
        "s319d47f37a7a": "https://github.com/wp-cli/core-command/blob/331cc74bb0588185b8b323d07078adf81d6f27ed/src/Core_Command.php#L1050-L1087",
        "s45421abe6710": "https://github.com/wp-cli/core-command/blob/331cc74bb0588185b8b323d07078adf81d6f27ed/src/Core_Command.php#L1838-L1838"
      }
    },
    "wp-cli-entity": {
      "name": "wp-cli/entity-command",
      "basis": "45f740e0d4a481c9b54970a242dd98a93f2b27e3",
      "sources": {
        "s9fa1dba4126c": "https://github.com/wp-cli/entity-command/blob/45f740e0d4a481c9b54970a242dd98a93f2b27e3/src/User_Application_Password_Command.php#L302-L365",
        "sefa6408cc764": "https://github.com/wp-cli/entity-command/blob/45f740e0d4a481c9b54970a242dd98a93f2b27e3/src/WP_CLI/CommandWithDBObject.php#L121-L171",
        "sf314aa1577bd": "https://github.com/wp-cli/entity-command/blob/45f740e0d4a481c9b54970a242dd98a93f2b27e3/src/User_Command.php#L297-L564"
      }
    },
    "wp-cli-extension": {
      "name": "wp-cli/extension-command",
      "basis": "2098b3f759c6b75e8b174f0daa948e557fbb1f1c",
      "sources": {
        "sf6651653029a": "https://github.com/wp-cli/extension-command/blob/2098b3f759c6b75e8b174f0daa948e557fbb1f1c/src/Plugin_Command.php#L2088-L2114"
      }
    },
    "mysql-docker": {
      "name": "docker-library/mysql",
      "basis": "4fc9c40422deb8748321f1a84ed1482881e681f6",
      "sources": {
        "saac8530d7ff5": "https://github.com/docker-library/mysql/blob/4fc9c40422deb8748321f1a84ed1482881e681f6/8.4/Dockerfile.oracle#L122-L122"
      }
    },
    "mariadb-docker": {
      "name": "MariaDB/mariadb-docker",
      "basis": "6d240f3f748945c6269342938ee436c1ed67c53c",
      "sources": {
        "s2f4ad3ccead5": "https://github.com/MariaDB/mariadb-docker/blob/6d240f3f748945c6269342938ee436c1ed67c53c/12.3/Dockerfile#L141-L142"
      }
    },
    "wp-cli": {
      "name": "wp-cli/wp-cli",
      "basis": "da33766c9baab287b6dddc95d63908f11e52c2be",
      "sources": {
        "sb89e55c91bfc": "https://github.com/wp-cli/wp-cli/blob/da33766c9baab287b6dddc95d63908f11e52c2be/php/WP_CLI/Fetchers/Base.php#L53-L67"
      }
    },
    "docker-docs": {
      "name": "Docker documentation (docs.docker.com)",
      "basis": "unknown",
      "sources": {
        "s2d0044efa7d0": "https://docs.docker.com/reference/cli/docker/container/port/",
        "s451f69c7d754": "https://docs.docker.com/reference/cli/docker/inspect/",
        "s6732393fd414": "https://docs.docker.com/engine/network/drivers/host/"
      }
    },
    "docker-hub": {
      "name": "Docker Hub tag records (hub.docker.com)",
      "basis": "unknown",
      "sources": {
        "s8f9214011810": "https://hub.docker.com/v2/repositories/library/wordpress/tags/7.2.0-php8.4-apache",
        "scefeb8ac81fa": "https://hub.docker.com/v2/repositories/library/wordpress/tags/7.2.0-php8.4-fpm"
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
    "install-redirect": {"text": "Without wp-config.php in ABSPATH, or one directory up with no wp-settings.php there, wp-load.php redirects any request whose URL does not already contain setup-config to wp-admin/setup-config.php, which takes database settings from the request.", "components": ["wordpress"], "sources": ["wordpress:sf2b9c8362a53", "wordpress:s4851d4b8e5cb", "wordpress:s49005ef25031", "wordpress:s097b01f9fd92"], "status": "REASONED"},
    "install-gate": {"text": "setup-config.php stops with The file wp-config.php already exists once the file exists, and install.php stops with You appear to have already installed WordPress once is_blog_installed() is true.", "components": ["wordpress"], "sources": ["wordpress:s4851d4b8e5cb", "wordpress:s2a3335abeea1"], "status": "REASONED"},
    "install-cli": {"text": "WP-CLI wp core install finishes the install from the host, without the web installer.", "components": ["wp-cli-core"], "sources": ["wp-cli-core:se0c742507f46"], "status": "REASONED"},
    "cfg-salts": {"text": "The shipped wp-config-sample.php sets AUTH_KEY through NONCE_SALT, eight constants, to put your unique phrase here, and DB_HOST to localhost.", "components": ["wordpress"], "sources": ["wordpress:sbfcbe3e8ee77"], "status": "REASONED"},
    "cfg-parent": {"text": "wp-load.php loads wp-config.php from the directory above ABSPATH when no wp-settings.php sits there.", "components": ["wordpress", "wordpress-docs"], "sources": ["wordpress:sf2b9c8362a53", "wordpress-docs:sab9cd768e405"], "status": "REASONED"},
    "tls-is-ssl": {"text": "is_ssl() is true only when the HTTPS server variable is on or 1, or, when HTTPS is unset, SERVER_PORT is 443; it reads no forwarded header.", "components": ["wordpress", "wordpress-docs"], "sources": ["wordpress:sce3ba5b821c4", "wordpress-docs:s4fc2ffc05020"], "status": "REASONED"},
    "tls-force-admin": {"text": "FORCE_SSL_ADMIN defaults to false unless the site URL already uses https.", "components": ["wordpress"], "sources": ["wordpress:s70448c0de157"], "status": "REASONED"},
    "auth-none": {"text": "Core has no login rate limit, lockout or second factor; the Two Factor plugin and login-limiting plugins are options, not core controls.", "components": ["wordpress", "wordpress-docs"], "sources": ["wordpress:s74b162069f5d", "wordpress-docs:s093f89f8d5e0", "wordpress-docs:s38808f4ad201"], "status": "REASONED"},
    "auth-apppw": {"text": "wp_is_application_passwords_supported() is true only when is_ssl() is true or the environment type is local; wp user application-password create --porcelain prints only the new password.", "components": ["wordpress", "wordpress-docs", "wp-cli-entity"], "sources": ["wordpress:s51df0a6a7029", "wordpress-docs:s45db32fc5628", "wp-cli-entity:s9fa1dba4126c"], "status": "REASONED", "verify": [2]},
    "apppw-delete": {"text": "Inference from the code: wp user delete exits 0 for a login that no user has, because get_many() only warns and leaves it out, and _delete() starts with status 0; so the block also asks for the Success: Removed user line.", "components": ["wp-cli-entity", "wp-cli"], "sources": ["wp-cli-entity:sefa6408cc764", "wp-cli-entity:sf314aa1577bd", "wp-cli:sb89e55c91bfc"], "status": "REASONED", "verify": [2]},
    "apppw-refusal": {"text": "On /wp-json/wp/v2/users/me core answers 401 without a login and after a failed application password, so a 403 there is inconclusive, and a plain-HTTP 401 passes only when the password worked over HTTPS. A 200 over plain HTTP that names the throwaway login is a finding; a plain-HTTP redirect to a URL that is not https, or a port in the base URL, is inconclusive.", "components": ["wordpress"], "sources": ["wordpress:s57781fdc7b1a", "wordpress:s6c4902957859", "wordpress:s566d4abc6198", "wordpress:s747527b6a5a6"], "status": "REASONED", "verify": [2]},
    "xmlrpc-filter": {"text": "The xmlrpc_enabled filter controls only XML-RPC methods that need authentication, not pingbacks or other methods that need none.", "components": ["wordpress", "wordpress-docs"], "sources": ["wordpress:sde79c678ac38", "wordpress-docs:sd4f739b22d41"], "status": "REASONED"},
    "rest-users": {"text": "For a request whose user lacks list_users, the REST users controller's default query lists only users with published posts in a REST-visible post type; who=authors skips that limit but is refused unless the user can edit posts of a REST-visible type that supports authors.", "components": ["wordpress", "wordpress-docs"], "sources": ["wordpress:sdf634cca3f9f", "wordpress:s64c8597c574f", "wordpress-docs:s35b9fcfd4c6f"], "status": "REASONED"},
    "rest-user-id": {"text": "An anonymous request for /wp-json/wp/v2/users/ID, the same route under /index.php/wp-json/ or its rest_route form returns that user's slug when the user has published posts in a REST-visible post type; core answers 404 with rest_user_invalid_id for an ID that no user has, so a 404 does not show that the route is closed.", "components": ["wordpress"], "sources": ["wordpress:sb354fa304c2b", "wordpress:s1ea64ae1ab15", "wordpress:s566d4abc6198", "wordpress:sbe5730f6b3be"], "status": "REASONED"},
    "author-redirect": {"text": "With other than plain permalinks, ?author=ID redirects to the author URL of a user with a published post, under /author/ by default. The author base and the author_link filter can change that URL, so a redirect to an /author/ URL is a finding, and one to any other URL but the home page is inconclusive.", "components": ["wordpress"], "sources": ["wordpress:sd4db09629b47", "wordpress:s7a951f10220e", "wordpress:s36b47f092707", "wordpress:sa2dae9441e2b"], "status": "REASONED", "verify": [1]},
    "users-sitemap": {"text": "Core lists author URLs in /wp-sitemap-users-1.xml, or a query form with plain permalinks, while blog_public is on, unless the wp_sitemaps_enabled or wp_sitemaps_add_provider filter turns the list off. The file form then answers 404, and with other permalinks the query form redirects to the home page. A loc element is a finding; a redirect to an unknown URL is inconclusive.", "components": ["wordpress"], "sources": ["wordpress:s78003316cdcf", "wordpress:s7a221077a519", "wordpress:sa04d7b834439", "wordpress:s1fd630444027", "wordpress:s4e98be5eab7e", "wordpress:s5b3f02c9d1e0", "wordpress:sd46200bb7c47", "wordpress:s66bb7142ff04", "wordpress:s7d195c3ad133"], "status": "REASONED", "verify": [1]},
    "login-errors": {"text": "The login form answers an unknown username and a wrong password with different texts, so it shows which names exist. The login_errors filter can change the texts; no check here reads them.", "components": ["wordpress"], "sources": ["wordpress:s7c9277d08b1c", "wordpress:sbef7aa707246"], "status": "REASONED"},
    "perm-edit": {"text": "DISALLOW_FILE_EDIT removes edit_files, edit_plugins and edit_themes; DISALLOW_FILE_MODS also blocks plugin and theme installs and uploads and core updates; inference: media uploads stay allowed, as that case list has no upload_files entry.", "components": ["wordpress", "wordpress-docs"], "sources": ["wordpress:s2152ec9e4e3f", "wordpress:sb67b70148629", "wordpress-docs:sab9cd768e405"], "status": "REASONED"},
    "dbg-defaults": {"text": "WP_DEBUG defaults to false unless a development mode or a development or local environment type is set, WP_DEBUG_LOG to false and WP_DEBUG_DISPLAY to true; while WP_DEBUG is true, WP_DEBUG_LOG true writes WP_CONTENT_DIR/debug.log, which defaults to ABSPATH/wp-content, so a wp-content/debug.log served over HTTP is a finding.", "components": ["wordpress"], "sources": ["wordpress:s21d105a0e7ab", "wordpress:s0c3079ff4bd2"], "status": "REASONED", "verify": [3]},
    "upd-disable": {"text": "AUTOMATIC_UPDATER_DISABLED set to true disables the automatic updater; WP_AUTO_UPDATE_CORE and filters are the finer controls.", "components": ["wordpress", "wordpress-docs"], "sources": ["wordpress:sddf6819b6228", "wordpress-docs:s54dcfb3cd6ca"], "status": "REASONED"},
    "docker-env": {"text": "wp-config-docker.php reads WORDPRESS_DB_*, the eight WORDPRESS_*_KEY and *_SALT variables, WORDPRESS_TABLE_PREFIX, WORDPRESS_DEBUG and WORDPRESS_CONFIG_EXTRA, each with a _FILE form read first.", "components": ["wordpress-docker"], "sources": ["wordpress-docker:s41f8d1c1a436"], "status": "REASONED"},
    "docker-salts": {"text": "With wp-config.php missing or empty and any WORDPRESS_ variable set, the entrypoint copies wp-config-docker.php and replaces each put your unique phrase here with a random string.", "components": ["wordpress-docker"], "sources": ["wordpress-docker:s8960a88dcf8c"], "status": "REASONED"},
    "docker-tags": {"text": "The guide was checked against the image sources at the pinned commit, not a pulled image. Docker Hub served other digests for 7.2.0-php8.4-apache and 7.2.0-php8.4-fpm on 2026-12-24 than on 2026-12-22, so read the current top-level digest there and pull by it.", "components": ["wordpress-docker", "docker-hub"], "sources": ["wordpress-docker:s41f8d1c1a436", "wordpress-docker:s8960a88dcf8c", "docker-hub:s8f9214011810", "docker-hub:scefeb8ac81fa"], "status": "REASONED"},
    "verify-http": {"text": "Anonymous findings: install.php or setup-config.php showing core's installer page or redirecting to the other one; wp-login.php showing the login form or redirecting to an install screen; plain HTTP answering without an https redirect, unless 4xx, 5xx or a redirect to another host or another form of this host; demo.sayHello answering; a user slug in any of the three REST forms.", "components": ["wordpress"], "sources": ["wordpress:s2a3335abeea1", "wordpress:s4851d4b8e5cb", "wordpress:s6613531bce04", "wordpress:s44688fe5092e", "wordpress:sde79c678ac38", "wordpress:sdf634cca3f9f", "wordpress:sb354fa304c2b", "wordpress:s1ea64ae1ab15", "wordpress:s566d4abc6198", "wordpress:sd4db09629b47", "wordpress:sa0ce8d58e423", "wordpress:sd28a2724b0f9", "wordpress:sa65bfc906421", "wordpress:sf2b9c8362a53", "wordpress:sbca7dd67a504", "wordpress:sbe5730f6b3be", "wordpress:sb321068ff27e", "wordpress:s4571da725972"], "status": "REASONED", "verify": [1]},
    "verify-config": {"text": "On the host, a placeholder salt line in wp-config.php or a mode not ending in 0 is a finding; a failed grep or stat is inconclusive. Reading the settings in the file can find a wrong one but cannot show that one is right, because other code can decide it. A missing, null, computed, conditional, commented-out or repeated value is not decided.", "components": ["wordpress", "wordpress-docs", "php-docs"], "sources": ["wordpress:sbfcbe3e8ee77", "wordpress:s380aaed56147", "wordpress:s0c3079ff4bd2", "wordpress-docs:s7f147db68c37", "php-docs:se4a19a898372", "php-docs:sc9e417e2ad6f"], "status": "REASONED"},
    "verify-ports": {"text": "A docker port line with a wildcard address is a finding, and an empty listing is inconclusive, because Docker discards published ports in host network mode. The docker inspect check prints only names that start with WORDPRESS_; a password, key or salt name without _FILE is a finding.", "components": ["docker-docs", "wordpress-docker"], "sources": ["docker-docs:s2d0044efa7d0", "docker-docs:s451f69c7d754", "docker-docs:s6732393fd414", "wordpress-docker:s41f8d1c1a436"], "status": "REASONED"},
    "verify-dbpass": {"text": "An anonymous request for wp-config.php whose body contains DB_PASSWORD is a finding; a redirect, a 429, a server error or a 200 with any other body that is not empty is inconclusive; setup-config.php shows a generated configuration only in step 2, from database values the requester posts.", "components": ["wordpress"], "sources": ["wordpress:sd43cf608bec3", "wordpress:s062315527bf9", "wordpress:s097b01f9fd92", "wordpress:sbfcbe3e8ee77"], "status": "REASONED", "verify": [4]},
    "verify-editor": {"text": "theme-editor.php refuses a user without edit_themes, and DISALLOW_FILE_EDIT maps edit_themes to do_not_allow, so a 200 answer that shows an administrator the editor's form is a finding. A 403 passes only with the wp-die-message element of core's refusal page; any other 200 or 403 is inconclusive.", "components": ["wordpress"], "sources": ["wordpress:sfd391e836d57", "wordpress:s6e97e8dcb4dc", "wordpress:s2152ec9e4e3f", "wordpress:s934ca3d2a06b", "wordpress:sc4ac904560d9", "wordpress:s85da961d530f"], "status": "REASONED", "verify": [5]},
    "verify-mfa": {"text": "Core has no second factor or attempt counter, so an active two-factor plugin in wp plugin list passes only with a check by hand that a password alone no longer logs in an account that has a second factor; any other active plugin list needs a manual check.", "components": ["wordpress", "wordpress-docs", "wp-cli-extension"], "sources": ["wordpress:s74b162069f5d", "wordpress-docs:s093f89f8d5e0", "wordpress-docs:s38808f4ad201", "wp-cli-extension:sf6651653029a"], "status": "REASONED", "verify": [6]},
    "verify-listeners": {"text": "DB_HOST defaults to localhost; the MySQL and MariaDB images expose 3306, and MariaDB runs mariadbd. Findings: a php-fpm TCP listener on any address but loopback; a mysqld, mariadbd or port 3306 listener on a wildcard or public address; a TCP connection to 3306 or 9000 from a second host that should not reach them. 9000 has no pinned source.", "components": ["wordpress", "mysql-docker", "mariadb-docker"], "sources": ["wordpress:sbfcbe3e8ee77", "mysql-docker:saac8530d7ff5", "mariadb-docker:s2f4ad3ccead5"], "status": "REASONED", "verify": [7, 8]},
    "verify-version": {"text": "wp core version prints the installed wp_version; 7.2-src counts as 7.2 because core-command drops -src when comparing, and a version below 7.2 or a 7.2 pre-release is a finding; a later 7.2.x is newer than the 7.2.0 checked here.", "components": ["wordpress", "wp-cli-core", "wordpress-docs"], "sources": ["wordpress:sc66c272d6db0", "wp-cli-core:s319d47f37a7a", "wp-cli-core:s45421abe6710", "wordpress-docs:s4141a8a1285f"], "status": "REASONED", "verify": [9]},
    "verify-xfp": {"text": "The official image sets HTTPS on when X-Forwarded-Proto contains https, so a plain-HTTP wp-login.php that redirects to https without the header but answers 200 with the login form with it is a finding. A 200 without that form, another https target, or an unchanged redirect on a base URL with a port is inconclusive.", "components": ["wordpress-docker", "wordpress"], "sources": ["wordpress-docker:s88a21c985965", "wordpress:s44688fe5092e"], "status": "REASONED", "verify": [10]},
    "verify-curl-version": {"text": "The curl blocks need curl 7.75.0 or later, which added the exitcode and errormsg write-out variables.", "components": ["curl"], "sources": ["curl:s2b2686afaf41"], "status": "REASONED", "verify": [1, 2, 3, 4, 5, 10]}
  }
}
````
<!-- version-basis:end -->
