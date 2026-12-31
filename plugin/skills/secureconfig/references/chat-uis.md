# Self-hosted chat and agent UIs: AnythingLLM, LobeChat, Chainlit, OpenHands

AnythingLLM, LobeChat, Chainlit and OpenHands are self-hosted web apps for AI chat and agents. This guide helps your AI assistant configure them securely, including loopback-only ports, a login in front of LobeChat, a Chainlit auth callback, and OpenHands reached only through an authenticated tunnel.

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

Written against AnythingLLM documentation (no recorded version), LobeHub v2.2.16, LobeHub lobe-chat source v1.143.3, Docker CLI v27.5.1, and curl minimum write-out version 7.75.0; 5 further sources carry no recorded version. Metadata reviewed 2026-09-26; documentation checked September 2026. The guide records 26 claims: 3 demonstrated by a check that ran; 23 reasoned from cited sources and any earlier-form run (not a live demonstration of the shipped form).

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach Maintainer Prime as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

These tools hold provider API keys and full conversation history, and several are wide open the moment they start. Bind every one to loopback, front it with TLS and a login ([caddy.md](caddy.md)/[nginx.md](nginx.md), [free-certificates.md](free-certificates.md)), and turn on the tool's own authentication as a second layer, never as a substitute for the network boundary. See also [open-webui.md](open-webui.md) for the Open WebUI case, [secrets.md](secrets.md) for the provider keys these apps store, and [fronting-auth.md](fronting-auth.md)/[mfa.md](mfa.md) for the identity layer in front.

## AnythingLLM

Security features apply to the Docker deployment. Single-user mode offers an optional "Password Protect Instance" toggle: once set, anyone with that one password can use the instance, change any setting, and read every chat, so treat it as a screen door, not a real access-control boundary. Multi-user mode is the documented preferred setup: it adds Admin (full access including logs and analytics), Manager (all workspaces, no LLM/embedder/vector-database settings), and Default (only explicitly assigned workspaces) roles, each requiring its own login. Multi-user mode cannot be reverted to single-user once enabled, so decide before turning it on.

```bash
docker run -d -p 127.0.0.1:3001:3001 mintplexlabs/anythingllm
```

Keep it on loopback regardless of which mode you choose, and put the proxy's own TLS and login in front.

## LobeChat

**Urgent correction, 2026-12-30: if you started LobeChat with the block that this guide used to give, it runs without a login. Take these four steps now, in this order.**

1. **Revoke each provider key that you gave the container,** at the provider. Do not make a new one yet.
2. **Close the app.** Keep your own way in to the host open. Find the container with `docker ps -a`; there may be more than one. Pause every LobeChat container first; then do the rest for each, in this order, whether you, Compose, a service, a timer, a cron job or an update tool started it:
   - **Pause it:** note its ID in `docker ps -a`, then run `docker pause REPLACE_WITH_CONTAINER`. The app then answers nobody, and nothing is deleted. If the container is not running, Docker says so, here and at `docker kill`: go on with the next point.
   - **Right after the pause, turn off what can make it anew.** Put `#` before its line in `crontab -e`, `sudo crontab -e`, `/etc/crontab` or `/etc/cron.d`, or stop the update tool (not run with an update tool). For a `systemd` timer, look with `systemctl list-timers`, and as the account that runs the app with `systemctl --user list-timers`; then run `sudo systemctl stop REPLACE_WITH_TIMER`, or `systemctl --user stop REPLACE_WITH_TIMER` as its account. Do not stop the service yet. Then look at the ID in `docker ps -a` again: if it changed, pause the new container and go on with that one.
   - **Save its settings.** `KEY_VAULTS_SECRET` may be only there. Make a new, empty folder for this container that only you can open, not in a repository or a synced folder, and run there: `(umask 077; set -C; docker container inspect REPLACE_WITH_CONTAINER > lobechat-settings.json) && grep -c KEY_VAULTS_SECRET lobechat-settings.json`. Go on when it prints 1 or more, or when you never set that key. If it fails, check the name and use another new folder. The file holds all the container's keys: delete it once you need nothing more from it.
   - **Copy out the data you need** with `docker cp`, and look at the copy. `docker container inspect --format '{{range .Mounts}}{{println .Type .Destination}}{{end}}' REPLACE_WITH_CONTAINER` lists the folders that lie outside the container's own files; copy each one whole. A container started with `--rm` is deleted at `docker kill`, with its own files and its volumes without a name. A database in a container of its own stays as it is: do not end that one. Go on only when the settings and every copy are there. Do not restart Docker or the host before that.
   - **Take away its restart policy:** `docker update --restart=no REPLACE_WITH_CONTAINER`.
   - **End it, and turn off at once what started it.** Run `docker kill REPLACE_WITH_CONTAINER`, with no other option. If a system service of `systemd` starts it, open a root shell first (for example with `sudo -i`), so that no password prompt stands between the two commands, and run both on one line there instead: `docker kill REPLACE_WITH_CONTAINER; systemctl disable --now REPLACE_WITH_SERVICE`. A user service has its own line: sign in as its account, never in a root shell, which does not reach it, and run `docker kill REPLACE_WITH_CONTAINER; systemctl --user disable --now REPLACE_WITH_SERVICE`. If you stopped a timer, add its name after the service's, on the line that you use. If it answers `No such container`, correct the name and run `docker kill` at once, in a second shell if this one is busy. In our run 20 seconds between the two were enough for the app to come back, answer with the old settings and stay. Do not use `docker stop`, and do not turn the service off first: in our runs both let the paused app answer again.
   - **See that it stays away.** Change the file of Compose or of the tool, or its next start brings the app back; do not run `docker compose down`, which removes the container. Look with `docker ps`, and again after two minutes. If a LobeChat is there again, pause it at once, find what started it, and go on again from "Right after the pause". At last ask for the address from another machine: LobeChat must not answer. A login or error page of your own proxy is fine.
