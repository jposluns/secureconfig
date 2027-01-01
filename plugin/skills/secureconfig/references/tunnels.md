# Self-hosted tunnels: frp, WireGuard, and ssh -R

frp (a reverse proxy), WireGuard (a VPN) and `ssh -R` (SSH remote forwarding) carry traffic to machines that cannot accept direct connections. This guide helps your AI assistant configure each securely, including frp's token, WireGuard keys plus forwarding firewall rules, and `ssh -R` forwards bound to the server's loopback only.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/tunnels.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against frps source v0.72.1, frpc source v0.72.1, frp compare diff v0.71.0...v0.72.0, frp go.mod v0.72.1, frp TLS default minimum v0.50.0, go-oidc source v3.22.0, wireguard-tools manual and source v1.0.20260223, and Linux source v6.8, plus 1 more recorded basis; 2 further sources are pinned to a commit and 5 carry no recorded version. Metadata reviewed 2026-11-05; documentation checked September 2026. The guide records 39 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

All three expose a private host to the internet without a public IP, the same job [cloudflare.md](cloudflare.md) and [tailscale.md](tailscale.md) do, but with no vendor edge: you run and secure both ends yourself, on a host still hardened per [host.md](host.md). The frp setup with a weak or absent token lets anyone bind proxies through your server; WireGuard has no login at all, only key pairs and the traffic scoping you configure; and `ssh -R` forwards a local port through your own SSH login, kept on the server's loopback by default but reachable by anyone if `GatewayPorts` is widened.

## frp

`frps` (the server) listens for client connections on `bindPort`, default `7000` (as of v0.72.1). Authentication is token-based by default: set the identical `auth.token` in `frps.toml` and every `frpc.toml`, since "client needs to set the same value to pass authentication":

```toml
# frps.toml
bindPort = 7000
auth.token = "REPLACE_WITH_LONG_RANDOM_VALUE"
```

```toml
# frpc.toml
serverAddr = "203.0.113.10"
serverPort = 7000
auth.token = "REPLACE_WITH_LONG_RANDOM_VALUE"
```

