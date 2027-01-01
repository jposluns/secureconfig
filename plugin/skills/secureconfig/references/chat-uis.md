# Self-hosted chat and agent UIs: AnythingLLM, LobeChat, Chainlit, OpenHands

AnythingLLM, LobeChat, Chainlit and OpenHands are self-hosted web apps for AI chat and agents. This guide helps your AI assistant configure them securely, including loopback-only ports, LobeChat's registration allowlist, a Chainlit auth callback, and OpenHands reached only through an authenticated tunnel.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/chat-uis.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against AnythingLLM documentation (no recorded version), AnythingLLM Docker files and server code v1.21.0, LobeHub v2.3.12, LobeChat documentation v1.143.3, LobeHub lobe-chat source v1.143.3, Docker CLI v27.5.1, Docker Compose v2.32.4, and compose-go v2.4.7, plus 3 more recorded bases; 10 further sources carry no recorded version. Metadata reviewed 2026-12-19; documentation checked September 2026. The guide records 65 claims: 6 demonstrated by a check that ran; 59 reasoned from cited sources and any earlier-form run (not a live demonstration of the shipped form).

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

The dates above are the guide's own; passages marked October, November or December 2026 were checked then.

These tools hold provider API keys and full conversation history, and several are wide open the moment they start. Bind every one to loopback, front it with TLS and a login ([caddy.md](caddy.md)/[nginx.md](nginx.md), [free-certificates.md](free-certificates.md)), and turn on the tool's own authentication as a second layer, never as a substitute for the network boundary. See also [open-webui.md](open-webui.md) for the Open WebUI case, [secrets.md](secrets.md) for the provider keys these apps store, and [fronting-auth.md](fronting-auth.md)/[mfa.md](mfa.md) for the identity layer in front.