3. **Look at the provider's usage and bills** for calls that are not yours.
4. **Start again only with a new container, never with the old one,** which keeps the old key and has no login. First put a proxy with a login of its own in front, with no shared or default password ([fronting-auth.md](fronting-auth.md)). The login must cover every path, not only the page. Let in only people whom you would trust with the provider key. Then put the new key in a file that only you can read, and give it to the new container alone. Old files and copies still hold the old key. The new container needs none of the old provider keys. Whether the container's other secrets could be taken was not tested. To be safe, make a new `KEY_VAULTS_SECRET`, replace the credentials stored under the old one at their providers, and enter them again. What the old one encrypted needs the old one to be read (not run). Replace the other secrets too. If you keep the old `KEY_VAULTS_SECRET` instead, the new container should read what is stored (not run). Keep port 3210 on `127.0.0.1` only; other accounts on the host can still reach it there. Before you start the container, ask from another machine, without signing in, for the page and for another path: your proxy must ask for its login both times. Ask again after the start.

**Why:** the block started the `lobehub/lobe-chat` image, `1.143.3` when checked on 2026-12-30, and set `AUTH_SSO_PROVIDERS` and `AUTH_ALLOWED_EMAILS`. This image does not read these settings. A text search of its source and of its files found neither name. In the run below it asked for no login. With a provider key in the container, a request without a login could use the key, and may have obtained it. Setting the NextAuth variables when the container starts, `NEXT_PUBLIC_ENABLE_NEXT_AUTH` among them, did not change that.

**If you gave the container no provider key:** the block itself passed none. No run was made without a provider key. The app is still open to anyone who reaches it, so steps 2 and 4 hold for you too.

**`ACCESS_CODE` is not enough.** In one of the two runs with it, a request without a login and without the code could still use the server's key. It is not a login for each person, and it does not replace your proxy's own login.

**What was run.** On 30 December 2026, on a throwaway Ubuntu 24.04 runner with Docker Engine 28.0.4, the start block of release 1.1.9 started `lobehub/lobe-chat` with made-up values. The untagged image and tag `1.143.3` had the same digest, `sha256:b2d2454525523d9f0a19c79661f83ec45f13363dbadd5c1180887e77af35d872`. Added to the block were a made-up provider key, the address of a stand-in for the provider, a container name and a Docker network. The block ran five times: untagged, at `1.143.3`, and at `1.143.3` with `ACCESS_CODE`, with NextAuth settings, and with both. Each time the same set of requests went to the container, and none of them came from a signed-in user. Further runs that day (GitHub `ubuntu-24.04`, Docker Engine 28.0.4) showed that `docker stop` on a paused `--rm` container, and turning a systemd unit off while it was paused, let the app answer again. The commands of step 2 in its form of that day then ran, in that order, in 12 cases: a plain container, `--restart always`, `--rm` with and without a volume without a name, Compose with `restart: always`, three kinds of systemd unit, each turned off at once and 20 seconds after the kill, and a container already stopped. In the three cases with 20 seconds the app came back and answered until a further `docker kill`. In the other nine no request was answered from the pause on, also a minute later and after a restart of Docker. `docker kill` gives no clean shutdown, and no database in the container was tried. Not run: another release of the image, a browser, a sign-in, a proxy in front, a real provider, an update tool, a timer, a cron job or a user service with LobeChat, another service manager than systemd, a request from another machine, a named volume or a folder of the host, several LobeChat containers at once, a wrong name on the one line, and whether other secrets in the container could be taken. If your image is another release, take the four steps too.

This guide gives no start line for LobeChat now. The paragraphs below are for you if you run it some other way.

`KEY_VAULTS_SECRET` is the key that encrypts stored provider credentials (AES-GCM); generate it with `openssl rand -base64 32`, and once set, never change it, or previously encrypted data becomes unreadable. LobeHub's own basic-variables page describes it loosely as "a password to access the LobeHub service", but its own warning on the same entry says the key is used to encrypt sensitive data: treat it as the encryption key, not the deployment's login gate. Keep it off the command line ([secrets.md](secrets.md)). If you followed this guide before, your key is in `~/.config/lobechat/secrets.env` or, from its first form, in the container alone. Keep that file or container, and keep it private.

LobeHub's documentation for a later release, v2.2.16, describes a login for each user, its Better Auth service. `AUTH_SECRET` (required, generated the same way) signs sessions, and `AUTH_SSO_PROVIDERS` lists enabled SSO providers (for example `google,github,microsoft`) alongside the matching provider credentials each one needs (for example `AUTH_GOOGLE_ID`/`AUTH_GOOGLE_SECRET`). `AUTH_DISABLE_EMAIL_PASSWORD=1` forces SSO-only login, hiding the password form entirely. `AUTH_ALLOWED_EMAILS` restricts registration to specific addresses or domains, but it defaults to empty, which allows every email through, so set it explicitly rather than relying on federation alone to gate access. This guide has not run that login, so keep your proxy's own login in front of it.

