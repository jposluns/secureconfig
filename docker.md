# Docker and Compose: exposure, TLS, and authentication

Docker runs apps in containers, packages bundling an app with what it needs, and Compose starts several containers from one file. This guide helps your AI assistant configure a deployment securely, including only the TLS proxy public, every other port kept private, and secrets kept out of images.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/docker.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against Docker Engine published-port fix 28.0, Moby Docker service unit v28.3.3, Docker firewalld reload fix 28.3.3, systemd unit ordering v262, Git ignore rules v2.49.0, PostgreSQL 17, Caddy v2.11.9, and nginx authentication source release-1.26.3, plus 3 more recorded bases; 8 further sources are pinned to a commit and 9 carry no recorded version. Metadata reviewed 2026-12-18; documentation checked September 2026. The guide records 30 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

The dates above are the guide's own; passages marked October or December 2026 were checked then.

Containers are where accidental exposure happens most. Two Docker behaviours cause it:

1. `ports: - "3000:3000"` (or `-p 3000:3000`) publishes on every host address, `0.0.0.0` and `[::]`, at the time of writing.
2. On Linux, Docker programs iptables/nftables directly, so published ports are reachable **even when UFW or firewalld says the port is blocked**. A `ufw deny 3000` rule does not protect a published container port.

**If somebody can reach a container of yours now who should not,** take [the closing order](#the-closing-order) first. To find out, see [who can reach it](#who-can-reach-it).

## 1. Publish nothing except the TLS proxy

Bind anything that must be reachable from the host to loopback, and give everything else no `ports:` entry at all; containers on the same Compose network reach each other by service name without published ports.

```yaml
services:
  app:
    build: .
    # no ports: entry; only the proxy is published
  db:
    image: postgres:17
    # no ports: entry; the app reaches it at db:5432 on the internal network
```

Where a host-published port is genuinely needed for local access:

```yaml
    ports:
      - "127.0.0.1:3000:3000"
```

By [Docker's current page](https://docs.docker.com/engine/network/port-publishing/), only the Docker host can then reach the port. That holds since the fixes named here; this guide did not test it on 29.10.2. So update Docker Engine to the latest release, which was 29.10.2 when checked in December 2026. Two fixed flaws are the reason. The first, under the default bridge configuration, let a neighbour on the same layer-2 segment reach a port mapped to a loopback address, let a remote host reach a container on a published port despite the host-IP binding, and left an unpublished container port reachable by routing directly to the container if the host's forwarding policy allowed it. The [release notes of Engine 28.0](https://docs.docker.com/engine/release-notes/28/) describe that fix, and this guide has no CVE number for it. Check the running Engine version (`docker version --format '{{.Server.Version}}'`, not the client's).

The second flaw (CVE-2025-54388, GHSA-x4rx-4gw3-53p4) applied on Linux when Docker Engine ran in the host's network namespace with firewalld running: the Engine failed to restore container-address filtering rules after a firewalld reload. A remote host with a route to the bridge network could then reach published ports at container addresses, including loopback-only publications; unpublished ports remained filtered. Rootless Mode and Docker Desktop are unaffected by this flaw.

**Before you update, stop or replace a container, look whether it was started with `--rm`:** `docker inspect -f '{{.HostConfig.AutoRemove}}' REPLACE_WITH_CONTAINER_NAME` prints `true` for one. If a service or unit starts the container, whatever the answer, first take the steps of [Before an ordinary update](#before-an-ordinary-update): by this guide's inference it can delete the container when Docker restarts (not run). By this guide's reasoning an update can stop containers, and Docker deletes such a one when it stops, with everything that it alone holds, the values given with `-e` among them. Docker's [`docker run` page](https://docs.docker.com/reference/cli/docker/container/run/) says that volumes without a name are removed with it, and that a volume with a name is not. A restart of Docker deleted one in a run of 29 December 2026; an Engine update was not run.

### Who can reach it

A published port that `docker ps` shows after `0.0.0.0:` or `[::]:`, or after any address of the host other than `127.0.0.1` and `[::1]`, passes `ufw` and firewalld, and a container on the host's network shows no port there at all. Test each port of the app from another machine, over IPv4 and IPv6, and treat one that you cannot test as open. A proxy or tunnel to the app is a way in too, so ask at its public address as well.

### The closing order

**The closing order: if somebody could reach the container who should not, take these steps now, in this order, whatever `AutoRemove` says.** Keep your own way in to the host open. Hold automatic updates of the host until the order is finished, because an update can restart Docker, and switch them on again when it is (not run). Find every container of this app with `docker ps -a`, write down each ID, and pause all first, but not a database in a container of its own. Then do the rest for each one, in this order, whatever started it:

- **Pause it:** `docker pause REPLACE_WITH_CONTAINER_NAME`. If it prints the name, or says `already paused`, the app now answers nobody (a Swarm service excepted) and nothing is deleted: go on. If it does not, look at the state that `docker ps -a` shows.
  - **`Restarting`:** paste `for i in $(seq 300); do docker pause REPLACE_WITH_CONTAINER_NAME 2>/dev/null && break; sleep 0.2; done; docker pause REPLACE_WITH_CONTAINER_NAME`, which can take over a minute. `already paused` at the end means that it holds. Only `cannot pause a stopped container`, `is restarting` or `container not running` means that the app runs only for moments: go on. With any other answer, put right what it names and paste the line again. With `sudo`, write it before both `docker` words. If `docker ps -a` or the unit file confirms the name, `No such container` or `is not running` lets you go on too.
  - **Gone or `Exited`, and then back,** as a unit with `docker run --rm` makes it: paste the same line as for `Restarting`. A `--rm` container that is gone has taken its own files and its volumes without a name with it. Its settings are in the unit file: go on at **Find what starts it**, and turn off the service and any timer, path or socket.
  - **`Exited`:** go on.
  - **`Up`, or no such line:** put right what Docker's answer names, such as `permission denied` or a wrong name, and pause again: the app may still run. If the pause cannot be made to hold, close its port as **A separate database whose port is open** says for its network mode (not run), then go on.
  - If `docker inspect -f '{{json .Config.Labels}}' REPLACE_WITH_CONTAINER_NAME` shows `com.docker.swarm.service.name`, other hosts may still answer: now close the port, and each proxy or tunnel route, on every host, and pause each task there, as the Swarm part of **Compose** below says. Scale to 0 or remove only after the settings and every copy are saved and looked at.
  - **Then stop a timer or path that runs this app.** `sudo systemctl list-timers` shows each timer, and its service under `ACTIVATES`. `systemctl list-units --type=path` shows the paths; a path starts the service of the same name, or the one that its file names at `Unit=`. `systemctl cat` with a service's name shows whether it runs Docker. Run `sudo systemctl stop REPLACE_WITH_TIMER`, a path's name in the same place, each with its ending, `.timer` or `.path`: by [its manual](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html), `systemctl` takes a name without one for a `.service`; for a user timer use `systemctl --user list-timers` and `systemctl --user stop REPLACE_WITH_TIMER`. Write its name down, because a stopped timer may not be named later. Do not stop the service here, or a socket: that can stop the service and delete the container.
  - **Turn off now, too, each cron job or update tool that can make the container anew.** Put `#` before its line in `crontab -e`, `sudo crontab -e`, the crontab of the account that runs the app and of each other account that can use Docker (`sudo crontab -u REPLACE_WITH_ACCOUNT -e`), `/etc/crontab` or a file in `/etc/cron.d`, or stop the update tool (an update tool not run). Read the line first: it must start this container, or call a script that does, because a `#` before a wrong line leaves the job on. A file in `/etc/cron.hourly`, `/etc/cron.daily`, `/etc/cron.weekly` or `/etc/cron.monthly`, or in another such folder (not `/etc/cron.d`), is a script. If `ls -l REPLACE_WITH_FILE` shows a link (`->`), do not run `chmod` on it: that changes its target, which another service may use. Move the link itself away with `sudo mv -n REPLACE_WITH_FILE /root/`, and see that it has left the folder (not run). If it is still there, a file of that name is in `/root` already: give another name, as in `sudo mv -n REPLACE_WITH_FILE /root/REPLACE_WITH_NEW_NAME`. If it is no link, turn off the whole file with `sudo chmod a-x REPLACE_WITH_FILE`, never one line of it, which can leave a line on that deletes the container (not run). Write its name down and see what else it does, such as a backup: that stops too. Turn the file on again with `sudo chmod a+x REPLACE_WITH_FILE` only if it had an `x` before, and only after you took out every line that touches this container, calls a script that does, or runs a Docker `prune` (not run). Do not put a moved link back, and leave its target as it is: take those lines out of a copy of the target, and put only that copy in the folder, under the link's old name and with mode `755` (not run). Only a service or a process manager waits for the end. A run before this stop can have made the container anew: compare its ID in `docker ps -a` with the one from before the pause, and see that its status says `Paused`. A new ID means a new container, without what the old one held in its own files: pause the new one and go on with it.
  - **Before each later point,** run `docker ps -a`, and pause the container again if it runs.
  - **Then close an open database port,** if a database in a container of its own has one, as **A separate database whose port is open** below says.
  - **Then revoke a provider key,** if the app holds one, as soon as every container of the app is paused.
- **Save its settings.** Values that you gave with `-e` may be only there. Make a new, empty folder for this container that only you can open, not in a repository or a synced folder, and run there the saving block below and the two blocks after it. Go on only after a line that begins with `SAVED`. If it fails, check the name and use another new folder. If Docker needs `sudo`, run the blocks in a root shell (`sudo -i`). The saved files hold all the container's keys: delete them once you need nothing more from them.
- **Copy out the data you need** with `docker cp`, and look at the copy: an exit status of 0 is no proof. `docker container inspect --format '{{range .Mounts}}{{println .Type .Name .Destination}}{{end}}' REPLACE_WITH_CONTAINER_NAME` lists what lies outside the container's own files: kind, volume name and path. A name of 64 hexadecimal digits means a volume without a name of yours. The list shows a mount made with `--mount type=tmpfs`, not one made with `--tmpfs`: look for the word `tmpfs` in the start command and the Compose file. `docker cp` ends with 0 and [copies nothing](https://docs.docker.com/reference/cli/docker/container/cp/) from either. Its data goes when the container ends, also at any ordinary stop. Do not unpause an exposed app to save it. While it stays paused, take the number that `docker inspect -f '{{.State.Pid}}' REPLACE_WITH_CONTAINER_NAME` prints and run `umask 077; sudo tar -C /proc/REPLACE_WITH_PID/root/REPLACE_WITH_TMPFS_PATH -cf tmpfs-REPLACE_WITH_NUMBER.tar .` in the new folder. Use another file name for each mount, and look at each with `sudo tar -tvf tmpfs-REPLACE_WITH_NUMBER.tar`. A run of 31 December 2026 with Docker Engine 28.0.4 saved the files this way. Give the real path, not a link such as `/var/run`. Not run: a link in the path, rootless Docker, a remapped user namespace. Copy each folder whole, also one in a volume that you named or a folder of the host, and a volume without a name always, never a database file alone: newer entries can stand in files beside it. Copy its key file too, if the app keeps one. The points under the saving block give a copy command that closes the folder first. For a path that is a file, leave out its `/.`. Give each further copy another folder name.
  - **Then see your data in a second container,** [as told below](#after-a-pause). Before you start it, know that by this guide's inference it also uses a live database that the saved values name, and can send mail. Do this for every kind of container: the end, or the stop command of a service, can delete the first one. `docker kill` deletes one started with `--rm`, with its own files and its volumes without a name. If the second container ends at once like the first, look at the copied files themselves, their list and size, and for a database its own check, and go on only when they are there.
  - **Do not go on,** and do not restart Docker or the host, before the settings, every copy and that look are there.
- **Find what starts it,** before you change anything: `systemctl cat '*.service' --no-pager | awk '/^# \//{f=$2} /docker|REPLACE_WITH_CONTAINER_NAME/{print f": "$0}'`. Then run `systemctl --user cat '*.service' --no-pager | awk '/^# \//{f=$2} /docker|REPLACE_WITH_CONTAINER_NAME/{print f": "$0}'` for each account that runs services, signed in as it.
  - **Run the first search in a root shell** (`sudo -i`), then leave it with `exit`. A list without Docker's own units, or `Permission denied`, means that the search failed. In the `--user` search, `Failed to connect to bus` means the same.
  - **Not signed in as it:** in our run `sudo -u REPLACE_WITH_ACCOUNT` could not reach its services (`Failed to connect to bus`). `sudo su - REPLACE_WITH_ACCOUNT` did.
  - **Each line begins with the file** that names Docker or the container. Docker's own units appear: they start Docker, not your container. `No files found for` lines are normal.
  - **A file under a folder named `user`** is a user service. Only `systemctl --user` reaches it, as its account.
  - **`name@.service` is a template:** `systemctl list-units --type=service` shows the running ones, each with its instance name between `@` and `.service`. Write that whole name in the line: with `name@.service` the container came back in our run. A file in a folder `name.service.d` belongs to `name.service`. For a user service, add `--user`.
  - **A timer, a path or a socket** can start it again. For each service that you found, run `systemctl show -p LoadState -p TriggeredBy -p WantedBy -p RequiredBy -p BoundBy -p UpheldBy REPLACE_WITH_SERVICE`, with `--user` for a user service. Go on only after `LoadState=loaded`: for a wrong name, or without `--user`, the other lines are empty. Write down each name under `TriggeredBy` for **End it**.
  - **Under `WantedBy`, `RequiredBy`, `BoundBy` or `UpheldBy`,** a name that stands in the `[Install]` part of your service's own file, such as `multi-user.target` or `docker.service`, needs nothing: `disable` takes that start away. Any other unit there starts it by its own file: before the end, take your service out of its `Wants=`, `Requires=`, `BindsTo=` or `Upholds=` line and run `systemctl daemon-reload`, with `--user` for a user service. Never put that unit, or `docker.service`, into the end line.
  - **It does not see** a unit that runs a script which calls Docker, units of accounts that you did not ask, or a unit that systemd has not loaded.
  - **Compose:** `docker inspect -f '{{json .Config.Labels}}' REPLACE_WITH_CONTAINER_NAME` shows the project's folder and files. A label `com.docker.swarm.service.name` means a Swarm service: Swarm makes the container anew. This order does not cover Swarm. Leave the container paused, do not run the line in **End it**, and close its port in the provider's firewall for every host of the swarm, because [each host can answer on a published port](https://docs.docker.com/engine/swarm/ingress/), also one without a task. First, on a manager node, [`docker service ps REPLACE_WITH_SWARM_SERVICE`](https://docs.docker.com/reference/cli/docker/service/ps/) shows the tasks, also on other hosts: pause and copy each one there too. Only when the settings and every copy are saved and looked at, [scale it to 0](https://docs.docker.com/reference/cli/docker/service/scale/) with `docker service scale REPLACE_WITH_SWARM_SERVICE=0`, or remove a global service, which [cannot be scaled](https://docs.docker.com/reference/cli/docker/service/scale/), with [`docker service rm`](https://docs.docker.com/reference/cli/docker/service/rm/), which asks for no confirmation: both end the tasks on every host, and data that lies only in them is gone (not run).
  - **Ask yourself:** did you or your assistant set up anything else that starts it, such as a cron job, an update tool, a script in `rc.local` or a process manager? Write it down. A cron job or update tool that can make the container anew is off since the pause. For a service that you know by name, take the line for a system or a user service in **End it**. For another service or a process manager, put the command that turns it off on that same line, after `docker kill`, never before it (not run).
- **Read the stop command** of each service that you found or know by name, and of the script that it calls: `systemctl cat REPLACE_WITH_SERVICE`, or `systemctl --user cat REPLACE_WITH_SERVICE` for a user service, in the lines that begin with `ExecStop`. `docker compose down` there deletes the app's container, and the database's if the service runs it, and with `-v` the named volume too: after the next point only your copies remain. If the service runs the database, dump it first, as **Before the kill** below says.
- **End it** with one line. Take the line that fits.
  - **Check the name** with `docker ps -a` before you paste the line: a wrong name still turns the service off, before anything is killed. Check the service's name too, with `systemctl cat REPLACE_WITH_SERVICE`, or `systemctl --user cat REPLACE_WITH_SERVICE` for a user service: a wrong one turns off another service and leaves the right one on, which can start the container again. It must be the unit that starts this container. If a wrong one went off, look with `docker ps` first, pause the container if it runs, and run the line with the right name. Only then turn the wrong one on again, never this app's own service: `systemctl enable --now REPLACE_WITH_WRONG_SERVICE`, with `--user` for a user service; for a linked unit file run `systemctl link` with its path first. If it was not enabled before, use `start` in place of `enable --now`, or it also starts at each boot. If you do not know, use `enable --now`, since a firewall that stays off after a boot is the greater harm. Units that need it can have stopped with it: look with `systemctl list-dependencies --reverse REPLACE_WITH_WRONG_SERVICE`, with `--user` for a user service, and start again only those that ran before, never one that starts this app. That list can miss some, so also check the services that you know ran before. Turn on again only a timer, path or socket that belongs to the wrong service, never one that starts this app (not run). For a system service, if a password prompt would come, take a root shell (`sudo -i`) first; for a user service, never. For a user service whose account needs `sudo` for Docker, write it before each `docker` and run `sudo -v` first (not run). If `docker ps -a` shows no such container, because the service makes it anew at each run, take the name from the unit file (`--name`).
  - **No service found:** `docker update --restart=no REPLACE_WITH_CONTAINER_NAME; docker kill REPLACE_WITH_CONTAINER_NAME`
  - **A system service,** in a root shell: `docker update --restart=no REPLACE_WITH_CONTAINER_NAME; docker kill REPLACE_WITH_CONTAINER_NAME; systemctl disable --now REPLACE_WITH_SERVICE`
  - **A user service,** signed in as its account: `docker update --restart=no REPLACE_WITH_CONTAINER_NAME; docker kill REPLACE_WITH_CONTAINER_NAME; systemctl --user disable --now REPLACE_WITH_SERVICE`
  - **With a timer, a path or a socket,** name it after the service, in the place of `REPLACE_WITH_TIMER`, each with its ending, `.timer`, `.path` or `.socket`: `docker update --restart=no REPLACE_WITH_CONTAINER_NAME; docker kill REPLACE_WITH_CONTAINER_NAME; systemctl disable --now REPLACE_WITH_SERVICE REPLACE_WITH_TIMER`, with `systemctl --user` for a user service. The warning `triggering units are still active` came also with both named, in our runs.
  - **`No such container`:** a service on that line is off by now, and the container may run again: look with `docker ps` and pause it. Then correct the name and run the line again. If the right name gets that too, it is gone: run the `systemctl` part once more.
  - **`is not running`** from `docker kill`: it has ended already.
  - **`systemctl` cannot find or turn off the service:** the container may run again: look with `docker ps` and pause it. Then get the right name or account and run that part at once.
  - **One service with several containers:** put `docker update` and `docker kill` for each of them before the `systemctl` part.
  - **Never** use `docker stop`, never turn the service off first, and never wait between the parts: in our runs with LobeChat each let the app answer again.
  - **An empty search is no proof:** look with `docker ps` straight after the line, and once more after two minutes. If the container runs again, pause it at once and go on again from **Pause it**.
- **See that it stays away.** If `docker ps -a` still lists the container, give it another name: `docker rename REPLACE_WITH_CONTAINER_NAME REPLACE_WITH_CONTAINER_NAME-closed`. Use the new name in later steps. Before the next `docker compose up` or start of the tool, change its file so that it opens no port of the app or of its database to others, and starts no proxy or tunnel that leads to the app or to its database before you may open the route, as told below. That start can delete the ended container: see your data in the new place first, or take the service out of the file. Do not run `docker compose down`, which removes the container. Look with `docker ps` now, after two minutes, the next day and after the next start of the host, because a timer may start it (the two later looks not run). If a container of this app is there again, pause it at once, find what started it, and go on again from **Pause it**. At last ask for the address from another machine, over IPv4 and over IPv6: the app must not answer. A login or error page of your own proxy is fine.

**Do not start a container again that this order ended:** its old port and its old settings come back with it. Before the first new start, close every proxy or tunnel route to the app or its database that others can use, also one that reaches the container by its name on a shared Docker network, and a Cloudflare Tunnel. Ask for the app at its public address too, over IPv4 and IPv6: the app must not answer there; an error page of the proxy itself is fine. Before you make it anew, take out of `own.env` any setting that let others in, such as one that turned the login off. Make it anew with `docker run`, with its port on `127.0.0.1`. Mount the same volume, or a copy of your data, or the new one starts empty. Do not take over a network that is `host` or begins with `container:`, and after each new start ask for the port again from another machine, over IPv4 and IPv6. Replace keys and passwords that others may know, a TLS key with its certificate among them; once every place that used it has the new one, have the old certificate revoked. A key that encrypts stored data is the exception: keep it for this start on `127.0.0.1`, and change it before you open the new one to others, as the app's guide or its vendor says, because some such keys also sign logins. Before that, remove users that you do not know, end all sessions, and look for roles, settings, files and data that you did not set, also changed data under a name that you know, and correct them. Open the route only after the unknown users are gone, all sessions are ended and the keys are changed (not run). `docker container prune` and `docker system prune` delete a stopped container, an ended one too, `docker volume prune --all` deletes named volumes that no container uses, and plain `docker volume prune` and `docker system prune --volumes` delete unused volumes without a name: run none of them until you have seen your data in the new place (not run).

**A separate database whose port is open** to others: close it now, in this order, while the app stays paused. `docker ps` shows it after an address such as `0.0.0.0:` or `[::]:`, but shows none on the host's network. A TCP proxy or tunnel to it counts as open too: close that route as well (not run).

- **First turn off what can make this database anew:** a timer or path, as **If a service of its own starts the database** below says, and a cron job or update tool, as under **Pause it** (an update tool not run). A run of it can make the database anew, and data only in its own files is then gone. Then look at its network mode: `docker container inspect --format '{{.HostConfig.NetworkMode}}' REPLACE_WITH_DATABASE_CONTAINER`.
- **It prints `host`:** a disconnect closes nothing. Run both rules as root, once for each port that the database listens on: `iptables -I INPUT ! -i lo -p tcp --dport REPLACE_WITH_DATABASE_PORT -j DROP` and `ip6tables -I INPUT ! -i lo -p tcp --dport REPLACE_WITH_DATABASE_PORT -j DROP`. Check the number first: a wrong one can cut you off. Do not use `ufw` instead: in our runs the port or an open connection stayed open. Run `docker update --restart=no REPLACE_WITH_DATABASE_CONTAINER` with them: by this guide's inference they are gone after a restart of the host, as [this part](#filter-a-published-port) says for every such rule, and also keep containers of this host out. How to take them away later is in [host.md](host.md#2-firewall-default-deny-inbound). After a firewall reload, and after each restart of the host, look with `iptables -S INPUT` and `ip6tables -S INPUT`, and set a missing one again (not run).
- **It prints `container:` and an ID:** the port belongs to that other container. `docker container inspect --format '{{.Name}} {{.HostConfig.NetworkMode}}' REPLACE_WITH_THAT_ID` prints its name, after a `/`, and its mode. Take that one off its networks as the next point says, paused or not. If its mode is `host`, use the two rules above (not run).
- **It prints anything else: take it off every network, at once.** `docker container inspect --format '{{range $n, $x := .NetworkSettings.Networks}}{{println $n}}{{end}}' REPLACE_WITH_PORT_OWNER` prints their names. Run `docker network disconnect REPLACE_WITH_NETWORK REPLACE_WITH_PORT_OWNER` for each, until no name is left. If the disconnect fails while the container restarts, use the `DOCKER-USER` chain for a published port, as [this part](#filter-a-published-port) describes (not run). The port owner is the database, or the other container of the point before.
- **Test the port from another machine,** over IPv4 and IPv6, with `nc -vz -w 5 REPLACE_WITH_HOST_ADDRESS REPLACE_WITH_OPEN_PORT`. It must not answer. An error of `nc` itself, such as `command not found`, proves nothing. An empty list of networks is no proof. A new database on the host's network passes too. The two rules hide such a port, so look at the new container's network mode. If a published port still answers, use the `DOCKER-USER` chain, as [this part](#filter-a-published-port) describes, and test again. A `ufw` or firewalld rule alone does not close it.
- **Do not restart Docker or the host** before the new database container runs, also after the dump. A restart deletes a database container started with `--rm`, with its volume without a name. One on another container's network cannot start without that one. And a service of its own can open the port again.
- **If a service of its own starts the database, or the container whose network it uses,** find it as **Find what starts it** above says. Turn off each timer and path that `TriggeredBy` shows, with `systemctl disable --now REPLACE_WITH_TIMER`, a path's name in the same place, each with its ending, `.timer` or `.path`: that leaves the database running. Do not turn off a socket before the dump: in our run that stopped a service with `Requires=` on it, and `--rm` deleted the container. Write the socket's name down, for after the service in the later line. Then run `systemctl disable REPLACE_WITH_SERVICE`, without `--now`: by this guide's inference it then does not start at the next boot (not run). It goes on running. For a user service and its units, add `--user`. Then print its network names again and disconnect each: a run of the timer may have made it anew, on its network. In runs of 31 December 2026 a timer with `docker compose up -d` did, also after `disable` without `--now`. In runs of 30 December 2026, twice, a unit with `Restart=always` then made the database anew with its port open, after a restart of Docker and also after `docker kill` alone. So do not end the database container here. After each restart of Docker, and after each new start of that container, print its network names again and disconnect each. If the service runs only the database, end both later, only when what the point **Before the kill** below asks for is done. Check the name with `docker ps -a`, then take one line. For a system service, in a root shell: `docker update --restart=no REPLACE_WITH_DATABASE_CONTAINER; docker kill REPLACE_WITH_DATABASE_CONTAINER; systemctl disable --now REPLACE_WITH_SERVICE`. For a user service, signed in as its account and never in a root shell: `docker update --restart=no REPLACE_WITH_DATABASE_CONTAINER; docker kill REPLACE_WITH_DATABASE_CONTAINER; systemctl --user disable --now REPLACE_WITH_SERVICE`. Put a socket's name, with its ending `.socket`, after the service's. Look with `docker ps` straight after, and after two minutes. In runs of 30 December 2026 the system line, then without its `docker update`, held, also after another restart of Docker. If one service runs the app and the database, the point **End it** above holds: dump first, then run its one line. A unit that another unit, a timer or a socket starts can still come back: look after each restart.
- **Do not run `docker network connect`:** it opens the port again at once.
- **Do not run `docker compose up` with its file unchanged:** in our runs it opened that port again and started the killed app. First take out each open port, and each proxy or tunnel service that leads to the app or to its database. Take out `network_mode: host` and `network_mode: container:` or `service:` too, and give the service a network of the app (not run).
- **Before you turn a service off,** go by **Find what starts it** and **Read the stop command** above.
- **Before the kill, and before you turn a service off, the dump must have ended with status 0,** and its restore too, tried once in a second database container with a new, empty volume, no published port and not on the host's network, with the data seen there. For PostgreSQL give that one another `POSTGRES_USER` and restore with `psql -v ON_ERROR_STOP=1`: with the same user, our runs ended with 3 at `role ... already exists`. In our run a dump file cut in the middle was restored with status 0 and half of a table, so see that one of its last lines says `PostgreSQL database cluster dump complete`; for another database, compare the number of rows. The copies must be there too. Stop everything else that writes to the database before the dump. Make it in your closed folder with the database's own tool, for PostgreSQL [`pg_dumpall`](https://www.postgresql.org/docs/current/app-pg-dumpall.html) through `docker exec`. This guide does not yet cover how to make the database container anew. To end a database that no service starts, once that dump and its restore are there, run `docker update --restart=no REPLACE_WITH_DATABASE_CONTAINER; docker kill REPLACE_WITH_DATABASE_CONTAINER` (not run in this form). **Never let two containers use one data folder or volume at the same time.** A new database container gets a new, empty volume and the dump. If you do not do that, leave the old one running and off the networks.
- **Before you start the app again,** take each open port of the database out of the file. In the database that the app will use, because a dump brings roles back, first look for roles that you did not make and remove them, then set a new password for each role that logs in. For such a role, take its login away with [`ALTER ROLE "REPLACE_WITH_ROLE" NOLOGIN;`](https://www.postgresql.org/docs/current/sql-alterrole.html) and end its sessions with [`pg_terminate_backend`](https://www.postgresql.org/docs/current/functions-admin.html#FUNCTIONS-ADMIN-SIGNAL). Then remove it with [`DROP ROLE "REPLACE_WITH_ROLE";`](https://www.postgresql.org/docs/current/sql-droprole.html), never with `DROP OWNED`. If PostgreSQL refuses that, leave the role without a login. Run the three in this form: `docker exec REPLACE_WITH_DATABASE_CONTAINER psql -v ON_ERROR_STOP=1 -U REPLACE_WITH_DATABASE_USER -d postgres -c 'ALTER ROLE "REPLACE_WITH_ROLE" NOLOGIN;'`. The second is `-c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE usename = 'REPLACE_WITH_ROLE';"`, and the third `-c 'DROP ROLE "REPLACE_WITH_ROLE";'`. For PostgreSQL, `\password` in `psql` asks for the password, so your shell does not keep it ([postgresql.md](postgresql.md); not run).

**A database whose port is not open to others, also not through a proxy or tunnel,** keeps running: do not pause or end it. Back it up with its own tool: that counts only with status 0 and a file that is not empty. A database in a container of its own: make its dump and try the restore, as **Before the kill** says, before Docker restarts.

### Before an ordinary update

**Before the update, write down what runs:** `docker ps --format '{{.Names}}'`. After it, start again only names on that list that are now missing from `docker ps`, and no other container: `docker start REPLACE_WITH_CONTAINER_NAME`. If you have no list, start only what you know ran, and never one whose name ends in `-closed`. With Compose, stop with `docker compose stop`, never `down`, and copy first what lies only in a container, because `up -d` with a changed file replaces it. Do not add [`--remove-orphans`](https://docs.docker.com/reference/cli/docker/compose/up/), see that [`COMPOSE_REMOVE_ORPHANS`](https://docs.docker.com/compose/how-tos/environment-variables/envvars/) is not set, and run no prune while you keep a stopped container.

**This guide does not yet cover how to change an existing container over to a new start block of these guides with its data.** If you have one: close it to others by [the closing order](#the-closing-order) if they could reach it, keep the container and its volume or folder, back up as the vendor's page says ([Docker: back up a volume](https://docs.docker.com/engine/storage/volumes/#back-up-a-volume); without a volume, copy its folders as the order says), and do not remove it. Such a backup does not hold the values given with `-e` or `--env-file`, lacks what is written after it, and can hold secrets: keep it private. The order ends the container, and one started with `--rm` is then deleted: make the copies that the order names first. You can start the new block beside it with a new, empty volume or a new, empty database. The guide of that app names the container, the volume or database, the settings file and the port that its commands use. If one of them is already there (look with `docker ps -a` and `docker volume ls`, and with `ls -l` for a file), choose a new one and replace it in every one of these commands before you paste the first. If Docker says that a name or a port is already in use, remove nothing, because it may be your old container: choose another one. Docker gives no such message for a volume: it uses the one that is there, so look first. Of a `-p` option change only the host's number, directly after `127.0.0.1:`. No proxy or tunnel may lead to the new port yet. Starting a new block beside an old container was not run.

**If nobody could reach it who should not, the look at `AutoRemove` decides:**

- **If a service or unit starts the container** (look as **Find what starts it** says), take [the closing order](#the-closing-order), also if nobody could reach it: it ends both on one line. Then go on as after the closing order. If nobody could reach it who should not, leave out there the revoking and replacing of keys, and turn the service on again only once it starts the new container as you want it (not run). Link a linked unit anew first with `systemctl link`, because `disable` removes its link.
- **`true`: do not stop it.** Run `docker pause REPLACE_WITH_CONTAINER_NAME`. Save its settings with the block below, and copy its data, also what lies in a volume that you named or a folder of the host, and its key file if the app keeps one, as the points below say. See your data in a second container, as below, and only then end it with `docker kill REPLACE_WITH_CONTAINER_NAME`.
- **`false`: a stop deletes nothing,** except what lies in a `tmpfs` mount ([the copy point of the closing order](#the-closing-order)). An update of Docker Engine needs nothing else saved then. Where a step replaces the container, save its settings first with [the saving block](#the-saving-block) and stop it then. Copy its other data after the stop, and see it in a second container before you remove the old one. If it is to stay stopped, or a step replaces it, run `docker update --restart=no REPLACE_WITH_CONTAINER_NAME` before the stop, and take it out of its Compose file, unless that file makes the new one. In our runs a container with `restart: always`, also one ended by `docker compose stop`, ran again after a restart of Docker.
- **An error or another answer:** treat it as `true`, so pause it. A pause deletes nothing.

### After a pause

Also for the order above:

- **Use `docker kill`, never `docker stop`.** In the runs a paused container answered requests while `docker stop` ended it. The copy is from the pause, so the kill takes nothing from it. It is no clean shutdown. The newest entries can be missing in such a copy, so compare it with what you remember before you delete the old one.
- **If a copy fails, copy again while it is paused.** If it keeps failing, make room on the disk, leave it paused and do not go on to the kill. Do not run `docker unpause` where somebody can reach it who should not: it answers the requests held meanwhile (this guide's inference, not run).
- **Look at the data in a second container.** Before you start it: by this guide's inference it also uses a live database that the saved values name, and can send mail. Use a second copy, never your only one: a start can change it. If the saved values name a separate database, first dump it, as **Before the kill** says, restore that into a second database and name that one, never the live one. Give the second copy to the app's user, `User` in the saved `inspect.json` (empty or `0` is root). If it is a name, take the numbers that `docker run --rm --entrypoint id IMAGE_ID` prints, and use them with `sudo chown -R` (`id` ran with AnythingLLM 1.21.0 only). Use another name, and another host port on `127.0.0.1`, as in `127.0.0.1:3999:3000`: the paused one keeps its own. End it with `docker stop`.
- **A backup made by the app or its database needs the app running.** Make one before the pause, and only where nobody can reach it who should not. Otherwise pause the app's container and copy its whole data folder. Such a copy is like one after a power cut: open it and look at it before you delete anything old, and with `--rm` before the kill. For a database in a container of its own, make the backup with its own tool while it runs. Stop such a database with `docker stop` only when no service starts it and its `AutoRemove` is `false`: with `true` the stop deletes it, with its volume without a name.

### The saving block

Go on only after a line that begins with `SAVED`. It speaks of the settings, not of the data: copy data that lies only in the container before any stop. A line that begins with `NOT SAVED` or `NOT CLEAR` is no go-ahead:

```bash
( c=REPLACE_WITH_CONTAINER_NAME; d=./settings-of-REPLACE_WITH_CONTAINER_NAME
  command -v docker >/dev/null || { echo "NOT SAVED: docker is not installed here" >&2; exit 2; }
  umask 077
  mkdir "$d" || { echo "NOT SAVED: move $d aside first" >&2; exit 2; }
  docker container inspect "$c" > "$d/inspect.json" || { echo "NOT SAVED: docker container inspect failed; do not stop the container" >&2; exit 3; }
  { [ -s "$d/inspect.json" ] && grep -qF "\"Name\": \"/$c\"" "$d/inspect.json"; } || { echo "NOT SAVED: the file does not name $c; do not stop the container" >&2; exit 3; }
  docker container inspect -f '{{range .Config.Env}}{{println .}}{{end}}' "$c" > "$d/env.txt" || { echo "NOT SAVED: docker could not read the variables; do not stop the container" >&2; exit 3; }
  case "$(docker container inspect -f '{{.HostConfig.AutoRemove}}' "$c")" in
    true) echo "SAVED the settings only, not the data, in $d. $c was started with --rm: once it stops, Docker deletes it and all data that lies only in it. Copy that data before any stop" ;;
    false) echo "SAVED the settings only, not the data, in $d" ;;
    *) echo "NOT CLEAR: the settings are in $d, but docker did not say whether $c is deleted when it stops; do not stop it" >&2; exit 3 ;;
  esac )
```

- **If it says to move the folder aside,** do that and run the block again. A failed try, for example with a wrong name, leaves its folder behind too.
- **The folder is a secret.** `inspect.json` holds all settings and `env.txt` the variables as they are, keys among them. So keep those keys in your secret store, and delete the folder when the new container works. Do not take values from `inspect.json`: it writes some characters, such as a quote, in another form.
- **Find the data first.** `Mounts` in `inspect.json` shows where it lies. A named volume of yours or a host folder outlives the container, but copy it too. If no entry covers the data folder of the app, the data lies only in the container, except what lies in a `tmpfs` mount: for that, see [the copy point of the closing order](#the-closing-order).
- **Data that lies only in the container, or in a volume with a name that Docker made up (64 hexadecimal digits):** copy it before any stop, because the stop deletes a container started with `--rm`. Before a `docker kill`, copy what lies in a named volume too. This makes the folder closed to other accounts before the data is in it: `( umask 077 && mkdir ./data-of-REPLACE_WITH_CONTAINER_NAME && docker cp REPLACE_WITH_CONTAINER_NAME:REPLACE_WITH_DATA_PATH/. ./data-of-REPLACE_WITH_CONTAINER_NAME )`. For a path that is a file, such as a mounted settings file, leave out the `/.`: with it the command ended with an error in our runs. If it ends with an error, move that folder aside and run it again, and do not end the container. An exit status of 0 is no proof: look at the copied files, their list and size. For each further folder, put another folder name in both places of the command, because `mkdir` refuses one that is there already. By this guide's reasoning, a copy of files that are in use may not be whole, so copy while the container is paused or stopped.
- **This guide gives no general way to put such a copy back.** So do not end a container started with `--rm`, and do not remove any other, before you have seen your data in a second container, with a second copy mounted at the data path. By this guide's inference that one also uses a live database that the saved values name, and can send mail: name a restored copy of the database there instead. What is written after the copy is not in it, so leave the old one paused or stopped.

**Before you use a saved value, look for line breaks,** because an env file cannot hold one. In a run on 30 December 2026 with `a`, a line break and `b` as the value, `docker create --env-file` ended with 0, and the new container held `a` alone, with no message. With words and blanks after the break it ended with 125, and its error printed that part of the value. Run this while the container is still there:

```bash
( c=REPLACE_WITH_CONTAINER_NAME
  v=$(docker container inspect -f '{{range .Config.Env}}{{printf "%q" .}}{{println}}{{end}}' "$c") || { echo "NOT LOOKED: docker container inspect failed; this is not an answer of none" >&2; exit 3; }
  n=$(printf '%s\n' "$v" | grep -F '\n' | sed 's/^"//; s/=.*//')
  if [ -n "$n" ]; then printf 'FOUND a line break, or a backslash and n, in:\n%s\n' "$n"; else echo "LOOKED: no value with a line break"; fi )
```

`LOOKED` means that it found none. `FOUND` names each such value, and also one that holds a backslash and an `n` as two characters. `NOT LOOKED` is no answer. Give each named value with `-e NAME`, after you have set and exported `NAME` in your shell from your secret store. Carriage returns were not run.

**Give back only the variables that you or your file set.** What the image sets by itself, such as `PATH`, stays out, since a newer image brings its own. After the saving block, and while the container is still there, this one writes yours to `own.env`:

```bash
( c=REPLACE_WITH_CONTAINER_NAME; d=./settings-of-REPLACE_WITH_CONTAINER_NAME
  [ -s "$d/env.txt" ] || { echo "NOT COMPARED: no $d/env.txt; run the saving block first" >&2; exit 2; }
  img=$(docker container inspect -f '{{.Image}}' "$c") || { echo "NOT COMPARED: docker container inspect failed; do not use env.txt as it is" >&2; exit 3; }
  base=$(docker image inspect -f '{{range .Config.Env}}{{println .}}{{end}}' "$img") || { echo "NOT COMPARED: docker image inspect failed; do not use env.txt as it is" >&2; exit 3; }
  umask 077
  printf '%s\n' "$base" | grep -vxFf - "$d/env.txt" > "$d/own.env"
  [ "$?" -le 1 ] || { echo "NOT COMPARED: the comparison failed; do not use $d/own.env" >&2; exit 3; }
  echo "COMPARED: what the image does not set by itself is in $d/own.env" )
```

Go on only after `COMPARED`. Then take each value that the look for line breaks named out of `own.env`, with all of its lines. The comparison leaves out a variable that is in the image with the same value: if you set such a one yourself and need it, add it. It was run with variables given with `-e`, not with a file.

**A container started with `--rm` cannot be started again after its stop.** Make it anew with `docker run`, without `--rm`, with `--env-file` and the path of `own.env`, and on the same named volume or host folder. Use the image ID in place of the image name, because a name can stand for a newer release by now: it is the value of `Image` in `inspect.json` that begins with `sha256:`. That file also shows the ports, the network, the user, the restart policy, the mounts, the limits and the security options, such as `--read-only` and `--cap-drop`: take over each one but the port and a network that is `host` or begins with `container:`, or the new container can be weaker. **Do not take over an open port:** publish it on `127.0.0.1` only, whatever the old container had. By this guide's inference that has no effect on those two kinds of network. If somebody could reach the old one who should not, they may know the keys in `own.env` too: replace them as the end of the closing order says, which names the one exception.

### What was run

**What was run:** on 30 December 2026 the three blocks ran in this form with Docker Engine 28.0.4 on made-up containers. The saving block printed `SAVED` with and without `--rm`, and ended with 3 and `NOT CLEAR` when its last look failed. The look named the value with a line break, and ended with 3 when it could not read the container. A container made from a newer image with `own.env` had the two variables that were set by hand, and the newer image's own values. Earlier forms of the saving block refused a second run with 2 and a wrong name with 3, and left the folder with mode `700` and its files with `600`. With such a form on 30 December 2026, the stop removed a `--rm` container and left its named volume. A new container with the saved image ID, that volume and the saved values had the same variables and the same data. The copy command ran on 29 December 2026 with the data folder of Open WebUI: the folder was closed, and the files in it kept their wider modes.

**What was run of the closing order,** on 30 December 2026 with Docker Engine 28.0.4 and made-up values:

- **Not recorded here:** runs of the order with n8n.
- **The order in its earlier form** ran in the runs below, up to **The order as it stands now**.
- **The order on LobeChat 1.143.3:** its commands ran in that order in 12 cases, with a short `docker container inspect` in place of the saving block.
  - **The cases:** a plain container, `--restart always`, `--rm` with and without a volume without a name, Compose with `restart: always`, three kinds of systemd unit, each turned off at once and 20 seconds after the kill, and a container already stopped.
  - **What came of it:** in the three cases with 20 seconds the app came back and answered until a further `docker kill`. In the other nine no request was answered from the pause on, also a minute later and after a restart of Docker. The copied folders were equal.
  - **The restart policy:** `docker update --restart=no` ended with 0 in all 12, also with `--rm`, where Docker's page says that you [cannot update the restart policy](https://docs.docker.com/reference/cli/docker/container/update/).
- **The order on Open WebUI 0.14.3,** on 31 December 2026 (UTC): one container started with `--rm` and one with a restart policy. The saving block, the two blocks after it, the copies of the key and the data, and the kill ran; the second also got the new name.
  - **After it:** a new container on `127.0.0.1` with the same volume had the sign-in and the chat, and another network namespace got no answer over IPv4 or IPv6.
- **The new name:** `docker rename` to a name ending in `-closed` also ran with LobeChat and AnythingLLM on 31 December 2026 (UTC), and ended 0.
- **The same commands on AnythingLLM 1.21.0:** they ran in that order, with the saving block, on two containers: one with a named volume and `--restart always`, and one started with `--rm`. There was no answer after the kill, 130 seconds later or after a restart of Docker.
- **A database file in the app's own container:** pause, copy, `docker update --restart=no` and `docker kill` ran on Metabase 0.66.1 with its H2 file and on Open WebUI 0.14.3 with SQLite in a named volume. Each was changed one second before the pause.
  - **Metabase:** the copy and the old folder each opened with the last change, five times out of five. In later runs that day, 3 of 26 copies of a paused container and 2 of 11 of a killed one lacked it.
  - **Open WebUI:** the copy opened ten times out of ten and the old volume five times out of five, each with the last chat. `webui.db` copied alone passed SQLite's own check and held none of the two chats.
  - **A made-up program** wrote to a SQLite database. Twelve copies of its whole folder, made during a pause, opened with `integrity_check` ok and held only whole transactions.
- **Without a copy on Ollama 0.40.26:** the pause, `docker update --restart=no`, `docker kill` and the new name ran, twice. On Open WebUI 0.14.3 the new name ran too, twice.
- **The look in a second container,** while the first one stayed paused, each case twice:
  - **The port:** the same host port on `127.0.0.1` was refused with `address already in use`, on Open WebUI 0.14.3 and Ollama 0.40.26. Another host port worked.
  - **As root:** Open WebUI showed the chat and Ollama the model, each from the second copy as it was made.
  - **As another user:** Ollama with `--user 1002:1002` and AnythingLLM 1.21.0, which runs as user 1000, did not start on it. They started after the second copy was given to that user, for AnythingLLM the copy of its settings file too.
  - **The end:** after `docker stop` Open WebUI and Ollama ended with 0, and AnythingLLM with 137. The first copies were not changed.
- **A data copy in a new volume,** on Open WebUI 0.14.3, twice: the sign-in and the chat were there, also after a restart.
- **A mounted settings file,** on a paused AnythingLLM 1.21.0, twice: `docker cp` with `/.` after its path ended with 1 and `not a directory`. Without it: 0, and an equal copy.
- **Compose with a proxy service, and the host's network,** on Ollama 0.40.26 on 31 December 2026 (UTC), once each. The saving block, the two blocks after it and the commands of the order ran, with the look in a second container. Each time the app answered another network namespace over IPv4 and IPv6 before the pause, and not from the pause on: after the kill, after a restart of Docker, and after a new `docker run` on `127.0.0.1` with the same volume. The model and a made-up variable were there. With Compose, the proxy service was stopped with its restart policy taken away, and a later `docker compose up -d` with no published port and no proxy service in its file left both ports closed and the model in place.
- **A separate database:** closing its port ran with `postgres:17` only, each case twice. "Outside" means a second network namespace of the same host, not another machine.
  - **The disconnect from every network,** on bridge networks, of the database or of the container whose network it uses: the port refused connections outside, over IPv4 and IPv6, and on `127.0.0.1`.
  - **The two `INPUT` rules,** also above an active `ufw` that allowed the port: nothing answered outside, and an open connection ended. The IPv4 rule alone left IPv6 open. A restart of Docker left the rules in place.
  - **A restart of Docker, `docker network connect`, `docker compose up -d`,** and a service with `docker compose down`, also with `-v`, did what the points above say.
- **A whole dump and its restore** ran with `postgres:17` on 31 December 2026 (UTC), in two runs: each case twice, and the cut file four times. `pg_dumpall` ended 0. A restore in a second container with another `POSTGRES_USER` and no published port ended 0 with all rows and roles, a stranger's among them.
  - **What failed:** with the same user the restore ended 3 at `role "owner" already exists`, also with the same `POSTGRES_DB`. One that failed or was stopped after the first table left that table's rows in one run and none in the other. A file cut in the middle of the second table restored with status 0 and half of that table.
- **Roles,** in the same two runs: `ALTER ROLE` with `NOLOGIN` refused a role's sign-in, `pg_terminate_backend` ended its session, and a restore of the next dump kept it without login. In a third run the three commands above, on roles with an open session, removed a role that owned nothing. One that owned a table stayed, without login and without a session. `DROP ROLE` alone left an open session running.
- **A pause that fails,** on 31 December 2026 (UTC), each case once: a container that was restarting refused `docker pause`, and `docker network disconnect` failed for it too. The pause loop above then held one that ran 2 seconds between its starts, after 25 seconds. It held one of a systemd service that ran `docker compose up`, with `down` after `ExecStop=`, after 3 seconds. It never held one that ended at once, in 64 seconds; `docker cp` still read its file and `docker container inspect` its variables.
  - **After the end:** the two plain containers stayed stopped, also after a restart of Docker. The service's line deleted its container through `down`, after the copy, and nothing came back within 30 seconds. With a unit that ran `compose up`, `docker update` and `docker kill` alone left the container in place, exited, with the unit still active 30 seconds later.
- **The order as it stands now,** on 31 December 2026 (UTC): eight kinds of container, each once, the one that ends at once twice, with BusyBox containers and made-up values, not with the apps above. The end line ran as one line in six; for `--rm` and a plain paused container the two commands ran apart. These cases ran no saving block, second container or rename, and searched file paths only.
  - **A system service** that ran `docker compose up`, with `down` after `ExecStop=`: the pause held, and the end line held, also after a restart of Docker. `down` deleted the container.
  - **The same with a container that ended at once:** the pause was refused with `cannot pause a stopped container` while `docker inspect` showed it restarting, and `docker cp` still read its file. With only the restart policy taken away, it still showed restarting after 30 seconds, had ended after 60, and the service was then stopping. In the other run, with a new container, the end line held.
  - **A user service** with `Restart=always`, **a linked unit** and **a unit in a package's folder:** the line held, and the file and the variable could still be read. `disable` removed the link of the linked unit. The last two were also looked at after a restart of Docker.
  - **Compose with `restart: always`** and no service: the line held, also after a restart of Docker.
  - **A container started with `--rm`:** `docker update` ended 0 while it was paused, and `docker kill` deleted it.
  - **A paused container:** `docker update` and `docker kill` ended 0, and its port did not answer.
- **Timers and other units,** on 31 December 2026 (UTC), with BusyBox containers and made-up values.
  - **A timer every 20 seconds,** system and user: with the service alone turned off, the container came back within 20 seconds. With both named while the container was there, it stayed away for a minute and no run started.
  - **A unit that another one starts with `Wants=`:** `TriggeredBy` was empty, and `WantedBy` named the other unit.
  - **A unit with `docker run --rm`,** and a transient service and timer: the line held. The pause loop held the first one.
  - **A template unit:** the line with the whole instance name held. With `name@.service` in its place, `systemctl` said that the instance name was missing, ended with 0, and the container came back.
  - **A service that ran `docker compose up`,** with `down` after `ExecStop=`: the copy made before the end was still there after it.
  - **The search as a user** missed a unit file that only root can read and printed `Permission denied`. It still listed Docker's own units.
  - **A container that ends at once,** under a service with `docker compose up` and `down`: the end line held three more times. In these runs the pause was refused with `is restarting`, and in an earlier one with `container not running`.
  - **A paused container under a timer,** system and user: a unit with `docker rm -f` and `docker run` replaced it within 20 seconds. With the timer alone stopped, it stayed paused for a minute.
  - **A stopped timer:** `TriggeredBy` still named an enabled one, and not one that was only started.
  - **A database that a timer starts** with `docker compose up -d`: after `disable` without `--now` the timer stayed active, and its next run made the disconnected database anew, on its network. After `disable --now` of the timer it stayed off, and the database ran on.
  - **Another unit with `Wants=` or `Requires=`:** that line taken out of its file, with `systemctl daemon-reload`, stopped nothing. After the end line, a restart of that unit and of Docker started nothing. Without the edit, a restart of the unit with `Requires=` brought the container back.
  - **`WantedBy=docker.service`** in the service's own `[Install]` part: the end line removed that link, and the container stayed away over a restart of Docker.
  - **A path unit,** `disable --now` of the path alone: the database ran on. After a later change in its folder the same container still ran.
  - **A path unit that makes a paused container anew,** with `docker rm -f` and `docker run`: left on, it replaced it. Stopped, the container stayed paused after a change in its folder.
  - **A cron job every minute** that does the same: left on, it replaced the paused container. With `#` before its line, the container stayed paused for two minutes. A cron job with `docker compose up -d` put a disconnected database back with its port; with `#` before its line it stayed off.
  - **A database in a user service** with `Restart=always`, the line then without its `docker update`: in a root shell the line, with and without `--user`, ended the database and left the service, and the database came back with its port. Run as the account, it held for two minutes. A user database with a user timer, path or socket stayed closed after its line.
  - **Another unit with `BindsTo=` or `Upholds=`:** `show` named it under `BoundBy` or `UpheldBy`. With that line taken out of its file, the end line held over a restart of that unit. The same edit of `Wants=` and of `Requires=` in a user service, with `--user`, held too.
  - **A socket beside the service,** with and without `Requires=`: the line that names the service and the socket held, for an app and for a database (for the database then without its `docker update`), as a system and as a user service.
  - **A path named in the end line** with the service, system and user: the container stayed away for 30 seconds.
  - **Swarm:** the container of a service had the label, and after `docker kill` a new one ran.
  - **A socket unit,** `disable --now` of the socket alone: with `Requires=` on it, the service stopped and `--rm` deleted the container. Without `Requires=` the database ran on.
- **The search with `systemctl cat`,** on systemd 255: it found running, stopped but enabled, failed, linked, packaged, transient and user units, a drop-in file and the service of a timer. It missed a disabled and stopped unit, one never enabled, and one that ran a script.
- **Not run:** a write going on at the pause with a real app, a restart of a host, a reload of a firewall, a request from another machine, another database, a folder of the host, an update tool, another service manager than systemd, larger data, the second round when the app came back, and the whole order with Metabase. With Open WebUI the look in a second container, a service and a proxy in this order. The pause loop with a volume or on the host's network. A script in `rc.local` and a process manager. A service that reaches Docker through a script. With LobeChat also a named volume, a database in the container, the second container, and the look after two minutes.

### Update Docker Engine

If a service or unit starts a container, whatever `AutoRemove` answers, first take the steps of [Before an ordinary update](#before-an-ordinary-update) for it. When each container that was started with `--rm` has been made anew without it, update Docker Engine. Before that update, write down what runs, and after it start again only what is on that list, as [Before an ordinary update](docker.md#before-an-ordinary-update) says. Before a jump to a new major version, read Docker's release notes: [those for 29.0](https://docs.docker.com/engine/release-notes/29/) warn of breaking changes. This guide has not tried a way back to an older Engine. Then check the running version again with the command above: as this guide's reasoning, an update alone may not restart the daemon. If it still shows the old version, run `sudo systemctl restart docker`, which can stop containers too. Not while a closing order is unfinished, and not before the new database container runs. Where firewalld runs, that start can reload firewalld by itself: read the Docker part of section 2 in [host.md](host.md) first. Afterwards look at `docker ps -a`: a container without a restart policy can stay stopped. Start one that is on your list with `docker start`, and make anew, as the closing order says, only one that the order ended.

**If your install route does not offer the latest release,** [Docker's own package repository](https://docs.docker.com/engine/install/) is the route to it, where Docker supports your system. On 31 December 2026 [Debian's listing](https://qa.debian.org/madison.php?package=docker.io&text=on) showed `docker.io` 26.1.5 for trixie, and 28.5.2 for forky and sid. [Ubuntu's](https://ubuntu-archive-team.ubuntu.com/madison.cgi?package=docker.io&text=on) showed 29.1.3 in the updates of jammy and noble, and [Fedora's](https://mdapi.fedoraproject.org/rawhide/pkg/moby-engine) showed `moby-engine` 29.10.2 for rawhide. A lower number does not show that a fix is missing, because distributions put fixes into older versions, and it does not show that the fix is there. If you stay with your distribution's package, install its newest update and look up both flaws in the security notices of your distribution: the first as the published-port fix of Engine 28.0, the second as CVE-2025-54388. A change to Docker's repository replaces the package and can stop containers, so do the steps above first; it was not run here.

### Filter a published port

As this guide's assessment, where a port must be published on a routable interface, because other hosts need it but the whole internet does not, the most reliable restriction is upstream of the host, in a cloud security group or a network ACL: it does not depend on Docker's firewall backend, its userland proxy, or the host's boot order. See [cloud-firewalls.md](cloud-firewalls.md) for sourced AWS security-group, Google Cloud VPC firewall and Azure NSG rules; network-ACL configuration is not directly sourced here. On the host itself, filter it in the `DOCKER-USER` iptables chain (Docker's iptables backend only; its nftables backend has no such chain), whose rules Docker evaluates before its own accept rules. Match only new connections, so the rule does not also drop the replies to connections your own containers open, which arrive on the same interface and would otherwise lose their outbound access:

```bash
# IPv4, run as root; replace ext_if with your external interface and the subnet with your own
iptables -I DOCKER-USER -i ext_if -m conntrack --ctstate NEW ! -s 192.0.2.0/24 -j DROP
```

This runs after destination NAT, so an ordinary destination match sees a container's internal IP and port, not the published host IP or port; it also covers every published port arriving on that interface, so scope it to one service with conntrack's `--ctorigdstport` and `--ctdir ORIGINAL` if you need to. As this guide's reasoning, `iptables` covers IPv4 only. Cover native IPv6 forwarding with an equivalent `ip6tables` `DOCKER-USER` rule, but note a second path: publishing without a host IP on an IPv4-only bridge with `--userland-proxy=true` (the default) also makes the port answer on the host's IPv6 addresses through Docker's userland proxy (it maps IPv6 to the container's IPv4). As this guide's reasoning, that connection terminates on a host process, so it traverses the host `INPUT` chain, not `FORWARD`, and a `DOCKER-USER` rule (which lives in `FORWARD`) never sees it. Close that path by publishing to a specific address (`-p 127.0.0.1:3000:3000` or a chosen IPv4), disabling the userland proxy, or restricting the host's IPv6 `INPUT`. As this guide's reasoning, another publication needs a new container and another daemon option a restart of Docker, so first look for `--rm`, or a service or unit that starts the container, and save each container in the order shown above. Probe IPv4 and IPv6 separately, each from an allowed and a disallowed source. Confirm with `sudo iptables -nvL DOCKER-USER`, watching its counters, and by probing the port from a host outside the allowed subnet, expecting a timeout, and one inside it, expecting a connection. As this guide's assessment, the rule does not survive a reboot and is not in place while the host boots; persist just the DOCKER-USER rules with a startup unit ordered after the Docker service, not a blanket `iptables-persistent` save (which, as this guide's assessment, also captures Docker's own dynamic chains and can break container networking on the next boot). The instruction where the boot-time window matters is to rely on the upstream control.

A `DOCKER-USER` rule does not reach a container on the host's network: for that one set the two `INPUT` rules of [the closing order](#the-closing-order), with its own port, and for `container:` look at that other container's mode. **Every `iptables` and `ip6tables` rule that these guides have you add by hand is gone after a restart of the host, unless you made it lasting** (this guide's inference): in `DOCKER-USER` or in `INPUT`, for IPv4 or for IPv6. A reload of the firewall may delete one too. After each restart and each reload, look at every rule you set, with `iptables -S DOCKER-USER`, `ip6tables -S DOCKER-USER`, `iptables -S INPUT` and `ip6tables -S INPUT`, and set a missing one again (not run). Until a rule is lasting, keep the restart policy of the container that it closes at `no`. After each new start, ask for the port from another machine, over IPv4 and IPv6.

**What such rules did in a run** of 30 December 2026, with Docker Engine 28.0.4 and `postgres:17` published on another host port than 5432, tried from a second network namespace on the same host:

- **A rule on the published port,** with `--dport` in `DOCKER-USER`, blocked nothing.
- **Over IPv4,** `--ctorigdstport` with the published port and `--ctdir ORIGINAL` blocked that port, and left the port of another database open.
- **Over IPv6, on a bridge without IPv6,** no `DOCKER-USER` rule had an effect. Only an `ip6tables` rule in `INPUT` did.
- **Over IPv6, on a bridge with IPv6,** the `ip6tables` rule in `DOCKER-USER` blocked the port.
- **After a restart of Docker** the rules were still there. A restart of the host was not run.

## 2. Terminate TLS in one proxy container

Caddy is the least configuration ([caddy.md](caddy.md)); nginx ([nginx.md](nginx.md)) and Traefik ([traefik.md](traefik.md)) work the same way. A complete pattern:

```yaml
services:
  app:
    build: .

  caddy:
    image: caddy:2
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./Caddyfile:/etc/caddy/Caddyfile:ro
      - caddy_data:/data
      - caddy_config:/config

volumes:
  caddy_data:
  caddy_config:
```

`Caddyfile`:

```caddyfile
app.example.com {
    reverse_proxy app:3000
}
```

Caddy obtains and renews the certificate automatically ([free-certificates.md](free-certificates.md) explains the ACME requirements). As this guide's recommendation, hosts with no inbound ports but a domain you can put on Cloudflare should use [cloudflare.md](cloudflare.md); run the `cloudflared` connector as a container on the app's Compose network and point it at `http://app:3000`. As this guide's recommendation, hosts with no domain at all should use [tailscale.md](tailscale.md) (Serve for private tailnet access or Funnel for public access), or [self-signed.md](self-signed.md) for internal use. Docker documents service-name lookup on the shared Compose network; the `http://app:3000` origin is this guide's inference from that lookup and [cloudflare.md](cloudflare.md)'s HTTP origin example, while the cited Cloudflare origin parameters show an HTTPS service URL rather than this literal HTTP value. This guide does not show the tunnel-token setup; [cloudflare.md](cloudflare.md) gives the protected `--token-file` path.

## 3. Authentication and secrets

- As this guide's assessment, the proxy is the natural place for a first authentication gate (basic auth per the proxy guides, or Cloudflare Access); the application still needs its own login for anything multi-user ([authentication.md](authentication.md)). The proxy is also where MFA attaches for human-facing services ([mfa.md](mfa.md)): Cloudflare Access policies can require a second factor, and an Authelia portal can handle authentication behind Caddy `forward_auth`, nginx `auth_request` or Traefik `forwardAuth`. Require MFA in the governing policy or portal; as this guide's assessment, basic auth alone is single-factor.
- As this guide's advice, pass secrets at runtime through environment files or Docker/Compose secrets. Docker's Compose documentation advises against using environment variables to pass sensitive information such as passwords into containers and recommends secrets instead, noting that environment variables are often available to all processes, that access to them can be hard to track, and that they can be printed in logs when debugging errors. The same page's `env_file` section also describes a separate environment file as a more organized and secure way to manage sensitive information, because the file need not sit in the project root. As this guide's assessment, environment files are the weaker of the two runtime methods named here. Compose mounts each secret as a file under `/run/secrets/`, named after the secret, supports secrets on Linux containers only, and grants access per service. Docker Swarm secrets are available only to swarm services, not to standalone containers; Docker documents them as encrypted in transit and at rest in the swarm, accessible only to services granted explicit access while their tasks run, and, in Linux containers, mounted decrypted in an in-memory filesystem, by default under `/run/secrets/`. Docker also documents that a container's environment is not set until the service configuration has an explicit entry for it, such as the `environment` or `env_file` attribute. Docker also documents that the `.env` file in the project directory, the default method for setting variables, defines variables for interpolation in the Compose file, which an `environment` entry such as `DEBUG=${DEBUG}` can then pass into the container. As this guide's reasoning about Compose configuration, defining a value in `.env` does not by itself put it in the container's environment. The cited examples pass values through an `environment` entry or load an environment file through an `env_file` entry; interpolation can also place values elsewhere in the Compose file, such as an image tag. Never bake secrets into the image. Never put secrets in Dockerfile `ENV` or `ARG`: Docker documents that both are exposed in the final image; `ENV` also persists in containers from the image, and build arguments may persist in image metadata, provenance attestations and image history. As this guide's assessment, baking a key into an image ships it to every registry the image touches. `docker image history` shows the image's history, including creation commands; as this guide's assessment, the cited reference does not establish that every argument value is shown. For build-time secrets, use a temporary secret mount for the build instruction and do not copy or print the secret into the image.
- As this guide's advice, keep `.env` in `.gitignore` and untrack it if already tracked (Git ignores matching untracked files, while already tracked files are unaffected), and run containers as a non-root user (`USER` in the Dockerfile); as this guide's assessment, this means a compromised app is not root in the container. As this guide's advice, non-root is the start, not the whole of workload hardening: dropping capabilities (`cap_drop`), `--security-opt no-new-privileges` (or Compose `security_opt`), a read-only root filesystem (Compose `read_only`), and never mounting the Docker socket are in [container-hardening.md](container-hardening.md). Docker documents these option names, that only trusted users should control the daemon, and that Unix permissions can limit access to its control socket; the linked guide's hardening consequences, including the mounted-socket path, remain this guide's assessment. Git v2.49.0 documents that `git rm --cached` removes paths only from the index and leaves working tree files alone. As this guide's advice, rotate any secret that was ever committed; as this guide's reasoning, untracking does not remove the file from earlier commits. The cited Git lines describe index and working tree behaviour and do not discuss earlier commits or secret rotation.
- Databases in containers still need their own TLS and authentication when anything outside the Compose network connects: see [postgresql.md](postgresql.md), [mysql.md](mysql.md), [mongodb.md](mongodb.md), and [redis.md](redis.md).

## 4. Verify

REASONED: publication, redirect, authentication and external isolation checks; no exposed/fixed run of these checks is recorded in this guide. The runs with a separate database stand under [What was run](#what-was-run). Expectations follow the cited Docker networking sources and linked proxy guides; the authoring environment has no authorized deployment or external probe hosts. For the unauthenticated API probe, expect 401 from Caddy or nginx basic auth; Caddy `forward_auth` admits auth-service 2xx, but its rejection status is not established by the cited lines. Expect 401/403 from nginx `auth_request`; the cited Authelia nginx configuration converts its 401 to a 302 login redirect. Traefik `forwardAuth` passes through its auth service's non-2xx status, including a login redirect, with two configuration-dependent exceptions: with a sign-in URL configured (`AuthSigninURL` in the cited code), it answers the auth service's 401 with a 302 redirect to that URL, and with `maxResponseBodySize` set, it answers 401 when the auth response body exceeds that limit. Traefik `basicAuth` calls `RequireAuth`, whose response the cited lines do not show, so 401 is this guide's expectation rather than a status established by the cited middleware. For Cloudflare Access, this guide expects a 302 login redirect in the configuration described in [cloudflare.md](cloudflare.md); the cited Cloudflare lines do not establish that status. A 3xx passes only when its printed location is the gate's own login portal (for Cloudflare Access, your team's `*.cloudflareaccess.com`), never the application's own login. The command fails on any 2xx; any status other than the gate's expected rejection or a 3xx to its portal is not a pass; and an authorized request must succeed separately. The redirect and unauthenticated API curls take the app's host name on a guarded `set --` line that refuses example.com, example.net, example.org and their subdomains; this guide records stub runs of earlier forms of the block that exercised that guard, later in this paragraph, but no result of the classification. The gate suite's bash -n and ShellCheck 0.11.0 passes cover the block's previous form, which had no `docker` or `curl` guard. Stub runs with stub commands and no network, including `ss` passing, failing and missing, in a clean shell and under an inherited `readonly`, `declare -i` and `set -e`, covered its earlier form, which lowercased the host with `tr` before refusing reserved names. The current form refuses a reserved name under bash's `nocasematch` option instead of through `tr`, and its host part refuses with 2, saying the block needs bash, when `shopt` fails, as it does in dash. In curl-stub runs of the previous form on 2026-11-01 with no network, bash refused example.com, example.net, example.org and their subdomains in lower, upper and mixed case with 2 and no curl call, also with `tr` absent from PATH or failing and under an inherited `nocasematch`, `readonly`, `declare -i` or `set -e`. In those runs a host name outside the reserved names reached both curl requests. Under dash, stub runs of the previous form refused every host name with 2 and the bash message before either curl request, after its container and socket listings ran, and the block exited 2. The current form adds a `command -v docker` guard to the container listing and a `command -v curl` guard to the host part, each of which refuses only its own part, with status 2, when its tool is not installed; none of those stub runs was repeated on it, and those guards were not run. On 2026-12-30 bash -n and ShellCheck 0.11.0 reported nothing on the current form. The block exits with one status: 1 for a finding, 3 when a part fails or is inconclusive, 2 when its guard refuses the host name or `docker`, `ss` or `curl` is not installed and no other part found something or was inconclusive, and otherwise 0, leaving the lists, the redirect headers and any non-2xx `/api` answer for you to judge.

### Exposure checks

```bash
(                                       # the whole block in one subshell, so one exit status covers every part of it
  set +e                                # errexit off here, so a part that ends nonzero is folded into the status below instead of ending the block
  set -- 0                              # the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 2 (a part refused its input, or docker, ss or curl is not installed), which outranks 0
  if command -v docker >/dev/null; then # a missing docker is a refusal, ranked as above
    docker compose ps                   # project-scoped: only the proxy shows a published (0.0.0.0/[::] or a host IP) binding; review every container on the host, IPv6 included
    case "$?" in 0) ;; *) echo "docker compose ps failed; inconclusive"; set -- 3 ;; esac
  else
    echo "docker is not installed here; not listing containers"
    case "$1" in 0) set -- 2 ;; esac
  fi
  if command -v ss >/dev/null; then     # a missing ss is a refusal, ranked as above
    ss -tulnp                           # host sockets (TCP and UDP); socket visibility varies by Docker version and config, so a socket listing alone does not prove reachability
    case "$?" in 0) ;; *) echo "ss -tulnp failed; inconclusive"; set -- 3 ;; esac
  else
    echo "ss is not installed here; not listing sockets"
    case "$1" in 0) set -- 2 ;; esac
  fi
  (                                     # a subshell, so your own script arguments are untouched
    set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_APP_HOST'   # the public host name your TLS proxy serves the app on, no scheme, user name, port, path, query, fragment, percent sign or trailing dot: replace inside the quotes, keeping them
    [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
    shift
    [ "$#" -eq 1 ] || { echo "the set -- line needs exactly 1 value; not probing"; exit 2; }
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
    command -v curl >/dev/null || { echo "curl is not installed here; not probing"; exit 2; }
    set -- "$1" 0                       # the 2nd value is this part's status so far, ranked as above
    set -- "$1" "$2" "$(if curl -q -g -sI --noproxy '*' -w '\n%{http_code} %{redirect_url}' "http://$1/"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "$1" "$2" "${3##*$'\n'}" "${3%$'\n'*}"         # curl's exit status, then the headers, the HTTP code and the redirect URL
    set -- "$1" "$2" "$3" "${4%$'\n'*}" "${4##*$'\n'}"    # curl's exit status, the headers, then the HTTP code and the redirect URL
    printf '%s' "$4"                    # expect a redirect to https:// with Caddy automatic HTTPS, or after configuring nginx or Traefik to redirect
    case "$3:$5" in
      0:3??" https://"*) ;;
      0:*) echo "HTTP ${5%% *} with redirect URL '${5#* }' is not a redirect to https://; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
      *) echo "curl exit $3: the redirect request failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
    esac
    set -- "$1" "$2" "$(if curl -q -g -sS --noproxy '*' -o /dev/null -w 'http=%{http_code} loc=%{redirect_url}\n' "https://$1/api"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "$1" "$2" "${3##*$'\n'}" "${3%$'\n'*}"         # curl's exit status, then its http= and loc= line
    set -- "$1" "$2" "$3" "$4" "${4%% *}"                 # curl's exit status, the line, then its http= field
    printf '%s' "$4"                    # unauthenticated: inspect the gate's rejection and portal location; then confirm an authorized request succeeds
    case "$3:$5" in
      0:http=2*) echo "FAIL: unauthenticated /api returned ${5#http=}"; set -- "$1" 1 ;;
      0:*) ;;
      *) echo "curl exit $3: the unauthenticated /api request failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
    esac
    exit "$2"
  )
  case "$?:$1" in 0:*) ;; 1:*) set -- 1 ;; 2:0) set -- 2 ;; 2:*|*:1) ;; *) set -- 3 ;; esac   # fold that part's status into the block's, ranked as above
  echo "block exit $1; the container and socket lists, the redirect headers, and a non-2xx /api status with its location are not classified, so judge them yourself"
  exit "$1"
)
```

REASONED: preceding block; publication and socket inventory, HTTPS redirect, unauthenticated API rejection and authorized API success follow the cited Docker networking sources and linked proxy guides, as do the external isolation probes this paragraph describes; these checks had no Docker runtime and no external probe host, and no exposed/fixed result is recorded. Test from a second machine on a different network where possible; the UFW bypass means testing the firewall from the host itself proves nothing about published ports. The `curl` checks above exercise the proxy's redirect and auth, not the backend, so also probe each restricted host address and published port directly (for example port 3000) from an allowed and a disallowed source, IPv4 and IPv6 separately: a loopback-bound or firewalled backend must show unreachable while the proxy stays reachable.

REASONED: guide advice, not run. If a container answers somebody here who should not reach it, take [the closing order](#the-closing-order) at once.

REASONED: this firewalld reload check follows the Impact section of GHSA-x4rx-4gw3-53p4 and the pinned v28.3.3 rule-restoration source. It has not been demonstrated here because these checks had no Docker runtime, firewalld or external test host. For a loopback-published HTTP backend using default NAT bridge filtering, confirm that the backend answers locally. From a second host with a route through the Docker host to the bridge subnet, run `curl -q -g --noproxy '*' --connect-timeout 3 --max-time 5 -v http://172.17.0.2:3000/`, replacing the address and port with the actual container address and container port. Repeat with a fresh connection after running `sudo firewall-cmd --reload` on the Docker host. Without another control masking the regression, an affected host changes from blocked to connectable; a fixed host remains blocked. Any successful TCP connection, including an HTTP 401 or 403 response, demonstrates reachability. A failed probe alone does not establish that the Engine is patched: confirm the route, target and backend health. Repeat for configured IPv6 addresses and the restricted host-address publications, and confirm that the TLS proxy remains reachable.

REASONED: the part of the closing order on a separate database; no second machine was available, so the port was asked for only from a second network namespace of the same host, with Docker Engine 28.0.4 and `postgres:17`. From another machine run `nc -vz -w 5 REPLACE_WITH_HOST_ADDRESS REPLACE_WITH_DATABASE_PORT`, once with the IPv4 and once with the IPv6 address of the host. An open port connects. A closed one refuses, or gives no answer in five seconds. In the runs the port connected before the closing, refused after the disconnect, and gave no answer after the two `INPUT` rules. The `nc` command itself was not run. A try that fails shows nothing if the address is wrong, so first reach another service of the host at the same address.

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- PostgreSQL `DROP ROLE` (refused while objects depend on the role), checked December 2026: https://www.postgresql.org/docs/current/sql-droprole.html
- PostgreSQL `ALTER ROLE` (`NOLOGIN`), checked December 2026: https://www.postgresql.org/docs/current/sql-alterrole.html
- PostgreSQL server signaling functions (`pg_terminate_backend`), checked December 2026: https://www.postgresql.org/docs/current/functions-admin.html#FUNCTIONS-ADMIN-SIGNAL
- Docker `compose up` reference (`--remove-orphans`), checked December 2026: https://docs.docker.com/reference/cli/docker/compose/up/
- Docker Compose environment variables (`COMPOSE_REMOVE_ORPHANS`), checked December 2026: https://docs.docker.com/compose/how-tos/environment-variables/envvars/
- Docker build variables (`ENV` persists in containers; build arguments may persist in metadata, provenance and history), at 4e9a5751518ed8223a8dcde53693badddd72604f: https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/build/building/variables.md#L17-L52
- Docker build secrets (temporary mounts for build instructions), at 4e9a5751518ed8223a8dcde53693badddd72604f: https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/build/building/secrets.md#L13-L22
- Docker image history command (image history and creation-command output), at 4e9a5751518ed8223a8dcde53693badddd72604f: https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/data/cli/engine/docker_image_history.yaml#L1-L118
- Docker Compose secrets (environment-variable risks, file under `/run/secrets/`, Linux containers only, per-service access), at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/compose/how-tos/use-secrets.md#L16-L28
- Docker Compose container environment (explicit entry required; advice against environment variables for sensitive information), at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/compose/how-tos/environment-variables/set-environment-variables.md#L11-L15
- Docker Compose `env_file` attribute and separate environment files, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/compose/how-tos/environment-variables/set-environment-variables.md#L61-L71
- Docker Compose interpolation into the Compose file (image-tag example), at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/compose/how-tos/environment-variables/variable-interpolation.md#L13-L38
- Docker Compose `.env` file for interpolation in the project directory, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/compose/how-tos/environment-variables/variable-interpolation.md#L78-L80
- Docker Compose `.env` variable referenced in the `environment` attribute, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/compose/how-tos/environment-variables/variable-interpolation.md#L105-L117
- Docker Swarm secrets (swarm services only, encrypted in transit and at rest, explicit access), at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/swarm/secrets.md#L11-L34
- Docker Swarm secret mount in Linux containers (in-memory filesystem, default path under `/run/secrets/`), at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/swarm/secrets.md#L87-L92
- Git v2.49.0 ignore rules for untracked and tracked files (checked October 2026): https://github.com/git/git/blob/v2.49.0/Documentation/gitignore.adoc#L15-L18
- Git v2.49.0 `git rm --cached` (index removal leaves working tree files alone; checked October 2026): https://github.com/git/git/blob/v2.49.0/Documentation/git-rm.adoc#L67-L70
- Docker Dockerfile `USER` instruction, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/_vendor/github.com/moby/buildkit/frontend/dockerfile/docs/reference.md#L2448-L2463
- Docker Compose `cap_drop` option, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/reference/compose-file/services.md#L224-L233
- Docker Compose `read_only` option, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/reference/compose-file/services.md#L1892-L1894
- Docker Compose `security_opt` and `no-new-privileges` spellings, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/reference/compose-file/services.md#L2008-L2021
- Docker run `--security-opt no-new-privileges`, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/data/cli/engine/docker_container_run.yaml#L2495-L2502
- Docker daemon control-socket access and host filesystem control, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/security/_index.md#L84-L112
- Docker iptables and ip6tables daemon options, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/firewall-iptables.md#L8-L15
- Docker iptables DOCKER-USER and FORWARD chains, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/firewall-iptables.md#L17-L42
- Docker IPv6-to-IPv4 userland-proxy mapping, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/port-publishing.md#L60-L62
- Docker port publishing with an explicit host address, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/port-publishing.md#L33-L38
- Docker firewall rules and warning against modifying Docker-created rules, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/packet-filtering-firewalls.md#L11-L15
- Moby Docker service unit, at v28.3.3 (checked October 2026): https://github.com/moby/moby/blob/v28.3.3/contrib/init/systemd/docker.service#L1-L9
- systemd After= unit ordering, at v262 (checked October 2026): https://github.com/systemd/systemd/blob/v262/man/systemd.unit.xml#L826-L838
- Docker packet filtering and firewalls: https://docs.docker.com/engine/network/packet-filtering-firewalls/
- Docker with iptables, for the `DOCKER-USER` chain (processed before Docker's own rules; matches container addresses after DNAT): https://docs.docker.com/engine/network/firewall-iptables/
- Docker Engine 29.10.2, the latest release when checked in December 2026 (release tag docker-v29.10.2): https://github.com/moby/moby/releases/tag/docker-v29.10.2
- Docker Engine 29 release notes, for the caution about breaking changes in 29.0 (checked December 2026): https://docs.docker.com/engine/release-notes/29/
- Docker Engine installation, for Docker's own package repositories (rolling; not rechecked here): https://docs.docker.com/engine/install/
- Debian package listing for `docker.io`, as listed on 31 December 2026 UTC (checked December 2026): https://qa.debian.org/madison.php?package=docker.io&text=on
- Ubuntu package listing for `docker.io`, as listed on 31 December 2026 UTC (checked December 2026): https://ubuntu-archive-team.ubuntu.com/madison.cgi?package=docker.io&text=on
- Fedora rawhide package record for `moby-engine`, as listed on 31 December 2026 UTC (checked December 2026): https://mdapi.fedoraproject.org/rawhide/pkg/moby-engine
- Docker Engine 28.0 release notes, for the published-port and loopback-mapping hardening: https://docs.docker.com/engine/release-notes/28/
- Docker Engine 28.3.3 security fix: https://docs.docker.com/engine/release-notes/28/#2833 and affected-version advisory (OSV copy of the July 2025 Moby advisory): https://osv.dev/vulnerability/GHSA-x4rx-4gw3-53p4
- Moby 28.3.3 (pinned tag v28.3.3), `reapplyPerPortIptables` restores endpoint rules after firewalld reload: https://raw.githubusercontent.com/moby/moby/v28.3.3/libnetwork/drivers/bridge/port_mapping_linux.go
- Docker `run` options, `--rm` with its anonymous volumes, and named ones that stay (checked December 2026): https://docs.docker.com/reference/cli/docker/container/run/
- Docker `cp`, for what it does not copy, `tmpfs` mounts among it (checked December 2026): https://docs.docker.com/reference/cli/docker/container/cp/
- Docker `service scale`, which cannot be applied to a global service (checked December 2026): https://docs.docker.com/reference/cli/docker/service/scale/
- Docker `service rm`, which asks for no confirmation (checked December 2026): https://docs.docker.com/reference/cli/docker/service/rm/
- Docker Swarm routing mesh, by which each node accepts connections on a published port, also with no task on it (checked January 2027): https://docs.docker.com/engine/swarm/ingress/
- Docker `service ps`, which lists the tasks with their nodes and runs on a manager node (checked December 2026): https://docs.docker.com/reference/cli/docker/service/ps/
- Compose networking: https://docs.docker.com/compose/how-tos/networking/
- Docker port publishing (with no host address, "the Docker daemon publishes ports to all host addresses (0.0.0.0 and [::])"): https://docs.docker.com/engine/network/port-publishing/
- PostgreSQL 17 connection settings and default TCP port (checked October 2026): https://www.postgresql.org/docs/17/runtime-config-connection.html
- Caddy image fba2853501d36e8a72f946ac8cb7ff64d07e48f2 data/config paths, exposed ports and Caddyfile command (checked October 2026). Item sources (checked October 2026): https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/alpine/Dockerfile#L44-L45, https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/alpine/Dockerfile#L56-L59, https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/alpine/Dockerfile#L63
- Caddy v2.11.9 automatic certificate management and reverse_proxy syntax (checked December 2026): https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/autohttps.go#L62-L67, https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/reverseproxy/caddyfile.go#L60
- Caddy v2.11.9 authentication handler and 401 rejection (checked December 2026): https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/caddyauth/caddyauth.go#L89-L173
- Caddy v2.11.9 basic-auth missing-credential path (checked December 2026): https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/caddyauth/basicauth.go#L143-L164
- Caddy v2.11.9 forward_auth accepted-response handler (checked December 2026): https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/reverseproxy/forwardauth/caddyfile.go#L178-L198
- Caddy v2.11.9 automatic redirect setup (checked December 2026): https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/autohttps.go#L234-L240
- Caddy v2.11.9 HTTPS redirect route (checked December 2026): https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/autohttps.go#L544-L575
- nginx release-1.26.3 missing basic-auth credentials (checked October 2026): https://github.com/nginx/nginx/blob/release-1.26.3/src/http/modules/ngx_http_auth_basic_module.c#L122-L129
- nginx release-1.26.3 basic-auth 401 challenge (checked October 2026): https://github.com/nginx/nginx/blob/release-1.26.3/src/http/modules/ngx_http_auth_basic_module.c#L317-L348
- nginx release-1.26.3 auth_request status handling (checked October 2026): https://github.com/nginx/nginx/blob/release-1.26.3/src/http/modules/ngx_http_auth_request_module.c#L135-L182
- Traefik v3.8.0 basicAuth failure path (checked December 2026): https://github.com/traefik/traefik/blob/v3.8.0/pkg/middlewares/auth/basic_auth.go#L83-L120
- Traefik v3.8.0 forwardAuth keeps the auth service redirect (checked December 2026): https://github.com/traefik/traefik/blob/v3.8.0/pkg/middlewares/auth/forward.go#L108-L114
- Traefik v3.8.0 forwardAuth rejection status passthrough (checked December 2026): https://github.com/traefik/traefik/blob/v3.8.0/pkg/middlewares/auth/forward.go#L298-L327
- Traefik v3.8.0 forwardAuth 302 to a configured sign-in URL for an auth service 401 (checked December 2026): https://github.com/traefik/traefik/blob/v3.8.0/pkg/middlewares/auth/forward.go#L289-L296
- Traefik v3.8.0 forwardAuth 401 for an auth response body over a set maxResponseBodySize (checked December 2026): https://github.com/traefik/traefik/blob/v3.8.0/pkg/middlewares/auth/forward.go#L258-L266, https://github.com/traefik/traefik/blob/v3.8.0/pkg/middlewares/auth/forward.go#L426-L443
- Cloudflare Access MFA policy enforcement (checked October 2026): https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/docs/cloudflare-one/access-controls/policies/mfa-requirements.mdx#L17-L85
- Cloudflare Access self-hosted application protection (checked October 2026): https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/docs/cloudflare-one/access-controls/applications/http-apps/self-hosted-public-app.mdx#L40-L54
- Authelia v4.39.28 supported proxy integration (checked October 2026): https://github.com/authelia/authelia/blob/v4.39.28/docs/content/integration/proxies/support.md#L24-L32
- Authelia v4.39.28 nginx portal redirect (checked October 2026): https://github.com/authelia/authelia/blob/v4.39.28/docs/content/integration/proxies/nginx.md#L537-L541
- AWS security-group rules (rolling reference reused from `cloud-firewalls.md`; not rechecked here): https://docs.aws.amazon.com/vpc/latest/userguide/security-group-rules.html
- Google Cloud VPC firewall rules (rolling reference reused from `cloud-firewalls.md`; not rechecked here): https://docs.cloud.google.com/firewall/docs/using-firewalls
- Azure NSG rule properties (rolling reference reused from `cloud-firewalls.md`; not rechecked here): https://learn.microsoft.com/en-us/rest/api/virtualnetwork/network-security-groups/get?view=rest-virtualnetwork-2026-01-01
- cloudflared 2026.12.2 tunnel daemon without firewall openings (checked December 2026): https://github.com/cloudflare/cloudflared/blob/2026.12.2/README.md#L1-L5
- cloudflared 2026.12.2 Docker image (checked December 2026): https://github.com/cloudflare/cloudflared/blob/2026.12.2/README.md#L26-L33
- cloudflared 2026.12.2 container entry point and NO_AUTOUPDATE (checked December 2026): https://github.com/cloudflare/cloudflared/blob/2026.12.2/Dockerfile#L54-L60
- Cloudflare Tunnel origin service URL example at c896795b8e8bab68d05ae78d64c9cbcda1fdb104 (checked October 2026): https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/partials/cloudflare-one/tunnel/origin-parameters.mdx#L31-L49
- Cloudflare Tunnel published application domain prerequisite at c896795b8e8bab68d05ae78d64c9cbcda1fdb104 (checked October 2026): https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/docs/cloudflare-one/networks/connectors/cloudflare-tunnel/get-started/create-remote-tunnel.mdx#L27-L37
- Docker Compose service-name lookup at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/compose/how-tos/networking.md#L13-L17
- Tailscale Serve private tailnet entry (rolling reference reused from `tailscale.md`; not rechecked here): https://tailscale.com/docs/reference/tailscale-cli/serve
- Tailscale Funnel public entry (rolling reference reused from `tailscale.md`; not rechecked here): https://tailscale.com/docs/features/tailscale-funnel
- OpenSSL documentation index (rolling reference reused from `self-signed.md`; not rechecked here): https://docs.openssl.org/


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- boundary: Docker Engine published-port fix (28.0)
- moby-unit: Moby Docker service unit (v28.3.3)
- reload: Docker firewalld reload fix (28.3.3)
- docker-build: Docker build and image history documentation (4e9a5751518ed8223a8dcde53693badddd72604f)
- docker-secrets: Docker runtime secrets and environment documentation (4e9a5751518ed8223a8dcde53693badddd72604f)
- engine: Docker Engine networking (unknown)
- engine-pinned: Docker Engine networking documentation (4e9a5751518ed8223a8dcde53693badddd72604f)
- compose: Compose networking (unknown)
- docker-workload: Docker workload documentation (4e9a5751518ed8223a8dcde53693badddd72604f)
- reload-advisory: Docker firewalld reload advisory (unknown)
- compose-pinned: Docker Compose networking documentation (4e9a5751518ed8223a8dcde53693badddd72604f)
- systemd-unit: systemd unit ordering (v262)
- git-ignore: Git ignore rules (v2.49.0)
- postgresql: PostgreSQL (17)
- caddy-image: Caddy image (fba2853501d36e8a72f946ac8cb7ff64d07e48f2)
- caddy: Caddy (v2.11.9)
- nginx-auth: nginx authentication source (release-1.26.3)
- traefik-auth: Traefik authentication source (v3.8.0)
- cloudflare-access: Cloudflare Access documentation (c896795b8e8bab68d05ae78d64c9cbcda1fdb104)
- authelia-proxy: Authelia proxy integration (v4.39.28)
- aws-firewall: AWS security group rules (unknown)
- gcp-firewall: Google Cloud VPC firewall rules (unknown)
- azure-firewall: Azure network security group rules (unknown)
- cloudflared-image: cloudflared container image (2026.12.2)
- cloudflare-tunnel: Cloudflare Tunnel documentation (c896795b8e8bab68d05ae78d64c9cbcda1fdb104)
- tailscale-entry: Tailscale entry documentation (unknown)
- self-signed-entry: OpenSSL documentation (rolling) (unknown)
- docker-docs: Docker documentation (rolling) (unknown)

Claims (full source mapping in the JSON block below):

- publish (REASONED; engine): Omitting the host address publishes 3000:3000 on 0.0.0.0 and [::].
- host-firewall (REASONED; engine): Docker programs firewall rules directly; UFW or firewalld blocking a host port does not establish published-port isolation.
- private-network (REASONED; compose, postgresql): Omit app/database ports; Compose peers use service names. The example uses postgres:17 at db:5432.
- loopback (REASONED; engine, boundary, reload, reload-advisory, docker-docs): Publish local access as 127.0.0.1:3000:3000. By Docker's page only the host can then reach it; not tested here on 29.10.2. Guide advice: update Docker Engine to the latest release, because two fixed flaws in older engines defeated this boundary, and check the running version afterwards. First see to --rm containers and ones a service or unit starts: a stop deletes a --rm one, with unnamed volumes.
- container-save (REASONED; docker-docs): Guide advice: if exposed, pause, stop a timer, save, copy, look, find what starts it, end it, rename, make anew. Open database: disconnect or INPUT rules, dump. Else save, stop, copy, look; unless AutoRemove is false, pause, save, copy, look, kill. Give line-break values with -e NAME. Run 30 December 2026: the order in its earlier form on LobeChat, AnythingLLM; disconnect on postgres:17.
- separate-database (REASONED; docker-docs): Guide advice for a separate database with an open port: close it, dump roles and each database before the app or a service ends, try the restore, remove unknown roles, set new passwords, take open ports out of the Compose file. Run 30 December 2026, Docker 28.0.4, postgres:17: with the file unchanged, compose up opened its port again. How to make the database container anew is not covered.
- closing-order-runs (REASONED; docker-docs): Run 31 December 2026, made-up values: a pause loop held two restarting containers, never one that ended at once. In eight kinds of test container, not these apps, the end line held, as one line in six. With a 20-second timer the service alone turned off came back. With `name@.service` it came back. With postgres:17 a whole pg_dumpall restored under another user; a cut dump restored with status 0.
- old-loopback (REASONED; boundary): Before 28.0, same-L2 neighbours could reach loopback publications under the default bridge configuration.
- old-host-bind (REASONED; boundary): Before 28.0, remote hosts could reach published container ports despite the host-IP binding.
- old-unpublished (REASONED; boundary): Before 28.0, direct routing could reach unpublished container ports; 28.0 fixed the stated default-bridge exposures.
- upstream (REASONED; engine, aws-firewall, gcp-firewall, azure-firewall): Use an upstream security group or network ACL for routable publications and boot-time protection. AWS security groups, Google Cloud VPC firewall rules and Azure NSGs have rolling sources; network-ACL configuration and boot-time independence remain this guide's assessment.
- docker-user (REASONED; engine): On the iptables backend, DOCKER-USER precedes Docker accepts; the nftables backend has no such chain. Match NEW traffic from outside the allowed subnet. Run 30 December 2026, Docker 28.0.4: such rules were still there after a restart of Docker; a host restart was not run.
- dnat (REASONED; engine): DOCKER-USER sees post-DNAT container destinations; conntrack original destination port and ORIGINAL direction scope a published service. Run 30 December 2026, Docker 28.0.4, postgres:17: a rule on the published port blocked nothing; one with --ctorigdstport and --ctdir ORIGINAL blocked that port over IPv4.
- ipv6 (REASONED; engine, engine-pinned): As this guide's reasoning, native IPv6 forwarding needs ip6tables; Docker documents IPv6-to-IPv4 userland-proxy mapping when no host IP is given, the bridge is IPv4-only and `--userland-proxy=true` (the default), and places DOCKER-USER in FORWARD. As this guide's reasoning, the proxy path terminates on host INPUT and bypasses DOCKER-USER.
- proxy-path (REASONED; engine, engine-pinned): Close the userland-proxy path with an explicit publish address, disabled userland proxy or IPv6 INPUT restrictions; test both families and sources. Docker documents the explicit address and conditional proxy mapping; the rest is this guide's advice. Run 30 December 2026, Docker 28.0.4: over IPv6 on a bridge without IPv6 only an INPUT rule had effect; with IPv6 the DOCKER-USER rule did.
- persistence (REASONED; engine, engine-pinned, moby-unit, systemd-unit): As this guide's advice, persist only DOCKER-USER rules after Docker startup, avoiding blanket dynamic-chain saves. Moby identifies docker.service and systemd documents After= ordering; as this guide's assessment, rule non-persistence, the boot-time gap, what iptables-persistent captures and its potential to break container networking have no direct source here.
- tls (REASONED; compose, caddy-image, caddy): Example caddy:2 publishes 80:80 and 443:443, mounts Caddyfile read-only and persists data/config, proxying app:3000 with automatic certificates.
- alternate-entry (REASONED; compose, cloudflared-image, cloudflare-tunnel, compose-pinned, tailscale-entry, self-signed-entry): As this guide's advice, hosts with no inbound ports and a domain they can put on Cloudflare use a cloudflared container, while hosts with no domain at all use Tailscale or internal self-signed TLS. Cloudflare documents a tunnel daemon that needs no firewall openings, a container image, an HTTPS origin service URL and a domain prerequisite; Docker documents Compose service-name lookup. The http://app:3000 origin target on a shared Compose network is this guide's inference, not shown literally by the cited Cloudflare lines. The tunnel-token setup is not shown here; the Tailscale and OpenSSL references are rolling, and the self-signed fallback remains this guide's advice.
- auth (REASONED; compose, caddy, nginx-auth, traefik-auth, cloudflare-access, authelia-proxy): As this guide's assessment, proxy auth and human MFA supplement application login. Caddy and nginx basic auth reject missing credentials; nginx auth_request returns 401/403; Traefik basicAuth calls RequireAuth; forwardAuth passes through non-2xx except a sign-in URL's 302 for 401 or a response limit's 401. Cloudflare Access can require MFA; Authelia can sit behind the proxy. Require MFA in the governing policy or portal; as this guide's assessment, basic auth alone is single-factor. These lines do not establish Caddy forward_auth rejection, exact Traefik basicAuth or anonymous Cloudflare Access statuses.
- secrets (REASONED; compose, docker-build, docker-secrets, git-ignore): Use runtime env files (guide advice; weaker: guide assessment), Compose secrets (Linux only) or Swarm secrets (swarm services only). Guide advice: keep .env in .gitignore (untracked files only); untrack if tracked. No Dockerfile ENV/ARG secrets; use temporary build secret mounts. Guide assessment: never bake/copy/print secrets into images; history source does not establish that every argument value is shown.
- env-git (REASONED; git-ignore): As this guide's advice, keep `.env` in `.gitignore` and untrack it if already tracked; Git ignores matching untracked files but not tracked files, and `git rm --cached` removes paths only from the index, leaving working tree files alone. As this guide's advice, rotate any secret ever committed; as this guide's reasoning, untracking does not remove it from earlier commits.
- workload (REASONED; compose, docker-workload): Guide advice: use non-root Dockerfile USER, drop capabilities, use no-new-privileges and a read-only root filesystem, never mount Docker's socket. Docker documents option names, that only trusted users should control the daemon and that Unix permissions can limit socket access; guide assessments: with non-root USER a compromised app is not container root; linked guide's hardening effects, mounted-socket path included.
- database (REASONED; compose): Database TLS and authentication remain necessary for connections from outside the Compose network; database vendor sources are in linked guides.
- verify-publish (REASONED; compose, engine): Compose ps is project-scoped; inventory every host container and TCP/UDP socket, including IPv6. Socket visibility alone does not prove reachability.
- verify-redirect (REASONED; compose, caddy): Verify that HTTP redirects to HTTPS: Caddy v2.11.9 configures an automatic HTTPS redirect; as this guide's configuration-dependent expectation, nginx and Traefik require a configured redirect. This is an expectation, not an observed deployment result.
- verify-auth (REASONED; compose, caddy, nginx-auth, traefik-auth, authelia-proxy, cloudflare-access): Verify unauthenticated HTTPS /api rejection with printed status and redirect location; the probe fails on any 2xx. A 3xx passes only for the gate's own login portal, never the app's login; verify authorized success separately. Caddy basic auth and nginx auth_basic expect 401; Caddy forward_auth admits auth-service 2xx; the cited lines do not establish its rejection status. nginx auth_request returns 401/403; the cited Authelia nginx config turns 401 into a portal 302. Traefik forwardAuth passes through a rejecting auth service's status, including a login redirect, except a sign-in URL's 302 for 401 or a response limit's 401; Traefik basicAuth's 401 is this guide's expectation because the cited code calls RequireAuth, whose response these lines do not show. Cloudflare Access's anonymous 302 login redirect is this guide's assessment per cloudflare.md, not established by the cited Cloudflare lines.
- verify-isolation (REASONED; engine): Guide advice: probe each restricted host address and publication from allowed/disallowed sources in both families; backend isolation must coexist with proxy reachability.
- firewalld-reload (REASONED; reload, reload-advisory): Engine 28.2.x and 28.3.0 through 28.3.2 fail to restore container-address filtering after firewalld reload; 28.3.3 fixes CVE-2025-54388 (GHSA-x4rx-4gw3-53p4).
- firewalld-scope (REASONED; reload, reload-advisory): The regression affects Linux Engine in the host network namespace with firewalld: routed remote hosts can reach published container ports, including loopback publications; unpublished ports stay filtered. Rootless Mode and Docker Desktop are unaffected.
- verify-firewalld-reload (REASONED; reload, reload-advisory): Confirm local backend health, then curl the container address from a second host with a bridge-subnet route before and after sudo firewall-cmd --reload. Without masking controls, affected hosts change from blocked to connectable; fixed hosts stay blocked. Any TCP connection, including HTTP 401/403, shows reachability; failure alone does not prove patching. Check route, target, IPv6, restricted host publications and continued proxy reachability.

````json
{
  "schema": 1,
  "checked": "2026-12-18",
  "documentation_checked": "2026-09",
  "body_sha256": "6db704732309ae15407078586a23af3f96a5829655d1c1a5df2942e7c3c7d00d",
  "components": {
    "boundary": {
      "name": "Docker Engine published-port fix",
      "basis": "28.0",
      "sources": {
        "s50eb099eac95": "https://docs.docker.com/engine/release-notes/28/"
      }
    },
    "moby-unit": {
      "name": "Moby Docker service unit",
      "basis": "v28.3.3",
      "sources": {
        "s6aa0d2fb34cf": "https://github.com/moby/moby/blob/v28.3.3/contrib/init/systemd/docker.service#L1-L9"
      }
    },
    "reload": {
      "name": "Docker firewalld reload fix",
      "basis": "28.3.3",
      "sources": {
        "s567a65842b29": "https://docs.docker.com/engine/release-notes/28/#2833",
        "seaf4197aafaa": "https://raw.githubusercontent.com/moby/moby/v28.3.3/libnetwork/drivers/bridge/port_mapping_linux.go"
      }
    },
    "docker-build": {
      "name": "Docker build and image history documentation",
      "basis": "4e9a5751518ed8223a8dcde53693badddd72604f",
      "sources": {
        "sd8afa286c173": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/build/building/variables.md#L17-L52",
        "s07e00829f121": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/build/building/secrets.md#L13-L22",
        "s6283b172a5c6": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/data/cli/engine/docker_image_history.yaml#L1-L118"
      }
    },
    "docker-secrets": {
      "name": "Docker runtime secrets and environment documentation",
      "basis": "4e9a5751518ed8223a8dcde53693badddd72604f",
      "sources": {
        "s81d857265c7c": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/compose/how-tos/use-secrets.md#L16-L28",
        "sd9dc0a9c4c0d": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/compose/how-tos/environment-variables/set-environment-variables.md#L11-L15",
        "sb9dd4c26439c": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/compose/how-tos/environment-variables/set-environment-variables.md#L61-L71",
        "sb412f7379ceb": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/compose/how-tos/environment-variables/variable-interpolation.md#L13-L38",
        "s65e97e494341": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/compose/how-tos/environment-variables/variable-interpolation.md#L78-L80",
        "s04a382307f48": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/compose/how-tos/environment-variables/variable-interpolation.md#L105-L117",
        "s05ba8904bab4": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/swarm/secrets.md#L11-L34",
        "s9c3b613c7e5a": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/swarm/secrets.md#L87-L92"
      }
    },
    "engine": {
      "name": "Docker Engine networking",
      "basis": "unknown",
      "sources": {
        "s351180c6678f": "https://docs.docker.com/engine/network/packet-filtering-firewalls/",
        "s2fecb6db5480": "https://docs.docker.com/engine/network/firewall-iptables/",
        "s1e53417c513d": "https://docs.docker.com/engine/network/port-publishing/"
      }
    },
    "engine-pinned": {
      "name": "Docker Engine networking documentation",
      "basis": "4e9a5751518ed8223a8dcde53693badddd72604f",
      "sources": {
        "sd22373a822c3": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/firewall-iptables.md#L8-L15",
        "s024cfadb4bb8": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/firewall-iptables.md#L17-L42",
        "s1c82ff316a7e": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/port-publishing.md#L60-L62",
        "sb3dacfbaf7e1": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/port-publishing.md#L33-L38",
        "sc244607b20e4": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/packet-filtering-firewalls.md#L11-L15"
      }
    },
    "compose": {
      "name": "Compose networking",
      "basis": "unknown",
      "sources": {
        "sae565a19136c": "https://docs.docker.com/compose/how-tos/networking/"
      }
    },
    "docker-workload": {
      "name": "Docker workload documentation",
      "basis": "4e9a5751518ed8223a8dcde53693badddd72604f",
      "sources": {
        "s2fa3b3cd70e6": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/_vendor/github.com/moby/buildkit/frontend/dockerfile/docs/reference.md#L2448-L2463",
        "s8000f273883e": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/reference/compose-file/services.md#L224-L233",
        "sb94d21792cd4": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/reference/compose-file/services.md#L1892-L1894",
        "s28ce092b2589": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/reference/compose-file/services.md#L2008-L2021",
        "s738280652c95": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/data/cli/engine/docker_container_run.yaml#L2495-L2502",
        "secebea1a69ab": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/security/_index.md#L84-L112"
      }
    },
    "reload-advisory": {
      "name": "Docker firewalld reload advisory",
      "basis": "unknown",
      "sources": {
        "s424f3c4f8285": "https://osv.dev/vulnerability/GHSA-x4rx-4gw3-53p4"
      }
    },
    "compose-pinned": {
      "name": "Docker Compose networking documentation",
      "basis": "4e9a5751518ed8223a8dcde53693badddd72604f",
      "sources": {
        "seb7ab83ee20e": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/compose/how-tos/networking.md#L13-L17"
      }
    },
    "systemd-unit": {
      "name": "systemd unit ordering",
      "basis": "v262",
      "sources": {
        "s71dce3a476cd": "https://github.com/systemd/systemd/blob/v262/man/systemd.unit.xml#L826-L838"
      }
    },
    "git-ignore": {
      "name": "Git ignore rules",
      "basis": "v2.49.0",
      "sources": {
        "s5f377f0fdbd8": "https://github.com/git/git/blob/v2.49.0/Documentation/gitignore.adoc#L15-L18",
        "sa05912acacd1": "https://github.com/git/git/blob/v2.49.0/Documentation/git-rm.adoc#L67-L70"
      }
    },
    "postgresql": {
      "name": "PostgreSQL",
      "basis": "17",
      "sources": {
        "s44c2e898e585": "https://www.postgresql.org/docs/17/runtime-config-connection.html"
      }
    },
    "caddy-image": {
      "name": "Caddy image",
      "basis": "fba2853501d36e8a72f946ac8cb7ff64d07e48f2",
      "sources": {
        "sbbb7746f7545": "https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/alpine/Dockerfile#L44-L45",
        "sb126b380b9cf": "https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/alpine/Dockerfile#L56-L59",
        "seea3a2adc92a": "https://github.com/caddyserver/caddy-docker/blob/fba2853501d36e8a72f946ac8cb7ff64d07e48f2/2.11/alpine/Dockerfile#L63"
      }
    },
    "caddy": {
      "name": "Caddy",
      "basis": "v2.11.9",
      "sources": {
        "s6a658f442c21": "https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/autohttps.go#L62-L67",
        "s0759ec63fe38": "https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/reverseproxy/caddyfile.go#L60",
        "s304f78c9dab1": "https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/caddyauth/caddyauth.go#L89-L173",
        "s2b45e0b3bdd6": "https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/caddyauth/basicauth.go#L143-L164",
        "se17ed4755fe4": "https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/reverseproxy/forwardauth/caddyfile.go#L178-L198",
        "sc85f9bf48f33": "https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/autohttps.go#L234-L240",
        "s1fdd4c0b5054": "https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/autohttps.go#L544-L575"
      }
    },
    "nginx-auth": {
      "name": "nginx authentication source",
      "basis": "release-1.26.3",
      "sources": {
        "s44cecab17a23": "https://github.com/nginx/nginx/blob/release-1.26.3/src/http/modules/ngx_http_auth_basic_module.c#L122-L129",
        "s91b029555086": "https://github.com/nginx/nginx/blob/release-1.26.3/src/http/modules/ngx_http_auth_basic_module.c#L317-L348",
        "s3df6e64cd6a3": "https://github.com/nginx/nginx/blob/release-1.26.3/src/http/modules/ngx_http_auth_request_module.c#L135-L182"
      }
    },
    "traefik-auth": {
      "name": "Traefik authentication source",
      "basis": "v3.8.0",
      "sources": {
        "s68aaeb5d2a17": "https://github.com/traefik/traefik/blob/v3.8.0/pkg/middlewares/auth/basic_auth.go#L83-L120",
        "sc49d8b605ea3": "https://github.com/traefik/traefik/blob/v3.8.0/pkg/middlewares/auth/forward.go#L108-L114",
        "s61ecf93559e8": "https://github.com/traefik/traefik/blob/v3.8.0/pkg/middlewares/auth/forward.go#L298-L327",
        "sf8ce1623cf17": "https://github.com/traefik/traefik/blob/v3.8.0/pkg/middlewares/auth/forward.go#L289-L296",
        "sbda9eec2a6c8": "https://github.com/traefik/traefik/blob/v3.8.0/pkg/middlewares/auth/forward.go#L258-L266",
        "s51366322308d": "https://github.com/traefik/traefik/blob/v3.8.0/pkg/middlewares/auth/forward.go#L426-L443"
      }
    },
    "cloudflare-access": {
      "name": "Cloudflare Access documentation",
      "basis": "c896795b8e8bab68d05ae78d64c9cbcda1fdb104",
      "sources": {
        "s6f6104362214": "https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/docs/cloudflare-one/access-controls/policies/mfa-requirements.mdx#L17-L85",
        "s7cafe1b17afd": "https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/docs/cloudflare-one/access-controls/applications/http-apps/self-hosted-public-app.mdx#L40-L54"
      }
    },
    "authelia-proxy": {
      "name": "Authelia proxy integration",
      "basis": "v4.39.28",
      "sources": {
        "s5ca02c783843": "https://github.com/authelia/authelia/blob/v4.39.28/docs/content/integration/proxies/support.md#L24-L32",
        "s31a83fce2b6e": "https://github.com/authelia/authelia/blob/v4.39.28/docs/content/integration/proxies/nginx.md#L537-L541"
      }
    },
    "aws-firewall": {
      "name": "AWS security group rules",
      "basis": "unknown",
      "sources": {
        "s5594f61a25d6": "https://docs.aws.amazon.com/vpc/latest/userguide/security-group-rules.html"
      }
    },
    "gcp-firewall": {
      "name": "Google Cloud VPC firewall rules",
      "basis": "unknown",
      "sources": {
        "s1c06c98a99c9": "https://docs.cloud.google.com/firewall/docs/using-firewalls"
      }
    },
    "azure-firewall": {
      "name": "Azure network security group rules",
      "basis": "unknown",
      "sources": {
        "s3d55deda04f8": "https://learn.microsoft.com/en-us/rest/api/virtualnetwork/network-security-groups/get?view=rest-virtualnetwork-2026-01-01"
      }
    },
    "cloudflared-image": {
      "name": "cloudflared container image",
      "basis": "2026.12.2",
      "sources": {
        "s5d8cab27e02a": "https://github.com/cloudflare/cloudflared/blob/2026.12.2/README.md#L1-L5",
        "s59ed896751bc": "https://github.com/cloudflare/cloudflared/blob/2026.12.2/README.md#L26-L33",
        "sc270e38cc015": "https://github.com/cloudflare/cloudflared/blob/2026.12.2/Dockerfile#L54-L60"
      }
    },
    "cloudflare-tunnel": {
      "name": "Cloudflare Tunnel documentation",
      "basis": "c896795b8e8bab68d05ae78d64c9cbcda1fdb104",
      "sources": {
        "s253af0f0386c": "https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/partials/cloudflare-one/tunnel/origin-parameters.mdx#L31-L49",
        "sbd8e87e6c172": "https://github.com/cloudflare/cloudflare-docs/blob/c896795b8e8bab68d05ae78d64c9cbcda1fdb104/src/content/docs/cloudflare-one/networks/connectors/cloudflare-tunnel/get-started/create-remote-tunnel.mdx#L27-L37"
      }
    },
    "tailscale-entry": {
      "name": "Tailscale entry documentation",
      "basis": "unknown",
      "sources": {
        "s5b9a9b15ae80": "https://tailscale.com/docs/reference/tailscale-cli/serve",
        "s43c0c1d7112d": "https://tailscale.com/docs/features/tailscale-funnel"
      }
    },
    "self-signed-entry": {
      "name": "OpenSSL documentation (rolling)",
      "basis": "unknown",
      "sources": {
        "s211b1e6e4aa4": "https://docs.openssl.org/"
      }
    },
    "docker-docs": {
      "name": "Docker documentation (rolling)",
      "basis": "unknown",
      "sources": {
        "s5d6294cf605e": "https://docs.docker.com/reference/cli/docker/container/run/"
      }
    }
  },
  "claims": {
    "publish": {"text": "Omitting the host address publishes 3000:3000 on 0.0.0.0 and [::].", "components": ["engine"], "sources": ["engine:s1e53417c513d"], "status": "REASONED"},
    "host-firewall": {"text": "Docker programs firewall rules directly; UFW or firewalld blocking a host port does not establish published-port isolation.", "components": ["engine"], "sources": ["engine:s351180c6678f"], "status": "REASONED"},
    "private-network": {"text": "Omit app/database ports; Compose peers use service names. The example uses postgres:17 at db:5432.", "components": ["compose", "postgresql"], "sources": ["compose:sae565a19136c", "postgresql:s44c2e898e585"], "status": "REASONED"},
    "loopback": {"text": "Publish local access as 127.0.0.1:3000:3000. By Docker's page only the host can then reach it; not tested here on 29.10.2. Guide advice: update Docker Engine to the latest release, because two fixed flaws in older engines defeated this boundary, and check the running version afterwards. First see to --rm containers and ones a service or unit starts: a stop deletes a --rm one, with unnamed volumes.", "components": ["engine", "boundary", "reload", "reload-advisory", "docker-docs"], "sources": ["engine:s1e53417c513d", "boundary:s50eb099eac95", "reload:s567a65842b29", "reload-advisory:s424f3c4f8285", "docker-docs:s5d6294cf605e"], "status": "REASONED"},
    "container-save": {"text": "Guide advice: if exposed, pause, stop a timer, save, copy, look, find what starts it, end it, rename, make anew. Open database: disconnect or INPUT rules, dump. Else save, stop, copy, look; unless AutoRemove is false, pause, save, copy, look, kill. Give line-break values with -e NAME. Run 30 December 2026: the order in its earlier form on LobeChat, AnythingLLM; disconnect on postgres:17.", "components": ["docker-docs"], "sources": ["docker-docs:s5d6294cf605e"], "status": "REASONED"},
    "separate-database": {"text": "Guide advice for a separate database with an open port: close it, dump roles and each database before the app or a service ends, try the restore, remove unknown roles, set new passwords, take open ports out of the Compose file. Run 30 December 2026, Docker 28.0.4, postgres:17: with the file unchanged, compose up opened its port again. How to make the database container anew is not covered.", "components": ["docker-docs"], "sources": ["docker-docs:s5d6294cf605e"], "status": "REASONED"},
    "closing-order-runs": {"text": "Run 31 December 2026, made-up values: a pause loop held two restarting containers, never one that ended at once. In eight kinds of test container, not these apps, the end line held, as one line in six. With a 20-second timer the service alone turned off came back. With `name@.service` it came back. With postgres:17 a whole pg_dumpall restored under another user; a cut dump restored with status 0.", "components": ["docker-docs"], "sources": ["docker-docs:s5d6294cf605e"], "status": "REASONED"},
    "old-loopback": {"text": "Before 28.0, same-L2 neighbours could reach loopback publications under the default bridge configuration.", "components": ["boundary"], "sources": ["boundary:s50eb099eac95"], "status": "REASONED"},
    "old-host-bind": {"text": "Before 28.0, remote hosts could reach published container ports despite the host-IP binding.", "components": ["boundary"], "sources": ["boundary:s50eb099eac95"], "status": "REASONED"},
    "old-unpublished": {"text": "Before 28.0, direct routing could reach unpublished container ports; 28.0 fixed the stated default-bridge exposures.", "components": ["boundary"], "sources": ["boundary:s50eb099eac95"], "status": "REASONED"},
    "upstream": {"text": "Use an upstream security group or network ACL for routable publications and boot-time protection. AWS security groups, Google Cloud VPC firewall rules and Azure NSGs have rolling sources; network-ACL configuration and boot-time independence remain this guide's assessment.", "components": ["engine", "aws-firewall", "gcp-firewall", "azure-firewall"], "sources": ["engine:s351180c6678f", "aws-firewall:s5594f61a25d6", "gcp-firewall:s1c06c98a99c9", "azure-firewall:s3d55deda04f8"], "status": "REASONED"},
    "docker-user": {"text": "On the iptables backend, DOCKER-USER precedes Docker accepts; the nftables backend has no such chain. Match NEW traffic from outside the allowed subnet. Run 30 December 2026, Docker 28.0.4: such rules were still there after a restart of Docker; a host restart was not run.", "components": ["engine"], "sources": ["engine:s351180c6678f", "engine:s2fecb6db5480"], "status": "REASONED"},
    "dnat": {"text": "DOCKER-USER sees post-DNAT container destinations; conntrack original destination port and ORIGINAL direction scope a published service. Run 30 December 2026, Docker 28.0.4, postgres:17: a rule on the published port blocked nothing; one with --ctorigdstport and --ctdir ORIGINAL blocked that port over IPv4.", "components": ["engine"], "sources": ["engine:s2fecb6db5480"], "status": "REASONED"},
    "ipv6": {"text": "As this guide's reasoning, native IPv6 forwarding needs ip6tables; Docker documents IPv6-to-IPv4 userland-proxy mapping when no host IP is given, the bridge is IPv4-only and `--userland-proxy=true` (the default), and places DOCKER-USER in FORWARD. As this guide's reasoning, the proxy path terminates on host INPUT and bypasses DOCKER-USER.", "components": ["engine", "engine-pinned"], "sources": ["engine:s2fecb6db5480", "engine:s1e53417c513d", "engine-pinned:sd22373a822c3", "engine-pinned:s024cfadb4bb8", "engine-pinned:s1c82ff316a7e"], "status": "REASONED"},
    "proxy-path": {"text": "Close the userland-proxy path with an explicit publish address, disabled userland proxy or IPv6 INPUT restrictions; test both families and sources. Docker documents the explicit address and conditional proxy mapping; the rest is this guide's advice. Run 30 December 2026, Docker 28.0.4: over IPv6 on a bridge without IPv6 only an INPUT rule had effect; with IPv6 the DOCKER-USER rule did.", "components": ["engine", "engine-pinned"], "sources": ["engine:s1e53417c513d", "engine:s2fecb6db5480", "engine-pinned:sb3dacfbaf7e1", "engine-pinned:s1c82ff316a7e", "engine-pinned:s024cfadb4bb8"], "status": "REASONED"},
    "persistence": {"text": "As this guide's advice, persist only DOCKER-USER rules after Docker startup, avoiding blanket dynamic-chain saves. Moby identifies docker.service and systemd documents After= ordering; as this guide's assessment, rule non-persistence, the boot-time gap, what iptables-persistent captures and its potential to break container networking have no direct source here.", "components": ["engine", "engine-pinned", "moby-unit", "systemd-unit"], "sources": ["engine:s351180c6678f", "engine:s2fecb6db5480", "engine-pinned:sc244607b20e4", "engine-pinned:s024cfadb4bb8", "moby-unit:s6aa0d2fb34cf", "systemd-unit:s71dce3a476cd"], "status": "REASONED"},
    "tls": {"text": "Example caddy:2 publishes 80:80 and 443:443, mounts Caddyfile read-only and persists data/config, proxying app:3000 with automatic certificates.", "components": ["compose", "caddy-image", "caddy"], "sources": ["compose:sae565a19136c", "caddy-image:sbbb7746f7545", "caddy-image:sb126b380b9cf", "caddy-image:seea3a2adc92a", "caddy:s6a658f442c21", "caddy:s0759ec63fe38"], "status": "REASONED"},
    "alternate-entry": {"text": "As this guide's advice, hosts with no inbound ports and a domain they can put on Cloudflare use a cloudflared container, while hosts with no domain at all use Tailscale or internal self-signed TLS. Cloudflare documents a tunnel daemon that needs no firewall openings, a container image, an HTTPS origin service URL and a domain prerequisite; Docker documents Compose service-name lookup. The http://app:3000 origin target on a shared Compose network is this guide's inference, not shown literally by the cited Cloudflare lines. The tunnel-token setup is not shown here; the Tailscale and OpenSSL references are rolling, and the self-signed fallback remains this guide's advice.", "components": ["compose", "cloudflared-image", "cloudflare-tunnel", "compose-pinned", "tailscale-entry", "self-signed-entry"], "sources": ["compose:sae565a19136c", "cloudflared-image:s5d8cab27e02a", "cloudflared-image:s59ed896751bc", "cloudflared-image:sc270e38cc015", "cloudflare-tunnel:s253af0f0386c", "cloudflare-tunnel:sbd8e87e6c172", "compose-pinned:seb7ab83ee20e", "tailscale-entry:s5b9a9b15ae80", "tailscale-entry:s43c0c1d7112d", "self-signed-entry:s211b1e6e4aa4"], "status": "REASONED"},
    "auth": {"text": "As this guide's assessment, proxy auth and human MFA supplement application login. Caddy and nginx basic auth reject missing credentials; nginx auth_request returns 401/403; Traefik basicAuth calls RequireAuth; forwardAuth passes through non-2xx except a sign-in URL's 302 for 401 or a response limit's 401. Cloudflare Access can require MFA; Authelia can sit behind the proxy. Require MFA in the governing policy or portal; as this guide's assessment, basic auth alone is single-factor. These lines do not establish Caddy forward_auth rejection, exact Traefik basicAuth or anonymous Cloudflare Access statuses.", "components": ["compose", "caddy", "nginx-auth", "traefik-auth", "cloudflare-access", "authelia-proxy"], "sources": ["compose:sae565a19136c", "caddy:s304f78c9dab1", "caddy:s2b45e0b3bdd6", "caddy:se17ed4755fe4", "nginx-auth:s44cecab17a23", "nginx-auth:s91b029555086", "nginx-auth:s3df6e64cd6a3", "traefik-auth:s68aaeb5d2a17", "traefik-auth:sc49d8b605ea3", "traefik-auth:s61ecf93559e8", "traefik-auth:sf8ce1623cf17", "traefik-auth:sbda9eec2a6c8", "traefik-auth:s51366322308d", "cloudflare-access:s6f6104362214", "cloudflare-access:s7cafe1b17afd", "authelia-proxy:s5ca02c783843"], "status": "REASONED"},
    "secrets": {"text": "Use runtime env files (guide advice; weaker: guide assessment), Compose secrets (Linux only) or Swarm secrets (swarm services only). Guide advice: keep .env in .gitignore (untracked files only); untrack if tracked. No Dockerfile ENV/ARG secrets; use temporary build secret mounts. Guide assessment: never bake/copy/print secrets into images; history source does not establish that every argument value is shown.", "components": ["compose", "docker-build", "docker-secrets", "git-ignore"], "sources": ["compose:sae565a19136c", "docker-build:sd8afa286c173", "docker-build:s07e00829f121", "docker-build:s6283b172a5c6", "docker-secrets:s81d857265c7c", "docker-secrets:sd9dc0a9c4c0d", "docker-secrets:sb9dd4c26439c", "docker-secrets:sb412f7379ceb", "docker-secrets:s65e97e494341", "docker-secrets:s04a382307f48", "docker-secrets:s05ba8904bab4", "docker-secrets:s9c3b613c7e5a", "git-ignore:s5f377f0fdbd8"], "status": "REASONED"},
    "env-git": {"text": "As this guide's advice, keep `.env` in `.gitignore` and untrack it if already tracked; Git ignores matching untracked files but not tracked files, and `git rm --cached` removes paths only from the index, leaving working tree files alone. As this guide's advice, rotate any secret ever committed; as this guide's reasoning, untracking does not remove it from earlier commits.", "components": ["git-ignore"], "sources": ["git-ignore:s5f377f0fdbd8", "git-ignore:sa05912acacd1"], "status": "REASONED"},
    "workload": {"text": "Guide advice: use non-root Dockerfile USER, drop capabilities, use no-new-privileges and a read-only root filesystem, never mount Docker's socket. Docker documents option names, that only trusted users should control the daemon and that Unix permissions can limit socket access; guide assessments: with non-root USER a compromised app is not container root; linked guide's hardening effects, mounted-socket path included.", "components": ["compose", "docker-workload"], "sources": ["compose:sae565a19136c", "docker-workload:s2fa3b3cd70e6", "docker-workload:s8000f273883e", "docker-workload:sb94d21792cd4", "docker-workload:s28ce092b2589", "docker-workload:s738280652c95", "docker-workload:secebea1a69ab"], "status": "REASONED"},
    "database": {"text": "Database TLS and authentication remain necessary for connections from outside the Compose network; database vendor sources are in linked guides.", "components": ["compose"], "sources": ["compose:sae565a19136c"], "status": "REASONED"},
    "verify-publish": {"text": "Compose ps is project-scoped; inventory every host container and TCP/UDP socket, including IPv6. Socket visibility alone does not prove reachability.", "components": ["compose", "engine"], "sources": ["compose:sae565a19136c", "engine:s1e53417c513d"], "status": "REASONED", "verify": [1]},
    "verify-redirect": {"text": "Verify that HTTP redirects to HTTPS: Caddy v2.11.9 configures an automatic HTTPS redirect; as this guide's configuration-dependent expectation, nginx and Traefik require a configured redirect. This is an expectation, not an observed deployment result.", "components": ["compose", "caddy"], "sources": ["compose:sae565a19136c", "caddy:sc85f9bf48f33", "caddy:s1fdd4c0b5054"], "status": "REASONED", "verify": [1]},
    "verify-auth": {"text": "Verify unauthenticated HTTPS /api rejection with printed status and redirect location; the probe fails on any 2xx. A 3xx passes only for the gate's own login portal, never the app's login; verify authorized success separately. Caddy basic auth and nginx auth_basic expect 401; Caddy forward_auth admits auth-service 2xx; the cited lines do not establish its rejection status. nginx auth_request returns 401/403; the cited Authelia nginx config turns 401 into a portal 302. Traefik forwardAuth passes through a rejecting auth service's status, including a login redirect, except a sign-in URL's 302 for 401 or a response limit's 401; Traefik basicAuth's 401 is this guide's expectation because the cited code calls RequireAuth, whose response these lines do not show. Cloudflare Access's anonymous 302 login redirect is this guide's assessment per cloudflare.md, not established by the cited Cloudflare lines.", "components": ["compose", "caddy", "nginx-auth", "traefik-auth", "authelia-proxy", "cloudflare-access"], "sources": ["compose:sae565a19136c", "caddy:s304f78c9dab1", "caddy:s2b45e0b3bdd6", "caddy:se17ed4755fe4", "nginx-auth:s44cecab17a23", "nginx-auth:s91b029555086", "nginx-auth:s3df6e64cd6a3", "traefik-auth:s68aaeb5d2a17", "traefik-auth:sc49d8b605ea3", "traefik-auth:s61ecf93559e8", "traefik-auth:sf8ce1623cf17", "traefik-auth:sbda9eec2a6c8", "traefik-auth:s51366322308d", "authelia-proxy:s31a83fce2b6e", "cloudflare-access:s7cafe1b17afd"], "status": "REASONED", "verify": [1]},
    "verify-isolation": {"text": "Guide advice: probe each restricted host address and publication from allowed/disallowed sources in both families; backend isolation must coexist with proxy reachability.", "components": ["engine"], "sources": ["engine:s351180c6678f", "engine:s2fecb6db5480", "engine:s1e53417c513d"], "status": "REASONED", "verify": [1]},
    "firewalld-reload": {"text": "Engine 28.2.x and 28.3.0 through 28.3.2 fail to restore container-address filtering after firewalld reload; 28.3.3 fixes CVE-2025-54388 (GHSA-x4rx-4gw3-53p4).", "components": ["reload", "reload-advisory"], "sources": ["reload:s567a65842b29", "reload-advisory:s424f3c4f8285", "reload:seaf4197aafaa"], "status": "REASONED"},
    "firewalld-scope": {"text": "The regression affects Linux Engine in the host network namespace with firewalld: routed remote hosts can reach published container ports, including loopback publications; unpublished ports stay filtered. Rootless Mode and Docker Desktop are unaffected.", "components": ["reload", "reload-advisory"], "sources": ["reload:s567a65842b29", "reload-advisory:s424f3c4f8285"], "status": "REASONED"},
    "verify-firewalld-reload": {"text": "Confirm local backend health, then curl the container address from a second host with a bridge-subnet route before and after sudo firewall-cmd --reload. Without masking controls, affected hosts change from blocked to connectable; fixed hosts stay blocked. Any TCP connection, including HTTP 401/403, shows reachability; failure alone does not prove patching. Check route, target, IPv6, restricted host publications and continued proxy reachability.", "components": ["reload", "reload-advisory"], "sources": ["reload-advisory:s424f3c4f8285", "reload:seaf4197aafaa"], "status": "REASONED"}
  }
}
````
<!-- version-basis:end -->