**If others who should not can reach your app now, take [the closing order](docker.md#the-closing-order) first.** For [OpenHands](#openhands), and for [Chainlit](#chainlit) outside Docker, take the steps in its section first. **Update Docker Engine before the first `docker run` of this page.** The restriction to `127.0.0.1` holds on a current Engine, so update Docker Engine to the latest release, which was 29.10.2 when checked in December 2026. [docker.md](docker.md) describes the two fixed flaws that are the reason, and how to see the version that runs. The first let a neighbour on the same layer-2 segment reach a port mapped to a loopback address. The checks on this page read the port mapping and do not show such a flaw.

**If one of these apps already runs in a container, read [Before an ordinary update](docker.md#before-an-ordinary-update) before you update the Engine.** By this guide's reading an update can stop containers. One that was started with `--rm` is deleted when it stops, with everything that it alone holds. An Engine update was not run. The `docker run` lines here set no restart policy. Before the update, write down what runs, and after it start again only what is on that list, as [Before an ordinary update](docker.md#before-an-ordinary-update) says. After the update, never start one from the LobeChat block of release 1.1.9, which has no login.

**If Docker Compose made the old container,** keep a private copy of the Compose file, and take the service out of the file before you start a new one beside it: in the runs that [docker.md](docker.md#what-was-run) records, a later `docker compose up` with its file unchanged started the ended app again. Do not run `docker compose down`, which removes containers, and do not add `--remove-orphans`, which [removes containers for services that are not in the file](https://docs.docker.com/reference/cli/docker/compose/up/). Compose can take that option from the environment too: see that `COMPOSE_REMOVE_ORPHANS` is [not set to `true` or `1`](https://docs.docker.com/compose/how-tos/environment-variables/envvars/).

## A container that you already have

**Look first who can reach the app.** If somebody can who should not, or if you are not sure, take [the closing order](docker.md#the-closing-order), whether the container was started with `--rm` or not. It saves the settings with its saving block. If the name in its end line was wrong, run `docker kill` with the right name at once, in a second shell if the first is busy, then run the line again (not run). If nobody can, see [Before an ordinary update](docker.md#before-an-ordinary-update).

**AnythingLLM keeps settings inside the container** when no file is mounted at `/app/server/.env`: its login, provider API keys and other settings. Copy that file during the pause of the closing order or of an ordinary update, or after the stop where `AutoRemove` is `false`. Before you end the container, look with `ls -l` that the copy is there, because a copy that fails leaves an empty folder. In the folder that you made for the saved settings:

```bash
( umask 077 && mkdir ./app-env-of-REPLACE_WITH_CONTAINER_NAME && docker cp REPLACE_WITH_CONTAINER_NAME:/app/server/.env ./app-env-of-REPLACE_WITH_CONTAINER_NAME/env )
```

Its data is in `/app/server/storage`. If no volume or folder of yours is mounted there, the data is inside the container, and removing the container deletes it. The vendor's own `docker run` line publishes on every address (`-p 3001:3001`), so a closed proxy route does not close that port: take the closing order. That line also has `--rm`, so a stop deletes the container. Before you end a container with a mounted settings file, look whether the file holds the login: `sudo grep -c '^JWT_SECRET=[[:graph:]]..' REPLACE_WITH_YOUR_FILE` prints the number of such lines and no value. In single-user mode ask for `AUTH_TOKEN` in the same way. If a login is set and one of them gives `0`, its settings may be nowhere else, unless you gave them with `-e`. Then do not end the container before you have the login and the provider keys at hand to enter them anew; if others could reach it, leave it paused until then (not run). A settings file of yours that the vendor's lines mount can have mode `644`: if other accounts on the host could read it until now, revoke the provider API keys in it at their providers, and put new keys into a new container only. Before that new start, set the file's owner and mode with `sudo chown 1000:1000 REPLACE_WITH_YOUR_FILE && sudo chmod 0600 REPLACE_WITH_YOUR_FILE`. Keep your own two `-v` paths, because the `docker run` line of this guide names other places and would not find your data. Delete its `JWT_SECRET` line, make a new one with [the `JWT_SECRET` command](#anythingllm) with your path on the `f=` line, and set a new password after the start (only the new password was not run).

**After the closing order, look for what a stranger left** in an AnythingLLM that others could reach: users, workspaces, API keys and settings that you did not set (not run). End all sessions too: while no container uses the settings file, delete its `JWT_SECRET` line and make a new one with [the `JWT_SECRET` command](#anythingllm), with the whole path of the file that you mount on the `f=` line. Leave `JWT_SECRET` and `AUTH_TOKEN` out of the new start line, `own.env` and the Compose file, whatever their value: by this guide's reading a variable wins over the file, and the old secret or password would come back (run with empty variables only). Then set new passwords (not run for the passwords). In single-user mode do that at once after the start, with the proxy route closed: without an `AUTH_TOKEN` line in the file the server is open until then.


## AnythingLLM

**This guide does not yet cover how to change an existing container over to this start block with its data.** If you have one: read [A container that you already have](#a-container-that-you-already-have) first, for what to copy and when. Close it to others by [the closing order](docker.md#the-closing-order) if they could reach it, keep the container and its volume or folder, back up as the vendor's page says ([Docker: back up a volume](https://docs.docker.com/engine/storage/volumes/#back-up-a-volume); without a volume, copy its folders as the order says), and do not remove it. Such a backup does not hold the values given with `-e` or `--env-file`, lacks what is written after it, and can hold secrets: keep it private. The order ends the container, and one started with `--rm` is then deleted: make the copies first. You can start this block beside it with a new, empty volume. The commands of this section and of Verify name the container `anythingllm`, the volume `anythingllm`, the file `/etc/anythingllm.env` and the port `3001`. If one of them is already there (look with `docker ps -a` and `docker volume ls`, and with `ls -l` for a file), choose a new one and replace it in every one of these commands before you paste the first. Of a `-p` option change only the host's number, directly after `127.0.0.1:`. No proxy or tunnel may lead to the new port yet. Starting a new block beside an old container was not run.

**An AnythingLLM container without a volume holds its data inside: do not remove it.**

**If the old container is already gone and no settings file was mounted, its settings are gone with it.** Enter the provider API keys, the other settings and, in single-user mode, the password anew. Close the proxy route first. With a new, empty settings file a single-user server is open until you set the password, so set it at once after the start. In multi-user mode the accounts stay with the volume, but nobody can log in before the file has a `JWT_SECRET` line: add it with [the `JWT_SECRET` command](#anythingllm) before the start.

Create the settings file once, before the first start. It must exist, empty, owned by the image's UID 1000 and with mode `0600`:

```bash
sudo sh -c 'umask 077 && : >> /etc/anythingllm.env && chown 1000:1000 /etc/anythingllm.env && chmod 0600 /etc/anythingllm.env'
```

This guide's reasoning, with no cited source and not observed: on most Linux machines UID 1000 is the first login account, so the person who holds that account can read and change `/etc/anythingllm.env`, although the file lies in `/etc` with mode `0600`. The mode keeps out every other account except root, not that one. See who holds UID 1000 with `getent passwd 1000`, and run this only on a host where that account belongs to the operator alone. An empty answer means that no such account is known, or that a directory service did not answer.

Then start the container, and use this same line for every later container:

```bash
docker run -d --name anythingllm -p 127.0.0.1:3001:3001 \
  -v anythingllm:/app/server/storage \
  -v /etc/anythingllm.env:/app/server/.env \
  -e STORAGE_DIR=/app/server/storage \
  mintplexlabs/anythingllm:1.21.0
```

Keep it on loopback regardless of which mode you choose, and put the proxy's own TLS and login in front. Use the latest AnythingLLM release; that was `1.21.0` when checked in December 2026, by the mark on the vendor's release page. The line names a number because the moving tag `latest`, which an untagged line pulls, can point to something other than the newest release. If your container came from `latest` or from a line without a number, it may be newer than the release named here. Look up its version first, and do not open its data with an older one; what an older version does with that data was not tried. If you cannot tell the version, keep the old container until you can. The name `anythingllm` lets the later steps name the container.

**Never give `AUTH_TOKEN` or `JWT_SECRET` an empty value,** with `-e`, in a file for `--env-file`, or under `environment:` in a Compose file. An empty variable wins over the value in the settings file. In this guide's runs of 30 December 2026 (UTC) with 1.21.0, `-e JWT_SECRET=` and `-e AUTH_TOKEN=` each left a single-user server open: a request without a token got `200`. The server also wrote the settings file anew without that name.

Set the login directly after the first start, before other pages are opened in your browser and before a proxy route leads to the container; `127.0.0.1` alone does not replace the login.

**Reach it from another computer.** On a server, `127.0.0.1` is out of reach from outside. Do not open the port to all addresses for that. Run `ssh -L 3001:127.0.0.1:3001 YOUR_USER@YOUR_SERVER` on your computer, leave it open, and open `http://127.0.0.1:3001` in the browser there. This forwarding was not run.

Security features apply to the Docker deployment. Single-user mode offers an optional "Password Protect Instance" toggle: once set, anyone with that one password can use the instance, change any setting, and read every chat, so treat it as a screen door, not a real access-control boundary. Multi-user mode is the documented preferred setup: it adds Admin (full access including logs and analytics), Manager (all workspaces, no LLM/embedder/vector-database settings), and Default (only explicitly assigned workspaces) roles, each requiring its own login. Multi-user mode cannot be reverted to single-user once enabled, so decide before turning it on.

After every new container, an image update included, check on the server itself, before the proxy route is open again:

```bash
curl -q -sS --noproxy '*' http://127.0.0.1:3001/api/setup-complete | grep -oE '"(RequiresAuth|JWTSecret|MultiUserMode)":(true|false)'
curl -q -sS --noproxy '*' -o /dev/null -w '%{http_code}\n' http://127.0.0.1:3001/api/system/check-token
```

The second command is the check. It sends a request without a token to a protected route and must print `401`; `200` means the instance is open. The first command prints only three fields of a longer answer, so no other setting lands in your terminal. It should print `"JWTSecret":true` and either `"RequiresAuth":true` (single-user mode with a password) or `"MultiUserMode":true`. `RequiresAuth` alone says nothing either way: in the run of 29 December 2026 it was `false` on a closed multi-user instance and `true` on an open single-user one. Opening the page in a private browser window should show the login, not the workspaces; that was not tried.

What else you may see, by this guide's reading:

- **Nothing answers:** the second command prints `000`, and both print a curl error. The server is not up yet, the container has stopped or keeps restarting, or the port is wrong. Wait and repeat; if it stays so, read `docker ps -a` and `docker logs anythingllm`. If the log says `EACCES: permission denied, open '/app/server/.env'`, the app cannot read or write its settings file; see **If the settings file has a wrong owner** below.
- **Another service holds the port:** the first command prints none of the three fields. The second prints that service's code, which can be `401`.
- **The old container still answers** because the new one did not start: the fields and `401` can be right, but nothing is updated. `docker ps` must list `anythingllm` with the new version and a start a moment ago. Only directly after the message about the port, remove the new container with `docker rm -f anythingllm`. If you gave the new one another name, put that name there: `anythingllm` is then your old container. If the message says that the name is in use, remove nothing: that is your old container, so give the new one another name.
- **`401` with `"JWTSecret":false`:** in multi-user mode the instance is closed, but nobody can log in. First look for an empty `JWT_SECRET` variable with the command in the next point. If it prints that name, make the container anew without the variable, as **To make the container anew** below says, because it wins over the settings file. Before you stop or remove the container, look at `AutoRemove` and save its settings, as [Before an ordinary update](docker.md#before-an-ordinary-update) says (not run). Where no file is mounted at `/app/server/.env`, copy that file too, as said above (not run). In this guide's runs that was seen in single-user mode only. If the file has no usable `JWT_SECRET` line, add one with the `JWT_SECRET` command below, with the whole path of the file that you mount on the `f=` line, while no container uses the file.
- **`200`, although you have set a login:** `AUTH_TOKEN` or `JWT_SECRET` has no usable value. First look for an empty variable: `docker container inspect --format '{{range .Config.Env}}{{println .}}{{end}}' anythingllm | grep -E '^(AUTH_TOKEN|JWT_SECRET)=$'` prints the name of an empty one and no value. An error is no answer. If it prints a name, keep the route closed and make the container anew without that variable, as **To make the container anew** below says. Before you stop or remove the container, look at `AutoRemove` and save its settings, as [Before an ordinary update](docker.md#before-an-ordinary-update) says (not run). Where no file is mounted at `/app/server/.env`, copy that file too, as said above (not run). If others could reach it, take [the closing order](docker.md#the-closing-order) instead. The server may have taken the name out of the settings file by then, so set the password again, which writes both names, and repeat the check.
- **A proxy in between** cannot answer in the instance's place: `-q` keeps curl from reading `~/.curlrc`, and `--noproxy '*'` keeps it from using a proxy.

So the good result has four signs: the right fields, `401`, the new container in `docker ps`, and where the volume held workspaces before, they are listed. An empty list means, by this guide's reading, that the container uses another volume. Your data is still in the old volume as long as that volume was not deleted: delete no volume, and start again with the right one in the `docker run` line.

**To make the container anew,** for an update, an empty variable or an example `JWT_SECRET` (this order was not run):

- **If others could reach the container who should not,** take [the closing order](docker.md#the-closing-order) now, in place of ending it as told here. If nobody could, close the proxy route first. In both cases open the route again only when all four signs are there. If others could reach it, first do also what [the part above](#a-container-that-you-already-have) says for after the closing order: look for what a stranger left, end all sessions and set new passwords.
- **If its data lies only inside the container,** with no volume or folder of yours at `/app/server/storage`, go no further: this guide does not yet cover that. Keep the container and leave the route closed.
- **If no file is mounted at `/app/server/.env`,** copy that file out before you end the container, as said above. A new container without it stands open in single-user mode. Give the copy the owner and mode named above, and mount it.
- **End the old one, and do not remove it.** Started by hand or by Compose, end it as [Before an ordinary update](docker.md#before-an-ordinary-update) says: that part tells `--rm` from the rest, saves the settings and takes the restart policy away. If a service, timer, path, socket, cron job or update tool starts it, take [the closing order](docker.md#the-closing-order), also if nobody could reach it. Only if nobody could reach it, leave out the revoking.
- **Under Compose,** take the whole service out of its file, as said at the top, and start the new one as told below. If the file is to make the new container instead, take the wrong variable out, mount the settings file at `/app/server/.env` and publish only `127.0.0.1:3001:3001`. The next `up` with the changed file then replaces the container, so have the copies first, and start no second one with `docker run`.
- **Make a backup of the volume or folder before a newer version opens it.**
- **Start the new one** with the `docker run` line above, for an update with the new version number, under a new name, with the same volume or folder and the same settings file, and without the wrong variable. Use the new name in every later command. Never let two containers run on one volume at the same time.
- **Settings that you gave with `-e` or in a Compose file** may not be in the settings file. Compare the old line or file with the new line, and add what is missing, but not the wrong variable and not an open port. If others could reach the old container, leave out `JWT_SECRET` and `AUTH_TOKEN` too, whatever their value, as [the part above](#a-container-that-you-already-have) says.

**If the settings file has a wrong owner, the app is down, not open.** In runs of 30 December 2026, 1.21.0 did not start with a mounted settings file that user 1000 could not read, nor with one that it could read but not write. Nothing answered, so the check prints `000`. Close the proxy route. If other accounts could read the file until now, revoke the provider API keys in it first. See who holds UID 1000 as said above, and give the file to the app with `sudo chown 1000:1000 /etc/anythingllm.env && sudo chmod 0600 /etc/anythingllm.env`, or with your own path. Then look at `docker ps -a`. If the container has stopped, `docker start anythingllm` starts it again, but only one that this guide's `docker run` line made on `127.0.0.1`, and never one that the closing order ended. Then look for the four signs. This repair was not run.

**Revoke the provider API keys first, if a stranger could have used them.** That is so only if others could reach that container, by its port or by a proxy route without a login of its own. Then first pause the container with `docker pause`, or close the way in to the host, and revoke the keys at their providers at once, before any other step with a container. Put the new ones in last, into the new container only:

- **A published `JWT_SECRET`,** such as the one below: revoke. By this guide's reading, whoever knows the text can make a session token, and could so use the keys through the chat.
- **No usable `JWT_SECRET` or `AUTH_TOKEN`, in single-user mode:** revoke. The server asked no login, so anyone who reached it could use the keys through the chat.
- **The same in multi-user mode:** this gives no reason to revoke. Without a `JWT_SECRET` no login works there, and the server does not look at `AUTH_TOKEN`.

Nothing here says that somebody has used a key. Whether a stranger could also read one in the app was not looked at.


**The `JWT_SECRET` of the vendor's Compose example is public.** That example sets a fixed text, "make this a large list of random numbers and letters 20+" (line 107 of its page). The server accepts every session token that is signed with its `JWT_SECRET` (`server/utils/http/index.js` lines 60 to 65). So whoever knows the text can make one, by this guide's reading; no token was forged here. Turning multi-user mode on keeps a secret that is already set (`server/endpoints/system.js` line 725).

- **In a Compose file or an `-e` option:** if others could reach that container, take [the closing order](docker.md#the-closing-order) first, and look for what a stranger left, as said above. If nobody could who should not, see [Before an ordinary update](docker.md#before-an-ordinary-update). Leave the example out of the new line and out of the settings file. Put the whole path of the settings file that you mount, such as the copy that you made of it, on the `f=` line, and run the `JWT_SECRET` command below before the start. For the rest go by **To make the container anew** above.
- **In a settings file that you already mount:** if others could reach the container, take [the closing order](docker.md#the-closing-order), and directly after the pause revoke the provider API keys, as said above. If nobody could who should not, save its settings and end it as **To make the container anew** above says. Put the whole path of your own file on the `f=` line first. Then run the `JWT_SECRET` command, which replaces the example by a new value, and start a new container under a new name with the same volume and file, and use that name in every later command. The command refuses a file that does not belong to user 1000, and says what to do then.
- **What it does to logins:** every user logs in again, with the old password. In the run a new `JWT_SECRET` had that effect; the secret before it was not the example.

The command knows the example, and the one in the vendor's `.env.example`, by a part of its text. It does not find another text that you took from somewhere else.

In multi-user mode a settings file without a `JWT_SECRET` lets nobody log in: in the run a login ended in status 500. Add the line with this command before the start, with the proxy route closed:

```bash
sudo sh -c '
  f=/etc/anythingllm.env
  [ "$(command -v printf)" = printf ] || { echo "printf is not built into this sh; nothing written"; exit 2; }
  for x in "$f".??????????/env; do
    [ ! -e "$x" ] || { echo "an earlier run left the whole new file as $x: do first what the guide says about it; nothing written"; exit 2; }
  done
  [ -f "$f" ] || { echo "$f is missing: make it with the file command first; nothing written"; exit 2; }
  o=$(stat -L -c "%u %g" "$f") || { echo "the owner of $f could not be read; nothing changed"; exit 3; }
  echo "$f belongs to user ${o% *} and group ${o#* }"   # the group is only shown: the app reads the file as its owner
  [ "${o% *}" = 1000 ] || { echo "the app runs as user 1000, and does not start when it cannot read and write this file; nothing changed. Give the file to that user with: sudo chown 1000:1000 $f   and run this again"; exit 2; }
  # n counts the JWT_SECRET lines, e those with an example value that the vendor publishes
  p="^JWT_SECRET=.*(make this a large list of random|my-random-string-for-seeding)"
  n=$(grep -ac "^JWT_SECRET=" "$f")
  e=$(grep -Eac "$p" "$f")
  case "$n:$e" in :*|*:|*[!0123456789:]*) echo "$f could not be read; nothing written"; exit 3 ;; esac
  [ "$n" -eq "$e" ] || { echo "the file already holds a JWT_SECRET line that is no example known here; nothing written. A line with nothing behind its = sign is no secret: delete it and run this again"; exit 2; }
  if [ "$e" -gt 0 ] && [ -L "$f" ]; then echo "$f is a symlink, so its example JWT_SECRET cannot be replaced here; nothing written"; exit 2; fi
  case "$e:$f" in 0:*|*:/*) ;; *) echo "the f= line needs the whole path of the file, from the first / on; nothing written"; exit 2 ;; esac
  set -- "$(od -An -N32 -tx1 /dev/urandom | tr -d " \n")"
  case "$1" in *[!0123456789abcdef]*) set -- "" ;; esac
  [ "${#1}" -eq 64 ] || { echo "no random value was made; nothing written"; exit 3; }
  # only now, after every look, is the file touched: a refusal above leaves its mode as it was
  chmod 0600 "$f" || { echo "the mode of $f could not be set to 600; nothing written"; exit 2; }
  if [ "$e" -gt 0 ]; then   # make the new file in a directory beside the old one, so that the move is a rename in one file system
    umask 077
    d=$(mktemp -d "$f.XXXXXXXXXX") || { echo "no private directory could be made beside $f; nothing written"; exit 3; }
    case "$d" in "$f".??????????) ;; *) echo "mktemp named no usable directory; nothing written"; exit 3 ;; esac
    # work inside it: the folder around it may belong to another account
    { cd "$d" && [ -O . ]; } || { echo "the new directory $d could not be used; nothing written: remove it by hand"; exit 3; }
    { cat "$f" > old && { grep -Eav "$p" old > part || [ "$?" -eq 1 ]; } && printf "JWT_SECRET=\047%s\047\n" "$1" >> part &&
      chown "$(stat -c "%u:%g" "$f")" part && chmod "$(stat -c "%a" "$f")" part && ln part env; } || {   # env appears only when it is whole
      rm -f old part env
      { cd / && rmdir "$d"; } || echo "$d is left: remove it by hand"
      echo "the new file could not be made; nothing was put in place of $f, which still needs a new JWT_SECRET"; exit 3; }
    mv -f env "$f" || {
      if cmp -s old "$f"; then echo "the move failed; $f was compared: it has not changed and still holds the example JWT_SECRET"
      else echo "the move failed, and $f is not the old file any more or could not be compared: start no container with it"; fi
      rm -f old part
      echo "the whole new file is $d/env, which only root can open: do what the guide says about it"; exit 3; }
    rm -f old part
    { cd / && rmdir "$d"; } || echo "$d is left: remove it by hand"
    echo "the example JWT_SECRET of the vendor was replaced by a new value, which was not shown"
    exit 0
  fi
  [ -z "$(tail -c 1 "$f")" ] || printf "\n" >> "$f" || { echo "the write failed; look at the file before any start"; exit 3; }
  printf "JWT_SECRET=\047%s\047\n" "$1" >> "$f" || { echo "the write failed; look at the file before any start"; exit 3; }
  echo "one JWT_SECRET line added; its value was not shown"
'
```

The command adds one line to the file, `JWT_SECRET=` and then 64 random hexadecimal digits between single quotes; the run found the added line in that form. It makes the value itself from `/dev/urandom` and passes it only through the shell's positional parameters and its built-in `printf`, so by this guide's reading the value is on no command line (the run read no process arguments), and it prints a note, never the value. It stops with status 2 and changes nothing, the mode included, in these cases: `printf` is not built into that `sh`, an earlier run left a new file, the file is missing or does not belong to user 1000, or its mode cannot be set. The same holds when the file already has a `JWT_SECRET` line that is not an example of the vendor, and when an example stands in a symlink or in a file without its whole path on the `f=` line. It ends with status 3 when the owner or the file could not be read, no value of 64 such digits was made, or a write or the move failed.

**If it refuses because of the owner,** run the `sudo chown 1000:1000` line that it prints, and then the command again. The app runs as user 1000, and in the run described below 1.21.0 did not start with a settings file that it could not read or write. The command prints the group too, but does not refuse for it: with owner 1000, another group and mode `600` the app started. See first who holds UID 1000 on the host, as the text after the file command says, because that account can then read the file. Do not open the file to other accounts instead: it holds your keys.

If an example stands beside another `JWT_SECRET` line, delete the example line by hand. If the line that it refuses for is empty, delete that one: the server has no secret with it. The command reads this file alone. It looks neither at `AUTH_TOKEN` nor at the variables of a container, where an empty `JWT_SECRET` would win over the new line. After its looks the command sets the mode to `600`. Without a `JWT_SECRET` line it then appends with `>>`, which leaves the owner, the group and every other line of the file as they are; a last line without a line end gets one first.

If the file holds only an example of the vendor, the command replaces it. It makes the whole new file in a private directory beside the old one, with the same owner and group and mode `600`, and then moves it into place. The directory has the name of the file, a dot and ten more characters. So both are in one file system, and the move is a rename, which leaves no half-written file. Run it only while no container uses the file, because a running one goes on with the old file.

**If the move failed or the command was broken off,** that directory can stay behind with your settings in it. Look into it with `sudo ls -A REPLACE_WITH_DIRECTORY`:

- **It holds no `env`:** the new file was not finished, or it is already in place. Remove the directory, and run the command again.
- **It holds an `env`:** this is the whole new file, and the command refuses to run while it is there. Move it with `sudo mv -f REPLACE_WITH_DIRECTORY/env /etc/anythingllm.env`, or to your own path from the `f=` line, and remove the directory. If a container has used the old file since then, remove the directory instead and run the command again.
- **Never make a new, empty settings file in between:** if the old file is gone or cut short, `env` holds the only copy of your settings on the host.

Then start the container with the `docker run` line above and look for the four signs of the good result; the old accounts log in with their old passwords. Every user logs in again: in the run a session token issued before the new `JWT_SECRET` was answered with `401`. The run added the line to a file that still held the other settings, not to a new, empty one.

**What was run.** On 29 December 2026 the file command, the `docker run` line, the two check commands and the `JWT_SECRET` command of this section were run with AnythingLLM 1.21.0 and Docker Engine 28.0.4 on Ubuntu 24.04. They were run as they were printed then. So the sentence on the shipped form at the top of this guide does not hold for these commands. A script sent its requests straight to the server's API, and no proxy stood in front.



**The `JWT_SECRET` command changed after that run.** In its form of 29 December 2026 it ran as root on a settings file with no such line, with the vendor's Compose example, with an own value and with an empty line. It added or replaced the line in the first two, and 1.21.0 started with that file answered a request without a token with `401`. It refused the last two with 2 and changed nothing.


**The `JWT_SECRET` command has changed again since then.** On 30 December 2026 a form that asked for the owner `1000:1000` ran as root on a runner, twice with the same result:

- **Owner `1000:1000`, mode `600` or `644`:** it added the line or replaced the example, and the file had mode `600` after it.
- **Another user or group:** it refused with 2 and left the file as it was, a symlink to a file of root included.
- **An own value in a file of mode `644`:** it refused with 2, but had already set the mode to `600`.

The form printed above asks for the user alone, shows the group, and sets the mode only after its looks. On 31 December 2026 (UTC) it ran as an ordinary account on made-up files, with `stat`, `sudo`, `rm` and `rmdir` stubbed. With user 1000 it added or replaced the line, whatever the group. Each refusal with 2 left the content and the mode as they were. In runs of 30 December 2026 it ran as root on a runner, twice with the same results. With owner user 1000 it added or replaced the line and kept the group. For another user, for an own or an empty value and for a file that cannot be changed it ended with 2 and left the content and the mode as they were. AnythingLLM 1.21.0 started with a `1000:0` file that it wrote, and a request without a token got `401`.

**A settings file that the app cannot read or write stops the start.** In the same two runs of 30 December 2026, 1.21.0 got a mounted settings file with other owners. With `0:0` and mode `600` or `644`, and with `0:1000` and mode `640`, it did not start: nothing answered, and its log held `EACCES: permission denied, open '/app/server/.env'`. With `1000:1000` or `1000:0` and mode `600` it started, and a request without a token got `401`.

- **First use:** the file command printed nothing and made an empty file with owner `1000:1000` and mode `600`. Before the login was set, a request without a token was answered with `200`. After the instance password was set through the API, the check printed `"RequiresAuth":true`, `"JWTSecret":true`, `"MultiUserMode":false` and `401`.
- **The `JWT_SECRET` command, in both modes:** it ended with status 0 on a file whose last line had no line end. The earlier lines stayed whole, one line was added, and owner and mode stayed `1000:1000` and `600`. A second try ended with status 2 and changed nothing. After the new start the check printed `"JWTSecret":true` and `401`, and the old login worked.
- **Not run in the runs of 29 December 2026:** SSH port forwarding, the browser pages, rootless Docker, user-namespace remapping, SELinux and a proxy in front. Also not run: a backup, an older version's volume, a wrong volume, a port still taken, and a new, empty settings file on the volume of an old single-user instance. The run read no process arguments, so what this guide says about values on a command line rests on reading the commands.

The rest of this section is the background to those steps.

`STORAGE_DIR` is required. In the run the image, started without it, warned that the "STORAGE_DIR environment variable is not set" and exited. The image's entrypoint says the missing variable "will result in data loss on container restart since the application will not have a persistent storage location". The path and the variable are the vendor's: its `docker run` lines pass `-e STORAGE_DIR="/app/server/storage"`, and its Compose example mounts a named volume at `/app/server/storage`. In the run a workspace made in the old container was still listed by the new container on the same volume, `anythingllm`. Reuse the same volume and the same settings file whenever you replace the container (an upgrade starts a fresh one). The vendor says of its storage mount that "All your data and progress will persist between container rebuilds or pulls from Docker Hub". This guide's inference, not observed: without the volume the storage directory belongs to the container, and what the app keeps there is lost when the container is removed.

The login does not live in that volume. The vendor's `.env.example` calls `AUTH_TOKEN` "the password to your application if remote hosting" and says `JWT_SECRET` is "Only needed if AUTH_TOKEN is set". At v1.21.0, setting the instance password in the app sets `AUTH_TOKEN` and a new random `JWT_SECRET` in the server's environment (`server/endpoints/system.js` lines 667 to 673). The server then rewrites `/app/server/.env` with every setting it manages, these two and the provider API keys included (`server/utils/helpers/updateENV.js` lines 1620 and 1646 to 1784). At start the entrypoint changes to `/app/server` (lines 19 to 23) and the server loads `.env` there through `dotenv` (`server/index.js` lines 1 to 3). That file is inside the container, not in the storage volume. In single-user mode the server's request check lets every request through when `AUTH_TOKEN` or `JWT_SECRET` is unset or empty (`server/utils/middleware/validatedRequest.js` lines 16 to 24).

**A container made anew without that file stands open and says nothing.** In the run the instance password was set in a container without a settings file. That container was removed, and a new one was started on the same volume, again without the file. A request without a token to a protected route, `/api/system/check-token`, was answered with `401` before the new container and with `200` after it. Nothing tells you: the requests simply pass. An image update IS a new container, and so is every `docker rm` followed by `docker run`. So the settings file must be kept on the host and mounted, as the vendor's own `docker run` lines do with `touch` and a second `-v` (lines 55 to 63).

The image runs as UID 1000 (`docker/Dockerfile` lines 5 to 6, 117 to 118 and 178), and the app must be able to write the file, so the file belongs to that UID. Create it before the first start: when the path named on the left of `-v` does not exist, Docker makes a directory there. In the run it did so for a missing file; no source cited here documents that behaviour. This guide's inference, not observed: the app can neither load nor write such a directory. Whether the server starts with it was not looked at. With a file that user 1000 could not read and write it did not start. In the run, with a directory in the file's place, the file command failed and the `JWT_SECRET` command called the file missing; each ended with status 2. Before you stop or remove the container, look at `AutoRemove` and save its settings, as [Before an ordinary update](docker.md#before-an-ordinary-update) says (not run). Remove the container first, then the directory with `sudo rmdir /etc/anythingllm.env`, which removes only an empty one, and make the file. The `>>` in the command creates the file only when it is missing and never empties a file that already holds settings. The app writes the password and the signing secret into the file itself, so by this guide's reading neither is on a command line. Back the file up together with the volume, and treat it as a secret: it holds the provider API keys too. The vendor's `.env.example` also names `SIG_KEY` and `SIG_SALT` (lines 5 to 6). What in the volume depends on them is not established. A copied file keeps every line of the old one, these two included if they are there; a new file does not.

Multi-user mode, which this guide recommends, keeps its state in two places. At v1.21.0 the mode is a system setting record named `multi_user_mode` (`server/models/systemSettings.js` lines 770 to 773), and turning it on creates the first account as a user record (`server/endpoints/system.js` lines 697 to 714). The vendor's build steps create an empty SQLite database file, `server/storage/anythingllm.db` (line 290 of its Docker page). In the run the mode was switched on with one account. A new container on the same volume, with a copy of the settings file, still reported `"MultiUserMode":true` and accepted the old account. This guide's inference from both: the mode and the accounts stay with the volume. Turning the mode on also writes `JWT_SECRET` to `.env`, the existing value or a new random one (lines 723 to 728), and every session token is signed and verified with it (`server/utils/http/index.js` lines 25 to 29 and 60 to 65).

What a missing or a new `JWT_SECRET` does in multi-user mode was tried in the run, and the result matched the code. With the `JWT_SECRET` line taken out of the file and a new container started, `/api/setup-complete` reported `"JWTSecret":false`, a request without a token was refused with `401`, and a correct login ended in status 500. By the code, `makeJWT` throws "Cannot create JWT as JWT_SECRET is unset." (`server/utils/http/index.js` lines 25 to 29); the login route calls it and answers with 500 (`server/endpoints/system.js` lines 309 to 312 and 366 to 369). By the code a token issued earlier is refused with 401 too (`validatedRequest.js` lines 67 to 84); that was not tried while the secret was missing. So in multi-user mode a container made anew without its `JWT_SECRET` is closed to everyone, administrators included, not open. The server set no new secret at that start, as the `false` shows. With a new `JWT_SECRET` line from the command above and a new container started, the old account logged in again. A token issued under the old secret was refused with 401, so every user logs in again.

Single-user mode has one more trap. In single-user mode AnythingLLM asks for the login only when both AUTH_TOKEN and JWT_SECRET are set; with either one missing, its protected routes answer without one, although setup-complete can still report RequiresAuth true (seen in the run, with JWT_SECRET missing). There, with the `JWT_SECRET` line taken out of the file, `/api/setup-complete` reported `"RequiresAuth":true` and `"JWTSecret":false`. A request without a token to the protected route was answered with 200, and a login with the password ended in status 500. `RequiresAuth` reads `AUTH_TOKEN` alone (`server/models/systemSettings.js` lines 476 to 478). A later run gave each of the two an empty variable, with both values in the settings file: a request without a token got 200 each time. With the empty `AUTH_TOKEN`, `RequiresAuth` was `false` and `JWTSecret` was `true`. With `AUTH_TOKEN` alone missing, that run gave `200` without a token too. The source has the same check (`validatedRequest.js` lines 16 to 24), and advisory GHSA-24qj-pw4h-3jmm reports it for 1.11.1. Set both, or let the app write both, and never remove the `JWT_SECRET` line from the file. With a new `JWT_SECRET` in the file the instance was closed again in the run: 401 without a token, 401 for a token issued under the old secret, and the old password logged in. Multi-user mode is this guide's recommendation, and in the run it stayed closed with `JWT_SECRET` missing.

AnythingLLM 1.21.0 accepts requests from any web origin: its server sets `cors({ origin: true })` (`server/index.js` line 69). Advisory GHSA-24qj-pw4h-3jmm reports that setting for 1.11.1, and its record lists no fixed version. The record is marked "Disputed Severity"; its update of 12 March 2026 says that Chromium-based browsers block such requests, while Firefox 148 did not. So a page open in your browser may reach an instance on loopback that has no login. The word is "may" because the run did not try it from a browser.

The advisories GHSA-47vr-w3vm-69ch (password recovery) and GHSA-xmj6-g32r-fc5q (file exports) concern routes used before a login; the vendor lists no fixed version for either. The second record shows its route in `server/endpoints/system.js`; at v1.21.0 that file holds no `data-exports` text, and whether the route moved to another file was not read. Whether 1.21.0 still has the first is not known to us. The measure is the one this guide already gives: a proxy with its own login in front and the port on loopback.

The vendor's lines also add `--cap-add SYS_ADMIN`; the line above leaves it out. The vendor's `.env.example` ties that capability to the built-in Puppeteer Chromium: it offers `ANYTHINGLLM_CHROMIUM_ARGS="--no-sandbox,--disable-setuid-sandbox"` for Linux hosts running AnythingLLM via Docker that "do not want to use the --cap-add=SYS_ADMIN docker argument". This guide's inference, not observed: the capability serves that browser's sandbox, not the server's start. In the run the `docker run` line above added no capability, and the server started, answered and accepted the login. Not established here: whether the built-in browser works without the capability.

## LobeChat

**Urgent correction, 2026-12-30: if you started LobeChat with the block that this guide used to give, up to release 1.1.9, it runs without a login. Take these four steps now, in this order.**

1. **Pause every LobeChat container, then at once revoke each provider key that you gave it.** Run `docker pause REPLACE_WITH_CONTAINER`. If the pause does not hold, or if a timer, path, cron job or update tool can start the app, do next what the points under **Pause it** in [the closing order](docker.md#the-closing-order) say: such a job can make the app anew with its old key. Then revoke at the provider. Do not make a new one yet.
2. **Close the app** with [the closing order](docker.md#the-closing-order), all its points and the paragraph after them, for every LobeChat container. Each one is paused by step 1: `docker pause REPLACE_WITH_CONTAINER`. The app then answers nobody, and nothing is deleted. Do not use `docker stop`, and do not turn off its service before the end: in our runs both let the paused app answer again. A timer, path, cron job or update tool is off since step 1 (not run with LobeChat). A service or a socket waits for the end line of the order. `KEY_VAULTS_SECRET` may be only in the container, so save the settings as the order says before you end it. The block of release 1.1.9 mounted no folder and used no database. So by this guide's reading there is nothing to copy under **Copy out the data you need** in the order, unless you added a mount or a database. The chats are in the browser of each user: tell your users now not to clear the browser data for this address. Do not unpause or start it again for the chats: this guide has no tested way to get them out after the pause.
3. **Look at the provider's usage and bills** for calls that are not yours.
4. **Start again only with a new container, never with the old one,** which keeps the old key and has no login.
   - **First the proxy:** put a proxy with a login of its own in front, with no shared or default password ([fronting-auth.md](fronting-auth.md)). The login must cover every path, not only the page. Let in only people whom you would trust with the provider key. Until the look below has passed, let it serve only your own IP address.
   - **Then the new container of this section:** make `secrets.env` and `db.env` with the blocks below, for a new, empty database, and start it with the launch block. If an old `secrets.env` or `db.env` is there, move it aside first and keep it. If the old container has a name or a port that the new one needs, the closing order has renamed it, and its kill has freed the port.
   - **Its login:** the launch block below starts another image, `lobehub/lobehub:2.3.12`, which has a login for each person and allows Google sign-in only. The check block does not test the login, and no sign-in with Google was run. So keep your proxy's own login in front. On 31 December 2026 (UTC), twice, the launch and check blocks also ran after the closing order in its earlier form on 1.143.3 without a database, with new secrets and a `--network` line added: the check block gave `pass:`, and port 3210 did not answer another network namespace over IPv4 or IPv6.
   - **The new provider key:** put it in a file that only you can read, and give it to the new container alone, with an `--env-file` line of its own in the launch block (not run). Old files and copies still hold the old key. The new container needs none of the old provider keys.
   - **The other secrets:** whether they could be taken was not tested. To be safe, make a new `KEY_VAULTS_SECRET`, replace the credentials stored under the old one at their providers, and enter them again. What the old one encrypted needs the old one to be read (not run). Replace the other secrets too.
   - **Look at the way in:** keep port 3210 on `127.0.0.1` only; other accounts on the host can still reach it there. While the proxy serves the site to your own IP address only, ask from another computer behind that address, without signing in, for the page and for another path: your proxy must ask for its login both times. If it does not, close the way in again. Ask once more from elsewhere, directly after you have opened the way in for everyone.

**Why:** the block started the `lobehub/lobe-chat` image, `1.143.3` when checked on 2026-12-30, and set `AUTH_SSO_PROVIDERS` and `AUTH_ALLOWED_EMAILS`. By this guide's reading of its source code, this image does not read these settings. A search of the source code at v1.143.3 for the two whole names found neither. The files inside the image were not searched. In the run below it asked for no login. With a provider key in the container, a request without a login could use the key, and may have obtained it. Setting the NextAuth variables when the container starts, `NEXT_PUBLIC_ENABLE_NEXT_AUTH` among them, did not change that.

**If you gave the container no provider key:** the block itself passed none. No run was made without a provider key. The app is still open to anyone who reaches it, so step 1 without the revoking, and steps 2 and 4, hold for you too.

**`ACCESS_CODE` is not enough.** In one of the two runs with it, a request without a login and without the code could still use the server's key. In both of those runs a plain request without the code got `401`, so a `401` does not show that the key is safe. It is not a login for each person, and it does not replace your proxy's own login.

**What was run with the old block.** On 30 December 2026, on a throwaway Ubuntu 24.04 runner with Docker Engine 28.0.4, the start block of release 1.1.9 started `lobehub/lobe-chat` with made-up values. The untagged image and tag `1.143.3` had the same digest, `sha256:b2d2454525523d9f0a19c79661f83ec45f13363dbadd5c1180887e77af35d872`. Added to the block were a made-up provider key, the address of a stand-in for the provider, a container name and a Docker network. The block ran five times: untagged, at `1.143.3`, and at `1.143.3` with `ACCESS_CODE`, with NextAuth settings, and with both. Each time the same set of requests went to the container, and none of them came from a signed-in user.

Further runs that day (GitHub `ubuntu-24.04`, Docker Engine 28.0.4) showed that `docker stop` on a paused `--rm` container, and turning a systemd unit off while it was paused, let the app answer again. The commands of the order in its earlier form then ran, in its order, in 12 cases, with a short `docker container inspect` command in place of the saving block. In the three cases with 20 seconds between the kill and turning the systemd unit off, the app came back and answered until a further `docker kill`. In the other nine no request was answered from the pause on, also a minute later and after a restart of Docker. `docker kill` gives no clean shutdown, and no database was tried in these LobeChat runs. [The list in docker.md](docker.md#what-was-run) names the cases, two more with AnythingLLM, and the runs with a database on other apps.

Not run with the old block: another release of the image, a browser, a sign-in, a proxy in front, a real provider, and whether other secrets in the container could be taken. Not run of the order: an update tool, another service manager than systemd, a request from another machine, a wrong name on the one line, and the second round when the app came back. Not run of it with LobeChat: a named volume or a folder of the host, a look after two minutes, several containers at once, and opening the copy in a second container. If your image is another release, take the four steps too.

**This guide does not yet cover how to change an existing container over to this start block with its data.** If you have one: read [A container that you already have](#a-container-that-you-already-have) and the paragraphs after this one first. Close it to others by [the closing order](docker.md#the-closing-order) if they could reach it, keep the container and its volume or folder, back up as the vendor's page says ([PostgreSQL: SQL dump](https://www.postgresql.org/docs/current/backup-dump.html)), and do not remove it. Such a backup does not hold the values given with `-e` or `--env-file`, lacks what is written after it, and can hold secrets: keep it private. The order ends the container, and one started with `--rm` is then deleted: make the copies first. You can start this block beside it with a new, empty database. The commands of this section and of Verify name the container `lobechat`, the files `secrets.env` and `db.env` in `~/.config/lobechat` and the port `3210`. If one of them is already there (look with `docker ps -a` and `docker volume ls`, and with `ls -l` for a file), choose a new one and replace it in every one of these commands before you paste the first. Of a `-p` option change only the host's number, directly after `127.0.0.1:`. Leave `3210/tcp` in the check block and the port in `INTERNAL_APP_URL` as they are: they mean the port inside the container. No proxy or tunnel may lead to the new port yet. Starting a new block beside an old container was not run.

If you followed this guide before, your key is in `~/.config/lobechat/secrets.env` or, from its first form, in the container alone. Keep that file or container, and keep it private. Move it, and a `db.env` beside it, aside under other names before you make new ones. A `KEY_VAULTS_SECRET` that was given with `-e` is stored in that container alone. Once the container is removed, the provider keys that LobeChat stored stay unreadable, in a backup of the database too.

**If the old container had no `DATABASE_URL`,** its chats are in the browser of each user. If nobody could reach it who should not, have every user save the chats that they need before any pause or stop. This guide has no tested way to get them out after it.

`KEY_VAULTS_SECRET` is the key that encrypts stored provider credentials (AES-GCM); generate it with `openssl rand -base64 32`, and once set, never change it, or previously encrypted data becomes unreadable. LobeHub's own basic-variables page at v2.3.12 describes it loosely as "a password to access the LobeHub service", but its own warning on the same entry says the key is used to encrypt sensitive data: treat it as the encryption key, not the deployment's login gate. At v2.3.12 it also serves as an internal credential of the server (`startServer.js`); its reach from outside is not established, so keep it as secret as a password. Real per-user login comes from LobeChat's Better Auth service: `AUTH_SECRET` (required, generated the same way) encrypts session tokens, and `AUTH_SSO_PROVIDERS` lists enabled SSO providers (for example `google,github,microsoft`) alongside the matching provider credentials each one needs (for example `AUTH_GOOGLE_ID`/`AUTH_GOOGLE_SECRET`). LobeChat's Better Auth service also takes `AUTH_DISABLE_EMAIL_PASSWORD=1`, which forces SSO-only login, hiding the password form entirely. `AUTH_ALLOWED_EMAILS` restricts registration to specific addresses or domains, but it defaults to empty, which allows every email through, so set it explicitly rather than relying on federation alone to gate access. LobeHub's v2.3.10 release notes say that from that release SSO sign-ins link to existing accounts only by verified email, and the SSO-only and email allowlist settings apply across email flows. The notes do not say which email flows those settings missed before v2.3.10, and no source this guide cites does. This guide's unverified inference, which no cited source shows, is that on an earlier release neither setting alone should be trusted to gate every way in, so its own advice, not the notes', is to run no release before v2.3.10. At v2.3.12, `AUTH_TRUSTED_SSO_PROVIDERS`, unset by default, lists SSO providers whose sign-ins may be linked to an existing account with the same email even when the provider does not report that email as verified. Leave it unset unless you operate the provider yourself and it guarantees that every user owns their email address, as LobeHub's own entry advises.

This guide pins LobeHub v2.3.12 (published 26 December 2026, checked in December 2026); a later release of the same line is meant too. Its release notes say that the app now runs on a Hono server and that Next.js is removed. At that tag the image still listens on port 3210 (`Dockerfile` lines 187 to 188 and 401), and the authentication page still lists every `AUTH_` variable that this guide sets. **Back up the database before you move an existing deployment to this release:** the notes say that the migrations `0250` to `0261` run on startup, and ask for a backup first. Each backup of this section counts only with status 0 and a file that is not empty. They also say that `0261` blocks writes to the table `message_plugins` while it builds two indexes. For a large database they advise to create those indexes with `CREATE INDEX CONCURRENTLY` first (PR 25717); that was not tried here. If you have an old container, what is said above about it holds: do not remove it. The two variable pages, the `Dockerfile`, the start scripts and the files that check and sign tokens (`jwt.ts`, `tokenKeys.ts`, `issueToken.ts` and `internalJwt.ts`) were read at v2.3.12.

**To update a LobeChat that the launch block below started,** take this order (not run). Never let two LobeChat containers use one database: a new release changes it at its start.

1. Close the proxy route, and back up the database. If others could reach the old container who should not, pause it before that, as [the closing order](docker.md#the-closing-order) says. **If passwords were on without `AUTH_EMAIL_VERIFICATION=1`,** step 4 needs a working mail server, as the point **Password** below says. Without one, people whose address was never confirmed cannot sign in with their password after the update, and Google may refuse them too (not run). So if you have none and nobody could reach the old container who should not, stop here: keep it running, and open the route again only behind a login at your proxy (not run). If others could reach it, go on with steps 2 and 3, but take step 4 only when the mail server works.
2. End the old container: by that order if others could reach it, else as [Before an ordinary update](docker.md#before-an-ordinary-update) says. Do not remove it, and do not start it again on this database.
3. Only then, if others could reach the old one, put a new value from `openssl rand -base64 32` in the `AUTH_SECRET` line of `secrets.env`. By this guide's inference, sessions made with the old value then end (not run).
4. Change the version in the launch block and in the check block. Add again each line that you had added to the launch block, but none that opened a port to others. With passwords on, use both lines that the point **Password** below names, and its mail server settings. Then start the new one. If the old one still has the name `lobechat`, give the new one another name, in the check block too.
5. If it gives no `pass:`, keep the route closed and go through the points under the check block. If none of them helps, stop the new one with `docker stop`, restore the backup into a new, empty database, and put that address in `db.env`, as the text under its block says. Then start the old version on that database, as a new container with another name and with the old version in both blocks (not run).
6. Open the route again only after `pass:`. If others could reach the old one, `pass:` is not enough, because it does not test the login. Ask each person whether they made their account, and look for accounts, passkeys and API keys that you do not know. This guide found no step with which an operator deletes such an account, so the login at your proxy is the real stop. This takes the place only of the closing order's words that unknown users must be gone. Open the route only behind such a login, on every path, and keep it closed for each account that you do not know or that its person did not make (not run). If a known account holds a passkey or an API key that its person did not make, first have that person delete it, while your proxy, behind its login, serves only their own IP address. If LobeChat shows no way to delete it, keep the login closed for that account and for everyone who could have made it (not run).

`JWKS_KEY` is a fourth secret: LobeHub's authentication page lists it as required at both v2.2.16 and v2.3.12, as a JWKS JSON string holding an RS256 RSA key pair that signs OIDC tokens and internal service call tokens. The v2.2.18 release notes tell Docker Compose deployments to set a deployment-specific `JWKS_KEY` and not to keep the old example signing key. The same note also requires a public-only `JWKS_PUBLIC_KEY`, a `GATEWAY_SERVICE_TOKEN` and a browser-reachable `AGENT_GATEWAY_URL` for Compose's server-side Gateway Mode, and says chats fall back to browser execution when they are missing. This guide does not cover Gateway Mode, so those settings are outside its four secrets and its `docker run` deployment. Generate one key for each deployment, keep its JSON on one line, never reuse an example value, and keep it as secret as the others below.

**Make the key with the vendor's own script, `scripts/generate-oidc-jwk.mjs` at tag v2.3.12.** The `JWKS_KEY` entry itself does not say how the key is built, but `jwt.ts` names that script (line 62). It needs Node.js and the `jose` package (line 13), which the tag's `package.json` lists as `^6.2.8`. It makes one RS256 key pair, adds `use`, `kid` and `alg`, and prints the JWKS JSON as one line on standard output (lines 24 to 44). On a machine you trust, make a new folder that holds only this script and `jose`. Do not install `jose` in the vendor's whole source: that `package.json` has more than 100 `workspace:*` entries and names pnpm, so this guide expects a plain `npm install` to fail there; that was not tried. This block makes the folder `lobechat-key` where you are:

```bash
(
  command -v curl >/dev/null || { echo 'curl not found; nothing made'; exit 2; }
  command -v sha256sum >/dev/null || { echo 'sha256sum not found; nothing made'; exit 2; }
  command -v npm >/dev/null || { echo 'npm not found; nothing made'; exit 2; }
  if [ -e lobechat-key ] || [ -L lobechat-key ]; then echo 'a lobechat-key is already here; nothing made'; exit 2; fi
  umask 077   # the new folder is for your account only
  { mkdir -p lobechat-key/scripts && cd lobechat-key; } || { echo 'could not make the folder lobechat-key'; exit 3; }
  curl -q -fsS --max-time 30 -o scripts/generate-oidc-jwk.mjs https://raw.githubusercontent.com/lobehub/lobehub/v2.3.12/scripts/generate-oidc-jwk.mjs ||
    { echo 'could not get the script; remove lobechat-key before the next try'; exit 3; }
  echo '261cb2ce0beab5f73c2adf887c1e6ab5a4baaf7d9afde13716248146ebd7db9b  scripts/generate-oidc-jwk.mjs' | sha256sum -c - ||
    { echo 'the script is not the one that this guide read; do not run it, and remove lobechat-key'; exit 3; }
  echo '{"private": true}' > package.json || { echo 'could not write package.json; remove lobechat-key before the next try'; exit 3; }
  npm install --silent --no-save --no-audit --no-fund --ignore-scripts 'jose@6.3.1' ||
    { echo 'jose was not installed; remove lobechat-key before the next try'; exit 3; }
  echo 'the folder lobechat-key is ready: run cd lobechat-key, then the key block below'
)
```

REASONED: exit status meanings, per CONTRIBUTING.md rule 6, the same as for the key block below. The block above ends with 0 when the folder is ready. It ends with 2 when a tool is missing or `lobechat-key` is already there, and with 3 when the folder, the download, its checksum or the install fails. `--ignore-scripts` keeps npm from running any script of a package. `umask 077` gives the new folder mode `0700`, so no other account except root can put a file into it. A default ACL on the folder around it can still open it; see the note on `getfacl -d` after the key block.

The line names one `jose` release, 6.3.1 of 8 December 2026, the newest on npm when checked that month, so that a later release cannot come in unread. The vendor's `package.json` asks for `^6.2.8`, which 6.3.1 satisfies.

Then go into the folder with `cd lobechat-key` and make the key:

```bash
(
  command -v node >/dev/null || { echo 'node not found; nothing written'; exit 2; }
  command -v ls >/dev/null || { echo 'ls not found, so the mode of the key file cannot be checked after the write; nothing written'; exit 2; }
  [ -f scripts/generate-oidc-jwk.mjs ] || { echo 'scripts/generate-oidc-jwk.mjs is not here: go to the folder lobechat-key; nothing written'; exit 2; }
  if [ -e "$HOME/lobechat-jwks.json" ] || [ -L "$HOME/lobechat-jwks.json" ]; then echo 'a ~/lobechat-jwks.json is already there; nothing written'; exit 2; fi
  set -C      # never write over a file that is already there
  umask 077   # the new file is for your account only
  if node scripts/generate-oidc-jwk.mjs 2>/dev/null > "$HOME/lobechat-jwks.json" && [ -s "$HOME/lobechat-jwks.json" ]; then
    case "$(ls -ln -- "$HOME/lobechat-jwks.json")" in
      '-rw------- '*|'-rw-------.'*) echo 'one JWKS was written to ~/lobechat-jwks.json; it was not shown' ;;
      *) echo 'the file ~/lobechat-jwks.json is not mode 0600, so other accounts may read it; delete it and do not use the key in it'; exit 3 ;;
    esac
  else
    echo 'the script made no key, for example because jose is not installed; remove ~/lobechat-jwks.json before the next try'; exit 3
  fi
)
```

REASONED: exit status meanings, per CONTRIBUTING.md rule 6, which gives 0 for a pass, 1 for a finding, 2 for a guard refusal and 3 for a failed or inconclusive check. The block above ends with 0 when the script succeeded and the file is not empty and has mode `0600`. It ends with 2 when `node`, `ls` or the script is missing or the file is already there. It ends with 3 when the script fails or the file has another mode. On 29 December 2026 the form above ran with the vendor's script at v2.3.12 and ended with 0; **What was run** below names the refusals that ran too.

A default ACL on your home directory can give the new file another mode in spite of `umask 077`. If the block says that the file is not mode `0600`, delete the file and look at the ACL with `getfacl -d ~`. Remove a default ACL that you do not need with `setfacl -k ~`, and make a new key.

The script prints the whole key a second time on standard error, as a ready `OIDC_JWKS_KEY='...'` line (line 51), so the block drops standard error to keep the key off your terminal. That also hides the script's error text. Paste the one line from the file alone at the hidden prompt below, with no name and no quotes around it. Then delete the file, and clear the screen if you opened the file there. The script's own text names the variable `OIDC_JWKS_KEY`; the authentication page and the blocks below use `JWKS_KEY`. At v2.3.12 the image refuses to start while `OIDC_JWKS_KEY` is set (`checkDeprecatedAuth.js` lines 125 to 130 and 276 to 296).

**Never use an online key generator for this.** Whoever runs that page can keep the private key, and with it can sign tokens that your deployment accepts, by this guide's reading of `tokenKeys.ts`. LobeHub's start check at v2.3.12 says so of its own old example key, whose private part was published: "Anyone can forge tokens this server and its gateway accept."

Unlike `KEY_VAULTS_SECRET`, `JWKS_KEY` can be replaced: the v2.2.21 release notes add JWKS key rotation (PR 21431). PR 21431 says that the first RS256 private key signs and that all listed public keys remain valid for verification. It tells operators to publish verifier keys first and remove the old public key after the token retention window. At v2.3.12 `tokenKeys.ts` takes every key listed in `JWKS_KEY` with `alg` RS256, `kty` RSA and string `e` and `n` values (lines 16 to 43). OIDC access tokens (`jwt.ts` lines 127 to 130) and internal tokens (`internalJwt.ts` lines 79 to 80) are both checked against those keys. The key is chosen by the token's `kid`; for an older token without one, the keys are tried in turn (`tokenKeys.ts` lines 146 to 178). The first such key listed signs internal tokens, and the code does not look whether it holds a private part (`tokenKeys.ts` lines 45 to 49, `issueToken.ts` lines 116 to 139). The v2.3.12 notes also name an OIDC service in Go, behind a switch. A server that uses it has it sign the internal tokens instead, and with `OIDC_SERVICE_URL` set it also accepts that service's keys (`tokenKeys.ts` lines 154 to 160). The launch block below does not set that variable, and this guide does not cover the service.

This guide infers from that code that replacing the whole value makes every token signed with a key no longer listed fail verification at once, so every client or internal call holding one must obtain a new token. It did not establish which key the OIDC provider itself signs with. For a key that is not exposed, it infers this rotation: list the new key first, keep the old key after it until that window ends, then remove the old key. Keeping the old key whole, private and public parts, rather than its public part alone, is this guide's own choice, for the `jwt.ts` reason given below. No source this guide cites states how long that window is. At v2.3.12 `INTERNAL_JWT_EXPIRATION` sets the lifetime of the tokens for internal calls (`internalJwt.ts` lines 92 to 94), and that file's comment (line 86) and LobeHub's authentication page give it a default of 30 seconds. Other tokens signed with the same key last longer, for example 4 hours by default for an agent run (`internalJwt.ts` line 159). No cited source gives a lifetime for OIDC access tokens. PR 21431's summary line on validating Gateway key sets also allows a public-key superset during verifier-first rotation; this guide reads that superset as Gateway scope, which it does not cover. At v2.3.12, the cited `jwt.ts` calls the `JWKS_KEY` value a JSON object containing RS256 private keys (line 54) and returns every listed key, less any `key_ops` member, for its OIDC provider (lines 80 to 87). This guide did not establish that the provider accepts a public-only entry there, so it does not advise one. To retire a key that other accounts may have read, remove it entirely, private and public parts: this guide infers from the cited checking code that a public key still listed keeps accepting any token signed with its private key.

Keep the four secrets, `KEY_VAULTS_SECRET`, `AUTH_SECRET`, the Google OAuth client secret and `JWKS_KEY`, off the `docker run` command line: a value given as `-e NAME=value` is in the docker CLI's argv, where `ps` and `/proc/<pid>/cmdline` show it to other local accounts while that command runs, and quoting does not change that. At docker/cli v27.5.1, `--env-file` reads environment variables from a file, through a loader that opens the named path and has no `-` stdin form, and `-e NAME` with no value takes the value from the CLI's own environment. Docker Compose's `env_file` reads a file of variables for a service through its own loader in compose-go (v2.4.7, the version Docker Compose v2.32.4 pins). A Compose `secrets` entry puts a value in a file under `/run/secrets/` instead: a file-sourced secret is bind-mounted read-only, and an environment-sourced one is copied into the container, mode `0444` by default, rather than mounted. That only helps if something reads the file into these variables, and LobeHub documents them as environment variables only; a search of its v2.2.16 tree finds no `KEY_VAULTS_SECRET_FILE`, `AUTH_SECRET_FILE` or `AUTH_GOOGLE_SECRET_FILE`. That search named only those three and was not repeated at a later tag, so this guide does not establish whether LobeHub reads a `JWKS_KEY_FILE`. At v2.3.12 the two variable pages, the `Dockerfile` and `startServer.js` name none of the four. Use the `--env-file` file: `KEY_VAULTS_SECRET` must stay the same for the life of the data it encrypts, so it needs a durable home anyway, and a file keeps the values out of the CLI's own environment too. Create it once, as the account that runs `docker`. The block prompts for the Google client secret and the one-line `JWKS_KEY` without echo, under CONTRIBUTING rule 7's `read` exception, and assumes a clean shell:

```bash
(
  trap - DEBUG RETURN ERR  # assumes a clean shell (CONTRIBUTING rule 7): no inherited DEBUG trap, extdebug, function or alias
  set +x +a +e
  set -eC
  umask 077
  if [ -e "$HOME/.config/lobechat/secrets.env" ] || [ -L "$HOME/.config/lobechat/secrets.env" ]; then
    echo 'a secrets.env already exists in ~/.config/lobechat; nothing written'; exit 2
  fi
  { unset -n gsec jwks && unset -v gsec jwks; } 2>/dev/null ||
    { echo 'cannot clear gsec or jwks in this shell; nothing written'; exit 2; }
  { unset -n IFS; } 2>/dev/null || { echo 'a readonly IFS is set in this shell; nothing written'; exit 2; }
  command -v openssl >/dev/null || { echo 'openssl not found, so the keys cannot be generated; nothing written'; exit 2; }
  command -v ls >/dev/null || { echo 'ls not found, so the mode of secrets.env cannot be checked after the write; nothing written'; exit 2; }
  printf 'Google OAuth client secret (input hidden): '
  IFS= read -r -s gsec || { printf '\n'; echo 'no client secret read; nothing written'; exit 3; }
  printf '\n'
  case "$gsec" in
    ""|*REPLACE_WITH_*|*[[:cntrl:]]*) echo 'empty client secret, placeholder or control character; nothing written'; exit 2 ;;
  esac
  printf 'JWKS_KEY, the one-line JWKS JSON for this deployment (input hidden): '
  IFS= read -r -s jwks || { printf '\n'; echo 'no JWKS_KEY read; nothing written'; exit 3; }
  printf '\n'
  case "$jwks" in
    *REPLACE_WITH_*|*[[:cntrl:]]*) echo 'placeholder or control character in JWKS_KEY; nothing written'; exit 2 ;;
    \{?*\}) ;;
    *) echo 'JWKS_KEY is not one line of JSON in braces; nothing written'; exit 2 ;;
  esac
  set -- "$(openssl rand -base64 32)" "$(openssl rand -base64 32)"
  [ "${#1}" -eq 44 ] || { echo 'key generation failed; nothing written'; exit 3; }
  [ "${#2}" -eq 44 ] || { echo 'key generation failed; nothing written'; exit 3; }
  case "$1$2" in *[!ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/=]*) echo 'key generation failed; nothing written'; exit 3 ;; esac
  mkdir -p -- "$HOME/.config/lobechat"
  chmod 700 -- "$HOME/.config/lobechat"
  command -v getfacl >/dev/null || { echo 'getfacl not found, so a default ACL on ~/.config/lobechat cannot be ruled out; install the acl package; nothing written'; exit 2; }
  case "$(getfacl -d -c -p -- "$HOME/.config/lobechat"; echo "getfacl-status=$?")" in
    getfacl-status=0) ;;
    *getfacl-status=0) echo 'the directory ~/.config/lobechat has a default ACL, which a new file inherits in place of umask 077; nothing written'; exit 2 ;;
    *) echo 'getfacl could not read the ACL of ~/.config/lobechat; nothing written'; exit 3 ;;
  esac
  printf 'KEY_VAULTS_SECRET=%s\nAUTH_SECRET=%s\nAUTH_GOOGLE_SECRET=%s\nJWKS_KEY=%s\n' "$1" "$2" "$gsec" "$jwks" > "$HOME/.config/lobechat/secrets.env"
  case "$(ls -ln -- "$HOME/.config/lobechat/secrets.env")" in
    '-rw------- '*|'-rw-------.'*) ;;
    *) echo 'secrets.env is not mode 0600, so other accounts may read it; delete ~/.config/lobechat/secrets.env, do not use the values in it, rotate the Google client secret and generate a new JWKS_KEY that keeps no part of the old one'; exit 3 ;;
  esac
)
```

REASONED: exit status meanings, per CONTRIBUTING.md rule 6. A block that sets its exit status uses 0 for a pass, or for an observation the block cannot classify and says so; 1 for a finding; 2 for a guard refusal; and 3 for a failed or inconclusive check. The block above sets its own status with 2 when a guard refuses, as when `openssl`, `getfacl` or `ls` is not found or a prompted value is refused, and with 3 when either hidden prompt fails to read, key generation or `getfacl` fails, or the written file is not mode `0600`. Under its `set -e`, a command it does not check, such as `mkdir`, `chmod` or the write itself, ends it with that command's own status if it fails; otherwise it ends with the status of its last command, the `case` that checks the file's mode.

The block refuses to run when `~/.config/lobechat/secrets.env` already exists in any form, a dangling symlink included, before it prompts or generates anything, so a rerun cannot replace a `KEY_VAULTS_SECRET` that already encrypts data. `set -C` adds overwrite protection for an existing regular file only, not for every kind of target, and the existence check runs before the write rather than atomically with it, so both hold only in directories that no other account can write to or replace: `$HOME`, `~/.config` and the owner-only directory the block creates. For a deployment that already has these values, do not generate new ones over them: how to carry them into the new container is not covered yet. `umask 077` creates the directory mode `0700` and the file mode `0600`, unless the directory, or the parent it is created in, carries a default ACL: new files inherit that ACL in place of the umask, and `chmod 700` on the directory does not remove it. So once it has created the directory, which is after the prompts, the block runs `getfacl -d -c -p` on it, which prints the directory's default ACL and nothing else, and writes nothing when that prints anything, when `getfacl` fails, or when `getfacl` is not installed, leaving the directory behind; remove a default ACL you do not need with `setfacl -k ~/.config/lobechat` and run the block again. A missing `getfacl` fails closed because the block then cannot tell, before the write, whether the file would be private; `getfacl` comes from the `acl` package, and where it is not installed the block refuses to run. After the write the block reads the file's permission field from `ls -ln` and fails unless it is exactly `-rw-------` followed by a space or a `.`; any other field fails the check, also one with a `+` at its end, which marks an ACL (not run). If the check fails, delete the file, do not use the values in it, rotate the Google client secret and generate a new `JWKS_KEY` that keeps no part of the old one, not even its public key, since LobeHub checks tokens against every key still listed (`tokenKeys.ts` at v2.3.12); tokens signed with the old key then stop verifying at once. With `getfacl` and `openssl` stubbed, the block refused a reported default ACL with 2 and wrote no file (scratch home, bash 5.3.9); no real default ACL was set. That run was of the form printed here. With a real default ACL it refused `~/.config/lobechat` too and wrote no file there, in the run of 29 December 2026 described below. The block writes nothing unless both generated values are 44 base64 characters and the prompted client secret is non-empty, is not the placeholder and holds no control character, and the prompted `JWKS_KEY` is one line in braces with no placeholder or control character. That `JWKS_KEY` test checks only the shape: it does not parse the JSON or look for an RS256 key, which the cited v2.3.12 `jwt.ts` does when LobeHub reads the value (lines 66 to 78). `read` stops at the first newline, so a newline cannot enter the value; the check refuses a carriage return or any other control character. Paste each secret alone at its hidden prompt: a multi-line paste leaves every line after the first for your shell to run. The generated values pass only through the subshell's positional parameters and the builtin `printf`, and the client secret and `JWKS_KEY` through two variables local to the subshell, never a command line; the block clears inherited traps first because a DEBUG, RETURN or ERR trap from your shell could otherwise read them. A write failure can leave a partial file. The launch block below refuses the shapes it can detect, a generated value that is not 44 base64 characters, a missing or duplicated line, or any other line, but a client secret cut short still looks like a valid value and cannot be detected, so delete a file left by a failed run and create it again rather than starting on it. The file holds the secrets in plaintext at rest, readable by that account, by root and by any backup that copies it, so keep it and its backups out of source control ([secrets.md](secrets.md)).

A `secrets.env` written by an earlier form of the block above holds only the first three lines, so the launch block below refuses it with status 2, and the block above refuses to run because the file exists. Do not delete that file and run the block above again: it would generate a new `KEY_VAULTS_SECRET`, and data encrypted with the old one would become unreadable. Instead, add the one missing line with the block below, as the account that owns the file. It prompts for `JWKS_KEY` without echo, under CONTRIBUTING rule 7's `read` exception, and assumes a clean shell; paste the key alone at its hidden prompt, since a multi-line paste leaves every line after the first for your shell to run:

```bash
(
  trap - DEBUG RETURN ERR  # assumes a clean shell (CONTRIBUTING rule 7): no inherited DEBUG trap, extdebug, function or alias
  set +x +a +e
  command -v grep >/dev/null || { echo 'grep not found, so ~/.config/lobechat/secrets.env cannot be checked; nothing written'; exit 2; }
  command -v ls >/dev/null || { echo 'ls not found, so the mode of secrets.env cannot be checked; nothing written'; exit 2; }
  command -v tail >/dev/null || { echo 'tail not found, so the end of secrets.env cannot be checked; nothing written'; exit 2; }
  f="$HOME/.config/lobechat/secrets.env"
  { [ -f "$f" ] && [ ! -L "$f" ]; } ||
    { echo 'need ~/.config/lobechat/secrets.env to be a regular file (it is missing, a symlink or another kind of file); nothing written'; exit 2; }
  m=$(ls -ln -- "$f") || { echo 'could not read the mode of ~/.config/lobechat/secrets.env; nothing written'; exit 3; }
  case "$m" in
    '-rw------- '*|'-rw-------.'*) ;;
    *) echo 'secrets.env is not mode 0600, so other accounts may have read it; nothing written'
       echo 'first run chmod 600 on it; then rotate AUTH_SECRET and the Google client secret and put the new values in the file'
       echo 'if the file has a JWKS_KEY line, make a new key too and keep no part of the old one'
       echo 'keep KEY_VAULTS_SECRET as it is, or stored data becomes unreadable; count it as exposed and replace the provider API keys stored in LobeChat'
       exit 2 ;;
  esac
  [ -s "$f" ] || { echo 'secrets.env is empty, so its three older lines are gone; restore them from a backup; nothing written'; exit 2; }
  if grep -Eaq -- '^[[:space:]]*JWKS_KEY' "$f"; then
    echo 'secrets.env already has a JWKS_KEY line; nothing written'; exit 2
  else
    rc=$?; [ "$rc" -eq 1 ] || { echo 'could not check ~/.config/lobechat/secrets.env; nothing written'; exit 3; }
  fi
  t=$(tail -c 1 -- "$f") || { echo 'could not read the end of ~/.config/lobechat/secrets.env; nothing written'; exit 3; }
  [ -z "$t" ] || { echo 'secrets.env does not end in a newline, so an added line would join its last line; nothing written'; exit 2; }
  { unset -n jwks && unset -v jwks; } 2>/dev/null ||
    { echo 'cannot clear jwks in this shell; nothing written'; exit 2; }
  { unset -n IFS; } 2>/dev/null || { echo 'a readonly IFS is set in this shell; nothing written'; exit 2; }
  printf 'JWKS_KEY, the one-line JWKS JSON for this deployment (input hidden): '
  IFS= read -r -s jwks || { printf '\n'; echo 'no JWKS_KEY read; nothing written'; exit 3; }
  printf '\n'
  case "$jwks" in
    *REPLACE_WITH_*|*[[:cntrl:]]*) echo 'placeholder or control character in JWKS_KEY; nothing written'; exit 2 ;;
    \{?*\}) ;;
    *) echo 'JWKS_KEY is not one line of JSON in braces; nothing written'; exit 2 ;;
  esac
  printf 'JWKS_KEY=%s\n' "$jwks" >> "$f" ||
    { echo 'the write failed and may have left part of a JWKS_KEY line at the end of secrets.env; remove only that part and run this block again'; exit 3; }
  echo 'added one JWKS_KEY line to ~/.config/lobechat/secrets.env; run the launch block to check the whole file'
)
```

REASONED: exit status meanings, per CONTRIBUTING.md rule 6, which gives four meanings, the same as for the block that creates the file: 0 for a pass, or for an observation the block cannot classify and says so; 1 for a finding; 2 for a guard refusal; and 3 for a failed or inconclusive check. This block sets only 2 and 3 itself. The block above sets its own status with 2 when a guard refuses: `grep`, `ls` or `tail` is not found, the file is not a regular, non-empty file of mode `0600` that ends in a newline, a `JWKS_KEY` line is already there, or the prompted value is refused. It sets 3 when `ls`, `grep` or `tail` cannot read the file, the hidden prompt fails to read, or the write fails; otherwise it ends with status 0 from its last command, the `echo` that reports the added line.

The block checks the file before it prompts for anything. It refuses unless `~/.config/lobechat/secrets.env` is a regular file, not a symlink, whose permission field is exactly `-rw-------`, that is not empty, that ends in a newline and that has no line beginning with `JWKS_KEY`, leading whitespace allowed, so it never adds a second `JWKS_KEY` line or changes an existing one. A line that names `JWKS_KEY` with no value is refused too, since Docker would fill it from the CLI's own environment. It then prompts for the key without echo and applies the same checks to it as the block above. It appends one `JWKS_KEY=` line with `>>` and never rewrites the file, so the `KEY_VAULTS_SECRET`, `AUTH_SECRET` and `AUTH_GOOGLE_SECRET` lines stay as they were. Its checks run before the write rather than atomically with it, so, like the block above, they hold only while no other account can write to or replace `$HOME`, `~/.config` or `~/.config/lobechat`. If the write fails, remove only the partial `JWKS_KEY` line it may leave, keep the other three lines exactly as they are, and run the block again. Then run the launch block below, which checks the whole file.

**If this block or the launch block says that `secrets.env` is not mode `0600`, `chmod` alone is not enough.** The mode may have let other accounts read the file, so count every value in it as known to them. If `ls -l` shows a `+` after the mode, the file has an ACL. `chmod 600` does not take its entries away, and the blocks refuse the file again. Then run `setfacl -b ~/.config/lobechat/secrets.env` first and `chmod 600 ~/.config/lobechat/secrets.env` after it; this was not run here. Do not delete the file, because it holds `KEY_VAULTS_SECRET`. The values:

- **`AUTH_SECRET`:** put a new value from `openssl rand -base64 32` in its line. By this guide's inference, sessions made with the old value then end.
- **The Google client secret:** make a new one at Google, put it in the `AUTH_GOOGLE_SECRET` line, and delete the old one there.
- **`JWKS_KEY`, if the file has that line:** make a new key with the key block above. Take the old line out and add the new key with the block above. Keep no part of the old key, not even its public key: while it is listed, whoever holds it can sign tokens that the server accepts. Tokens signed with the old key then stop verifying at once.
- **`KEY_VAULTS_SECRET`:** do not replace it. LobeHub's page says that encrypted data cannot be decrypted once the key changes, and no source cited here gives a way to encrypt it anew. Whoever holds this key and a copy of the database can read what it encrypts, by this guide's inference. So pause a container that others can reach, or close the way in. Then at once have the provider API keys stored in LobeChat revoked at their providers, before any other step with the container, and store new ones last, in the new container only. The key also serves as an internal credential of the server, and its reach from outside is not established. If you cannot accept that, start anew with an empty database and a new key.
- **The running container keeps the old values.** Save its settings, end it as [Before an ordinary update](docker.md#before-an-ordinary-update) says, or by [the closing order](docker.md#the-closing-order) if others could reach it or it is paused, and start a new one from the changed file. If the old one still has the name `lobechat`, give the new one another name, in the check block too. Keep the old one if its `KEY_VAULTS_SECRET` is not in the file.

**If `KEY_VAULTS_SECRET` is a published example,** the launch block refuses it with status 2, and everyone can know the key. Close the way in, and take [the closing order](docker.md#the-closing-order) for a container that others could reach. Directly after the pause, or at once if you do not take that order, have every user revoke, at the provider, each provider API key that they stored in LobeChat. Do not change the key of the old container and do not remove it: keep a backup of its database together with the old key. Start anew with an empty database and a new key. The block has a third value, `KEEP_PUBLIC_KEY_VAULTS_SECRET`, for carrying such a key over, which this guide does not cover yet: leave it out.

**LobeChat needs a database: without one the container does not start.** The image runs the database migration before the server (`startServer.js` lines 261 to 279), and without `DATABASE_URL` the migration stops with an error (`docker.cjs` lines 8 to 10). In an earlier run of 29 December 2026, with `lobehub/lobehub:2.3.12` and no database, the container exited with code 1. Its log said `Error: DATABASE_URL is not set, please set it in your environment variables.` In the run described below such a container was not up either, and its log held `DATABASE_URL is not set`.

So have a database ready first, and add these lines in a second private file, `~/.config/lobechat/db.env`:

- **`DATABASE_URL`, always:** `postgres://USER:PASSWORD@HOST:PORT/NAME`. This form is on [the vendor's page for the database](https://github.com/lobehub/lobehub/blob/v2.3.12/docs/self-hosting/platform/docker.mdx). The line holds the database password, so it belongs in a private file and never in `-e NAME=value`.
- **`APP_URL`, optional:** your public address, in the form `https://chat.example.com`, with no slash at the end, which the start refuses. The blocks below refuse `example.com`, `example.net`, `example.org` and every name under them, so put your own address there. The start does not need it: in the run the check block passed without it and with it. The run says nothing about sign-in. Without it the code takes `http://localhost:3210` (`app.ts` lines 4 to 8), also as the base address for sign-ins (`define-config.ts` line 194). By this guide's reading you should therefore set it before people sign in through your proxy.

Google also needs to know the address. In the settings of your Google OAuth client, add the authorized redirect URI `https://chat.example.com/api/auth/callback/google`, with your own `APP_URL` in place of `https://chat.example.com`. The vendor's `.env.example` gives this form (lines 391 to 393). No sign-in with Google was run here.

**`INTERNAL_APP_URL`, optional and not run here:** the vendor's Compose page calls it required for Compose. Without it the server's calls to itself go to `APP_URL`, and where the container cannot reach that address, features such as image generation can fail without a message (lines 312 to 323). It is no secret, so `-e INTERNAL_APP_URL=http://localhost:3210` can stand as one more line in the launch block.

`DATABASE_URL` and `APP_URL` do not go into `secrets.env`: the launch block refuses a fifth line there.

**The database, and how the container reaches it, are your part.**

- **A database in a container:** put both containers in one Docker network of their own. Make it with `docker network create`, start the database in it with a volume that you name for its data, and add the line `--network YOUR_NETWORK \` directly under the `docker run` line of the launch block. The host in `DATABASE_URL` is then the name of the database container.
- **A database on a host:** use an address that the LobeChat container can reach. `127.0.0.1` and `localhost` mean the container itself.
- **No open database port:** both vendor examples publish port 5432 on every address of the host. Leave that `-p` or `ports:` entry out; two containers in one network do not need it.
- **Which database:** PostgreSQL with `pgvector`, and by default with `pg_search` too. The start stops when the default search finds no `pg_search` or misses its indexes (`pgSearchGuard.js` lines 101 to 108). For a database without that extension the vendor's setting is `FTS_SEARCH_PROVIDER=pg_like`. It is no secret, so it can stand as one more `-e` line in the launch block.
- **Which image:** the vendor's Docker page and Compose file use `paradedb/paradedb:latest-pg17`, a moving tag. When checked in December 2026, the numbered tag `0.28.4-pg17` had the same digest, so name that one.
- **Its start settings:** put `-c shared_preload_libraries=pg_search,pg_cron,pg_stat_statements -c jit=off` after the image name, as the vendor's Docker page and the run did. That page says that `pg_search` must be enabled explicitly. A comment in the Compose file suggests that the image has this list by default, so what happens without the settings is not established.
- **Other services:** the vendor calls Redis optional and asks for S3 storage for file uploads and knowledge bases.

This guide does not cover how to make the database, its storage, its backups, or TLS on the way to a database on another machine. The run used a new, empty database container that was thrown away afterwards, so this guide has no tested setup for a database that you keep.

Write `db.env` with this block, as the account that runs `docker`. It asks for both values at a prompt, under CONTRIBUTING rule 7's `read` exception, and assumes a clean shell. The database address is not shown, so the password reaches neither the screen nor your shell history. A password of only letters and digits needs no encoding in the address. Paste each value alone at its prompt:

```bash
(
  trap - DEBUG RETURN ERR  # assumes a clean shell (CONTRIBUTING rule 7): no inherited DEBUG trap, extdebug, function or alias
  set +x +a +e
  set -C      # never write over a file that is already there
  umask 077   # the new file is for your account only
  f="$HOME/.config/lobechat/db.env"
  command -v ls >/dev/null || { echo 'ls not found, so the mode of db.env cannot be checked after the write; nothing written'; exit 2; }
  { [ -d "$HOME/.config/lobechat" ] && [ ! -L "$HOME/.config/lobechat" ]; } ||
    { echo 'the folder ~/.config/lobechat is missing or a symlink; make secrets.env with the block above first; nothing written'; exit 2; }
  if [ -e "$f" ] || [ -L "$f" ]; then echo 'a db.env already exists in ~/.config/lobechat; nothing written'; exit 2; fi
  { unset -n dburl appurl && unset -v dburl appurl; } 2>/dev/null ||
    { echo 'cannot clear dburl or appurl in this shell; nothing written'; exit 2; }
  { unset -n IFS; } 2>/dev/null || { echo 'a readonly IFS is set in this shell; nothing written'; exit 2; }
  printf 'DATABASE_URL, postgres://USER:PASSWORD@HOST:PORT/NAME (input hidden): '
  IFS= read -r -s dburl || { printf '\n'; echo 'no DATABASE_URL read; nothing written'; exit 3; }
  printf '\n'
  case "$dburl" in
    *REPLACE_WITH_*|*mysecretpassword*|*:password@*|*[[:space:][:cntrl:]]*) echo 'placeholder, example password of the vendor, whitespace or control character in DATABASE_URL; nothing written'; exit 2 ;;
    postgres://?*|postgresql://?*) ;;
    *) echo 'DATABASE_URL does not begin with postgres:// or postgresql://; nothing written'; exit 2 ;;
  esac
  printf 'APP_URL, your public address with no slash at the end, or only Enter to leave it out (sign-ins then use http://localhost:3210): '
  IFS= read -r appurl || { printf '\n'; echo 'no answer read for APP_URL; nothing written'; exit 3; }
  case "$appurl" in
    '') ;;
    *REPLACE_WITH_*|*your-prod-domain*|*[[:space:][:cntrl:]]*|*/) echo 'placeholder, whitespace, control character or a slash at the end in APP_URL; nothing written'; exit 2 ;;
    http://?*|https://?*) ;;
    *) echo 'APP_URL does not begin with http:// or https://; nothing written'; exit 2 ;;
  esac
  set -- "${appurl#*://}"   # from here to the next case: the host alone, without scheme, path, user name and port
  set -- "${1%%[/?#]*}"
  set -- "${1##*@}"
  set -- "${1%:*}"
  shopt -s nocasematch || { echo 'this block needs bash; nothing written'; exit 2; }   # host names ignore letter case
  case "${1%.}" in
    example.com|example.net|example.org|*.example.com|*.example.net|*.example.org) echo 'APP_URL is an example address, not your deployment; nothing written'; exit 2 ;;
  esac
  shopt -u nocasematch   # every match below compares letter case exactly again
  { printf 'DATABASE_URL=%s\n' "$dburl" && { [ -z "$appurl" ] || printf 'APP_URL=%s\n' "$appurl"; }; } > "$f" ||
    { echo 'the write failed; remove ~/.config/lobechat/db.env if it is there, then run this block again'; exit 3; }
  case "$(ls -ln -- "$f")" in
    '-rw------- '*|'-rw-------.'*) ;;
    *) echo 'db.env is not mode 0600, so other accounts may read it; delete ~/.config/lobechat/db.env and change the database password'; exit 3 ;;
  esac
  echo 'db.env was written to ~/.config/lobechat; the database address was not shown'
)
```

REASONED: exit status meanings, per CONTRIBUTING.md rule 6, which gives 0 for a pass, 1 for a finding, 2 for a guard refusal and 3 for a failed or inconclusive check. The block above ends with 0 when the file was written with mode `0600`. It ends with 2 when `ls` or the directory is missing, the file is already there, or a value is refused. It ends with 3 when a prompt cannot be read, the write fails, or the new file has another mode. It does not try the address. **Do not delete `db.env` to change a value:** it can be the only place where you can still read the database address. To change `APP_URL`, edit or add only that line, and see that `ls -l` still shows `-rw-------`. To change the database address, move the file with `mv -n ~/.config/lobechat/db.env ~/.config/lobechat/db.env.before`, run the block again, and delete the moved file when the new container works. If a `db.env.before` is already there, `mv -n` moves nothing and says nothing, so choose another name. Do the same where the launch block tells you to move `db.env` aside.

**Before you add a person's address to the list in the next block:** this guide has established no step that surely ends that person's access again. Taking the address off the list may not end it: by this guide's reading, the list is not checked when somebody who has an account signs in with Google again. Closing the account at the provider may not end it either: whoever has signed in once can add a passkey and sign in with that. No run showed this. So first do [the test with a test account](#before-you-open-the-address-to-everyone) further down. Whatever that test shows, put a login at your proxy that you can close for one person. A domain on the list lets in everyone who has an address there, so the same holds for each of them. What to look at when you remove a person stands at the end of that test.

Start LobeChat from the two files, with only non-secret values on its command line. Substitute your Google OAuth client ID and the addresses or domains allowed to register inside the single quotes on the `set --` line. The block refuses the example addresses that are printed there. It allows Google sign-in only. For another way in, change the launch block as told here. Only a start with passwords on was run, without and with the mail check:

- **Password:** put `0` in place of `1` in `AUTH_DISABLE_EMAIL_PASSWORD=1`, and add the line `-e AUTH_EMAIL_VERIFICATION=1 \` below it. The first turns the password form on for everyone. The second is off by default. It makes people prove their address before they sign in, and it needs a mail server.
  - **Why both:** `AUTH_ALLOWED_EMAILS` compares only the text of an address, when an account is made or its address changes (`email-whitelist.ts` lines 26 to 38 and 76 to 98). It does not ask who owns the address. Without the second line, a stranger can register an allowed address that is not theirs and is signed in at once (`define-config.ts` lines 199 and 204). In this guide's run of 29 December 2026 with LobeHub 2.3.12, passwords on, `AUTH_EMAIL_VERIFICATION` unset and no mail server, a made-up address of an allowed domain got an account and a session at once. An address outside the list got `403`. With the variable at `1`, the new address got no session.
  - **If passwords were on before without that second line,** look for accounts that you do not know before you go on (not run). Ask each person whether they made their account, because a known address proves nothing. This guide found no step in v2.3.12 with which an operator bans one account, deletes it or ends its open sessions. A new `AUTH_SECRET` ends the sessions of everyone by this guide's inference only, and it deletes no account. So before you publish the address, put a login at your proxy that you can close for one person, and keep it closed for such an account, as [the part on opening the address](#before-you-open-the-address-to-everyone) says.
  - **The mail server:** set `SMTP_HOST`, `SMTP_PORT` and `SMTP_USER` with `-e` lines, and put `SMTP_PASS` in a private file of its own, mode `0600`, with one more `--env-file` line. Without a mail server, leave passwords off. If people already sign in with passwords, first read step 1 of **To update a LobeChat** above, also if you do not update.
  - **Old accounts:** one whose address was never confirmed gets a mail at the next sign-in and must confirm it first.
- **GitHub or Microsoft:** add the name to the list, for example `AUTH_SSO_PROVIDERS=google,github`. Add `AUTH_GITHUB_ID` or `AUTH_MICROSOFT_ID` with its own `-e` line, and put the `_SECRET` in a private file of its own, mode `0600`, with one more `--env-file` line. Microsoft can also have an `AUTH_MICROSOFT_TENANT_ID`. The vendor's page for sign-in variables lists them.

```bash
(
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_GOOGLE_OAUTH_CLIENT_ID' 'admin@example.com,example.com'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo 'paste the whole block, including its set -- line; not starting'; exit 2; }
  shift
  [ "$#" -eq 2 ] || [ "$#:${3-}" = 3:KEEP_PUBLIC_KEY_VAULTS_SECRET ] || { echo 'the set -- line needs exactly 2 values; not starting'; exit 2; }
  case "$1|$2" in *REPLACE_WITH_*) echo 'substitute the client ID inside the quotes on the set -- line; not starting'; exit 2 ;; esac
  { [ -n "$1" ] && [ -n "$2" ]; } || { echo 'empty value on the set -- line; not starting'; exit 2; }
  case "$1$2" in *[[:space:][:cntrl:]]*) echo 'whitespace or a control character on the set -- line; not starting'; exit 2 ;; esac
  command -v grep >/dev/null || { echo 'grep not found, so ~/.config/lobechat/secrets.env cannot be checked; not starting'; exit 2; }
  if printf '%s\n' "$2" | grep -Eiq -- '(^|[,@.])example\.(com|net|org)\.?(,|$)'; then
    echo 'an example address is still in the list of allowed addresses on the set -- line: put your own there; not starting'; exit 2
  else
    rc=$?; [ "$rc" -eq 1 ] || { echo 'could not check the list of allowed addresses; not starting'; exit 3; }
  fi
  f="$HOME/.config/lobechat/secrets.env"
  { [ -f "$f" ] && [ ! -L "$f" ]; } ||
    { echo 'need ~/.config/lobechat/secrets.env to be a regular file (it is missing, a symlink or another kind of file); not starting'; exit 2; }
  command -v ls >/dev/null || { echo 'ls not found, so the modes of secrets.env and db.env cannot be checked; not starting'; exit 2; }
  m=$(ls -ln -- "$f") || { echo 'could not read the mode of ~/.config/lobechat/secrets.env; not starting'; exit 3; }
  case "$m" in
    '-rw------- '*|'-rw-------.'*) ;;
    *) echo 'secrets.env is not mode 0600, so other accounts may have read every value in it; not starting'
       echo 'chmod 600 alone is not enough: replace AUTH_SECRET, the Google client secret and JWKS_KEY, keep KEY_VAULTS_SECRET, and replace the provider API keys stored in LobeChat'
       exit 2 ;;
  esac
  if grep -Eavqx -- 'KEY_VAULTS_SECRET=[ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/]{43}=|AUTH_SECRET=[ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/]{43}=|AUTH_GOOGLE_SECRET=[^[:cntrl:]]+|JWKS_KEY=\{[^[:cntrl:]]+\}' "$f"; then
    echo 'a line in ~/.config/lobechat/secrets.env is not one of the four secret lines; not starting'; exit 2
  else
    rc=$?; [ "$rc" -eq 1 ] || { echo 'could not check ~/.config/lobechat/secrets.env; not starting'; exit 3; }
  fi
  if grep -aq -- 'REPLACE_WITH_' "$f"; then
    echo 'a placeholder is still in ~/.config/lobechat/secrets.env; not starting'; exit 2
  else
    rc=$?; [ "$rc" -eq 1 ] || { echo 'could not check ~/.config/lobechat/secrets.env; not starting'; exit 3; }
  fi
  # example values that the vendor publishes, each known here by a part of it
  if grep -Eaq -- '^JWKS_KEY=.*(6823046760c5d460|\.\.\.)' "$f"; then
    echo 'JWKS_KEY in ~/.config/lobechat/secrets.env is an example that the vendor published, so anyone can sign tokens with it: take the line out and add a new key; not starting'; exit 2
  else
    rc=$?; [ "$rc" -eq 1 ] || { echo 'could not check ~/.config/lobechat/secrets.env; not starting'; exit 3; }
  fi
  if grep -Eaq -- '^AUTH_(GOOGLE_)?SECRET=.*(jgwsK28dspyVQoIf8|Kix2wcUONd4CX51E|Tfhi2t2pelSMEA8e|use-for-build|xxxxxxxx)' "$f"; then
    echo 'AUTH_SECRET or AUTH_GOOGLE_SECRET in ~/.config/lobechat/secrets.env is an example value that the vendor publishes: put a new value in its line; not starting'; exit 2
  else
    rc=$?; [ "$rc" -eq 1 ] || { echo 'could not check ~/.config/lobechat/secrets.env; not starting'; exit 3; }
  fi
  if grep -Eaq -- '^KEY_VAULTS_SECRET=.*(jgwsK28dspyVQoIf8|Kix2wcUONd4CX51E|Tfhi2t2pelSMEA8e|use-for-build|xxxxxxxx)' "$f"; then
    [ "${3-}" = KEEP_PUBLIC_KEY_VAULTS_SECRET ] ||
      { echo 'KEY_VAULTS_SECRET in ~/.config/lobechat/secrets.env is an example value that the vendor publishes: do not change it, stored data needs it; read what the guide says about a published KEY_VAULTS_SECRET; not starting'; exit 2; }
    set -- "$1" "$2" public
  else
    rc=$?; [ "$rc" -eq 1 ] || { echo 'could not check ~/.config/lobechat/secrets.env; not starting'; exit 3; }
    set -- "$1" "$2" ''
  fi
  c=$(grep -Eacx -- 'KEY_VAULTS_SECRET=[ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/]{43}=' "$f") ||
    { rc=$?; [ "$rc" -eq 1 ] || { echo 'could not check the KEY_VAULTS_SECRET lines in ~/.config/lobechat/secrets.env; not starting'; exit 3; }; }
  [ "$c" = 1 ] ||
    { echo 'need exactly one generated KEY_VAULTS_SECRET line in ~/.config/lobechat/secrets.env; not starting'; exit 2; }
  c=$(grep -Eacx -- 'AUTH_SECRET=[ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/]{43}=' "$f") ||
    { rc=$?; [ "$rc" -eq 1 ] || { echo 'could not check the AUTH_SECRET lines in ~/.config/lobechat/secrets.env; not starting'; exit 3; }; }
  [ "$c" = 1 ] ||
    { echo 'need exactly one generated AUTH_SECRET line in ~/.config/lobechat/secrets.env; not starting'; exit 2; }
  c=$(grep -Eacx -- 'AUTH_GOOGLE_SECRET=[^[:cntrl:]]+' "$f") ||
    { rc=$?; [ "$rc" -eq 1 ] || { echo 'could not check the AUTH_GOOGLE_SECRET lines in ~/.config/lobechat/secrets.env; not starting'; exit 3; }; }
  [ "$c" = 1 ] ||
    { echo 'need exactly one AUTH_GOOGLE_SECRET line in ~/.config/lobechat/secrets.env; not starting'; exit 2; }
  c=$(grep -Eacx -- 'JWKS_KEY=\{[^[:cntrl:]]+\}' "$f") ||
    { rc=$?; [ "$rc" -eq 1 ] || { echo 'could not check the JWKS_KEY lines in ~/.config/lobechat/secrets.env; not starting'; exit 3; }; }
  [ "$c" = 1 ] ||
    { echo 'need exactly one JWKS_KEY line in ~/.config/lobechat/secrets.env; not starting'; exit 2; }
  d="$HOME/.config/lobechat/db.env"
  { [ -f "$d" ] && [ ! -L "$d" ]; } ||
    { echo 'need ~/.config/lobechat/db.env to be a regular file (it is missing, a symlink or another kind of file); LobeChat does not start without a database; not starting'; exit 2; }
  m=$(ls -ln -- "$d") || { echo 'could not read the mode of ~/.config/lobechat/db.env; not starting'; exit 3; }
  case "$m" in
    '-rw------- '*|'-rw-------.'*) ;;
    *) echo 'db.env is not mode 0600, so other accounts may have read the database password; change that password, move db.env aside as the guide says, and make it again; not starting'; exit 2 ;;
  esac
  if grep -Eavqx -- 'DATABASE_URL=postgres(ql)?://[^[:space:][:cntrl:]]+|APP_URL=https?://[^[:space:][:cntrl:]]*[^[:space:][:cntrl:]/]' "$d"; then
    echo 'a line in ~/.config/lobechat/db.env is not a DATABASE_URL or APP_URL line of the form that the block above writes; not starting'; exit 2
  else
    rc=$?; [ "$rc" -eq 1 ] || { echo 'could not check ~/.config/lobechat/db.env; not starting'; exit 3; }
  fi
  if grep -Eaq -- 'REPLACE_WITH_|mysecretpassword|:password@|your-prod-domain' "$d"; then
    echo 'a placeholder or an example value of the vendor is still in ~/.config/lobechat/db.env; not starting'; exit 2
  else
    rc=$?; [ "$rc" -eq 1 ] || { echo 'could not check ~/.config/lobechat/db.env; not starting'; exit 3; }
  fi
  if grep -Eaiq -- '^APP_URL=https?://([^/?#]*[.@])?example\.(com|net|org)\.?(:[^/?#]*)?([/?#]|$)' "$d"; then
    echo 'APP_URL in ~/.config/lobechat/db.env is an example address, not your deployment; not starting'; exit 2
  else
    rc=$?; [ "$rc" -eq 1 ] || { echo 'could not check ~/.config/lobechat/db.env; not starting'; exit 3; }
  fi
  c=$(grep -Eac -- '^DATABASE_URL=' "$d") ||
    { rc=$?; [ "$rc" -eq 1 ] || { echo 'could not check the DATABASE_URL lines in ~/.config/lobechat/db.env; not starting'; exit 3; }; }
  [ "$c" = 1 ] ||
    { echo 'need exactly one DATABASE_URL line in ~/.config/lobechat/db.env; not starting'; exit 2; }
  c=$(grep -Eac -- '^APP_URL=' "$d") ||
    { rc=$?; [ "$rc" -eq 1 ] || { echo 'could not check the APP_URL lines in ~/.config/lobechat/db.env; not starting'; exit 3; }; }
  case "$c" in 0|1) ;; *) echo 'need at most one APP_URL line in ~/.config/lobechat/db.env; not starting'; exit 2 ;; esac
  docker run -d --name lobechat -p 127.0.0.1:3210:3210 \
    --env-file "$HOME/.config/lobechat/secrets.env" \
    --env-file "$HOME/.config/lobechat/db.env" \
    -e AUTH_DISABLE_EMAIL_PASSWORD=1 \
    -e AUTH_SSO_PROVIDERS=google \
    -e "AUTH_GOOGLE_ID=$1" \
    -e "AUTH_ALLOWED_EMAILS=$2" \
    lobehub/lobehub:2.3.12 || exit
  echo 'Docker accepted the start, which is not a pass: now run the check block below'
  [ -z "$3" ] || { echo 'FINDING: this container runs with a KEY_VAULTS_SECRET that the vendor publishes: do what the guide says about it before you open the way in'; exit 1; }
)
```

REASONED: exit status meanings, per CONTRIBUTING.md rule 6. A block that sets its exit status uses 0 for a pass, or for an observation the block cannot classify and says so; 1 for a finding; 2 for a guard refusal; and 3 for a failed or inconclusive check. The block above sets its own status with 2 when a guard refuses, as when `grep` or `ls` is not found, the list of allowed addresses holds an example address, `secrets.env` is not mode `0600`, does not hold exactly the four secret lines or holds a published example value, or `db.env` is missing, not mode `0600` or not of the wanted form. It ends with 3 when `grep` or `ls` cannot check a file; if `docker run` fails, it ends with that command's status. It ends with 1 when it started the container with a published `KEY_VAULTS_SECRET`, which it does only with the third value on its `set --` line. Its status 0 is the observation that Docker accepted the start, not a pass: the container can stop a moment later. Only the check block below gives a pass.

On 29 December 2026 the launch block ran as it is printed here, apart from a made-up client ID, the line for the database's network and one message that was reworded since, with the real Docker, the official image and a database. Most of its refusals ran in the form before, with a stand-in for `docker` that starts nothing. **What was run** below describes both.

**Check that LobeChat is up.** Run this on the Docker host itself, directly after the start and after every new container:

```bash
(
  set +e   # a request that fails is an expected result here, not the end of the block
  command -v docker >/dev/null || { echo 'docker not found; nothing checked'; exit 2; }
  command -v curl >/dev/null || { echo 'curl not found; nothing checked'; exit 2; }
  set -- 1   # the number of the try
  while :; do
    set -- "$1" "$(docker container inspect --format '{{.State.Status}} restarting={{.State.Restarting}} restarts={{.RestartCount}} exit={{.State.ExitCode}} started={{.State.StartedAt}} image={{.Config.Image}}' lobechat)"
    case "$2" in
      '') echo 'docker could not read a container named lobechat; inconclusive, never a pass'; exit 3 ;;
      'running restarting=false '*' image=lobehub/lobehub:2.3.12') ;;
      'running restarting=false '*) echo "FINDING: the container lobechat runs another image than lobehub/lobehub:2.3.12: $2"; exit 1 ;;
      *) echo "FINDING: the container lobechat is not up: $2"; exit 1 ;;
    esac
    set -- "$1" "$2" "$(curl -q -g -s -o /dev/null --noproxy '*' --connect-timeout 5 --max-time 10 -w 'http=%{http_code} exit=%{exitcode} err=%{errormsg}' http://127.0.0.1:3210/)"
    case "$3" in 'http=2'*' exit=0 '*|'http=3'*' exit=0 '*) break ;; esac
    [ "$1" -lt 24 ] || { echo "the container runs, but 127.0.0.1:3210 gave no HTTP 2xx or 3xx answer in 24 tries; inconclusive, never a pass: $3"; exit 3; }
    set -- "$(($1 + 1))"
    sleep 5
  done
  sleep 10   # a container that stops or restarts right after its first answer shows here
  set -- "$2" "$3" "$(docker container inspect --format '{{.State.Status}} restarting={{.State.Restarting}} restarts={{.RestartCount}} exit={{.State.ExitCode}} started={{.State.StartedAt}} image={{.Config.Image}}' lobechat)" "$(docker container port lobechat 3210/tcp)"
  [ -n "$3" ] || { echo 'docker could not read the container lobechat again; inconclusive, never a pass'; exit 3; }
  [ "$1" = "$3" ] || { echo "FINDING: the container lobechat stopped or restarted after it answered: $3"; exit 1; }
  case "$4" in
    127.0.0.1:3210) ;;
    '') echo 'docker could not read the published port of lobechat, so another program may have answered; inconclusive, never a pass'; exit 3 ;;
    *) echo "FINDING: port 3210 of lobechat is not published on 127.0.0.1:3210 alone: $4"; exit 1 ;;
  esac
  echo "pass: lobechat is up and answered on 127.0.0.1:3210 (${2%% exit=*}; $1)"
)
```

The good result is one line that begins with `pass:`, with status 0. It means that the container `lobechat` runs the pinned image and does not restart, that port 3210 is published on `127.0.0.1` only, and that LobeChat answered there with an HTTP 2xx or 3xx code. It prints the container's state, start time and image, and no secret. A new container needs time, so the block asks up to 24 times, 5 seconds apart. Each request has a limit of 10 seconds and uses no proxy. The vendor's `Dockerfile` and Compose file define no health check for this image, so the block asks for `/`. The server does have a health address, `/health` (`router-hono/index.ts` lines 44 and 65 to 70). It returns a fixed answer, so it shows less than `/`, for which the server looks for a session. In an earlier run of 29 December 2026 `/` answered with 302. By the source, a visitor without a session is sent to the sign-in page (`spa/index.ts` lines 150 to 153); no run looked at where the redirect led.

REASONED: exit status meanings, per CONTRIBUTING.md rule 6, which gives 0 for a pass, 1 for a finding, 2 for a guard refusal and 3 for a failed or inconclusive check. The block above ends with 1 on a line that begins with `FINDING`, with 2 when `docker` or `curl` is missing, and with 3 when it could not tell.

What else you may see:

- **`FINDING: the container lobechat is not up`, and your launch block just printed `Docker accepted the start`:** this is the new container, and it stopped or keeps restarting. Read `docker logs --tail 20 lobechat` before you remove anything. This guide did not establish that the log holds no secret, so read it before you pass it on. A database that it cannot reach or sign in to, or one without `pg_search`, stops the start too. If the database was only not ready yet, the container has stopped and does not start again by itself, because the launch line has no restart policy. Wait until the database accepts connections, remove this new container with `docker rm lobechat`, and run the launch block again. If you gave the new one another name, put that name there and in the check block: `lobechat` is then your old container. Its secrets are in the two files, because the launch block starts from nothing else.
- **The same `FINDING`, but your launch block did not just print that line:** do not remove the container. If the line names `lobehub/lobe-chat` as the image, do not start it: it has no login, so take the four steps at the top of this section. Do not start one that the closing order ended, or that an update has replaced, either. If the launch block of this section made it, it ran well before, and only a restart of the host or of Docker stopped it, `docker start lobechat` brings it back and removes nothing. The check block prints this `FINDING` for every stopped container named `lobechat`, an old one too, whatever its image. The only `KEY_VAULTS_SECRET` may be in it, so keep it. The one exception is a new container that failed on the port, as described below.
- **`FINDING` about another image, or Docker's message that the name is in use:** an older container still has the name, and Docker made no new one. Do not remove the old one. For an update go by **To update a LobeChat** above, which ends the old one first and changes the version in both blocks. If the old one has ended, or the new one gets a new, empty database, start the new one under another name, as said above.
- **Docker said that port 3210 is taken:** another container can still hold the port, for example one from an earlier form of this guide, which has no name `lobechat`. In the run, with a made-up old container on the port, the launch block ended with 125. Docker had then made the new container. Only directly after this message about the port, remove that new container with `docker rm lobechat`, or with the other name that you gave it; its secrets are in the two files. If the message says that the name is in use, remove nothing: the point above holds. Then find the old one with `docker ps -a` and keep it. If it uses the same database, go by **To update a LobeChat** above; if not, start the new one on another port, as said above.
- **A `started=` time that is not a moment ago:** the old container still answers, and nothing was updated.
- **`gave no HTTP 2xx or 3xx answer`:** the container runs, but LobeChat does not serve. An HTTP 5xx code counts as no pass too. A first start or an update runs the database migrations first. By the vendor's Docker page, a log line that begins with `Hono runtime ready at` means that the server has started. The log of the run held that text too.
- **`could not read`:** no container has that name, or your account may not use Docker. Docker's own message stands above the line.

A pass does not test the login, the allowlist or the value of `JWKS_KEY`: by the cited code LobeHub parses that key when it uses it, and this guide did not establish that a bad one stops the start. It does not show that the database still works later, so run the block again when something seems wrong. It also says nothing if your `docker` command talks to another machine.

**What was run.** On 29 December 2026 the command blocks of this section ran as they were printed then, on a throwaway Ubuntu 24.04 runner with Docker 28.0.4, the official image and a real database. All 263 checks of that run ended as expected. The claims `lobe-launch-run`, `lobe-db-run` and `lobe-up-run` at the end of this guide record it as demonstrated. `bash` read each block from a file, and the prompts got their answers from a file, not at a terminal.

**A second run on that day** used `lobehub/lobehub:2.3.12`, `paradedb/paradedb:0.28.4-pg17`, Ubuntu 24.04 and the real Docker. In it the launch block refused a published `AUTH_SECRET`, a published `KEY_VAULTS_SECRET` without the third value and an example address in the allowed list, and the check block passed after a start.

**The launch block has changed since both runs.** Since the second run only one message is new: it says to move a `db.env` of another mode aside, not to delete it. The refusal with that message ran on 31 December 2026 (UTC), with a stand-in for `docker` only: with a `db.env` of mode `0644` the block ended with 2. The start in this form ran on 30 December 2026 with the real Docker, LobeHub 2.3.12 and a new database, with the `--network` line added: the block ended with 0, and the check block printed `pass:`. After the first run came the refusals of published secrets, of `:password@` in `db.env` and of an example address in the allowed list. The `db.env` block refuses `:password@` since then too: as printed here it did so later on 29 December 2026, with status 2 and no file.

- **What differed from the printed text:** on the `set --` lines stood a client ID that belongs to nobody. For each start with the real Docker, a small script added `--network` to the `docker run` line, because joining the database's network is your part. It changed nothing else there.
- **What ran with a stand-in:** the launch block's refusals, and its starts to test which `APP_URL` it accepts, used a stand-in for `docker` that starts nothing and writes down each call. For a missing tool, the block got a `PATH` without it. Small stand-ins for `curl`, `npm`, `ls`, `awk` and `docker` failed or handed over something wrong. All else used the real tools.
- **The images:** `lobehub/lobehub:2.3.12` had the digest `sha256:46dc722608f5f69380b9a06db5aea16edc3bca1be308b12ae8e68b04d8043745`. `paradedb/paradedb:0.28.4-pg17` had `sha256:eb163aa2c6e738f9b0b4a2f96dff2d21133bfe857684222bc4e54a3df7f05255`, and on that day the vendor's `latest-pg17` had the same one.
- **The database** was a new, empty container of that second image, in one Docker network with LobeChat, with the start settings named above and no published port.
- DEMONSTRATED: the block that makes `lobechat-key`, refused against accepted, in that run. Without `curl`, `sha256sum` or `npm`, and with a `lobechat-key` already there, it ended with 2 and named the reason. It ended with 3 and named the reason when the folder could not be made, the download failed, the script was another one, `package.json` could not be written, or `npm` failed. With the real script and the real `npm` it ended with 0. Under a `umask` of `022` the new folder still had mode `0700`, and `node_modules` held only `jose` 6.3.1.
- DEMONSTRATED: the key block, refused against accepted, in that run. Without `node` or `ls`, and outside the folder `lobechat-key`, it ended with 2, named the reason and wrote no key file. In a scratch home folder with a default ACL it ended with 3 and said that the file is not mode `0600`. In one without it the block ended with 0, and the new file had mode `0600` and held one RS256 key on one line. A second run ended with 2.
- DEMONSTRATED: the block that makes `secrets.env`, refused against accepted, in that run. An empty client secret, a placeholder, a `JWKS_KEY` without braces and a missing `openssl` each ended with 2, and a prompt without an answer with 3; nothing was made. With a default ACL on `~/.config/lobechat` it ended with 2 and wrote no file. Otherwise it ended with 0, with mode `0600` for the file, `0700` for its folder and the four names in it. A second run ended with 2 and left the file as it was.
- DEMONSTRATED: the block that adds `JWKS_KEY`, refused against accepted, in that run. Without a `secrets.env`, and with one that has the line already, it ended with 2. On a file of mode `0644`, without and with a `JWKS_KEY` line, it ended with 2 too, and it changed none of these files. With mode `0600` it ended with 0, and the file was then equal to one that the first `secrets.env` block had written whole.
- DEMONSTRATED: the `db.env` block, refused against accepted, in that run. It ended with 2 without the folder, for an address that is not PostgreSQL, for the vendor's example password, for eight forms of an example address, for a slash at the end, and with a `db.env` already there. Four other addresses, and no address, ended with 0, with mode `0600` and the `APP_URL` line as given.
- DEMONSTRATED: the launch block, refused against accepted, in that run; the refusals ran with the stand-in for `docker`. With a `secrets.env` of mode `0644`, and then of `0640`, it ended with 2 and named the mode. It also ended with 2 without `secrets.env`, without `db.env`, with a `db.env` of mode `0644` and without `ls`, and with 3 when `ls` failed. Each of the four secret lines missing or doubled, a further line, a name without a value and a placeholder ended with 2. So did a second `DATABASE_URL` line, a comment in `db.env` and the eight example addresses. After a refusal the stand-in had recorded no start; with four other addresses, and with none, it recorded one each time. With the real Docker, both files private and `db.env` as its own block writes it, the start was accepted and the block ended with 0.
- DEMONSTRATED: the check block, container down against container up, in that run. Without `DATABASE_URL` the block ended with 1 and `FINDING: the container lobechat is not up`, and the container's log named `DATABASE_URL`. The launch block refuses such a start, so `docker` got the same options directly, without `db.env`. Without a container the block ended with 3. With `DATABASE_URL` alone it ended with 0 and its `pass:` line.
- DEMONSTRATED: the check block on a stopped container, in that run. After `docker stop`, port 3210 refused the connection on the host itself, and the block ended with 1 and the same `FINDING`.
- **Seen in one state only:** while LobeChat ran, `ss` listed no address other than `127.0.0.1` for port 3210.
- **From an earlier run of that day alone:** the exit code 1 of the container without a database, and the 302 for `/`. That run had seven of the blocks, three of them in an older form.
- **Not run:** a confirmation mail that arrives, a sign-in with Google and its refusal for an address outside `AUTH_ALLOWED_EMAILS`, a passkey, an update of an existing database, and a look from another host.

The block refuses the placeholder, an empty value, whitespace or a control character, and an address at `example.com`, `example.net` or `example.org` on the `set --` line. It checks first that `~/.config/lobechat/secrets.env` is a regular file and not a symlink, so a FIFO in its place can neither block the check nor be read by it. It refuses a file of any mode other than `0600`, and the list above says which values to replace then. It then reads the file as text (`grep -a`: without `-a`, a NUL could make a malformed line look valid to grep) and refuses to start unless the file holds exactly one line for each generated value, exactly one client secret line and exactly one `JWKS_KEY=` line whose value starts with `{`, ends with `}` and holds no control character, with no line other than those four and no placeholder. The block makes that check because at v27.5.1 an env-file line holding only a name takes its value from the CLI's own environment, which would bring back the channel the file replaces. It uses the count that `grep -c` prints even when `grep` finds no matching line, so a file missing a line gives a count of 0 and is refused with 2, as is one with a duplicated line; when `grep` fails, as when it cannot read the file, the block says that it could not check and stops with status 3. It gives the same result in a shell that has `set -e` on. The patterns for the two generated values, `KEY_VAULTS_SECRET` and `AUTH_SECRET` (the client secret and `JWKS_KEY` are prompted, not generated), spell out their ASCII character sets rather than ranges such as `A-Z`, whose meaning can depend on the locale. The client secret and `JWKS_KEY` patterns are the exception and depend on the locale: their `[^[:cntrl:]]+` refuses only control characters, and the locale decides which characters are control characters, as it does for the other `[:cntrl:]` checks, in the block that creates the file and on the `set --` line. A key of another shape from an existing deployment needs the matching pattern relaxed.

The block also refuses the example values that the vendor's files print for these secrets: three working base64 keys, the word used for building the image, rows of `x`, and a `JWKS_KEY` with the published `kid` or with three dots in place of its keys. It knows each by a part of its text and never prints the value. It cannot know the published `JWKS_KEY` under another `kid`, or a value from a page that this guide has not read. The vendor's own start check only warns about its old `JWKS_KEY`, and the check block here does not show that warning.

This moves the secrets out of argv, not out of reach. Docker hands them to the container as environment variables, so anyone who can use the Docker socket can read them back with `docker inspect`, which returns the container's configuration with its `Env` list, for as long as the container exists, running or stopped; and the same user as the container's process, or root, can read them from that process's `/proc/<pid>/environ` for its whole lifetime. Socket access is root-equivalent already ([container-hardening.md](container-hardening.md)); grant it to nobody you would not trust with these keys. `-e NAME` with no value would keep them out of argv as well, but only under rule 7's guarded one-command prefix assignment, never an `export`, and the values would then sit in the CLI's own environment too. Neither form erases a value already recorded in shell history, tracing or a log.

The block checks `~/.config/lobechat/db.env` too, before it hands the file to `docker` with its own `--env-file`. The file must be a regular file, not a symlink, with mode `0600`. It must hold exactly one `DATABASE_URL` line, at most one `APP_URL` line and no other line, not even a comment. A placeholder, the vendor's example values and an `APP_URL` on an example address are refused. The block prints no value from the file. It tests only the form: a wrong host, name or password passes here, and only the check block then shows that LobeChat is not up.

MFA: enforce it at your proxy's own login and at whichever SSO provider you list in `AUTH_SSO_PROVIDERS`; LobeHub's authentication page names no second factor of LobeChat's own.

**In the server code at v2.3.12, SSO-only mode does not turn passkeys off.** The release notes add passkeys on the web, with which users can sign in (PR 25502). `AUTH_DISABLE_EMAIL_PASSWORD=1` turns off the password, email code and magic link sign-ins (`define-config.ts` lines 122 to 128, 201, 380 and 400). The passkey plugin is added with no condition (lines 381 to 392). The files read hold no setting that turns it off: `packages/env/src/auth.ts` names no passkey variable, and `passkey.ts` in `business-server` only sets the domain (lines 6 to 14).

**A passkey cannot make a new account.** This was read in the source, not run. LobeHub hands `@better-auth/passkey` 1.7.16 no `registration` option (`plugins/passkey.ts` lines 63 to 77), so the plugin's default holds: adding a passkey needs a session. Both steps that add one, `generate-register-options` and `verify-registration`, take only a signed-in person whose session is fresh (`routes.ts` lines 219 to 226 and 625 to 633). So `AUTH_ALLOWED_EMAILS` still guards the first entry.

By this guide's reading, a person who has signed in once can add a passkey and later sign in without your provider and its second factor. Closing the account at the provider may then not end that person's access to LobeChat. Not established: whether the sign-in page offers a passkey. In the code read, nothing checks `AUTH_ALLOWED_EMAILS` again at a passkey sign-in: the passkey plugin's sign-in code holds no such check (`routes.ts` lines 880 to 1064), and `email-whitelist.ts` acts only on new accounts and changed addresses. No run showed this.

**The list is not checked either when somebody who has an account signs in with Google again.** This was read in the source, not run. LobeHub v2.3.12 pins Better Auth 1.7.16 (`package.json` line 385). Its sign-in code looks for the Google account first, and opens a session for the user that it belongs to (`link-account.ts` lines 229 to 262, 310 and 670). That way makes no account and changes no address, and `email-whitelist.ts` checks only these two (lines 76 to 98). Better Auth has a check of its own for each such sign-in, `user.validateUserInfo` (`link-account.ts` lines 421 to 427), but `define-config.ts` does not set it (lines 321 to 335). So an address off the list keeps out new accounts, not a person who has one. Not read: the code of the `expo` plugin, and plugins that a caller hands to `define-config.ts`.

### Before you open the address to everyone

**Try it before you open the address to everyone.** Google and the passkey both need the host in `APP_URL`: the passkey's domain comes from it (`define-config.ts` lines 90 to 97 and 389), and without it that is `localhost`. This test was not run here.

1. Set `APP_URL` in `db.env` by hand, without deleting the file, and let your proxy serve that host to your own IP address only.
2. Put the full address of a test account in `AUTH_ALLOWED_EMAILS`. No domain on the list may cover it, or taking the address off changes nothing. Both settings need a new container: start it with the launch block. If a container that this block started is already there, and its secrets are in the two files, first run `docker stop lobechat`, then `docker rm lobechat`. Do this only where no service, timer, path, socket, cron job or update tool starts it (not run). Where one does, end it by [the closing order](docker.md#the-closing-order) instead, also if nobody could reach it, without the revoking. Turn that starter on again only once it starts the new container (not run). Keep any other container, which must not use the same database, and give the new one another name and port.
3. Sign in with Google as the test account, add a passkey, sign out, and sign in with the passkey. This must work. If it does not, stop here: the rest would prove nothing.
4. Take the address off the list. If the launch block printed `Docker accepted the start` for this container during this test, its secrets are in the two files: run `docker stop lobechat`, then `docker rm lobechat`. Do this only where no service, timer, path, socket, cron job or update tool starts it; where one does, go by step 2 (not run). Keep any other container and give the new one another name and port. Start the new one with the launch block and run the check block. Then sign out and sign in with the passkey. Sign out again, and sign in with Google.
5. If one of the two works, taking an address off the list does not end that person's access. By the source read above, the sign-in with Google will work. This guide found no step in v2.3.12 with which an operator bans or deletes one account. So before you publish the address, put a login at your proxy that you can close for one person.
6. If both fail, that alone proves nothing. Put the address back, make a new container as in step 4 and try both once more: only when both then work does the list look like the cause.
7. At the end, delete the passkey while you are signed in as the test account, if LobeChat shows you a way. By the source, only the signed-in owner can delete a passkey (`routes.ts` lines 1148 to 1198). Whether a page offers it was not read. Then remove the address from `AUTH_ALLOWED_EMAILS` for good, and make a new container as in step 4, because the running one keeps the old list. This guide found no step with which an operator deletes the account itself. So count it as one that can still sign in, and keep the login at your proxy closed for it.

**When you remove a person, close their login at your proxy, and keep it closed in every case.** Take the address off the list too. If the launch block made the running container and its secrets are in the two files, stop and remove it, and start it anew under the same name. If a service, timer, path, socket, cron job or update tool starts it, end it as step 2 of the test above says instead (not run). By the code read, that stops only a new account: the person can still sign in with Google. This sign-in was read in the code and not run. If the Google account is one that you manage, close it as well. That alone is not enough, because a passkey needs no Google account and a session that is open can go on.

- **If you have no login at a proxy,** taking the address off the list does not lock the person out, and this guide knows no step in LobeChat that does. So put such a login in front first, and close it for this person.
- **The closed login helps only while your proxy is the only way in.** Port 3210 must be published on `127.0.0.1` alone, which the check block above tests for the container `lobechat`. By this guide's reasoning, an old container that still runs, a tunnel, or a path that your proxy serves without the login leads past it.
- **How long an open session lives is not established.** A comment in LobeHub's code speaks of 7 days after the sign-in, and of a refresh that is there to extend the session (`deferred-session-refresh.ts` lines 7 to 11). The file with the session settings, `session-options.ts`, was not read, and nothing was run. Whether your proxy ends its own open session when you close a login was not looked at either: see its documentation.
- **An API key that the person made may go on working.** In the API key code read for v2.3.12 (`openapi/src/middleware/auth.ts` lines 80 to 123, `trpc/src/lambda/context.ts` lines 48 to 81, `database/src/models/apiKey.ts` lines 13 to 25), this guide found no check for a banned owner, and nothing was run. So let no path to the API past the login at your proxy.

**Then look at their passkeys.** Look into LobeChat's database by hand. The passkeys are in the table `passkey`, whose column `userId` names the owner (`betterAuth.ts` lines 103 to 130). By the code read, a passkey sign-in without a record there is refused (`routes.ts` lines 961 to 975 and 1024 to 1026). If there is a record with the ID of that person's account, the person can sign in without Google. If there is none, no passkey opens the account for now: while a session from the last day is open, the person can still add one. This check was not run.

This guide found no step in v2.3.12 with which an operator bans one account, deletes it or ends its open sessions. Better Auth's routes for that ask for an account with the role `admin`, and nothing that this guide read gives an account that role. A change by hand in the database was not tried.

The v2.3.12 notes put an MCP server at `/mcp` on your own address, for an API key or an OAuth sign-in; its route file has no check of its own (`route.ts` line 4) and a comment in `server.ts` (line 265) says the caller is already authenticated, so whether it refuses a request without a token is not established, and your reverse proxy publishes `/mcp` with everything else. So refuse `/mcp` and every path below it at the proxy, unless you use it and have seen your own server refuse a request without a token.

## Chainlit

Chainlit applications are public by default: no login, no gate, anyone who reaches the port gets the chat. Set `CHAINLIT_AUTH_SECRET` (generate one with `chainlit create-secret`; changing it logs out every user) and implement at least one auth callback: password authentication, OAuth, or header-based authentication. A callback that returns `None` refuses the login. The vendor's authentication overview names no second factor, so this guide counts on none; put it behind an identity provider that enforces a second factor, or an [Authelia](https://www.authelia.com/)-fronted proxy. **If a Chainlit app runs or ran open without a callback, close it first:** in Docker by [the closing order](docker.md#the-closing-order), else turn off its service and whatever else starts it, and stop it. `ss -tlnp` must then show no listener of it. Revoke its provider key at the provider as soon as the app is paused or stopped, and look at the key's use. Then start the app on `127.0.0.1` alone, with the callback, in Docker as a new container and never the ended one. Put a new key in only when it refuses you without a login. If it does not start without a key, give it a made-up one for this test (not run).

```python
import hmac
import os
from typing import Optional