MFA: enforce it at your proxy's own login and, in a release that has the SSO login above, at the SSO provider too; LobeChat's own login has no second factor of its own.

## Chainlit

Chainlit applications are public by default: no login, no gate, anyone who reaches the port gets the chat. Set `CHAINLIT_AUTH_SECRET` (generate one with `chainlit create-secret`; changing it logs out every user) and implement at least one auth callback: password authentication, OAuth, or header-based authentication. A callback that returns `None` refuses the login. There is no built-in MFA; put it behind an identity provider that enforces a second factor, or an [Authelia](https://www.authelia.com/)-fronted proxy.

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

OpenHands is built for a single user on their own workstation: the project's own FAQ states there is no built-in authentication, isolation, or scalability for shared use, and the open-source build authorizes API access with one shared key rather than per-user identity. It also executes agent-generated code against your workspace, with the isolation depending entirely on your deployment choice (a local process backend runs with your user's permissions; container backends can be weakened by broad mounts, privileged mode, or Docker-socket access). Do not expose it to anyone you would not hand a shell to. The project documents a Hardened Docker Installation guide for deployments that must sit on a shared network; multi-tenant use is an enterprise offering, not something the open-source build supports.

The documented quickstart itself runs `docker run ... -p 3000:3000 ... openhands/openhands`, which maps every interface, not loopback; change that to `-p 127.0.0.1:3000:3000` before anything else. Reach it only through an authenticated tunnel; there is no login screen to add in front of it, so identity has to come entirely from the proxy or tunnel layer.

## Verify

REASONED: the cited UI binding references support this host-side inventory, which is prose rather than part of the block below, because it runs on the UI's host and the block runs from another host. On the UI's host, run `ss -tlnp` and read every listener: 3001/3210/3000, each UI on 127.0.0.1 only. The authoring host lacks an isolated network namespace for authorized live listeners, so no listing is recorded.

DEMONSTRATED: the run of 30 December 2026 that the LobeChat section describes. For LobeChat a 401 here does not prove a login.

REASONED: following block; isolation comparison, listener and external-reachability checks, API authentication, proxy TLS/login and multi-user isolation follow the cited UI binding/authentication references, AnythingLLM workspace roles and linked pgvector guidance. No live UI/RAG deployment, external test path or paired identities are available, and the authoring host lacks an isolated network namespace for authorized live listeners. The anonymous API probe's flags were run locally with curl 8.18.0 against loopback stub listeners, not a UI, and a closed loopback port: the old `-s` form printed only the response body for a 401 and for a 200, and nothing for the closed port (exit 7), while the `-sS -o /dev/null -w '%{http_code}\n'` form printed `401`, `200`, and `000` with curl's connection error. That `000` is the value those runs observed, not a cited one: the installed curl 8.18.0 manual describes `http_code` only as "The numerical response code that was found in the last retrieved HTTP(S) or FTP(s) transfer." The proxy probe uses `-sSI` rather than `-sI` because the manual says `-s` shows no error messages and `-S` with it shows an error message if curl fails, so a TLS, DNS or connection failure prints curl's error instead of nothing. Run locally with curl 8.18.0 against a closed loopback port, the `-sI` form exited 7 and printed nothing, and the `-sSI` form exited 7 and printed curl's connection error. Those curl 8.18.0 runs covered the earlier form of the two probes, before the probes took the chat host on a guarded `set --` line and gained `-g`; that guarded form, which refuses example.com, example.net, example.org and their subdomains, was not run. The current form leaves the listener inventory to the section's first paragraph and gives the whole block one exit status: 1 if port 3210 answers with an HTTP code, 3 if a request fails or port 3210 gives neither an HTTP code nor a refusal or timeout, 2 if a guard refuses and nothing was found or failed, and otherwise 0. A refusal or timeout on port 3210, an API answer other than 401, and the proxy's headers are left for you to judge, and the block's last line names them. Those 2026-10-31 checks, with bash -n and with curl stubs and no network, covered the earlier form of the block, in which the second part lowercased the host with `tr` before refusing a reserved name; they covered each status, an earlier finding or failure followed by passing later checks, and an inherited `readonly`, `declare -i` or `set -e`. The stub runs covered the refusals of a missing marker, too few or too many values, and an empty or placeholder value in each part, and in the second part of a host name with a scheme, port, trailing dot, `@`, `?`, `%`, `#` or space and of an example.com, example.net or example.org host including `App.Example.COM`; each refused part made no curl call. ShellCheck 0.11.0 passed on that form in the repository's gate suite. The current form refuses a reserved name under bash's `nocasematch` option instead of through `tr`, and its second part refuses with 2, saying the block needs bash, when `shopt` fails, as it does in dash. That form, before its non-ASCII refusal, is covered by curl-stub runs on 2026-11-01 with no network; the current form, which also has each part refuse a value holding a non-ASCII character with 2 before that part's probe, is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes, and no stub run of it is recorded here. In those runs, in bash, that part refused `example.com`, `EXAMPLE.NET`, `App.Example.COM`, `api.EXAMPLE.org` and seven other reserved spellings with 2 and no curl call, also with `tr` absent from PATH or failing and under an inherited `nocasematch`, `readonly`, `declare -i` or `set -e`, and a host name outside the reserved names reached its probe. Under dash, in those runs, that part refused every host name with 2 and the bash message before its probe, and the whole block exited 3, because dash reads the first part's `$'\n'` differently and that part reported an inconclusive result. For a multi-user chat or RAG deployment (AnythingLLM workspaces, or a shared assistant over shared documents), verify isolation at the data layer, not only at login. First, as user A, ask a question whose answer lives only in user A's documents or past conversations and confirm A's own document supplies the answer, the positive control that retrieval works at all; then ask the same question as user B and confirm B gets nothing of A's. A retrieval step that searches every user's embeddings without enforcing per-document access hands one user's content into another's session even though each logged in separately; scope retrieval to the requesting user's own documents or workspace, and where the store is pgvector the tenant row-level-security check in [vector-databases.md](vector-databases.md) is the store-side half. A retrieval filter alone does not isolate conversation history, memory, or a shared cache; check each of those the same way. This isolation check is REASONED, not demonstrated: the authoring environment has no live multi-user RAG deployment. Its expected isolation rests on the cited AnythingLLM workspace-role documentation and the pgvector row-level-security guidance linked above.

