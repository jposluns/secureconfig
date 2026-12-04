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

Written against Tailscale CLI change v1.52 and curl option documentation 7.75.0; 2 further sources carry no recorded version. Metadata reviewed 2026-10-05; documentation checked September 2026. The guide records 18 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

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

## 4. Verify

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

REASONED: preceding block; loopback listener inventory and direct LAN/VPC isolation, per the guide's cited ss(8) and Tailscale serve identity headers. No Serve host or separate LAN/VPC probe machine is available. bash -n and ShellCheck 0.11.0 exited 0 without diagnostics; original, missing-assignment, short, empty and embedded-placeholder cases printed refusal messages without reaching curl, while a substituted address reached one curl stub. For the direct-address probe block, the bash -n, ShellCheck and stub runs recorded here used an earlier form, whose guard refusals left the subshell with status 0 and whose probe left curl's own status. Its current form, whose guard refusals leave the subshell with status 2 and whose probe exits 1 on an HTTP reply and 3 otherwise, passes the repository's shell-block gate (bash -n and ShellCheck 0.11.0); no stub run of it is recorded here. For the listener block, the bash -n and ShellCheck runs recorded here used an earlier form, a top-level ss command whose status was its own. Its current form, which exits 0 when every port 3000 listener is 127.0.0.1:3000, 1 for a wildcard listener, 2 when `ss` is not installed, and 3 otherwise, is covered by the repository's shell-block gate (bash -n and ShellCheck 0.11.0) and by stub runs with `ss` present and passing, present and failing, and missing. No deployed bind or HTTP response was observed: exposed wildcard binding permits direct bypass; fixed binding is loopback and the direct address does not answer, with failed requests alone inconclusive. Direct-backend isolation follows the cited Serve identity-header guidance. The authoring environment cannot provision a Serve host and separate LAN/VPC probe machine; HTTP replies expose bypass and failed requests remain inconclusive as described below. From another machine on the same LAN or VPC (run this from OUTSIDE the host), confirm the app does not answer its direct address:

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

REASONED: preceding block; direct-backend isolation and the allowed tailnet path, per the guide's cited Tailscale serve identity headers and Tailscale serve. No Serve host or allowed/excluded tailnet devices are available. bash -n and ShellCheck 0.11.0 exited 0 without diagnostics; rejected guards reached no curl stub and a substituted direct address reached one. The bash -n, ShellCheck and stub runs recorded here covered the direct-address probe block in an earlier form, whose guard refusals left the subshell with status 0 and whose probe left curl's own status. Its current form, whose guard refusals leave the subshell with status 2 and whose probe exits 1 on an HTTP reply and 3 otherwise, passes the repository's shell-block gate (bash -n and ShellCheck 0.11.0); no stub run of it is recorded here. No live access was observed: exposed direct access bypasses the tailnet; fixed direct access is isolated while the allowed tailnet request works. Allowed access alone does not distinguish allow-all from scoped policy. Serve status and allowed-device access follow the cited Serve CLI and policy-test documentation. The authoring environment cannot configure a tailnet with allowed and excluded devices; success alone does not prove policy restriction. Then confirm the tailnet path works and that the section-1 restriction actually holds:

```bash
(                                                   # the whole block in one subshell, so one exit status covers every part of it
  set +e                                            # errexit off here, so a command that fails is recorded in the status below instead of ending the block
  set -- 0                                          # the block's status so far: 3 (inconclusive) outranks 0
  tailscale serve status ||
    { echo "tailscale serve status exit $?: the Serve configuration could not be read; inconclusive"; set -- 3; }
  curl -q -sI https://host.tailnet.ts.net/ ||       # from an ALLOWED tailnet device: works
    { echo "curl exit $?: the request from this allowed device failed; inconclusive"; set -- 3; }
  echo "block exit $1; the Serve status and the response headers are not classified, and a request that works here does not show that the section-1 restriction holds, so judge them and assert it with the policy tests below"
  exit "$1"
)
```