import chainlit as cl

# Read the credential from the environment, never from source. Chainlit's own example
# compares a literal "admin" against a literal "admin", which is a demonstration rather
# than a deployment. These two names are this application's own, not Chainlit's.
# Indexing os.environ raises KeyError if either is unset, which stops the process before
# the callback is ever registered; the explicit test is for a variable that is SET and
# empty, which indexing accepts and which would otherwise be a usable password.
EXPECTED_USER = os.environ["CHAINLIT_USER"].encode()
EXPECTED_PASSWORD = os.environ["CHAINLIT_PASSWORD"].encode()
if not EXPECTED_USER or not EXPECTED_PASSWORD:
    raise SystemExit("CHAINLIT_USER and CHAINLIT_PASSWORD must both be set and non-empty")


@cl.password_auth_callback
def auth_callback(username: str, password: str) -> Optional[cl.User]:
    # compare_digest avoids content-based short-circuiting, so it does not leak how much of
    # the password was right; Python notes it can still reveal "the types and lengths of a
    # and b, but not their values". Both comparisons run before the `and` so that a short
    # circuit there cannot reveal which half failed. The callback as a whole is not constant
    # time and does not need to be; the point is that the secret is not compared with ==.
    ok_user = hmac.compare_digest(username.encode(), EXPECTED_USER)
    ok_password = hmac.compare_digest(password.encode(), EXPECTED_PASSWORD)
    if ok_user and ok_password:
        return cl.User(identifier=username)
    return None
