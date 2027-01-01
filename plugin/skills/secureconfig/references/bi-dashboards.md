# BI dashboards: Metabase, Superset, Redash

Metabase, Apache Superset and Redash are business intelligence tools that turn database queries into charts and dashboards. This guide helps your AI assistant deploy them securely, including private access with MFA at the fronting layer, secured setup and signing secrets, and read-only database accounts unless a dashboard must write data.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/bi-dashboards.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against Metabase v0.66.1 and v0.65.10, Redash v26.9.0, environ 1.2.0, Ring Jetty adapter 1.15.6, Jetty 12.1.13, and Metabase encryption docs v0.65 and v0.66; 1 further source is pinned to a commit and 4 carry no recorded version. Metadata reviewed 2026-12-19; documentation checked September 2026. The guide records 31 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

The dates above are the guide's own; passages marked October, November or December 2026 were checked then.

These tools hold live connections to your production databases and cache query results in their own
storage. An exposed instance, or one still running default or example credentials, leaks both the
dashboards themselves and the databases behind them. One rule dominates everything tool-specific
below, the same as [admin-uis.md](admin-uis.md): **never public.** Reach it over SSH port
forwarding, a tailnet ([tailscale.md](tailscale.md)), or Cloudflare Access ([cloudflare.md](cloudflare.md)),
with MFA enforced at that fronting layer ([mfa.md](mfa.md)), and connect it to the database with a
least-privilege, read-only account wherever the dashboards do not need to write back.

## Before you stop or replace a container

Some steps below stop a tool or update Docker Engine.