REASONED: preceding block; Serve status, allowed access, policy assertions and public Serve/Funnel reachability, per the guide's cited Tailscale serve, Tailscale policy-file tests and Tailscale funnel. No tailnet, policy submission access or allowed/excluded devices are available. bash -n and ShellCheck 0.11.0 exited 0 without diagnostics on an earlier form of the block, two top-level commands whose status was curl's. Its current form, which exits 3 when either command fails and 0 otherwise, passes the repository's shell-block gate (bash -n and ShellCheck 0.11.0) but was not stub-run. No live status, policy evaluation or request was observed. Exposed allow-all admits excluded identities; fixed policy accepts the intended identity and denies the excluded one, with failing assertions rejecting the policy file. Public Serve should remain unreachable; public Funnel remains reachable and therefore needs application login. An allowed device connects under both the default allow-all policy and a correctly scoped one, so a request that works here does not prove the section-1 restriction took hold. Assert it in the tailnet policy file's `tests` (an `accept` from the intended identity to this host and port, and a `deny` from an excluded tailnet identity); Tailscale rejects a policy file whose `tests` fail. From a non-tailnet network the serve URL is unreachable while a funnel URL is reachable, so a funneled app must gate every request with its own login.

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- Tailscale serve (CLI syntax changed in v1.52): https://tailscale.com/docs/reference/tailscale-cli/serve
- Tailscale funnel: https://tailscale.com/docs/features/tailscale-funnel
- Tailscale ACL policy examples, for the default allow-all policy (`action` accept, `src` `*`, `dst` `*:*`) and scoping access from a source to a destination: https://tailscale.com/docs/reference/examples/acls
- Tailscale serve identity headers, that binding the backend to localhost limits tampering to other services on the Serve device (it does not authenticate the calling process), that tagged-device traffic gets no identity headers, that Serve can forward granted app capabilities (v1.92 or later), and TLS certificates for the tailnet DNS name: https://tailscale.com/docs/features/tailscale-serve
- Tailscale policy-file `tests`, that a policy file whose assertions fail is rejected, and the same page's statements that access rules deny access by default, that accept is the only possible ACL action and that each grant has an implied accept action: https://tailscale.com/docs/reference/syntax/policy-file#tests
- ss(8), the `sport` filter expression used above: https://manpages.ubuntu.com/manpages/noble/man8/ss.8.html
- curl 7.75.0 write-out errormsg and exitcode (pinned tag curl-7_75_0, checked October 2026): https://github.com/curl/curl/blob/curl-7_75_0/docs/cmdline-opts/write-out.d#L32-L36
- curl 7.75.0 write-out http_code (pinned tag curl-7_75_0, checked October 2026): https://github.com/curl/curl/blob/curl-7_75_0/docs/cmdline-opts/write-out.d#L48-L51
- curl 7.75.0 write-out time_connect (pinned tag curl-7_75_0, checked October 2026): https://github.com/curl/curl/blob/curl-7_75_0/docs/cmdline-opts/write-out.d#L147-L149
- curl 7.75.0 HEAD requests (pinned tag curl-7_75_0, checked October 2026): https://github.com/curl/curl/blob/curl-7_75_0/docs/cmdline-opts/head.d#L7-L9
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

- cli: Tailscale CLI change (v1.52)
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
- background (REASONED; ts): --bg persists Serve in the background; without it the share ends with the session.
- funnel (REASONED; ts): tailscale funnel 3000 publishes the service to the internet at its ts.net hostname with TLS.
- funnel-auth (REASONED; ts): Funnel adds no per-request authentication and its relay does not decrypt traffic; the app needs login and human MFA.
- funnel-prerequisites (REASONED; ts): Funnel requires tailnet HTTPS certificates, a funnel node attribute and MagicDNS.
- syntax (REASONED; cli): Serve/Funnel command syntax changed in v1.52; older clients need their own --help.
- verify-bind (REASONED; ss, ts): ss sport=:3000 must show 127.0.0.1:3000, not IPv4 or IPv6 wildcard.
- verify-direct (REASONED; ts, curl): Probe from outside the host on the LAN/VPC: any HTTP reply proves bypass; failure alone does not prove loopback binding.
- verify-allowed (REASONED; ts, curl): Serve status and an allowed-device request check the intended path; success occurs under both allow-all and scoped policy.
- verify-policy (REASONED; ts): Policy tests must accept the intended identity and deny an excluded one; failed assertions reject the policy file.
- verify-public (REASONED; ts): From a non-tailnet network Serve is unreachable and Funnel reachable; the funneled app must authenticate every request.