```bash
# Run this block from another host. Read err, not the number: it must name a refusal or timeout reaching YOUR
# address. An HTTP code means the port answered. A resolver failure, a local socket error, or a
# timeout that did not come from the remote address is inconclusive, never a pass.
(                                       # the whole block in one subshell, so one exit status covers every part of it
  set +e                                # errexit off here, so a part that ends nonzero is folded into the status below instead of ending the block
  set -- 0                              # the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 2 (a part refused its input), which outranks 0
  (                                                       # a subshell, so your own script arguments are untouched
    set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_PUBLIC_IP'   # replace inside the quotes, keeping them
    [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
    shift
    [ "$#" -eq 1 ] || { echo "the set -- line needs exactly 1 value; not probing"; exit 2; }
    case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
      a) ;;
      n) echo "the address holds a non-ASCII character: give an ASCII IP address or the host's punycode (xn--) form; not probing"; exit 2 ;;
      *) echo "could not switch to the C locale; not probing"; exit 2 ;;
    esac
    case "$1" in
      *REPLACE_WITH_*|*YOUR_PUBLIC_IP*|"") echo "substitute your own address on the set -- line above; not probing"; exit 2 ;;
    esac
    set -- "$1" "$(if curl -q -g -s -o /dev/null --noproxy '*' --connect-timeout 5 --max-time 20 -w 'http=%{http_code} exit=%{exitcode} err=%{errormsg}\n' "http://$1:3210/"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "$1" "${2##*$'\n'}" "${2%%$'\n'*}"             # curl's exit status, then its http= exit= err= line
    printf '%s\n' "$3"
    case "$2:$3" in
      7:*"http=000 "*|28:*"http=000 "*) echo "unclassified: read err above; a refusal or timeout reaching YOUR address is the pass, and any other cause is inconclusive"; exit 0 ;;
      *"http=000 "*|*:) echo "curl exit $2 with no HTTP code and no refusal or timeout; inconclusive"; exit 3 ;;
      *"http="*) echo "FINDING: port 3210 answered with an HTTP code, so it is reachable from this host"; exit 1 ;;
      *) echo "curl exit $2 printed no http= line; inconclusive"; exit 3 ;;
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
    shopt -s nocasematch || { echo "this block needs bash; run it in bash; not probing"; exit 2; }   # host names ignore letter case, so this case matches them in any case through a bash option, not an outside command that could fail
    case "$1" in
      example.com|example.net|example.org|*.example.com|*.example.net|*.example.org) echo "example.com, example.net, example.org and their subdomains are not your deployment: substitute your own host name on the set -- line above; not probing"; exit 2 ;;
    esac
    shopt -u nocasematch   # every match below compares letter case exactly again
    set -- "$1" 0                         # the 2nd value is this part's status so far: 3 (inconclusive) outranks 0
    set -- "$1" "$2" "$(if curl -q -g -sS -o /dev/null -w '%{http_code}\n' "https://$1/api/some-endpoint"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "$1" "$2" "${3##*$'\n'}" "${3%%$'\n'*}"        # curl's exit status, then the HTTP code
    printf '%s\n' "$4"                    # without a key/token: 401; 000 and curl's error mean no answer, never a pass
    case "$3:$4" in
      0:401) ;;
      0:*) echo "unclassified: HTTP $4 is not the 401 expected without a key or token, so read it against an actual protected route of your deployment" ;;
      *) echo "curl exit $3: the API request got no answer, never a pass; inconclusive"; set -- "$1" 3 ;;
    esac
    if curl -q -g -sSI "https://$1/"; then :; else   # via the proxy: TLS, login required
      echo "curl exit $?: the request through the proxy failed; inconclusive"; set -- "$1" 3
    fi
    exit "$2"
  )
  case "$?:$1" in 0:*) ;; 1:*) set -- 1 ;; 2:0) set -- 2 ;; 2:*|*:1) ;; *) set -- 3 ;; esac   # fold that part's status into the block's, ranked as above
  echo "block exit $1; a refusal or timeout on port 3210, an API answer other than 401, and the proxy's TLS and login headers are not classified, so judge them yourself"
  exit "$1"
)
```

