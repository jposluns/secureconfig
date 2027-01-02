# Tailscale: serve and funnel

Tailscale is a VPN service that joins your devices into a private WireGuard network called a tailnet. This guide helps your AI assistant use it securely, including `tailscale serve` for tailnet-only access under a narrowed policy, the app still authorizing users, and `tailscale funnel` only with the app's own login.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/tailscale.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against Tailscale client v1.106.3 and v1.106.8 and curl option documentation 7.75.0; 1 further source is pinned to a commit and 2 carry no recorded version. Metadata reviewed 2026-12-03; documentation checked September 2026. The guide records 26 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

The dates above are the guide's own; passages marked October or December 2026 were checked then.

Tailscale gives the same no-open-inbound-ports posture as [cloudflare.md](cloudflare.md), built on WireGuard with device identity as the access control. Two commands matter, and they differ in exactly one thing: who can reach the service.

For a WireGuard deployment you run yourself, without Tailscale, see [wireguard.md](wireguard.md).

## 1. tailscale serve: tailnet-only (authenticated by membership)

```bash
tailscale serve --bg localhost:3000
```

- Traffic **through this proxy** is reachable only by devices in your tailnet, so that path is authenticated by device identity and your tailnet ACLs. Tailscale's Serve page advises that a backend using the identity headers Serve forwards listen only on localhost, because any user who can call it directly rather than with the Serve URL could supply their own header values, and says listening only on localhost limits tampering to other services on the Serve device, not anyone on your LAN or tailnet. The guide infers, as its own reasoning rather than a statement on that page, that an application still listening on `0.0.0.0:3000` keeps answering its LAN or VPC address directly, past the tailnet.
- That reach is only as tight as your tailnet policy. A new tailnet's default policy lets every device in the tailnet (`action` accept, `src` `*`, `dst` `*:*`), plus anyone you have shared the node with, connect to this service. Restrict it by removing the default allow-all rule and granting only the intended users, groups, or tags to this host and the port `serve` listens on (a grant is preferred; ACLs remain supported). Tailscale's policy-file reference says access rules deny access by default, so the only possible ACL action is accept and each grant has an implied accept; the guide infers that a narrower rule added alongside allow-all leaves allow-all in force.
- Tailnet reach is network access, not application authorization: an admin panel behind `serve` must still authenticate and authorize its own users, through its own login or by deliberately consuming the identity headers `serve` forwards. Trusting those headers is safe only where you trust every process on the Serve host: binding the app to loopback (next bullet) stops other machines, but any local process can still reach `127.0.0.1:3000` and forge them (Tailscale notes that binding to localhost limits tampering to other services on the Serve device, it does not eliminate it). Serve does not populate the identity headers for traffic from tagged devices, so authorize those requests another way, for example with the app capabilities header (Tailscale v1.92 or later), which carries only those of the capabilities you name with `--accept-app-caps` that the tagged node has been granted and is subject to the same loopback caveat, or reject them.
- Bind the fronted application to `127.0.0.1:3000` so no other machine can reach it directly; local processes on the host still can, per the identity-header caveat above.
- HTTPS uses an automatically provisioned TLS certificate for the machine's tailnet name.
- `--bg` keeps it running in the background; without it, the share stops with the session.

This is the right default for admin panels, dashboards, Jupyter, and internal tools: no certificate work, no public exposure at all.

## 2. tailscale funnel: public internet (bring your own auth)

```bash
tailscale funnel 3000
```

- Publishes the service to the entire internet at your `*.ts.net` hostname, TLS included.
- Funnel itself adds **no per-request authentication**; the relay does not even decrypt your traffic. Anything funneled needs application-level login per [authentication.md](authentication.md) and, for human logins, [mfa.md](mfa.md), exactly as if it sat behind any public proxy.
- Prerequisites per the docs: HTTPS certificates enabled for the tailnet, a `funnel` node attribute in the tailnet policy file, and MagicDNS.

## 3. Choosing between them

Serve for anything private (most things). Funnel or [cloudflare.md](cloudflare.md) for genuinely public services; Cloudflare Access adds managed login in front, which funnel does not, so prefer Access when the public service is for a defined set of people. Command syntax changed in Tailscale v1.52; on older clients consult `tailscale serve --help`.

## 4. Post-quantum key exchange between nodes

Tailscale's v1.106.3 changelog says "WireGuard handshakes between peers on Tailscale v1.106 or later include ML-KEM-768 (Noise IKhfs), protecting against store now, decrypt later post-quantum attacks." The wireguard-go fork that v1.106.3 builds with names that hybrid handshake `Noise_IKhfs+psk2_25519+MLKEM768_ChaChaPoly_BLAKE2s`, next to the classical `Noise_IKpsk2_25519_ChaChaPoly_BLAKE2s`. Hybrid key exchange is recommended here, not required; the guide infers that it protects only traffic keyed by a hybrid handshake, not traffic recorded earlier under a classical one.