````json
{
  "schema": 1,
  "checked": "2026-10-05",
  "documentation_checked": "2026-09",
  "body_sha256": "435ec26655e945a45c2f86311c142f2ad35e016cbafdf0ab3254a18389434685",
  "components": {
    "cli": {
      "name": "Tailscale CLI change",
      "basis": "v1.52",
      "sources": {
        "s5b9a9b15ae80": "https://tailscale.com/docs/reference/tailscale-cli/serve"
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
        "se137a82d9873": "https://tailscale.com/docs/reference/syntax/policy-file#tests"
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
    "background": {"text": "--bg persists Serve in the background; without it the share ends with the session.", "components": ["ts"], "sources": ["ts:s5b9a9b15ae80"], "status": "REASONED"},
    "funnel": {"text": "tailscale funnel 3000 publishes the service to the internet at its ts.net hostname with TLS.", "components": ["ts"], "sources": ["ts:s43c0c1d7112d"], "status": "REASONED"},
    "funnel-auth": {"text": "Funnel adds no per-request authentication and its relay does not decrypt traffic; the app needs login and human MFA.", "components": ["ts"], "sources": ["ts:s43c0c1d7112d"], "status": "REASONED"},
    "funnel-prerequisites": {"text": "Funnel requires tailnet HTTPS certificates, a funnel node attribute and MagicDNS.", "components": ["ts"], "sources": ["ts:s43c0c1d7112d"], "status": "REASONED"},
    "syntax": {"text": "Serve/Funnel command syntax changed in v1.52; older clients need their own --help.", "components": ["cli"], "sources": ["cli:s5b9a9b15ae80"], "status": "REASONED"},
    "verify-bind": {"text": "ss sport=:3000 must show 127.0.0.1:3000, not IPv4 or IPv6 wildcard.", "components": ["ss", "ts"], "sources": ["ss:s1b4e67e38127", "ts:s920d8d7db85b"], "status": "REASONED", "verify": [1]},
    "verify-direct": {"text": "Probe from outside the host on the LAN/VPC: any HTTP reply proves bypass; failure alone does not prove loopback binding.", "components": ["ts", "curl"], "sources": ["ts:s5b9a9b15ae80", "ts:s920d8d7db85b", "curl:sc2888bc2b75b", "curl:sc6f836c27ed8", "curl:sc4ff20756ddd", "curl:see8bc6e3acb6", "curl:sb0b300176c5d", "curl:s72e21eeff9a4", "curl:s3b94eb9a9c12"], "status": "REASONED", "verify": [2]},
    "verify-allowed": {"text": "Serve status and an allowed-device request check the intended path; success occurs under both allow-all and scoped policy.", "components": ["ts", "curl"], "sources": ["ts:s5b9a9b15ae80", "ts:s42e5680f0b20", "curl:see8bc6e3acb6", "curl:sb0b300176c5d"], "status": "REASONED", "verify": [3]},
    "verify-policy": {"text": "Policy tests must accept the intended identity and deny an excluded one; failed assertions reject the policy file.", "components": ["ts"], "sources": ["ts:se137a82d9873"], "status": "REASONED"},
    "verify-public": {"text": "From a non-tailnet network Serve is unreachable and Funnel reachable; the funneled app must authenticate every request.", "components": ["ts"], "sources": ["ts:s5b9a9b15ae80", "ts:s43c0c1d7112d"], "status": "REASONED"}
  }
}
````
<!-- version-basis:end -->