```

That is one shared credential, which is a gate on the deployment rather than user accounts: everyone who gets in is the same `identifier`, and there is nobody to revoke individually.

Rotating it is two steps, not one. Changing the environment variable does nothing until the process restarts, because the value above is read once at import. And a new password stops future logins without ending current ones: Chainlit issues a session token signed with `CHAINLIT_AUTH_SECRET`, and that secret, not this password, is what invalidates the sessions already handed out. Change both when you mean to lock everyone out.

For real accounts, this callback is one of the options rather than the only one. Chainlit also supports OAuth and header-based authentication, which move the decision to an identity provider and are usually the better answer ([identity-providers.md](identity-providers.md), [oidc-integration.md](oidc-integration.md)). If you do manage passwords yourself, Chainlit persists user records but provides no password-account management, so the store and the verification are yours: keep a per-user hash from a slow algorithm, Argon2id for anything new, and call it inside this callback in place of the comparison above. The vendor's own advice is the short version of this, "hash password before storing them". A shared service credential still belongs in the environment ([secrets.md](secrets.md)); a per-user password hash belongs in the account store.

## OpenHands

**Use Agent Canvas.** The vendor's setup page now calls the `docker run` line that starts `openhands/openhands`, and the launcher `openhands serve`, the "deprecated legacy local GUI". It says that the launcher is "no longer actively maintained", and that the page will be removed. It names Agent Canvas as the maintained local installation. If you still run the old GUI, change to Agent Canvas. The vendor's line for the old GUI mounts `~/.openhands`, the folder that Agent Canvas uses with npm and npx too. What Agent Canvas does to an old folder is not established. If somebody could reach the old GUI who should not, take the point on that under **What mounts the Docker socket** below, and do not start Agent Canvas on this host. Otherwise take this order before the first start of Agent Canvas (not run). First pause the old GUI and each container that it started for conversations, and save them, as **Until you have changed over** below says. Then copy the whole `~/.openhands` into a folder that only you can open, and look that the copy is there. Only then end the old GUI and those containers, as that point says, and see that `docker ps` shows none of them. Never run both on that folder. All of this section rests on the vendor's pages as read in December 2026; nothing in it was run.

**Who can use it.** Agent Canvas "uses one shared permission scope", says the vendor's FAQ: "Everyone with the backend's API key has the same full access". So use it alone, or with a small team that needs no separate permissions. Roles and single sign-on belong to OpenHands Enterprise. The agent runs shell commands and reads and writes files, so give the key to nobody to whom you would not give a shell.

**Where it runs decides what it can reach.** Installed with npm or npx, the agent runs directly on your machine with the permissions of your account. In Docker it reaches the folders that you mount. The FAQ says that broad mounts, privileged mode, host networking or access to the Docker socket weaken the container.

**The steps below were never run here.** This guide has started neither Agent Canvas nor the old GUI. The commands, settings and addresses come from the vendor's pages, or are this guide's reading where it says so. Look at the result on your own host with the OpenHands check under [Verify](#verify) before anyone else can reach it.

**In Docker, keep the port on loopback (never run here).** Publish it as `-p 127.0.0.1:8000:8000`, as the vendor's own Agent Canvas lines do. The page is then at `http://localhost:8000/canvas` on that machine.