## Common mistakes

- Leaving Chainlit unauthenticated because "it's just for testing"; public by default means public the moment it is reachable.
- Treating AnythingLLM's single instance password as equivalent to per-user accounts; it grants full admin to whoever has it.
- Running OpenHands with a shared, long-lived API key exposed on the same network as untrusted users.
- Rotating LobeChat's `KEY_VAULTS_SECRET` after data has been encrypted with it, which makes that data unreadable.

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- AnythingLLM security and access documentation: https://docs.anythingllm.com/features/security-and-access
- LobeHub environment variables (KEY_VAULTS_SECRET; pinned tag v2.2.16): https://github.com/lobehub/lobehub/blob/v2.2.16/docs/self-hosting/environment-variables/basic.mdx#L22-L32
- LobeHub authentication service environment variables (Better Auth; rolling documentation, checked September 2026): https://lobehub.com/only-ai/markdown/docs/en/self-hosting/environment-variables/auth
- LobeHub lobe-chat source at the release that the image tag names (pinned tag v1.143.3, checked December 2026): https://github.com/lobehub/lobe-chat/tree/v1.143.3
- LobeHub `KEY_VAULTS_SECRET` callout, "This key is used to encrypt sensitive data." (pinned tag v2.2.16): https://github.com/lobehub/lobehub/blob/v2.2.16/docs/self-hosting/environment-variables/basic.mdx#L22-L32
- LobeHub `AUTH_SECRET` generated with `openssl rand -base64 32`, and `AUTH_GOOGLE_SECRET` as the "Client Secret of the Google OAuth application." (pinned tag v2.2.16): https://github.com/lobehub/lobehub/blob/v2.2.16/docs/self-hosting/environment-variables/auth.mdx
- Docker `container run` reference, for `-p` with a host address and for `--rm` (pinned tag v27.5.1): https://github.com/docker/cli/blob/v27.5.1/docs/reference/commandline/container_run.md
- Chainlit authentication overview: https://docs.chainlit.io/authentication/overview
- Chainlit password authentication (`@cl.password_auth_callback` signature and example): https://docs.chainlit.io/authentication/password
- Python `hmac.compare_digest`, for what it does and does not conceal: https://docs.python.org/3/library/hmac.html
- Python `os.environ`, for what indexing a missing key does: https://docs.python.org/3/library/os.html
- OWASP Password Storage Cheat Sheet, for Argon2id over bcrypt in anything new: https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html
- OpenHands FAQs (single-user design, no built-in auth, sandboxing, hardened deployment): https://docs.openhands.dev/overview/faqs
- OpenHands local setup (default docker port mapping): https://docs.openhands.dev/openhands/usage/run-openhands/local-setup
- curl manual (the `exitcode` and `errormsg` write-out variables, both added in curl 7.75.0; `-s`/`--silent`, which shows no progress meter or error messages; `-S`/`--show-error`, which with `--silent` shows an error message if curl fails; `-o /dev/null` to suppress the response body). The curl manual is also cited for `-I`/`--head`, which fetches the headers only with a HEAD request, and the `http_code` write-out variable, the numerical response code found in the last retrieved HTTP(S) transfer. This Sources item's wording was checked against the installed curl 8.18.0 manual, which does not say what `http_code` prints when no response arrives. The curl manual source: https://curl.se/docs/manpage.html


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- anything: AnythingLLM documentation (unknown)
- lobe: LobeHub (v2.2.16)
- lobe-docs: LobeHub documentation (rolling) (unknown)
- lobe-image: LobeHub lobe-chat source (v1.143.3)
- chainlit: Chainlit documentation (unknown)
- openhands: OpenHands documentation (unknown)
- docker: Docker CLI (v27.5.1)
- python: Python documentation (unknown)
- owasp: OWASP password guidance (unknown)
- curl: curl minimum write-out version (7.75.0)

Claims (full source mapping in the JSON block below):

