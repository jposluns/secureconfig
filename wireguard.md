# WireGuard: keys, peers and post-quantum preshared keys

WireGuard tunnel interfaces are configured with the `wg` utility, and each peer is identified by a key pair rather than a username or password. This guide helps your AI assistant check that a self-hosted WireGuard deployment is configured securely, including key files no other user can read, one key pair per peer with `AllowedIPs` scoped to it, a single UDP `ListenPort`, and a preshared key on every peer for post-quantum resistance.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/wireguard.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against wireguard-tools source and manuals v1.0.20260223 and Linux WireGuard handshake source v7.3.7; 3 further sources carry no recorded version. Metadata reviewed 2026-12-03; documentation checked December 2026. The guide records 12 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

This guide covers WireGuard that you run yourself, configured with `wg` or `wg-quick`; [tailscale.md](tailscale.md) covers Tailscale. [tunnels.md](tunnels.md#wireguard) covers WireGuard as a tunnel alongside frp and `ssh -R`, including the forwarding firewall rule that limits which destinations a peer reaches through the server, and [host.md](host.md) covers the host underneath.

WireGuard has no login of its own: each peer is configured by its public key, and the matching private key is the credential. Protect the private key as the peer's identity credential and the preshared key as an additional shared secret. Replace a compromised key and update the affected peer configurations. The WireGuard project's known-limitations page says "WireGuard is not, by default, post-quantum secure", and wg(8) offers the preshared key as the addition "for post-quantum resistance".

## 1. Generate keys into private files

Run this on the peer that will use the key, in a private directory where both output files are new. This combines the WireGuard quick start's direct private-key redirection with the `wg pubkey` standard-input form in wg(8). Share only `public.key`.

```bash
(
  umask 077
  set -C
  wg genkey > private.key && wg pubkey < private.key > public.key
)
```

With direct redirection to a regular file, `wg genkey` warns on standard error if any "other" permission bit is set. It still writes the key if generation succeeds. Treat the warning as a failure and generate a replacement in a fresh private file.

Keep keys in files and pass file paths, never key strings: wg(8) says the `private-key` and `preshared-key` arguments of `wg set` "must be files, because command line arguments are not considered private on most systems". A configuration file carries its keys inline, in its `PrivateKey` and `PresharedKey` lines, so keep it as private as the key files. `wg-quick` looks for the configuration of interface `wg0` at `/etc/wireguard/wg0.conf` first; keep that file, and every key file, readable and writable by root only (this guide's advice).

## 2. One key pair per peer, with AllowedIPs scoped to it

`wg set` adds, changes and removes a peer by its public key (`peer <base64-public-key> [remove]`). Give each device its own key pair, so that a lost or retired device is removed with one command without touching any other peer, and never copy one private key onto two machines (this guide's advice).

Each peer's `AllowedIPs` is both its routing and its access control. wg(8) defines it as the addresses "from which incoming traffic for this peer is allowed and to which outgoing traffic for this peer is directed", and `wg-quick` "infers all routes from the list of peers' allowed IPs". On a server, give each client peer only its own tunnel address, a `/32` or `/128`, give a gateway peer exactly the site subnet it routes, and keep the catch-all `0.0.0.0/0` or `::/0` for a client whose one peer is a full-tunnel gateway; [tunnels.md](tunnels.md#wireguard) likewise keeps `0.0.0.0/0` for a genuine full-tunnel gateway only. `AllowedIPs` checks the source address of what a peer sends; it does not limit which destinations the peer reaches through a server that forwards traffic, which is what the forward-chain rule in tunnels.md is for.

On a server whose wg0 interface is already configured, run this command as root after step 4 has written this peer pair's `peer-a.psk` into `/etc/wireguard`; `wg set` fails on a missing key file, and the `test -s` check stops it on an empty one, which wg(8) says removes the key (step 4). Keep the interface's current private key and listen port, because replacing either can cut off every existing peer (this guide's reading). Only on a new wg0 with no private key yet, first run `test -s /etc/wireguard/private.key && wg set wg0 listen-port 51820 private-key /etc/wireguard/private.key` after step 1 has written that file there. Pass keys as files, and replace the peer public-key placeholder with the client's public key. These commands change the running interface only, so if `wg-quick` manages wg0, also put this peer's `PublicKey`, `PresharedKey` and `AllowedIPs` in its configuration file, or the next restart through `wg-quick` drops them.

```bash
test -s /etc/wireguard/peer-a.psk &&
  wg set wg0 peer "REPLACE_WITH_PEER_PUBLIC_KEY" preshared-key /etc/wireguard/peer-a.psk allowed-ips 10.0.0.2/32
```

## 3. Expose only the UDP ListenPort

wg(8) describes `ListenPort` as "a 16-bit port for listening. Optional; if not specified, chosen randomly." Set it explicitly on every peer that others connect to, so the firewall opens that one UDP port and nothing else. As [tunnels.md](tunnels.md#wireguard) says, that single UDP `ListenPort` is the only inbound port WireGuard needs, and everything else on the host stays closed per [host.md](host.md).

## 4. A preshared key on every peer, for post-quantum resistance

wg(8) describes the `PresharedKey` field as "Optional, and may be omitted", and says "This option adds an additional layer of symmetric-key cryptography to be mixed into the already existing public-key cryptography, for post-quantum resistance." Generate one with `wg genpsk`, which "Generates a random preshared key in base64 and prints it to standard output". In wireguard-tools v1.0.20260223, `genpsk` runs the same function as `genkey`, so the same world-accessible-file warning applies, and so does `umask 077`:

```bash
(
  umask 077
  set -C
  wg genpsk > peer-a.psk && test -s peer-a.psk
)
```

Run the block as root in `/etc/wireguard` on the peer that generates the key. If it fails because `peer-a.psk` already exists, `set -C` left that file unchanged: keep it if a peer uses it, or choose a new file name. If `wg genpsk` or `test -s` failed, delete the new `peer-a.psk` and generate it again. wg(8) says that when an empty file is given to `preshared-key`, "the key is removed from the device", which leaves that peer on the classical Curve25519 exchange alone.

Use one preshared key per pair of peers: both ends of a pair set the same value on their entry for each other, and no other pair shares it (this guide's advice). In the cited kernel handshake, each side mixes its own stored preshared key and the response is then decrypted with the result, so the two values must match for a handshake to complete (this guide's reading). So the tunnel stops while only one end has the key. Before you start, keep a way in to both ends that does not use this tunnel, and plan the change for peers that no person watches, such as a server or a router. To go back, give `/dev/null` as the file for `preshared-key` on both ends, which is the empty file described above, and take the key out of the configuration file (not run).

Verify that the public key belongs to the intended peer. The wg(8) manual says the public key is "usually transmitted out of band". Provision the preshared key offline, or through a separate authenticated, confidential channel whose own key exchange is post-quantum: hybrid (recommended) or pure ML-KEM, as [post-quantum.md](post-quantum.md) describes. A preshared key sent over a channel that negotiated only a classical key exchange is exposed, because a recording of that channel can later reveal it (this guide's reading of the list post's "secure offline means" below).

### What the WireGuard project says

In a post to the WireGuard mailing list, the project's author wrote that "WireGuard has a 256-bit pre-shared key option", and that "If you can actually pre-share a key over a secure offline means, the security of the WireGuard protocol comes down to breaking that 256-bit ChaCha20 key, which isn't going to happen, rather than any asymmetric primitive." For deployments that cannot pre-share a key that way, the same post describes running post-quantum key exchanges "through an established WireGuard tunnel, and then pop the result into the pre-shared key slot", adding "I believe some VPN providers are already doing this." It also says "I've already begun investigating updating the protocol for a WireGuard v2" and that "things are in the works", and it gives no timeline.

The project's known-limitations page gives the same advice: "The best bet for post-quantum security is to run a truly post-quantum handshake on top of WireGuard, and then insert that key into WireGuard's pre-shared key slot."

If you fill the preshared key slot from a post-quantum key exchange, use an established tool rather than writing your own: this project treats a home-made combiner of classical and post-quantum key material as a finding. In this project's position, a hybrid key exchange is recommended but not required, and a pure ML-KEM key exchange is an approved option, not a defect.

### What the preshared key does not do

The Linux kernel's WireGuard handshake, in `drivers/net/wireguard/noise.c` at v7.3.7, "implements Noise_IKpsk2", under the protocol name `Noise_IKpsk2_25519_ChaChaPoly_BLAKE2s`. Its Diffie-Hellman steps use Curve25519, and the preshared key enters at one point: the `psk` step of the responder's message, where `mix_psk` mixes it into the chaining key after the `ee` and `se` exchanges (lines 706 to 708 when the responder builds that message, 777 to 778 when the initiator consumes it). The WireGuard protocol page lists "Curve25519 for ECDH" among its primitives and describes the preshared key as "mixed into the public key cryptography". As this guide reads those sources, the preshared key is added to the Curve25519 exchange and does not change or replace it.

The protocol specifies an all-zero 32-byte value when preshared-key mode is unused. The documented WireGuard v1 handshake and the cited Linux v7.3.7 implementation use Curve25519 with an optional symmetric preshared key. They have no built-in hybrid ML-KEM handshake. An external post-quantum exchange can supply the preshared key described above. As this guide reads the known-limitations page and the list post above, the preshared key is the post-quantum protection WireGuard offers today. **If you follow NIST standards, WireGuard has no exemption.** NIST's page of 30 December 2026 does not name Curve25519, but its rule covers elliptic curves under 384 bits, which are deprecated now and disallowed after 31 December 2027, and Curve25519 is such a curve. Ask whoever checks your compliance whether you may use WireGuard, also with a preshared key. **Everyone else:** add the preshared key; no date applies ([dates for other keys](post-quantum.md#8-signatures-and-certificates-replace-p-256-and-ed25519-first)).

## Verify

REASONED: the checks below follow the cited wg(8) manual and wireguard-tools v1.0.20260223 source. No WireGuard listener or tunnel is approved in the authoring environment, so none of these blocks has been run against a live interface; each is checked here only by reading. Run each block in Bash on the host that holds interface wg0. The blocks use sudo. Exit 0 means the stated check passed, 1 means a finding, 2 means an input or prerequisite check failed, and 3 means the result is inconclusive.

REASONED: following block; checks ownership and mode bits on regular files under the directory named on the `set --` line, from wg-quick(8)'s `/etc/wireguard` location and the cited `genkey.c`, whose warning checks only the other-user bits; no WireGuard host is approved in the authoring environment. Use the absolute path to the directory holding the actual files. Check linked targets separately. A reported file is owned by a UID other than 0 or has a group or other permission bit set. An empty scan is inconclusive. The block prints file names only, never contents.

```bash
(                                  # a subshell, so the exits below end only this step
  set +e                           # errexit off here, so a finding is reported below instead of ending the step
  set -- PASTE_WHOLE_BLOCK '/etc/wireguard'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not checking"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "set one directory path; not checking"; exit 2; }
  case "$1" in /*) ;; *) echo "use an absolute directory path; not checking"; exit 2 ;; esac
  for tool in sudo find awk; do
    command -v "$tool" >/dev/null || { echo "required tool missing: $tool"; exit 2; }
  done
  sudo find "$1" -type f \( -printf 'F\n' , \( ! -uid 0 -o -perm /077 \) -printf 'X %p\n' \) |
    awk '$0 == "F" { files++ } /^X / { print substr($0, 3); bad = 1 }
      END { if (!files) exit 3; exit (bad ? 10 : 0) }'
  set -- "${PIPESTATUS[0]}" "${PIPESTATUS[1]}"
  [ "$1" -eq 0 ] || { echo "file scan failed; inconclusive"; exit 3; }
  case "$2" in
    0) echo "pass: regular files are owned by UID 0 and have no group or other mode bits"; exit 0 ;;
    10) echo "finding: review the owner and mode of the files listed above"; exit 1 ;;
    *) echo "no regular files found or scan could not be checked; inconclusive"; exit 3 ;;
  esac
)
```

REASONED: following block; checks whether each peer reports a preshared-key entry; no WireGuard listener or tunnel is approved in the authoring environment. The cited wg(8) and `show.c` show that `WG_HIDE_KEYS=always` masks keys in pretty output. The block exits 1 if a peer lacks that entry, 0 if each peer reports it, and 3 if the read fails, there are no peers, or a preshared-key row is unrecognized and no peer lacks the entry. The check verifies reported presence only. Use step 4 to provision matching keys on both ends, and record how each key was provisioned: offline, or over a hybrid (recommended) or pure ML-KEM channel, is the fixed state; a channel that negotiated only a classical key exchange leaves the key exposed; and a missing or unrecognized provisioning record leaves protection unverified. The cited sources do not show whether a peer set to the all-zero key reports that entry. Do not use `wg show wg0 preshared-keys` or `wg showconf wg0` for verification or diagnostics, and let their output reach no terminal, file or log. The cited `show.c` and `showconf.c` show that these forms emit keys in cleartext.

```bash
(
  set +e
  for tool in sudo wg awk; do
    command -v "$tool" >/dev/null || { echo "required tool missing: $tool"; exit 2; }
  done
  sudo env WG_HIDE_KEYS=always WG_COLOR_MODE=never wg show wg0 | LC_ALL=C awk '
    function finish_peer() {
      if (peer && !hidden) { print "peer " peer ": no masked preshared-key entry"; missing = 1 }
    }
    /^peer: / { finish_peer(); peer++; hidden = 0; next }
    /^[[:space:]]*preshared key:/ { if (peer) hidden = 1; if ($0 != "  preshared key: (hidden)") { print "peer " peer ": unrecognized preshared-key row"; odd = 1 } }
    END { finish_peer(); if (!peer) exit 3; exit (missing ? 10 : (odd ? 3 : 0)) }
  '
  set -- "${PIPESTATUS[0]}" "${PIPESTATUS[1]}"
  [ "$1" -eq 0 ] || { echo "could not read WireGuard state; inconclusive"; exit 3; }
  case "$2" in
    0) echo "pass: every peer reports a masked preshared-key entry; how each key was provisioned is not checked (step 4)"; exit 0 ;;
    10) echo "finding: review peers marked above (step 4)"; exit 1 ;;
    *) echo "no peers found or output could not be checked; inconclusive"; exit 3 ;;
  esac
)
```

REASONED: following block; `AllowedIPs` scope, from wg(8)'s `show <interface> allowed-ips` option and its catch-all `0.0.0.0/0` and `::/0`, and from the cited `show.c`, which prints each peer's public key, a tab and its allowed addresses separated by spaces; no WireGuard listener or tunnel is approved in the authoring environment. Run it on a server whose peers are clients; on a client whose one peer is a full-tunnel gateway the catch-all is expected, so do not run it there. Exposed: a peer is listed with an entry wider than one address, including a catch-all or a split such as `0.0.0.0/1` and `128.0.0.0/1`, and the block exits 1. Pass: at least one peer was read and every entry is a `/32` or `/128`; a line with no address field, or an entry not recognized as an address prefix, is inconclusive unless another entry is wider than one address. Compare each peer's addresses with its intended tunnel address. A gateway peer that routes a site subnet, such as the `192.168.88.0/24` peer in [tunnels.md](tunnels.md#wireguard), is also listed and exits 1; accept it only when that prefix is exactly the peer's intended subnet.

```bash
(                                  # a subshell, so the exits below end only this step
  set +e                           # errexit off here, so a finding is reported below instead of ending the step
  for tool in sudo wg awk; do
    command -v "$tool" >/dev/null || { echo "required tool missing: $tool"; exit 2; }
  done
  sudo wg show wg0 allowed-ips | LC_ALL=C awk '
    NF < 2 { odd = 1; next }
    { for (i = 2; i <= NF; i++) {
        if ($i == "(none)") continue
        n = split($i, p, "/")
        v6 = index(p[1], ":")
        if (n != 2 || p[2] !~ /^[[:digit:]]+$/ || (v6 ? p[1] !~ /^[[:xdigit:]:.]+$/ : p[1] !~ /^[[:digit:]]+\.[[:digit:]]+\.[[:digit:]]+\.[[:digit:]]+$/)) { print $1 "\tunrecognized entry: " $i; odd = 1; continue }
        if (v6 ? p[2] != "128" : p[2] != "32") { print $1 "\tnot a single /32 or /128: " $i; bad = 1 } } }
    END { if (!NR) exit 3; exit (bad ? 10 : (odd ? 3 : 0)) }'
  set -- "${PIPESTATUS[0]}" "${PIPESTATUS[1]}"
  [ "$1" -eq 0 ] || { echo "could not read AllowedIPs; inconclusive"; exit 3; }
  case "$2" in
    0) echo "pass: every listed AllowedIPs entry is a single /32 or /128 address"; exit 0 ;;
    10) echo "finding: review AllowedIPs entries wider than one address on the peers listed above (step 2)"; exit 1 ;;
    *) echo "no peers listed or output could not be checked; inconclusive"; exit 3 ;;
  esac
)
```

REASONED: following block; the listening port, from wg(8)'s `show <interface> listen-port` option and its rule that an unset `ListenPort` is "chosen randomly", and from the cited `show.c`, which prints the port as a number; no WireGuard listener or tunnel is approved in the authoring environment. Put the UDP port your firewall opens inside the quotes on the set -- line. The block exits 1 if the reported port differs from the expected port, 0 if they match, and 3 if the output is not a single port number from 0 to 65535. A matching value checks the current WireGuard port setting. Use the interface, UDP listener and firewall reads in [tunnels.md](tunnels.md#verify) to review exposure, using the masked `wg show` command above for peer state.

```bash
(                                  # a subshell, so the exits below end only this step
  set +e                           # errexit off here, so a finding is reported below instead of ending the step
  set -- PASTE_WHOLE_BLOCK '51820'
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not checking"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "the set -- line needs exactly 1 value; not checking"; exit 2; }
  { [[ "$1" =~ ^[123456789][0123456789]{0,4}$ ]] && (( 10#$1 <= 65535 )); } ||
    { echo "set a UDP port from 1 to 65535; not checking"; exit 2; }
  for tool in sudo wg awk; do
    command -v "$tool" >/dev/null || { echo "required tool missing: $tool"; exit 2; }
  done
  sudo wg show wg0 listen-port | LC_ALL=C awk -v want="$1" 'NR == 1 && /^[[:digit:]]+$/ && length($0) <= 5 && $0 + 0 <= 65535 { got = $0 } END { if (NR != 1 || got == "") exit 3; print "listen-port " got; exit (got == want ? 0 : 10) }'
  set -- "${PIPESTATUS[0]}" "${PIPESTATUS[1]}"
  [ "$1" -eq 0 ] || { echo "sudo wg show wg0 listen-port failed; inconclusive"; exit 3; }
  case "$2" in
    0) echo "pass: wg0 reports the expected configured UDP port"; exit 0 ;;
    10) echo "finding: set ListenPort to the port your firewall opens (step 3)"; exit 1 ;;
    *) echo "no port read, or awk failed; inconclusive"; exit 3 ;;
  esac
)
```

## Sources (checked December 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

In January 2027 only the NIST page below was read for this guide. The other items keep their earlier dates.

- wg(8) manual, commands: `show` with `preshared-keys`, `allowed-ips` and `listen-port` (lines 39 to 52), `showconf` (54 to 56), `wg set` key files and the optional preshared key (58 to 78), and `genkey`, `genpsk` and `pubkey` with `umask 077` (109 to 126) (pinned tag v1.0.20260223): https://git.zx2c4.com/wireguard-tools/plain/src/man/wg.8?h=v1.0.20260223
- wg(8) manual, configuration and environment: `PrivateKey`, `ListenPort`, `PublicKey`, `PresharedKey` and `AllowedIPs` (lines 137 to 163) and `WG_COLOR_MODE` and `WG_HIDE_KEYS` (237 to 241) (pinned tag v1.0.20260223): https://git.zx2c4.com/wireguard-tools/plain/src/man/wg.8?h=v1.0.20260223
- wireguard-tools `genkey.c`: the world-accessible-file warning, printed before the key is written (lines 86 to 97) (pinned tag v1.0.20260223): https://git.zx2c4.com/wireguard-tools/plain/src/genkey.c?h=v1.0.20260223
- wireguard-tools `wg.c`: `genkey` and `genpsk` both run `genkey_main` (lines 26 to 27) (pinned tag v1.0.20260223): https://git.zx2c4.com/wireguard-tools/plain/src/wg.c?h=v1.0.20260223
- wireguard-tools `show.c`, subcommand output: `preshared-keys` prints a public key, a tab and the preshared key in clear or `(none)` (lines 356 to 362 and 78 to 83), and `listen-port` and `allowed-ips` output (303 to 306 and 324 to 334) (pinned tag v1.0.20260223): https://git.zx2c4.com/wireguard-tools/plain/src/show.c?h=v1.0.20260223
- wireguard-tools `show.c`, pretty output: a preshared key row only for a peer that has one (lines 227 to 230), shown as `(hidden)` unless `WG_HIDE_KEYS` is `never` (85 to 92) (pinned tag v1.0.20260223): https://git.zx2c4.com/wireguard-tools/plain/src/show.c?h=v1.0.20260223
- wireguard-tools `showconf.c`: `PrivateKey` and per-peer `PresharedKey` output (lines 45 to 56) (pinned tag v1.0.20260223): https://git.zx2c4.com/wireguard-tools/plain/src/showconf.c?h=v1.0.20260223
- wireguard-tools `config.c`: an empty key file sets the key to zeros (lines 130 to 136) (pinned tag v1.0.20260223): https://git.zx2c4.com/wireguard-tools/plain/src/config.c?h=v1.0.20260223
- wg-quick(8) manual: configuration under `/etc/wireguard` (lines 38 to 41) and routes inferred from allowed IPs (64 to 68) (pinned tag v1.0.20260223): https://git.zx2c4.com/wireguard-tools/plain/src/man/wg-quick.8?h=v1.0.20260223
- Linux WireGuard handshake, `drivers/net/wireguard/noise.c`: Noise_IKpsk2 and its protocol name (lines 20 to 28), zeroed handshake state (65 to 72), `mix_psk` (442 to 452), and the `ee`, `se` and `psk` steps (696 to 708 and 769 to 778) (pinned tag v7.3.7): https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/wireguard/noise.c?h=v7.3.7
- WireGuard mailing list post "Post Quantum WireGuard, WireGuard v2, ongoing AI discoveries, and so forth" (archived list post): https://lists.zx2c4.com/pipermail/wireguard/2026-December/009817.html
- WireGuard protocol page: Curve25519 under "Primitives", and the optional preshared key, an all-zero value when not in use, under "Key Exchange and Data Packets": https://www.wireguard.com/protocol/
- WireGuard quick start: key generation under `umask 077` with direct redirection, and `wg pubkey` reading the private key on standard input, under "Key Generation": https://www.wireguard.com/quickstart/
- NIST transition timelines, updated 30 December 2026: the rule for curves under 384 bits, with P-256 and Ed25519 as examples; Curve25519 is not named (checked January 2027): https://csrc.nist.gov/projects/crypto-transitions/timelines
- WireGuard known limitations: "Post-Quantum Secrecy": https://www.wireguard.com/known-limitations/


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- wg-tools: wireguard-tools source and manuals (v1.0.20260223)
- linux-wg: Linux WireGuard handshake source (v7.3.7)
- wg-list: WireGuard mailing list post (unknown)
- wg-site: WireGuard project website (unknown)
- nist-dates: NIST transition timelines (unknown)

Claims (full source mapping in the JSON block below):

- keys-umask (REASONED; wg-tools, wg-site): wg genkey and wg genpsk share a function that warns when stdout is a regular file with an other-user mode bit set. Generate keys in new private files under umask 077 and replace any key that drew the warning.
- keys-files (REASONED; wg-tools): wg set takes private and preshared keys only as files because command line arguments are not private, and configuration files hold keys inline. Guide advice: keep key and configuration files readable by root only.
- peer-key (REASONED; wg-tools): wg set adds, changes and removes a peer by its public key. Guide advice: give each device its own key pair and never copy a private key to a second machine.
- allowed-ips (REASONED; wg-tools): AllowedIPs lists the addresses a peer's incoming traffic may come from and its outgoing traffic goes to, and wg-quick infers routes from it. Guide advice: one tunnel address per client peer on a server, and exactly its site subnet for a gateway peer; catch-alls only on a full-tunnel client.
- listen-port (REASONED; wg-tools): An unset ListenPort is chosen randomly. Guide advice: set ListenPort explicitly and open only that UDP port.
- psk-option (REASONED; wg-tools, linux-wg): PresharedKey is optional and adds symmetric-key cryptography mixed into the public-key cryptography for post-quantum resistance; wg genpsk generates one. Guide advice: one preshared key per peer pair, provisioned offline or over a channel whose own key exchange is post-quantum.
- psk-show (REASONED; wg-tools): wg show with preshared-keys prints each peer's public key and its preshared key in clear, or (none) without one, while pretty-printed show masks keys unless WG_HIDE_KEYS is never. Guide advice: let that output reach no terminal, file or log.
- showconf-secret (REASONED; wg-tools): wg showconf prints PrivateKey and each peer's PresharedKey, and WG_HIDE_KEYS covers pretty-printed show only. Guide advice: treat showconf output as secret.
- list-post (REASONED; wg-list): The cited WireGuard list post says a key pre-shared over a secure offline means leaves a 256-bit ChaCha20 key to break, describes filling the preshared key slot from post-quantum exchanges run through an established tunnel, and says a WireGuard v2 is being investigated.
- site-pq (REASONED; wg-site): The WireGuard known-limitations page says WireGuard is not post-quantum secure by default, that the preshared key adds a layer of post-quantum secrecy, and that a post-quantum handshake run on top of WireGuard can fill the preshared key slot.
- psk-handshake (REASONED; linux-wg, wg-site, wg-list): Linux v7.3.7 implements Noise_IKpsk2_25519_ChaChaPoly_BLAKE2s; mix_psk runs after the ee and se Curve25519 steps, and a peer without a preshared key mixes zeros, so its key exchange is classical. The cited source has no hybrid ML-KEM handshake.
- nist-curve25519 (REASONED; nist-dates): NIST's page of 30 December 2026 deprecates elliptic curves under 384 bits now and disallows them after 31 December 2027. It does not name Curve25519, which is under 384 bits, so this is no exemption. Guide advice: who follows NIST standards asks whoever checks their compliance; everyone else adds the preshared key, with no date.

````json
{
  "schema": 1,
  "checked": "2026-12-03",
  "documentation_checked": "2026-12",
  "body_sha256": "2a83402799c52c75002f742d5a9a724aacd98188da871825235ee9b85e097518",
  "components": {
    "wg-tools": {
      "name": "wireguard-tools source and manuals",
      "basis": "v1.0.20260223",
      "sources": {
        "s10ebc2b36fba": "https://git.zx2c4.com/wireguard-tools/plain/src/man/wg.8?h=v1.0.20260223",
        "s6a214a970b02": "https://git.zx2c4.com/wireguard-tools/plain/src/genkey.c?h=v1.0.20260223",
        "s43dba9181c4f": "https://git.zx2c4.com/wireguard-tools/plain/src/wg.c?h=v1.0.20260223",
        "s063e5416f564": "https://git.zx2c4.com/wireguard-tools/plain/src/show.c?h=v1.0.20260223",
        "s0fd8cf9f08cf": "https://git.zx2c4.com/wireguard-tools/plain/src/showconf.c?h=v1.0.20260223",
        "s51d061d55b16": "https://git.zx2c4.com/wireguard-tools/plain/src/config.c?h=v1.0.20260223",
        "s9f320c7fbde2": "https://git.zx2c4.com/wireguard-tools/plain/src/man/wg-quick.8?h=v1.0.20260223"
      }
    },
    "linux-wg": {
      "name": "Linux WireGuard handshake source",
      "basis": "v7.3.7",
      "sources": {
        "se3db465ab7b5": "https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/net/wireguard/noise.c?h=v7.3.7"
      }
    },
    "wg-list": {
      "name": "WireGuard mailing list post",
      "basis": "unknown",
      "sources": {
        "se7398d2446d8": "https://lists.zx2c4.com/pipermail/wireguard/2026-December/009817.html"
      }
    },
    "wg-site": {
      "name": "WireGuard project website",
      "basis": "unknown",
      "sources": {
        "s421e40653af4": "https://www.wireguard.com/protocol/",
        "sd41c4b487466": "https://www.wireguard.com/quickstart/",
        "s7e9cb8c6adc4": "https://www.wireguard.com/known-limitations/"
      }
    },
    "nist-dates": {
      "name": "NIST transition timelines",
      "basis": "unknown",
      "sources": {
        "s5c28117d1be6": "https://csrc.nist.gov/projects/crypto-transitions/timelines"
      }
    }
  },
  "claims": {
    "keys-umask": {"text": "wg genkey and wg genpsk share a function that warns when stdout is a regular file with an other-user mode bit set. Generate keys in new private files under umask 077 and replace any key that drew the warning.", "components": ["wg-tools", "wg-site"], "sources": ["wg-tools:s10ebc2b36fba", "wg-tools:s6a214a970b02", "wg-tools:s43dba9181c4f", "wg-site:sd41c4b487466"], "status": "REASONED", "verify": [1]},
    "keys-files": {"text": "wg set takes private and preshared keys only as files because command line arguments are not private, and configuration files hold keys inline. Guide advice: keep key and configuration files readable by root only.", "components": ["wg-tools"], "sources": ["wg-tools:s10ebc2b36fba", "wg-tools:s9f320c7fbde2"], "status": "REASONED", "verify": [1]},
    "peer-key": {"text": "wg set adds, changes and removes a peer by its public key. Guide advice: give each device its own key pair and never copy a private key to a second machine.", "components": ["wg-tools"], "sources": ["wg-tools:s10ebc2b36fba"], "status": "REASONED"},
    "allowed-ips": {"text": "AllowedIPs lists the addresses a peer's incoming traffic may come from and its outgoing traffic goes to, and wg-quick infers routes from it. Guide advice: one tunnel address per client peer on a server, and exactly its site subnet for a gateway peer; catch-alls only on a full-tunnel client.", "components": ["wg-tools"], "sources": ["wg-tools:s10ebc2b36fba", "wg-tools:s9f320c7fbde2", "wg-tools:s063e5416f564"], "status": "REASONED", "verify": [3]},
    "listen-port": {"text": "An unset ListenPort is chosen randomly. Guide advice: set ListenPort explicitly and open only that UDP port.", "components": ["wg-tools"], "sources": ["wg-tools:s10ebc2b36fba", "wg-tools:s063e5416f564"], "status": "REASONED", "verify": [4]},
    "psk-option": {"text": "PresharedKey is optional and adds symmetric-key cryptography mixed into the public-key cryptography for post-quantum resistance; wg genpsk generates one. Guide advice: one preshared key per peer pair, provisioned offline or over a channel whose own key exchange is post-quantum.", "components": ["wg-tools", "linux-wg"], "sources": ["wg-tools:s10ebc2b36fba", "wg-tools:s43dba9181c4f", "wg-tools:s51d061d55b16", "linux-wg:se3db465ab7b5"], "status": "REASONED", "verify": [2]},
    "psk-show": {"text": "wg show with preshared-keys prints each peer's public key and its preshared key in clear, or (none) without one, while pretty-printed show masks keys unless WG_HIDE_KEYS is never. Guide advice: let that output reach no terminal, file or log.", "components": ["wg-tools"], "sources": ["wg-tools:s063e5416f564", "wg-tools:s10ebc2b36fba"], "status": "REASONED", "verify": [2]},
    "showconf-secret": {"text": "wg showconf prints PrivateKey and each peer's PresharedKey, and WG_HIDE_KEYS covers pretty-printed show only. Guide advice: treat showconf output as secret.", "components": ["wg-tools"], "sources": ["wg-tools:s0fd8cf9f08cf", "wg-tools:s10ebc2b36fba"], "status": "REASONED"},
    "list-post": {"text": "The cited WireGuard list post says a key pre-shared over a secure offline means leaves a 256-bit ChaCha20 key to break, describes filling the preshared key slot from post-quantum exchanges run through an established tunnel, and says a WireGuard v2 is being investigated.", "components": ["wg-list"], "sources": ["wg-list:se7398d2446d8"], "status": "REASONED"},
    "site-pq": {"text": "The WireGuard known-limitations page says WireGuard is not post-quantum secure by default, that the preshared key adds a layer of post-quantum secrecy, and that a post-quantum handshake run on top of WireGuard can fill the preshared key slot.", "components": ["wg-site"], "sources": ["wg-site:s7e9cb8c6adc4"], "status": "REASONED"},
    "psk-handshake": {"text": "Linux v7.3.7 implements Noise_IKpsk2_25519_ChaChaPoly_BLAKE2s; mix_psk runs after the ee and se Curve25519 steps, and a peer without a preshared key mixes zeros, so its key exchange is classical. The cited source has no hybrid ML-KEM handshake.", "components": ["linux-wg", "wg-site", "wg-list"], "sources": ["linux-wg:se3db465ab7b5", "wg-site:s421e40653af4", "wg-site:s7e9cb8c6adc4", "wg-list:se7398d2446d8"], "status": "REASONED"},
    "nist-curve25519": {"text": "NIST's page of 30 December 2026 deprecates elliptic curves under 384 bits now and disallows them after 31 December 2027. It does not name Curve25519, which is under 384 bits, so this is no exemption. Guide advice: who follows NIST standards asks whoever checks their compliance; everyone else adds the preshared key, with no date.", "components": ["nist-dates"], "sources": ["nist-dates:s5c28117d1be6"], "status": "REASONED"}
  }
}
````
<!-- version-basis:end -->