**Look first who can reach the tool**, [as docker.md shows](docker.md#who-can-reach-it). If somebody can who should not, or if you are not sure, take [the closing order](docker.md#the-closing-order) for its containers now, whether they were started with `--rm` or not. It begins with a pause, and it saves the settings with its saving block. Take every container of the tool, as the order says: for Redash the server, each worker and the scheduler. If nobody can, see [Before an ordinary update](docker.md#before-an-ordinary-update).

If the tool runs in a container, then look at how it was started. This prints `true` first if that was with `--rm`, and then
its mounts:
`docker inspect -f '{{.HostConfig.AutoRemove}} {{json .Mounts}}' REPLACE_WITH_CONTAINER_NAME`. Take any first word but `false`, an error too, as `true`.

Docker [deletes a container started with `--rm`](https://docs.docker.com/reference/cli/docker/container/run/) when it stops, with everything that it alone
holds and with its volumes that have no name of yours. The values that you gave with `-e` go with it, such
as `MB_ENCRYPTION_SECRET_KEY` or `REDASH_SECRET_KEY`. Without `--rm`, they go when the container is removed.

**The key that encrypts stored data may stand only in the container:** `MB_ENCRYPTION_SECRET_KEY` for Metabase, `SECRET_KEY` for Superset, and `REDASH_SECRET_KEY` for Redash, or `REDASH_COOKIE_SECRET` where only that one is set. Keep it as it is for the first new start. Data that lies only in the container or in a volume without a name goes with a `--rm` container, so copy it first, as the order says.

**Where data and keys lie:** Metabase keeps its file database in `/metabase.db` in the container, if you set neither `MB_DB_FILE` nor an external database ([start script, line 93](https://github.com/metabase/metabase/blob/v0.66.1/bin/docker/run_metabase.sh#L93)). Superset's default database is `superset.db` under [`SUPERSET_HOME`](https://github.com/apache/superset/blob/3d01094d231712e3470eb625be3f9925aeaeadb5/superset/config.py), `/app/superset_home` in [its image](https://github.com/apache/superset/blob/3d01094d231712e3470eb625be3f9925aeaeadb5/Dockerfile). A `superset_config.py` can hold `SECRET_KEY`: look on the `PYTHONPATH` and at [`SUPERSET_CONFIG_PATH`](https://superset.apache.org/admin-docs/configuration/configuring-superset). Superset's [Compose stack](https://github.com/apache/superset/blob/3d01094d231712e3470eb625be3f9925aeaeadb5/docker-compose.yml) keeps its database in PostgreSQL, service `db`, volume `db_home`, and reads its settings from [`docker/.env`](https://github.com/apache/superset/blob/3d01094d231712e3470eb625be3f9925aeaeadb5/docker/.env) and `docker/.env-local`, `SUPERSET_SECRET_KEY` among them. Redash's [setup script](https://github.com/getredash/setup/blob/5190b9ed99cd6b8d6663ef1f74ffcf8eea309636/setup.sh) keeps both secrets in `/opt/redash/env` and its PostgreSQL data in `/opt/redash/postgres-data`. Copy each key file, and a file database (`/metabase.db`, or the folder of the file that `MB_DB_FILE` names, or the folder that holds `superset.db`), during the pause and before any kill. Copy them also when they lie in a volume that you named or in a folder of the host. Only a container that you may stop is copied after its stop: nobody can reach it who should not, no service or unit starts it, and its first word is `false`, as [Before an ordinary update](docker.md#before-an-ordinary-update) says. Do not copy the data folder or volume of a database while it runs: back it up with its own tool, as [the closing order](docker.md#the-closing-order) says (not run).

**When a step gives you a new container,** the proxy, the tunnel and the service still lead to the old one. Publish the new one on `127.0.0.1` only, and see your data in it first. Then set the proxy or tunnel to its port, or to its name on a shared Docker network. If somebody could reach the old one who should not, open that route last, as [the closing order](docker.md#the-closing-order) says.

If a service or Compose started the old one, change its unit file or Compose file before you start it that way again. It has to start the new container: with the place of the new data, the new key and no open port. That start can delete the old container, so see your data in the new place first. Run `systemctl daemon-reload`, with `--user` for a user service. End the container that you made by hand with `docker stop` before the service starts its own, because two containers must never use one data folder or volume at the same time. Only then turn the service on, or start Compose. Turn on a timer, path, socket, cron job or update tool again only after that, once it too starts the new one (this paragraph and the one before it not run).

**If a tool that others can reach runs in no container,** stop its process now, or stop and disable its service with `systemctl disable --now REPLACE_WITH_SERVICE`, and keep its data folder. `systemctl show -p TriggeredBy REPLACE_WITH_SERVICE` names a timer, path or socket that starts it: put each on that same line after the service, with its ending, `.timer`, `.path` or `.socket` (not run). For a user service use `systemctl --user` in both commands, as that account. If a process manager runs it, turn it off there. Then put `#` before each cron line that starts it, and stop the tool again if it came back meanwhile (not run). Look with `ss -tlnp` that its port is gone, and once more after two minutes (not run).

Then set its bind address to `127.0.0.1`, for Metabase `MB_JETTY_HOST=127.0.0.1`, for Superset under Gunicorn `-b 127.0.0.1:8088`, for Redash `REDASH_GUNICORN_BIND=127.0.0.1:5000`. A socket unit has an address of its own, at `ListenStream=`: set that to `127.0.0.1` too (this guide's reasoning, not run). Replace keys and passwords that others may know, but keep the key that encrypts stored data for the first start. Before the start, close every proxy or tunnel route to the tool that others can use, and ask for its public address too, over IPv4 and IPv6. Then start it, for a service with `systemctl enable --now REPLACE_WITH_SERVICE`. Leave a timer, path, socket or cron job off until the test from outside has passed. First see that the tool answers on `127.0.0.1`, or the test from outside shows nothing. Then, from another machine, try the tool's own port over IPv4 and IPv6: nothing may answer (not run). Remove users that you do not know, look for roles, settings and data that you did not set, and end all sessions. Before you open the route, change a Superset or Redash key that others may know, because one that is known can forge logins, as the tool's section below says (not run). Open the route last (not run).

## Metabase

The first account created during setup becomes the admin account, so an instance reachable on the
network before you finish the setup wizard lets whoever gets there first claim admin. Complete
setup before the instance is reachable from anywhere but you.

Metabase binds a wildcard address by default, as of both v0.66.1 and v0.65.10, the two
releases this guide covers;
every construct this paragraph cites is the same at both. Metabase reads each `MB_` setting
from a `.lein-env` file in the working directory (and a `.boot-env` classpath resource), then the
environment, then JVM options such as `-Dmb.jetty.host`, each overriding the one before. The jar
leaves Jetty's host unset unless the last of those layers to set `MB_JETTY_HOST` gives it a non-blank
value (an empty value in a later layer masks an address in an earlier one), and Jetty binds the
wildcard address when no host is set; the official image's entrypoint instead exports
`MB_JETTY_HOST=0.0.0.0`, every IPv4 address, whenever the variable is unset or empty. The port is
3000 unless the last layer to set `MB_JETTY_PORT` gives it a non-blank value. For a jar behind a
local proxy set
`MB_JETTY_HOST=127.0.0.1`, and in Docker publish only to host loopback (`127.0.0.1:3000:3000`),
before the first start.

Metabase keeps the connection details of every database you add in its application database, and
encrypts them there only once `MB_ENCRYPTION_SECRET_KEY` is set; the current environment-variable
reference gives its default as null. Set it before you add the first database, to a random value of
at least 16 characters (Metabase's v0.65 and v0.66 docs suggest `openssl rand -base64 32`). Metabase cannot
decrypt those details without the key, and losing or changing it means resetting every encrypted
connection in the Admin Panel. So this guide's advice is to store the key first: put it in a
password manager or another place that you can recover, apart from the application database, and
read it back from there. Only then start Metabase with it for the first time: by the reference named
below, that start can already encrypt older values with it.

**On an instance that already holds data, read this before you touch the key.** If an instance that
already had its key reports that the database is not encrypted, do not run `enable-encryption`. Both
encryption pages say that "someone has changed the application database directly" then, and tell you to
restore a backup. A wrong key, they say, is reported separately, as a key mismatch. If a key is set
already, never just put another in its place: change it only with the vendor's command `rotate-encryption-key`.
How to set a first key on such an instance, or to change one, is on Metabase's [encryption page](https://www.metabase.com/docs/v0.66/databases/encrypting-details-at-rest); this guide does not cover it.

Warnings for that change, whichever way you make it:

- **Before any key change, see how Metabase runs, before you stop it.** If somebody can reach it who should not, take [the closing order](docker.md#the-closing-order) first, whatever started it. That kills it, so skip the next four points and change the key only on a copy, as the paragraph below on a killed instance says. If nobody can, first turn off each cron job or update tool that can start it, as [the closing order](docker.md#the-closing-order) says (not run). Then go by the one of the next four points that fits.
  - **A systemd service or unit.** If a systemd service starts the container, take [the closing order](docker.md#the-closing-order), which kills it, and change the key only on a copy, as the paragraph below on a killed instance says. Then make a new container on that copy with the new key, and do not start the old one again.
  - **By hand with `--rm`.** If it was started with `--rm`, do not stop it: end it as [Before an ordinary update](docker.md#before-an-ordinary-update) says for `true`, and change the key only on a copy, as below (not run).
  - **Compose.** With Compose, stop it as [Before an ordinary update](docker.md#before-an-ordinary-update) says. If its database is a service of the same file, write only Metabase's service name after `docker compose stop`: the backup needs the database running (this guide's reasoning, not run). Copy `/metabase.db` out after the stop if it lies only in the container, because Compose replaces the container when the key in its file changes (not run with Compose).
  - **By hand without `--rm`, or no container.** Stop the container as [Before an ordinary update](docker.md#before-an-ordinary-update) says for `false`, and copy its data after the stop. The new key needs a new container, because the old one keeps its `-e` values (this guide's reasoning). If Metabase runs in no container, stop its process or service.
- **After a stop, back up the application database,** and keep the old key with that backup. After a kill, the backup is the copy from the pause, or the dump of a separate database.
- Give the key command the same database settings as Metabase, and the same volume or a copy of `/metabase.db` mounted there. Without them, by this guide's reasoning, it works on a new, empty database and not on yours. If you change the key on a copy, give it the settings of that copy: with the old ones it would change the live database (this guide's reasoning).
- When the new container has answered with the new key, move the proxy, the tunnel and the service to it, as [the section above](#before-you-stop-or-replace-a-container) says (not run).
- Never pass an empty new key: both of Metabase's encryption pages give that as the way to turn the encryption off.
- With the official image, the start script hands the command to a second shell, so take a new key with no character that is special to a shell, such as one from `openssl rand -base64 32` (read, not run).
- After you add a first key, run `enable-encryption` yourself: do not rely on a start to encrypt what is there.
- `Encryption enabled OK` and `Encryption key rotation OK` are no proof. A start with the new key and a sign-in are.
- A restore of the backup also brings back accounts that you removed since, and old passwords.

**Before you add or change a key on an instance that was killed,** as the closing order kills it, first close every proxy or tunnel route to it that others can use, as [the closing order](docker.md#the-closing-order) says. Then go on so: start Metabase once on a copy of its data, in a new container without `--rm` on `127.0.0.1`, with the old key. For a first key, start the copy without a key, and run `enable-encryption` in place of the rotation below (this guide's reasoning). If the application database is separate, the copy is a restored dump in a second database, never the live one, as [After a pause](docker.md#after-a-pause) says (not run). Name that second database in every container and key command from here on. If the data lies in a volume that you named or in a folder of the host, mount a copy of it, never the original. Keep one more copy that nothing starts on. Sign in, run a query against each data source, and end it with `docker stop` (not run in this form). If the start or the sign-in fails, stop that container and begin again with a new copy. Then run the vendor's rotation on that same copy, not on the data that was killed. Then make your own Metabase container on that copy, with the new key. Keep the old key and a copy of the database until a sign-in with the new one has worked. In a run of 31 December 2026 (UTC) with v0.66.1 on the file database, under a systemd service with `--rm`, the container was paused, its database copied, the container killed and the service turned off. A sign-in and a query worked on that copy with the old key, the rotation on it reported success, and a new container on it with the new key answered both. In two more runs that day a container started by hand with `--rm` went through an earlier form of these steps: pause, saving block, copy, look in a second container, `docker kill`. On the copy, the start with the old key, the rotation and a new container with the new key then worked, with a sign-in and a query. In runs of 30 December 2026 with v0.66.1 on the file database, after a kill the new key did not start Metabase in 6 of 14 changes that reported success. After a `docker stop` first, it started in 22 of 22 changes that reported success; at least two more did not report it.

**If somebody else can know the key, for example because it was published, first change the passwords of the stored data sources.** An encryption key cannot be revoked. By this guide's inference from Metabase's two encryption pages, whoever has the key and a copy of the application database can read the connection details in it. So change the password that Metabase uses at each of those databases, after [the closing order](docker.md#the-closing-order) for a container that others can reach, and before you start any Metabase again. If nobody else can reach it, first stop or end it as the points above say for its kind of start. On a copy with the old key, a query then fails for each source whose password you changed. There the sign-in has to be enough, until you have saved the new passwords (this guide's reasoning, not run). The v0.66 page names encrypted user settings too, so change any other secret that you saved in Metabase in the same way. Neither page says what to do about a known key, and this was not run. Change the known key with the steps above before you save the new passwords in Metabase, because whoever has the old key and a copy of the database could read them (this guide's inference, not run). If somebody else could reach Metabase, also end all sessions and look for users that you did not make (not run).

Both pages also say that Metabase will not start while the key is set but the application database is
not encrypted with it, and that it "never encrypts existing data on its own". The current
environment-variable reference names an exception. By default, Metabase encrypts at startup any values
that an older version stored unencrypted, and logs a warning for each column that it had to encrypt.
With `MB_DISABLE_LEGACY_STARTUP_ENCRYPTION=true` it refuses to start instead. That reference was marked
version 65 when read in December 2026, so the two texts differ within version 65 too, and its v0.66
page was not read. In this guide's run of 29 December 2026 with v0.66.1 and v0.65.10, on an instance set up
without a key, a start with a key added ended with an error that says to run `enable-encryption`, and the
stored details stayed unencrypted. The case that the exception names, values left by an older version,
was not run.

Public links and public embeds are enabled by default and let admins share a question, dashboard,
or document with anyone holding the URL; visitors get view-only results with no login. Metabase's
own docs warn that the public link URL is recoverable from a public embed, so an embed is not a
stronger boundary than a plain public link. Row and column security (per-user sandboxing of the
underlying data) is a Pro/Enterprise feature, not available on the open-source edition, so on the
free tier a public link or a shared question exposes whatever rows and columns the question already
queries. Disable public sharing in Admin Settings unless you specifically need it, and treat every
public link as a permanent, unauthenticated data release.

## Apache Superset

Superset's `SECRET_KEY` protects the session cookie, which its security page says "is encrypted with
the application SECRET_KEY", and the page calls it "very important to keep the `SECRET_KEY` secret and
set to a secure unique complex random value". It also protects what Superset stores: database connection
passwords, SSH tunnel credentials and OAuth2 tokens "are encrypted with a key derived from SECRET_KEY",
its page on securing Superset says. **On an instance that already holds data, never just replace the
key:** Superset could no longer read those stored secrets. Its [configuration page](https://superset.apache.org/admin-docs/configuration/configuring-superset)
describes how to change the key; this guide does not cover the change. See how its containers run before you stop them, and stop or end them as [the section above](#before-you-stop-or-replace-a-container) says for that kind of start (not run). With Compose, write only the names of Superset's own services after `docker compose stop`: the database has to run for its backup and for the change (this guide's reasoning, not run). Before the change, back up the database, keep the old key until every database connection answers with the new one, and keep `SECRET_KEY` set. If others may know the key, change it that way before you open the route, because it also signs session cookies (not run). Change the stored database passwords, SSH tunnel credentials and tokens at their services too: by this guide's inference, whoever had the key and a copy of the database can read them. Change the key first, then save the new ones in Superset: until then those connections fail (this guide's reasoning, not run). Set a key of your own before the first start of a new
instance, and change the admin password created at first run before the
instance is reachable by anyone else. Do not treat `AUTH_ROLE_PUBLIC` being absent from your config as proof that anonymous access is off;
confirm it from the effective Public-role permissions instead. What keeps anonymous visitors out of
your data is that the Public role grants no data access by default (Superset:
"Data access is still required by default"), so inspect that role and remove any anonymous dashboard
or dataset grants. Two switches open another way. With `ENABLE_VIEWERS`, the page says, anonymous users
can see a published dashboard that has the Public role as a viewer. With `VIEWER_PROMISCUOUS_MODE` as
well, viewer access "can bypass dataset permission checks for dashboard rendering". Where either is on,
look at the viewers of every dashboard too. `PUBLIC_ROLE_LIKE` copies another role's permissions to Public at `superset init`
(choosing a broad role such as `Gamma` grants access rather than restricting it), and it does not
scope access to particular datasets or dashboards, which stay separately controlled. Superset's own `docker-compose.yml` states
plainly that the stack is not supported for production and that a real deployment needs its own
environment file with unique passwords and `SECRET_KEY`; do not run the example or dev compose file
against a production database.

That pinned `docker-compose.yml` also publishes four ports with no host address: the Superset web
server as `${SUPERSET_PORT:-8088}:8088` and, under the comment `# When in cypress-mode ->`,
`${CYPRESS_PORT:-8081}:8081`, both on the `superset` service; `"${NGINX_PORT:-80}:80"` on the
`nginx` service; and `${WEBSOCKET_PORT:-8080}:8080` on the `superset-websocket` service. Docker
documents that a port published without a host address is reachable from outside the host, not
only from it. Wherever you run this file, publish all four to host loopback, as the same file
already does for Redis, PostgreSQL and its webpack dev server, for example
`127.0.0.1:${SUPERSET_PORT:-8088}:8088`, `127.0.0.1:${CYPRESS_PORT:-8081}:8081`,
`"127.0.0.1:${NGINX_PORT:-80}:80"` and `127.0.0.1:${WEBSOCKET_PORT:-8080}:8080`, or delete a
publication you do not use. Then reach the stack through a tunnel or a local proxy. This covers the
publications in that pinned file only: an override file or any other Compose file you add can
publish more, so check the merged configuration as the Verify section describes. Docker also warns
of a fixed flaw that let hosts on the same L2 segment reach ports published to localhost, so update
Docker Engine to the latest release, which was 29.10.2 when checked in December 2026.

**Before that update, read [Before an ordinary update](docker.md#before-an-ordinary-update) for each tool of this guide that already runs in a container.** By this guide's reading an update can stop containers, and one that was started with `--rm` is deleted when it stops. An Engine update was not run. If a service or unit starts one, take the steps there first, whatever the look at `--rm` answers. Do not update while a closing order is unfinished. Before the update, write down what runs, and after it start again only what is on that list, as [Before an ordinary update](docker.md#before-an-ordinary-update) says.

## Redash

Setup creates the admin account on first run: "it will ask you to create your admin account. Once
this is done, you can start using Redash." Redash's own setup guidance calls out both HTTPS and its signing secrets as things you must set:
"If this is a production setup, you should enforce HTTPS and make sure you set the cookie secret."
`REDASH_COOKIE_SECRET` signs cookies, and `REDASH_SECRET_KEY` encrypts the stored data-source and
alert-destination settings. While `REDASH_SECRET_KEY` is not set, Redash uses the cookie secret for that
too.

**On an instance that already holds data, do not add or change either secret first.** Otherwise, the [secrets page](https://redash.io/help/open-source/admin-guide/secrets/) says, "your existing data sources will be inaccessible to Redash". The secrets can stand only in a container. How to change one on such an instance is on that page; this guide does not cover it. If others may know a secret, change it as that page says before you open the route. Where only `REDASH_COOKIE_SECRET` is set, re-encrypt to a new `REDASH_SECRET_KEY` first, or the data sources are lost to Redash (not run). By this guide's inference, change the passwords and tokens of the data sources and alert destinations at their services too. Re-encrypt to the new secret first, then save the new ones in Redash: until then those sources and destinations fail (this guide's reasoning, not run).

Warnings for that change, whichever way you make it:

- Before the change, back up the database, keep the old key until every data source answers with the new one, and keep `REDASH_SECRET_KEY` set.
- This guide's advice is that the Redash server, its workers and its scheduler do not run during the change: in a run of 29 December 2026 with v26.9.0, a data source added through a server left running could not be read afterwards. See how they run before you stop them. If somebody can reach Redash or its database who should not, take [the closing order](docker.md#the-closing-order) first, whatever started them. It kills the three, so go on after it as the first point below says. If nobody can, first turn off each cron job or update tool that can start it, as [the closing order](docker.md#the-closing-order) says (not run). Then go by the one point that fits.
  - **A systemd service or unit.** If a systemd service starts them, take [the closing order](docker.md#the-closing-order) for these containers, which kills them. If the service runs the database too, dump it and try the restore before the line that ends the containers, as **Read the stop command** and **Before the kill** in that order say: the stop command can delete the database container (not run with Redash).
    - **Where the service ran the database, or its port was open to others,** load the dump into a new database container with a new, empty volume and no published port. Do not start the old one again, because its old port comes back with it. Look for roles that you did not make and set a new password, as **Before you start the app again** in that order says. If the service ran Redis too, make that anew as well, with no published port (this guide's reasoning).
    - **In any other case,** back up the database with its own tool while it runs (this case not run).
  - **Compose alone.** With Compose alone, stop them as [Before an ordinary update](docker.md#before-an-ordinary-update) says. Write only the service names of the server, the workers and the scheduler after `docker compose stop`: the database has to run for its backup and for the change (this guide's reasoning, not run).
  - **By hand.** With neither, stop them as [Before an ordinary update](docker.md#before-an-ordinary-update) says, which pauses a `--rm` container instead (not run). Then back up the database with its own tool.
  - **Then, for every kind,** first close each proxy or tunnel route to Redash that others can use, as [the closing order](docker.md#the-closing-order) says. Change the key in the database, the new one or the one that ran on, and make new containers on it with the new key. This key change was run with a new database only after a service, and with one that ran on only for containers started by hand, on 29 December 2026. Do not start the old ones again.
  - **What was run:** on 31 December 2026 (UTC) with v26.9.0, one service ran `docker compose up` for the three containers, Redis and the database, whose port was published. The three were paused, and the database was taken off its network. The settings were saved, the database was dumped, and a restore of the dump was tried. The end line then killed the three and turned the service off, and the database stopped too. Its port stayed closed, also after two minutes and after a restart of Docker.
  - **After that end,** in the same run, the dump went into a new database with no published port, and its password and the key were changed there. The data source answered with the new key. In an earlier run of the same steps that day it did not answer, because the host name of the source could not be found. Not run: a service whose stop command is `docker compose down`, a user service, a timer and a proxy.
- When the new containers have answered with the new key, move the proxy, the tunnel and the service to them, as [the section above](#before-you-stop-or-replace-a-container) says (not run).
- The old secret is the value of `REDASH_SECRET_KEY`, or that of `REDASH_COOKIE_SECRET` where only that one was set when the data sources were added.
- In a run of 29 December 2026 with v26.9.0, `database reencrypt` logged `Invalid Decryption Key` for a source that it could not decrypt, and still ended with status 0. So read its output, and test every data source and alert destination.
- If you already added or changed a secret on an instance with data and its sources fail, discard no earlier value: older sources are still encrypted with the earlier one.

**Never delete `REDASH_COOKIE_SECRET`.** Redash v26.9.0 [stops at the start](https://github.com/getredash/redash/blob/v26.9.0/redash/settings/__init__.py#L58-L67) when it is not set. Once `REDASH_SECRET_KEY` is set and in use, the page says that you can change the cookie secret at any time; that signs everyone out.

For a new manual deployment, set a strong, instance-specific value for each of the two before the first
start, keep them out of version control, and never reuse them across instances. Front it the same as the other tools here rather than
relying on anything Redash provides natively.

Redash's `server` command, which the official image runs by default, binds gunicorn to
`REDASH_GUNICORN_BIND`, or to `[::]:5000`, the IPv6 wildcard (which may also accept IPv4 on a dual-stack host), when that variable is unset or empty
(as of v26.9.0). Behind a local proxy set `REDASH_GUNICORN_BIND=127.0.0.1:5000`; in Docker, publish
only to host loopback.

## Verify

REASONED: the Metabase, Superset, Redash and Docker port-publishing sources below support this host-side inventory, which is prose rather than part of the block below, because it runs on each tool's host and the block runs from outside your network. On that host, run `ss -tlnp` and read every application AND proxy listener; Metabase/Superset/Redash default to 3000/8088/5000 (ports vary by install). `ss` shows host listeners, not Docker's NAT: for a container also inspect the published address/port and the forwarding rules, and probe each direct origin and backend port from another host (IPv4, IPv6, LAN/VPC); absence from `ss` is not proof of isolation. No external probe host is available, and no listing is recorded.

REASONED: Superset loopback publication, per the pinned Superset `docker-compose.yml` and Docker port publishing sources below; the commands are general tooling, and no Superset deployment is available here, so no run is recorded. The unmodified file has four all-address publications: `superset` on 8088 and 8081, `nginx` on 80 and `superset-websocket` on 8080. In the Compose project's directory on the Docker host, run `docker compose config` and read the `ports` entries of every service, not only `superset`. It prints the whole merged file, with [its variables resolved](https://docs.docker.com/reference/cli/docker/compose/config/). By this guide's reasoning that can include passwords and keys, so do not pass the output on, and let an AI assistant see only the `ports` entries. The fixed state is every published entry showing `host_ip: 127.0.0.1`; an entry with no `host_ip`, or with `0.0.0.0` or `::`, is the exposed state. A command error, or output that does not list the `superset`, `nginx` and `superset-websocket` services, is inconclusive. Then `docker ps --format '{{.Names}} {{.Ports}}'` shows what the running containers publish: every host address on the stack's containers must be `127.0.0.1`, and any `0.0.0.0`, `[::]` or `::` address is the exposed state. A stack container missing from that list is inconclusive, because a stopped container publishes nothing until it starts again. Last, from another host on the same network, connect to each published port (80, 8080, 8081 and 8088, or the values you set) on the Docker host's LAN address: any answer, HTTP or not, is a finding. A refused or timed-out connection supports the fixed state only alongside both readings above, and only if the same client can reach some other service on that host, since a firewall between the two hosts gives the same result; on an engine that predates the fix named in the Superset step it does not rule out same-segment reach.

REASONED: Metabase connection-detail encryption, per Metabase's v0.65 and v0.66 encryption pages and its environment-variable reference below. On the Metabase host, as root or the Metabase account, count without printing the value whether the Metabase Java process holds a non-empty key, substituting its process ID: `tr '\0' '\n' < /proc/REPLACE_WITH_METABASE_PID/environ | grep -c '^MB_ENCRYPTION_SECRET_KEY=.'`. `0` is the exposed state, in which stored connection details are not encrypted, and `1` is the fixed one, since both encryption pages say Metabase will not start with the key set while the application database is not encrypted with it. The environment-variable reference names an exception: by default a start encrypts the values that an older version stored unencrypted, and logs a warning for each column. By that text `1` still means the fixed state, because those values are encrypted once the start has succeeded. Read `1` as fixed only if the same process ID is still running and Metabase serves its login page: a process that is about to refuse the start also shows `1`. That same process has to serve the page, on its own port, so do not look through the proxy, where another instance may answer. For a jar, `sudo ss -tlnp 'sport = :3000'` on the host must show this process ID after `pid=`, with your own port in place of 3000; then open `http://127.0.0.1:3000/` on that host, or through an SSH tunnel to it. For a container, the host's `ss` does not name that process: `docker top REPLACE_WITH_CONTAINER_NAME` must list the process ID, and `docker port REPLACE_WITH_CONTAINER_NAME` must name the port that you open. A key supplied through `.lein-env` or a JVM option does not show here, so check those layers before reading `0` as a finding; a `No such file` or permission error is inconclusive, not a pass. No run of this check is recorded.

REASONED: authorized-data positive control and anonymous comparison, per the guide's cited Metabase data permissions and Superset security. No external probe host is available; the runs recorded after the block were made on the server itself. bash -n and ShellCheck 0.11.0 exited 0 without diagnostics; original, missing-assignment, short, empty and embedded-placeholder cases printed refusal messages without reaching curl, while substituted URLs reached two curl stubs. The bash -n, ShellCheck and stub runs recorded here covered the listener and data-route probe block in an earlier form, whose guard refusals left the subshell with status 0; none covered the later form, whose guard refusals left the subshell with status 2, or the forms after it, whose checks are recorded after the block. No outcome is observed from outside: exposed access returns dashboard data anonymously; fixed access denies or challenges it while the authorized request still returns actual data. First, with valid authorization, confirm your chosen protected route returns actual dashboard DATA (a
real data or API route, not the SPA HTML shell or a health endpoint): that is the positive control.
Then, from OUTSIDE your network with no cookies, tokens, or Access credentials, run the whole block
(substitute inside the quotes):

REASONED: following block; Metabase, Superset and Redash sources below support the anonymous front-page and data-route checks. No external test network is available here; the run recorded after the block was made on the server itself. Expected exposed, denied and inconclusive outcomes surround the block. The block records each outcome and exits once: 2 if its guard refuses or curl is not installed, 3 if a request fails or the protected route answers 404 or a server error, and otherwise 0. A 401 or 403 is the pass; any other answer is printed for you to judge, because only its body shows dashboard data or a login page, so the block reports no finding itself and its last line says so.

```bash
(                                       # a subshell, so your own script arguments are untouched and one exit status covers the whole block
  set +e                                # errexit off, so a request that fails is recorded below instead of ending the block
  set -- PASTE_WHOLE_BLOCK \
    'https://REPLACE_WITH_BI_HOST/' \
    'https://REPLACE_WITH_BI_HOST/REPLACE_WITH_KNOWN_PROTECTED_ROUTE'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 2 ] || { echo "the set -- line needs exactly 2 values; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the URL holds a non-ASCII character: give its host's ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$(LC_ALL=C; case "$2" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the URL holds a non-ASCII character: give its host's ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  if [ -z "$1" ] || [ -z "$2" ]; then echo "substitute both URLs on the set -- line above; not probing"; exit 2; fi
  case "$1$2" in
    *REPLACE_WITH_*|*example.com*) echo "substitute your own URLs on the set -- line above; not probing"; exit 2 ;;
  esac
  command -v curl >/dev/null || { echo "curl is not installed here; not probing"; exit 2; }
  set -- "$1" "$2" 0                    # the 3rd value is the block's status so far: 3 (inconclusive) outranks 0; the block classifies no finding (see its last line)
  set -- "$1" "$2" "$3" "$(if curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 -i -w '\n%{http_code}' "$1"; then printf '\n0'; else printf '\n%s' "$?"; fi)"   # the tool's front page
  set -- "$1" "$2" "$3" "${4##*$'\n'}" "${4%$'\n'*}"        # curl's exit status, then the response with the HTTP code on its last line
  set -- "$1" "$2" "$3" "$4" "${5%$'\n'*}" "${5##*$'\n'}"   # curl's exit status, the response, then the HTTP code
  printf '%s\n' "$5"
  case "$4:$6" in
    0:401|0:403) ;;
    0:*) echo "unclassified: HTTP $6 from the front page is not a 401 or 403 denial, so read its body against the paragraph after this block" ;;
    *:000) echo "curl exit $4: the front-page request failed; inconclusive"; set -- "$1" "$2" 3 ;;
    *) echo "curl exit $4: HTTP $6 did arrive before the front-page transfer broke, so read it; inconclusive"; set -- "$1" "$2" 3 ;;
  esac
  set -- "$1" "$2" "$3" "$(if curl -q -g -sS --noproxy '*' --connect-timeout 5 --max-time 20 -i -w '\n%{http_code}' "$2"; then printf '\n0'; else printf '\n%s' "$?"; fi)"   # a known protected route
  set -- "$1" "$2" "$3" "${4##*$'\n'}" "${4%$'\n'*}"        # curl's exit status, then the response with the HTTP code on its last line
  set -- "$1" "$2" "$3" "$4" "${5%$'\n'*}" "${5##*$'\n'}"   # curl's exit status, the response, then the HTTP code
  printf '%s\n' "$5"
  case "$4:$6" in
    0:401|0:403) ;;
    0:404|0:5??) echo "HTTP $6 from the protected route is a 404 or a server error; inconclusive"; set -- "$1" "$2" 3 ;;
    0:*) echo "unclassified: HTTP $6 from the protected route is not a 401 or 403 denial, so read its body against the paragraph after this block" ;;
    *:000) echo "curl exit $4: the protected-route request failed; inconclusive"; set -- "$1" "$2" 3 ;;
    *) echo "curl exit $4: HTTP $6 did arrive before the protected-route transfer broke, so read it; inconclusive"; set -- "$1" "$2" 3 ;;
  esac
  echo "block exit $3; a front-page answer other than 401 or 403, and a protected-route answer other than 401, 403, 404 or a server error, are not classified, so judge them yourself: the protected route returning dashboard data with no authorization is a fail, a 200 login page or SPA shell proves nothing, and only a verified redirect into your login layer passes"
  exit "$3"
)
```

REASONED: preceding block; paired data-route authorization, with the listener and Docker-publication inventory and origin isolation in the section's first paragraph, per the guide's cited Docker port publishing, Metabase data permissions and Superset security. No external probe host is available. bash -n and ShellCheck 0.11.0 exited 0 without diagnostics; five rejected guard cases reached no curl stub and substituted URLs reached two. The bash -n, ShellCheck and stub runs recorded here covered the listener and data-route probe block in an earlier form, whose guard refusals left the subshell with status 0; none was re-run on the later form, whose guard refusals left the subshell with status 2. The current form leaves the listener inventory to the section's first paragraph and gives the whole block one exit status. Before its `curl` guard, it was checked on 2026-10-31 with bash -n and with curl stubs and no network, covering each status, a failed or inconclusive first request followed by a passing second one, and an inherited `readonly`, `declare -i` or `set -e`. The stub runs covered the refusals of a missing marker, too few or too many values, an empty first or second URL, a placeholder left in either URL and an example.com URL, each with no curl call. ShellCheck 0.11.0 passed on that form in the project's gate suite. The current form adds a `command -v curl` guard before the first request, which refuses with status 2 and no request when curl is not installed; none of these checks was re-run on it. It also has the two messages for a status that arrived before a transfer broke. On 31 December 2026 (UTC) that guard ran on a path without `curl` and ended with 2, and both messages ran against a stand-in for `curl` and ended with 3. No outcome is observed from outside: exposed origins answer or anonymous requests disclose dashboard data; fixed origins are isolated and protected data requires authorization, with an authorized data response as the control. Accept an access denial from WHATEVER protects the route (the tool's or the reverse proxy's 401/403,
a Cloudflare Access challenge, or a verified redirect into that login layer), not only the tool's own
denial. Read the body, not just the status: a 200 login page or SPA shell proves nothing, and an
arbitrary redirect is inconclusive; the protected route returning dashboard data with no
authorization is a fail, and a 404, server error, or DNS/TLS/proxy error is inconclusive. When the
block says that a status arrived before a transfer broke, read it; that request stays inconclusive. For an
SSH-forward or tailnet-only deployment the public URL is unreachable by design, so confirm network
isolation separately and test the tool's own authorization over the permitted private path.

REASONED: runs from the server itself, not from outside. On 29 December 2026 this block ran with Redash 26.9.0 on a GitHub `ubuntu-24.04` runner, against the
server on `127.0.0.1`, not from outside. Signed out, a request for `/api/data_sources` got `404`, so the
block ends with 3 there, which is no proof either way. Use the signed-in control, and check signed out
that the front page sends you to the login (`302`). With Metabase v0.66.1 and v0.65.10 on such a runner,
signed out, the front page answered `200`, and the server refused `/api/database`. The block ended with 0
and printed no line about that route, which it does only for `401` or `403`; the record does not show which
of the two it was. Signed in, that route returned the data source.

REASONED: default-credential rejection and effective database privileges, per the guide's cited Superset security, Superset docker-compose.yml and Metabase database users, roles, and privileges. No BI account, database role or disposable database is available; this prose supplies no local command or configuration to execute. Live outcomes remain unobserved: exposed credentials permit login or the data-source role writes beyond its needs; fixed credentials reject defaults and the actual role permits intended reads but denies the disposable write, with any required write-back separately scoped. Also confirm no default `admin/admin` or example credentials still work, and that the database
principal each data source uses is genuinely least-privilege. The least-privilege check is to identify the actual DB role, inspect
its EFFECTIVE grants and inherited roles at the database (a role named `readonly` can still hold
write, ownership, or admin privileges), confirm reads work while writes are denied (test with a
disposable object), and keep any needed write-back access separately scoped. Checking only the
connection string or the tool's own login is not enough.

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- Metabase documentation home: https://www.metabase.com/docs/latest/
- Metabase setting up Metabase (first account is admin): https://www.metabase.com/docs/latest/configuring-metabase/setting-up-metabase
- Metabase public links and embeds: https://www.metabase.com/docs/latest/embedding/public-links
- Metabase data permissions (row and column security is Pro/Enterprise): https://www.metabase.com/docs/latest/permissions/data
- Metabase Jetty host and port (`:mb-jetty-port` default "3000", no host default, blank values treated as unset, nil values dropped from the Jetty options), ring-jetty-adapter 1.15.6 passing the host to `setHost`, and Jetty 12.1.13 binding the wildcard address for a null host (pinned tags v0.66.1, ring 1.15.6, jetty-12.1.13, environ 1.2.0; Metabase and ring sources checked December 2026). The same Sources item also covers environ 1.2.0 merging `.lein-env`, `.boot-env`, the environment and JVM properties in that order, keeping empty values, so the last layer to set a key wins, and the image entrypoint's `MB_JETTY_HOST=0.0.0.0` default (pinned tags v0.66.1, ring 1.15.6, jetty-12.1.13, environ 1.2.0). The item's sources (1 of 4): https://github.com/metabase/metabase/blob/v0.66.1/src/metabase/config/core.clj#L54, https://github.com/metabase/metabase/blob/v0.66.1/src/metabase/config/core.clj#L76-L88, https://github.com/metabase/metabase/blob/v0.66.1/src/metabase/server/instance.clj#L37-L42, https://github.com/metabase/metabase/blob/v0.66.1/deps.edn#L83. The item's sources (2 of 4): https://github.com/weavejester/environ/blob/1.2.0/environ/src/environ/core.cljc#L32-L43, https://github.com/weavejester/environ/blob/1.2.0/environ/src/environ/core.cljc#L64-L79, https://github.com/metabase/metabase/blob/v0.66.1/deps.edn#L181, https://github.com/metabase/metabase/blob/v0.66.1/deps.edn#L213. The item's sources (3 of 4): https://github.com/ring-clojure/ring/blob/1.15.6/ring-jetty-adapter/src/ring/adapter/jetty.clj#L202-L207, https://github.com/jetty/jetty.project/blob/jetty-12.1.13/jetty-core/jetty-server/src/main/java/org/eclipse/jetty/server/ServerConnector.java#L338-L344. The item's sources (4 of 4): https://github.com/metabase/metabase/blob/v0.66.1/bin/docker/run_metabase.sh#L2-L5 and https://github.com/metabase/metabase/blob/v0.66.1/Dockerfile#L72-L75
- Metabase v0.65.10 (pinned tag v0.65.10): the same `:mb-jetty-port` default "3000", `config-str` lines and image `EXPOSE 3000` and entrypoint lines as v0.66.1, with `jetty-config` at L36-L41 and `deps.edn` pins of environ 1.2.0 at L82, jetty-server 12.1.13 at L181 and ring-jetty-adapter 1.15.6 at L213. Its `bin/docker/run_metabase.sh` is byte-identical to the v0.66.1 file cited in the item above, so that citation covers both releases. The item's sources (1 of 2): https://github.com/metabase/metabase/blob/v0.65.10/src/metabase/config/core.clj#L54, https://github.com/metabase/metabase/blob/v0.65.10/src/metabase/config/core.clj#L76-L88, https://github.com/metabase/metabase/blob/v0.65.10/src/metabase/server/instance.clj#L36-L41, https://github.com/metabase/metabase/blob/v0.65.10/deps.edn#L82. The item's sources (2 of 2): https://github.com/metabase/metabase/blob/v0.65.10/deps.edn#L181, https://github.com/metabase/metabase/blob/v0.65.10/deps.edn#L213 and https://github.com/metabase/metabase/blob/v0.65.10/Dockerfile#L72-L75
- Metabase start script of the official image, with the path of the file database (line 93) (pinned tag v0.66.1; checked December 2026): https://github.com/metabase/metabase/blob/v0.66.1/bin/docker/run_metabase.sh#L61-L69, https://github.com/metabase/metabase/blob/v0.66.1/bin/docker/run_metabase.sh#L93 and https://github.com/metabase/metabase/blob/v0.66.1/bin/docker/run_metabase.sh#L164-L177
- Superset security (its text on `ENABLE_VIEWERS` and `VIEWER_PROMISCUOUS_MODE` checked December 2026): https://superset.apache.org/admin-docs/security/
- Superset securing guide (stored connection passwords, SSH tunnel credentials and OAuth2 tokens are encrypted with a key derived from `SECRET_KEY`; a change of the cipher needs stopped servers and workers; checked December 2026): https://superset.apache.org/admin-docs/security/securing_superset
- Superset configuration (rotating `SECRET_KEY` with `PREVIOUS_SECRET_KEY` and `superset re-encrypt-secrets`; checked December 2026): https://superset.apache.org/admin-docs/configuration/configuring-superset
- Superset docker-compose.yml (production warning; publishes `${SUPERSET_PORT:-8088}:8088` and `${CYPRESS_PORT:-8081}:8081` on `superset`, `"${NGINX_PORT:-80}:80"` on `nginx` and `${WEBSOCKET_PORT:-8080}:8080` on `superset-websocket` with no host address; ports rechecked November 2026). The same Sources item also covers Redis, PostgreSQL and the webpack dev server publishing on `127.0.0.1` (ports rechecked November 2026). The item's sources (1 of 1): https://github.com/apache/superset/blob/3d01094d231712e3470eb625be3f9925aeaeadb5/docker-compose.yml
- Superset's data folder, its image, and the environment file of its Compose stack (checked December 2026): https://github.com/apache/superset/blob/3d01094d231712e3470eb625be3f9925aeaeadb5/superset/config.py, https://github.com/apache/superset/blob/3d01094d231712e3470eb625be3f9925aeaeadb5/Dockerfile and https://github.com/apache/superset/blob/3d01094d231712e3470eb625be3f9925aeaeadb5/docker/.env
- Redash setup script, with the places of its settings file and database (checked December 2026): https://github.com/getredash/setup/blob/5190b9ed99cd6b8d6663ef1f74ffcf8eea309636/setup.sh
- Redash help center: https://redash.io/help/
- Redash setting up a Redash instance: https://redash.io/help/open-source/setup/
- Redash `server` binding gunicorn to `${REDASH_GUNICORN_BIND:-[::]:5000}`, and the image's default `server` command (pinned tag v26.9.0): https://github.com/getredash/redash/blob/v26.9.0/bin/docker-entrypoint#L49-L50 and https://github.com/getredash/redash/blob/v26.9.0/Dockerfile#L133-L134
- Redash secret keys (cookie signing, data-source-credential encryption, do not reuse across instances or commit; the cookie secret as fallback and `database reencrypt`, checked December 2026): https://redash.io/help/open-source/admin-guide/secrets/
- [Redash v26.9.0 settings: the start fails without `REDASH_COOKIE_SECRET`, which is also the fallback of `REDASH_SECRET_KEY` (checked December 2026)](https://github.com/getredash/redash/blob/v26.9.0/redash/settings/__init__.py#L58-L67).
- Metabase database users, roles, and privileges (a dedicated least-privilege read-only account): https://www.metabase.com/docs/latest/databases/users-roles-privileges
- Metabase encrypting database connection details at rest (`MB_ENCRYPTION_SECRET_KEY`, a key of at least 16 characters, `enable-encryption` and `rotate-encryption-key`; v0.65 docs, checked November 2026): https://www.metabase.com/docs/v0.65/databases/encrypting-details-at-rest
- Metabase encrypting database connection details at rest, the same key, start-up and command statements on the v0.66 page (v0.66 docs, checked December 2026): https://www.metabase.com/docs/v0.66/databases/encrypting-details-at-rest
- Metabase environment variable `MB_ENCRYPTION_SECRET_KEY` (default null; current docs, checked November 2026): https://www.metabase.com/docs/latest/configuring-metabase/environment-variables#mb_encryption_secret_key
- Metabase environment variable `MB_DISABLE_LEGACY_STARTUP_ENCRYPTION` (default false: a start encrypts values that an older version stored unencrypted, with a warning for each column; `true` makes it refuse to start; current docs, marked version 65, checked December 2026): https://www.metabase.com/docs/latest/configuring-metabase/environment-variables#mb_disable_legacy_startup_encryption
- Docker port publishing (a published container port is served through NAT/forwarding rules, so the host may show no matching listener; a port published without a host address is reachable from outside the host, `127.0.0.1` limits it to the host, and before 28.0.0 same-segment hosts can reach localhost publications, rechecked November 2026): https://docs.docker.com/engine/network/port-publishing/
- Docker `run` options, `--rm` with its anonymous volumes, and named ones that stay (checked December 2026): https://docs.docker.com/reference/cli/docker/container/run/
- Docker Compose `config` command (merges the files and resolves their variables; checked December 2026): https://docs.docker.com/reference/cli/docker/compose/config/
- Docker Engine 29.10.2, the latest release when checked in December 2026 (release tag docker-v29.10.2): https://github.com/moby/moby/releases/tag/docker-v29.10.2


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- metabase: Metabase (v0.66.1)
- metabase-0-65: Metabase (v0.65.10)
- redash: Redash (v26.9.0)
- metabase-docs: Metabase docs (unknown)
- superset: Superset docs (unknown)
- superset-compose: Superset Compose (3d01094d231712e3470eb625be3f9925aeaeadb5)
- redash-docs: Redash docs (unknown)
- environ: environ (1.2.0)
- ring: Ring Jetty adapter (1.15.6)
- jetty: Jetty (12.1.13)
- docker: Docker publishing (unknown)
- metabase-encryption-docs: Metabase encryption docs (v0.65)
- metabase-encryption-docs-0-66: Metabase encryption docs (v0.66)

Claims (full source mapping in the JSON block below):

- private (REASONED; redash-docs, metabase-docs): Keep BI tools private with fronting MFA and least-privilege read-only DB accounts unless write-back is needed.
- metabase-setup (REASONED; metabase-docs): First account is admin; finish setup before anyone else can reach it.
- metabase-precedence (REASONED; metabase, metabase-0-65, environ): Settings merge .lein-env, .boot-env, environment and JVM properties in order; later empty values mask earlier settings.
- metabase-bind (REASONED; metabase, metabase-0-65, ring, jetty): Final nonblank MB_JETTY_HOST sets the jar host; otherwise Ring passes no host and Jetty binds wildcard. Guide advice: use loopback behind a local proxy.
- metabase-image (REASONED; metabase, metabase-0-65, docker): Image exports MB_JETTY_HOST=0.0.0.0 when unset/empty. Guide advice: publish 127.0.0.1:3000:3000 before first start.
- metabase-port (REASONED; metabase, metabase-0-65): Port defaults 3000 unless the final MB_JETTY_PORT is nonblank.
- metabase-sharing (REASONED; metabase-docs): Public links/embeds default enabled and expose view-only question/dashboard/document results without login; disable unneeded sharing.
- metabase-embed (REASONED; metabase-docs): Public embed URLs are recoverable; embeds do not strengthen the public-link boundary.
- metabase-sandbox (REASONED; metabase-docs): Row/column security is Pro/Enterprise; free-tier sharing exposes the rows/columns the question queries.
- superset-secret (REASONED; superset): SECRET_KEY encrypts the session cookie, and a key derived from it the stored database passwords, SSH tunnel credentials and OAuth2 tokens. Set a unique random one before the first start. With data, never just replace it; the vendor's page describes the change, which this guide does not cover.
- superset-admin (REASONED; superset, superset-compose): Replace the first-run admin password before exposure.
- superset-public (REASONED; superset): Absent AUTH_ROLE_PUBLIC does not prove denial; inspect effective Public-role grants, which provide no data access by default. With ENABLE_VIEWERS and VIEWER_PROMISCUOUS_MODE, viewer access can bypass dataset checks, so look at the viewers of each dashboard too.
- superset-copy (REASONED; superset): PUBLIC_ROLE_LIKE copies permissions at superset init; broad roles grant access without scoping datasets/dashboards.
- superset-compose (REASONED; superset-compose): Example Compose is unsupported for production; use unique passwords/SECRET_KEY, not the example against production data.
- redash-setup (REASONED; redash-docs): Create the first-run admin before others reach setup.
- redash-https (REASONED; redash-docs): Enforce HTTPS and the private-access pattern.
- redash-cookie (REASONED; redash-docs, redash): Use an instance-specific REDASH_COOKIE_SECRET; never commit, reuse or delete it: v26.9.0 does not start without it. While REDASH_SECRET_KEY is unset it also encrypts data-source settings, so changing it before database reencrypt makes them inaccessible; with REDASH_SECRET_KEY set it can change at any time. Guide advice: if others may know it, change it then, before Redash opens again.
- redash-encryption (REASONED; redash-docs): REDASH_SECRET_KEY encrypts data-source credentials. With data, do not add or change it first; the vendor's page describes the change, which this guide does not cover. Guide advice: strong unique value, outside version control.
- redash-bind (REASONED; redash): Default image server uses REDASH_GUNICORN_BIND or [::]:5000 when unset/empty; dual-stack may accept IPv4. Bind/publish privately.
- verify-credentials (REASONED; metabase-docs, superset-compose, redash-docs): Confirm no default admin/admin or example credentials work.
- verify-db (REASONED; metabase-docs): Inspect effective/inherited DB grants; confirm reads and denied writes on a disposable object; scope needed write-back separately.
- verify-listeners (REASONED; metabase, metabase-0-65, superset-compose, redash, docker): Guide advice: inventory application/proxy sockets and Docker NAT publications; probe direct origins over IPv4/IPv6/LAN/VPC. Absent ss entries do not prove isolation.
- verify-ports (REASONED; metabase, metabase-0-65, superset-compose, redash): Verify lists Metabase/Superset/Redash defaults 3000/8088/5000, qualified as install-dependent.
- verify-data (REASONED; metabase-docs, superset, redash-docs): Authorized data is the control; anonymous data fails. Denial/verified login challenge passes; SPA shells, 404/errors and arbitrary redirects are inconclusive.
- verify-private (REASONED; redash-docs, docker): For tunnel-only access, confirm public isolation separately and test authorization on the permitted private path.
- metabase-encryption (REASONED; metabase-encryption-docs, metabase-encryption-docs-0-66, metabase-docs): MB_ENCRYPTION_SECRET_KEY encrypts connection details; set 16+ random characters before adding databases; lose the key, reset them. With data, set a first key with enable-encryption and change one only with rotate-encryption-key; how is on the vendor's pages, which this guide does not repeat. Guide advice: if others can know the key, close or stop Metabase, then change data-source passwords.
- metabase-startup-encryption (REASONED; metabase-encryption-docs, metabase-encryption-docs-0-66, metabase-docs): Both encryption pages say a start with the key set over unencrypted data fails; run 29 December 2026, v0.66.1 and v0.65.10, it did. The environment reference names an exception for values an older version left unencrypted (not run); MB_DISABLE_LEGACY_STARTUP_ENCRYPTION=true refuses. On a database that had its key, do not run enable-encryption: both pages say to restore a backup.
- superset-publish (REASONED; superset-compose, docker): Example Compose publishes 8088 and 8081 (superset), 80 (nginx) and 8080 (superset-websocket) with no host address, which Docker makes reachable beyond the host. Guide advice: publish all four on 127.0.0.1, as the file does for Redis, PostgreSQL and webpack, or drop unused ones; before Docker 28.0.0 same-segment hosts can reach localhost publications.
- verify-superset-publish (REASONED; superset-compose, docker): Fixed only when docker compose config shows host_ip 127.0.0.1 on every published port of every service and docker ps shows only 127.0.0.1; any all-address entry is exposed. Errors, missing services or containers, or a prober that reaches nothing on the host are inconclusive; any answer from another LAN host is a finding. The config output can hold secrets.
- verify-metabase-key (REASONED; metabase-encryption-docs, metabase-encryption-docs-0-66, metabase-docs): Count a non-empty MB_ENCRYPTION_SECRET_KEY in the Metabase process environment without printing it: 0 exposed, 1 fixed once that same process serves the login page on its own port; per its v0.65 and v0.66 docs, Metabase will not start with the key set over an unencrypted application database, save older values that it encrypts at start.
- docker-rm (REASONED; docker): Docker deletes a stopped --rm container and its unnamed volumes; named ones stay. Guide advice: if exposed or under a service, pause, stop a timer, save, copy, look, find what starts it, end it, make anew. Open database: disconnect or INPUT rules, dump. Else save, stop, copy; --rm: pause, save, copy, look, kill. Run 30 December 2026: earlier form on LobeChat; pause, copy, kill on Metabase 0.66.1.

````json
{
  "schema": 1,
  "checked": "2026-12-19",
  "documentation_checked": "2026-09",
  "body_sha256": "ee8040a03a3e169d510fd358b2cdd7e9b35e031b26868aeffdb886b8bc19e644",
  "components": {
    "metabase": {
      "name": "Metabase",
      "basis": "v0.66.1",
      "sources": {
        "scea1b9fdff1a": "https://github.com/metabase/metabase/blob/v0.66.1/src/metabase/config/core.clj#L54",
        "sb0a65ec8a9b6": "https://github.com/metabase/metabase/blob/v0.66.1/src/metabase/config/core.clj#L76-L88",
        "s60702301214f": "https://github.com/metabase/metabase/blob/v0.66.1/src/metabase/server/instance.clj#L37-L42",
        "s0bfc24d90823": "https://github.com/metabase/metabase/blob/v0.66.1/deps.edn#L83",
        "s6973853b01d5": "https://github.com/metabase/metabase/blob/v0.66.1/deps.edn#L181",
        "sc4c474c731f0": "https://github.com/metabase/metabase/blob/v0.66.1/deps.edn#L213",
        "se6f65b55ec0f": "https://github.com/metabase/metabase/blob/v0.66.1/bin/docker/run_metabase.sh#L2-L5",
        "sef9a88926ada": "https://github.com/metabase/metabase/blob/v0.66.1/Dockerfile#L72-L75"
      }
    },
    "metabase-0-65": {
      "name": "Metabase",
      "basis": "v0.65.10",
      "sources": {
        "scb160a0a036c": "https://github.com/metabase/metabase/blob/v0.65.10/src/metabase/config/core.clj#L54",
        "sd0ff56530229": "https://github.com/metabase/metabase/blob/v0.65.10/src/metabase/config/core.clj#L76-L88",
        "sa931c7def001": "https://github.com/metabase/metabase/blob/v0.65.10/src/metabase/server/instance.clj#L36-L41",
        "s1fbc1c0472b7": "https://github.com/metabase/metabase/blob/v0.65.10/deps.edn#L82",
        "sbf487b96b3fc": "https://github.com/metabase/metabase/blob/v0.65.10/deps.edn#L181",
        "s2c93d4ce1b1d": "https://github.com/metabase/metabase/blob/v0.65.10/deps.edn#L213",
        "sc31d1e978024": "https://github.com/metabase/metabase/blob/v0.65.10/Dockerfile#L72-L75"
      }
    },
    "redash": {
      "name": "Redash",
      "basis": "v26.9.0",
      "sources": {
        "se93d7c47b037": "https://github.com/getredash/redash/blob/v26.9.0/bin/docker-entrypoint#L49-L50",
        "s9f1ef7237804": "https://github.com/getredash/redash/blob/v26.9.0/Dockerfile#L133-L134",
        "sac5d8f14ca6b": "https://github.com/getredash/redash/blob/v26.9.0/redash/settings/__init__.py#L58-L67"
      }
    },
    "metabase-docs": {
      "name": "Metabase docs",
      "basis": "unknown",
      "sources": {
        "s5e2251b3184d": "https://www.metabase.com/docs/latest/configuring-metabase/setting-up-metabase",
        "s521b3063e9f0": "https://www.metabase.com/docs/latest/embedding/public-links",
        "s02b7797b6ffe": "https://www.metabase.com/docs/latest/permissions/data",
        "s434abdb1aaef": "https://www.metabase.com/docs/latest/databases/users-roles-privileges",
        "s7e36b7ea71d0": "https://www.metabase.com/docs/latest/configuring-metabase/environment-variables#mb_encryption_secret_key",
        "saffff5ece288": "https://www.metabase.com/docs/latest/configuring-metabase/environment-variables#mb_disable_legacy_startup_encryption"
      }
    },
    "superset": {
      "name": "Superset docs",
      "basis": "unknown",
      "sources": {
        "se97be7353585": "https://superset.apache.org/admin-docs/security/",
        "scb262b8005f3": "https://superset.apache.org/admin-docs/security/securing_superset",
        "sd38a725eb753": "https://superset.apache.org/admin-docs/configuration/configuring-superset"
      }
    },
    "superset-compose": {
      "name": "Superset Compose",
      "basis": "3d01094d231712e3470eb625be3f9925aeaeadb5",
      "sources": {
        "s0ceca7af7f79": "https://github.com/apache/superset/blob/3d01094d231712e3470eb625be3f9925aeaeadb5/docker-compose.yml"
      }
    },
    "redash-docs": {
      "name": "Redash docs",
      "basis": "unknown",
      "sources": {
        "s4c72252b5447": "https://redash.io/help/open-source/setup/",
        "sbaf5b44079a0": "https://redash.io/help/open-source/admin-guide/secrets/"
      }
    },
    "environ": {
      "name": "environ",
      "basis": "1.2.0",
      "sources": {
        "s37ed6de2d80d": "https://github.com/weavejester/environ/blob/1.2.0/environ/src/environ/core.cljc#L32-L43",
        "s9754f7c47384": "https://github.com/weavejester/environ/blob/1.2.0/environ/src/environ/core.cljc#L64-L79"
      }
    },
    "ring": {
      "name": "Ring Jetty adapter",
      "basis": "1.15.6",
      "sources": {
        "sacae4c22b00a": "https://github.com/ring-clojure/ring/blob/1.15.6/ring-jetty-adapter/src/ring/adapter/jetty.clj#L202-L207"
      }
    },
    "jetty": {
      "name": "Jetty",
      "basis": "12.1.13",
      "sources": {
        "s8f9e4989175e": "https://github.com/jetty/jetty.project/blob/jetty-12.1.13/jetty-core/jetty-server/src/main/java/org/eclipse/jetty/server/ServerConnector.java#L338-L344"
      }
    },
    "docker": {
      "name": "Docker publishing",
      "basis": "unknown",
      "sources": {
        "s1e53417c513d": "https://docs.docker.com/engine/network/port-publishing/",
        "s3222ad3e9238": "https://docs.docker.com/reference/cli/docker/compose/config/",
        "s5d6294cf605e": "https://docs.docker.com/reference/cli/docker/container/run/"
      }
    },
    "metabase-encryption-docs": {
      "name": "Metabase encryption docs",
      "basis": "v0.65",
      "sources": {
        "s22893c11a18e": "https://www.metabase.com/docs/v0.65/databases/encrypting-details-at-rest"
      }
    },
    "metabase-encryption-docs-0-66": {
      "name": "Metabase encryption docs",
      "basis": "v0.66",
      "sources": {
        "sf48df91c6cbb": "https://www.metabase.com/docs/v0.66/databases/encrypting-details-at-rest"
      }
    }
  },
  "claims": {
    "private": {"text": "Keep BI tools private with fronting MFA and least-privilege read-only DB accounts unless write-back is needed.", "components": ["redash-docs", "metabase-docs"], "sources": ["redash-docs:s4c72252b5447", "metabase-docs:s434abdb1aaef"], "status": "REASONED"},
    "metabase-setup": {"text": "First account is admin; finish setup before anyone else can reach it.", "components": ["metabase-docs"], "sources": ["metabase-docs:s5e2251b3184d"], "status": "REASONED"},
    "metabase-precedence": {"text": "Settings merge .lein-env, .boot-env, environment and JVM properties in order; later empty values mask earlier settings.", "components": ["metabase", "metabase-0-65", "environ"], "sources": ["metabase:scea1b9fdff1a", "metabase:sb0a65ec8a9b6", "metabase-0-65:scb160a0a036c", "metabase-0-65:sd0ff56530229", "environ:s37ed6de2d80d", "environ:s9754f7c47384"], "status": "REASONED"},
    "metabase-bind": {"text": "Final nonblank MB_JETTY_HOST sets the jar host; otherwise Ring passes no host and Jetty binds wildcard. Guide advice: use loopback behind a local proxy.", "components": ["metabase", "metabase-0-65", "ring", "jetty"], "sources": ["metabase:s60702301214f", "metabase:s0bfc24d90823", "metabase:s6973853b01d5", "metabase:sc4c474c731f0", "metabase-0-65:sa931c7def001", "metabase-0-65:s1fbc1c0472b7", "metabase-0-65:sbf487b96b3fc", "metabase-0-65:s2c93d4ce1b1d", "ring:sacae4c22b00a", "jetty:s8f9e4989175e"], "status": "REASONED"},
    "metabase-image": {"text": "Image exports MB_JETTY_HOST=0.0.0.0 when unset/empty. Guide advice: publish 127.0.0.1:3000:3000 before first start.", "components": ["metabase", "metabase-0-65", "docker"], "sources": ["metabase:se6f65b55ec0f", "metabase:sef9a88926ada", "metabase-0-65:sc31d1e978024", "docker:s1e53417c513d"], "status": "REASONED"},
    "metabase-port": {"text": "Port defaults 3000 unless the final MB_JETTY_PORT is nonblank.", "components": ["metabase", "metabase-0-65"], "sources": ["metabase:scea1b9fdff1a", "metabase:sb0a65ec8a9b6", "metabase:s60702301214f", "metabase-0-65:scb160a0a036c", "metabase-0-65:sd0ff56530229", "metabase-0-65:sa931c7def001"], "status": "REASONED"},
    "metabase-sharing": {"text": "Public links/embeds default enabled and expose view-only question/dashboard/document results without login; disable unneeded sharing.", "components": ["metabase-docs"], "sources": ["metabase-docs:s521b3063e9f0"], "status": "REASONED"},
    "metabase-embed": {"text": "Public embed URLs are recoverable; embeds do not strengthen the public-link boundary.", "components": ["metabase-docs"], "sources": ["metabase-docs:s521b3063e9f0"], "status": "REASONED"},
    "metabase-sandbox": {"text": "Row/column security is Pro/Enterprise; free-tier sharing exposes the rows/columns the question queries.", "components": ["metabase-docs"], "sources": ["metabase-docs:s02b7797b6ffe"], "status": "REASONED"},
    "superset-secret": {"text": "SECRET_KEY encrypts the session cookie, and a key derived from it the stored database passwords, SSH tunnel credentials and OAuth2 tokens. Set a unique random one before the first start. With data, never just replace it; the vendor's page describes the change, which this guide does not cover.", "components": ["superset"], "sources": ["superset:se97be7353585", "superset:scb262b8005f3", "superset:sd38a725eb753"], "status": "REASONED"},
    "superset-admin": {"text": "Replace the first-run admin password before exposure.", "components": ["superset", "superset-compose"], "sources": ["superset:se97be7353585", "superset-compose:s0ceca7af7f79"], "status": "REASONED"},
    "superset-public": {"text": "Absent AUTH_ROLE_PUBLIC does not prove denial; inspect effective Public-role grants, which provide no data access by default. With ENABLE_VIEWERS and VIEWER_PROMISCUOUS_MODE, viewer access can bypass dataset checks, so look at the viewers of each dashboard too.", "components": ["superset"], "sources": ["superset:se97be7353585"], "status": "REASONED"},
    "superset-copy": {"text": "PUBLIC_ROLE_LIKE copies permissions at superset init; broad roles grant access without scoping datasets/dashboards.", "components": ["superset"], "sources": ["superset:se97be7353585"], "status": "REASONED"},
    "superset-compose": {"text": "Example Compose is unsupported for production; use unique passwords/SECRET_KEY, not the example against production data.", "components": ["superset-compose"], "sources": ["superset-compose:s0ceca7af7f79"], "status": "REASONED"},
    "redash-setup": {"text": "Create the first-run admin before others reach setup.", "components": ["redash-docs"], "sources": ["redash-docs:s4c72252b5447"], "status": "REASONED"},
    "redash-https": {"text": "Enforce HTTPS and the private-access pattern.", "components": ["redash-docs"], "sources": ["redash-docs:s4c72252b5447"], "status": "REASONED"},
    "redash-cookie": {"text": "Use an instance-specific REDASH_COOKIE_SECRET; never commit, reuse or delete it: v26.9.0 does not start without it. While REDASH_SECRET_KEY is unset it also encrypts data-source settings, so changing it before database reencrypt makes them inaccessible; with REDASH_SECRET_KEY set it can change at any time. Guide advice: if others may know it, change it then, before Redash opens again.", "components": ["redash-docs", "redash"], "sources": ["redash-docs:sbaf5b44079a0", "redash:sac5d8f14ca6b"], "status": "REASONED"},
    "redash-encryption": {"text": "REDASH_SECRET_KEY encrypts data-source credentials. With data, do not add or change it first; the vendor's page describes the change, which this guide does not cover. Guide advice: strong unique value, outside version control.", "components": ["redash-docs"], "sources": ["redash-docs:sbaf5b44079a0"], "status": "REASONED"},
    "redash-bind": {"text": "Default image server uses REDASH_GUNICORN_BIND or [::]:5000 when unset/empty; dual-stack may accept IPv4. Bind/publish privately.", "components": ["redash"], "sources": ["redash:se93d7c47b037", "redash:s9f1ef7237804"], "status": "REASONED"},
    "verify-credentials": {"text": "Confirm no default admin/admin or example credentials work.", "components": ["metabase-docs", "superset-compose", "redash-docs"], "sources": ["metabase-docs:s5e2251b3184d", "superset-compose:s0ceca7af7f79", "redash-docs:s4c72252b5447"], "status": "REASONED"},
    "verify-db": {"text": "Inspect effective/inherited DB grants; confirm reads and denied writes on a disposable object; scope needed write-back separately.", "components": ["metabase-docs"], "sources": ["metabase-docs:s434abdb1aaef"], "status": "REASONED"},
    "verify-listeners": {"text": "Guide advice: inventory application/proxy sockets and Docker NAT publications; probe direct origins over IPv4/IPv6/LAN/VPC. Absent ss entries do not prove isolation.", "components": ["metabase", "metabase-0-65", "superset-compose", "redash", "docker"], "sources": ["metabase:scea1b9fdff1a", "metabase-0-65:scb160a0a036c", "superset-compose:s0ceca7af7f79", "redash:se93d7c47b037", "docker:s1e53417c513d"], "status": "REASONED"},
    "verify-ports": {"text": "Verify lists Metabase/Superset/Redash defaults 3000/8088/5000, qualified as install-dependent.", "components": ["metabase", "metabase-0-65", "superset-compose", "redash"], "sources": ["metabase:scea1b9fdff1a", "metabase-0-65:scb160a0a036c", "superset-compose:s0ceca7af7f79", "redash:se93d7c47b037"], "status": "REASONED"},
    "verify-data": {"text": "Authorized data is the control; anonymous data fails. Denial/verified login challenge passes; SPA shells, 404/errors and arbitrary redirects are inconclusive.", "components": ["metabase-docs", "superset", "redash-docs"], "sources": ["metabase-docs:s521b3063e9f0", "superset:se97be7353585", "redash-docs:s4c72252b5447"], "status": "REASONED", "verify": [1]},
    "verify-private": {"text": "For tunnel-only access, confirm public isolation separately and test authorization on the permitted private path.", "components": ["redash-docs", "docker"], "sources": ["redash-docs:s4c72252b5447", "docker:s1e53417c513d"], "status": "REASONED", "verify": [1]},
    "metabase-encryption": {"text": "MB_ENCRYPTION_SECRET_KEY encrypts connection details; set 16+ random characters before adding databases; lose the key, reset them. With data, set a first key with enable-encryption and change one only with rotate-encryption-key; how is on the vendor's pages, which this guide does not repeat. Guide advice: if others can know the key, close or stop Metabase, then change data-source passwords.", "components": ["metabase-encryption-docs", "metabase-encryption-docs-0-66", "metabase-docs"], "sources": ["metabase-encryption-docs:s22893c11a18e", "metabase-encryption-docs-0-66:sf48df91c6cbb", "metabase-docs:s7e36b7ea71d0"], "status": "REASONED"},
    "metabase-startup-encryption": {"text": "Both encryption pages say a start with the key set over unencrypted data fails; run 29 December 2026, v0.66.1 and v0.65.10, it did. The environment reference names an exception for values an older version left unencrypted (not run); MB_DISABLE_LEGACY_STARTUP_ENCRYPTION=true refuses. On a database that had its key, do not run enable-encryption: both pages say to restore a backup.", "components": ["metabase-encryption-docs", "metabase-encryption-docs-0-66", "metabase-docs"], "sources": ["metabase-encryption-docs:s22893c11a18e", "metabase-encryption-docs-0-66:sf48df91c6cbb", "metabase-docs:saffff5ece288"], "status": "REASONED"},
    "superset-publish": {"text": "Example Compose publishes 8088 and 8081 (superset), 80 (nginx) and 8080 (superset-websocket) with no host address, which Docker makes reachable beyond the host. Guide advice: publish all four on 127.0.0.1, as the file does for Redis, PostgreSQL and webpack, or drop unused ones; before Docker 28.0.0 same-segment hosts can reach localhost publications.", "components": ["superset-compose", "docker"], "sources": ["superset-compose:s0ceca7af7f79", "docker:s1e53417c513d"], "status": "REASONED"},
    "verify-superset-publish": {"text": "Fixed only when docker compose config shows host_ip 127.0.0.1 on every published port of every service and docker ps shows only 127.0.0.1; any all-address entry is exposed. Errors, missing services or containers, or a prober that reaches nothing on the host are inconclusive; any answer from another LAN host is a finding. The config output can hold secrets.", "components": ["superset-compose", "docker"], "sources": ["superset-compose:s0ceca7af7f79", "docker:s1e53417c513d", "docker:s3222ad3e9238"], "status": "REASONED"},
    "verify-metabase-key": {"text": "Count a non-empty MB_ENCRYPTION_SECRET_KEY in the Metabase process environment without printing it: 0 exposed, 1 fixed once that same process serves the login page on its own port; per its v0.65 and v0.66 docs, Metabase will not start with the key set over an unencrypted application database, save older values that it encrypts at start.", "components": ["metabase-encryption-docs", "metabase-encryption-docs-0-66", "metabase-docs"], "sources": ["metabase-encryption-docs:s22893c11a18e", "metabase-encryption-docs-0-66:sf48df91c6cbb", "metabase-docs:s7e36b7ea71d0", "metabase-docs:saffff5ece288"], "status": "REASONED"},
    "docker-rm": {"text": "Docker deletes a stopped --rm container and its unnamed volumes; named ones stay. Guide advice: if exposed or under a service, pause, stop a timer, save, copy, look, find what starts it, end it, make anew. Open database: disconnect or INPUT rules, dump. Else save, stop, copy; --rm: pause, save, copy, look, kill. Run 30 December 2026: earlier form on LobeChat; pause, copy, kill on Metabase 0.66.1.", "components": ["docker"], "sources": ["docker:s5d6294cf605e"], "status": "REASONED"}
  }
}
````
<!-- version-basis:end -->