- anything-single (REASONED; anything): Docker single-user password protection is optional and grants every holder settings/admin/chat access, not per-user isolation.
- anything-roles (REASONED; anything): Multi-user mode is preferred: Admin has full access, Manager all workspaces without provider/store settings, Default only assigned workspaces.
- anything-mode (REASONED; anything): Enabling multi-user mode cannot be reverted to single-user; choose deliberately.
- anything-bind (REASONED; anything, docker): Guide advice: publish AnythingLLM only on loopback 3001 and put proxy TLS/login in front.
- lobe-vault (REASONED; lobe): KEY_VAULTS_SECRET encrypts stored provider credentials; generate with openssl rand -base64 32 and preserve it for the data lifetime, not as a login password.
- lobe-session (REASONED; lobe, lobe-docs): At LobeHub v2.2.16, Better Auth requires AUTH_SECRET, generated the same way, to sign sessions.
- lobe-sso (REASONED; lobe, lobe-docs): At LobeHub v2.2.16, AUTH_SSO_PROVIDERS selects providers and matching credentials; AUTH_DISABLE_EMAIL_PASSWORD=1 forces SSO-only login.
- lobe-admission (REASONED; lobe, lobe-docs): At LobeHub v2.2.16, AUTH_ALLOWED_EMAILS defaults empty, permitting all emails. Guide advice: set explicit addresses/domains for registration.
- lobe-mfa (REASONED; lobe-docs): Guide advice: enforce MFA at the proxy's own login and, where a release has the SSO login, at the SSO provider too. LobeChat login has no second factor of its own.
- lobe-image-noauth (DEMONSTRATED; lobe-image): In the recorded run, lobehub/lobe-chat 1.143.3, started with the block this guide used to give and a provider key, asked for no login: a request without a login could use the key, and may have obtained it.
- lobe-image-settings (REASONED; lobe-image): The lobehub/lobe-chat image at 1.143.3 does not read AUTH_SSO_PROVIDERS or AUTH_ALLOWED_EMAILS.
- lobe-access-code (DEMONSTRATED; lobe-image): In one of the two recorded runs with ACCESS_CODE set, a request without a login and without the code could still use the server's own key.
- lobe-access-code-limit (REASONED; lobe-image): Guide advice: ACCESS_CODE is not a login for each person and does not replace a proxy's own login.
- lobe-stop (DEMONSTRATED; docker): In the recorded runs, docker stop on a paused --rm container let the app answer again for some seconds. With step 2 as of 30 December 2026, no request was answered from the pause on, except where a systemd unit was turned off 20 seconds after docker kill. Guide advice: pause, stop what can remake it, save, copy, then end it and its service.
- chainlit-default (REASONED; chainlit): Chainlit applications are public by default; set CHAINLIT_AUTH_SECRET and at least one password/OAuth/header callback.
- chainlit-callback (REASONED; chainlit): Password callback returns a user on success and None on refusal; shared credential creates one identity without individual revocation.
- chainlit-environment (REASONED; python, chainlit): Example reads credentials once at import, fails on missing or empty values, and requires restart to adopt replacements.
- chainlit-comparison (REASONED; python): Both compare_digest calls run before combining results; content-based short-circuiting is avoided, but types/lengths and whole callback timing are not concealed.
- chainlit-rotation (REASONED; chainlit): Password replacement stops new logins, not existing signed sessions; rotate CHAINLIT_AUTH_SECRET too to invalidate them.
- chainlit-accounts (REASONED; chainlit, owasp): Chainlit persists users but supplies no password-account management; per-user store/verification are the application's responsibility, with Argon2id for new hashes.
- chainlit-mfa (REASONED; chainlit): Chainlit has no built-in MFA. Guide advice: use an enforcing identity provider or authenticating proxy.
- openhands-boundary (REASONED; openhands): OpenHands is single-user; shared-key API access is not per-user identity, and execution isolation depends on backend/mount/socket choices.
- openhands-bind (REASONED; openhands): Quickstart publishes 3000 on every interface. Guide advice: use 127.0.0.1:3000:3000 and an authenticated tunnel.
- verify-listeners (REASONED; docker, openhands, curl): Guide advice: inventory loopback UI listeners 3001/3210/3000; external refusal must name the real remote path, with DNS/local failures inconclusive.
- verify-login (REASONED; anything, chainlit, openhands, lobe-docs, curl): Verify proxy HTTPS and login requirement; generic API refusal is a deployment-specific check requiring an actual protected route.
- verify-isolation (REASONED; anything): User A's retrieval must succeed before user B is checked for denial; independently test documents, history, memory and caches, not login alone.