frp also supports `auth.method = "oidc"`: frpc obtains a token from an OIDC provider through the Client Credentials Grant and frps validates it by issuer and audience, authenticating frpc to frps instead of using a shared token, useful for centralizing frp auth behind an identity provider. In frp v0.72.1, the OIDC auth setter for the client configuration builds a `golang.org/x/oauth2/clientcredentials` configuration from the client ID, client secret, scope and token endpoint URL. Audience validation is conditional, though: frps skips it when `auth.oidc.audience` is left empty (it sets the token verifier's `SkipClientIDCheck` in that case), so set a nonempty `auth.oidc.audience` and the intended `auth.oidc.issuer` explicitly rather than assuming that selecting `auth.method = "oidc"` binds the token to your server. In go-oidc v3.22.0, the ID token verifier performs no audience check when `SkipClientIDCheck` is set, and otherwise requires a nonempty client ID that the token's audience contains. GitHub's compare diff from frp v0.71.0 to v0.72.0 shows frp's `go.mod` moving `github.com/coreos/go-oidc/v3` from v3.18.0 to v3.21.0, and at v0.72.1 frp's `go.mod` requires v3.22.0 (`go.mod` L7).

Both the shared token and OIDC authenticate `frpc` to `frps`; neither authenticates the callers who reach a service you publish through the tunnel. A registered tcp, udp, http, https or tcpmux proxy listens on `proxyBindAddr`, which defaults to the server's `bindAddr` of `0.0.0.0` (as of v0.72.1), so once the proxy is up anyone who can reach that listener reaches the service behind it, exactly as if the app faced a public port directly. An stcp, sudp or xtcp proxy opens no listener of its own on frps. Give the published service its own authentication, or keep the proxy on loopback and front it with an authenticated TLS proxy ([caddy.md](caddy.md), [nginx.md](nginx.md)); a strong `auth.token` protects the tunnel, not the service.

From frp v0.50.0, `transport.tls.enable` defaults to `true`, so the connection between `frpc` and `frps` is encrypted out of the box; the gap is verification, not encryption. `frpc` still does not verify `frps`'s certificate by default, so it will encrypt to whatever server answers on `serverAddr`, genuine or not. frp v0.72.0 adds an frpc setting, `transport.tls.useSystemCa`, that turns on verification against the system CAs, and its source comment says frpc skips verification when neither it nor `trustedCaFile` is set. Set `transport.tls.certFile`/`transport.tls.keyFile` on the server and `transport.tls.trustedCaFile` on every client so that `frpc` verifies the server's certificate against a trusted CA (this guide's reading; see the last paragraph of this section), and set `transport.tls.force = true` on the server so it refuses any client that did not negotiate TLS at all. If `transport.protocol` is `quic`, also keep `transport.tls.enable` true (the default from v0.50.0): frpc's QUIC dial passes `trustedCaFile` and `useSystemCa` only while it is true (`client/connector.go` L111-L119 at v0.72.1), and with it false the dial passes no `trustedCaFile`, as the QUIC sentence at the end of this section sets out.

The `auth` block is schema-optional, and omitting it does not fail closed: frp defaults to the token method with an empty token, and `frps` derives its auth key from that empty string, so a client presenting an empty token authenticates. An unconfigured token is an open door, not a safe default: always set a long random `auth.token` (or OIDC) before exposing `bindPort` to the internet, and never rely on frp for anything without one.

The gofrp.org pages cited here, as served on 2026-11-05, do not say which frp release they describe and each shows "Last modified October 21, 2026", so whether they describe frp v0.72.0 is not established. The statements resting on them alone are the `transport.tls.enable` default, `transport.tls.force` and the server's certificate setup, `transport.tls.certFile` and `transport.tls.keyFile`. The client's `transport.tls.trustedCaFile` handling rests on frp's source instead, and the cited lines show settings, not the handshake: GitHub's compare diff from v0.71.0 to v0.72.0 shows frpc passing that file to `NewClientTLSConfigWithSystemCA` (`client/connector.go` L111-L117 and L198-L203 at v0.72.0). With the file set and `useSystemCa` unset, the client TLS configuration that function builds takes `RootCAs` from that file and sets `InsecureSkipVerify` to false (`pkg/transport/tls.go` L182-L185 and L188-L189); with neither trust source it sets `InsecureSkipVerify` to true (L194-L195). The comment on `useSystemCa` says "With neither trust source, frpc skips verification." (`pkg/config/v1/common.go` L102-L105 at v0.72.1). As this guide's reading, with `InsecureSkipVerify` false Go's TLS client then checks the server certificate against `RootCAs`; that standard-library behaviour is not shown by these frp lines. With `transport.protocol` set to `quic` and `transport.tls.enable` false, frpc builds its QUIC dial's TLS configuration with `NewClientTLSConfig("", "", "", sn)` (`client/connector.go` L103-L134 at v0.72.1), which passes no `trustedCaFile` and `useSystemCa` as false (`pkg/transport/tls.go` L134-L136 at v0.72.1). `NewClientTLSConfigWithSystemCA` passes them on to `newClientTLSConfig` (L141-L142), where, with neither trust source, no case of the switch matches before its default arm (L163-L196), so that arm sets `InsecureSkipVerify` to true (L194-L195).

## WireGuard

WireGuard has no username or password; identity is a base64-encoded key pair, generated per peer:

```bash
umask 077
wg genkey | tee privatekey | wg pubkey > publickey
```

The private key never leaves the peer that generated it; only the public key goes into the other side's configuration. A peer is added to an interface with its public key, an endpoint, and `AllowedIPs`:

```bash
wg set wg0 listen-port 51820 private-key /path/to/private-key peer "REPLACE_WITH_PEER_PUBLIC_KEY" allowed-ips 192.168.88.0/24 endpoint 203.0.113.10:51820
```

This example sets no preshared key, so the peer it adds uses the classical Curve25519 key exchange alone, which is the exposed state for post-quantum confidentiality. Add a separate preshared key for each pair of peers, provisioned as [wireguard.md](wireguard.md#4-a-preshared-key-on-every-peer-for-post-quantum-resistance) step 4 describes.

`AllowedIPs` is dual-purpose "Cryptokey Routing," but the two purposes are not symmetric. On the sending side it "behaves as a sort of routing table," picking which peer a destination IP goes to. On the receiving side it "behaves as a sort of access control list" for the packet's source address only, dropping a decrypted packet whose source IP does not match the sending peer's configured `AllowedIPs`; it is a spoofing check, not a destination filter, and it is the server's actual restriction on which source address a peer may use. Once a peer is authenticated, its `AllowedIPs` entry places no limit on which destinations that peer is allowed to reach if the server is willing to forward the traffic there. Scope `AllowedIPs` to exactly the address or subnet a peer should be reached at, never `0.0.0.0/0` unless that peer is genuinely meant to be a full-tunnel gateway. The firewall step is to restrict which destinations a peer can reach through the server with a firewall rule on the server itself, matching the same source prefix as that peer's `AllowedIPs` so the peer cannot rotate its source address within that prefix to evade a narrower rule. An example of such a rule is an nftables rule dropping forwarded packets from anywhere in this peer's permitted subnet to a destination outside its intended subnet, with a counter so the rule's effect can be confirmed later:

```bash
nft add rule inet filter forward iifname "wg0" ip saddr 192.168.88.0/24 ip daddr != 192.168.88.0/24 counter drop
```

That rule assumes a base chain hooked to `forward` already exists in table `inet filter` (create one with `nft add chain inet filter forward '{ type filter hook forward priority 0; }'` if you manage nftables directly; an unreferenced regular chain of that name is attached to no hook and receives no traffic). It then governs only traffic the server routes between interfaces: it takes effect only with `net.ipv4.ip_forward` enabled, and because `nft add rule` appends, an earlier `accept` in the same chain short-circuits it, so place it ahead of any such accept. It does not restrict what a peer reaches on the server host itself (a service bound to the `wg0` address or to `0.0.0.0` is reached through the `input` hook and needs its own rule), and as written it matches IPv4 only; add an `ip6 saddr`/`ip6 daddr` counterpart if the peer carries an IPv6 `AllowedIPs`.

By default WireGuard "tries to be as silent as possible when not being used," so the only inbound port a firewall needs to open is the single WireGuard UDP `ListenPort`; everything else on the host stays closed per [host.md](host.md).

[wireguard.md](wireguard.md) covers a self-hosted WireGuard deployment in full, including key file permissions and a preshared key on every peer for post-quantum resistance.

## ssh -R (remote forwarding)

`ssh -R 8080:localhost:3000 user@server` is the quickest ad-hoc self-hosted tunnel: it asks the server to forward connections to its own port 8080 back through your SSH session to your `localhost:3000`. Whether that published port is a private convenience or an open door is decided on the server by `GatewayPorts` in `sshd_config`, not by the client.

With the default `GatewayPorts no`, the server binds the forwarded port to loopback, so only the server itself reaches it and nothing is exposed to the network; a client that asks for a public bind, as in `ssh -R '*:8080:localhost:3000' ...`, is quietly overridden back to loopback. `GatewayPorts yes` forces a wildcard bind on every interface regardless of what the client requests. `clientspecified` instead honours the bind address in the request, so under it that same `ssh -R '*:8080:localhost:3000' ...` opens all interfaces while `ssh -R '127.0.0.1:8080:localhost:3000' ...` stays on loopback. SSH authenticates the tunnel session itself, but adds nothing for callers reaching the forwarded port: once that port is on a public interface, if `localhost:3000` has no login of its own, anyone who reaches `server:8080` has it.

To publish such an app, do not widen `GatewayPorts`. Leave it `no` so the forward stays on the server's loopback, and run a reverse proxy on the server that reads `localhost:8080` and exposes only an authenticated TLS listener ([caddy.md](caddy.md), [nginx.md](nginx.md)); the forwarded port itself never faces the network. Setting `GatewayPorts yes` would put port 8080 straight onto the public interface, in front of that proxy rather than behind it. For a persistent tunnel, run the `ssh -R` under `autossh` so it reconnects, and give the login its own key on a restricted account.

## Verify

REASONED: following block; the cited frp authentication, WireGuard quickstart/Cryptokey Routing, Ubuntu Noble ufw source, nftables and OpenSSH documentation defines the checks below. The authoring environment cannot provision paired tunnel hosts or privileged network/firewall control; the guide records no live run. The checks span hosts and frpc runs in the foreground, so each step is its own block with its own exit status: paste each whole on the host it names. Each block other than the preshared-key check exits 0 when it leaves its output for you to judge against its comments, and 3 when a command whose failure it can recognize fails; the paragraph before each block says which. The frp block also refuses with status 2 when frpc is not installed, and the two listener inventories refuse with status 2 when `ss` is not installed, which in the WireGuard and firewall block holds only while no other read failed. The frp block records 3 when sed cannot generate a changed config from `frpc.toml`, and otherwise exits 0, leaving the frpc logs for you to judge. The preshared-key check records its provenance below. No earlier run of the other blocks is recorded. Their form before the WireGuard and counter blocks gained `command -v` checks for sudo, `wg` and `nft` is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes. No run of those three blocks with the new checks is recorded here. The form without the checks is also covered by stub runs of each block's passing and failing cases, made before #1580 added `env WG_HIDE_KEYS=always WG_COLOR_MODE=never` to the WireGuard read, with `ss` passing, failing and missing, under an inherited `readonly`, `declare -i` and `set -e`. Run this first block on the frp client, from the directory holding `frpc.toml`.

```bash
(                              # a subshell, so the exits below end only this step
  set +e                       # errexit off here, so an expected login failure does not end the step
  trap ':' INT                 # Ctrl-C then stops only the frpc in the foreground, and the step goes on to the next command
  command -v frpc >/dev/null || { echo "frpc is not installed here; not testing"; exit 2; }
  set -- 0                     # this step's status: 3 if a sed below fails, otherwise 0, because you judge the frpc logs
  # frp positive control: with the correct auth.token, frpc logs 'login to server success' (proving
  # reachability and a valid token). frpc then stays in the FOREGROUND; stop it with Ctrl-C to go on to the
  # next command. This exercises token auth only; auth.token has no effect under auth.method = "oidc".
  frpc -c frpc.toml              # expect a 'login to server success, get run id ...' log line
  # negative control: the same config with ONLY the token changed must fail LOGIN for an authentication
  # reason. The exact text is version-dependent, so key on the token/auth reason and the ABSENCE of a
  # 'login to server success', not a literal string; a config-load, DNS, TLS, or connection error does NOT count
  if sed 's/^auth\.token[[:space:]]*=.*/auth.token = "WRONG_VALUE"/' frpc.toml > frpc-wrongtoken.toml; then
    frpc -c frpc-wrongtoken.toml   # expect a token-auth failure (e.g. 'token in login doesn't match token from configuration'), no run id
  else
    echo "sed exit $?: frpc-wrongtoken.toml could not be generated from frpc.toml; inconclusive"; set -- 3
  fi
  # open-door check: a server whose auth.token is absent or empty accepts an empty token, so confirm your
  # frps also REJECTS an empty-token client; a successful login here means your server has no token set
  if sed 's/^auth\.token[[:space:]]*=.*/auth.token = ""/' frpc.toml > frpc-emptytoken.toml; then
    frpc -c frpc-emptytoken.toml   # expect the same login failure
  else
    echo "sed exit $?: frpc-emptytoken.toml could not be generated from frpc.toml; inconclusive"; set -- 3
  fi
  echo "block exit $1; the frpc logs above are not classified, so judge them against the comments yourself"
  exit "$1"
)
```

REASONED: following block; the WireGuard, UDP listener and firewall reads follow the cited WireGuard quickstart and wg(8) manual, iproute2 manuals, Linux source, Ubuntu Noble ufw manual and source, and nftables manual; no WireGuard host or privileged firewall control is available here. Run it on the host you are checking. It exits 3 when a read fails, 2 when `sudo`, `wg` or `ss` is not installed and no read failed, and otherwise 0. A missing `sudo` or `wg` skips the `wg show` read, and a missing `sudo` also skips the ufw and nft reads. A host that does not run ufw records 3 for the ufw reads, because the block does not tell a missing ufw from a failed read; read the nft ruleset there instead. Per the guide's cited sudo sudoers manual, secure_path entry, where sudoers sets `secure_path`, sudo runs `env` with that path, so `env` looks `wg` up there instead of in your PATH; this guide infers that `env` keeps that path. So the `command -v wg` check can refuse although sudo would find `wg`, or pass and then end with status 3 when sudo cannot run it. If the tool is installed outside your PATH, for example in `/usr/sbin`, run `PATH=$PATH:/usr/sbin:/sbin` and paste the block again.

```bash
(                         # a subshell, so the exit below ends only this step
  set +e                  # errexit off here, so a failed read is reported below instead of ending the step
  set -- 0                # this step's status: 3 (a read failed) outranks 2 (sudo, wg or ss is not installed), which outranks 0, because you judge what it prints
  if { command -v sudo && command -v wg; } >/dev/null; then   # a missing sudo or wg is a refusal, ranked as above; ufw and nft stay unchecked: a host may run only one of them
    sudo env WG_HIDE_KEYS=always WG_COLOR_MODE=never wg show wg0   # needs privilege; private and preshared keys print as (hidden); shows the listen-port (51820) + per-peer state, and a recent 'latest handshake' is the liveness signal. wg show reports CONFIGURATION, so also confirm the interface is running:
    case "$?" in 0) ;; *) echo "sudo wg show wg0 failed; inconclusive"; set -- 3 ;; esac
  else
    echo "sudo and wg must both be installed here; run this on the WireGuard host; not reading the WireGuard configuration"
    case "$1" in 0) set -- 2 ;; esac
  fi
  ip link show wg0          # expect the UP flag in the <...> flags; a WireGuard interface usually shows operational 'state UNKNOWN', which is fine. wg show reporting a port while the interface is administratively down is why this check exists
  case "$?" in 0) ;; *) echo "ip link show wg0 failed; inconclusive"; set -- 3 ;; esac
  if command -v ss >/dev/null; then   # a missing ss is a refusal, ranked as above
    ss -ulnp                # read every UDP listener to spot any OTHER, unexpected service; do not rely on it to confirm WireGuard (the in-kernel socket has no owning process to show under -p, and a real host also lists resolved/mDNS)
    case "$?" in 0) ;; *) echo "ss -ulnp failed; inconclusive"; set -- 3 ;; esac
  else
    echo "ss is not installed here; not listing sockets"
    case "$1" in 0) set -- 2 ;; esac
  fi
  if command -v sudo >/dev/null; then   # a missing sudo is a refusal, ranked as above; ufw and nft stay unchecked, as noted above
    # ufw must be active with a default-deny (or default-reject) incoming policy, or this proves nothing
    # ('inactive' or a default-allow policy would pass it while the port is open). Its status shows
    # ufw-managed rules and defaults, not rules from ufw's rules files:
    sudo ufw status verbose
    case "$?" in 0) ;; *) echo "sudo ufw status verbose failed; inconclusive"; set -- 3 ;; esac
    # Check IPV6 in /etc/default/ufw: yes applies IPv6 rules; no accepts IPv6 only on loopback.
    # Confirm nothing admits UNAUTHORIZED external traffic to the tunneled service beyond the intended
    # tunnel/proxy path, for BOTH IPv4 and IPv6. The pinned manual describes `ufw show raw`
    # as displaying filter, nat, mangle and raw tables using iptables and ip6tables.
    # The pinned backend raw branch lists IPv4 filter, nat, mangle and raw tables,
    # and IPv6 filter, mangle and raw tables, beyond the status view:
    sudo ufw show raw
    case "$?" in 0) ;; *) echo "sudo ufw show raw failed; inconclusive"; set -- 3 ;; esac
    # This guide's reasoning: the iptables/ip6tables report does not replace native nftables inspection.
    # Read the native ruleset, including the forward rule above, separately:
    sudo nft list ruleset
    case "$?" in 0) ;; *) echo "sudo nft list ruleset failed; inconclusive"; set -- 3 ;; esac
  else
    echo "sudo is not installed here; not reading the firewall rules"
    case "$1" in 0) set -- 2 ;; esac
  fi
  echo "block exit $1; the WireGuard, UDP listener and firewall output above is not classified, so judge it against the comments yourself"
  exit "$1"
)
```

REASONED: following block; the pinned wg(8) and show.c explain how the check distinguishes reported preshared-key presence from absence. Bash syntax and ShellCheck 0.11.0 passed. This form was exercised with a stub `wg` under `GNU bash, version 5.3.9(1)-release (x86_64-pc-linux-gnu)`. The awk version banners were `GNU Awk 5.3.2, API 4.0, PMA Avon 8-g1, (GNU MPFR 4.2.2, GNU MP 6.3.0)`, `mawk 1.3.4 20260129` and `BusyBox v1.37.0 (Ubuntu 1:1.37.0-7ubuntu1) multi-call binary.` Each returned 0 for masked rows, 1 for a well-formed peer missing its row, 2 for refusals and 3 for malformed framing or failed reads. No key text appeared in the block's output. The check needs only one local interface with configured peers, not a peer pair or a handshake, but the authoring environment has no privileged network control to create such an interface, so the check has no live result. Paste the whole block in a fresh Bash shell on each tunnel endpoint. If Linux requires elevated privileges, start an authorized root shell in the interface's network namespace first. Substitute your local interface name, such as `wg0`, inside the single quotes. A well-formed peer record with no preshared-key row gives exit 1. Exit 0 means every peer on the named interface reported a masked row, as expected in the fixed configuration. Refused input or a missing tool gives exit 2. The filter recognizes the interface and peer row types that the pinned show.c prints, checks the shape of their values, and requires each row to appear at most once per section in printer order. An unknown, duplicated or misplaced row makes its section unclassifiable. A failed read, zero peers or output that cannot be classified gives exit 3. A malformed interface section, a repeated peer key, a second interface section, an invalid blank-line boundary or an unterminated final row gives exit 3. On a successful, correctly delimited read of the named interface, a clearly missing row takes precedence over ambiguous rows in another peer's record. The check reports fixed messages and writes no files. The raw selector and showconf can emit key values. The [WireGuard protocol page](https://www.wireguard.com/protocol/) specifies an all-zero value when the preshared key is unused. A masked row establishes reported presence only. How an explicitly all-zero key is rendered remains unverified. Confirm matching nonzero keys and their provisioning for both endpoints using [WireGuard step 4](wireguard.md#4-a-preshared-key-on-every-peer-for-post-quantum-resistance).

```bash
(
  set +e +x
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_WIREGUARD_INTERFACE'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "supply exactly one interface name"; exit 2; }
  case "$1" in
    *REPLACE_WITH_*|"") echo "substitute the local interface name"; exit 2 ;;
  esac
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in
    a) ;;
    n) echo "non-ASCII interface refused (punycode, xn--, is for hostnames)"; exit 2 ;;
    *) echo "could not check the interface name in the C locale"; exit 2 ;;
  esac
  if [[ $1 == all || $1 == interfaces || $1 == help || $1 == -* ]] ||
     ! [[ $1 =~ ^([ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_.=+]|[-])+$ ]]; then
    echo "use one literal WireGuard interface name"; exit 2
  fi
  command -v env >/dev/null || { echo "required tool missing: env"; exit 2; }
  command -v wg >/dev/null || { echo "required tool missing: wg"; exit 2; }
  command -v awk >/dev/null || { echo "required tool missing: awk"; exit 2; }

  # $0 in the filter is an awk record. Rows follow show.c pretty_print, each once, in its order.
  # shellcheck disable=SC2016
  (
    command env LC_ALL=C WG_HIDE_KEYS=always WG_COLOR_MODE=never wg show "$1" &&
      printf '%s\n' WG_VERIFY_END
  ) 2>/dev/null |
    command env LC_ALL=C awk -v "iface=$1" '
    function finish_peer() {
      if (!peer) return
      if (odd_peer || !allowed) odd = 1
      else if (!hidden) missing = 1
      peer = 0
    }
    function row(r) {
      if (gap || r <= rank) return 0
      rank = r
      return 1
    }
    BEGIN {
      d = "[[:digit:]]+"
      dot = "[.]"
      v4 = d dot d dot d dot d
      v6 = "[[:digit:]abcdef.]*:[[:digit:]abcdef:.]*"
      net = "(" v4 "|" v6 ")/" d
      t = d " (year|day|hour|minute|second)s?"
      t = t "(, " t ")*"
      b = "(" d " B|" d "[.][[:digit:]][[:digit:]] (KiB|MiB|GiB|TiB))"
      lb = "[[]"
      rb = "]"
      scope = "([[:alnum:]_.=+]|[-])+"
      ep = "^  endpoint: (" v4 "|" lb v6 "(%" scope ")?" rb "):" d "$"
      al = "^  allowed ips: ([(]none[)]|" net "(, " net ")*)$"
      hs = "^  latest handshake: (Now|[(]System clock wound backward; connection problems may ensue[.][)]|" t " ago)$"
      tr = "^  transfer: " b " received, " b " sent$"
      ka = "^  persistent keepalive: every " t "$"
    }
    NR == 1 { if ($0 != "interface: " iface) bad_read = 1; next }
    end_seen { bad_read = 1; next }
    $0 == "WG_VERIFY_END" { end_seen = 1; next }
    /^interface:/ { bad_read = 1; next }
    /^$/ { if (gap) bad_read = 1; gap = 1; next }
    /^peer:/ {
      if (!gap) bad_read = 1
      finish_peer()
      gap = 0
      rank = 1
      hidden = allowed = odd_peer = 0
      seen_peer = 1
      if ($0 !~ "^peer: [ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/]+=$" || length($0) != 50) odd = 1
      else if (keys[$0]++) bad_read = 1
      else { peer = 1; peers++ }
      next
    }
    gap { bad_read = 1; next }
    !seen_peer {
      r = 0
      if ($0 ~ "^  public key: [ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/]+=$" && length($0) == 58) r = 1
      else if ($0 == "  private key: (hidden)") r = 2
      else if ($0 ~ "^  listening port: [123456789][[:digit:]]*$") r = 3
      else if ($0 ~ "^  fwmark: 0x[123456789abcdef][[:digit:]abcdef]*$") r = 4
      if (!r || !row(r)) bad_read = 1
      next
    }
    !peer { odd = 1; next }
    {
      r = 0
      if ($0 == "  preshared key: (hidden)") r = 2
      else if ($0 ~ ep) r = 3
      else if ($0 ~ al) r = 4
      else if ($0 ~ hs) r = 5
      else if ($0 ~ tr) r = 6
      else if ($0 ~ ka) r = 7
      if (!r || !row(r)) odd_peer = 1
      else if (r == 2) hidden = 1
      else if (r == 4) allowed = 1
    }
    END {
      finish_peer()
      if (bad_read || gap || !end_seen || !peers) exit 3
      if (missing) exit (odd ? 11 : 10)
      if (odd) exit 3
    }
  ' 2>/dev/null
  set -- "${PIPESTATUS[@]}"
  [ "$1" -eq 0 ] || { echo "could not read WireGuard state; inconclusive"; exit 3; }
  case "$2" in
    0) echo "pass: every peer reports a masked preshared-key entry"; exit 0 ;;
    10) echo "finding: a peer reports no preshared key"; exit 1 ;;
    11) echo "finding: a peer reports no preshared key; some output could not be classified"; exit 1 ;;
    *) echo "no peers or unrecognized WireGuard output; inconclusive"; exit 3 ;;
  esac
)
```

REASONED: following block; the routing checks follow the cited WireGuard Cryptokey Routing and nftables documentation; no peer or tunnel is available here. Run it on the peer. It exits 3 when the positive control gets no reply and otherwise 0. The forbidden ping's loss is the expected result, and a ping that fails for another reason also exits nonzero, so the block leaves that result for you to read.

```bash
(                         # a subshell, so the exit below ends only this step
  set +e                  # errexit off here, so the expected loss below does not end the step
  set -- 0                # this step's status: 3 if the positive control fails, otherwise 0, because you judge the forbidden ping
  # positive control: from the peer, ping a host reachable ONLY through the tunnel (another peer, or a
  # server-side address in 192.168.88.0/24 that the peer cannot reach on its own LAN), so a success proves
  # WireGuard traversal and server routing rather than a local route
  ping -c1 192.168.88.10
  case "$?" in 0) ;; *) echo "ping -c1 192.168.88.10 failed: the positive control failed; inconclusive"; set -- 3 ;; esac
  # forbidden destination: from the peer, a host the server would otherwise forward to (its own LAN,
  # reachable through the tunnel if not for this rule) but outside 192.168.88.0/24, so a failure here
  # is attributable to the firewall rule rather than to an address that was never routed or never live
  ping -c1 192.168.1.50          # expect 100 percent packet loss (attribution comes from the counter increase below, not this loss on its own)
  echo "block exit $1; the forbidden ping above is not classified, so read its loss yourself"
  exit "$1"
)
```

REASONED: following block; the counter checks follow the cited nftables manual and WireGuard Cryptokey Routing documentation; no WireGuard server or peer is available here. Confirm the drop is THIS rule acting, not a routing gap or a stale count, with the next three blocks, run on the server, the peer and the server in turn. The counter lives on the server and the traffic comes from the peer. It is a confirmation aid, not a rigorous proof: the counter increments on EVERY matching packet, so run it on an otherwise-idle peer. This first block exits 2 before reading when `sudo` or `nft` is not installed. It exits 3 when nft fails, even after printing, or when its output lacks the chain header or the drop rule, which a missing chain, hook or rule and output in another form all cause, so it cannot tell these apart; otherwise it exits 0 and leaves the counter for you to note. Per the guide's cited sudo sudoers manual, secure_path entry, where sudoers sets `secure_path`, sudo looks `nft` up in that path instead of your PATH, so the `command -v nft` check can refuse although sudo would find `nft`, or pass and then end with status 3 when sudo cannot run it. If the tool is installed outside your PATH, for example in `/usr/sbin`, run `PATH=$PATH:/usr/sbin:/sbin` and paste the block again.

```bash
(                         # a subshell, so the exit below ends only this step
  set +e                  # errexit off here, so an unmatched read is reported below instead of ending the step
  set -o pipefail         # a failed nft then fails the read below even after the filter printed lines
  set -- 0                # this step's status: 3 if nft failed or the chain header or drop rule did not match, otherwise 0, because you note the counter
  # 1) On the SERVER, read the rule's packet counter. The chain header must say 'type filter hook forward'
  #    (an unreferenced regular chain gets no traffic) and the filter pins the full match AND the drop verdict
  #    so a same-match accept rule is not read instead; it prints both lines and fails unless both matched:
  { command -v sudo && command -v nft; } >/dev/null || { echo "sudo and nft must both be installed here; run this on the server; not reading"; exit 2; }
  sudo nft list chain inet filter forward | awk '/type filter hook forward/ { print; h = 1 } /iifname "wg0" ip saddr 192.168.88.0\/24 ip daddr != 192.168.88.0\/24 counter .* drop/ { print; r = 1 } END { exit !(h && r) }'
  case "$?" in 0) ;; *) echo "nft failed, or the chain header or drop rule did not match; read any error above; inconclusive"; set -- 3 ;; esac
  echo "block exit $1; the chain header and counter above are not classified, so note the packet count yourself"
  exit "$1"
)
```

REASONED: following block; the forbidden ping for the counter check follows the cited WireGuard Cryptokey Routing documentation; no peer is available here. Run it on the peer. It exits 0 whatever the ping's result, which the counter read in the next block attributes.

```bash
(                         # a subshell, so the exit below ends only this step
  set +e                  # errexit off here, so the expected loss below does not end the step
  # 2) FROM THE PEER, send the forbidden ping (its own AllowedIPs must include 192.168.1.50, or the packet
  #    never leaves for the server to drop):
  ping -c1 192.168.1.50
  echo "block exit 0; the ping above is not classified: the counter read on the server attributes it"
  exit 0
)
```

REASONED: following block; the second counter read follows the cited nftables manual; no WireGuard server is available here. Run it on the server. It exits 2 before reading when `sudo` or `nft` is not installed, 3 when nft fails, even after printing, or when no drop-rule line matches, which it cannot tell apart, and otherwise 0, leaving you to compare the packet count with the first read. Per the guide's cited sudo sudoers manual, secure_path entry, where sudoers sets `secure_path`, sudo looks `nft` up in that path instead of your PATH, so the `command -v nft` check can refuse although sudo would find `nft`, or pass and then end with status 3 when sudo cannot run it. If the tool is installed outside your PATH, for example in `/usr/sbin`, run `PATH=$PATH:/usr/sbin:/sbin` and paste the block again.

```bash
(                         # a subshell, so the exit below ends only this step
  set +e                  # errexit off here, so an unmatched grep is reported below instead of ending the step
  set -o pipefail         # a failed nft then fails the read below even after grep printed the rule line
  set -- 0                # this step's status: 3 if nft failed or no line matched, otherwise 0, because you compare the counter
  # 3) On the SERVER, read the counter again: the packet count must have INCREASED by that ping:
  { command -v sudo && command -v nft; } >/dev/null || { echo "sudo and nft must both be installed here; run this on the server; not reading"; exit 2; }
  sudo nft list chain inet filter forward | grep -E 'iifname "wg0" ip saddr 192.168.88.0/24 ip daddr != 192.168.88.0/24 counter .* drop'
  case "$?" in 0) ;; *) echo "no line matched, or nft failed; read any error above; inconclusive"; set -- 3 ;; esac
  echo "block exit $1; compare this packet count with the first read yourself"
  exit "$1"
)
```

REASONED: following block; the ssh -R check follows the cited OpenSSH sshd_config and ssh manuals and the iproute2 ss manual; no SSH server is available here. Run it on the SSH server. It exits 2 when `ss` is not installed, 3 when `ss` fails and otherwise 0, leaving the listeners for you to judge.

```bash
# ssh -R: on the SERVER, a forwarded port binds 127.0.0.1 (or [::1]) with GatewayPorts no, never 0.0.0.0
(          # a subshell, so the exit below ends only the subshell; its status is this check's alone: 2 if ss is not installed, 3 if ss fails, otherwise 0
  command -v ss >/dev/null || { echo "ss is not installed here; not listing sockets"; exit 2; }
  ss -tlnp ||   # read every listener; 8080: only a loopback address unless you deliberately published it
    { echo "ss -tlnp failed; inconclusive"; exit 3; }
  echo "unclassified observation: read every listener above; 8080 belongs on a loopback address unless you deliberately published it"
  exit 0
)
```

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- frp documentation (setup, server reference) (rolling documentation, checked November 2026): https://gofrp.org/en/docs/
- OpenSSH `sshd_config` (`GatewayPorts` default `no`, `yes` binds all interfaces, `clientspecified`): https://man.openbsd.org/sshd_config#GatewayPorts
- OpenSSH `ssh` (`-R [bind_address:]port:host:hostport` remote forwarding): https://man.openbsd.org/ssh#R
- frp server configuration reference (`bindPort`, `auth.token`, `transport.tls.force`) (rolling documentation, checked November 2026): https://gofrp.org/en/docs/reference/server-configures/
- frp authentication (`auth.token`, `auth.method = "oidc"`) (rolling documentation, checked November 2026): https://gofrp.org/en/docs/features/common/authentication/
- WireGuard quickstart (`wg genkey`, `wg pubkey`, `wg set`, silent-protocol behavior): https://www.wireguard.com/quickstart/
- WireGuard Cryptokey Routing (`AllowedIPs` on send and receive): https://www.wireguard.com/
- WireGuard protocol page: Curve25519 under "Primitives", and the optional preshared key, an all-zero value when not in use, under "Key Exchange and Data Packets": https://www.wireguard.com/protocol/
- wg(8) manual: pretty `show` and raw selectors (lines 39 to 52), `showconf` (54 to 56), optional preshared keys and removal (63 to 73), `PresharedKey` (153 to 156), and colour and key masking (237 to 241) (pinned tag v1.0.20260223, checked December 2026): https://git.zx2c4.com/wireguard-tools/plain/src/man/wg.8?h=v1.0.20260223
- wireguard-tools `show.c`: masking and `(none)` (lines 78 to 92), pretty interface and peer rows (208 to 250), raw preshared-key rows (356 to 362), and named-interface reads (437 to 452) (pinned tag v1.0.20260223, checked December 2026): https://git.zx2c4.com/wireguard-tools/plain/src/show.c?h=v1.0.20260223
- wireguard-tools `showconf.c`: private and preshared key values in configuration output (lines 45 to 56) (pinned tag v1.0.20260223, checked December 2026): https://git.zx2c4.com/wireguard-tools/plain/src/showconf.c?h=v1.0.20260223
- frp TLS (`transport.tls.enable` default from v0.50.0, `transport.tls.force`, cert/key/CA roles) (rolling documentation, checked November 2026): https://gofrp.org/en/docs/features/common/network/network-tls/
- nftables manual (forward/input hooks, verdicts, and rule counters): https://netfilter.org/projects/nftables/manpage.html
- sudo SUDO_1_9_16p2 sudoers manual, secure_path (checked October 2026): https://github.com/sudo-project/sudo/blob/SUDO_1_9_16p2/docs/sudoers.man.in#L5650-L5655
- frps `bindAddr` default `0.0.0.0` and `bindPort` default `7000`, and an empty `proxyBindAddr` takes `bindAddr` (pinned tag v0.72.1, checked December 2026): https://github.com/fatedier/frp/blob/v0.72.1/pkg/config/v1/server.go#L112-L116
- frps TCP proxies listen on `proxyBindAddr` (pinned tag v0.72.1, checked December 2026): https://github.com/fatedier/frp/blob/v0.72.1/server/proxy/tcp.go#L76
- frps UDP proxies listen on `proxyBindAddr` (pinned tag v0.72.1, checked December 2026): https://github.com/fatedier/frp/blob/v0.72.1/server/proxy/udp.go#L92-L97
- frps HTTP and HTTPS vhost listeners bind `proxyBindAddr` (L300 and L333), sharing the main listener only when `bindAddr` equals `proxyBindAddr` (L225-L231) (pinned tag v0.72.1, checked December 2026). Sources for this item (pinned tag v0.72.1): https://github.com/fatedier/frp/blob/v0.72.1/server/service.go#L300-L318, https://github.com/fatedier/frp/blob/v0.72.1/server/service.go#L328-L339 and https://github.com/fatedier/frp/blob/v0.72.1/server/service.go#L225-L231
- frps tcpmux HTTP CONNECT listener binds `proxyBindAddr` at `tcpmuxHTTPConnectPort` (pinned tag v0.72.1, checked December 2026): https://github.com/fatedier/frp/blob/v0.72.1/server/service.go#L191-L192
- frps stcp and sudp proxies register an in-process visitor listener (`server/visitor/visitor.go` L49-L57, `NewInternalListener`), and xtcp registers with the NAT-hole controller (`server/proxy/xtcp.go` L68); none opens a socket (pinned tag v0.72.1, checked December 2026). Sources for this item (pinned tag v0.72.1, 1 of 2): https://github.com/fatedier/frp/blob/v0.72.1/server/visitor/visitor.go#L49-L57, https://github.com/fatedier/frp/blob/v0.72.1/server/proxy/stcp.go#L43-L46, https://github.com/fatedier/frp/blob/v0.72.1/server/proxy/sudp.go#L43-L46 and https://github.com/fatedier/frp/blob/v0.72.1/server/proxy/proxy.go#L202-L215. Sources for this item (pinned tag v0.72.1, 2 of 2): https://github.com/fatedier/frp/blob/v0.72.1/pkg/util/net/listener.go#L25-L37, https://github.com/fatedier/frp/blob/v0.72.1/server/proxy/xtcp.go#L68 and https://github.com/fatedier/frp/blob/v0.72.1/pkg/nathole/controller.go#L135-L149
- autossh SSH monitoring and restart (pinned commit 90a8c2f0129f6fe19ec26c7d0fdbab4bb468f476, checked October 2026): https://github.com/Autossh/autossh/blob/90a8c2f0129f6fe19ec26c7d0fdbab4bb468f476/README#L25-L26
- Ubuntu Noble ufw manual, status verbose, show raw and IPv4/IPv6 rule visibility (rolling documentation, checked October 2026): https://manpages.ubuntu.com/manpages/noble/man8/ufw.8.html
- Ubuntu Noble ufw manual, status and status verbose (pinned commit 4992be7722389108d5f2ebb5ca221b228f0c68b1, lines 70-93, checked October 2026): https://git.launchpad.net/ubuntu/+source/ufw/tree/doc/ufw.8?id=4992be7722389108d5f2ebb5ca221b228f0c68b1#n70
- Ubuntu Noble ufw manual, status limitations and show raw tables (pinned commit 4992be7722389108d5f2ebb5ca221b228f0c68b1, lines 532-541, checked October 2026): https://git.launchpad.net/ubuntu/+source/ufw/tree/doc/ufw.8?id=4992be7722389108d5f2ebb5ca221b228f0c68b1#n532
- Ubuntu Noble ufw manual, IPv6 configuration and rule display (pinned commit 4992be7722389108d5f2ebb5ca221b228f0c68b1, lines 546-554, checked October 2026): https://git.launchpad.net/ubuntu/+source/ufw/tree/doc/ufw.8?id=4992be7722389108d5f2ebb5ca221b228f0c68b1#n546
- Ubuntu Noble ufw default IPv6 setting (pinned commit 4992be7722389108d5f2ebb5ca221b228f0c68b1, lines 4-7, checked October 2026): https://git.launchpad.net/ubuntu/+source/ufw/tree/conf/ufw.defaults?id=4992be7722389108d5f2ebb5ca221b228f0c68b1#n4
- Ubuntu Noble ufw defaults path and IPv6 setting (pinned commit 4992be7722389108d5f2ebb5ca221b228f0c68b1, lines 1-7, checked October 2026): https://git.launchpad.net/ubuntu/+source/ufw/tree/conf/ufw.defaults?id=4992be7722389108d5f2ebb5ca221b228f0c68b1#n1
- Ubuntu Noble ufw iptables backend, raw report IPv4/IPv6 table enumeration (pinned commit 4992be7722389108d5f2ebb5ca221b228f0c68b1, lines 169-260, checked October 2026): https://git.launchpad.net/ubuntu/+source/ufw/tree/src/backend_iptables.py?id=4992be7722389108d5f2ebb5ca221b228f0c68b1#n169
- Ubuntu Noble ufw iptables backend, verbose status default policies (pinned commit 4992be7722389108d5f2ebb5ca221b228f0c68b1, lines 475-487, checked October 2026): https://git.launchpad.net/ubuntu/+source/ufw/tree/src/backend_iptables.py?id=4992be7722389108d5f2ebb5ca221b228f0c68b1#n475
- iproute2 ip-link manual, "ip link show - display device attributes"; the device name "specifies the network device to show." (pinned tag v6.12.0, checked October 2026): https://raw.githubusercontent.com/iproute2/iproute2/v6.12.0/man/man8/ip-link.8.in
- Linux administrative IFF_UP flag (pinned tag v6.8, checked October 2026): https://github.com/torvalds/linux/blob/v6.8/Documentation/networking/operstates.rst#L39-L40
- Linux operational UNKNOWN state (pinned tag v6.8, checked October 2026): https://github.com/torvalds/linux/blob/v6.8/Documentation/networking/operstates.rst#L58-L61
- iproute2 ss manual, UDP/TCP listeners (`-l`: "Display only listening sockets"), numeric output (`-n`: "Do not try to resolve service names.") and process display (`-p`: "Show process using socket.") (pinned tag v6.12.0, checked October 2026): https://raw.githubusercontent.com/iproute2/iproute2/v6.12.0/man/man8/ss.8
- Linux WireGuard UDP socket creation (pinned tag v6.8, checked October 2026): https://github.com/torvalds/linux/blob/v6.8/drivers/net/wireguard/socket.c#L387-L393
- Linux UDP tunnel kernel socket creation (pinned tag v6.8, checked October 2026): https://github.com/torvalds/linux/blob/v6.8/net/ipv4/udp_tunnel_core.c#L17-L19
- frps OIDC verifier sets `SkipClientIDCheck` when `Audience` is empty (pinned tag v0.72.1, checked December 2026): https://github.com/fatedier/frp/blob/v0.72.1/pkg/auth/oidc.go#L281-L287
- frps optional token field and default token method (pinned tag v0.72.1, checked December 2026): https://github.com/fatedier/frp/blob/v0.72.1/pkg/config/v1/server.go#L130-L141
- frps login auth-key comparison (pinned tag v0.72.1, checked December 2026; empty-token acceptance is REASONED with the configuration and key derivation): https://github.com/fatedier/frp/blob/v0.72.1/pkg/auth/token.go#L64-L69
- frp auth-key derivation from token and timestamp (pinned tag v0.72.1, checked December 2026; predictable empty-token keys are REASONED from this implementation): https://github.com/fatedier/frp/blob/v0.72.1/pkg/util/util/util.go#L50-L56
- go-oidc ID token verifier, no audience check when `SkipClientIDCheck` is set, otherwise a nonempty `ClientID` that the token's audience must contain (pinned tag v3.22.0, checked December 2026): https://github.com/coreos/go-oidc/blob/v3.22.0/oidc/verify.go#L248-L257
- frp compare diff from v0.71.0 to v0.72.0: its `go.mod` hunk moves `github.com/coreos/go-oidc/v3` from v3.18.0 to v3.21.0, and its `client/connector.go` (L111-L117, L198-L203) and `pkg/transport/tls.go` (L182-L185, L188-L189, L194-L195) hunks show `trustedCaFile` settings, not the handshake (tags v0.71.0 and v0.72.0, checked November 2026): https://github.com/fatedier/frp/compare/v0.71.0...v0.72.0
- frp `go.mod` requirement of `github.com/coreos/go-oidc/v3` at v3.22.0 (pinned tag v0.72.1, checked December 2026): https://github.com/fatedier/frp/blob/v0.72.1/go.mod#L7
- frpc `transport.tls.useSystemCa` field and its comment: verification using system CAs, supported only in frpc's `transport.tls`, and no verification with neither trust source (pinned tag v0.72.1, checked December 2026): https://github.com/fatedier/frp/blob/v0.72.1/pkg/config/v1/common.go#L102-L105
- frp OIDC auth setter (`NewOidcAuthSetter`, taking `AuthOIDCClientConfig`) builds a `golang.org/x/oauth2/clientcredentials` configuration from the client ID, client secret, scope and token endpoint URL (pinned tag v0.72.1, checked December 2026): https://github.com/fatedier/frp/blob/v0.72.1/pkg/auth/oidc.go#L132-L152
- frpc QUIC path: with `transport.tls.enable` false, `NewClientTLSConfig("", "", "", sn)` builds the TLS configuration for the QUIC dial and passes no `trustedCaFile` (pinned tag v0.72.1, checked December 2026): https://github.com/fatedier/frp/blob/v0.72.1/client/connector.go#L103-L134
- frp `NewClientTLSConfig` calls `NewClientTLSConfigWithSystemCA` with `useSystemCa` false, which calls `newClientTLSConfig`, whose switch sets `InsecureSkipVerify` to true when neither `caPath` nor `useSystemCa` is set (pinned tag v0.72.1, checked December 2026): https://github.com/fatedier/frp/blob/v0.72.1/pkg/transport/tls.go#L134-L198


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- frps: frps source (v0.72.1)
- frpc: frpc source (v0.72.1)
- frp-compare: frp compare diff (v0.71.0...v0.72.0)
- frp-compare-patch: frp go.mod (v0.72.1)
- tls-min: frp TLS default minimum (v0.50.0)
- frp: frp documentation (unknown)
- go-oidc: go-oidc source (v3.22.0)
- wg: WireGuard (unknown)
- wg-tools: wireguard-tools manual and source (v1.0.20260223)
- ssh: OpenSSH (unknown)
- autossh-source: autossh source (90a8c2f0129f6fe19ec26c7d0fdbab4bb468f476)
- nft: nftables (unknown)
- ufw-docs: Ubuntu Noble ufw manual (unknown)
- ufw-source: Ubuntu Noble ufw source (4992be7722389108d5f2ebb5ca221b228f0c68b1)
- linux-source: Linux source (v6.8)
- iproute2-docs: iproute2 manuals (v6.12.0)

Claims (full source mapping in the JSON block below):

- frps-port (REASONED; frps): frps bindPort defaults to 7000.
- frp-token (REASONED; frp, frps): Token authentication is the default. Guide advice: set the same long random auth.token on frps and every frpc.
- frp-empty (REASONED; frp, frps): Omitted auth defaults to an empty token and accepts empty-token clients. Guide advice: configure token or OIDC before exposure.
- frp-oidc (REASONED; frp, frps, frpc, frp-compare, frp-compare-patch, go-oidc): auth.method=oidc uses Client Credentials Grant for frpc-to-frps authentication. Guide advice: set issuer and nonempty audience. An empty audience sets SkipClientIDCheck, under which go-oidc v3.22.0 performs no audience check.
- proxy-bind (REASONED; frps): proxyBindAddr defaults to bindAddr, whose default is 0.0.0.0.
- proxy-tcp (REASONED; frps): Registered TCP proxies listen on proxyBindAddr.
- proxy-udp (REASONED; frps): Registered UDP proxies listen on proxyBindAddr.
- proxy-http (REASONED; frps): HTTP and HTTPS proxy listeners bind proxyBindAddr.
- proxy-tcpmux (REASONED; frps): tcpmux proxies listen on proxyBindAddr.
- proxy-visitors (REASONED; frps): stcp, sudp and xtcp open no listener of their own on frps.
- service-auth (REASONED; frp, frps): frp token/OIDC authenticates tunnel clients, not service callers. Guide advice: add app auth or a loopback authenticated TLS proxy.
- tls-default (REASONED; tls-min): transport.tls.enable defaults true from v0.50.0, encrypting frpc-to-frps traffic.
- tls-verify (REASONED; frp, frpc, frp-compare): frpc does not verify frps certificates by default; configure server certFile/keyFile and client trustedCaFile, which this guide reads as making frpc verify the server. With transport.protocol quic, keep transport.tls.enable true: frpc v0.72.1 passes trustedCaFile and useSystemCa to its QUIC dial only while it is true.
- tls-force (REASONED; frp): Set server transport.tls.force=true to reject clients that do not negotiate TLS.
- tls-system-ca (REASONED; frpc, frp-compare): frp v0.72.0 adds the frpc setting transport.tls.useSystemCa for verification against system CAs; its source comment says frpc skips verification when neither it nor trustedCaFile is set.
- tls-quic-no-ca (REASONED; frpc, frp-compare): With transport.protocol quic and transport.tls.enable false, frpc v0.72.1 builds its QUIC dial's TLS configuration with NewClientTLSConfig("", "", "", sn), so transport.tls.trustedCaFile is not passed; NewClientTLSConfig passes useSystemCa as false, so with neither trust source InsecureSkipVerify is set to true.
- frp-docs-release (REASONED; frp): The cited gofrp.org pages, as served on 2026-11-05, do not say which frp release they describe and show Last modified October 21, 2026; whether they describe v0.72.0 is not established.
- wg-keys (REASONED; wg): WireGuard uses per-peer key pairs, not passwords; generate under umask 077 and share only public keys.
- wg-endpoint (REASONED; wg, wg-tools): wg set configures wg0 listen-port 51820, private key, peer public key, AllowedIPs and UDP endpoint 203.0.113.10:51820. It passes no preshared key, which wg(8) marks optional, so a peer it adds uses classical Curve25519 alone, the exposed state for post-quantum confidentiality.
- wg-send (REASONED; wg): AllowedIPs selects the sending peer by destination; scope to the peer subnet, using 0.0.0.0/0 only for a full-tunnel gateway.
- wg-receive (REASONED; wg, nft): Receiving AllowedIPs checks the decrypted source address, not allowed destinations; enforce destination limits with a server firewall.
- wg-forward (REASONED; wg, nft): The nftables drop matches the peer's whole allowed source prefix and destinations outside its permitted subnet.
- nft-hook (REASONED; nft): Guide advice: use a forward base chain with IP forwarding enabled. Append order matters because earlier accepts short-circuit the drop.
- nft-input (REASONED; nft): Forward rules do not restrict services on the server itself; those need input rules.
- nft-ipv6 (REASONED; nft): The example matches IPv4 only; IPv6 AllowedIPs needs corresponding ip6 source/destination rules.
- wg-port (REASONED; wg): WireGuard is normally silent when idle; open only its configured UDP ListenPort and keep other inbound services closed.
- ssh-map (REASONED; ssh): ssh -R 8080:localhost:3000 forwards server port 8080 to the client's localhost:3000.
- ssh-no (REASONED; ssh): GatewayPorts defaults no: loopback-only remote forwarding overrides a requested wildcard bind.
- ssh-yes (REASONED; ssh): GatewayPorts yes forces wildcard listening regardless of the requested bind.
- ssh-client (REASONED; ssh): GatewayPorts clientspecified honours requested wildcard or loopback binding.
- ssh-auth (REASONED; ssh): SSH authenticates the tunnel, not callers. Guide advice: retain GatewayPorts no and front localhost:8080 with authenticated TLS.
- ssh-persist (REASONED; ssh, autossh-source): Guide advice: use autossh for reconnection and a dedicated key on a restricted account for persistent forwarding.
- verify-token (REASONED; frp, frps): Guide advice: correct token must log login success; changed and empty tokens must fail authentication, not configuration, DNS, TLS or transport. Guide advice: stop each foreground client.
- verify-wg (REASONED; wg, wg-tools, iproute2-docs, linux-source): wg show needs privilege; inspect handshake and listen-port, then ip link UP because configuration alone does not prove a running interface.
- verify-firewall (REASONED; wg, nft, ufw-docs, iproute2-docs, linux-source, ufw-source): Inspect all UDP listeners and active default-deny/reject IPv4/IPv6 firewall policy; ufw status verbose shows ufw-managed rules and defaults but omits rules from ufw's rules files. Check IPV6 in /etc/default/ufw. The pinned manual describes ufw show raw as displaying filter, nat, mangle and raw tables using iptables and ip6tables; the pinned backend raw branch lists IPv4 filter, nat, mangle and raw tables and IPv6 filter, mangle and raw tables. Confirm nothing admits unauthorized external traffic to the tunneled service beyond the intended tunnel or proxy path, for both IPv4 and IPv6. This guide's reasoning is that ufw's view does not replace native nftables inspection.
- verify-wg-psk (REASONED; wg, wg-tools): The WireGuard protocol uses an all-zero value when the preshared key is unused. With wireguard-tools v1.0.20260223, a well-formed peer record with no preshared-key row is reported as missing a preshared key. A pass means all peers report masked rows. The check leaves all-zero display, key matching and provisioning unverified.
- verify-route (REASONED; wg, nft): An allowed ping must traverse WireGuard, not a local route; forbidden-destination loss alone does not identify the firewall cause.
- verify-counter (REASONED; wg, nft): Read the server's full-match drop counter before/after the peer's routed forbidden ping; increases aid attribution only on an otherwise-idle peer.
- verify-ssh (REASONED; ssh, iproute2-docs): On the SSH server, ss must show forwarded 8080 only on loopback with GatewayPorts no.

````json
{
  "schema": 1,
  "checked": "2026-11-05",
  "documentation_checked": "2026-09",
  "body_sha256": "028ba9dfbaf145922b6d65067015534ffc9e5b4db7a5f3065e0c415dec527d31",
  "components": {
    "frps": {
      "name": "frps source",
      "basis": "v0.72.1",
      "sources": {
        "sadb65f5b5500": "https://github.com/fatedier/frp/blob/v0.72.1/pkg/config/v1/server.go#L112-L116",
        "sb95704964281": "https://github.com/fatedier/frp/blob/v0.72.1/server/proxy/tcp.go#L76",
        "s332d781872b4": "https://github.com/fatedier/frp/blob/v0.72.1/server/service.go#L191-L192",
        "sd6cd148a2e33": "https://github.com/fatedier/frp/blob/v0.72.1/server/visitor/visitor.go#L49-L57",
        "s23d321fb06ae": "https://github.com/fatedier/frp/blob/v0.72.1/server/proxy/udp.go#L92-L97",
        "s1650312b3738": "https://github.com/fatedier/frp/blob/v0.72.1/server/service.go#L300-L318",
        "s28b9d3ebd568": "https://github.com/fatedier/frp/blob/v0.72.1/server/service.go#L328-L339",
        "scc72ef893d35": "https://github.com/fatedier/frp/blob/v0.72.1/server/service.go#L225-L231",
        "s0704369ef06d": "https://github.com/fatedier/frp/blob/v0.72.1/server/proxy/stcp.go#L43-L46",
        "s6a64b698f83c": "https://github.com/fatedier/frp/blob/v0.72.1/server/proxy/sudp.go#L43-L46",
        "s6b02e1f10b5a": "https://github.com/fatedier/frp/blob/v0.72.1/server/proxy/proxy.go#L202-L215",
        "sd36f23009307": "https://github.com/fatedier/frp/blob/v0.72.1/pkg/util/net/listener.go#L25-L37",
        "s58ec6e452181": "https://github.com/fatedier/frp/blob/v0.72.1/server/proxy/xtcp.go#L68",
        "sb6f8f015e519": "https://github.com/fatedier/frp/blob/v0.72.1/pkg/nathole/controller.go#L135-L149",
        "s6e2dac24f462": "https://github.com/fatedier/frp/blob/v0.72.1/pkg/auth/oidc.go#L281-L287",
        "sc5574da34e8f": "https://github.com/fatedier/frp/blob/v0.72.1/pkg/config/v1/server.go#L130-L141",
        "s4668cff15092": "https://github.com/fatedier/frp/blob/v0.72.1/pkg/auth/token.go#L64-L69",
        "s8c43a01de1fe": "https://github.com/fatedier/frp/blob/v0.72.1/pkg/util/util/util.go#L50-L56"
      }
    },
    "frpc": {
      "name": "frpc source",
      "basis": "v0.72.1",
      "sources": {
        "sbedf90d6caa9": "https://github.com/fatedier/frp/blob/v0.72.1/pkg/auth/oidc.go#L132-L152",
        "s1dcf4f0316dd": "https://github.com/fatedier/frp/blob/v0.72.1/pkg/config/v1/common.go#L102-L105",
        "s6e519870e4fa": "https://github.com/fatedier/frp/blob/v0.72.1/client/connector.go#L103-L134",
        "s940f2df5ee54": "https://github.com/fatedier/frp/blob/v0.72.1/pkg/transport/tls.go#L134-L198"
      }
    },
    "frp-compare": {
      "name": "frp compare diff",
      "basis": "v0.71.0...v0.72.0",
      "sources": {
        "sd31f2e5a7705": "https://github.com/fatedier/frp/compare/v0.71.0...v0.72.0"
      }
    },
    "frp-compare-patch": {
      "name": "frp go.mod",
      "basis": "v0.72.1",
      "sources": {
        "s2a16f59fefa4": "https://github.com/fatedier/frp/blob/v0.72.1/go.mod#L7"
      }
    },
    "tls-min": {
      "name": "frp TLS default minimum",
      "basis": "v0.50.0",
      "sources": {
        "sdd126f42c07d": "https://gofrp.org/en/docs/features/common/network/network-tls/"
      }
    },
    "frp": {
      "name": "frp documentation",
      "basis": "unknown",
      "sources": {
        "s7800b0cbd057": "https://gofrp.org/en/docs/",
        "seaee50f5c2ba": "https://gofrp.org/en/docs/reference/server-configures/",
        "s7479bbde986d": "https://gofrp.org/en/docs/features/common/authentication/",
        "sdd126f42c07d": "https://gofrp.org/en/docs/features/common/network/network-tls/"
      }
    },
    "go-oidc": {
      "name": "go-oidc source",
      "basis": "v3.22.0",
      "sources": {
        "s401a361d7a5c": "https://github.com/coreos/go-oidc/blob/v3.22.0/oidc/verify.go#L248-L257"
      }
    },
    "wg": {
      "name": "WireGuard",
      "basis": "unknown",
      "sources": {
        "s421e40653af4": "https://www.wireguard.com/protocol/",
        "sd41c4b487466": "https://www.wireguard.com/quickstart/",
        "sf75d6938d30e": "https://www.wireguard.com/"
      }
    },
    "wg-tools": {
      "name": "wireguard-tools manual and source",
      "basis": "v1.0.20260223",
      "sources": {
        "s10ebc2b36fba": "https://git.zx2c4.com/wireguard-tools/plain/src/man/wg.8?h=v1.0.20260223",
        "s063e5416f564": "https://git.zx2c4.com/wireguard-tools/plain/src/show.c?h=v1.0.20260223",
        "s0fd8cf9f08cf": "https://git.zx2c4.com/wireguard-tools/plain/src/showconf.c?h=v1.0.20260223"
      }
    },
    "ssh": {
      "name": "OpenSSH",
      "basis": "unknown",
      "sources": {
        "s0fdb398555df": "https://man.openbsd.org/sshd_config#GatewayPorts",
        "s1f80cf6ae7f5": "https://man.openbsd.org/ssh#R"
      }
    },
    "autossh-source": {
      "name": "autossh source",
      "basis": "90a8c2f0129f6fe19ec26c7d0fdbab4bb468f476",
      "sources": {
        "s6398847a2896": "https://github.com/Autossh/autossh/blob/90a8c2f0129f6fe19ec26c7d0fdbab4bb468f476/README#L25-L26"
      }
    },
    "nft": {
      "name": "nftables",
      "basis": "unknown",
      "sources": {
        "s0defde7f202b": "https://netfilter.org/projects/nftables/manpage.html"
      }
    },
    "ufw-docs": {
      "name": "Ubuntu Noble ufw manual",
      "basis": "unknown",
      "sources": {
        "scff3a017f30b": "https://manpages.ubuntu.com/manpages/noble/man8/ufw.8.html"
      }
    },
    "ufw-source": {
      "name": "Ubuntu Noble ufw source",
      "basis": "4992be7722389108d5f2ebb5ca221b228f0c68b1",
      "sources": {
        "sa61919e3296d": "https://git.launchpad.net/ubuntu/+source/ufw/tree/doc/ufw.8?id=4992be7722389108d5f2ebb5ca221b228f0c68b1#n70",
        "sf5e201b3987a": "https://git.launchpad.net/ubuntu/+source/ufw/tree/doc/ufw.8?id=4992be7722389108d5f2ebb5ca221b228f0c68b1#n532",
        "s0b0f73700e57": "https://git.launchpad.net/ubuntu/+source/ufw/tree/doc/ufw.8?id=4992be7722389108d5f2ebb5ca221b228f0c68b1#n546",
        "s6161b0ad44f0": "https://git.launchpad.net/ubuntu/+source/ufw/tree/conf/ufw.defaults?id=4992be7722389108d5f2ebb5ca221b228f0c68b1#n4",
        "s4470c8632bc7": "https://git.launchpad.net/ubuntu/+source/ufw/tree/conf/ufw.defaults?id=4992be7722389108d5f2ebb5ca221b228f0c68b1#n1",
        "s1fe29ea7aa5f": "https://git.launchpad.net/ubuntu/+source/ufw/tree/src/backend_iptables.py?id=4992be7722389108d5f2ebb5ca221b228f0c68b1#n169",
        "s0dacc2148041": "https://git.launchpad.net/ubuntu/+source/ufw/tree/src/backend_iptables.py?id=4992be7722389108d5f2ebb5ca221b228f0c68b1#n475"
      }
    },
    "linux-source": {
      "name": "Linux source",
      "basis": "v6.8",
      "sources": {
        "sc7cb2448145d": "https://github.com/torvalds/linux/blob/v6.8/Documentation/networking/operstates.rst#L39-L40",
        "sdfc1a2d0c3cc": "https://github.com/torvalds/linux/blob/v6.8/Documentation/networking/operstates.rst#L58-L61",
        "scd9d50cf72b7": "https://github.com/torvalds/linux/blob/v6.8/drivers/net/wireguard/socket.c#L387-L393",
        "sb02ea8702b2a": "https://github.com/torvalds/linux/blob/v6.8/net/ipv4/udp_tunnel_core.c#L17-L19"
      }
    },
    "iproute2-docs": {
      "name": "iproute2 manuals",
      "basis": "v6.12.0",
      "sources": {
        "s8aa0d96d25e7": "https://raw.githubusercontent.com/iproute2/iproute2/v6.12.0/man/man8/ip-link.8.in",
        "s5d50117b1a36": "https://raw.githubusercontent.com/iproute2/iproute2/v6.12.0/man/man8/ss.8"
      }
    }
  },
  "claims": {
    "frps-port": {"text": "frps bindPort defaults to 7000.", "components": ["frps"], "sources": ["frps:sadb65f5b5500"], "status": "REASONED"},
    "frp-token": {"text": "Token authentication is the default. Guide advice: set the same long random auth.token on frps and every frpc.", "components": ["frp", "frps"], "sources": ["frp:seaee50f5c2ba", "frp:s7479bbde986d", "frps:sc5574da34e8f", "frps:s4668cff15092"], "status": "REASONED"},
    "frp-empty": {"text": "Omitted auth defaults to an empty token and accepts empty-token clients. Guide advice: configure token or OIDC before exposure.", "components": ["frp", "frps"], "sources": ["frp:seaee50f5c2ba", "frp:s7479bbde986d", "frps:sc5574da34e8f", "frps:s4668cff15092", "frps:s8c43a01de1fe"], "status": "REASONED"},
    "frp-oidc": {"text": "auth.method=oidc uses Client Credentials Grant for frpc-to-frps authentication. Guide advice: set issuer and nonempty audience. An empty audience sets SkipClientIDCheck, under which go-oidc v3.22.0 performs no audience check.", "components": ["frp", "frps", "frpc", "frp-compare", "frp-compare-patch", "go-oidc"], "sources": ["frp:s7479bbde986d", "frps:s6e2dac24f462", "frp-compare:sd31f2e5a7705", "frp-compare-patch:s2a16f59fefa4", "frpc:sbedf90d6caa9", "go-oidc:s401a361d7a5c"], "status": "REASONED"},
    "proxy-bind": {"text": "proxyBindAddr defaults to bindAddr, whose default is 0.0.0.0.", "components": ["frps"], "sources": ["frps:sadb65f5b5500"], "status": "REASONED"},
    "proxy-tcp": {"text": "Registered TCP proxies listen on proxyBindAddr.", "components": ["frps"], "sources": ["frps:sb95704964281"], "status": "REASONED"},
    "proxy-udp": {"text": "Registered UDP proxies listen on proxyBindAddr.", "components": ["frps"], "sources": ["frps:s23d321fb06ae"], "status": "REASONED"},
    "proxy-http": {"text": "HTTP and HTTPS proxy listeners bind proxyBindAddr.", "components": ["frps"], "sources": ["frps:s1650312b3738", "frps:s28b9d3ebd568", "frps:scc72ef893d35"], "status": "REASONED"},
    "proxy-tcpmux": {"text": "tcpmux proxies listen on proxyBindAddr.", "components": ["frps"], "sources": ["frps:s332d781872b4"], "status": "REASONED"},
    "proxy-visitors": {"text": "stcp, sudp and xtcp open no listener of their own on frps.", "components": ["frps"], "sources": ["frps:sd6cd148a2e33", "frps:s0704369ef06d", "frps:s6a64b698f83c", "frps:s6b02e1f10b5a", "frps:sd36f23009307", "frps:s58ec6e452181", "frps:sb6f8f015e519"], "status": "REASONED"},
    "service-auth": {"text": "frp token/OIDC authenticates tunnel clients, not service callers. Guide advice: add app auth or a loopback authenticated TLS proxy.", "components": ["frp", "frps"], "sources": ["frp:s7479bbde986d", "frps:sb95704964281", "frps:s23d321fb06ae", "frps:s1650312b3738", "frps:s332d781872b4"], "status": "REASONED"},
    "tls-default": {"text": "transport.tls.enable defaults true from v0.50.0, encrypting frpc-to-frps traffic.", "components": ["tls-min"], "sources": ["tls-min:sdd126f42c07d"], "status": "REASONED"},
    "tls-verify": {"text": "frpc does not verify frps certificates by default; configure server certFile/keyFile and client trustedCaFile, which this guide reads as making frpc verify the server. With transport.protocol quic, keep transport.tls.enable true: frpc v0.72.1 passes trustedCaFile and useSystemCa to its QUIC dial only while it is true.", "components": ["frp", "frpc", "frp-compare"], "sources": ["frp:sdd126f42c07d", "frpc:s6e519870e4fa", "frp-compare:sd31f2e5a7705"], "status": "REASONED"},
    "tls-force": {"text": "Set server transport.tls.force=true to reject clients that do not negotiate TLS.", "components": ["frp"], "sources": ["frp:seaee50f5c2ba", "frp:sdd126f42c07d"], "status": "REASONED"},
    "tls-system-ca": {"text": "frp v0.72.0 adds the frpc setting transport.tls.useSystemCa for verification against system CAs; its source comment says frpc skips verification when neither it nor trustedCaFile is set.", "components": ["frpc", "frp-compare"], "sources": ["frpc:s1dcf4f0316dd", "frp-compare:sd31f2e5a7705"], "status": "REASONED"},
    "tls-quic-no-ca": {"text": "With transport.protocol quic and transport.tls.enable false, frpc v0.72.1 builds its QUIC dial's TLS configuration with NewClientTLSConfig(\"\", \"\", \"\", sn), so transport.tls.trustedCaFile is not passed; NewClientTLSConfig passes useSystemCa as false, so with neither trust source InsecureSkipVerify is set to true.", "components": ["frpc", "frp-compare"], "sources": ["frpc:s6e519870e4fa", "frpc:s940f2df5ee54", "frp-compare:sd31f2e5a7705"], "status": "REASONED"},
    "frp-docs-release": {"text": "The cited gofrp.org pages, as served on 2026-11-05, do not say which frp release they describe and show Last modified October 21, 2026; whether they describe v0.72.0 is not established.", "components": ["frp"], "sources": ["frp:s7800b0cbd057", "frp:seaee50f5c2ba", "frp:s7479bbde986d", "frp:sdd126f42c07d"], "status": "REASONED"},
    "wg-keys": {"text": "WireGuard uses per-peer key pairs, not passwords; generate under umask 077 and share only public keys.", "components": ["wg"], "sources": ["wg:sd41c4b487466"], "status": "REASONED"},
    "wg-endpoint": {"text": "wg set configures wg0 listen-port 51820, private key, peer public key, AllowedIPs and UDP endpoint 203.0.113.10:51820. It passes no preshared key, which wg(8) marks optional, so a peer it adds uses classical Curve25519 alone, the exposed state for post-quantum confidentiality.", "components": ["wg", "wg-tools"], "sources": ["wg:sd41c4b487466", "wg:s421e40653af4", "wg-tools:s10ebc2b36fba"], "status": "REASONED"},
    "wg-send": {"text": "AllowedIPs selects the sending peer by destination; scope to the peer subnet, using 0.0.0.0/0 only for a full-tunnel gateway.", "components": ["wg"], "sources": ["wg:sf75d6938d30e"], "status": "REASONED"},
    "wg-receive": {"text": "Receiving AllowedIPs checks the decrypted source address, not allowed destinations; enforce destination limits with a server firewall.", "components": ["wg", "nft"], "sources": ["wg:sf75d6938d30e", "nft:s0defde7f202b"], "status": "REASONED"},
    "wg-forward": {"text": "The nftables drop matches the peer's whole allowed source prefix and destinations outside its permitted subnet.", "components": ["wg", "nft"], "sources": ["wg:sf75d6938d30e", "nft:s0defde7f202b"], "status": "REASONED"},
    "nft-hook": {"text": "Guide advice: use a forward base chain with IP forwarding enabled. Append order matters because earlier accepts short-circuit the drop.", "components": ["nft"], "sources": ["nft:s0defde7f202b"], "status": "REASONED"},
    "nft-input": {"text": "Forward rules do not restrict services on the server itself; those need input rules.", "components": ["nft"], "sources": ["nft:s0defde7f202b"], "status": "REASONED"},
    "nft-ipv6": {"text": "The example matches IPv4 only; IPv6 AllowedIPs needs corresponding ip6 source/destination rules.", "components": ["nft"], "sources": ["nft:s0defde7f202b"], "status": "REASONED"},
    "wg-port": {"text": "WireGuard is normally silent when idle; open only its configured UDP ListenPort and keep other inbound services closed.", "components": ["wg"], "sources": ["wg:sd41c4b487466"], "status": "REASONED"},
    "ssh-map": {"text": "ssh -R 8080:localhost:3000 forwards server port 8080 to the client's localhost:3000.", "components": ["ssh"], "sources": ["ssh:s1f80cf6ae7f5"], "status": "REASONED"},
    "ssh-no": {"text": "GatewayPorts defaults no: loopback-only remote forwarding overrides a requested wildcard bind.", "components": ["ssh"], "sources": ["ssh:s0fdb398555df", "ssh:s1f80cf6ae7f5"], "status": "REASONED"},
    "ssh-yes": {"text": "GatewayPorts yes forces wildcard listening regardless of the requested bind.", "components": ["ssh"], "sources": ["ssh:s0fdb398555df"], "status": "REASONED"},
    "ssh-client": {"text": "GatewayPorts clientspecified honours requested wildcard or loopback binding.", "components": ["ssh"], "sources": ["ssh:s0fdb398555df", "ssh:s1f80cf6ae7f5"], "status": "REASONED"},
    "ssh-auth": {"text": "SSH authenticates the tunnel, not callers. Guide advice: retain GatewayPorts no and front localhost:8080 with authenticated TLS.", "components": ["ssh"], "sources": ["ssh:s0fdb398555df", "ssh:s1f80cf6ae7f5"], "status": "REASONED"},
    "ssh-persist": {"text": "Guide advice: use autossh for reconnection and a dedicated key on a restricted account for persistent forwarding.", "components": ["ssh", "autossh-source"], "sources": ["ssh:s1f80cf6ae7f5", "autossh-source:s6398847a2896"], "status": "REASONED"},
    "verify-token": {"text": "Guide advice: correct token must log login success; changed and empty tokens must fail authentication, not configuration, DNS, TLS or transport. Guide advice: stop each foreground client.", "components": ["frp", "frps"], "sources": ["frp:s7479bbde986d", "frps:sc5574da34e8f", "frps:s4668cff15092", "frps:s8c43a01de1fe"], "status": "REASONED", "verify": [1]},
    "verify-wg": {"text": "wg show needs privilege; inspect handshake and listen-port, then ip link UP because configuration alone does not prove a running interface.", "components": ["wg", "wg-tools", "iproute2-docs", "linux-source"], "sources": ["wg:sd41c4b487466", "wg-tools:s10ebc2b36fba", "iproute2-docs:s8aa0d96d25e7", "linux-source:sc7cb2448145d", "linux-source:sdfc1a2d0c3cc"], "status": "REASONED", "verify": [2]},
    "verify-firewall": {"text": "Inspect all UDP listeners and active default-deny/reject IPv4/IPv6 firewall policy; ufw status verbose shows ufw-managed rules and defaults but omits rules from ufw's rules files. Check IPV6 in /etc/default/ufw. The pinned manual describes ufw show raw as displaying filter, nat, mangle and raw tables using iptables and ip6tables; the pinned backend raw branch lists IPv4 filter, nat, mangle and raw tables and IPv6 filter, mangle and raw tables. Confirm nothing admits unauthorized external traffic to the tunneled service beyond the intended tunnel or proxy path, for both IPv4 and IPv6. This guide's reasoning is that ufw's view does not replace native nftables inspection.", "components": ["wg", "nft", "ufw-docs", "iproute2-docs", "linux-source", "ufw-source"], "sources": ["wg:sd41c4b487466", "nft:s0defde7f202b", "ufw-docs:scff3a017f30b", "iproute2-docs:s5d50117b1a36", "linux-source:scd9d50cf72b7", "linux-source:sb02ea8702b2a", "ufw-source:sa61919e3296d", "ufw-source:sf5e201b3987a", "ufw-source:s0b0f73700e57", "ufw-source:s6161b0ad44f0", "ufw-source:s4470c8632bc7", "ufw-source:s1fe29ea7aa5f", "ufw-source:s0dacc2148041"], "status": "REASONED", "verify": [2]},
    "verify-wg-psk": {"text": "The WireGuard protocol uses an all-zero value when the preshared key is unused. With wireguard-tools v1.0.20260223, a well-formed peer record with no preshared-key row is reported as missing a preshared key. A pass means all peers report masked rows. The check leaves all-zero display, key matching and provisioning unverified.", "components": ["wg", "wg-tools"], "sources": ["wg:s421e40653af4", "wg-tools:s10ebc2b36fba", "wg-tools:s063e5416f564", "wg-tools:s0fd8cf9f08cf"], "status": "REASONED", "verify": [3]},
    "verify-route": {"text": "An allowed ping must traverse WireGuard, not a local route; forbidden-destination loss alone does not identify the firewall cause.", "components": ["wg", "nft"], "sources": ["wg:sf75d6938d30e", "nft:s0defde7f202b"], "status": "REASONED", "verify": [4]},
    "verify-counter": {"text": "Read the server's full-match drop counter before/after the peer's routed forbidden ping; increases aid attribution only on an otherwise-idle peer.", "components": ["wg", "nft"], "sources": ["wg:sf75d6938d30e", "nft:s0defde7f202b"], "status": "REASONED", "verify": [5, 6, 7]},
    "verify-ssh": {"text": "On the SSH server, ss must show forwarded 8080 only on loopback with GatewayPorts no.", "components": ["ssh", "iproute2-docs"], "sources": ["ssh:s0fdb398555df", "ssh:s1f80cf6ae7f5", "iproute2-docs:s5d50117b1a36"], "status": "REASONED", "verify": [8]}
  }
}
````
<!-- version-basis:end -->