- **Leave out `AGENT_CANVAS_ALLOW_LAN_SESSION_KEY=true`.** One of the vendor's lines sets it. It puts the session key into the page, so whoever reaches the page gets the key. The vendor allows it only with the port on `127.0.0.1`, and says to leave it out behind a proxy or tunnel. Without it the page asks for the key.
- **The key:** the vendor describes how to read the one that the container made, and how to set your own in `LOCAL_BACKEND_API_KEY`. The key of your model provider does not open the page.
- **The image:** the vendor's lines use the tag `latest`. Take a numbered release instead. The newest one in the side menu of the vendor's pages was 1.59.0 when checked in December 2026; a later release is meant too. Whether the image has a tag of that number was not checked. If you ran `latest`, it may be newer than 1.59.0: look up its version first, and do not open its data with an older one (not run).
- **If others could reach your Agent Canvas or its page,** take these steps in this order (not run):
  1. **Pause and close it.** Pause every container that it started for conversations, and Agent Canvas itself if it runs in Docker: look with `docker ps`, then run `docker pause REPLACE_WITH_CONTAINER` for each. If it runs on the host, close port 8000 with the two `INPUT` rules under **A separate database whose port is open** in [the closing order](docker.md#the-closing-order), one for IPv4 and one for IPv6, with `8000` as the port. `ufw` can leave an open connection alive. Without `iptables`, use the host's own firewall ([host.md](host.md)). Close each proxy or tunnel that leads to it too. Before each later step look with `docker ps`, and pause each new container that it started.
  2. **See how far it could reach.** Count the whole host as taken over if Agent Canvas ran with `--privileged`, with the Docker socket mounted or with a container for each conversation, or if its account may use `sudo` or `docker`. Then close the host at once, as the point on the old GUI below says for your kind of machine. Right after that, whatever you could close, and without waiting for anyone, revoke the model provider's key and every other token and login that was kept on this host, from another device. Only then go on with step 3 (not run). Otherwise count the account that ran it as touched, or in Docker the volume and the mounted folders (this guide's inference).
  3. **Turn off each timer, path, cron job or update tool that can start it,** as the points under **Pause it** in [the closing order](docker.md#the-closing-order) say. A service or a process manager waits for step 5: what the end of the launcher does to the conversation containers was not looked at, and it may delete them. If it runs on the host and has started no container, there is nothing to wait for: end it now, as step 5 says, then go on with step 4.
  4. **Revoke the model provider's key at once,** and every other token and login that it could read, such as Git tokens, SSH keys and cloud logins. Do it from another device, or from an account on this host that it could not reach (not run).
  5. **Copy what you need, then end it.** Take every paused container through the closing order, which saves, copies and only then ends it. Before you start anything on a copy, also a second container, look through it and take out what you did not put there, as step 6 says (not run). If the host counts as taken over, set up a new host before that end, look at the copies there only, not in a second container here, and leave each container paused until you have seen them there. If Agent Canvas runs on the host, end it directly after the `docker kill` of the last conversation container. Before that kill, look for its service, timer, path and socket with `systemctl list-unit-files`, once in a root shell and once with `--user` as its account. Turn them off on one line, directly after the kill: `systemctl disable --now REPLACE_WITH_SERVICE REPLACE_WITH_TIMER`, each name with its ending, and with `--user` for a user service. Turn off a process manager too, and only then stop a process that still runs. `ss -tlnp` must show no listener of it, and `docker ps` none of its containers, now and after two minutes. If the host counts as taken over, then go on with the point on the old GUI below: take the old host off the network, and replace every secret that was kept on it. Take steps 6 and 7 on the new host only, for the copies and the new secrets.
  6. **Look for what you did not put there,** in the account, the volume and the mounted folders, before you start anything on them again. If it ran on the host, look in the `crontab` of its account, `~/.ssh/authorized_keys`, shell start files and user services, and take out what you do not know. Then end every process of that account that you do not know: `ps -u REPLACE_WITH_ACCOUNT -f` lists them. Then look in all these places, the volume and the mounted folders too, and at `ps` once more. Go on with step 7 only when nothing came back; if something did, put no new secret into that account and use a new one. Safer in every case: use a new account, and put the new secrets of step 7 only there.
  7. **Replace every secret that the account, the volume or the mounted folders could give,** such as SSH keys and cloud logins, and what was stored in Agent Canvas. Set a new `LOCAL_BACKEND_API_KEY`, in Docker in a new container on the same volume, because the old generated one is used again from the same volume. Put the new provider key in last.
- Settings, secrets and conversations lie in `~/.openhands` for npm and npx, and in the `openhands-data` volume for Docker. Before an update of the container, read [Before an ordinary update](docker.md#before-an-ordinary-update). For npm and npx this guide has no tested update: stop Agent Canvas and copy `~/.openhands` first (not run). If it started containers for conversations, first pause each one, save its settings and copy its data, as that part says for a container with `true`: the end of Agent Canvas may delete them (not run).

**What mounts the Docker socket.** The old GUI does: the vendor's line holds `-v /var/run/docker.sock:/var/run/docker.sock`, and access to that socket is equal to root on the host ([container-hardening.md](container-hardening.md)). That line also publishes `-p 3000:3000` on every address. The Agent Canvas lines on the pages read here mount no socket.

- **If somebody could reach the old GUI who should not, count the whole host as taken over.** Pause the GUI at once, and every container that it may have started (look with `docker ps`). Right after that, close the host in the way that the list under this point gives for your kind of machine. A firewall may leave connections alive that are already open. So right after that, whatever you could close, and without waiting for anyone, revoke the model provider's key and every other token and login that was kept on this host, from another device (not run). Then turn off each timer, path, cron job or update tool that can start it, as the points under **Pause it** in the closing order say. If the launcher `openhands serve` started it, leave the launcher running until the kill: what its end does to the container was not looked at. Then close the GUI with [the closing order](docker.md#the-closing-order) (not run). Look at any copy on the new host, not on this one; with `--rm`, leave the container paused until you have seen it there (not run). Before you start anything on a copy, also a second container, look through it and take out what you did not put there, as step 6 for Agent Canvas above says (not run). Take the old host off the network as soon as you have what you need from it, and start nothing on it again. Set up a new host, and replace every secret that was kept on the old one (advice, not run).
  - **Your provider has a firewall for inbound and outbound traffic:** close the host there to all but your own address, both ways, over IPv4 and IPv6. Once the keys are revoked, test IPv4 and IPv6 from a machine with another address: ask for SSH and for each port of the app, and none may take the connection. If one does, correct the firewall rule (not run).
  - **A machine at home or in an office:** take it off the network, cable and Wi-Fi, work at its own keyboard, and carry your copies out on an external drive. If you cannot get to it, ask somebody who can to take it off. Say that the machine must not be restarted or switched off (not run).
  - **A rented server without such a firewall, or with one for inbound traffic only:** first sign in at the provider's web console, then cut the network from there, never over SSH, which would lock you out. As root, run `ip link set REPLACE_WITH_INTERFACE down` for each interface that `ip -br addr` shows, except `lo` and Docker's own. If the app or its launcher was started in an SSH window, the cut can end it, and what that does to a paused container was not tested: save and copy directly after the revoking (not run). If you cannot sign in at the console, ask the provider to cut the network. Tell it that the machine must not be restarted or switched off. Ask it too how your copies get to the new host, for example on a disk that it attaches there, and never start the new host from that disk. If it has no such way, first close inbound traffic to all but your own address, if the provider can. Then turn the network on again only while you copy them out: bring the interface up, and see that it has its address and its route again. If one is missing, start the host's network service again; do not restart the host (not run).
- **Until you have changed over:** use `-p 127.0.0.1:3000:3000` for the old GUI, and count it as root on that host. It has no login of its own: reach it only through an SSH tunnel or a proxy with a login. A running container takes a new port only when it is made anew, and the vendor's line starts it with `--rm`: if somebody can or could reach it who should not, the point above holds, and you do not make it anew on this host; otherwise do first what [Before an ordinary update](docker.md#before-an-ordinary-update) says for a container with `true`. If a service, timer, path, socket, cron job or update tool starts it, take the closing order instead, also if nobody could reach it. In both cases first pause each container that the GUI started for conversations, save its settings and copy its data, as for a container with `true`: the end of the GUI may delete them (not run). What it keeps in the container alone was not looked at, and the saving block of the closing order does not save it. Whether it works without the socket is not on the page.
- **Containers for the agent:** to let the agent use Docker, the vendor starts Agent Canvas with `--privileged`, and says that this "substantially weakens the isolation". Leave it out, or use a machine that you can afford to lose.
- **A container for each conversation:** in this mode Agent Canvas stays on the host, and its account must be allowed to run `docker`. By this guide's reading that account is then equal to root.

**Outside Docker, close the port before the start (never run here).** First close port 8000 to other hosts in the host's firewall, for IPv4 and IPv6 ([host.md](host.md)). The vendor's page for a VM asks for the same order: "Before starting Agent Canvas, restrict inbound traffic". Then start it, and look at the address with `ss -tlnp`. The vendor says that `agent-canvas --backend-only` starts on `127.0.0.1:8000`. For plain `agent-canvas` it names only `http://localhost:8000`, and its page for phones opens the same start at the machine's Tailscale address.

With `OH_CONVERSATION_RUNTIME=docker` or `OH_CONVERSATION_RUNTIME_SELECTABLE=1` the launcher listens on `0.0.0.0`, says the vendor, so that the conversation containers can reach it. `OH_BIND_HOST` sets another address. Whether those containers still work with `127.0.0.1` there is not on the page, so in this mode the firewall must hold. Allow port 8000 from Docker's own networks only: by this guide's reading, a rule that closes it on every interface can cut those containers off too. The conversation containers publish their own API on `127.0.0.1` only, says the vendor's page on [Docker execution](https://docs.openhands.dev/openhands/usage/agent-canvas/backend-setup/docker-execution).

**From another computer (never run here),** use an SSH tunnel: `ssh -L 8000:127.0.0.1:8000 YOUR_USER@YOUR_SERVER`, then `http://localhost:8000`, or `http://localhost:8000/canvas` with the Docker image. If you need a public address, the vendor asks for three things: `--public` with a strong `LOCAL_BACKEND_API_KEY`, HTTPS, and a firewall, VPN or login in front. The login in front does not replace the key. A proxy with its own login is also what tells people apart, because the shared key does not ([fronting-auth.md](fronting-auth.md)).

**What the pages read here leave open:** a way to give each person an own key in Agent Canvas, a second factor, and how to take the data of the old GUI over.

## Verify

REASONED: the cited UI binding references support this host-side inventory, which is prose rather than part of the block below, because it runs on the UI's host and the block runs from another host. On the UI's host, run `ss -tlnp` and read every listener: 3001 for AnythingLLM, 3210 for LobeChat, your Chainlit port, and 8000 for Agent Canvas or 3000 for the old OpenHands GUI, each UI on 127.0.0.1 only. The block below probes 3210 alone from another host, so for every other port this list is the only check here. For LobeChat, also run the check block of its section there, right before and right after the port probe below: a refusal from another host counts only while that block ends with `pass:`. The authoring host lacks an isolated network namespace for authorized live listeners, so no listing is recorded from it. In the run of LobeChat described in its section, on a throwaway runner, `ss` listed no address other than `127.0.0.1` for port 3210.

REASONED: this check covers the OpenHands section; the vendor's pages describe the settings, and no Agent Canvas was available here. On its host, run `ss -tlnp` and look at port 8000: `127.0.0.1:8000` or `[::1]:8000` is the wanted state. Any other address, such as `0.0.0.0:8000`, `*:8000`, `[::]:8000` or one of a LAN or Tailscale, is open to other hosts unless the firewall closes it; for a port that Docker publishes, see [Who can reach it?](docker.md#who-can-reach-it). With a container for each conversation `0.0.0.0:8000` is expected, so test the firewall there: from another host, `curl -q -g -v --noproxy '*' --connect-timeout 5 --max-time 20 http://REPLACE_WITH_YOUR_IP:8000/` must name a refusal, or a timeout of the connection, for your own address. Ask over IPv4 and over IPv6, with the IPv6 address in brackets. `Operation timed out` means open, as for port 3210 below. A name that does not resolve is no result. For a container, run `docker container inspect --format 'privileged={{.HostConfig.Privileged}} ports={{json .HostConfig.PortBindings}} mounts={{json .Mounts}}' REPLACE_WITH_CONTAINER`. Wanted are `privileged=false`, `"HostIp":"127.0.0.1"` and no mount of `/var/run/docker.sock`. `ports={}` can mean the host's network: then only `ss` and the test from outside count (not run). The old GUI, started with the vendor's line, shows that mount and an empty `HostIp`.

REASONED: this rests on this guide's reading, and in runs of 30 December 2026 some requests to LobeChat 1.143.3 got `401` while others were served. For LobeChat a 401 to the API request below does not prove a login: one path can refuse while the page and the chat stand open. So ask at your public address, over IPv4 and IPv6, without signing in, for the page and for another path: your proxy must ask for its login both times.

REASONED: if the block below prints `curl exit 52` or `curl exit 56` for port 3210, treat the port as open. These codes, an empty reply and a failure while receiving, usually mean that the port took the connection. The block calls them inconclusive and that part ends with 3 (this guide's reasoning, not run).

REASONED: what a refusal looks like: in the runs of 29 December 2026 a closed port gave `exit=7` and `Failed to connect to 127.0.0.1 port 3210 after 0 ms: Couldn't connect to server`. With your own address in it, that text is the refusal which the block asks for. A missing route may read the same, so the test host must reach another port of that address, such as your proxy's or SSH (not run).

REASONED: following block; isolation comparison, listener and external-reachability checks, API authentication, proxy TLS/login, LobeChat registration and multi-user isolation follow the cited UI binding/authentication references, LobeChat AUTH_ALLOWED_EMAILS source, AnythingLLM workspace roles and linked pgvector guidance. No live UI/RAG deployment, external test path or paired identities are available, and the authoring host lacks an isolated network namespace for authorized live listeners. The API request uses `-sS -o /dev/null -w '%{http_code}\n'`, so it prints the status code and no response body. In a run of 29 December 2026 with a host name that did not resolve, it printed `000` and curl's error. The curl manual does not say what `http_code` prints when no response arrives. The proxy probe uses `-sSI` rather than `-sI` because the manual says `-s` shows no error messages and `-S` with it shows an error message if curl fails, so a TLS, DNS or connection failure prints curl's error instead of nothing. The second part refuses `example.com`, `example.net`, `example.org` and their subdomains; its refusal of these names was not run. The current form leaves the listener inventory to the section's first paragraph. A refusal or timeout on port 3210 without `LOCAL_PASS_SEEN` as the port part's second value counts as inconclusive. A text that begins with `Operation timed out` is a finding: by this guide's reading curl writes it only after the connection was made, so the port is open. A connection that was never made reads `Connection timed out` or names the connection in another way. The whole block has one exit status: 1 if port 3210 answers with an HTTP code or takes the connection and stays silent, 3 if a request fails or port 3210 is inconclusive, 2 if a guard refuses and nothing was found or failed, and otherwise 0. A refusal or timeout on port 3210, an API answer other than 401, for LobeChat a 401 too, the proxy's headers and the LobeChat registration check are left for you to judge, and the block's last line names them. The block's first command is its bash check: `shopt -u nocasematch` refuses with 2 in a shell without bash's `shopt`, such as dash, before any part or probe runs. In bash it also turns off an inherited `nocasematch`, so the first part matches letter case exactly. On 31 December 2026 (UTC) the port 3210 part and the two requests to the public host, with address and host name filled in, and LobeChat's check block ran with stand-ins for `curl` and `docker` and no live LobeChat. The check block also ran against a real LobeChat on 29 December 2026, as its section records. In the second run named there the block below, in the form before the branch for a name that does not resolve in time, ran too, with a real LobeChat on the runner: an answer on port 3210 ended with 1, and so did a listener that stays silent. A refused connection ended with 3 without and with `LOCAL_PASS_SEEN`; with it, the 3 came from the part for the public host, which had no server there. The note on a 401 came after that second run: on 31 December 2026 (UTC) the block printed it with a `curl` stand-in (port 3210 refused, all else 401); it ended with 3 without `LOCAL_PASS_SEEN` and with 0 with it. Of the refusals only that of the two placeholders ran, with the same stand-ins: the block ended with 2. Not run in the form printed here: a missing marker, a wrong number of values, a wrong second value, an empty value, a non-ASCII character, and a host name with a scheme, a port or another extra part. Not run either: the bash check in another shell, and a shell with inherited settings such as `set -e`. In no recorded run did a public host answer the two requests of the real curl. For a multi-user chat or RAG deployment (AnythingLLM workspaces, or a shared assistant over shared documents), verify isolation at the data layer, not only at login. First, as user A, ask a question whose answer lives only in user A's documents or past conversations and confirm A's own document supplies the answer, the positive control that retrieval works at all; then ask the same question as user B and confirm B gets nothing of A's. A retrieval step that searches every user's embeddings without enforcing per-document access hands one user's content into another's session even though each logged in separately; scope retrieval to the requesting user's own documents or workspace, and where the store is pgvector the tenant row-level-security check in [vector-databases.md](vector-databases.md) is the store-side half. A retrieval filter alone does not isolate conversation history, memory, or a shared cache; check each of those the same way. This isolation check is REASONED, not demonstrated: the authoring environment has no live multi-user RAG deployment. Its expected isolation rests on the cited AnythingLLM workspace-role documentation and the pgvector row-level-security guidance linked above.

```bash
# Run this block from another host, once with your IPv4 address and once with your IPv6 address in brackets.
# For the second run that host needs IPv6 of its own: without it, a failure shows nothing.
# Read err, not the number: it must name a refusal, or a timeout of the
# CONNECTION, reaching YOUR address. An HTTP code means the port answered. "Operation timed out" means that the
# port took the connection and then sent nothing, so it is open. A resolver failure, a local socket error, or a
# timeout that did not come from the remote address is inconclusive, never a pass. A stopped LobeChat refuses
# too, so a refusal counts only while the local check on the chat host ends with "pass:", before and after.
(                                       # the whole block in one subshell, so one exit status covers every part of it
  shopt -u nocasematch || { echo "this block needs bash; run it in bash; not probing"; exit 2; }   # first, before any part or probe: a shell without bash's shopt, such as dash, refuses here with 2; in bash every match compares letter case exactly until the host-name part turns nocasematch on
  set +e                                # errexit off here, so a part that ends nonzero is folded into the status below instead of ending the block
  set -- 0                              # the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 2 (a part refused its input), which outranks 0
  (                                                       # a subshell, so your own script arguments are untouched
    set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_PUBLIC_IP' 'LOCAL_PASS_NOT_SEEN'   # replace inside the quotes, keeping them; write LOCAL_PASS_SEEN only if LobeChat's check block on the chat host has just ended with "pass:"
    [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
    shift
    [ "$#" -eq 2 ] || { echo "the set -- line needs exactly 2 values; not probing"; exit 2; }
    case "$2" in LOCAL_PASS_SEEN|LOCAL_PASS_NOT_SEEN) ;; *) echo "the second value must be LOCAL_PASS_SEEN or LOCAL_PASS_NOT_SEEN; not probing"; exit 2 ;; esac
    case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
      a) ;;
      n) echo "the address holds a non-ASCII character: give an ASCII IP address or the host's punycode (xn--) form; not probing"; exit 2 ;;
      *) echo "could not switch to the C locale; not probing"; exit 2 ;;
    esac
    case "$1" in
      *REPLACE_WITH_*|*YOUR_PUBLIC_IP*|"") echo "substitute your own address on the set -- line above; not probing"; exit 2 ;;
    esac
    set -- "$1" "$2" "$(if curl -q -g -s -o /dev/null --noproxy '*' --connect-timeout 5 --max-time 20 -w 'http=%{http_code} exit=%{exitcode} err=%{errormsg}\n' "http://$1:3210/"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "$1" "$2" "${3##*$'\n'}" "${3%%$'\n'*}"        # curl's exit status, then its http= exit= err= line
    printf '%s\n' "$4"
    case "$3:$4" in
      28:*"http=000 "*"Operation timed out"*) echo "FINDING: port 3210 took the connection and then sent no answer in time, so it is reachable from this host"; exit 1 ;;
      28:*"http=000 "*"Resolving timed out"*) echo "the name did not resolve in time; inconclusive"; exit 3 ;;
      7:*"http=000 "*|28:*"http=000 "*)
        [ "$2" = LOCAL_PASS_SEEN ] || { echo "a refusal or timeout, but a stopped LobeChat gives one too: run its check block on the chat host and, after its \"pass:\", this block with LOCAL_PASS_SEEN; inconclusive"; exit 3; }
        echo "unclassified: read err above; a refusal or timeout reaching YOUR address is the pass only if LobeChat's check block on the chat host ends with \"pass:\" now again; any other cause is inconclusive"; exit 0 ;;
      *"http=000 "*|*:) echo "curl exit $3 with no HTTP code and no refusal or timeout; inconclusive"; exit 3 ;;
      *"http="*) echo "FINDING: port 3210 answered with an HTTP code, so it is reachable from this host"; exit 1 ;;
      *) echo "curl exit $3 printed no http= line; inconclusive"; exit 3 ;;
    esac
  )
  case "$?:$1" in 0:*) ;; 1:*) set -- 1 ;; 2:0) set -- 2 ;; 2:*|*:1) ;; *) set -- 3 ;; esac   # fold that part's status into the block's, ranked as above
  (                                       # a subshell, so your own script arguments are untouched
    set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_CHAT_HOST'   # the public host name your proxy serves the chat UI on, no scheme, user name, port, path, query, fragment, percent sign or trailing dot: replace inside the quotes, keeping them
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
    shopt -s nocasematch   # host names ignore letter case, so this case matches them in any case through a bash option, not an outside command that could fail; the block's first line already refused a shell without it
    case "$1" in
      example.com|example.net|example.org|*.example.com|*.example.net|*.example.org) echo "example.com, example.net, example.org and their subdomains are not your deployment: substitute your own host name on the set -- line above; not probing"; exit 2 ;;
    esac
    shopt -u nocasematch   # every match below compares letter case exactly again
    set -- "$1" 0                         # the 2nd value is this part's status so far: 3 (inconclusive) outranks 0
    set -- "$1" "$2" "$(if curl -q -g -sS -o /dev/null --noproxy '*' --connect-timeout 5 --max-time 20 -w '%{http_code}\n' "https://$1/api/some-endpoint"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "$1" "$2" "${3##*$'\n'}" "${3%%$'\n'*}"        # curl's exit status, then the HTTP code
    printf '%s\n' "$4"                    # without a key/token: 401; 000 and curl's error mean no answer, never a pass
    case "$3:$4" in
      0:401) echo "note: for LobeChat a 401 here proves no login: ask without signing in for the page and for another path; your proxy must ask for its login both times" ;;
      0:*) echo "unclassified: HTTP $4 is not the 401 expected without a key or token, so read it against an actual protected route of your deployment" ;;
      *) echo "curl exit $3: the API request got no answer, never a pass; inconclusive"; set -- "$1" 3 ;;
    esac
    if curl -q -g -sSI --noproxy '*' --connect-timeout 5 --max-time 20 "https://$1/"; then :; else   # via the proxy: TLS, login required
      echo "curl exit $?: the request through the proxy failed; inconclusive"; set -- "$1" 3
    fi
    exit "$2"
  )
  case "$?:$1" in 0:*) ;; 1:*) set -- 1 ;; 2:0) set -- 2 ;; 2:*|*:1) ;; *) set -- 3 ;; esac   # fold that part's status into the block's, ranked as above
  # LobeChat SSO: attempt to register/sign in with a Google account that has never registered and is
  #   NOT listed in AUTH_ALLOWED_EMAILS; expect rejection at registration, before any account or session
  #   is created (AUTH_ALLOWED_EMAILS gates new registration; it does not revoke an already-registered
  #   user's existing session)
  echo "block exit $1; a refusal or timeout on port 3210 (it counts only while LobeChat's check block on the chat host ends with pass:), an API answer other than 401, for LobeChat a 401 too, the proxy's TLS and login headers and the LobeChat registration check are not classified, so judge them yourself"
  exit "$1"
)
```

## Common mistakes

- Leaving Chainlit unauthenticated because "it's just for testing"; public by default means public the moment it is reachable.
- Treating AnythingLLM's single instance password as equivalent to per-user accounts; it grants full admin to whoever has it.
- Replacing or updating the AnythingLLM container without its mounted `.env` file; in single-user mode the new container stands open and says nothing.
- Removing an old AnythingLLM container before its `.env` file is copied out; the provider API keys, the other settings and the login go with it.
- Taking `"RequiresAuth":true` from AnythingLLM's `/api/setup-complete` as proof of a login; only a `401` to a request without a token shows it.
- Carrying a secret over that the vendor prints in its own examples, such as LobeChat's `KEY_VAULTS_SECRET` for a new database, or AnythingLLM's `JWT_SECRET`; everyone can read it there.
- Running OpenHands with a shared, long-lived API key exposed on the same network as untrusted users.
- Removing an old LobeChat container before its `KEY_VAULTS_SECRET` stands in `secrets.env`; the stored provider keys then stay unreadable, also from a backup of the database.
- Rotating LobeChat's `KEY_VAULTS_SECRET` after data has been encrypted with it, which makes that data unreadable.
- Passing `KEY_VAULTS_SECRET`, `AUTH_SECRET`, `AUTH_GOOGLE_SECRET`, `JWKS_KEY` or `DATABASE_URL` as `-e NAME=value`, which puts the value in the docker CLI's argv for other local accounts to read while the command runs.

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- AnythingLLM security and access documentation: https://docs.anythingllm.com/features/security-and-access
- AnythingLLM Docker instructions: `docker run` lines with `--rm` and `-p 3001:3001` (lines 58 and 79), `--cap-add SYS_ADMIN`, the storage and `.env` mounts and `-e STORAGE_DIR="/app/server/storage"` (lines 55 to 63), and the Compose example's settings under `environment:` (lines 104 to 119) and named volume (lines 122 to 127), with a fixed text as `JWT_SECRET` (line 107). They also give "All your data and progress will persist" (lines 139 to 140), the default UID and GID of 1000 (line 285) and the SQLite file `server/storage/anythingllm.db` (line 290) (pinned tag v1.21.0; checked December 2026): https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/v1.21.0/docker/HOW_TO_USE_DOCKER.md
- AnythingLLM release page, which marks v1.21.0 as the latest release (page saved and checked 2026-12-29): https://github.com/Mintplex-Labs/anything-llm/releases/latest
- AnythingLLM image entrypoint, the `STORAGE_DIR` warning (lines 4 to 17) and the server started from `/app/server` (lines 19 to 23) (pinned tag v1.21.0; checked December 2026): https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/v1.21.0/docker/docker-entrypoint.sh
- AnythingLLM `.env.example`, `STORAGE_DIR` (line 2), `SIG_KEY` and `SIG_SALT` (lines 5 to 6), `JWT_SECRET` (line 7), `AUTH_TOKEN` (line 421) and `ANYTHINGLLM_CHROMIUM_ARGS` (lines 538 to 541) (pinned tag v1.21.0; checked December 2026): https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/v1.21.0/docker/.env.example
- AnythingLLM Dockerfile, `ARG_UID=1000` and `ARG_GID=1000` (lines 5 to 6), the `anythingllm` account made with them (lines 117 to 118), `.env.example` copied to `/app/server/.env` (line 124), `USER anythingllm` (line 178) and `NODE_ENV=production` (line 186) (pinned tag v1.21.0; checked December 2026): https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/v1.21.0/docker/Dockerfile
- AnythingLLM `updateENV` (lines 1566 to 1622) and `dumpENV`, which in production writes the managed settings, `AUTH_TOKEN` and `JWT_SECRET` (lines 622 to 629) among them, to `/app/server/.env` (lines 1646 to 1784) (pinned tag v1.21.0; checked December 2026): https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/v1.21.0/server/utils/helpers/updateENV.js
- AnythingLLM endpoints `/setup-complete` (lines 137 to 145), `/system/check-token` (lines 147 to 169), `/request-token` (lines 217 to 370), `/system/update-password` (lines 638 to 682) and `/system/enable-multi-user` (lines 684 to 744) (pinned tag v1.21.0; checked December 2026): https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/v1.21.0/server/endpoints/system.js
- AnythingLLM request check, which passes every request in single-user mode when `AUTH_TOKEN` or `JWT_SECRET` is unset (lines 16 to 24) and in multi-user mode refuses a token that does not verify (lines 67 to 84) (pinned tag v1.21.0; checked December 2026): https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/v1.21.0/server/utils/middleware/validatedRequest.js
- AnythingLLM `makeJWT`, which throws when `JWT_SECRET` is unset (lines 25 to 29), and `decodeJWT`, which verifies with `JWT_SECRET` (lines 60 to 65) (pinned tag v1.21.0; checked December 2026): https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/v1.21.0/server/utils/http/index.js
- AnythingLLM server start, which loads `.env` through `dotenv` (lines 1 to 3), sets `cors({ origin: true })` (line 69) and serves the system endpoints under `/api` (lines 100 to 101) (pinned tag v1.21.0; checked December 2026): https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/v1.21.0/server/index.js
- AnythingLLM system settings, `RequiresAuth`, `AuthToken` and `JWTSecret` as booleans read from the environment (lines 476 to 478), `MultiUserMode` (line 480) and `isMultiUserMode`, which reads the `multi_user_mode` setting record (lines 770 to 778) (pinned tag v1.21.0; checked December 2026): https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/v1.21.0/server/models/systemSettings.js
- AnythingLLM security advisory GHSA-24qj-pw4h-3jmm (severity high, marked "Disputed Severity"; reported for 1.11.1: protected routes answer without credentials unless both `AUTH_TOKEN` and `JWT_SECRET` are set, and the server accepts any origin; the record lists no patched version) (checked December 2026): https://github.com/Mintplex-Labs/anything-llm/security/advisories/GHSA-24qj-pw4h-3jmm
- AnythingLLM security advisory GHSA-47vr-w3vm-69ch (severity medium; the password recovery route answers differently for a user name that exists; affected range "<= latest"; the record lists no patched version) (checked December 2026): https://github.com/Mintplex-Labs/anything-llm/security/advisories/GHSA-47vr-w3vm-69ch
- AnythingLLM security advisory GHSA-xmj6-g32r-fc5q (severity high; a file export route that needs no login could be used to stop the server; affected range "latest", published January 2024; the record lists no patched version) (checked December 2026): https://github.com/Mintplex-Labs/anything-llm/security/advisories/GHSA-xmj6-g32r-fc5q
- LobeHub environment variables (KEY_VAULTS_SECRET; pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/docs/self-hosting/environment-variables/basic.mdx#L22-L32
- LobeHub authentication service environment variables (Better Auth; rolling documentation, checked September 2026): https://lobehub.com/only-ai/markdown/docs/en/self-hosting/environment-variables/auth
- LobeHub `KEY_VAULTS_SECRET` callout, "This key is used to encrypt sensitive data." (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/docs/self-hosting/environment-variables/basic.mdx#L22-L32
- LobeHub `AUTH_SECRET` generated with `openssl rand -base64 32`, `AUTH_GOOGLE_SECRET` as the "Client Secret of the Google OAuth application.", `AUTH_EMAIL_VERIFICATION` with the default `0` (lines 35 to 40), and the SMTP settings, "required for email verification" (lines 99 to 143) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/docs/self-hosting/environment-variables/auth.mdx
- LobeHub `AUTH_TRUSTED_SSO_PROVIDERS`, unset by default, whose listed providers may link a sign-in to an existing account by an unverified email (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/docs/self-hosting/environment-variables/auth.mdx#L49-L54
- LobeHub `JWKS_KEY`, "Type: Required", a JWKS JSON string containing an RS256 RSA key pair, in an entry that ends in a `<GenerateJWKSKey />` component, and `INTERNAL_JWT_EXPIRATION`, default `30s` (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/docs/self-hosting/environment-variables/auth.mdx#L84-L97
- LobeHub `JWKS_KEY` at v2.2.16, with the same "Type: Required" and description as at v2.3.12 (pinned tag v2.2.16; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.2.16/docs/self-hosting/environment-variables/auth.mdx#L77-L83
- LobeHub v2.3.10 release notes, "SSO sign-ins link to existing accounts only by verified email, SSO-only and email allowlist settings apply across email flows"; the v2.3.12 notes do not repeat it (checked December 2026): https://github.com/lobehub/lobehub/releases/tag/v2.3.10
- LobeHub v2.3.12 release notes: "Next.js removed, Hono serves the app"; the migrations `0250` to `0261` "run on startup", with "back up before upgrading"; `0261` "blocks writes to that table while it runs" (#25717); "sign in with and manage passkeys from the web" (#25502); and a Go OIDC service "behind a switch" that "signs internal tokens" (checked December 2026): https://github.com/lobehub/lobehub/releases/tag/v2.3.12
- LobeHub key script, which needs `jose` (line 13), makes an RS256 key pair and prints the JWKS JSON as one line on standard output (lines 24 to 44) and again on standard error (line 51) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/scripts/generate-oidc-jwk.mjs
- LobeHub `package.json`, which lists `jose` as `^6.2.8` (line 419); the same file has more than 100 `workspace:*` entries (lines 236 to 346, 435, 522 and 523) and names pnpm (line 628) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/package.json#L419
- npm registry record of `jose`, with 6.3.1 as its newest release, published 8 December 2026 (checked December 2026): https://registry.npmjs.org/jose
- LobeHub v2.2.18 release notes, among the v2.2.17 to v2.3.10 notes reviewed for this basis, which tell Compose deployments to set a deployment-specific `JWKS_KEY`, "do not retain the old example signing key", and set Gateway Mode's `JWKS_PUBLIC_KEY`, `GATEWAY_SERVICE_TOKEN` and `AGENT_GATEWAY_URL`. For `pg_search` this guide follows the start check of v2.3.12 below, not these notes (checked December 2026): https://github.com/lobehub/lobehub/releases/tag/v2.2.18
- LobeHub v2.2.21 release notes, among the v2.2.17 to v2.3.10 notes reviewed for this basis, "JWKS key rotation for auth. (#21431)"; the v2.3.12 notes do not mention it (checked December 2026): https://github.com/lobehub/lobehub/releases/tag/v2.2.21
- LobeHub PR 21431, the change those v2.2.21 notes list, reviewed for the v2.3.10 basis; the v2.3.12 token files are cited on their own below. It signs with the first RS256 private key in `JWKS_KEY`, verifies against every listed public key, and leaves operators to publish verifier keys first and remove the old public key after the token retention window (checked December 2026): https://github.com/lobehub/lobehub/pull/21431
- LobeHub `JWKS_KEY` described as "a JSON object containing RS256 private keys" (line 54), parsed and checked for an RS256 RSA key (lines 66 to 78), with every listed key returned for the OIDC provider less any `key_ops` member (lines 80 to 87). Line 62 names `scripts/generate-oidc-jwk.mjs` as the generator (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/src/libs/oidc-provider/jwt.ts#L44-L92
- LobeHub token keys: every key in `JWKS_KEY` with `alg` RS256, `kty` RSA and string `e` and `n` values (lines 16 to 43) verifies, selected by `kid` or tried in turn (lines 146 to 178), and the first one signs (lines 45 to 49). With `OIDC_SERVICE_URL` set, keys of the OIDC service verify too (lines 154 to 160) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/src/libs/oidc-provider/tokenKeys.ts#L16-L178
- LobeHub token signing: the OIDC service signs where a deployment has one, and otherwise the server signs with the key from `getSigningKey` (lines 116 to 139) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/src/libs/oidc-provider/issueToken.ts#L116-L139
- LobeHub internal tokens: checked against the same keys (lines 79 to 80 and 387 to 404), with `INTERNAL_JWT_EXPIRATION` (commented default 30 seconds, line 86) as the lifetime of `signInternalJWT` tokens (lines 92 to 94). The token for an agent run has a default of 4 hours (line 159) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/packages/trpc/src/utils/internalJwt.ts#L79-L404
- LobeHub `validateOIDCJWT`, which checks a token against the keys that `getVerificationKeys` of `tokenKeys.ts` returns (lines 127 to 130) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/src/libs/oidc-provider/jwt.ts#L119-L130
- LobeHub server start file, which passes the app to `startStandalone` (lines 16 to 33) and names no health address of its own (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/apps/server/src/router-hono/standalone.ts
- LobeHub HTTP server, which hands every request to the app (lines 119 to 141) and names no health address of its own (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/apps/server/src/router-hono/standaloneServer.ts
- LobeHub image: `PORT="3210"` (line 188) and `DATABASE_DRIVER="node"` with an empty `DATABASE_URL` (lines 203 to 204) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/Dockerfile#L187-L204
- LobeHub start script, which runs the database migration before the server and stops when it fails (lines 261 to 279); another part of the file uses `KEY_VAULTS_SECRET` as an internal credential (lines 138 to 156) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/scripts/serverLauncher/startServer.js#L251-L302
- LobeHub migration script, "DATABASE_URL is not set, please set it in your environment variables." (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/scripts/migrateServerDB/docker.cjs#L8-L10
- LobeHub `pg_search` start check, "LobeHub will not start, because every search would fail.", with `FTS_SEARCH_PROVIDER=pg_like` for PostgreSQL without the extension (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/scripts/migrateServerDB/pgSearchGuard.js#L70-L108
- LobeHub start check of old variables, which stops for NextAuth and Clerk (lines 22 to 39) and refuses `OIDC_JWKS_KEY` (lines 125 to 130) and an `APP_URL` that ends with a slash (lines 131 to 137) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/scripts/_shared/checkDeprecatedAuth.js#L125-L137
- LobeHub start check of `JWKS_KEY`, which only warns about the published example key: "Anyone can forge tokens this server and its gateway accept." (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/scripts/_shared/checkGatewayConfig.js#L15-L88
- LobeHub Docker page, example values: one published value for `KEY_VAULTS_SECRET` and `AUTH_SECRET` (lines 78, 85, 137 and 138) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/docs/self-hosting/platform/docker.mdx
- LobeHub Docker page: `paradedb/paradedb:latest-pg17` with `-p 5432:5432` and the start settings for `pg_search` (line 43), which must be enabled explicitly (line 52), `APP_URL` (line 75) and the log line `Hono runtime ready at` (line 115) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/docs/self-hosting/platform/docker.mdx
- LobeHub Compose file, whose database service uses `paradedb/paradedb:latest-pg17` and publishes `5432:5432`, with a comment on "the image's default preload list" (line 83) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/docker-compose/deploy/docker-compose.yml#L73-L108
- LobeHub Compose page: PostgreSQL with the PGVector plugin (line 271), `INTERNAL_APP_URL`, required for Compose, with `APP_URL` as the fallback (line 315), and `APP_URL` for browser access and OAuth callbacks (line 322) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/docs/self-hosting/platform/docker-compose.mdx#L266-L327
- LobeHub overview: Redis is optional (line 28), and S3-compatible storage is for file uploads and knowledge bases (line 95) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/docs/self-hosting/start.mdx#L20-L99
- LobeHub sign-in setup: `AUTH_DISABLE_EMAIL_PASSWORD` turns off email code, magic link (lines 122 to 128) and password (line 201); the passkey plugin has no condition (lines 381 to 392); `APP_URL` is the base address (line 194) and gives the passkey domain (lines 90 to 97 and 389). A new password account is signed in at once (line 199), unless `AUTH_EMAIL_VERIFICATION` asks for a confirmed address (line 204), and an unconfirmed one gets a mail at sign-in (lines 237 to 243) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/src/libs/better-auth/define-config.ts#L122-L400
- LobeHub passkey plugin, whose options are names, domains and origins and hold no on or off switch (lines 10 to 20), and which hands Better Auth's plugin no `registration` option (lines 63 to 77) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/src/libs/better-auth/plugins/passkey.ts#L10-L77
- LobeHub `package.json`, which pins `@better-auth/passkey` to 1.7.16 (line 207) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/package.json#L207
- Better Auth passkey plugin 1.7.16, the version that LobeHub v2.3.12 pins: `requireSession` is true by default (lines 219 and 625), and both registration steps then ask for a signed-in, fresh session (lines 224 to 226 and 631 to 633) (pinned tag v1.7.16; checked December 2026): https://github.com/better-auth/better-auth/blob/v1.7.16/packages/passkey/src/routes.ts#L219-L633
- Better Auth passkey plugin 1.7.16, the version that LobeHub v2.3.12 pins: a sign-in looks up the stored passkey and is refused without one (lines 961 to 975), and opens a session for the account in its `userId` (lines 1024 to 1026) (pinned tag v1.7.16; checked December 2026): https://github.com/better-auth/better-auth/blob/v1.7.16/packages/passkey/src/routes.ts#L961-L1026
- Better Auth passkey plugin 1.7.16, the version that LobeHub v2.3.12 pins: deleting a passkey needs a session of its owner (pinned tag v1.7.16; checked December 2026): https://github.com/better-auth/better-auth/blob/v1.7.16/packages/passkey/src/routes.ts#L1148-L1198
- LobeHub database schema, the table `passkey` with its column `userId` (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/packages/database/src/schemas/betterAuth.ts#L103-L130
- LobeHub `package.json`, which pins `better-auth` to 1.7.16 (line 385) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/package.json#L385
- Better Auth 1.7.16, the version that LobeHub v2.3.12 pins: a sign-in with a provider finds the known account (lines 229 to 262), runs `validateUserInfo` where it is set (lines 421 to 427) and opens a session (line 670) (pinned tag v1.7.16; checked December 2026): https://github.com/better-auth/better-auth/blob/v1.7.16/packages/better-auth/src/oauth2/link-account.ts#L196-L680
- LobeChat v1.143.3, chats in a database in the browser by default (line 13), and chat records in the local browser (line 83) (pinned tag v1.143.3; checked December 2026): https://github.com/lobehub/lobehub/blob/v1.143.3/docs/self-hosting/server-database.mdx and https://github.com/lobehub/lobehub/blob/v1.143.3/docs/self-hosting/advanced/upstream-sync.mdx
- LobeHub lobe-chat source at the release that the image tag names (pinned tag v1.143.3, checked December 2026): https://github.com/lobehub/lobe-chat/tree/v1.143.3
- LobeHub passkey helper: "Adding a passkey needs a sign-in from the last day" (line 26) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/src/libs/better-auth/utils/passkey.ts#L26-L27
- LobeHub passkey domain, "bound to and accepted from the `APP_URL` host only" by default (lines 13 to 14) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/packages/business-server/src/passkey.ts
- LobeHub allowlist plugin: it compares the text of an address (lines 26 to 38), and does so when an account is made or its address changes (lines 76 to 98) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/src/libs/better-auth/plugins/email-whitelist.ts#L26-L98
- LobeHub session refresh: a comment says that without it a session "would expire 7 days after sign-in" (lines 7 to 11) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/src/libs/better-auth/plugins/deferred-session-refresh.ts#L7-L11
- LobeHub OpenAPI sign-in: an API key is looked up and taken when it is enabled and not expired (lines 80 to 123) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/packages/openapi/src/middleware/auth.ts#L80-L123
- LobeHub tRPC context: `validateApiKey` looks the key up and takes it when it is enabled and not expired (lines 48 to 81) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/packages/trpc/src/lambda/context.ts#L48-L81
- LobeHub API key lookup by the hash of the key alone (lines 13 to 25) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/packages/database/src/models/apiKey.ts#L13-L25
- LobeHub sign-in variables, which name no passkey setting; `AUTH_EMAIL_VERIFICATION` is on only with the value `1` (lines 165 and 273) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/packages/env/src/auth.ts
- LobeHub `APP_URL`, which falls back to `http://localhost:3210` outside development (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/packages/env/src/app.ts#L4-L8
- LobeHub `/mcp` route file, which hands every request on (line 4) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/apps/server/src/routeHandlers/mcp/route.ts
- LobeHub MCP server: "The caller is authenticated already" (line 265); the code that does it was not read (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/packages/openapi/src/mcp/server.ts#L263-L271
- LobeHub router, which serves the route files, `/mcp` among them (lines 28 to 36 and 74), and answers `/health` with a fixed text (lines 44 and 65 to 70) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/apps/server/src/router-hono/index.ts#L28-L74
- LobeHub page server, which sends a visitor without a session to sign-in (lines 150 to 153) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/apps/server/src/router-hono/spa/index.ts#L149-L153
- LobeHub `.env.example`, the authorized redirect URIs for Google, a host followed by `/api/auth/callback/google` (lines 391 to 393) (pinned tag v2.3.12; checked December 2026): https://github.com/lobehub/lobehub/blob/v2.3.12/.env.example#L389-L393
- ParadeDB image tags, where `latest-pg17` and `0.28.4-pg17` had the same digest (checked December 2026): https://hub.docker.com/r/paradedb/paradedb/tags
- LobeHub Docker Hub image tags, which list `lobehub/lobehub:2.3.12`, the image the launch block runs (page saved and checked 2026-12-29): https://hub.docker.com/r/lobehub/lobehub/tags
- Docker Engine 29.10.2, the latest release when checked in December 2026 (release tag docker-v29.10.2). [docker.md](docker.md) cites it together with the sources of the two fixed flaws: https://github.com/moby/moby/releases/tag/docker-v29.10.2
- Docker `compose up` reference, `--remove-orphans` ("Remove containers for services not defined in the Compose file"; checked December 2026): https://docs.docker.com/reference/cli/docker/compose/up/
- Docker Compose environment variables: `COMPOSE_REMOVE_ORPHANS`, off by default, removes orphaned containers by itself (checked December 2026): https://docs.docker.com/compose/how-tos/environment-variables/envvars/
- Docker `compose down` reference, which has the option `--remove-orphans` (checked December 2026): https://docs.docker.com/reference/cli/docker/compose/down/
- Docker `container update` reference, which says that the restart policy of a container started with `--rm` cannot be updated (checked December 2026): https://docs.docker.com/reference/cli/docker/container/update/
- Docker `container run` reference, `--env-file` ("Read in a file of environment variables"; pinned tag v27.5.1): https://github.com/docker/cli/blob/v27.5.1/docs/reference/commandline/container_run.md
- Docker `container run` reference, `--env VAR` with no value, which "checks the value the variable has in your local environment and passes it to the container" (pinned tag v27.5.1): https://github.com/docker/cli/blob/v27.5.1/docs/reference/commandline/container_run.md#L626-L640 and the `-e` validator's `os.LookupEnv`: https://github.com/docker/cli/blob/v27.5.1/opts/env.go#L18-L31
- Docker CLI env-file loading through `kvfile.Parse`, with `-e` parsed after the file "to allow override" (pinned tag v27.5.1): https://github.com/docker/cli/blob/v27.5.1/opts/parse.go#L19-L39
- Docker CLI key/value file parser, which opens the named path (`os.Open(filename)`) with no `-` stdin form, and looks up a line that holds only a name in the CLI's environment (pinned tag v27.5.1): https://github.com/docker/cli/blob/v27.5.1/pkg/kvfile/kvfile.go#L54-L69 and https://github.com/docker/cli/blob/v27.5.1/pkg/kvfile/kvfile.go#L121-L126
- Docker Compose pins compose-go v2.4.7 (pinned tag v2.32.4): https://github.com/docker/compose/blob/v2.32.4/go.mod#L5-L18
- compose-go service `env_file` resolution ("parses env_files set for services to resolve the actual environment map for services"; pinned tag v2.4.7): https://github.com/compose-spec/compose-go/blob/v2.4.7/types/project.go#L631-L664
- Docker Compose file-sourced secrets bind-mounted read-only under `/run/secrets/`, environment-sourced ones skipped there (pinned tag v2.32.4): https://github.com/docker/compose/blob/v2.32.4/pkg/compose/create.go#L1029-L1084
- Docker Compose environment-sourced secrets copied into the container under `/run/secrets/`, mode `0444` by default (pinned tag v2.32.4): https://github.com/docker/compose/blob/v2.32.4/pkg/compose/secrets.go#L31-L61 and https://github.com/docker/compose/blob/v2.32.4/pkg/compose/secrets.go#L101
- Moby container inspect returns `Config: ctr.Config`, whose `Env []string` holds the environment (pinned tag v27.5.1): https://github.com/moby/moby/blob/v27.5.1/daemon/inspect.go#L107-L110 and https://github.com/moby/moby/blob/v27.5.1/api/types/container/config.go#L55
- Chainlit authentication overview: https://docs.chainlit.io/authentication/overview
- Chainlit password authentication (`@cl.password_auth_callback` signature and example): https://docs.chainlit.io/authentication/password
- Python `hmac.compare_digest`, for what it does and does not conceal: https://docs.python.org/3/library/hmac.html
- Python `os.environ`, for what indexing a missing key does: https://docs.python.org/3/library/os.html
- OWASP Password Storage Cheat Sheet, for Argon2id over bcrypt in anything new: https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html
- OpenHands FAQs: one shared permission scope for Agent Canvas, roles and single sign-on in Enterprise, and what weakens a container (checked December 2026): https://docs.openhands.dev/overview/faqs
- OpenHands setup page of the deprecated legacy local GUI, with the Docker socket mount and `-p 3000:3000` (checked December 2026): https://docs.openhands.dev/openhands/usage/run-openhands/local-setup
- OpenHands Agent Canvas, installation: the npm and Docker lines, the session key and `AGENT_CANVAS_ALLOW_LAN_SESSION_KEY`, with "Agent Canvas 1.59.0" as the newest release in the side menu (checked December 2026): https://docs.openhands.dev/openhands/usage/agent-canvas/setup
- OpenHands Agent Canvas in Docker: the port on `127.0.0.1` and `--privileged` (checked December 2026): https://docs.openhands.dev/openhands/usage/agent-canvas/backend-setup/docker
- OpenHands Agent Canvas with a container for each conversation: the launcher on `0.0.0.0` and `OH_BIND_HOST` (checked December 2026): https://docs.openhands.dev/openhands/usage/agent-canvas/backend-setup/docker-execution
- OpenHands Agent Canvas, local backend on `127.0.0.1:8000` (checked December 2026): https://docs.openhands.dev/openhands/usage/agent-canvas/backend-setup/local
- OpenHands Agent Canvas on a VM: the SSH tunnel, `--public`, `LOCAL_BACKEND_API_KEY` and the security checklist (checked December 2026): https://docs.openhands.dev/openhands/usage/agent-canvas/backend-setup/vm
- OpenHands Agent Canvas on a phone: the same start opened at a Tailscale address (checked December 2026): https://docs.openhands.dev/openhands/usage/agent-canvas/mobile-access
- curl manual (the `exitcode` and `errormsg` write-out variables, both added in curl 7.75.0; `-s`/`--silent`, which shows no progress meter or error messages; `-S`/`--show-error`, which with `--silent` shows an error message if curl fails; `-o /dev/null` to suppress the response body). The curl manual is also cited for `-I`/`--head`, which fetches the headers only with a HEAD request, and the `http_code` write-out variable, the numerical response code found in the last retrieved HTTP(S) transfer. This Sources item's wording was checked against the installed curl 8.18.0 manual, which does not say what `http_code` prints when no response arrives. The curl manual source: https://curl.se/docs/manpage.html
- Linux ACLs, acl(5): default ACL inheritance and how a default ACL takes the place of the umask for new files (man-pages; checked against the local acl 2.3.2 manual, October 2026): https://man7.org/linux/man-pages/man5/acl.5.html
- getfacl(1): `-d` (default ACL), `-c` (omit the header) and `-p` (keep leading `/`) options (man-pages; checked against the local acl 2.3.2 manual, October 2026): https://man7.org/linux/man-pages/man1/getfacl.1.html


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- anything: AnythingLLM documentation (unknown)
- anything-image: AnythingLLM Docker files and server code (v1.21.0)
- anything-advisories: AnythingLLM security advisory records (unknown)
- lobe: LobeHub (v2.3.12)
- lobe-docs: LobeHub documentation (rolling) (unknown)
- lobe-old: LobeChat documentation (v1.143.3)
- lobe-image: LobeHub lobe-chat source (v1.143.3)
- chainlit: Chainlit documentation (unknown)
- openhands: OpenHands documentation (unknown)
- docker: Docker CLI (v27.5.1)
- compose: Docker Compose (v2.32.4)
- compose-go: compose-go (v2.4.7)
- moby: Moby (v27.5.1)
- docker-docs: Docker documentation (rolling) (unknown)
- python: Python documentation (unknown)
- owasp: OWASP password guidance (unknown)
- curl: curl minimum write-out version (7.75.0)
- linux: Linux permissions and tools (unknown)
- npm: npm registry record of jose (unknown)
- hub: Docker Hub image tags (unknown)
- engine: Docker Engine (29.10.2)

Claims (full source mapping in the JSON block below):

- anything-single (REASONED; anything): Docker single-user password protection is optional and grants every holder settings/admin/chat access, not per-user isolation.
- anything-roles (REASONED; anything): Multi-user mode is preferred: Admin has full access, Manager all workspaces without provider/store settings, Default only assigned workspaces.
- anything-mode (REASONED; anything): Enabling multi-user mode cannot be reverted to single-user; choose deliberately.
- anything-bind (REASONED; anything, docker): Guide advice: publish AnythingLLM only on loopback 3001 and put proxy TLS/login in front.
- anything-release (REASONED; anything-image): The vendor's release page marked v1.21.0 as the latest AnythingLLM release on 29 December 2026. Guide advice: run the latest release and name its number, not the moving tag latest.
- anything-storage (REASONED; anything-image): The image needs STORAGE_DIR; the vendor's path is /app/server/storage. Run on 1.21.0, 29 December 2026: without it the image warned and exited; the guide's line, no capability added, served; a workspace held over a new container on the same volume. Guide advice: keep storage in a named volume and leave out SYS_ADMIN, which the vendor ties to the built-in Chromium; that browser was not tried.
- anything-env (REASONED; anything-image): At v1.21.0 the instance password (AUTH_TOKEN) and JWT_SECRET are written to /app/server/.env, outside the storage volume, and loaded at start. Run on 1.21.0, 29 December 2026: without the mounted file a new container answered a protected route with 200; with a host file made first, UID 1000, mode 0600, the login held over a new container. Docker made a directory of a missing -v file.
- anything-uid (REASONED; anything-image): The image runs as UID 1000, so the settings file belongs to that UID. Run 30 December 2026: 1.21.0 did not start with a file that UID 1000 could not read and write. Reasoned, with no cited source: on most Linux hosts UID 1000 is the first login account, which can read the file despite mode 0600. Guide advice: see the holder with getent passwd 1000; use a host where it is the operator's alone.
- anything-jwt (REASONED; anything-image): At v1.21.0 multi-user mode is a setting record and accounts are user records; turning it on writes JWT_SECRET to .env. Run on 1.21.0, 29 December 2026: mode and account held over a new container; with JWT_SECRET missing a login gave 500 and a request with no token got 401; a new secret ended earlier tokens. Inference: the records stay with the storage volume.
- anything-jwt-example (REASONED; anything-image): The vendor's Compose example sets a fixed public text as JWT_SECRET, and .env.example prints another. At v1.21.0 every token signed with JWT_SECRET is accepted, and multi-user mode keeps a secret already set. Guide advice: never carry an example over; replace it, after which every user logs in again. No token was forged. Run 29 December 2026: a new secret replaced it.
- anything-check (REASONED; anything-image): Guide advice: after every new container, an image update included, /api/system/check-token without a token must answer 401; 200 means open, whatever RequiresAuth says. 401 counts only with the right setup-complete fields, the new container in docker ps and, where the volume held workspaces, the workspaces listed. Both check commands ran as printed on 1.21.0, 29 December 2026, in both modes.
- anything-open (REASONED; anything-image, anything-advisories): In single-user mode the login is asked only when AUTH_TOKEN and JWT_SECRET are both set and not empty. Run on 1.21.0, 29 and 30 December 2026: with either name missing, and with either name empty among the variables although the file held both, a protected route answered 200 without a token. Guide advice: set both, and give neither an empty variable.
- anything-origin (REASONED; anything-image, anything-advisories): At v1.21.0 the server accepts any web origin (cors origin true), which GHSA-24qj-pw4h-3jmm reports for 1.11.1 with no fixed version. That record, marked Disputed Severity, says Chromium-based browsers block such requests and Firefox 148 did not. Guide advice: set the login directly after the first start; 127.0.0.1 alone does not replace it. Not tried from a browser.
- anything-prelogin (REASONED; anything-image, anything-advisories): GHSA-47vr-w3vm-69ch (password recovery) and GHSA-xmj6-g32r-fc5q (file exports) concern routes used before a login; neither record lists a fixed version. At v1.21.0 system.js holds no data-exports text; a moved route was not read, and the first is not established. Guide advice: keep the proxy with its own login in front and the port on loopback.
- lobe-image-noauth (DEMONSTRATED; lobe-image): In the recorded run, lobehub/lobe-chat 1.143.3, started with the block this guide used to give and a provider key, asked for no login: a request without a login could use the key, and may have obtained it.
- lobe-image-settings (REASONED; lobe-image): By the source read, the lobehub/lobe-chat image at 1.143.3 does not read AUTH_SSO_PROVIDERS or AUTH_ALLOWED_EMAILS; the files inside the image were not searched.
- lobe-access-code (DEMONSTRATED; lobe-image): In one of the two recorded runs with ACCESS_CODE set, a request without a login and without the code could still use the server's own key.
- lobe-access-code-limit (REASONED; lobe-image): Guide advice: ACCESS_CODE is not a login for each person and does not replace a proxy's own login.
- lobe-stop (DEMONSTRATED; docker): In the recorded runs with LobeChat 1.143.3, docker stop on a paused --rm container let the app answer again. With the closing order in its earlier form, no request was answered from the pause on, except where a systemd unit was turned off 20 seconds after docker kill: the app came back. A short inspect command stood in place of the saving block.
- lobe-vault (REASONED; lobe): KEY_VAULTS_SECRET encrypts stored provider credentials; make it with openssl rand -base64 32 and keep it for the data lifetime, not as a login password. It also serves as an internal credential; its reach from outside is not established. Guide advice: if others could read the env file, keep this key, pause, revoke the stored keys, then replace AUTH_SECRET, the Google secret and JWKS_KEY.
- lobe-session (REASONED; lobe, lobe-docs): Better Auth requires AUTH_SECRET, generated the same way; it encrypts session tokens.
- lobe-sso (REASONED; lobe, lobe-docs): AUTH_SSO_PROVIDERS selects providers and matching credentials; AUTH_DISABLE_EMAIL_PASSWORD=1 forces SSO-only login. The launch block allows Google only. At v2.3.12 the start stops for NextAuth or Clerk variables and asks for a migration to Better Auth; its pages were not read. For Google the redirect URI is the public address followed by /api/auth/callback/google. No Google sign-in was run.
- lobe-admission (REASONED; lobe, lobe-docs): AUTH_ALLOWED_EMAILS defaults empty, permitting all emails. At v2.3.12 it compares the text of an address when an account is made or its address changes, and does not show who owns it. Guide advice: set explicit addresses or domains for registration. No step is established that surely ends a person's access, so put a login at the proxy that can be closed for one person.
- lobe-verification (REASONED; lobe): At v2.3.12 AUTH_EMAIL_VERIFICATION defaults to 0; 1 asks for a confirmed address and needs SMTP. Run 29 December 2026, passwords on, no mail server: unset, a made-up address of an allowed domain got an account and a session, one outside the list got 403; at 1 the new address got no session. Guide advice: with passwords on, set it to 1.
- lobe-sso-scope (REASONED; lobe): v2.3.10 notes: SSO links only by verified email; SSO-only and allowlist cover email flows. Inference: earlier releases may miss flows, so run none before v2.3.10. Leave AUTH_TRUSTED_SSO_PROVIDERS unset (page read at v2.3.12).
- lobe-release (REASONED; lobe): v2.3.12 notes: the app runs on a Hono server, Next.js is removed, and database migrations 0250 to 0261 run on startup, so back up before upgrading; 0261 blocks writes to message_plugins while it runs. The image still listens on 3210. Guide advice: run lobehub/lobehub:2.3.12 or a later release of the line.
- lobe-jwks (REASONED; lobe): Docs, v2.2.18 notes: JWKS_KEY is a required RS256 JWKS secret, deployment-specific, never an example key. PR 21431: the first RS256 key signs; remove the old public key after the token retention window. Code (v2.3.12): all listed RS256 RSA keys verify, the first signs internal tokens. Inference: list the new key first, keep the old one whole until that window ends; remove an exposed key entirely.
- lobe-jwks-script (REASONED; lobe, npm): At v2.3.12 jwt.ts names scripts/generate-oidc-jwk.mjs as the generator. It needs jose and prints one RS256 key pair as one-line JWKS JSON on standard output and again on standard error. Guide advice: on a trusted machine, in a folder with only that script and jose, write a private file, check its mode and drop standard error; never use an online generator. OIDC_JWKS_KEY stops the start.
- lobe-mfa (REASONED; lobe, lobe-docs): Guide advice: enforce MFA at your proxy's login and at the SSO provider. At v2.3.12 AUTH_DISABLE_EMAIL_PASSWORD=1 turns off password, email code and magic link sign-in; the passkey plugin is added with no condition, and the files read hold no setting for it. Not established: whether the sign-in page offers it. Guide advice: try it before publishing.
- lobe-passkey (REASONED; lobe): At v2.3.12 LobeHub passes no registration option to @better-auth/passkey 1.7.16, whose default lets only a signed-in person with a fresh session add a passkey. So a passkey makes no new account. Read from source, not run. The code read checks AUTH_ALLOWED_EMAILS for new accounts and changed addresses only. Guide advice: test it with a sign-in that works before the address leaves the list.
- lobe-passkey-removal (REASONED; lobe): Guide advice: when a person is removed, close their login at the proxy, which must be the only way in. By source, not run: at v2.3.12 AUTH_ALLOWED_EMAILS is not checked when an existing account signs in with Google again. A passkey sign-in needs a record in the table passkey. An open session can go on; its length is not established. No step for an operator to ban or delete one account was found.
- lobe-apikey-removal (REASONED; lobe): By source, not run: in the API key code read at v2.3.12, this guide found no check for a banned owner, so a removed person's key may go on working. Guide advice: let no path to the API past the login at your proxy.
- lobe-mcp (REASONED; lobe): v2.3.12 notes: an MCP server at /mcp on the deployment's own address, for an API key or an OAuth sign-in. The route file has no check of its own; a comment says the caller is authenticated already. Not established: whether a request without a token is refused. Guide advice: refuse /mcp at the proxy unless it is used and such a refusal was seen.
- docker-input (REASONED; docker): Docker --env-file reads a named file, not stdin; -e NAME uses CLI environment, while -e NAME=value exposes argv.
- docker-envfile (REASONED; docker): Bare names in env files import CLI environment. Guide advice: validate exactly the intended secret assignments and reject extra/missing/duplicate lines.
- compose-envfile (REASONED; compose, compose-go): Compose env_file resolves environment via compose-go v2.4.7, pinned by Compose v2.32.4.
- compose-secrets (REASONED; compose): Compose file secrets mount read-only under /run/secrets; environment secrets are copied there, default 0444, and need an application reader.
- lobe-file-input (REASONED; lobe): The cited variable pages (v2.3.12) document these secrets as environment variables; a recorded v2.2.16 tree search, not repeated at a later tag and with no cited source, found no KEY_VAULTS_SECRET_FILE, AUTH_SECRET_FILE or AUTH_GOOGLE_SECRET_FILE.
- lobe-file (REASONED; lobe, docker, linux): Create the durable plaintext env file once in protected directories; never replace a live encryption key, refuse a default ACL or missing getfacl, check mode 0600 after the write and discard partial failed writes.
- lobe-browser-chats (REASONED; lobe-old): By the vendor's v1.143.3 pages, LobeChat without DATABASE_URL keeps its chats in a database in each user's browser by default, so a backup of the new database does not hold them. Guide advice: close an exposed app first; else let each user save the chats they need before that. No tested way is known to get them out after a pause or stop. Whether the new release shows such chats was not tried.
- lobe-launch (REASONED; lobe, docker, hub): Guide advice: two validated env files, loopback 3210 publication, non-secret settings on argv. The block refuses a file that is missing, not mode 0600 or of another form, published example values, and example addresses in APP_URL or the allowed list. A published KEY_VAULTS_SECRET starts only on request and ends with 1, because stored data needs it. Status 0 is no pass.
- lobe-launch-run (DEMONSTRATED; lobe, docker): Run on 2.3.12, 29 December 2026. With a stand-in for docker, in an earlier form: a secrets.env of mode 0644 or 0640, a missing db.env, a db.env of mode 0644 and an example address were refused, and no start was recorded. With the real Docker, --network added and both files private, the start was accepted and LobeChat came up; a later form did so too and refused published examples.
- lobe-db (REASONED; lobe, hub): At v2.3.12 the start stops without DATABASE_URL and, by default, without pg_search. Guide advice: keep DATABASE_URL and an optional APP_URL in a second env file, db.env, mode 0600, and publish no database port.
- lobe-db-run (DEMONSTRATED; lobe): Run on 2.3.12, 29 December 2026, with a new ParadeDB container: without DATABASE_URL the container was not up and its log named DATABASE_URL; with it alone, and with APP_URL too, LobeChat came up. No lasting database setup was tested.
- lobe-up (REASONED; lobe, docker, curl): Guide advice: after every start, pass only when the container lobechat runs the pinned image without restarting, publishes 3210 on 127.0.0.1 alone, answers / there with HTTP 2xx or 3xx, and is unchanged 10 seconds later. No test of login, allowlist, JWKS_KEY or later faults. /health is a fixed answer.
- lobe-up-run (DEMONSTRATED; lobe, docker, curl): Run on 2.3.12, 29 December 2026: the check block gave a finding with status 1 when the container had no database and when it was stopped, status 3 without a container, and its pass line with status 0 when LobeChat was up, with DATABASE_URL alone and with APP_URL too.
- container-secrets (REASONED; moby, docker): Environment values remain readable through Docker inspect for running/stopped containers and process environ during lifetime; env-file avoids CLI argv, not operator access.
- container-save (REASONED; moby, docker): Guide advice: if exposed, pause, revoke keys, save, copy, look, find starter and stop command, end in one line, make anew; never docker stop. Open separate database: disconnect/INPUT rules, dump. Else save, stop; with a service: closing order; with --rm pause, save, copy, kill. Run 30 December 2026, Docker 28.0.4: block on alpine; earlier order on LobeChat, AnythingLLM; disconnect on postgres:17.
- container-restart (REASONED; docker-docs): Docker's page says that the restart policy of a container started with --rm cannot be updated. Run 30 December 2026, Docker 28.0.4, LobeChat 1.143.3 and AnythingLLM 1.21.0: docker update --restart=no ended with 0 on such containers while paused. Guide advice: note the policy, set it to no before the old container ends, so that Docker does not start it again.
- compose-changeover (REASONED; docker-docs): Guide advice: with Docker Compose, keep a copy of the file that only you can read, take the old service out first, and look for COMPOSE_REMOVE_ORPHANS before each up, and do not run down. Do not add --remove-orphans while the old container is kept. Run 29 December 2026, v2.38.2, a stand-in: left in, a later up -d started the old container; taken out, it stayed stopped; --remove-orphans removed it.
- chainlit-default (REASONED; chainlit): Chainlit applications are public by default; set CHAINLIT_AUTH_SECRET and at least one password/OAuth/header callback.
- chainlit-callback (REASONED; chainlit): Password callback returns a user on success and None on refusal; shared credential creates one identity without individual revocation.
- chainlit-environment (REASONED; python, chainlit): Example reads credentials once at import, fails on missing or empty values, and requires restart to adopt replacements.
- chainlit-comparison (REASONED; python): Both compare_digest calls run before combining results; content-based short-circuiting is avoided, but types/lengths and whole callback timing are not concealed.
- chainlit-rotation (REASONED; chainlit): Password replacement stops new logins, not existing signed sessions; rotate CHAINLIT_AUTH_SECRET too to invalidate them.
- chainlit-accounts (REASONED; chainlit, owasp): Chainlit persists users but supplies no password-account management; per-user store/verification are the application's responsibility, with Argon2id for new hashes.
- chainlit-mfa (REASONED; chainlit): The Chainlit authentication overview names no second factor. Guide advice: use an enforcing identity provider or authenticating proxy.
- openhands-boundary (REASONED; openhands): Agent Canvas is the maintained local OpenHands; the setup page calls the older GUI deprecated. Everyone with the backend's API key has the same full access; roles and single sign-on belong to Enterprise. With npm the agent runs with your account's permissions, in Docker with the folders mounted. Never run here. Guide advice: give no one the key whom you would not give a shell.
- openhands-bind (REASONED; openhands): The vendor's Agent Canvas Docker lines publish 127.0.0.1:8000. With a container for each conversation the launcher listens on 0.0.0.0. For plain agent-canvas the address is not stated. Guide advice: loopback publication, no session key in the page, 8000 firewalled before the start, ss after it, and an SSH tunnel or a proxy with a login. The old GUI publishes 3000 on every address. Not run.
- openhands-socket (REASONED; openhands): The vendor's line for the old GUI mounts /var/run/docker.sock. The Agent Canvas lines read mount no socket; --privileged lets the agent use Docker and substantially weakens the isolation. A container for each conversation needs an account that may run docker. Guide advice: count socket access as root on the host, and leave --privileged out.
- docker-engine (REASONED; engine): Docker Engine 29.10.2 was the latest release when checked in December 2026. docker.md records the two fixed flaws and their sources: in older engines a port on 127.0.0.1 could be reached from outside the host. Guide advice: update the Engine before the first docker run here; with an app already in a container, read docker.md's part on an ordinary update first.
- verify-listeners (REASONED; docker, openhands, curl): Guide advice: inventory loopback UI listeners: 3001, 3210, the Chainlit port, 8000 for Agent Canvas or 3000 for the old GUI. Only 3210 is probed from outside: refusal must name the real remote path, DNS or local failures are inconclusive, and a timeout after the connection is a finding. A refusal counts only while the LobeChat check block passes, before and after; otherwise the block ends with 3.
- verify-login (REASONED; anything, chainlit, openhands, lobe-docs, curl): Verify proxy HTTPS and login requirement; generic API refusal is a deployment-specific check requiring an actual protected route. For LobeChat a 401 there does not prove a login: without signing in, the page and another path must both lead to the proxy's login.
- verify-registration (REASONED; lobe, lobe-docs): A new Google identity absent from AUTH_ALLOWED_EMAILS should fail registration; this does not revoke an existing user's session.
- verify-isolation (REASONED; anything): User A's retrieval must succeed before user B is checked for denial; independently test documents, history, memory and caches, not login alone.

````json
{
  "schema": 1,
  "checked": "2026-12-19",
  "documentation_checked": "2026-09",
  "body_sha256": "b68c22c7d69a5e0b44cf15596ab270e087926d731814395b93ea2e4646e72f20",
  "components": {
    "anything": {
      "name": "AnythingLLM documentation",
      "basis": "unknown",
      "sources": {
        "s6b5aa8c91ad3": "https://docs.anythingllm.com/features/security-and-access"
      }
    },
    "anything-image": {
      "name": "AnythingLLM Docker files and server code",
      "basis": "v1.21.0",
      "sources": {
        "sa4768df9b974": "https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/v1.21.0/docker/HOW_TO_USE_DOCKER.md",
        "scee83ea80a65": "https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/v1.21.0/docker/docker-entrypoint.sh",
        "sc0489aba02ef": "https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/v1.21.0/docker/.env.example",
        "sef0f36e7d337": "https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/v1.21.0/docker/Dockerfile",
        "s57115c0feaa7": "https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/v1.21.0/server/utils/helpers/updateENV.js",
        "sd9c5dd5a7619": "https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/v1.21.0/server/endpoints/system.js",
        "s286eaa6a6183": "https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/v1.21.0/server/utils/middleware/validatedRequest.js",
        "sff4ee7504471": "https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/v1.21.0/server/utils/http/index.js",
        "sc3809b84a672": "https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/v1.21.0/server/index.js",
        "s52bbe9230991": "https://raw.githubusercontent.com/Mintplex-Labs/anything-llm/v1.21.0/server/models/systemSettings.js",
        "s0176c052c86e": "https://github.com/Mintplex-Labs/anything-llm/releases/latest"
      }
    },
    "anything-advisories": {
      "name": "AnythingLLM security advisory records",
      "basis": "unknown",
      "sources": {
        "s955d0108241e": "https://github.com/Mintplex-Labs/anything-llm/security/advisories/GHSA-24qj-pw4h-3jmm",
        "sf85338dcba91": "https://github.com/Mintplex-Labs/anything-llm/security/advisories/GHSA-47vr-w3vm-69ch",
        "s61d5fc81e3fb": "https://github.com/Mintplex-Labs/anything-llm/security/advisories/GHSA-xmj6-g32r-fc5q"
      }
    },
    "lobe": {
      "name": "LobeHub",
      "basis": "v2.3.12",
      "sources": {
        "s5cc8daaa3fa0": "https://github.com/lobehub/lobehub/blob/v2.3.12/docs/self-hosting/environment-variables/basic.mdx#L22-L32",
        "s1cd212df786b": "https://github.com/lobehub/lobehub/blob/v2.3.12/docs/self-hosting/environment-variables/auth.mdx",
        "sbae3f4108cfe": "https://github.com/lobehub/lobehub/blob/v2.3.12/docs/self-hosting/environment-variables/auth.mdx#L49-L54",
        "seebbbb928f9b": "https://github.com/lobehub/lobehub/blob/v2.3.12/docs/self-hosting/environment-variables/auth.mdx#L84-L97",
        "sed74d27b2be2": "https://github.com/lobehub/lobehub/releases/tag/v2.3.10",
        "s6c41e815ad13": "https://github.com/lobehub/lobehub/releases/tag/v2.2.18",
        "s5a47d0125252": "https://github.com/lobehub/lobehub/blob/v2.2.16/docs/self-hosting/environment-variables/auth.mdx#L77-L83",
        "s8aeeb4af09d1": "https://github.com/lobehub/lobehub/releases/tag/v2.2.21",
        "sb69605fc899c": "https://github.com/lobehub/lobehub/pull/21431",
        "sbf5cf0b8a69f": "https://github.com/lobehub/lobehub/blob/v2.3.12/src/libs/oidc-provider/jwt.ts#L44-L92",
        "s39f2225bdb71": "https://github.com/lobehub/lobehub/blob/v2.3.12/src/libs/oidc-provider/tokenKeys.ts#L16-L178",
        "scb3ddc84be1f": "https://github.com/lobehub/lobehub/blob/v2.3.12/src/libs/oidc-provider/issueToken.ts#L116-L139",
        "s813c96424ee4": "https://github.com/lobehub/lobehub/blob/v2.3.12/packages/trpc/src/utils/internalJwt.ts#L79-L404",
        "sfabe3874e2fd": "https://github.com/lobehub/lobehub/blob/v2.3.12/apps/server/src/router-hono/standalone.ts",
        "se5d6ca24142d": "https://github.com/lobehub/lobehub/blob/v2.3.12/apps/server/src/router-hono/standaloneServer.ts",
        "s8306f08bf6ad": "https://github.com/lobehub/lobehub/releases/tag/v2.3.12",
        "s10b490475c97": "https://github.com/lobehub/lobehub/blob/v2.3.12/scripts/generate-oidc-jwk.mjs",
        "s18116b26a88c": "https://github.com/lobehub/lobehub/blob/v2.3.12/package.json#L419",
        "s6372c0fb0d0b": "https://github.com/lobehub/lobehub/blob/v2.3.12/src/libs/oidc-provider/jwt.ts#L119-L130",
        "s70699002e416": "https://github.com/lobehub/lobehub/blob/v2.3.12/Dockerfile#L187-L204",
        "s8573986241a6": "https://github.com/lobehub/lobehub/blob/v2.3.12/scripts/serverLauncher/startServer.js#L251-L302",
        "sb10ae935766a": "https://github.com/lobehub/lobehub/blob/v2.3.12/scripts/migrateServerDB/docker.cjs#L8-L10",
        "s66c7955dc029": "https://github.com/lobehub/lobehub/blob/v2.3.12/scripts/migrateServerDB/pgSearchGuard.js#L70-L108",
        "s35944b44bdf4": "https://github.com/lobehub/lobehub/blob/v2.3.12/scripts/_shared/checkDeprecatedAuth.js#L125-L137",
        "sbb358b0471b2": "https://github.com/lobehub/lobehub/blob/v2.3.12/scripts/_shared/checkGatewayConfig.js#L15-L88",
        "s0e8ac71cbfd3": "https://github.com/lobehub/lobehub/blob/v2.3.12/docs/self-hosting/platform/docker.mdx",
        "sedccff7dd258": "https://github.com/lobehub/lobehub/blob/v2.3.12/docker-compose/deploy/docker-compose.yml#L73-L108",
        "sb1967d10cfb1": "https://github.com/lobehub/lobehub/blob/v2.3.12/docs/self-hosting/platform/docker-compose.mdx#L266-L327",
        "s9fb3d8f80917": "https://github.com/lobehub/lobehub/blob/v2.3.12/docs/self-hosting/start.mdx#L20-L99",
        "scf32acb4f948": "https://github.com/lobehub/lobehub/blob/v2.3.12/src/libs/better-auth/define-config.ts#L122-L400",
        "s530191cdb83b": "https://github.com/lobehub/lobehub/blob/v2.3.12/src/libs/better-auth/plugins/passkey.ts#L10-L77",
        "sa0d71cff57ce": "https://github.com/lobehub/lobehub/blob/v2.3.12/package.json#L207",
        "s12d8f88faf2d": "https://github.com/better-auth/better-auth/blob/v1.7.16/packages/passkey/src/routes.ts#L219-L633",
        "sf658b1e41201": "https://github.com/better-auth/better-auth/blob/v1.7.16/packages/passkey/src/routes.ts#L961-L1026",
        "s5dc38fcd96c8": "https://github.com/better-auth/better-auth/blob/v1.7.16/packages/passkey/src/routes.ts#L1148-L1198",
        "s7b3ab5cf83e7": "https://github.com/lobehub/lobehub/blob/v2.3.12/packages/database/src/schemas/betterAuth.ts#L103-L130",
        "s4288c46029c4": "https://github.com/better-auth/better-auth/blob/v1.7.16/packages/better-auth/src/oauth2/link-account.ts#L196-L680",
        "s232e4b1f600a": "https://github.com/lobehub/lobehub/blob/v2.3.12/src/libs/better-auth/utils/passkey.ts#L26-L27",
        "se70760143787": "https://github.com/lobehub/lobehub/blob/v2.3.12/packages/business-server/src/passkey.ts",
        "safc4e2ea5bf9": "https://github.com/lobehub/lobehub/blob/v2.3.12/src/libs/better-auth/plugins/email-whitelist.ts#L26-L98",
        "s5602c7b8da0f": "https://github.com/lobehub/lobehub/blob/v2.3.12/packages/env/src/auth.ts",
        "sb6448fc3578e": "https://github.com/lobehub/lobehub/blob/v2.3.12/packages/env/src/app.ts#L4-L8",
        "s798569278edb": "https://github.com/lobehub/lobehub/blob/v2.3.12/apps/server/src/routeHandlers/mcp/route.ts",
        "s833ff3c0796e": "https://github.com/lobehub/lobehub/blob/v2.3.12/packages/openapi/src/mcp/server.ts#L263-L271",
        "sc6d0c1e2fa53": "https://github.com/lobehub/lobehub/blob/v2.3.12/apps/server/src/router-hono/index.ts#L28-L74",
        "s3b5afeabb272": "https://github.com/lobehub/lobehub/blob/v2.3.12/apps/server/src/router-hono/spa/index.ts#L149-L153",
        "sf3608fa9bd76": "https://github.com/lobehub/lobehub/blob/v2.3.12/.env.example#L389-L393",
        "sed779cafd50a": "https://github.com/lobehub/lobehub/blob/v2.3.12/src/libs/better-auth/plugins/deferred-session-refresh.ts#L7-L11",
        "sc7e47ab8900e": "https://github.com/lobehub/lobehub/blob/v2.3.12/packages/openapi/src/middleware/auth.ts#L80-L123",
        "se1a9e936486e": "https://github.com/lobehub/lobehub/blob/v2.3.12/packages/trpc/src/lambda/context.ts#L48-L81",
        "s6395ac1a6534": "https://github.com/lobehub/lobehub/blob/v2.3.12/packages/database/src/models/apiKey.ts#L13-L25",
        "se4415b38e51e": "https://github.com/lobehub/lobehub/blob/v2.3.12/package.json#L385"
      }
    },
    "lobe-docs": {
      "name": "LobeHub documentation (rolling)",
      "basis": "unknown",
      "sources": {
        "s84e88654e760": "https://lobehub.com/only-ai/markdown/docs/en/self-hosting/environment-variables/auth"
      }
    },
    "lobe-old": {
      "name": "LobeChat documentation",
      "basis": "v1.143.3",
      "sources": {
        "sf4f388388498": "https://github.com/lobehub/lobehub/blob/v1.143.3/docs/self-hosting/server-database.mdx",
        "s7b2841f3915c": "https://github.com/lobehub/lobehub/blob/v1.143.3/docs/self-hosting/advanced/upstream-sync.mdx"
      }
    },
    "lobe-image": {
      "name": "LobeHub lobe-chat source",
      "basis": "v1.143.3",
      "sources": {
        "s8995d33d1d02": "https://github.com/lobehub/lobe-chat/tree/v1.143.3"
      }
    },
    "chainlit": {
      "name": "Chainlit documentation",
      "basis": "unknown",
      "sources": {
        "sa8ffef5a2afe": "https://docs.chainlit.io/authentication/overview",
        "sfc1842532120": "https://docs.chainlit.io/authentication/password"
      }
    },
    "openhands": {
      "name": "OpenHands documentation",
      "basis": "unknown",
      "sources": {
        "s1756d23e1d0b": "https://docs.openhands.dev/overview/faqs",
        "s0ceb47353632": "https://docs.openhands.dev/openhands/usage/run-openhands/local-setup",
        "sf175ccb79f5f": "https://docs.openhands.dev/openhands/usage/agent-canvas/setup",
        "s86f5460a0a35": "https://docs.openhands.dev/openhands/usage/agent-canvas/backend-setup/docker",
        "sa6c6207099a3": "https://docs.openhands.dev/openhands/usage/agent-canvas/backend-setup/docker-execution",
        "s424b09cf5512": "https://docs.openhands.dev/openhands/usage/agent-canvas/backend-setup/local",
        "s6824f4e34fa3": "https://docs.openhands.dev/openhands/usage/agent-canvas/backend-setup/vm",
        "sf07ce0af3c5c": "https://docs.openhands.dev/openhands/usage/agent-canvas/mobile-access"
      }
    },
    "docker": {
      "name": "Docker CLI",
      "basis": "v27.5.1",
      "sources": {
        "s52c162a9786f": "https://github.com/docker/cli/blob/v27.5.1/docs/reference/commandline/container_run.md",
        "s8c2adc7212d7": "https://github.com/docker/cli/blob/v27.5.1/docs/reference/commandline/container_run.md#L626-L640",
        "s2611a6021e2f": "https://github.com/docker/cli/blob/v27.5.1/opts/env.go#L18-L31",
        "s9a4c6197f246": "https://github.com/docker/cli/blob/v27.5.1/pkg/kvfile/kvfile.go#L54-L69",
        "sdc1935b6999f": "https://github.com/docker/cli/blob/v27.5.1/opts/parse.go#L19-L39",
        "sd1025af9c6ff": "https://github.com/docker/cli/blob/v27.5.1/pkg/kvfile/kvfile.go#L121-L126"
      }
    },
    "compose": {
      "name": "Docker Compose",
      "basis": "v2.32.4",
      "sources": {
        "s14c0c0a70b7e": "https://github.com/docker/compose/blob/v2.32.4/go.mod#L5-L18",
        "se594167796f7": "https://github.com/docker/compose/blob/v2.32.4/pkg/compose/create.go#L1029-L1084",
        "sf6263e4f21f0": "https://github.com/docker/compose/blob/v2.32.4/pkg/compose/secrets.go#L101",
        "s0d8af80827c8": "https://github.com/docker/compose/blob/v2.32.4/pkg/compose/secrets.go#L31-L61"
      }
    },
    "compose-go": {
      "name": "compose-go",
      "basis": "v2.4.7",
      "sources": {
        "s25bb7bb5626f": "https://github.com/compose-spec/compose-go/blob/v2.4.7/types/project.go#L631-L664"
      }
    },
    "moby": {
      "name": "Moby",
      "basis": "v27.5.1",
      "sources": {
        "s638ae9c795a2": "https://github.com/moby/moby/blob/v27.5.1/api/types/container/config.go#L55",
        "sa3cf5ca8ad4d": "https://github.com/moby/moby/blob/v27.5.1/daemon/inspect.go#L107-L110"
      }
    },
    "docker-docs": {
      "name": "Docker documentation (rolling)",
      "basis": "unknown",
      "sources": {
        "s7d01e20ca210": "https://docs.docker.com/reference/cli/docker/compose/up/",
        "s28d11d277422": "https://docs.docker.com/compose/how-tos/environment-variables/envvars/",
        "s30b2db251b76": "https://docs.docker.com/reference/cli/docker/compose/down/",
        "s2c310f674d98": "https://docs.docker.com/reference/cli/docker/container/update/"
      }
    },
    "python": {
      "name": "Python documentation",
      "basis": "unknown",
      "sources": {
        "se86233c0ce69": "https://docs.python.org/3/library/os.html",
        "s7a54556e5dac": "https://docs.python.org/3/library/hmac.html"
      }
    },
    "owasp": {
      "name": "OWASP password guidance",
      "basis": "unknown",
      "sources": {
        "s49e8d76431d9": "https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html"
      }
    },
    "curl": {
      "name": "curl minimum write-out version",
      "basis": "7.75.0",
      "sources": {
        "s2b2686afaf41": "https://curl.se/docs/manpage.html"
      }
    },
    "linux": {
      "name": "Linux permissions and tools",
      "basis": "unknown",
      "sources": {
        "s31f41c54750c": "https://man7.org/linux/man-pages/man5/acl.5.html",
        "s08902025e5f9": "https://man7.org/linux/man-pages/man1/getfacl.1.html"
      }
    },
    "npm": {
      "name": "npm registry record of jose",
      "basis": "unknown",
      "sources": {
        "s0b4cdaaa6949": "https://registry.npmjs.org/jose"
      }
    },
    "hub": {
      "name": "Docker Hub image tags",
      "basis": "unknown",
      "sources": {
        "s27066c56fb05": "https://hub.docker.com/r/paradedb/paradedb/tags",
        "s45c047e9ef6a": "https://hub.docker.com/r/lobehub/lobehub/tags"
      }
    },
    "engine": {
      "name": "Docker Engine",
      "basis": "29.10.2",
      "sources": {
        "sa307a330f044": "https://github.com/moby/moby/releases/tag/docker-v29.10.2"
      }
    }
  },
  "claims": {
    "anything-single": {"text": "Docker single-user password protection is optional and grants every holder settings/admin/chat access, not per-user isolation.", "components": ["anything"], "sources": ["anything:s6b5aa8c91ad3"], "status": "REASONED"},
    "anything-roles": {"text": "Multi-user mode is preferred: Admin has full access, Manager all workspaces without provider/store settings, Default only assigned workspaces.", "components": ["anything"], "sources": ["anything:s6b5aa8c91ad3"], "status": "REASONED"},
    "anything-mode": {"text": "Enabling multi-user mode cannot be reverted to single-user; choose deliberately.", "components": ["anything"], "sources": ["anything:s6b5aa8c91ad3"], "status": "REASONED"},
    "anything-bind": {"text": "Guide advice: publish AnythingLLM only on loopback 3001 and put proxy TLS/login in front.", "components": ["anything", "docker"], "sources": ["anything:s6b5aa8c91ad3", "docker:s52c162a9786f"], "status": "REASONED"},
    "anything-release": {"text": "The vendor's release page marked v1.21.0 as the latest AnythingLLM release on 29 December 2026. Guide advice: run the latest release and name its number, not the moving tag latest.", "components": ["anything-image"], "sources": ["anything-image:s0176c052c86e"], "status": "REASONED"},
    "anything-storage": {"text": "The image needs STORAGE_DIR; the vendor's path is /app/server/storage. Run on 1.21.0, 29 December 2026: without it the image warned and exited; the guide's line, no capability added, served; a workspace held over a new container on the same volume. Guide advice: keep storage in a named volume and leave out SYS_ADMIN, which the vendor ties to the built-in Chromium; that browser was not tried.", "components": ["anything-image"], "sources": ["anything-image:sa4768df9b974", "anything-image:scee83ea80a65", "anything-image:sc0489aba02ef"], "status": "REASONED"},
    "anything-env": {"text": "At v1.21.0 the instance password (AUTH_TOKEN) and JWT_SECRET are written to /app/server/.env, outside the storage volume, and loaded at start. Run on 1.21.0, 29 December 2026: without the mounted file a new container answered a protected route with 200; with a host file made first, UID 1000, mode 0600, the login held over a new container. Docker made a directory of a missing -v file.", "components": ["anything-image"], "sources": ["anything-image:sa4768df9b974", "anything-image:scee83ea80a65", "anything-image:sc0489aba02ef", "anything-image:sef0f36e7d337", "anything-image:s57115c0feaa7", "anything-image:sd9c5dd5a7619", "anything-image:s286eaa6a6183", "anything-image:sc3809b84a672"], "status": "REASONED"},
    "anything-uid": {"text": "The image runs as UID 1000, so the settings file belongs to that UID. Run 30 December 2026: 1.21.0 did not start with a file that UID 1000 could not read and write. Reasoned, with no cited source: on most Linux hosts UID 1000 is the first login account, which can read the file despite mode 0600. Guide advice: see the holder with getent passwd 1000; use a host where it is the operator's alone.", "components": ["anything-image"], "sources": ["anything-image:sef0f36e7d337"], "status": "REASONED"},
    "anything-jwt": {"text": "At v1.21.0 multi-user mode is a setting record and accounts are user records; turning it on writes JWT_SECRET to .env. Run on 1.21.0, 29 December 2026: mode and account held over a new container; with JWT_SECRET missing a login gave 500 and a request with no token got 401; a new secret ended earlier tokens. Inference: the records stay with the storage volume.", "components": ["anything-image"], "sources": ["anything-image:s52bbe9230991", "anything-image:sd9c5dd5a7619", "anything-image:sff4ee7504471", "anything-image:s286eaa6a6183"], "status": "REASONED"},
    "anything-jwt-example": {"text": "The vendor's Compose example sets a fixed public text as JWT_SECRET, and .env.example prints another. At v1.21.0 every token signed with JWT_SECRET is accepted, and multi-user mode keeps a secret already set. Guide advice: never carry an example over; replace it, after which every user logs in again. No token was forged. Run 29 December 2026: a new secret replaced it.", "components": ["anything-image"], "sources": ["anything-image:sa4768df9b974", "anything-image:sc0489aba02ef", "anything-image:sd9c5dd5a7619", "anything-image:sff4ee7504471"], "status": "REASONED"},
    "anything-check": {"text": "Guide advice: after every new container, an image update included, /api/system/check-token without a token must answer 401; 200 means open, whatever RequiresAuth says. 401 counts only with the right setup-complete fields, the new container in docker ps and, where the volume held workspaces, the workspaces listed. Both check commands ran as printed on 1.21.0, 29 December 2026, in both modes.", "components": ["anything-image"], "sources": ["anything-image:s52bbe9230991", "anything-image:sd9c5dd5a7619", "anything-image:s286eaa6a6183", "anything-image:sc3809b84a672"], "status": "REASONED"},
    "anything-open": {"text": "In single-user mode the login is asked only when AUTH_TOKEN and JWT_SECRET are both set and not empty. Run on 1.21.0, 29 and 30 December 2026: with either name missing, and with either name empty among the variables although the file held both, a protected route answered 200 without a token. Guide advice: set both, and give neither an empty variable.", "components": ["anything-image", "anything-advisories"], "sources": ["anything-image:s286eaa6a6183", "anything-image:s52bbe9230991", "anything-advisories:s955d0108241e"], "status": "REASONED"},
    "anything-origin": {"text": "At v1.21.0 the server accepts any web origin (cors origin true), which GHSA-24qj-pw4h-3jmm reports for 1.11.1 with no fixed version. That record, marked Disputed Severity, says Chromium-based browsers block such requests and Firefox 148 did not. Guide advice: set the login directly after the first start; 127.0.0.1 alone does not replace it. Not tried from a browser.", "components": ["anything-image", "anything-advisories"], "sources": ["anything-image:sc3809b84a672", "anything-advisories:s955d0108241e"], "status": "REASONED"},
    "anything-prelogin": {"text": "GHSA-47vr-w3vm-69ch (password recovery) and GHSA-xmj6-g32r-fc5q (file exports) concern routes used before a login; neither record lists a fixed version. At v1.21.0 system.js holds no data-exports text; a moved route was not read, and the first is not established. Guide advice: keep the proxy with its own login in front and the port on loopback.", "components": ["anything-image", "anything-advisories"], "sources": ["anything-image:sd9c5dd5a7619", "anything-advisories:sf85338dcba91", "anything-advisories:s61d5fc81e3fb"], "status": "REASONED"},
    "lobe-image-noauth": {"text": "In the recorded run, lobehub/lobe-chat 1.143.3, started with the block this guide used to give and a provider key, asked for no login: a request without a login could use the key, and may have obtained it.", "components": ["lobe-image"], "sources": ["lobe-image:s8995d33d1d02"], "status": "DEMONSTRATED", "evidence": "On 30 December 2026, on a throwaway Ubuntu 24.04 runner with Docker Engine 28.0.4, the start block of release 1.1.9 started `lobehub/lobe-chat` with made-up values. The untagged image and tag `1.143.3` had the same digest, `sha256:b2d2454525523d9f0a19c79661f83ec45f13363dbadd5c1180887e77af35d872`. Added to the block were a made-up provider key, the address of a stand-in for the provider, a container name and a Docker network. The block ran five times: untagged, at `1.143.3`, and at `1.143.3` with `ACCESS_CODE`, with NextAuth settings, and with both. Each time the same set of requests went to the container, and none of them came from a signed-in user."},
    "lobe-image-settings": {"text": "By the source read, the lobehub/lobe-chat image at 1.143.3 does not read AUTH_SSO_PROVIDERS or AUTH_ALLOWED_EMAILS; the files inside the image were not searched.", "components": ["lobe-image"], "sources": ["lobe-image:s8995d33d1d02"], "status": "REASONED"},
    "lobe-access-code": {"text": "In one of the two recorded runs with ACCESS_CODE set, a request without a login and without the code could still use the server's own key.", "components": ["lobe-image"], "sources": ["lobe-image:s8995d33d1d02"], "status": "DEMONSTRATED", "evidence": "On 30 December 2026, on a throwaway Ubuntu 24.04 runner with Docker Engine 28.0.4, the start block of release 1.1.9 started `lobehub/lobe-chat` with made-up values. The untagged image and tag `1.143.3` had the same digest, `sha256:b2d2454525523d9f0a19c79661f83ec45f13363dbadd5c1180887e77af35d872`. Added to the block were a made-up provider key, the address of a stand-in for the provider, a container name and a Docker network. The block ran five times: untagged, at `1.143.3`, and at `1.143.3` with `ACCESS_CODE`, with NextAuth settings, and with both. Each time the same set of requests went to the container, and none of them came from a signed-in user."},
    "lobe-access-code-limit": {"text": "Guide advice: ACCESS_CODE is not a login for each person and does not replace a proxy's own login.", "components": ["lobe-image"], "sources": ["lobe-image:s8995d33d1d02"], "status": "REASONED"},
    "lobe-stop": {"text": "In the recorded runs with LobeChat 1.143.3, docker stop on a paused --rm container let the app answer again. With the closing order in its earlier form, no request was answered from the pause on, except where a systemd unit was turned off 20 seconds after docker kill: the app came back. A short inspect command stood in place of the saving block.", "components": ["docker"], "sources": ["docker:s52c162a9786f"], "status": "DEMONSTRATED", "evidence": "Further runs that day (GitHub `ubuntu-24.04`, Docker Engine 28.0.4) showed that `docker stop` on a paused `--rm` container, and turning a systemd unit off while it was paused, let the app answer again. The commands of the order in its earlier form then ran, in its order, in 12 cases, with a short `docker container inspect` command in place of the saving block. In the three cases with 20 seconds between the kill and turning the systemd unit off, the app came back and answered until a further `docker kill`. In the other nine no request was answered from the pause on, also a minute later and after a restart of Docker. `docker kill` gives no clean shutdown, and no database was tried in these LobeChat runs."},
    "lobe-vault": {"text": "KEY_VAULTS_SECRET encrypts stored provider credentials; make it with openssl rand -base64 32 and keep it for the data lifetime, not as a login password. It also serves as an internal credential; its reach from outside is not established. Guide advice: if others could read the env file, keep this key, pause, revoke the stored keys, then replace AUTH_SECRET, the Google secret and JWKS_KEY.", "components": ["lobe"], "sources": ["lobe:s5cc8daaa3fa0", "lobe:s8573986241a6"], "status": "REASONED"},
    "lobe-session": {"text": "Better Auth requires AUTH_SECRET, generated the same way; it encrypts session tokens.", "components": ["lobe", "lobe-docs"], "sources": ["lobe-docs:s84e88654e760", "lobe:s1cd212df786b"], "status": "REASONED"},
    "lobe-sso": {"text": "AUTH_SSO_PROVIDERS selects providers and matching credentials; AUTH_DISABLE_EMAIL_PASSWORD=1 forces SSO-only login. The launch block allows Google only. At v2.3.12 the start stops for NextAuth or Clerk variables and asks for a migration to Better Auth; its pages were not read. For Google the redirect URI is the public address followed by /api/auth/callback/google. No Google sign-in was run.", "components": ["lobe", "lobe-docs"], "sources": ["lobe-docs:s84e88654e760", "lobe:s1cd212df786b", "lobe:sf3608fa9bd76", "lobe:s35944b44bdf4"], "status": "REASONED"},
    "lobe-admission": {"text": "AUTH_ALLOWED_EMAILS defaults empty, permitting all emails. At v2.3.12 it compares the text of an address when an account is made or its address changes, and does not show who owns it. Guide advice: set explicit addresses or domains for registration. No step is established that surely ends a person's access, so put a login at the proxy that can be closed for one person.", "components": ["lobe", "lobe-docs"], "sources": ["lobe-docs:s84e88654e760", "lobe:s1cd212df786b", "lobe:safc4e2ea5bf9"], "status": "REASONED"},
    "lobe-verification": {"text": "At v2.3.12 AUTH_EMAIL_VERIFICATION defaults to 0; 1 asks for a confirmed address and needs SMTP. Run 29 December 2026, passwords on, no mail server: unset, a made-up address of an allowed domain got an account and a session, one outside the list got 403; at 1 the new address got no session. Guide advice: with passwords on, set it to 1.", "components": ["lobe"], "sources": ["lobe:s1cd212df786b", "lobe:scf32acb4f948", "lobe:s5602c7b8da0f", "lobe:safc4e2ea5bf9"], "status": "REASONED"},
    "lobe-sso-scope": {"text": "v2.3.10 notes: SSO links only by verified email; SSO-only and allowlist cover email flows. Inference: earlier releases may miss flows, so run none before v2.3.10. Leave AUTH_TRUSTED_SSO_PROVIDERS unset (page read at v2.3.12).", "components": ["lobe"], "sources": ["lobe:sed74d27b2be2", "lobe:sbae3f4108cfe"], "status": "REASONED"},
    "lobe-release": {"text": "v2.3.12 notes: the app runs on a Hono server, Next.js is removed, and database migrations 0250 to 0261 run on startup, so back up before upgrading; 0261 blocks writes to message_plugins while it runs. The image still listens on 3210. Guide advice: run lobehub/lobehub:2.3.12 or a later release of the line.", "components": ["lobe"], "sources": ["lobe:s8306f08bf6ad", "lobe:s70699002e416"], "status": "REASONED"},
    "lobe-jwks": {"text": "Docs, v2.2.18 notes: JWKS_KEY is a required RS256 JWKS secret, deployment-specific, never an example key. PR 21431: the first RS256 key signs; remove the old public key after the token retention window. Code (v2.3.12): all listed RS256 RSA keys verify, the first signs internal tokens. Inference: list the new key first, keep the old one whole until that window ends; remove an exposed key entirely.", "components": ["lobe"], "sources": ["lobe:seebbbb928f9b", "lobe:s5a47d0125252", "lobe:s6c41e815ad13", "lobe:s8aeeb4af09d1", "lobe:sb69605fc899c", "lobe:sbf5cf0b8a69f", "lobe:s39f2225bdb71", "lobe:scb3ddc84be1f", "lobe:s813c96424ee4", "lobe:s6372c0fb0d0b", "lobe:sbb358b0471b2"], "status": "REASONED"},
    "lobe-jwks-script": {"text": "At v2.3.12 jwt.ts names scripts/generate-oidc-jwk.mjs as the generator. It needs jose and prints one RS256 key pair as one-line JWKS JSON on standard output and again on standard error. Guide advice: on a trusted machine, in a folder with only that script and jose, write a private file, check its mode and drop standard error; never use an online generator. OIDC_JWKS_KEY stops the start.", "components": ["lobe", "npm"], "sources": ["lobe:s10b490475c97", "lobe:sbf5cf0b8a69f", "lobe:s18116b26a88c", "lobe:s35944b44bdf4", "lobe:sbb358b0471b2", "npm:s0b4cdaaa6949"], "status": "REASONED"},
    "lobe-mfa": {"text": "Guide advice: enforce MFA at your proxy's login and at the SSO provider. At v2.3.12 AUTH_DISABLE_EMAIL_PASSWORD=1 turns off password, email code and magic link sign-in; the passkey plugin is added with no condition, and the files read hold no setting for it. Not established: whether the sign-in page offers it. Guide advice: try it before publishing.", "components": ["lobe", "lobe-docs"], "sources": ["lobe-docs:s84e88654e760", "lobe:s1cd212df786b", "lobe:s8306f08bf6ad", "lobe:scf32acb4f948", "lobe:s530191cdb83b", "lobe:s232e4b1f600a", "lobe:se70760143787", "lobe:s5602c7b8da0f"], "status": "REASONED"},
    "lobe-passkey": {"text": "At v2.3.12 LobeHub passes no registration option to @better-auth/passkey 1.7.16, whose default lets only a signed-in person with a fresh session add a passkey. So a passkey makes no new account. Read from source, not run. The code read checks AUTH_ALLOWED_EMAILS for new accounts and changed addresses only. Guide advice: test it with a sign-in that works before the address leaves the list.", "components": ["lobe"], "sources": ["lobe:s530191cdb83b", "lobe:sa0d71cff57ce", "lobe:s12d8f88faf2d", "lobe:s232e4b1f600a", "lobe:s1cd212df786b", "lobe:safc4e2ea5bf9"], "status": "REASONED"},
    "lobe-passkey-removal": {"text": "Guide advice: when a person is removed, close their login at the proxy, which must be the only way in. By source, not run: at v2.3.12 AUTH_ALLOWED_EMAILS is not checked when an existing account signs in with Google again. A passkey sign-in needs a record in the table passkey. An open session can go on; its length is not established. No step for an operator to ban or delete one account was found.", "components": ["lobe"], "sources": ["lobe:sf658b1e41201", "lobe:s5dc38fcd96c8", "lobe:s7b3ab5cf83e7", "lobe:s4288c46029c4", "lobe:safc4e2ea5bf9", "lobe:sed779cafd50a", "lobe:se4415b38e51e"], "status": "REASONED"},
    "lobe-apikey-removal": {"text": "By source, not run: in the API key code read at v2.3.12, this guide found no check for a banned owner, so a removed person's key may go on working. Guide advice: let no path to the API past the login at your proxy.", "components": ["lobe"], "sources": ["lobe:sc7e47ab8900e", "lobe:se1a9e936486e", "lobe:s6395ac1a6534"], "status": "REASONED"},
    "lobe-mcp": {"text": "v2.3.12 notes: an MCP server at /mcp on the deployment's own address, for an API key or an OAuth sign-in. The route file has no check of its own; a comment says the caller is authenticated already. Not established: whether a request without a token is refused. Guide advice: refuse /mcp at the proxy unless it is used and such a refusal was seen.", "components": ["lobe"], "sources": ["lobe:s8306f08bf6ad", "lobe:s798569278edb", "lobe:s833ff3c0796e", "lobe:sc6d0c1e2fa53"], "status": "REASONED"},
    "docker-input": {"text": "Docker --env-file reads a named file, not stdin; -e NAME uses CLI environment, while -e NAME=value exposes argv.", "components": ["docker"], "sources": ["docker:s52c162a9786f", "docker:s8c2adc7212d7", "docker:s2611a6021e2f", "docker:s9a4c6197f246"], "status": "REASONED"},
    "docker-envfile": {"text": "Bare names in env files import CLI environment. Guide advice: validate exactly the intended secret assignments and reject extra/missing/duplicate lines.", "components": ["docker"], "sources": ["docker:sdc1935b6999f", "docker:sd1025af9c6ff"], "status": "REASONED"},
    "compose-envfile": {"text": "Compose env_file resolves environment via compose-go v2.4.7, pinned by Compose v2.32.4.", "components": ["compose", "compose-go"], "sources": ["compose:s14c0c0a70b7e", "compose-go:s25bb7bb5626f"], "status": "REASONED"},
    "compose-secrets": {"text": "Compose file secrets mount read-only under /run/secrets; environment secrets are copied there, default 0444, and need an application reader.", "components": ["compose"], "sources": ["compose:se594167796f7", "compose:sf6263e4f21f0", "compose:s0d8af80827c8"], "status": "REASONED"},
    "lobe-file-input": {"text": "The cited variable pages (v2.3.12) document these secrets as environment variables; a recorded v2.2.16 tree search, not repeated at a later tag and with no cited source, found no KEY_VAULTS_SECRET_FILE, AUTH_SECRET_FILE or AUTH_GOOGLE_SECRET_FILE.", "components": ["lobe"], "sources": ["lobe:s5cc8daaa3fa0", "lobe:s1cd212df786b"], "status": "REASONED"},
    "lobe-file": {"text": "Create the durable plaintext env file once in protected directories; never replace a live encryption key, refuse a default ACL or missing getfacl, check mode 0600 after the write and discard partial failed writes.", "components": ["lobe", "docker", "linux"], "sources": ["lobe:s5cc8daaa3fa0", "lobe:s1cd212df786b", "docker:s52c162a9786f", "linux:s31f41c54750c", "linux:s08902025e5f9"], "status": "REASONED"},
    "lobe-browser-chats": {"text": "By the vendor's v1.143.3 pages, LobeChat without DATABASE_URL keeps its chats in a database in each user's browser by default, so a backup of the new database does not hold them. Guide advice: close an exposed app first; else let each user save the chats they need before that. No tested way is known to get them out after a pause or stop. Whether the new release shows such chats was not tried.", "components": ["lobe-old"], "sources": ["lobe-old:sf4f388388498", "lobe-old:s7b2841f3915c"], "status": "REASONED"},
    "lobe-launch": {"text": "Guide advice: two validated env files, loopback 3210 publication, non-secret settings on argv. The block refuses a file that is missing, not mode 0600 or of another form, published example values, and example addresses in APP_URL or the allowed list. A published KEY_VAULTS_SECRET starts only on request and ends with 1, because stored data needs it. Status 0 is no pass.", "components": ["lobe", "docker", "hub"], "sources": ["lobe:s1cd212df786b", "docker:s52c162a9786f", "lobe:s0e8ac71cbfd3", "lobe:sbb358b0471b2", "lobe:s5cc8daaa3fa0", "hub:s45c047e9ef6a"], "status": "REASONED"},
    "lobe-launch-run": {"text": "Run on 2.3.12, 29 December 2026. With a stand-in for docker, in an earlier form: a secrets.env of mode 0644 or 0640, a missing db.env, a db.env of mode 0644 and an example address were refused, and no start was recorded. With the real Docker, --network added and both files private, the start was accepted and LobeChat came up; a later form did so too and refused published examples.", "components": ["lobe", "docker"], "sources": ["lobe:s1cd212df786b", "docker:s52c162a9786f"], "status": "DEMONSTRATED", "evidence": "With a `secrets.env` of mode `0644`, and then of `0640`, it ended with 2 and named the mode."},
    "lobe-db": {"text": "At v2.3.12 the start stops without DATABASE_URL and, by default, without pg_search. Guide advice: keep DATABASE_URL and an optional APP_URL in a second env file, db.env, mode 0600, and publish no database port.", "components": ["lobe", "hub"], "sources": ["lobe:s70699002e416", "lobe:s8573986241a6", "lobe:sb10ae935766a", "lobe:s66c7955dc029", "lobe:s0e8ac71cbfd3", "lobe:sedccff7dd258", "lobe:sb1967d10cfb1", "lobe:s9fb3d8f80917", "lobe:s35944b44bdf4", "lobe:sb6448fc3578e", "lobe:scf32acb4f948", "hub:s27066c56fb05"], "status": "REASONED"},
    "lobe-db-run": {"text": "Run on 2.3.12, 29 December 2026, with a new ParadeDB container: without DATABASE_URL the container was not up and its log named DATABASE_URL; with it alone, and with APP_URL too, LobeChat came up. No lasting database setup was tested.", "components": ["lobe"], "sources": ["lobe:s8573986241a6", "lobe:sb10ae935766a"], "status": "DEMONSTRATED", "evidence": "Without `DATABASE_URL` the block ended with 1 and `FINDING: the container lobechat is not up`, and the container's log named `DATABASE_URL`."},
    "lobe-up": {"text": "Guide advice: after every start, pass only when the container lobechat runs the pinned image without restarting, publishes 3210 on 127.0.0.1 alone, answers / there with HTTP 2xx or 3xx, and is unchanged 10 seconds later. No test of login, allowlist, JWKS_KEY or later faults. /health is a fixed answer.", "components": ["lobe", "docker", "curl"], "sources": ["lobe:sfabe3874e2fd", "lobe:se5d6ca24142d", "docker:s52c162a9786f", "curl:s2b2686afaf41", "lobe:sc6d0c1e2fa53", "lobe:s3b5afeabb272"], "status": "REASONED"},
    "lobe-up-run": {"text": "Run on 2.3.12, 29 December 2026: the check block gave a finding with status 1 when the container had no database and when it was stopped, status 3 without a container, and its pass line with status 0 when LobeChat was up, with DATABASE_URL alone and with APP_URL too.", "components": ["lobe", "docker", "curl"], "sources": ["lobe:sc6d0c1e2fa53", "docker:s52c162a9786f", "curl:s2b2686afaf41"], "status": "DEMONSTRATED", "evidence": "After `docker stop`, port 3210 refused the connection on the host itself, and the block ended with 1 and the same `FINDING`."},
    "container-secrets": {"text": "Environment values remain readable through Docker inspect for running/stopped containers and process environ during lifetime; env-file avoids CLI argv, not operator access.", "components": ["moby", "docker"], "sources": ["moby:s638ae9c795a2", "moby:sa3cf5ca8ad4d", "docker:s52c162a9786f"], "status": "REASONED"},
    "container-save": {"text": "Guide advice: if exposed, pause, revoke keys, save, copy, look, find starter and stop command, end in one line, make anew; never docker stop. Open separate database: disconnect/INPUT rules, dump. Else save, stop; with a service: closing order; with --rm pause, save, copy, kill. Run 30 December 2026, Docker 28.0.4: block on alpine; earlier order on LobeChat, AnythingLLM; disconnect on postgres:17.", "components": ["moby", "docker"], "sources": ["moby:s638ae9c795a2", "moby:sa3cf5ca8ad4d", "docker:s52c162a9786f"], "status": "REASONED"},
    "container-restart": {"text": "Docker's page says that the restart policy of a container started with --rm cannot be updated. Run 30 December 2026, Docker 28.0.4, LobeChat 1.143.3 and AnythingLLM 1.21.0: docker update --restart=no ended with 0 on such containers while paused. Guide advice: note the policy, set it to no before the old container ends, so that Docker does not start it again.", "components": ["docker-docs"], "sources": ["docker-docs:s2c310f674d98"], "status": "REASONED"},
    "compose-changeover": {"text": "Guide advice: with Docker Compose, keep a copy of the file that only you can read, take the old service out first, and look for COMPOSE_REMOVE_ORPHANS before each up, and do not run down. Do not add --remove-orphans while the old container is kept. Run 29 December 2026, v2.38.2, a stand-in: left in, a later up -d started the old container; taken out, it stayed stopped; --remove-orphans removed it.", "components": ["docker-docs"], "sources": ["docker-docs:s7d01e20ca210", "docker-docs:s28d11d277422", "docker-docs:s30b2db251b76"], "status": "REASONED"},
    "chainlit-default": {"text": "Chainlit applications are public by default; set CHAINLIT_AUTH_SECRET and at least one password/OAuth/header callback.", "components": ["chainlit"], "sources": ["chainlit:sa8ffef5a2afe"], "status": "REASONED"},
    "chainlit-callback": {"text": "Password callback returns a user on success and None on refusal; shared credential creates one identity without individual revocation.", "components": ["chainlit"], "sources": ["chainlit:sfc1842532120"], "status": "REASONED"},
    "chainlit-environment": {"text": "Example reads credentials once at import, fails on missing or empty values, and requires restart to adopt replacements.", "components": ["python", "chainlit"], "sources": ["python:se86233c0ce69", "chainlit:sfc1842532120"], "status": "REASONED"},
    "chainlit-comparison": {"text": "Both compare_digest calls run before combining results; content-based short-circuiting is avoided, but types/lengths and whole callback timing are not concealed.", "components": ["python"], "sources": ["python:s7a54556e5dac"], "status": "REASONED"},
    "chainlit-rotation": {"text": "Password replacement stops new logins, not existing signed sessions; rotate CHAINLIT_AUTH_SECRET too to invalidate them.", "components": ["chainlit"], "sources": ["chainlit:sa8ffef5a2afe"], "status": "REASONED"},
    "chainlit-accounts": {"text": "Chainlit persists users but supplies no password-account management; per-user store/verification are the application's responsibility, with Argon2id for new hashes.", "components": ["chainlit", "owasp"], "sources": ["chainlit:sfc1842532120", "owasp:s49e8d76431d9"], "status": "REASONED"},
    "chainlit-mfa": {"text": "The Chainlit authentication overview names no second factor. Guide advice: use an enforcing identity provider or authenticating proxy.", "components": ["chainlit"], "sources": ["chainlit:sa8ffef5a2afe"], "status": "REASONED"},
    "openhands-boundary": {"text": "Agent Canvas is the maintained local OpenHands; the setup page calls the older GUI deprecated. Everyone with the backend's API key has the same full access; roles and single sign-on belong to Enterprise. With npm the agent runs with your account's permissions, in Docker with the folders mounted. Never run here. Guide advice: give no one the key whom you would not give a shell.", "components": ["openhands"], "sources": ["openhands:s1756d23e1d0b", "openhands:s0ceb47353632", "openhands:sf175ccb79f5f"], "status": "REASONED"},
    "openhands-bind": {"text": "The vendor's Agent Canvas Docker lines publish 127.0.0.1:8000. With a container for each conversation the launcher listens on 0.0.0.0. For plain agent-canvas the address is not stated. Guide advice: loopback publication, no session key in the page, 8000 firewalled before the start, ss after it, and an SSH tunnel or a proxy with a login. The old GUI publishes 3000 on every address. Not run.", "components": ["openhands"], "sources": ["openhands:s0ceb47353632", "openhands:sf175ccb79f5f", "openhands:s86f5460a0a35", "openhands:sa6c6207099a3", "openhands:s424b09cf5512", "openhands:s6824f4e34fa3", "openhands:sf07ce0af3c5c"], "status": "REASONED"},
    "openhands-socket": {"text": "The vendor's line for the old GUI mounts /var/run/docker.sock. The Agent Canvas lines read mount no socket; --privileged lets the agent use Docker and substantially weakens the isolation. A container for each conversation needs an account that may run docker. Guide advice: count socket access as root on the host, and leave --privileged out.", "components": ["openhands"], "sources": ["openhands:s0ceb47353632", "openhands:s86f5460a0a35", "openhands:sa6c6207099a3", "openhands:s1756d23e1d0b"], "status": "REASONED"},
    "docker-engine": {"text": "Docker Engine 29.10.2 was the latest release when checked in December 2026. docker.md records the two fixed flaws and their sources: in older engines a port on 127.0.0.1 could be reached from outside the host. Guide advice: update the Engine before the first docker run here; with an app already in a container, read docker.md's part on an ordinary update first.", "components": ["engine"], "sources": ["engine:sa307a330f044"], "status": "REASONED"},
    "verify-listeners": {"text": "Guide advice: inventory loopback UI listeners: 3001, 3210, the Chainlit port, 8000 for Agent Canvas or 3000 for the old GUI. Only 3210 is probed from outside: refusal must name the real remote path, DNS or local failures are inconclusive, and a timeout after the connection is a finding. A refusal counts only while the LobeChat check block passes, before and after; otherwise the block ends with 3.", "components": ["docker", "openhands", "curl"], "sources": ["docker:s52c162a9786f", "openhands:s0ceb47353632", "curl:s2b2686afaf41", "openhands:sf175ccb79f5f"], "status": "REASONED", "verify": [1]},
    "verify-login": {"text": "Verify proxy HTTPS and login requirement; generic API refusal is a deployment-specific check requiring an actual protected route. For LobeChat a 401 there does not prove a login: without signing in, the page and another path must both lead to the proxy's login.", "components": ["anything", "chainlit", "openhands", "lobe-docs", "curl"], "sources": ["anything:s6b5aa8c91ad3", "lobe-docs:s84e88654e760", "chainlit:sa8ffef5a2afe", "openhands:s1756d23e1d0b", "curl:s2b2686afaf41"], "status": "REASONED", "verify": [1]},
    "verify-registration": {"text": "A new Google identity absent from AUTH_ALLOWED_EMAILS should fail registration; this does not revoke an existing user's session.", "components": ["lobe", "lobe-docs"], "sources": ["lobe-docs:s84e88654e760", "lobe:s1cd212df786b"], "status": "REASONED", "verify": [1]},
    "verify-isolation": {"text": "User A's retrieval must succeed before user B is checked for denial; independently test documents, history, memory and caches, not login alone.", "components": ["anything"], "sources": ["anything:s6b5aa8c91ad3"], "status": "REASONED"}
  }
}
````
<!-- version-basis:end -->