````json
{
  "schema": 1,
  "checked": "2026-09-26",
  "documentation_checked": "2026-09",
  "body_sha256": "7a0596286849754d0efaffdea609544a5b1948cdfb23716cefc74fb9feaee1b7",
  "components": {
    "anything": {
      "name": "AnythingLLM documentation",
      "basis": "unknown",
      "sources": {
        "s6b5aa8c91ad3": "https://docs.anythingllm.com/features/security-and-access"
      }
    },
    "lobe": {
      "name": "LobeHub",
      "basis": "v2.2.16",
      "sources": {
        "s977fd003b436": "https://github.com/lobehub/lobehub/blob/v2.2.16/docs/self-hosting/environment-variables/basic.mdx#L22-L32",
        "sdb87ee6e14a5": "https://github.com/lobehub/lobehub/blob/v2.2.16/docs/self-hosting/environment-variables/auth.mdx"
      }
    },
    "lobe-docs": {
      "name": "LobeHub documentation (rolling)",
      "basis": "unknown",
      "sources": {
        "s84e88654e760": "https://lobehub.com/only-ai/markdown/docs/en/self-hosting/environment-variables/auth"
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
        "s0ceb47353632": "https://docs.openhands.dev/openhands/usage/run-openhands/local-setup"
      }
    },
    "docker": {
      "name": "Docker CLI",
      "basis": "v27.5.1",
      "sources": {
        "s52c162a9786f": "https://github.com/docker/cli/blob/v27.5.1/docs/reference/commandline/container_run.md"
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
    }
  },
  "claims": {
    "anything-single": {"text": "Docker single-user password protection is optional and grants every holder settings/admin/chat access, not per-user isolation.", "components": ["anything"], "sources": ["anything:s6b5aa8c91ad3"], "status": "REASONED"},
    "anything-roles": {"text": "Multi-user mode is preferred: Admin has full access, Manager all workspaces without provider/store settings, Default only assigned workspaces.", "components": ["anything"], "sources": ["anything:s6b5aa8c91ad3"], "status": "REASONED"},
    "anything-mode": {"text": "Enabling multi-user mode cannot be reverted to single-user; choose deliberately.", "components": ["anything"], "sources": ["anything:s6b5aa8c91ad3"], "status": "REASONED"},
    "anything-bind": {"text": "Guide advice: publish AnythingLLM only on loopback 3001 and put proxy TLS/login in front.", "components": ["anything", "docker"], "sources": ["anything:s6b5aa8c91ad3", "docker:s52c162a9786f"], "status": "REASONED"},
    "lobe-vault": {"text": "KEY_VAULTS_SECRET encrypts stored provider credentials; generate with openssl rand -base64 32 and preserve it for the data lifetime, not as a login password.", "components": ["lobe"], "sources": ["lobe:s977fd003b436"], "status": "REASONED"},
    "lobe-session": {"text": "At LobeHub v2.2.16, Better Auth requires AUTH_SECRET, generated the same way, to sign sessions.", "components": ["lobe", "lobe-docs"], "sources": ["lobe-docs:s84e88654e760", "lobe:sdb87ee6e14a5"], "status": "REASONED"},
    "lobe-sso": {"text": "At LobeHub v2.2.16, AUTH_SSO_PROVIDERS selects providers and matching credentials; AUTH_DISABLE_EMAIL_PASSWORD=1 forces SSO-only login.", "components": ["lobe", "lobe-docs"], "sources": ["lobe-docs:s84e88654e760", "lobe:sdb87ee6e14a5"], "status": "REASONED"},
    "lobe-admission": {"text": "At LobeHub v2.2.16, AUTH_ALLOWED_EMAILS defaults empty, permitting all emails. Guide advice: set explicit addresses/domains for registration.", "components": ["lobe", "lobe-docs"], "sources": ["lobe-docs:s84e88654e760", "lobe:sdb87ee6e14a5"], "status": "REASONED"},
    "lobe-mfa": {"text": "Guide advice: enforce MFA at the proxy's own login and, where a release has the SSO login, at the SSO provider too. LobeChat login has no second factor of its own.", "components": ["lobe-docs"], "sources": ["lobe-docs:s84e88654e760"], "status": "REASONED"},
    "lobe-image-noauth": {"text": "In the recorded run, lobehub/lobe-chat 1.143.3, started with the block this guide used to give and a provider key, asked for no login: a request without a login could use the key, and may have obtained it.", "components": ["lobe-image"], "sources": ["lobe-image:s8995d33d1d02"], "status": "DEMONSTRATED", "evidence": "On 30 December 2026, on a throwaway Ubuntu 24.04 runner with Docker Engine 28.0.4, the start block of release 1.1.9 started `lobehub/lobe-chat` with made-up values. The untagged image and tag `1.143.3` had the same digest, `sha256:b2d2454525523d9f0a19c79661f83ec45f13363dbadd5c1180887e77af35d872`. Added to the block were a made-up provider key, the address of a stand-in for the provider, a container name and a Docker network. The block ran five times: untagged, at `1.143.3`, and at `1.143.3` with `ACCESS_CODE`, with NextAuth settings, and with both. Each time the same set of requests went to the container, and none of them came from a signed-in user. Further runs that day (GitHub `ubuntu-24.04`, Docker Engine 28.0.4) showed that `docker stop` on a paused `--rm` container, and turning a systemd unit off while it was paused, let the app answer again. The commands of step 2 in its form of that day then ran, in that order, in 12 cases: a plain container, `--restart always`, `--rm` with and without a volume without a name, Compose with `restart: always`, three kinds of systemd unit, each turned off at once and 20 seconds after the kill, and a container already stopped. In the three cases with 20 seconds the app came back and answered until a further `docker kill`. In the other nine no request was answered from the pause on, also a minute later and after a restart of Docker. `docker kill` gives no clean shutdown, and no database in the container was tried."},
    "lobe-image-settings": {"text": "The lobehub/lobe-chat image at 1.143.3 does not read AUTH_SSO_PROVIDERS or AUTH_ALLOWED_EMAILS.", "components": ["lobe-image"], "sources": ["lobe-image:s8995d33d1d02"], "status": "REASONED"},
    "lobe-access-code": {"text": "In one of the two recorded runs with ACCESS_CODE set, a request without a login and without the code could still use the server's own key.", "components": ["lobe-image"], "sources": ["lobe-image:s8995d33d1d02"], "status": "DEMONSTRATED", "evidence": "On 30 December 2026, on a throwaway Ubuntu 24.04 runner with Docker Engine 28.0.4, the start block of release 1.1.9 started `lobehub/lobe-chat` with made-up values. The untagged image and tag `1.143.3` had the same digest, `sha256:b2d2454525523d9f0a19c79661f83ec45f13363dbadd5c1180887e77af35d872`. Added to the block were a made-up provider key, the address of a stand-in for the provider, a container name and a Docker network. The block ran five times: untagged, at `1.143.3`, and at `1.143.3` with `ACCESS_CODE`, with NextAuth settings, and with both. Each time the same set of requests went to the container, and none of them came from a signed-in user. Further runs that day (GitHub `ubuntu-24.04`, Docker Engine 28.0.4) showed that `docker stop` on a paused `--rm` container, and turning a systemd unit off while it was paused, let the app answer again. The commands of step 2 in its form of that day then ran, in that order, in 12 cases: a plain container, `--restart always`, `--rm` with and without a volume without a name, Compose with `restart: always`, three kinds of systemd unit, each turned off at once and 20 seconds after the kill, and a container already stopped. In the three cases with 20 seconds the app came back and answered until a further `docker kill`. In the other nine no request was answered from the pause on, also a minute later and after a restart of Docker. `docker kill` gives no clean shutdown, and no database in the container was tried."},
    "lobe-access-code-limit": {"text": "Guide advice: ACCESS_CODE is not a login for each person and does not replace a proxy's own login.", "components": ["lobe-image"], "sources": ["lobe-image:s8995d33d1d02"], "status": "REASONED"},
    "lobe-stop": {"text": "In the recorded runs, docker stop on a paused --rm container let the app answer again for some seconds. With step 2 as of 30 December 2026, no request was answered from the pause on, except where a systemd unit was turned off 20 seconds after docker kill. Guide advice: pause, stop what can remake it, save, copy, then end it and its service.", "components": ["docker"], "sources": ["docker:s52c162a9786f"], "status": "DEMONSTRATED", "evidence": "Further runs that day (GitHub `ubuntu-24.04`, Docker Engine 28.0.4) showed that `docker stop` on a paused `--rm` container, and turning a systemd unit off while it was paused, let the app answer again. The commands of step 2 in its form of that day then ran, in that order, in 12 cases: a plain container, `--restart always`, `--rm` with and without a volume without a name, Compose with `restart: always`, three kinds of systemd unit, each turned off at once and 20 seconds after the kill, and a container already stopped. In the three cases with 20 seconds the app came back and answered until a further `docker kill`. In the other nine no request was answered from the pause on, also a minute later and after a restart of Docker. `docker kill` gives no clean shutdown, and no database in the container was tried."},
    "chainlit-default": {"text": "Chainlit applications are public by default; set CHAINLIT_AUTH_SECRET and at least one password/OAuth/header callback.", "components": ["chainlit"], "sources": ["chainlit:sa8ffef5a2afe"], "status": "REASONED"},
    "chainlit-callback": {"text": "Password callback returns a user on success and None on refusal; shared credential creates one identity without individual revocation.", "components": ["chainlit"], "sources": ["chainlit:sfc1842532120"], "status": "REASONED"},
    "chainlit-environment": {"text": "Example reads credentials once at import, fails on missing or empty values, and requires restart to adopt replacements.", "components": ["python", "chainlit"], "sources": ["python:se86233c0ce69", "chainlit:sfc1842532120"], "status": "REASONED"},
    "chainlit-comparison": {"text": "Both compare_digest calls run before combining results; content-based short-circuiting is avoided, but types/lengths and whole callback timing are not concealed.", "components": ["python"], "sources": ["python:s7a54556e5dac"], "status": "REASONED"},
    "chainlit-rotation": {"text": "Password replacement stops new logins, not existing signed sessions; rotate CHAINLIT_AUTH_SECRET too to invalidate them.", "components": ["chainlit"], "sources": ["chainlit:sa8ffef5a2afe"], "status": "REASONED"},
    "chainlit-accounts": {"text": "Chainlit persists users but supplies no password-account management; per-user store/verification are the application's responsibility, with Argon2id for new hashes.", "components": ["chainlit", "owasp"], "sources": ["chainlit:sfc1842532120", "owasp:s49e8d76431d9"], "status": "REASONED"},
    "chainlit-mfa": {"text": "Chainlit has no built-in MFA. Guide advice: use an enforcing identity provider or authenticating proxy.", "components": ["chainlit"], "sources": ["chainlit:sa8ffef5a2afe"], "status": "REASONED"},
    "openhands-boundary": {"text": "OpenHands is single-user; shared-key API access is not per-user identity, and execution isolation depends on backend/mount/socket choices.", "components": ["openhands"], "sources": ["openhands:s1756d23e1d0b"], "status": "REASONED"},
    "openhands-bind": {"text": "Quickstart publishes 3000 on every interface. Guide advice: use 127.0.0.1:3000:3000 and an authenticated tunnel.", "components": ["openhands"], "sources": ["openhands:s0ceb47353632"], "status": "REASONED"},
    "verify-listeners": {"text": "Guide advice: inventory loopback UI listeners 3001/3210/3000; external refusal must name the real remote path, with DNS/local failures inconclusive.", "components": ["docker", "openhands", "curl"], "sources": ["docker:s52c162a9786f", "openhands:s0ceb47353632", "curl:s2b2686afaf41"], "status": "REASONED", "verify": [1]},
    "verify-login": {"text": "Verify proxy HTTPS and login requirement; generic API refusal is a deployment-specific check requiring an actual protected route.", "components": ["anything", "chainlit", "openhands", "lobe-docs", "curl"], "sources": ["anything:s6b5aa8c91ad3", "lobe-docs:s84e88654e760", "chainlit:sa8ffef5a2afe", "openhands:s1756d23e1d0b", "curl:s2b2686afaf41"], "status": "REASONED", "verify": [1]},
    "verify-isolation": {"text": "User A's retrieval must succeed before user B is checked for denial; independently test documents, history, memory and caches, not login alone.", "components": ["anything"], "sources": ["anything:s6b5aa8c91ad3"], "status": "REASONED"}
  }
}
````
<!-- version-basis:end -->