- For each peer, Tailscale v1.106.3 selects hybrid mode when the peer reports capability 152 or higher and lacks the control plane's temporary `disable-hybrid-handshakes` attribute. The client selects classical mode for a peer below 152. The fork rejects handshake messages that disagree with its configured mode for that peer.
- In v1.106.3, neither `tailscale up` nor `tailscale set` has a flag for hybrid handshakes. On wireguard-go's verbose `Sending handshake initiation` and `Received handshake response` lines, `(hybrid)` marks a hybrid message and `(hybrid, retry)` marks a hybrid retry. Those two lines have no suffix for classical messages. A `Sending handshake initiation` line records only an attempt. A `Received handshake response` line shows the response mode and is logged before session keys are derived; the fork logs `Failed to derive keypair` only if that derivation fails, so the Verify block below accepts a response line as that peer's result only when no failure line follows it. A classical negotiated result is the exposed state.
- The changelog describes post-quantum protection for the peer-to-peer WireGuard key exchange.
- Tailscale's post-quantum page (last validated 3 December 2026) says what is still classical: the connection to the coordination server, the Ed25519 signatures of Tailnet Lock, and the P-256 key of a `tailscale cert` certificate. What that means for a certificate's own key is in [post-quantum.md, section 8](post-quantum.md#8-signatures-and-certificates-replace-p-256-and-ed25519-first).

**Check each peer from v1.106.4 on.** Use a service on the peer first, so that a session exists. Then run:

```bash
tailscale status --verbose   # reads only; not run here: no tailnet is available. The output names your devices and their addresses
```

- `hybrid-pq` in a peer's line means that its latest session used ML-KEM-768.
- No label is not a pass: at v1.106.8 a classical session has none, and neither has a peer without a session.
- `tailscale status --json` tells these apart. `LastProtocol` (from v1.106.5), or else `Protocol`, is `wg-v1-ts-pqh-v1` for a hybrid session and `wg-v1` for a classical one. It is absent when there was no session.
- If a peer shows `wg-v1`, update the older of the two devices to v1.106 or later. The log check at the end of section 5 is for v1.106.3, which has no label.

Update Tailscale to the latest stable release for your platform; when checked in December 2026 that was v1.106.6 for Linux and Windows and v1.106.7 for macOS and Android. If you use Tailnet Lock, run v1.106.5 or later: before it, a node could route traffic as a connector without enforcing the lock's signing checks. A v1.106.8 tag exists, but this guide has found no changelog entry for it. Check Tailscale's security bulletins for the exact version you deploy. TS-2026-019 is a fixed flaw in the dedicated Kubernetes API server proxy: a process running locally on the proxy pod or host, with no Tailscale or Kubernetes credentials, could make requests to the Kubernetes API server as any tailnet node visible to the proxy, including a node with full cluster administrator access. If you run that proxy, pin `tailscale/k8s-proxy` to v1.106.6, the newest version tag when checked in December 2026, or a later stable `v1.x.y` tag, not an `unstable-` tag; the `latest` and `stable` tags still pointed at v1.104.7, which lacks the fix. Set the image in the ProxyClass field `spec.statefulSet.pod.tailscaleContainer.image`, because the proxy Pods run `tailscale/k8s-proxy:latest` when that field is unset. For post-quantum guidance across tools, see [post-quantum.md](post-quantum.md).

## 5. Verify

```bash
(                                                 # a subshell, so the exits below end only the subshell, not your shell
  command -v ss >/dev/null || { echo "ss is not installed here; not listing sockets"; exit 2; }
  set -- "$(if ss -tlnp 'sport = :3000'; then printf '\n0'; else printf '\n%s' "$?"; fi)"   # ss's own filter, not a grep: the address column
  set -- "${1%$'\n'*}" "${1##*$'\n'}"             # must read 127.0.0.1:3000, never 0.0.0.0:3000 or [::]:3000
  printf '%s' "$1"
  [ "$2" = 0 ] || { echo "ss exit $2: the listener list could not be read; inconclusive"; exit 3; }
  if printf '%s' "$1" | awk 'NR > 1 { n++; if ($4 == "0.0.0.0:3000" || $4 == "[::]:3000" || $4 == "*:3000" || $4 == ":::3000") w++; else if ($4 != "127.0.0.1:3000") o++ } END { exit (w ? 1 : (!n ? 3 : (o ? 4 : 0))) }'; then
    echo "pass: every listener on port 3000 is 127.0.0.1:3000"; exit 0
  else
    case "$?" in
      1) echo "FINDING: a wildcard listener on port 3000 answers on every address, not only loopback"; exit 1 ;;
      3) echo "no TCP listener on port 3000, so no 127.0.0.1:3000 line to confirm; inconclusive"; exit 3 ;;
      4) echo "a listener on port 3000 is neither 127.0.0.1:3000 nor a wildcard; read its address above; inconclusive"; exit 3 ;;
      *) echo "awk could not read the ss output; inconclusive"; exit 3 ;;
    esac
  fi
)
```

REASONED: preceding block; loopback listener inventory and direct LAN/VPC isolation, per the guide's cited ss(8) and Tailscale serve identity headers. No Serve host or separate LAN/VPC probe machine is available. bash -n and ShellCheck 0.11.0 exited 0 without diagnostics; original, missing-assignment, short, empty and embedded-placeholder cases printed refusal messages without reaching curl, while a substituted address reached one curl stub. For the direct-address probe block, the bash -n, ShellCheck and stub runs recorded here used an earlier form, whose guard refusals left the subshell with status 0 and whose probe left curl's own status. Its current form, whose guard refusals leave the subshell with status 2 and whose probe exits 1 on an HTTP reply and 3 otherwise, passes the project's shell-block gate (bash -n and ShellCheck 0.11.0); no stub run of it is recorded here. For the listener block, the bash -n and ShellCheck runs recorded here used an earlier form, a top-level ss command whose status was its own. Its current form, which exits 0 when every port 3000 listener is 127.0.0.1:3000, 1 for a wildcard listener, 2 when `ss` is not installed, and 3 otherwise, is covered by the project's shell-block gate (bash -n and ShellCheck 0.11.0) and by stub runs with `ss` present and passing, present and failing, and missing. No deployed bind or HTTP response was observed: exposed wildcard binding permits direct bypass; fixed binding is loopback and the direct address does not answer, with failed requests alone inconclusive. Direct-backend isolation follows the cited Serve identity-header guidance. The authoring environment cannot provision a Serve host and separate LAN/VPC probe machine; HTTP replies expose bypass and failed requests remain inconclusive as described below. From another machine on the same LAN or VPC (run this from OUTSIDE the host), confirm the app does not answer its direct address:

```bash
(                                       # a subshell, so your own shell keeps its positional parameters and the guard's exit does not close it
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_THE_HOST_LAN_OR_VPC_IP'   # replace inside the quotes, keeping them
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "the set -- line needs exactly 1 value; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the address holds a non-ASCII character: give an ASCII IP address or the host's punycode (xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    *REPLACE_WITH_*|"") echo "substitute the host's LAN or VPC address on the set -- line above; not probing"; exit 2 ;;
  esac
  if curl -q -g -sI -o /dev/null --noproxy '*' --connect-timeout 5 --max-time 10 \
       -w 'http=%{http_code} time_connect=%{time_connect} exit=%{exitcode} err=%{errormsg}\n' "http://$1:3000/"; then
    echo "FINDING: the app answered at $1:3000, so it is reachable past the tailnet"; exit 1
  else
    echo "curl exit $?: no HTTP reply, which is inconclusive on its own; read err above and rely on the ss check for the bind address"; exit 3
  fi
)
# Any HTTP reply (including 4xx/5xx) proves the app is reachable past the tailnet at that address. A failed request does not by itself prove a loopback bind (a firewall, a wrong address, or a stalled response fails the same way), so read `err`/`exitcode` and rely on the `ss` line above for the actual bind address.
```

REASONED: preceding block; direct-backend isolation, per the guide's cited Tailscale serve identity headers and Tailscale serve. No Serve host is available. bash -n and ShellCheck 0.11.0 exited 0 without diagnostics; rejected guards reached no curl stub and a substituted direct address reached one. The bash -n, ShellCheck and stub runs recorded here covered the direct-address probe block in an earlier form, whose guard refusals left the subshell with status 0 and whose probe left curl's own status. Its current form, whose guard refusals leave the subshell with status 2 and whose probe exits 1 on an HTTP reply and 3 otherwise, passes the project's shell-block gate (bash -n and ShellCheck 0.11.0); no stub run of it is recorded here. No live access was observed: exposed direct access bypasses the tailnet; fixed direct access is isolated.

```bash
(                                                   # the whole block in one subshell, so one exit status covers every part of it
  set +e                                            # errexit off here, so a command that fails is recorded in the status below instead of ending the block
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_SERVE_HOST_NAME'   # the host name in your Serve URL, with :port if it is not 443; replace inside the quotes, keeping them
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "the set -- line needs exactly 1 value; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    *REPLACE_WITH_*|"") echo "substitute your Serve host name on the set -- line above; not probing"; exit 2 ;;
    *[!ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.:-]*) echo "give only the host name, without https:// or a path; not probing"; exit 2 ;;
  esac
  set -- "$1" 0                                     # the host name, then the block's status so far: 3 (inconclusive) outranks 0
  tailscale serve status ||
    { echo "tailscale serve status exit $?: the Serve configuration could not be read; inconclusive"; set -- "$1" 3; }
  set -- "$1" "$2" "$(curl -q -g -sSI -o /dev/null --noproxy '*' --connect-timeout 5 --max-time 20 -w '%{http_code}' "https://$1/" || printf ' %s' "$?")"   # from an ALLOWED tailnet device: works; headers are discarded, since they can carry a session cookie
  case "$3" in
    *' '*) echo "curl exit ${3##* }: the request from this allowed device failed, and curl's own error is above; inconclusive"; set -- "$1" 3 ;;
    5??) echo "http=$3: a server error, so the app behind Serve may be down or not on the port Serve points to; inconclusive"; set -- "$1" 3 ;;
    [1234]??) echo "http=$3" ;;
    *) echo "no HTTP status was printed; inconclusive"; set -- "$1" 3 ;;
  esac
  echo "block exit $2; the Serve status and an HTTP status below 500 are not classified, and a request that works here does not show that the section-1 restriction holds, so judge them and assert it with the policy tests below"
  exit "$2"
)
```

REASONED: preceding block; Serve status, allowed access, policy assertions and public Serve/Funnel reachability, per the guide's cited Tailscale serve, Tailscale policy-file tests and Tailscale funnel. No tailnet, policy submission access or allowed/excluded devices are available. The authoring environment cannot configure a tailnet with allowed and excluded devices; success alone does not prove policy restriction. Use this block to confirm the tailnet path works, and the policy tests below to confirm that the section-1 restriction actually holds. Serve status and allowed-device access follow the cited Serve CLI and policy-test documentation. bash -n and ShellCheck 0.11.0 exited 0 without diagnostics on an earlier form of the block, two top-level commands whose status was curl's. A later form printed the Serve configuration and only the request's HTTP status, discarding the response headers since they can carry a session cookie, and exited 3 when either command failed and 0 otherwise. Stub runs on 2026-12-18 under Bash, version not recorded, covered that later form with and without curl's `-g`, with `tailscale` and `curl` replaced by local stubs and no network. Each made one `tailscale serve status` call and one curl call, and exited 0 when both stubs succeeded and 3 when either failed. The current form adds a guard on the host name that exits 2, a direct request with time limits, curl's own error text, and status 3 for a 5xx answer. Stub runs on 2026-12-29 under Bash 5.3.9 covered each of its arms, with no network and no tailnet. As the guide's inference, a 5xx answer means that the app behind Serve is stopped, is not on the port Serve points to, or returned an error itself. An answer below 500 is printed for you to judge: a 404 can mean that Serve has nothing at that path, and a 401 or 403 can be the app's own login. A wrong host name that answers also prints a status, so compare the name with the Serve status above it. No live status, policy evaluation or request was observed. In the fixed state the allowed tailnet request works. Allowed access alone does not distinguish allow-all from scoped policy. Exposed allow-all admits excluded identities; fixed policy accepts the intended identity and denies the excluded one, with failing assertions rejecting the policy file. Public Serve should remain unreachable; public Funnel remains reachable and therefore needs application login. An allowed device connects under both the default allow-all policy and a correctly scoped one, so a request that works here does not prove the section-1 restriction took hold. Assert it in the tailnet policy file's `tests` (an `accept` from the intended identity to this host and port, and a `deny` from an excluded tailnet identity); Tailscale rejects a policy file whose `tests` fail. From a non-tailnet network the serve URL is unreachable while a funnel URL is reachable, so a funneled app must gate every request with its own login.

REASONED: following block; per-peer handshake mode from the initiating node's verbose wireguard-go log, per the guide's cited Tailscale wireguard-go a8c4fbf26d6c receive and noise-protocol source. No tailnet of v1.106.3 peers is available, so no handshake was observed, and the guide cites no source for how tailscaled v1.106.3 records wireguard-go verbose lines; a log without them leaves every peer unverified. The fork rejects a response whose mode disagrees with the handshake it sent, logs `Received handshake response`, then derives the session keypair, taking its mode from that handshake, and logs `Failed to derive keypair` if derivation fails. The fork logs `Received handshake initiation`, with the same suffixes, only for an initiation that passed its mode check, and a responder keypair takes its mode from that initiation. A peer whose latest response line ends `(hybrid)` or `(hybrid, retry)`, with no later failure line and no later initiation of another mode, is fixed (exit 0); one whose latest response line or a later accepted initiation has no suffix, with no failure line after it, is exposed (exit 1), since either is a classical negotiated result. A later failure, a later hybrid initiation after a classical response or a classical initiation, an unrecognized suffix or a log with neither a response line nor an accepted classical initiation is unverified (exit 3). It finds a hybrid result only for peers this node initiated to, and treats an accepted classical initiation from any peer as exposed, so run it on the other node too. The block is covered by the project's shell-block gate (bash -n and ShellCheck 0.11.0); no stub run of it is recorded here. These log lines name each peer by an abbreviation of its public key, so the block prints only counts; record only the classification.

```bash
(                                                   # a subshell, so the exits below end only the subshell, not your shell
  set -- 'REPLACE_WITH_THE_SAVED_LOG_PATH'          # a tailscaled log saved on the INITIATING node with wireguard-go verbose lines, covering the period you are checking; replace inside the quotes
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the saved log's path, value 1, a local file path that its own case checks for the placeholder and emptiness and that goes only to the readability test and to awk as the file it reads, never in a host name or URL
  case "$1" in *REPLACE_WITH_*|"") echo "substitute the saved log's path on the set -- line above; not reading"; exit 2 ;; esac
  case "$1" in /*) ;; *) set -- "./$1" ;; esac        # a relative path gets ./ so awk cannot take it as a variable assignment or as stdin
  [ -r "$1" ] || { echo "the log cannot be read; inconclusive"; exit 3; }
  if awk '{ i = index($0, "peer("); if (!i) next; p = substr($0, i); p = substr(p, 1, index(p, ")")) }
    index($0, " - Received handshake response") { if (!(p in r)) t++; r[p] = "u"
      if ($0 ~ / - Received handshake response$/) r[p] = "x"
      else if ($0 ~ / - Received handshake response \((hybrid|hybrid, retry)\)$/) r[p] = "f" }
    index($0, " - Failed to derive keypair") && (p in r) { r[p] = "u" }
    index($0, " - Received handshake initiation") { m = "u"
      if ($0 ~ / - Received handshake initiation$/) m = "x"
      else if ($0 ~ / - Received handshake initiation \((hybrid|hybrid, retry)\)$/) m = "f"
      if (m == "x" || (m == "u" && !(p in r))) { if (!(p in r)) t++; r[p] = m } else if ((p in r) && m != r[p]) r[p] = "u" }
    END { for (p in r) { if (r[p] == "f") fx++; else if (r[p] == "x") ex++; else un++ }
      printf "peers: fixed=%d exposed=%d unverified=%d\n", fx, ex, un
      exit (ex ? 1 : ((un || !t) ? 3 : 0)) }' "$1"; then   # prints counts only; the peer labels abbreviate public keys
    echo "pass: every peer with a response line here has a hybrid latest handshake, no later key-derivation failure and no later initiation of another mode"; exit 0
  else
    case "$?" in
      1) echo "FINDING: a peer's latest handshake is classical, the exposed state"; exit 1 ;;
      3) echo "no response line, a later key-derivation failure, a later hybrid initiation after a classical handshake or an unrecognized suffix; inconclusive"; exit 3 ;;
      *) echo "awk could not read the log; inconclusive"; exit 3 ;;
    esac
  fi
)
```

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

In January 2027 only Tailscale's changelog, its post-quantum page and the v1.106.8 source lines below were read for this guide. The other items keep their earlier dates.

- Tailscale serve (CLI syntax changed in v1.52; rechecked for v1.106.3, checked December 2026): https://tailscale.com/docs/reference/tailscale-cli/serve
- Tailscale v1.106.3 `serve` flags `--bg` and `--accept-app-caps` (pinned tag v1.106.3, checked December 2026): https://github.com/tailscale/tailscale/blob/v1.106.3/cmd/tailscale/cli/serve_v2.go#L241-L246
- Tailscale funnel (checked December 2026): https://tailscale.com/docs/features/tailscale-funnel
- Tailscale ACL policy examples, for the default allow-all policy (`action` accept, `src` `*`, `dst` `*:*`) and scoping access from a source to a destination (checked December 2026): https://tailscale.com/docs/reference/examples/acls
- Tailscale serve identity headers, that binding the backend to localhost limits tampering to other services on the Serve device (it does not authenticate the caller), that tagged-device traffic gets none, that Serve can forward granted app capabilities (v1.92 or later), and TLS certificates for the tailnet DNS name (checked December 2026): https://tailscale.com/docs/features/tailscale-serve
- Tailscale policy-file `tests`, that a policy file whose assertions fail is rejected, and the same page's statements that access rules deny access by default, that accept is the only possible ACL action and that each grant has an implied accept action (checked December 2026): https://tailscale.com/docs/reference/syntax/policy-file#tests
- Tailscale changelog, the v1.106.3 entry on ML-KEM-768 in WireGuard handshakes and the TS-2026-019 fix, the `hybrid-pq` label of v1.106.4, and `LastProtocol` and the Tailnet Lock fix of v1.106.5 (checked January 2027): https://tailscale.com/changelog
- Tailscale v1.106.3 capability version 152, hybrid post-quantum handshakes (pinned tag v1.106.3, checked December 2026): https://github.com/tailscale/tailscale/blob/v1.106.3/tailcfg/tailcfg.go#L203-L204
- Tailscale v1.106.3 temporary `disable-hybrid-handshakes` attribute (pinned tag v1.106.3, checked December 2026): https://github.com/tailscale/tailscale/blob/v1.106.3/tailcfg/nodecap/nodecap.go#L94-L101
- Tailscale v1.106.3 per-peer hybrid handshake check (pinned tag v1.106.3, checked December 2026): https://github.com/tailscale/tailscale/blob/v1.106.3/ipn/ipnlocal/node_backend.go#L299-L301
- Tailscale v1.106.3 wireguard-go fork requirement (pinned tag v1.106.3, checked December 2026): https://github.com/tailscale/tailscale/blob/v1.106.3/go.mod#L128
- Tailscale v1.106.3 `tailscale up` flags, none for hybrid handshakes (pinned tag v1.106.3, checked December 2026): https://github.com/tailscale/tailscale/blob/v1.106.3/cmd/tailscale/cli/up.go
- Tailscale v1.106.3 `tailscale set` flags, none for hybrid handshakes (pinned tag v1.106.3, checked December 2026): https://github.com/tailscale/tailscale/blob/v1.106.3/cmd/tailscale/cli/set.go
- Tailscale wireguard-go a8c4fbf26d6c, the classical and hybrid Noise constructions (pinned commit a8c4fbf26d6c, checked December 2026): https://github.com/tailscale/wireguard-go/blob/a8c4fbf26d6c/device/noise-protocol.go#L53-L54
- Tailscale wireguard-go a8c4fbf26d6c, verbose initiation suffixes `(hybrid)` and `(hybrid, retry)` (pinned commit a8c4fbf26d6c, checked December 2026): https://github.com/tailscale/wireguard-go/blob/a8c4fbf26d6c/device/send.go#L199-L208
- Tailscale wireguard-go a8c4fbf26d6c, verbose response suffixes `(hybrid)` and `(hybrid, retry)` (pinned commit a8c4fbf26d6c, checked December 2026): https://github.com/tailscale/wireguard-go/blob/a8c4fbf26d6c/device/receive.go#L393-L401
- Tailscale wireguard-go a8c4fbf26d6c derives the session keypair after the response line and logs `Failed to derive keypair` when that fails (pinned commit a8c4fbf26d6c, checked December 2026): https://github.com/tailscale/wireguard-go/blob/a8c4fbf26d6c/device/receive.go#L410-L417
- Tailscale wireguard-go a8c4fbf26d6c logs `Received handshake initiation`, with the same suffixes, only after the initiation is accepted (pinned commit a8c4fbf26d6c, checked December 2026): https://github.com/tailscale/wireguard-go/blob/a8c4fbf26d6c/device/receive.go#L346-L365
- Tailscale wireguard-go a8c4fbf26d6c rejects handshake initiations with the wrong mode (pinned commit a8c4fbf26d6c, checked December 2026): https://github.com/tailscale/wireguard-go/blob/a8c4fbf26d6c/device/noise-protocol.go#L534-L538
- Tailscale wireguard-go a8c4fbf26d6c rejects handshake responses with the wrong mode (pinned commit a8c4fbf26d6c, checked December 2026): https://github.com/tailscale/wireguard-go/blob/a8c4fbf26d6c/device/noise-protocol.go#L742-L749
- Tailscale wireguard-go a8c4fbf26d6c takes the session keypair's hybrid mode from the handshake that produced it (pinned commit a8c4fbf26d6c, checked December 2026): https://github.com/tailscale/wireguard-go/blob/a8c4fbf26d6c/device/noise-protocol.go#L888-L910
- Tailscale post-quantum cryptography page, last validated 3 December 2026, on what is still classical (checked January 2027): https://tailscale.com/docs/concepts/post-quantum-cryptography
- Tailscale v1.106.8 `status` labels, `hybrid-pq` for the hybrid session and none for the classical one (pinned tag v1.106.8, checked January 2027): https://github.com/tailscale/tailscale/blob/v1.106.8/cmd/tailscale/cli/status.go#L79-L93
- Tailscale v1.106.8 `status --verbose` prints the label in a peer's line (pinned tag v1.106.8, checked January 2027): https://github.com/tailscale/tailscale/blob/v1.106.8/cmd/tailscale/cli/status.go#L196-L214
- Tailscale v1.106.8 names of the two session protocols (pinned tag v1.106.8, checked January 2027): https://github.com/tailscale/tailscale/blob/v1.106.8/ipn/ipnstate/ipnstate.go#L233-L240
- Tailscale v1.106.8 `Protocol` and `LastProtocol`, empty without a session (pinned tag v1.106.8, checked January 2027): https://github.com/tailscale/tailscale/blob/v1.106.8/ipn/ipnstate/ipnstate.go#L294-L304
- Tailscale security bulletins, TS-2026-019, its impact, the affected versions 1.96.0 through 1.106.2 and the ProxyClass image field (checked December 2026): https://tailscale.com/security-bulletins
- Docker Hub tags `latest` and `stable` of `tailscale/k8s-proxy`, both at digest `sha256:bb86ef8c98ea071612926f766c6f461f3ac22788a3d862397012f423a581bcb8` when checked in December 2026: https://hub.docker.com/v2/repositories/tailscale/k8s-proxy/tags/latest ; https://hub.docker.com/v2/repositories/tailscale/k8s-proxy/tags/stable
- Docker Hub tag `v1.104.7` of `tailscale/k8s-proxy`, the same digest as `latest` and `stable`, pushed 12 November 2026 (checked December 2026): https://hub.docker.com/v2/repositories/tailscale/k8s-proxy/tags/v1.104.7
- Docker Hub tag `v1.106.6` of `tailscale/k8s-proxy`, digest `sha256:12e5f5974a094953091e5d188d433fef940060ecdc3a573dc1cffd216bd44197`, pushed 15 December 2026 and the newest version tag when checked in December 2026: https://hub.docker.com/v2/repositories/tailscale/k8s-proxy/tags/v1.106.6
- Tailscale v1.106.7, the latest release when checked in December 2026: https://github.com/tailscale/tailscale/releases/tag/v1.106.7
- Tailscale stable packages, the version each platform is offered (checked December 2026): https://pkgs.tailscale.com/stable/
- ss(8), the `sport` filter expression used above: https://manpages.ubuntu.com/manpages/noble/man8/ss.8.html
- curl 7.75.0 write-out errormsg and exitcode (pinned tag curl-7_75_0, checked October 2026): https://github.com/curl/curl/blob/curl-7_75_0/docs/cmdline-opts/write-out.d#L32-L36
- curl 7.75.0 write-out http_code (pinned tag curl-7_75_0, checked October 2026): https://github.com/curl/curl/blob/curl-7_75_0/docs/cmdline-opts/write-out.d#L48-L51
- curl 7.75.0 write-out time_connect (pinned tag curl-7_75_0, checked October 2026): https://github.com/curl/curl/blob/curl-7_75_0/docs/cmdline-opts/write-out.d#L147-L149
- curl 7.75.0 HEAD requests (pinned tag curl-7_75_0, checked October 2026): https://github.com/curl/curl/blob/curl-7_75_0/docs/cmdline-opts/head.d#L7-L9
- curl 7.75.0 output to a file, which the allowed-device request uses to discard its response headers (pinned tag curl-7_75_0, checked December 2026): https://github.com/curl/curl/blob/curl-7_75_0/docs/cmdline-opts/output.d
- curl 7.75.0 first-argument configuration disabling (pinned tag curl-7_75_0, checked October 2026): https://github.com/curl/curl/blob/curl-7_75_0/docs/cmdline-opts/disable.d#L6-L8
- curl 7.75.0 connection timeout (pinned tag curl-7_75_0, checked October 2026): https://github.com/curl/curl/blob/curl-7_75_0/docs/cmdline-opts/connect-timeout.d#L7-L10
- curl 7.75.0 total timeout (pinned tag curl-7_75_0, checked October 2026): https://github.com/curl/curl/blob/curl-7_75_0/docs/cmdline-opts/max-time.d#L8-L12


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- cli: Tailscale client (v1.106.3)
- cli-status: Tailscale client (v1.106.8)
- wg: Tailscale wireguard-go fork (a8c4fbf26d6c)
- ts: Tailscale documentation (unknown)
- ss: ss (unknown)
- curl: curl option documentation (7.75.0)

Claims (full source mapping in the JSON block below):

- serve (REASONED; ts): tailscale serve --bg localhost:3000 proxies to the app for tailnet devices, subject to identity and tailnet policy.
- policy-default (REASONED; ts): New tailnets allow all devices, plus node-share recipients; remove allow-all before granting intended users, groups or tags access to the Serve port.
- policy-additive (REASONED; ts): Access rules deny by default and accept is the only action (grants imply accept), so the guide infers a narrower rule leaves allow-all in force. Grants are preferred, as the Tailscale ACL policy examples page recommends, and ACLs remain supported.
- app-auth (REASONED; ts): Tailnet reach is not app authorization; the app needs login or deliberate use of Serve identity headers.
- header-trust (REASONED; ts): Loopback limits identity-header spoofing to local processes; trusting Serve headers requires trusting every process on that host.
- tagged (REASONED; ts): Serve does not populate identity headers for tagged-device traffic; authorize it another way, such as the app capabilities header, which carries only named capabilities the node was granted (--accept-app-caps, v1.92 or later) and for which Serve's docs advise a localhost-only backend, or reject it.
- bind (REASONED; ts): Serve's docs advise a backend using identity headers to listen only on localhost, since a direct caller could forge them; use 127.0.0.1:3000, since the guide infers a wildcard app still answers directly on LAN/VPC addresses.
- serve-tls (REASONED; ts): Serve automatically provisions HTTPS certificates for the machine's tailnet name.
- background (REASONED; ts, cli): For the node-local share shown here, --bg keeps Serve running in the background; without it the share ends with the session. With --service, background mode is the default.
- funnel (REASONED; ts): tailscale funnel 3000 publishes the service to the internet at its ts.net hostname with TLS.
- funnel-auth (REASONED; ts): Funnel adds no per-request authentication and its relay does not decrypt traffic; the app needs login and human MFA.
- funnel-prerequisites (REASONED; ts): Funnel requires tailnet HTTPS certificates, a funnel node attribute and MagicDNS.
- syntax (REASONED; cli): Serve/Funnel command syntax changed in v1.52; older clients need their own --help.
- verify-bind (REASONED; ss, ts): ss sport=:3000 must show 127.0.0.1:3000, not IPv4 or IPv6 wildcard.
- verify-direct (REASONED; ts, curl): Probe from outside the host on the LAN/VPC: any HTTP reply proves bypass; failure alone does not prove loopback binding.
- verify-allowed (REASONED; ts, curl): Serve status and an allowed-device request check the intended path; success occurs under both allow-all and scoped policy. The guide infers that a 5xx answer means the app behind Serve is down, misrouted or failing, so it is inconclusive.
- verify-policy (REASONED; ts): Policy tests must accept the intended identity and deny an excluded one; failed assertions reject the policy file.
- verify-public (REASONED; ts): From a non-tailnet network Serve is unreachable and Funnel reachable; the funneled app must authenticate every request.
- pq-handshake (REASONED; cli, wg, ts): In v1.106.3, WireGuard handshakes between peers on v1.106 or later include ML-KEM-768, the hybrid Noise IKhfs construction of Tailscale's wireguard-go fork.
- pq-conditions (REASONED; cli, wg): Tailscale v1.106.3 selects hybrid mode per peer at capability 152 or higher unless the peer has the temporary disable-hybrid-handshakes attribute. Below 152 it selects classical mode. The fork rejects a handshake that differs from its configured mode for that peer.
- pq-no-setting (REASONED; cli, wg): In v1.106.3, neither tailscale up nor tailscale set exposes a hybrid flag. The verbose initiation and response logs mark hybrid messages with (hybrid) or (hybrid, retry). A response line precedes key derivation. If no Failed to derive keypair line follows, a peer is fixed when its latest response and any later initiation are hybrid, exposed when the last of these is unsuffixed; else unverified.
- pq-scope (REASONED; ts): The v1.106.3 changelog describes post-quantum protection for the peer-to-peer WireGuard key exchange; the guide infers it covers only traffic keyed by a hybrid handshake.
- pq-status-check (REASONED; ts, cli-status): From v1.106.4, tailscale status --verbose shows hybrid-pq for a peer whose session used ML-KEM-768. A classical session and a missing one have no label; --json tells them apart: LastProtocol (v1.106.5) or Protocol is wg-v1-ts-pqh-v1 or wg-v1, or absent without a session. Not run here.
- lock-fix (REASONED; ts): Tailscale v1.106.5 fixes a node that could route traffic as a connector without enforcing Tailnet Lock signing checks. Guide advice: with Tailnet Lock, run v1.106.5 or later.
- pq-still-classical (REASONED; ts): Tailscale's post-quantum page, last validated 3 December 2026, says that the connection to the coordination server, the Ed25519 signatures of Tailnet Lock and the P-256 keys of tailscale cert certificates are not post-quantum.
- update-version (REASONED; ts): Guide advice: update Tailscale to the latest release and check the security bulletins for your exact version. TS-2026-019, now fixed, let a local process on the API server proxy pod or host act as any tailnet node. Guide advice: pin tailscale/k8s-proxy to v1.106.6, the newest version tag in December 2026, or a later v1.x.y tag, never unstable-; latest and stable pointed at v1.104.7, unfixed.

````json
{
  "schema": 1,
  "checked": "2026-12-03",
  "documentation_checked": "2026-09",
  "body_sha256": "3fb0ea5fe53901912f12326e6d6ada40c4aa196691096eb720b17a8716df6c7e",
  "components": {
    "cli": {
      "name": "Tailscale client",
      "basis": "v1.106.3",
      "sources": {
        "s5b9a9b15ae80": "https://tailscale.com/docs/reference/tailscale-cli/serve",
        "sf88c5305cda0": "https://github.com/tailscale/tailscale/blob/v1.106.3/cmd/tailscale/cli/serve_v2.go#L241-L246",
        "s7b2026a1f333": "https://github.com/tailscale/tailscale/blob/v1.106.3/tailcfg/tailcfg.go#L203-L204",
        "scddb85b57bf1": "https://github.com/tailscale/tailscale/blob/v1.106.3/tailcfg/nodecap/nodecap.go#L94-L101",
        "s4b2255baac40": "https://github.com/tailscale/tailscale/blob/v1.106.3/ipn/ipnlocal/node_backend.go#L299-L301",
        "s44c74d9d07ab": "https://github.com/tailscale/tailscale/blob/v1.106.3/go.mod#L128",
        "s3ccaad73cc4e": "https://github.com/tailscale/tailscale/blob/v1.106.3/cmd/tailscale/cli/up.go",
        "s588bf2b07ebf": "https://github.com/tailscale/tailscale/blob/v1.106.3/cmd/tailscale/cli/set.go"
      }
    },
    "cli-status": {
      "name": "Tailscale client",
      "basis": "v1.106.8",
      "sources": {
        "s77d5a06919a4": "https://github.com/tailscale/tailscale/blob/v1.106.8/cmd/tailscale/cli/status.go#L79-L93",
        "s6c2be450ebb6": "https://github.com/tailscale/tailscale/blob/v1.106.8/cmd/tailscale/cli/status.go#L196-L214",
        "sadab44eed980": "https://github.com/tailscale/tailscale/blob/v1.106.8/ipn/ipnstate/ipnstate.go#L233-L240",
        "s007d7bf6d7f3": "https://github.com/tailscale/tailscale/blob/v1.106.8/ipn/ipnstate/ipnstate.go#L294-L304"
      }
    },
    "wg": {
      "name": "Tailscale wireguard-go fork",
      "basis": "a8c4fbf26d6c",
      "sources": {
        "sbaef1d2c3847": "https://github.com/tailscale/wireguard-go/blob/a8c4fbf26d6c/device/noise-protocol.go#L53-L54",
        "s5b4fa040144b": "https://github.com/tailscale/wireguard-go/blob/a8c4fbf26d6c/device/send.go#L199-L208",
        "s35c964213a51": "https://github.com/tailscale/wireguard-go/blob/a8c4fbf26d6c/device/receive.go#L393-L401",
        "scaee048f845d": "https://github.com/tailscale/wireguard-go/blob/a8c4fbf26d6c/device/receive.go#L410-L417",
        "s14485004a7db": "https://github.com/tailscale/wireguard-go/blob/a8c4fbf26d6c/device/receive.go#L346-L365",
        "s129a125d0903": "https://github.com/tailscale/wireguard-go/blob/a8c4fbf26d6c/device/noise-protocol.go#L534-L538",
        "s324f929abde3": "https://github.com/tailscale/wireguard-go/blob/a8c4fbf26d6c/device/noise-protocol.go#L742-L749",
        "scd7f8852d803": "https://github.com/tailscale/wireguard-go/blob/a8c4fbf26d6c/device/noise-protocol.go#L888-L910"
      }
    },
    "ts": {
      "name": "Tailscale documentation",
      "basis": "unknown",
      "sources": {
        "s5b9a9b15ae80": "https://tailscale.com/docs/reference/tailscale-cli/serve",
        "s43c0c1d7112d": "https://tailscale.com/docs/features/tailscale-funnel",
        "s42e5680f0b20": "https://tailscale.com/docs/reference/examples/acls",
        "s920d8d7db85b": "https://tailscale.com/docs/features/tailscale-serve",
        "se137a82d9873": "https://tailscale.com/docs/reference/syntax/policy-file#tests",
        "s238ac79c0fea": "https://tailscale.com/changelog",
        "sa91711b35db7": "https://tailscale.com/docs/concepts/post-quantum-cryptography",
        "s8be69ef1ae05": "https://tailscale.com/security-bulletins",
        "s139752d15c88": "https://hub.docker.com/v2/repositories/tailscale/k8s-proxy/tags/latest",
        "sb784599fd96e": "https://hub.docker.com/v2/repositories/tailscale/k8s-proxy/tags/stable",
        "sf4e5bf0d3b45": "https://hub.docker.com/v2/repositories/tailscale/k8s-proxy/tags/v1.104.7",
        "sa1d092d5083c": "https://hub.docker.com/v2/repositories/tailscale/k8s-proxy/tags/v1.106.6"
      }
    },
    "ss": {
      "name": "ss",
      "basis": "unknown",
      "sources": {
        "s1b4e67e38127": "https://manpages.ubuntu.com/manpages/noble/man8/ss.8.html"
      }
    },
    "curl": {
      "name": "curl option documentation",
      "basis": "7.75.0",
      "sources": {
        "sc2888bc2b75b": "https://github.com/curl/curl/blob/curl-7_75_0/docs/cmdline-opts/write-out.d#L32-L36",
        "sc6f836c27ed8": "https://github.com/curl/curl/blob/curl-7_75_0/docs/cmdline-opts/write-out.d#L48-L51",
        "sc4ff20756ddd": "https://github.com/curl/curl/blob/curl-7_75_0/docs/cmdline-opts/write-out.d#L147-L149",
        "see8bc6e3acb6": "https://github.com/curl/curl/blob/curl-7_75_0/docs/cmdline-opts/head.d#L7-L9",
        "sc40def70fe17": "https://github.com/curl/curl/blob/curl-7_75_0/docs/cmdline-opts/output.d",
        "sb0b300176c5d": "https://github.com/curl/curl/blob/curl-7_75_0/docs/cmdline-opts/disable.d#L6-L8",
        "s72e21eeff9a4": "https://github.com/curl/curl/blob/curl-7_75_0/docs/cmdline-opts/connect-timeout.d#L7-L10",
        "s3b94eb9a9c12": "https://github.com/curl/curl/blob/curl-7_75_0/docs/cmdline-opts/max-time.d#L8-L12"
      }
    }
  },
  "claims": {
    "serve": {"text": "tailscale serve --bg localhost:3000 proxies to the app for tailnet devices, subject to identity and tailnet policy.", "components": ["ts"], "sources": ["ts:s5b9a9b15ae80"], "status": "REASONED"},
    "policy-default": {"text": "New tailnets allow all devices, plus node-share recipients; remove allow-all before granting intended users, groups or tags access to the Serve port.", "components": ["ts"], "sources": ["ts:s42e5680f0b20"], "status": "REASONED"},
    "policy-additive": {"text": "Access rules deny by default and accept is the only action (grants imply accept), so the guide infers a narrower rule leaves allow-all in force. Grants are preferred, as the Tailscale ACL policy examples page recommends, and ACLs remain supported.", "components": ["ts"], "sources": ["ts:s42e5680f0b20", "ts:se137a82d9873"], "status": "REASONED"},
    "app-auth": {"text": "Tailnet reach is not app authorization; the app needs login or deliberate use of Serve identity headers.", "components": ["ts"], "sources": ["ts:s920d8d7db85b"], "status": "REASONED"},
    "header-trust": {"text": "Loopback limits identity-header spoofing to local processes; trusting Serve headers requires trusting every process on that host.", "components": ["ts"], "sources": ["ts:s920d8d7db85b"], "status": "REASONED"},
    "tagged": {"text": "Serve does not populate identity headers for tagged-device traffic; authorize it another way, such as the app capabilities header, which carries only named capabilities the node was granted (--accept-app-caps, v1.92 or later) and for which Serve's docs advise a localhost-only backend, or reject it.", "components": ["ts"], "sources": ["ts:s920d8d7db85b"], "status": "REASONED"},
    "bind": {"text": "Serve's docs advise a backend using identity headers to listen only on localhost, since a direct caller could forge them; use 127.0.0.1:3000, since the guide infers a wildcard app still answers directly on LAN/VPC addresses.", "components": ["ts"], "sources": ["ts:s5b9a9b15ae80", "ts:s920d8d7db85b"], "status": "REASONED"},
    "serve-tls": {"text": "Serve automatically provisions HTTPS certificates for the machine's tailnet name.", "components": ["ts"], "sources": ["ts:s5b9a9b15ae80", "ts:s920d8d7db85b"], "status": "REASONED"},
    "background": {"text": "For the node-local share shown here, --bg keeps Serve running in the background; without it the share ends with the session. With --service, background mode is the default.", "components": ["ts", "cli"], "sources": ["ts:s5b9a9b15ae80", "cli:sf88c5305cda0"], "status": "REASONED"},
    "funnel": {"text": "tailscale funnel 3000 publishes the service to the internet at its ts.net hostname with TLS.", "components": ["ts"], "sources": ["ts:s43c0c1d7112d"], "status": "REASONED"},
    "funnel-auth": {"text": "Funnel adds no per-request authentication and its relay does not decrypt traffic; the app needs login and human MFA.", "components": ["ts"], "sources": ["ts:s43c0c1d7112d"], "status": "REASONED"},
    "funnel-prerequisites": {"text": "Funnel requires tailnet HTTPS certificates, a funnel node attribute and MagicDNS.", "components": ["ts"], "sources": ["ts:s43c0c1d7112d"], "status": "REASONED"},
    "syntax": {"text": "Serve/Funnel command syntax changed in v1.52; older clients need their own --help.", "components": ["cli"], "sources": ["cli:s5b9a9b15ae80"], "status": "REASONED"},
    "verify-bind": {"text": "ss sport=:3000 must show 127.0.0.1:3000, not IPv4 or IPv6 wildcard.", "components": ["ss", "ts"], "sources": ["ss:s1b4e67e38127", "ts:s920d8d7db85b"], "status": "REASONED", "verify": [1]},
    "verify-direct": {"text": "Probe from outside the host on the LAN/VPC: any HTTP reply proves bypass; failure alone does not prove loopback binding.", "components": ["ts", "curl"], "sources": ["ts:s5b9a9b15ae80", "ts:s920d8d7db85b", "curl:sc2888bc2b75b", "curl:sc6f836c27ed8", "curl:sc4ff20756ddd", "curl:see8bc6e3acb6", "curl:sb0b300176c5d", "curl:s72e21eeff9a4", "curl:s3b94eb9a9c12"], "status": "REASONED", "verify": [2]},
    "verify-allowed": {"text": "Serve status and an allowed-device request check the intended path; success occurs under both allow-all and scoped policy. The guide infers that a 5xx answer means the app behind Serve is down, misrouted or failing, so it is inconclusive.", "components": ["ts", "curl"], "sources": ["ts:s5b9a9b15ae80", "ts:s42e5680f0b20", "curl:sc6f836c27ed8", "curl:see8bc6e3acb6", "curl:sc40def70fe17", "curl:sb0b300176c5d", "curl:s72e21eeff9a4", "curl:s3b94eb9a9c12"], "status": "REASONED", "verify": [3]},
    "verify-policy": {"text": "Policy tests must accept the intended identity and deny an excluded one; failed assertions reject the policy file.", "components": ["ts"], "sources": ["ts:se137a82d9873"], "status": "REASONED"},
    "verify-public": {"text": "From a non-tailnet network Serve is unreachable and Funnel reachable; the funneled app must authenticate every request.", "components": ["ts"], "sources": ["ts:s5b9a9b15ae80", "ts:s43c0c1d7112d"], "status": "REASONED"},
    "pq-handshake": {"text": "In v1.106.3, WireGuard handshakes between peers on v1.106 or later include ML-KEM-768, the hybrid Noise IKhfs construction of Tailscale's wireguard-go fork.", "components": ["cli", "wg", "ts"], "sources": ["cli:s44c74d9d07ab", "wg:sbaef1d2c3847", "ts:s238ac79c0fea"], "status": "REASONED"},
    "pq-conditions": {"text": "Tailscale v1.106.3 selects hybrid mode per peer at capability 152 or higher unless the peer has the temporary disable-hybrid-handshakes attribute. Below 152 it selects classical mode. The fork rejects a handshake that differs from its configured mode for that peer.", "components": ["cli", "wg"], "sources": ["cli:s7b2026a1f333", "cli:scddb85b57bf1", "cli:s4b2255baac40", "wg:s129a125d0903", "wg:s324f929abde3"], "status": "REASONED"},
    "pq-no-setting": {"text": "In v1.106.3, neither tailscale up nor tailscale set exposes a hybrid flag. The verbose initiation and response logs mark hybrid messages with (hybrid) or (hybrid, retry). A response line precedes key derivation. If no Failed to derive keypair line follows, a peer is fixed when its latest response and any later initiation are hybrid, exposed when the last of these is unsuffixed; else unverified.", "components": ["cli", "wg"], "sources": ["cli:s3ccaad73cc4e", "cli:s588bf2b07ebf", "cli:s4b2255baac40", "wg:s5b4fa040144b", "wg:s35c964213a51", "wg:scaee048f845d", "wg:s14485004a7db", "wg:s129a125d0903", "wg:s324f929abde3", "wg:scd7f8852d803"], "status": "REASONED", "verify": [4]},
    "pq-scope": {"text": "The v1.106.3 changelog describes post-quantum protection for the peer-to-peer WireGuard key exchange; the guide infers it covers only traffic keyed by a hybrid handshake.", "components": ["ts"], "sources": ["ts:s238ac79c0fea"], "status": "REASONED"},
    "pq-status-check": {"text": "From v1.106.4, tailscale status --verbose shows hybrid-pq for a peer whose session used ML-KEM-768. A classical session and a missing one have no label; --json tells them apart: LastProtocol (v1.106.5) or Protocol is wg-v1-ts-pqh-v1 or wg-v1, or absent without a session. Not run here.", "components": ["ts", "cli-status"], "sources": ["ts:s238ac79c0fea", "cli-status:s77d5a06919a4", "cli-status:s6c2be450ebb6", "cli-status:sadab44eed980", "cli-status:s007d7bf6d7f3"], "status": "REASONED"},
    "lock-fix": {"text": "Tailscale v1.106.5 fixes a node that could route traffic as a connector without enforcing Tailnet Lock signing checks. Guide advice: with Tailnet Lock, run v1.106.5 or later.", "components": ["ts"], "sources": ["ts:s238ac79c0fea"], "status": "REASONED"},
    "pq-still-classical": {"text": "Tailscale's post-quantum page, last validated 3 December 2026, says that the connection to the coordination server, the Ed25519 signatures of Tailnet Lock and the P-256 keys of tailscale cert certificates are not post-quantum.", "components": ["ts"], "sources": ["ts:sa91711b35db7"], "status": "REASONED"},
    "update-version": {"text": "Guide advice: update Tailscale to the latest release and check the security bulletins for your exact version. TS-2026-019, now fixed, let a local process on the API server proxy pod or host act as any tailnet node. Guide advice: pin tailscale/k8s-proxy to v1.106.6, the newest version tag in December 2026, or a later v1.x.y tag, never unstable-; latest and stable pointed at v1.104.7, unfixed.", "components": ["ts"], "sources": ["ts:s8be69ef1ae05", "ts:s238ac79c0fea", "ts:s139752d15c88", "ts:sb784599fd96e", "ts:sf4e5bf0d3b45", "ts:sa1d092d5083c"], "status": "REASONED"}
  }
}
````
<!-- version-basis:end -->
