# Host baseline: SSH, firewall, updates

A host baseline is the hardening of a server: who can log in, which ports are open, and how it is patched. This guide helps your AI assistant apply it, including key-only SSH without root login, a default-deny inbound firewall, bans after repeated failed logins, and automatic security updates.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/host.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against OpenSSH documentation (no recorded version), OpenSSH 8.2 server manual V_8_2_P1, OpenSSH 8.1 server manual V_8_1_P1, OpenSSH 10.7p2 source V_10_7_P2, OpenSSH 10.6p2 source V_10_6_P2, ufw source 0.36.2, DNF 4.14.0, and Tailscale source v1.106.3, plus 9 more recorded bases; 11 further sources are pinned to a commit and 14 carry no recorded version. Metadata reviewed 2027-01-01; documentation checked September 2026. The guide records 39 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

Every guide in this repository secures a service; this one secures the machine under them. Apply it once per host before exposing anything. If somebody can reach a Docker container of yours now who should not, that comes first: take [the closing order in docker.md](docker.md#the-closing-order).

## 1. SSH: keys only, no root login

Add your public key to a **non-root** admin account's `~/.ssh/authorized_keys`, and from a fresh connection (`ssh -o ControlPath=none -o PreferredAuthentications=publickey`) confirm that key login to that account works and that it can `sudo`, **before** disabling passwords or root login. If you have no key yet, [SSH keys](#ssh-keys-which-type-to-make-and-how-to-change-one) below says which type to make. That option leaves password and keyboard-interactive out of the methods the client tries, so the account's password cannot let you in; a prompt for the passphrase of the key itself may still appear. Use it at this stage only: once the second factor below is required, it fails by design. The block below ends password login and root login for every account. So first give each account that logs in, job and deploy accounts included, a key, test that key the same way, and move jobs that log in as root to another account. Keep the current session open while testing changes, so a mistake is recoverable. That session can drop: before you reload sshd, make sure that you also have a way in that does not use SSH, such as your provider's console, and a local password that works there.

On the server, `ssh -V` prints the release of its OpenSSH client, as a rule also that of sshd. Put this in a drop-in that sorts first, `/etc/ssh/sshd_config.d/00-hardening.conf`, not only in the main `/etc/ssh/sshd_config`. Before OpenSSH 8.2, put it at the top of the main file instead, as the text below the block says:

```
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
PubkeyAuthentication yes
```

In either file, the block stands above every `Match` line. A cloud-init drop-in can be read before your block, for example when yours stands in the main file below the `Include` line, and its values then win. So compare the final values that `sshd -T` shows (below) with the block, and keep one session open until a new login has worked. cloud-init itself was not run here: what this guide says about it rests on its source.

Before OpenSSH 8.7, `ChallengeResponseAuthentication` is a keyword of its own with the default `yes`, and `UsePAM yes` enables PAM authentication through it as well as through `PasswordAuthentication`. As this guide's advice, on such a release also set `ChallengeResponseAuthentication no` in this block. The current manual calls that name a deprecated alias for `KbdInteractiveAuthentication`.

OpenSSH 10.7p2 documents that, unless noted otherwise, sshd uses the *first* value it reads for each keyword and processes `Include` wildcard matches in lexical order. The cited Ubuntu focal OpenSSH 1:8.2p1-4 configuration and CentOS Stream 9 packaging place `Include /etc/ssh/sshd_config.d/*.conf` near the top, before main-file settings; OpenSSH 8.2 added `Include` to `sshd_config`. If `sshd -T` (below) still shows other values, put the block at the top of `/etc/ssh/sshd_config` instead, above every other setting and every `Match` line.

**Before OpenSSH 8.2, put the block at the top of the main file from the start, and write no `Include` line yourself.** Releases before 8.2 do not all behave alike. On 29 and 31 December 2026 this guide ran three of them in containers, on the 31st without a network: upstream OpenSSH 8.0p1, Debian 10 with its 7.9p1, and AlmaLinux 8 with its 8.0p1. As shipped, the main file of none of them had an `Include` line:

| What was tried | Upstream 8.0p1 and Debian 10 | AlmaLinux 8 |
| --- | --- | --- |
| The block only in the drop-in | password login still `yes` | password login and root login still `yes` |
| An `Include` line in the main file | a fatal bad option | accepted; below a `PasswordAuthentication yes` line, password login still `yes` |
| The block at the top of the main file | its values apply | its values apply, also with such an `Include` line further down |
| Plain `sshd -T` with a `Match User` or a `Match Address` line | ends with an error | works |
| `sshd -T -C user=NAME,addr=ADDRESS` with a `Match User` line | works | works |

So the block at the top of the main file is the one place that worked on all three. It also worked on Ubuntu 20.04 with its 8.2p1, whose main file has the `Include` line and where the drop-in alone was enough. On all four, `sshd -t` refused a block that stood below a `Match` line, at its `ChallengeResponseAuthentication` line. As this guide's reasoning, a block without that line could pass there and then hold for that `Match` only. RHEL itself and the builds of other vendors were not run: there, go by the values that `sshd -T` shows. The same goes for OpenSSH 8.1, which was not run either. No release after 8.2 was run in this test: what this section says about those rests on their documentation and on this guide's reasoning.

**If plain `sshd -T` ends with an error at a `Match` line,** moving the block does not cure it. By their source, upstream OpenSSH 7.9 and 8.0 end it at a `Match User` line with `'Match User' in configuration but 'user' not in connection test specification.`, and in the same way at every other kind but `All` and `RDomain`. The command block below then prints no `DONE` line although its reload has run. The `sshd -T` commands of section 2 print no port then: take the port from the `ss` line there. On such a release, add `-C` to each of them with every attribute that the error names, such as `-C user=NAME,addr=203.0.113.10` with one of your accounts as `NAME`, and read the values as those of that connection.

**If plain `sshd -T` works, as on AlmaLinux 8, that is no all-clear for a `Match` line.** As this guide's reasoning, it then shows the global values, and a `Match` line can turn password login on again for some connections without any error. So on every release with a `Match` line, run `sshd -T` with `-C` for a connection that each `Match` line names, and for one that none names. In the runs, this form showed the exemption of a job's account on all four systems.

**Give `-C` every attribute that your `Match` lines use:** without one of them, the answer can be a false all-clear. [It takes](https://github.com/openssh/openssh-portable/blob/V_8_0_P1/servconf.c#L2238-L2267) `user`, `host`, `addr`, `laddr`, `lport` and `rdomain`. On 29 December 2026 this guide also tried a `Match Host` and a `Match LocalAddress` line that turn password login on, on the same four systems. With `-C user=root,addr=203.0.113.10` alone, AlmaLinux 8 and Ubuntu 20.04 answered `passwordauthentication no` with status 0 and no error. Upstream 8.0p1 and Debian 10 ended with an error that names `host` or `laddr`. With `user`, `host`, `addr`, `laddr` and `lport` all given, each of the four showed `yes` for values that match the line and `no` for others. By their source, upstream 7.9 and 8.0 give no error for a left-out `rdomain` either. Name an account that exists as `user`: as this guide's reasoning, another one matches no `Match Group` line.

In cloud-init 26.2, `ssh_pwauth: true` sets `PasswordAuthentication yes` in `50-cloud-init.conf` when the main configuration includes that drop-in directory; cloud-init 20.1 instead updated the main file. Read before a later main-file line or a higher-numbered drop-in, that `yes` value wins and password login stays on. Name the hardening file `00-hardening.conf` so it is read first, and confirm with `sshd -T` (below) that the value took effect; as this guide's reasoning, an upgraded main file may lack the include or an earlier drop-in may already have set it. A block in the main file can be undone later: with `ssh_pwauth: true`, cloud-init 20.1 sets every `PasswordAuthentication` line of that file to `yes`, and 26.2.1 does so where no line of it starts with `Include /etc/ssh/sshd_config.d/*.conf`. That step runs once per instance, so, as this guide's reasoning, it runs again on a server made from an image or snapshot of this one. Where your user data or your provider sets `ssh_pwauth: true`, change it to `false` there, and check `sshd -T` on each such server before you rely on it. The cited packaging does not establish current defaults for every Debian, Ubuntu and RHEL-family release, or how often cloud images contain this drop-in.

All command blocks of sections 1 and 2 are written for bash: if your login shell is another, run `bash` first (as this guide's reasoning, zsh does not take `#` as a comment at its prompt by default). Paste one block at a time, whole, with its `(` and `)` where it has them, so the shell reads all of it before the first `sudo` starts, and wait for its result: a block in `( )` ends with a line that says `DONE`, and without that line a step failed or did not run. A waiting `>` prompt means the block is incomplete or has a wrong quote or bracket: press Ctrl-C. Of a block in `( )` nothing has run then, so paste it again. In any other paste, such as a block that lost its first `(`, complete earlier lines may have run already. So look first at what is in force: `sudo sshd -T` shows what the SSH files say, though not what the running sshd has loaded. For ufw, run `sudo ufw status verbose` and `sudo ufw show added`. For firewalld, run `sudo firewall-cmd --list-all-zones`, and then the same with `--permanent`. The state check of section 2 has no `( )`, but it only reads, so you can paste it again.

```bash
(
sudo sshd -t && sudo systemctl reload ssh &&   # sshd on RHEL-family systems
sudo sshd -T | grep -iE 'passwordauthentication|permitrootlogin|kbdinteractiveauthentication|challengeresponseauthentication|pubkeyauthentication|usepam|authenticationmethods' &&
                                             # the EFFECTIVE global values after every include; confirm
                                             # they match what you set, not a drop-in read earlier. If you
                                             # use Match blocks, also check a connection with
                                             # the sshd -T command above with -C and every attribute that they use
                                             # added, as the text above says, since Match can override these
echo 'SSHD BLOCK DONE' )
```

`SSHD BLOCK DONE` does not judge the values: compare them with the file. Then test a new login with `ssh -o ControlPath=none`, for each account that logs in, before you close your session.

OpenSSH 10.6p2, per its release note, fixes a password authentication bypass, exploitable through sshd, that affects Linux systems that use the musl libc when OpenSSH is built and run with PAM support disabled. If your sshd is built without PAM support, run OpenSSH 10.7p2 or later, which adds a follow-up to that fix; the 10.6p2 release note does not say whether `PasswordAuthentication no` avoids the bypass, so do not treat this guide's setting as a substitute. A newer release is not proof of safety: check the OpenSSH and distribution security advisories for the exact version you run.

Add a second factor for SSH per [mfa.md](mfa.md): TOTP via [google-authenticator-libpam](https://github.com/google/google-authenticator-libpam) or push approval via Duo's `pam_duo`.

Both run through PAM's keyboard-interactive path, which the block above turns off. The block below applies to every account that logs in. Before you change to it, set up the PAM module, enrol each such account or exempt it as shown after the block, and test the module locally. A module added to a shared PAM file, such as `common-auth`, also applies to `sudo` and console logins. As this guide's reasoning, if you change it first, every new login asks for an answer that nobody can give yet. Keep a root session open throughout, as Duo's page recommends. No real login with a second factor was run here, so that session is your way back if yours fails. Then change the block to:

```
PasswordAuthentication no
KbdInteractiveAuthentication yes
UsePAM yes
AuthenticationMethods publickey,keyboard-interactive:pam
PermitRootLogin no
PubkeyAuthentication yes
```

`AuthenticationMethods` with a comma-separated list requires every method in it, so a key alone is no longer enough. `PasswordAuthentication no` stays: the code prompt is keyboard-interactive, not password. To exempt an account that cannot answer a prompt, such as a job's, add `Match User NAME` at the end of the file and, on the next line, `AuthenticationMethods publickey`. A `Match` block runs to the next `Match` line or the end of the file. Older sshd_config files spell `KbdInteractiveAuthentication` as `ChallengeResponseAuthentication`; set that one to `yes` where it is the one present. Before OpenSSH 8.7, set `ChallengeResponseAuthentication yes` in this block as well, whatever the main file says, and change the `no` if you added it above. Then check and reload as above, and test a new login (`ssh -o ControlPath=none`) with your key and the second factor, and one with each exempted account's key, before you close the root session.

Post-quantum key exchange: as this guide's advice, hybrid post-quantum key exchange is recommended where both peers support it, not required: pure ML-KEM is an approved option, not a defect, and home-made combiners are a finding. In OpenSSH 10.7p2 the client's and the server's default `KexAlgorithms` lists both start with `mlkem768x25519-sha256`, and the client selects the first algorithm in its list that the server also supports, so a 10.7p2 client and server left at their defaults negotiate `mlkem768x25519-sha256`. The server's 10.7p2 default list omits the `diffie-hellman-group*` methods that the client's default list still includes, so a client offering only those methods cannot negotiate a key exchange with a 10.7p2 server left at its defaults. List supported key exchange algorithms with `ssh -Q kex` (or `ssh -Q KexAlgorithms`). `WarnWeakCrypto` is on by default (`yes`) in the 10.7p2 client and server: the client warns the user, and the server logs a warning, when a connection does not use a post-quantum key exchange; as this guide's advice, leave it on. That warning means the connection used a non-post-quantum key exchange. Its absence is not a pass. Use the SSH check in [post-quantum.md](post-quantum.md), which makes a fresh connection with `-o ControlPath=none` and classifies it only when the server's host key matches the fingerprint you read on the server. Once that key matches and you confirm that the address and port the check prints are your server's, classify that connection by the negotiated key exchange name from the completed exchange; otherwise record it as unverified. As this guide's advice, leave `KexAlgorithms` unset rather than pinning a classical list.

**Update old SSH clients now.** From 10.7, the classical part of both default lists starts with P-384 and P-521, ahead of Curve25519 and P-256. Per the 10.7 release note, the next release turns off two things by default: finite-field Diffie-Hellman in the client, and elliptic curves under 384 bits in the server. As this guide's reading, that includes Curve25519, so a client without a post-quantum method could then fail to connect. From OpenSSH 10.6, the server by default logs a warning for a connection without a post-quantum key exchange: use those lines to find such clients, jobs and devices included. An older server logs no such line, so silence there proves nothing.

### SSH keys: which type to make, and how to change one

Since 30 December 2026, NIST lists P-256 and Ed25519 as deprecated, and it disallows new signatures with them after 31 December 2027. If you follow NIST standards, change your SSH user keys and host keys by then. Otherwise no date binds you: take a new type for your next key. The date is for use under NIST standards, not proof that such a key is unsafe today. [post-quantum.md, section 8](post-quantum.md#8-signatures-and-certificates-replace-p-256-and-ed25519-first) has the dates for other keys.

For a new key, take the last row that fits both ends, the client and the server (this guide's advice):

| Both ends run | Make a user key with | What it is |
| --- | --- | --- |
| an older release, or you do not know | `ssh-keygen -t ecdsa -b 384 -f ~/.ssh/id_ecdsa_p384` | ECDSA P-384: a step, not post-quantum |
| OpenSSH 10.6 or later | `ssh-keygen -t mldsa44-ed25519` | `ssh-mldsa44-ed25519`, a post-quantum hybrid |
| OpenSSH 10.7 or later | `ssh-keygen -t mldsa87-p384` | `ssh-mldsa87-p384`, a hybrid with a higher security margin |

- Always name the type: without `-t`, OpenSSH 10.7 makes an ECDSA P-384 key, but 10.6 makes an Ed25519 one.
- The hybrid types follow an IETF draft, and keys of the earlier experimental version had to be made again for 10.6. So keep a working P-384 key beside a hybrid one.
- NIST lets a disallowed type stay as one part of a dual signature when another part is approved, as ML-DSA is.
- For a hardware key, 10.7 adds `-t ecdsa384-sk`. Its release note calls that a short-term step until post-quantum hardware keys exist.

**What was run.** On 1 January 2027, OpenSSH 10.2p1 ran these, with the server started as `sshd -i` and no network: making the P-384 key, a login with the new user key alone, and the host key points marked "run" below. The hybrid types were not run.

**Look first.** In the output, the first number is the size and the word in brackets is the type. `ED25519`, and `ECDSA` with 256, are the keys to change.

```bash
# Reads only. Not run here. On your computer: your own keys.
for key in ~/.ssh/*.pub; do ssh-keygen -l -f "$key"; done
```

```bash
# Reads only. Not run here. On the server: the keys that can log in to this account, then the host keys.
ssh-keygen -l -f ~/.ssh/authorized_keys
sudo sshd -T | grep -i '^hostkey '
for key in /etc/ssh/ssh_host_*_key.pub; do ssh-keygen -l -f "$key"; done
```

**Change a user key.** Keep one session open until the end.

1. Make the new key with the table above, under a new file name. The old key stays.
2. Add the new public key beside the old one. If the old line in `authorized_keys` starts with options such as `from=` or `command=`, do not use this command: copy that line in an editor, and change only the key in the copy.

   ```bash
   # Not run here. Replace NAME and SERVER. It copies the file once, before the first change; a second run keeps that copy. The empty line keeps the new key on a line of its own.
   { echo; cat ~/.ssh/id_ecdsa_p384.pub; } | ssh NAME@SERVER '{ test -e ~/.ssh/authorized_keys.before-key-change || cp -p ~/.ssh/authorized_keys ~/.ssh/authorized_keys.before-key-change; } && cat >> ~/.ssh/authorized_keys'
   ```

3. Prove the new key alone, from a second terminal. `-F none` leaves out your own ssh configuration, and `IdentitiesOnly` the other keys of your agent. Add `-p PORT` if you need it. With the second factor on, leave out `PreferredAuthentications` and give the code too.

   ```bash
   # Only the new key can answer. A login with the new key alone was run, but not over a network as here.
   ssh -F none -o ControlPath=none -o IdentitiesOnly=yes -o PreferredAuthentications=publickey -i ~/.ssh/id_ecdsa_p384 NAME@SERVER 'echo NEW KEY WORKS'
   ```

4. Do this on every server, for every job that uses the old key, and at each other place that knows it, such as a Git host with its deploy keys. Only then put a `#` in front of the old line in `authorized_keys`, and log in once more. The way back is to remove that `#`, or to restore the copy from the open session. When all of this works, give the copy on each server a name with the date. Otherwise the next key change keeps this first copy, and restoring it would bring back removed keys and drop newer ones (this guide's reading).

**Change a host key.** A client that knows only the old host key warns or refuses when that key is gone. So the new key comes beside the old one, and the old one goes last.

1. Make the new key on the server, under a new name, because `ssh_host_ecdsa_key` can already hold a P-256 key:

   ```bash
   # It stops if the file exists. Only the key type and size were run, not sudo and this path.
   sudo test ! -e /etc/ssh/ssh_host_ecdsa384_key &&
     sudo ssh-keygen -q -t ecdsa -b 384 -N '' -f /etc/ssh/ssh_host_ecdsa384_key
   ```

2. See whether your files name host keys: `sudo grep -riE '^[[:space:]]*hostkey[[:space:]=]' /etc/ssh/sshd_config /etc/ssh/sshd_config.d`. If they do, add only the line for the new key. If they do not, sshd uses its built-in list, and one `HostKey` line replaces that list (run). Then name every old key that the check above showed as well, for example in `/etc/ssh/sshd_config.d/10-hostkeys.conf`:

   ```
   HostKey /etc/ssh/ssh_host_ecdsa384_key
   HostKey /etc/ssh/ssh_host_ed25519_key
   HostKey /etc/ssh/ssh_host_ecdsa_key
   HostKey /etc/ssh/ssh_host_rsa_key
   ```

   A server offered P-384, P-256 and Ed25519 host keys side by side (run).

3. Check and reload with the `SSHD BLOCK` above. The way back is to remove the new line or file and reload.
4. Let the clients learn the key. After a login with a host key that it already trusts, ssh adds the server's other keys to the user's `known_hosts` (`UpdateHostKeys`, run). That is on by default, unless the client sets its own `UserKnownHostsFile` or turns on `VerifyHostKeyDNS`. It also does not work in two cases: the client knows the server only from the global file `/etc/ssh/ssh_known_hosts`, or the user's `known_hosts` is a symbolic link. Add the new key by hand there, and wherever a job or a tool keeps its own list.
5. Prove it on each client. The fingerprint that the server prints must be in the client's list, and the last command must log in without a question. For a port other than 22, write `'[SERVER]:PORT'` after `-F`, and add `-p PORT` to the last command:

   ```bash
   # Not run here. On the server:
   ssh-keygen -l -f /etc/ssh/ssh_host_ecdsa384_key.pub
   # On the client, after one new login:
   ssh-keygen -l -F SERVER
   ssh -o ControlPath=none -o StrictHostKeyChecking=yes -o HostKeyAlgorithms=ecdsa-sha2-nistp384 NAME@SERVER
   ```

6. When every client and job has passed, take out the `HostKey` lines of the old P-256 and Ed25519 keys, check, reload and log in again. Keep the old key files for now: the way back is to put their lines back and reload.

For a hybrid host key, use `-t mldsa87-p384` and the file `/etc/ssh/ssh_host_mldsa87_p384_key`. The built-in list of 10.7 names that file, but after step 2 your `HostKey` lines replace that list, so add a `HostKey` line for this key too. Keep the P-384 host key beside it for clients that lack the type.

## 2. Firewall: default deny inbound

If a container is open to somebody who should not reach it, take [that order](docker.md#the-closing-order) before this check: neither firewall here closes a port that Docker publishes ([who can reach it](docker.md#who-can-reach-it)).

Run this check first. It only reads, and this section is only for an ordinary host. Ordinary means what the check tests: ufw alone, active or not yet, or a running firewalld alone; no rule on incoming traffic that it does not know by name; no other firewall service on its list that starts at boot; and ufw's rules files as shipped, as ufw writes them, or read as below. In nftables a drop is final, so, as this guide's reasoning, an allow below cannot open what another rule drops. This guide ran the check on GitHub's `ubuntu-26.04` runner image 20261214.36.1 from 27 to 29 December 2026 (UTC): its first comments give the results, and what ran only in an earlier form. The blocks of this section that change the firewall ran there too, pasted plain and bracketed, with `sudo` asking and not asking for a password. The list at the end of ufw block 2 was added later. It ran there on 29 December, from a file and pasted plain and bracketed.

No command shows whether a cloud firewall stands in front of this host, or whether you have a console or another way back in. Find out both before you go on.

```bash
# State check: it only reads. Go on with this section only if it ends with status 0 and its last line starts with ORDINARY.
# Status 1 and a last line that starts with READ FIRST: answer the question below this block first. Any other ending is a stop.
# Results, with ufw 0.36.2, firewalld 2.3.1, nft 1.1.6 and Docker Engine 29.4.2: it called ufw ordinary, active or not yet, also beside Docker or fail2ban, and firewalld, also beside Docker, in English and German logins.
# It stopped on, or asked about, each unusual firewall state tried there. The rules of Tailscale, Kubernetes and a control panel were made by hand.
# No RHEL host was used: in AlmaLinux 9 and 10 containers, with the container detection removed by hand, it called firewalld ordinary, on 10 also without iptables.
# Added after those runs: the tests of user.rules and user6.rules, of the policies allow-host-ipv6 and docker-forwarding, of a comment that ends like a jump, and the note on a firewalld that does not start at boot.
# With these added, the check ran again on that image and stopped on each added fault tried. The tests of these two policies then changed, and an older form of one ufw logging rule was added.
# With those two changes it ran there once more: it called the ordinary ufw, firewalld and Docker states tried there ordinary, as a file or pasted, in English logins, and also with the older logging rule. German logins ran with ufw not yet active and with plain firewalld.
# It then stopped on each service, port, source port, protocol, forward port, masquerade, ICMP block, target or egress zone and each other rich rule tried in these two policies that firewall-cmd took; an icmp-type accept passes. The other added faults were not tried again.
# There the user.rules and user6.rules files that ufw writes on Debian 12 and 13 and Ubuntu 20.04, 22.04 and 24.04 also passed, put on that host and not run on those systems.
# The stop on a line of the nft listing that starts with a number sign was added after all these runs. It has run there with a stand-in for nft only.
# The stops for text that bash cannot write to a temporary file were added later still. With ufw active, a chain of 1500 rules and no room left in /tmp, the check stopped there, with and without an unknown rule.
# The other stops of that kind have run with stand-in commands only.
# It does not read nftables rules on outgoing or forwarded traffic, nor the rules that the tools it knows keep in their own tables and chains.
# One exception: a line that starts with a number sign and is not a warning of nft is a stop in every table and chain.
sudo bash -s <<'EOF' || { case "$?" in 3) echo "READ FIRST: nothing was changed, and every other test passed. A package update can be the cause. Read the lines above, then answer the question below this block." ;; *) echo "STOP: nothing was changed. Run no other block of section 2 on this host. A stop does not mean that the host is unsafe." ;; esac; false; }
stop() { echo "NOT ORDINARY: $*"; exit 1; }
run() { out="$("$@" 2>&1 < /dev/null)" || stop "'$*' failed or is missing: $out"; }
# the chain names of ufw, Docker, Podman, fail2ban, CrowdSec, Tailscale and the direct interface of firewalld, then the drops Docker makes for container addresses
known='^(ufw6?-.+|DOCKER(-.+)?|(NETAVARK|CNI)[-_].+|f2b-.+|CROWDSEC_.+|ts-input|ts-forward|ts-postrouting|(INPUT|FORWARD|OUTPUT|PREROUTING|POSTROUTING)_direct)$'
guard='^ip6? raw PREROUTING (ip6? daddr [0123456789abcdef:.]+ iifname != "(docker0|br.[0123456789abcdef]+)"|ip daddr 127\.0\.0\.1 iifname != "lo") .*drop$'
# Tailscale 1.106.3 adds this one rule to mangle PREROUTING itself
tsmark='^ip6? mangle PREROUTING ct state related,established ct mark (and|&) 0xff0000 != 0x0 counter packets [0123456789]+ bytes [0123456789]+ meta mark set ct mark (and|&) 0xff0000$'
# the only interfaces that the zone docker of firewalld may hold: docker0, and br- with the 12 hex digits of a bridge id
bridges='^ *interfaces:( (docker0|br-[0123456789abcdef]{12}))+ *$'
# Bash may write the text after <<< to a temporary file first. If it cannot, it skips that command, or the whole loop, and goes on: so a stop follows each one below.
room="bash may lack room for a temporary file in /tmp. If so, make room there and run this check again"
command -v grep > /dev/null || stop "grep is missing"
[ "$(grep x <<< x)" = x ] || stop "grep fails, or the one letter for its test could not be written or read back: $room"   # its status 1 also means: no such line
virt="$(systemd-detect-virt --container 2>&1 < /dev/null)"   # prints none on a host
[ "$virt" = none ] && [ ! -e /.dockerenv ] && [ ! -e /run/.containerenv ] || stop "a container, or not known to be a host: systemd-detect-virt says '$virt'"
ufw=missing fwd=missing me=ufw policy=ACCEPT
if command -v ufw > /dev/null; then
  LC_ALL=C LANGUAGE=C run ufw status verbose
  case "$out" in
    "Status: inactive"*) ufw=inactive ;;
    "Status: active"*"Default: allow (incoming)"*) ufw=active ;;
    "Status: active"*"Default: deny (incoming)"*|"Status: active"*"Default: reject (incoming)"*) ufw=active policy=DROP ;;
    *) stop "ufw says: $out" ;;
  esac
fi
if command -v firewall-cmd > /dev/null; then
  fwd="$(firewall-cmd --state 2>&1 < /dev/null)"
  case "$?:$fwd" in "0:running"|"252:not running") ;; *) stop "firewall-cmd --state says: $fwd" ;; esac
fi
case "$ufw, $fwd" in
  "active, missing"|"active, not running"|"inactive, missing"|"inactive, not running") ;;
  "missing, running"|"inactive, running") me=firewalld ;;
  *) stop "ufw is $ufw, firewalld is $fwd" ;;
esac
# A closed list of services that load firewall rules at start, beside the firewall in use. None of them may start at boot: the listings below cannot show what it would load.
case "$me" in ufw) others="firewalld netfilter-persistent iptables ip6tables nftables" ;; *) others="ufw netfilter-persistent iptables ip6tables nftables" ;; esac
# What "systemctl is-enabled" prints, and what it means here. Its status is not used: static, alias and enabled-runtime end with 0 too.
#   disabled, masked, not-found: the service does not start at boot      enabled: it does
#   enabled-runtime (until a restart only), static (another unit may start it), alias (the name of another unit): not known to start and not known to stay off, so no pass for either question
#   any other answer: not known here, so a stop. If it prints nothing, only LoadState not-found or masked counts as an answer.
command -v systemctl > /dev/null || stop "systemctl is missing, so what starts at boot is not known"
boot() { state="$(systemctl is-enabled "$1.service" 2> /dev/null < /dev/null)"; [ "$state" ] || state="$(systemctl show --property=LoadState --value "$1.service" 2> /dev/null < /dev/null)"; }
for s in $others; do
  boot "$s"
  case "$s:$state" in
    *:disabled|*:masked|*:not-found) ;;
    ufw:enabled|ufw:enabled-runtime|ufw:static|ufw:alias)   # a fresh Ubuntu has ufw.service enabled while ufw is off: it loads rules only with ENABLED=yes
      run grep -E '^[[:space:]]*ENABLED=' /etc/ufw/ufw.conf
      [ "${out//\"/}" = ENABLED=no ] || stop "ufw.service would load ufw's rules at the next boot, beside firewalld: it is '$state', and /etc/ufw/ufw.conf sets $out" ;;
    *) stop "$s.service may load other firewall rules at the next boot: systemctl says '$state'. Ask its owner whether it can be disabled" ;;
  esac
done
if [ "$me" = ufw ]; then boot ufw; [ "$state" = enabled ] || stop "ufw.service is not known to start at the next boot, which can leave the host without a firewall: systemctl says '$state'"; fi
run nft list ruleset; rules="$out" table= chain= hook= own=
while read -r line; do
  read -r word a b _ <<< "$line" || stop "a line of the nft listing could not be read back: $room. The line: $line"
  last="${line##* }"
  case "$word" in
    ""|"}") ;;
    "#"*) # the one comment line let through is a warning of nft itself; any other line that starts with this sign may hold a rule, so it is a stop
      case "$line" in "# Warning: "*) ;; *) stop "a line of the nft listing that starts with # and is not a warning of nft, at or after table $table, chain $chain: $line" ;; esac ;;
    type) hook="$line" t=iptables; [[ "$table" != ip6* ]] || t=ip6tables
      case "$line" in *" hook input "*"policy drop"*|*" hook prerouting "*"policy drop"*)
        case "$table $chain" in "ip filter INPUT"|"ip6 filter INPUT") ;; *) stop "a drop policy in table $table, chain $chain" ;; esac
        command -v "$t" > /dev/null || stop "a drop policy in table $table, chain $chain, and $t is missing" ;;
      esac ;;
    table) table="$a $b" hook= own=yes
      case "$table" in
        "ip filter"|"ip nat"|"ip mangle"|"ip raw"|"ip security"|"ip6 filter"|"ip6 nat"|"ip6 mangle"|"ip6 raw"|"ip6 security") own= ;;
        "inet firewalld"|"ip firewalld"|"ip6 firewalld") [ "$me" = firewalld ] || stop "table $table is there, but firewalld does not run" ;;
        "inet f2b-table"|"inet netavark"|"ip crowdsec"|"ip6 crowdsec6"|"ip docker-bridges"|"ip6 docker-bridges") ;;
        *) stop "an nftables table of unknown origin: $table" ;;
      esac ;;
    chain) chain="$a" hook=
      case "$a" in INPUT|PREROUTING|FORWARD|OUTPUT|POSTROUTING) ;; *) [ "$own" ] || [[ "$a" =~ $known ]] || stop "a chain of unknown origin in table $table: $a" ;; esac ;;
    *) # Rules are judged on the input and prerouting hooks in the ip and ip6 tables only: the others do not decide who can open a connection to this host.
       # This judges the rules of the input and prerouting chains themselves. It does not look into the chains of the tools it knows by name, so a rule put by hand into one of those is not seen here.
      case "$own:$hook" in :*" hook input "*|:*" hook prerouting "*)
        [[ " $line" =~ \ (jump|goto)\ [^[:space:]]+$ && "$last" != *\"* && "$last" =~ $known ]] || [[ "$table $chain $line" =~ $guard || "$table $chain $line" =~ $tsmark ]] || stop "a rule of unknown origin in table $table, chain $chain: $line" ;;
      esac ;;
  esac
done <<< "$rules" || stop "the nft listing could not be read back, so its rules were not judged: $room"
for t in iptables ip6tables; do
  input= u=ufw names=ip_tables_names; [ "$t" = iptables ] || u=ufw6 names=ip6_tables_names
  tool=; command -v "$t" > /dev/null && tool=yes
  if [ "$me" = ufw ] || [ "$tool" ]; then
    run "$t" --version; [[ "$out" == *"(nf_tables)"* ]] || stop "$t is not the nf_tables tool: $out"
    run "$t" -S INPUT; input="$out"
  fi
  if command -v "$t-legacy-save" > /dev/null; then
    run "$t-legacy-save"; odd="$(printf '%s\nEND\n' "$out" | LC_ALL=C grep -avE '^(#|\*|COMMIT$|:(INPUT|FORWARD|OUTPUT|PREROUTING|POSTROUTING) ACCEPT |$)')"   # the added line END alone is left: only empty built-in chains
    [ "$odd" = END ] || stop "a legacy rule, chain or policy, or a listing cut short ($t-legacy-save): $odd"
  else
    loaded=; [ ! -e "/proc/net/$names" ] || loaded="$(< "/proc/net/$names")" || stop "/proc/net/$names cannot be read"
    [ -z "$loaded" ] && [[ "$input" != *legacy* ]] || stop "legacy tables are loaded, and $t-legacy-save is missing"
  fi
  [ "$me" = ufw ] || [ "$tool" ] || continue   # firewalld without this tool: the nft listing above judged the policy
  [ "$ufw" != active ] || [[ "$rules" == *"chain $u-before-input {"* ]] || stop "ufw is active, but 'nft list ruleset' does not show its chain $u-before-input"
  [[ "$input" == *"-P INPUT $policy"* ]] || stop "the policy of INPUT is not $policy ($t): $input"
  [[ "$input" == *"-j $u-before-logging-input"*"-j $u-before-input"*"-j $u-after-input"*"-j $u-after-logging-input"*"-j $u-reject-input"*"-j $u-track-input"* ]] ||
    { [ "$ufw" != active ] && [[ "$rules" != *"chain $u-before-input {"* ]]; } || stop "INPUT lacks jumps to ufw's chains ($t): $input"
done
if [ "$me" = ufw ]; then
  for want in IPV6=yes MANAGE_BUILTINS=no; do
    run grep -E "^[[:space:]]*${want%=*}=" /etc/default/ufw
    [ "${out//\"/}" = "$want" ] || stop "/etc/default/ufw does not set $want, but: $out"
  done
  # user.rules and user6.rules, which ufw writes itself. Between its marks RULES and END RULES, each rule must stand in a group under a tuple line, from which ufw reads the rule back. A blank line ends a group.
  # A group is not compared with its tuple line, so a line put by hand inside a group is not seen. Every other line must have a form that ufw 0.36.2 writes: chains, the limit rules, and the logging rules of each level, which only log or return. The state match in place of conntrack, for INVALID, is from ufw before 0.34.
  tuple='^### tuple ### (route:)?(allow|deny|reject|limit)(_log(-all)?)?( [^ ]+){5}( [^ ]+ [^ ]+)?( (in|out)(_[^ ]+)?)?( comment=[0123456789abcdef]+)?$'
  for u in ufw ufw6; do
    f=/etc/ufw/user.rules any=0.0.0.0/0 from=203.0.113.0/24; [ "$u" = ufw ] || f=/etc/ufw/user6.rules any=::/0 from=2001:db8::/32
    { [ -f "$f" ] && [ -r "$f" ]; } || stop "$f is missing or cannot be read"
    hook='(input|output|forward)' n=0 inside= marked= group=
    grouped="^-A $u-user-(logging-)?$hook "
    form="^(\\*filter|COMMIT|:$u-((before-logging|user|user-logging|after-logging)-$hook|logging-(deny|allow)|user-limit(-accept)?) - [[]0:0]"
    form+="|-A $u-user-limit( -m limit --limit 3/minute -j LOG --log-prefix \"[[]UFW LIMIT BLOCK] \"| -j REJECT)|-A $u-user-limit-accept -j ACCEPT|-I $u-user-logging-$hook -j RETURN"
    form+="|-(A|I) $u-((before|after)-logging-$hook|logging-(deny|allow))( -m (conntrack --ctstate|state --state) INVALID)? -j (RETURN|LOG --log-prefix \"[[]UFW (BLOCK|ALLOW|AUDIT|AUDIT INVALID)] \")( -m conntrack --ctstate NEW)?( -m limit --limit 3/min --limit-burst 10)?)\$"
    while IFS= read -r line || [ "$line" ]; do
      n=$((n + 1))
      [[ "$line" == *[![:space:]]* ]] || { group=; continue; }
      case "$line" in
        "### RULES ###") inside=yes marked=yes group= ;;
        "### END RULES ###") inside= group= ;;
        "### tuple ### "*) group=; [ -z "$inside" ] || [[ ! "$line" =~ $tuple ]] || group=yes ;;
        "#"*) ;;
        *) { [ "$group" ] && [[ "$line" =~ $grouped ]]; } || [[ "$line" =~ $form ]] || {
          [[ "$line" =~ $grouped ]] || stop "$f, line $n, has no form that this check knows: $line. Remove nothing: save a copy of the file and ask its owner what the line is for. Lines of your own belong in before.rules and after.rules, which this check shows"
          stop "$f, line $n, is a rule without the tuple line of ufw above it, so ufw show added does not list it and a later ufw command can drop it: $line. One way on that removes nothing: its owner saves a copy of the file, then puts two lines directly above the rule: first an empty line, then a tuple line with the values of the rule itself (action, protocol, port, destination, source port, source, direction). These lines, the rule included, belong between the marks ### RULES ### and ### END RULES ###. For a rule that accepts tcp port 22 from $from only, the tuple line is: ### tuple ### allow tcp 22 $any any $from in"; } ;;
      esac
    done < "$f"
    [ "$marked" ] || stop "$f has no line ### RULES ###, so it is not a file that ufw wrote"
  done
else
  # a rich rule that accepts an icmp-type: the only kind that the two policies known by name may hold. A log or a limit may stand in it.
  icmp='^[[:space:]]+(rich rules: )?rule( (priority|family)=[^ ]+| (source|destination)( NOT| not)? (address|mac|ipset)=[^ ]+)* icmp-type name=[^ ]+ (.* )?accept( limit( [^ ]+=[^ ]+)+)?$'
  run firewall-cmd --get-default-zone; def="$out" before=
  for p in "" --permanent; do
    for q in "--direct --get-all-chains" "--direct --get-all-rules" "--direct --get-all-passthroughs" --get-ipsets; do
      run firewall-cmd $p $q; [ -z "$out" ] || stop "firewall-cmd $p $q lists: $out"
    done
    # The services and ports of a zone, like the allows of ufw, are not judged here: the steps below show them and say what to remove. The forward ports of the zones are named in a note at the end, since they are easily missed.
    run firewall-cmd $p --list-all-zones; all="$out" kind=zone name= target= deftarget= list=
    run firewall-cmd $p --list-all-policies
    on= entry=
    while IFS= read -r line; do   # a policy whose own entry says "disable: yes" is not in force and is left out
      case "$line" in [![:space:]]*) [[ "$entry" == *$'\n  disable: yes\n'* ]] || on+="$entry"; entry= ;; esac
      entry+="$line"$'\n'
    done <<< "$out" || stop "the output of firewall-cmd $p --list-all-policies could not be read back: $room"
    [[ "$entry" == *$'\n  disable: yes\n'* ]] || on+="$entry"
    while IFS= read -r line; do
      case "$line" in
        "==") kind=policy ;;
        [![:space:]]*) name="${line%% *}" line="${line%% *}"
          case "$kind $name" in zone*|"policy allow-host-ipv6"|"policy docker-forwarding") ;; *) stop "a firewalld policy of unknown origin: $name" ;; esac ;;
        *" target: "*) target="$kind ${line##* }"; [ "$kind $name" != "zone $def" ] || deftarget="${line##* }" ;;
        *" interfaces: "?*|*" sources: "?*)
          [ "$kind $name" != "zone docker" ] || [[ "$line" =~ $bridges ]] || stop "zone docker holds an interface or a source that this check does not know as Docker's:$line"
          [ "$target $name" = "zone ACCEPT docker" ] || [ "$target" != "zone ACCEPT" ] || stop "zone $name is in use and its target is ACCEPT"
          # NetworkManager and Docker bind an interface while firewalld runs, without storing that; the default zone covers an unbound one.
          case "$line:$name" in *" interfaces: "*":$def"|*" interfaces: "*":docker") line="  interfaces: " ;; esac ;;
      esac
      # As shipped, neither policy lists a service, a port, a protocol, a forward port, masquerade or an ICMP block. The values of forward ports and rich rules stand on lines of their own, each after a tab.
      case "$kind:$line" in policy:*" services: "?*|policy:*"ports: "?*|policy:*" protocols: "?*|policy:*" masquerade: yes"*|policy:*" icmp-blocks: "?*|policy:*" rich rules: "?*|policy:$'\t'*)
        [[ "$line" =~ $icmp ]] || stop "the firewalld policy $name of this host is not known to this guide, for it lists:$line. Ask its owner what this is for, and whether it can be removed from the running and the stored policy" ;; esac
      list+="$kind $name: ${line%"${line##*[![:space:]]}"}"$'\n'
    done <<< "$all"$'\n==\n'"${on%$'\n'}" || stop "the zones and policies that firewall-cmd $p lists could not be read back: $room"
    [[ "$list" != *"policy allow-host-ipv6: "* || "$list" == *"policy allow-host-ipv6:   target: CONTINUE"$'\n'* ]] || stop "the firewalld policy allow-host-ipv6 of this host is not known to this guide: its target line is not CONTINUE. Ask its owner why, and whether the target CONTINUE can be set again in the running and the stored policy"
    # the policy docker-forwarding of Docker leads to the zone docker only
    [[ "$list" != *"policy docker-forwarding: "* || "$list" == *"policy docker-forwarding:   egress-zones: docker"$'\n'* ]] || stop "the firewalld policy docker-forwarding of this host is not known to this guide: its egress-zones line is not docker alone. Ask its owner what it is for"
    case "$deftarget" in default|DROP|REJECT|%%REJECT%%) ;; *) stop "the default zone $def has target '$deftarget'" ;; esac
    list="$(sort <<< "$list")" || stop "the zones and policies that firewall-cmd $p lists could not be sorted: sort failed or is missing, or $room"
    [ -z "$p" ] || [ "$list" = "$before" ] || stop "firewalld's running and stored settings differ: compare --list-all-zones and --list-all-policies, each with and without --permanent"
    before="$list"
  done
fi
if [ "$me" = ufw ]; then   # last, with an ending of its own: the rules files of ufw beside the copies that its Debian and Ubuntu package ships
  differ=
  for f in before.rules before6.rules after.rules after6.rules before.init after.init; do
    copy="/usr/share/ufw/iptables/$f"; [[ "$f" != *.init ]] || copy="/usr/share/ufw/$f"
    for p in "$copy" "/etc/ufw/$f"; do [ -f "$p" ] && [ -r "$p" ] || stop "$p is missing or cannot be read, so /etc/ufw/$f was not compared"; done
    out="$(diff -a "$copy" "/etc/ufw/$f" 2>&1 < /dev/null)"
    case "$?" in 0) continue ;; 1) ;; *) stop "diff failed or is missing, so /etc/ufw/$f was not compared: $out" ;; esac
    n=0; differ+="/etc/ufw/$f and $copy differ (> stands only in /etc/ufw/$f, < only in the copy of the package):"$'\n'
    while IFS= read -r line; do
      case "$line" in "<"*|">"*) n=$((n + 1)); [ "$n" -gt 10 ] || differ+="  $line"$'\n' ;; esac
    done <<< "$out" || stop "the output of diff for /etc/ufw/$f could not be read back: $room"
    [ "$n" -gt 0 ] || stop "diff failed, so /etc/ufw/$f was not compared: $out"
    [ "$n" -le 10 ] || differ+="  These are 10 of $n lines. Read them all before you answer: sudo diff $copy /etc/ufw/$f"$'\n'
  done
  [ -z "$differ" ] || { printf '%s' "$differ"; exit 3; }
fi
note=
if [ "$me" = firewalld ]; then   # a forward port stands as port=N:proto=... in the listing, or in a rich rule
  forwards="$(printf '%s\n' "$before" | LC_ALL=C grep -aE '^zone .*(port=[0123456789]|forward-port )')"
  case "$?" in 0) note=", and read the note on forward ports above" ;; 1) ;; *) stop "grep failed, so the forward ports of the zones are not known" ;; esac
fi
if [ "$me" = firewalld ]; then boot firewalld; [ "$state" = enabled ] || echo "NOTE: firewalld is not known to start at the next boot: systemctl says '$state'. Do not leave out the last step of this section, sudo systemctl enable firewalld"; fi
[ -z "$note" ] || printf 'NOTE: this check does not judge the forward ports of a zone. One that leads to the SSH port keeps SSH open to every address. Ask the owner of each one below; block 2 says how to remove it:\n%s\n' "$forwards"
echo "ORDINARY: ufw is $ufw, firewalld is $fwd; follow the $me blocks only$note"
EOF
```

After `READ FIRST`, answer: does one of these lines let new incoming traffic reach this host, or drop yours, or does a `<` line hold an accept that this host lacks? No: go on with block 1. Yes, or unsure: treat it as a stop.

If it stops, change nothing: take the printed output to the owner of the host, or to an AI assistant with the firewall's own manual (a fail2ban ban or NetworkManager zone can be harmless). If only a command is missing, or a Debian/Ubuntu host has neither firewall, install that command or ufw and run the check again. The two `DROP` rules of the closing order cause this stop too. Leave them in place until the database is off the host's network. By this guide's inference they are gone after a restart of the host, as [docker.md](docker.md#filter-a-published-port) says for every such rule. The text before firewalld block 2 gives the lines that take them away, for ufw too. Whoever then changes the firewall holds three things: the old rules are saved first, a timed way back is armed before any change, and a new login is tested from a second session before the first is closed.

If you used an earlier form of this guide's firewall commands, which denied or removed access before admitting yours, and SSH no longer answers, use your provider's console; you need a local password there. If you have none, first take a snapshot of the whole disk at your provider, if it offers one (advice, not run). Then set a password from the provider's rescue mode, and start the host normally. That restart stops every service on the host, and settings that were never stored are lost; a container that was started with `--rm`, or that its service or unit deletes, can be lost too. After that restart look at `docker ps -a`, and do not start a container whose name ends in `-closed`. Then run the check above and, if it passes, block 1 for your firewall at the console (with firewalld, also `sudo firewall-cmd --reload`; where Docker runs, first do what the Docker part before firewalld block 2 says), and test a new login with `ssh -o ControlPath=none`. This way back was not run.

Keep your current session open. Test every new login with `ssh -o ControlPath=none`: a shared connection would reuse your open session and not test the firewall. Where the server has both an IPv4 and an IPv6 address, test each: add `-4`, then `-6`. A family you did not admit must fail to connect. Run this block alone first:

```bash
(
# Debian/Ubuntu (ufw), block 1 of 2: admit your own way in first, since ufw may already be active
echo "$SSH_CONNECTION"   # your address as the server sees it, its port, the address of the server, the SSH port you use now
sudo ss -tulnp                                    # what the host serves now: ask its owner which listeners to keep
sudo sshd -T | grep -iE '^(port|listenaddress) '  # the configured SSH port; if the ss line of the running sshd shows another, use that one
# The range must hold the first field and the port must be the last field. Repeat the allow for each other sshd port you keep.
# If the echo prints nothing or may be old (console, root shell, tmux, screen), run it in a new SSH login; at a console, use the address from which your own computer reaches this server (over the internet, the public address of your own network).
# Use a range that covers every address you may come from: a rule for one address passes every test below and, once that address changes, locks you out.
# If your address changes, come in through a VPN or a broker and admit its range. For GCP IAP use the whole documented range, 35.235.240.0/20 (2600:2d00:1:7::/64 for IPv6 VMs); for Azure Bastion, the whole AzureBastionSubnet range.
# If you also connect over IPv6, run the line again with your IPv6 range.
sudo ufw allow proto tcp from REPLACE_WITH_ADMIN_RANGE to any port REPLACE_WITH_SSH_PORT &&
echo 'UFW BLOCK 1 DONE' )
```

`UFW BLOCK 1 DONE` and status 0 mean that the allow succeeded, also while ufw is off and only stores the rule: they do not mean that a firewall is on or that the lists above were printed. Go on only if that line appears and `sudo ufw show added` lists the rule with your own address range and the SSH port you use: block 2 looks for the text you typed, so a mistyped range passes it and can lock you out. The first matching rule wins, so if an older deny or reject above it covers you, delete the new rule and add it again with `ufw prepend allow`. Where ufw is already active, test a new login now with `ssh -o ControlPath=none`, though an older, broader rule may be what admits it.

Add to the next block, before the deny, each starting and ending like its neighbours, an allow for each other listener to keep, your VPN's port and the addresses of other administrators and of jobs that log in over SSH included. If Tailscale runs here with its netfilter management off, also add an allow for each service that you reach over the tailnet, SSH included. To see which it is, run `sudo iptables -S INPUT` and `sudo ip6tables -S INPUT`: while Tailscale manages netfilter, they show a jump to `ts-input`. If Tailscale runs and neither shows it, look for the same jump in `sudo nft list ruleset`; if it is not there either, the management is off. This was read in the source of v1.106.3, not run. Remove every other allow, service or port that is not wanted, and ask its owner first. If this host forwards traffic, such as for VPN clients or containers, add its `ufw route allow` rules first: as shipped, ufw denies forwarded traffic by default. Enabling ufw may drop existing connections such as SSH, so have console access ready before you run this block.

```bash
( own_rule=
# Debian/Ubuntu (ufw), block 2 of 2: only after block 1 succeeded
sudo ufw show added | grep -Fx 'ufw allow from REPLACE_WITH_ADMIN_RANGE to any port REPLACE_WITH_SSH_PORT proto tcp' && own_rule=yes &&   # the rule from block 1; without it nothing below runs
# Remove the # from the next two lines only if this host serves web traffic, and only once its TLS layer runs: where ufw is already active, each opens its port at once.
# [ "$own_rule" ] && sudo ufw allow 80/tcp &&
# [ "$own_rule" ] && sudo ufw allow 443/tcp &&
# your other allows go here, before the deny, each starting like these and ending in &&
[ "$own_rule" ] && sudo ufw delete allow OpenSSH &&             # only if an earlier run of this guide added it: a new rule does not replace an old one
# Delete here every other rule listed by ufw show added that opens the SSH port to any address, such as 22, 22/tcp, ssh or a port range, except one limited to a private interface, such as that of your VPN: write delete before the original rule, so that allow 22/tcp becomes delete allow 22/tcp, and start and end that line like the others.
# Skip a default line whose policy ufw status verbose already shows: on an active ufw, each one stops the firewall for a moment.
[ "$own_rule" ] && sudo ufw default deny incoming &&
[ "$own_rule" ] && sudo ufw default allow outgoing &&           # skip this line too if the host already restricts outbound traffic
[ "$own_rule" ] && sudo env LC_ALL=C LANGUAGE=C ufw enable && sudo env LC_ALL=C LANGUAGE=C ufw status verbose | grep '^Status: active' &&   # over SSH, ufw asks first: answer y
  [ "$own_rule" ] && sudo env LC_ALL=C LANGUAGE=C ufw status verbose | grep -E '^Default: (deny|reject) \(incoming\)' &&   # this must be the last line before the list of stored rules
[ "$own_rule" ] && sudo ufw show added &&
[ "$own_rule" ] && echo 'UFW BLOCK 2 DONE: now judge the list of stored rules above' )
```

The block first looks for block 1's allow in `sudo ufw show added` and stops with status 1, nothing changed, while it is not there; if the list shows your rule with the range written another way, write it that way in the block. Go on only if it prints `Firewall is active and enabled on system startup`, then `Status: active`, then a `Default:` line that starts with `deny (incoming)` or `reject (incoming)`, then the list of stored rules, then a line that starts with `UFW BLOCK 2 DONE`, and if that list holds no rule that the block told you to delete. Over SSH, `ufw enable` first asks `Proceed with operation (y|n)?`. Any answer but yes, or no terminal to answer from, prints `Aborted` and leaves ufw as it was. `ufw enable` still exits with 0 then, so do not read that status as a pass; the block ends with 0 and its `DONE` line only if every step succeeded and ufw is active and denies or rejects incoming traffic by default.

Test a new login with `ssh -o ControlPath=none`, over each address family as above, and have each other administrator and job test one, and test the VPN and kept services from outside, before you close the session. As shipped, ufw 0.36.2 leaves loopback open and handles IPv6 (`IPV6=yes` in `/etc/default/ufw`). A rule that names no address covers IPv6 too; a rule with an IPv4 range does not.

Once no rule opens the SSH port to every address, ufw closes SSH to the world, for the same reason rule 3 in [cloud-firewalls.md](cloud-firewalls.md) keeps it off the cloud firewall: `ufw allow OpenSSH` opens port 22 to every address on the internet. Restrict it to the range you administer from. AWS SSM Session Manager SSH uses the SSM Agent's outbound TLS connection to Session Manager endpoints and needs no inbound port on the managed node; allow outbound HTTPS 443 to the documented endpoints. A tailnet ordinarily needs no inbound internet firewall port for Tailscale, and Tailscale SSH accepts traffic from the tailnet on port 22 ([tailscale.md](tailscale.md)). While Tailscale manages netfilter, through iptables or nftables, its own rules accept tailnet traffic before ufw's, so the tailnet's access control policy is then its firewall. With that turned off (the netfilter modes off and NoDivert in the source of v1.106.3), `INPUT` holds no jump to its chain `ts-input`, so, as this guide's reasoning, ufw's rules judge that traffic: admit there what you need over the tailnet. GCP IAP TCP forwarding requires a cloud ingress allow from `35.235.240.0/20` (`2600:2d00:1:7::/64` for IPv6 VMs) to SSH's default port 22 or its configured port; where an NSG is applied to the target VM subnet, Azure Bastion requires an inbound SSH rule on default port 22 or a custom port with Standard or Premium SKU. Microsoft's best practice scopes that rule's source to the `AzureBastionSubnet` IP address range. As this guide's advice, check the effective host firewall rules for the broker paths; the cited IAP and Bastion pages name no ufw or firewalld rule. Tailscale's page gives an optional one, to help direct connections to a device on its default port: `sudo ufw allow 41641/udp` (not run). See [cloud-firewalls.md](cloud-firewalls.md).

By default, neither firewall protects a port that Docker publishes ([who can reach it](docker.md#who-can-reach-it)). With Docker Engine's default Linux bridge firewall rules, published container traffic is diverted before ufw's rules. Where firewalld is enabled, Docker also creates a zone named `docker` with target `ACCEPT`, and a policy that allows forwarding from any zone to it. So, as this guide's reasoning, the rules of your own zone do not filter such a port either: see [docker.md](docker.md) before relying on the firewall. As this guide's assessment, other modes and paths, including the userland proxy, need separate review in that guide.

RHEL-family systems use firewalld (`firewall-cmd --permanent --add-service=https`, not run, and so on) with the same posture, and that includes SSH: `--add-service=ssh` opens port 22 to every address exactly as `ufw allow OpenSSH` does. Open only the ports the TLS-terminating layer needs; databases and app servers stay unreachable from outside per their guides, unless Docker or Podman publishes their ports.

```bash
(
# firewalld, block 1 of 2: add the narrow rule first.
# Name the zone in each command: without --zone they act on the default zone, which is not
# necessarily the one holding the internet-facing interface.
echo "$SSH_CONNECTION"   # your address as the server sees it, its port, the address of the server, the SSH port you use now
sudo ss -tulnp                                    # what the host serves now: ask its owner which listeners to keep
sudo sshd -T | grep -iE '^(port|listenaddress) '  # the configured SSH port; if the ss line of the running sshd shows another, use that one
sudo firewall-cmd --get-active-zones              # find the zone your public interface is in
sudo firewall-cmd --get-default-zone              # an interface that no active zone lists is in this one
sudo firewall-cmd --list-all-zones                # the rules of every zone
# A zone whose sources line holds your address restricts your traffic: as the reasoning of this guide, add your rule to that zone too.
# At priority 0 a reject or drop rich rule is applied before an accept: look for an older one in this zone that covers you.
# If one does, write after the word rule in yours a priority lower than that of the older rule, such as priority="-1" if it has none, in each family: lower numbers are applied first.
# If firewalld refuses priority in a rich rule, stop: once its owner agrees, remove the older rule instead, with --permanent --remove-rich-rule, then add yours without priority.
# The range must hold the first field and the port must be the last field. Repeat the allow for each other sshd port you keep.
# If the echo prints nothing or may be old (console, root shell, tmux, screen), run it in a new SSH login; at a console, use the address from which your own computer reaches this server (over the internet, the public address of your own network).
# Use a range that covers every address you may come from: a rule for one address passes every test below and, once that address changes, locks you out.
# If your address changes, come in through a VPN or a broker and admit its range. For GCP IAP use the whole documented range, 35.235.240.0/20 (2600:2d00:1:7::/64 for IPv6 VMs); for Azure Bastion, the whole AzureBastionSubnet range.
# The family must match the range: write family="ipv6" for an IPv6 range, and run the line once for each family you connect over.
sudo firewall-cmd --permanent --zone=REPLACE_WITH_PUBLIC_ZONE --add-rich-rule='rule family="ipv4" source address="REPLACE_WITH_ADMIN_RANGE" port port="REPLACE_WITH_SSH_PORT" protocol="tcp" accept' &&
echo 'FIREWALLD BLOCK 1 DONE' )
```

`FIREWALLD BLOCK 1 DONE` and status 0 mean that the new rule is stored, although nothing is protected before the reload in block 2. Go on only if that line appears and `sudo firewall-cmd --permanent --zone=REPLACE_WITH_PUBLIC_ZONE --list-rich-rules` lists it with your own address range and the SSH port you use: block 2 looks for the text you typed, so a mistyped range passes it and can lock you out. The rule is only stored so far, so a login that works now proves nothing about it: an older allow admits you. Only the login test after block 2 tests it. Do not run the state check again before block 2: it stops while this rule is only stored. Before the next block, add such a rule for the range of each other administrator and of each job that logs in over SSH, and permanently open each other service to keep, with `--permanent --zone=REPLACE_WITH_PUBLIC_ZONE --add-service=NAME`, or with `--add-port=PORT/tcp` (or `/udp`) in place of `--add-service=NAME` where firewalld has no service for it. Permanently remove every other allow, service, port, source port, protocol or forward port that is not wanted, and ask its owner first.

**Where Docker runs, update Docker Engine to the latest release before any firewalld reload.** That release was 29.10.2 when checked in December 2026. [Docker's advisory](https://github.com/advisories/GHSA-x4rx-4gw3-53p4) names a fixed flaw: after a reload, a remote host with a route to a Docker bridge network could reach published ports at container addresses, also those published only to a loopback address.

Before you update Engine, restart the daemon, or stop or replace a container, look whether it was started with `--rm`: `docker inspect -f '{{.HostConfig.AutoRemove}}' REPLACE_WITH_CONTAINER_NAME` prints `true` for one. Docker deletes such a container when it stops, with everything that it alone holds, the values given with `-e` among them. Docker's [`docker run` page](https://docs.docker.com/reference/cli/docker/container/run/) says that volumes without a name are removed with it, and that a volume with a name is not. In a run of 29 December 2026 a restart of Docker deleted one; an Engine update was not run.

If a service or unit starts it, whatever the answer, first take the steps of [docker.md](docker.md#before-an-ordinary-update): by this guide's inference it can delete the container when Docker restarts (not run). After `true`, an error or any other answer, do not stop it: first take those steps, which save its settings and its data. With no such service or unit, after `false` a stop deletes nothing, except what lies in a `tmpfs` mount ([the copy point of the closing order](docker.md#the-closing-order)). Where a step replaces the container, save its settings first with [the saving block](docker.md#the-saving-block) there. Then take its restart policy away before the stop, as [docker.md](docker.md#before-an-ordinary-update) says.

**Docker can reload firewalld as it starts, before block 2.** By [the source of v28.3.3](https://github.com/moby/moby/blob/v28.3.3/libnetwork/iptables/firewalld.go#L84-L101), it does so when its zone `docker` or its forwarding policy was missing and it added one. That was not read at 29.10.2 and not run. All your stored rules and removals are then in force already, a mistyped range included. So keep your session open, and test a new login with `ssh -o ControlPath=none` directly after the update and after the restart. With rootful Podman, also run the `podman` command below then.

When each such container is made anew without `--rm`, and the steps for each one that a service or unit starts are done, write down what runs, as [Before an ordinary update](docker.md#before-an-ordinary-update) says, and start again afterwards only what is on that list. Make anew, as [the closing order](docker.md#the-closing-order) says, only one that the order ended. Then, not while a closing order is unfinished, update Engine and check the running version with `docker version --format '{{.Server.Version}}'`: as this guide's reasoning, an update alone may not restart the daemon. If it still shows the old version, run `sudo systemctl restart docker`, which can interrupt your containers. Before a jump to a new major version, read Docker's release notes: [those for 29.0](https://docs.docker.com/engine/release-notes/29/) warn of breaking changes. This guide has not tried a way back to an older Engine. If you already reloaded firewalld on an older Engine, a restart of the daemon is also the workaround that the advisory names. Then see that the version is the new one, and look at `docker ps -a`: a container without a restart policy can stay stopped. Start one that is on your list with `docker start`. Leave the firewalld reload check of [docker.md](docker.md) for the time after block 2 and its login test, because it reloads firewalld itself.

**If your install route does not offer the latest Engine,** section 1 of [docker.md](docker.md) names the route to it. If you stay with your distribution's package, install its newest update. Run block 2 only when your distribution's security notices say that this package has the fix for CVE-2025-54388 or never had the flaw. Until then SSH stays as open as it was: restrict it in your provider's firewall, as [cloud-firewalls.md](cloud-firewalls.md) shows, which needs no firewalld reload.

Where rootful Podman containers run, each firewalld reload, block 2's and the one above for a locked-out reader included, deletes the firewall rules they need: run `sudo podman network reload --all` after it. This guide has not checked what ufw or firewalld does with a port that Podman publishes. Test each such port from outside over IPv4 and IPv6, and publish on `127.0.0.1` each one that nobody outside needs (not run).

**If you closed a database on the host's network with the two `INPUT` rules of [the closing order](docker.md#the-closing-order),** the reload in block 2 may delete them (not run). By this guide's inference they are also gone after a restart of the host. Directly after block 2, after each later reload and after each restart, look for both as root with `iptables -S INPUT` and `ip6tables -S INPUT`. Set a missing one again: `iptables -I INPUT ! -i lo -p tcp --dport REPLACE_WITH_DATABASE_PORT -j DROP`, or the same line with `ip6tables`. Keep the restart policy of that database container at `no`, as [docker.md](docker.md#filter-a-published-port) says for every such rule, and then test the port from another machine, over IPv4 and IPv6. Once `docker ps` no longer shows the old one, and `ss -ltn` shows the port on `127.0.0.1` only or not at all, take both rules away: `iptables -D INPUT ! -i lo -p tcp --dport REPLACE_WITH_DATABASE_PORT -j DROP` and `ip6tables -D INPUT ! -i lo -p tcp --dport REPLACE_WITH_DATABASE_PORT -j DROP`. Then test the port from another machine, over IPv4 and IPv6.

```bash
( own_rule=
# firewalld, block 2 of 2: only after block 1 succeeded and, where Docker runs, only once the latest Docker Engine release runs or your distribution says that its package has the fix, as the text above says.
# Where an earlier run enabled the ssh service, a rich rule does not supersede it, so remove it.
# If the zone also opens your sshd port to every address as PORT/tcp, first run: sudo firewall-cmd --permanent --zone=REPLACE_WITH_PUBLIC_ZONE --remove-port=PORT/tcp
# If a listed forward port leads to it, first run, adding :toaddr=ADDRESS if listed: sudo firewall-cmd --permanent --zone=REPLACE_WITH_PUBLIC_ZONE --remove-forward-port=port=PORT:proto=tcp:toport=SSH_PORT
# Use the zone that the state check's note names. A forward port in a rich rule needs this instead, since the command above reports success and removes nothing: sudo firewall-cmd --permanent --zone=ZONE --remove-rich-rule='THE WHOLE RULE AS LISTED'. After this block, list that zone again: the forward port or rule must be gone
sudo firewall-cmd --permanent --zone=REPLACE_WITH_PUBLIC_ZONE --list-rich-rules | grep -F 'source address="REPLACE_WITH_ADMIN_RANGE" port port="REPLACE_WITH_SSH_PORT" protocol="tcp" accept' && own_rule=yes &&   # the stored rule from block 1; without it nothing below runs
[ "$own_rule" ] && sudo firewall-cmd --permanent --zone=REPLACE_WITH_PUBLIC_ZONE --remove-service=ssh && sudo firewall-cmd --reload &&   # --permanent writes the stored config only; nothing changes until the reload; if this or the removal fails, the block stops here with that status
  [ "$own_rule" ] && sudo firewall-cmd --zone=REPLACE_WITH_PUBLIC_ZONE --list-all &&   # This zone must be the one that lists your public interface; the default zone counts only when no active zone lists that interface. Confirm nothing reaches the SSH port (22 unless block 1 showed another) from an unauthorized source: no ssh (or other) service, port or port range covering it, no forward port that leads to it, no source port or protocol for tcp, no protocol-wide or broad-source rule, the zone target is not ACCEPT, only the admin rich rules you added match; check other applicable zones too
[ "$own_rule" ] && echo 'FIREWALLD BLOCK 2 DONE: now judge the zone listed above' )
```

The block first looks for block 1's stored rule and stops with status 1, nothing changed, while the zone holds none that accepts your range on your SSH port. `FIREWALLD BLOCK 2 DONE: now judge the zone listed above` means only that the steps ran and the zone was listed: judge the list against the last comment. If it shows more, remove that entry from the stored settings, then run this block again.

Test a new login with `ssh -o ControlPath=none`, over each address family as above, and have each other administrator and job test one, and test the VPN and kept services from outside, before you close the session. Then run `sudo systemctl enable firewalld`: a disabled service does not start by itself, so a restart can leave the host without firewalld. Where Docker runs, now run the firewalld reload check in section 4 of [docker.md](docker.md), which reloads firewalld again.

Last, run the inventory in section 4: for each open line, is it wanted? If a Docker container holds one that is not, take [the closing order](docker.md#the-closing-order) at once.

## 3. Brute-force protection and updates

- fail2ban ([github.com/fail2ban/fail2ban](https://github.com/fail2ban/fail2ban)) bans repeated authentication failures against SSH and login panels. CrowdSec ([crowdsec.net](https://www.crowdsec.net/)) is the alternative: its `crowdsecurity/sshd` collection detects SSH brute force. As this guide's assessment, CrowdSec blocks an address only once one of its remediation components runs too.
- Exempt your admin range, and the addresses of jobs that log in, from bans before the tests in section 4. Those tests fail logins on purpose from your own address, so, as this guide's reasoning, they can get you banned. In fail2ban, list your IPv4 and IPv6 ranges in `ignoreip` under `[DEFAULT]` in `jail.local`, then run `sudo fail2ban-client reload`: with fail2ban 1.1.0 on Ubuntu 26.04, this guide saw an edited `ignoreip` apply only after that. This guide has not checked whether a reload keeps current bans. The 1.1.0 `jail.conf` sets a ban after 5 failures within 10 minutes. In CrowdSec, use an AllowList, which takes addresses and CIDR ranges.
- Automate security patches: `unattended-upgrades` on Debian/Ubuntu, `dnf-automatic` on RHEL-family systems. Configure them to install updates: on Ubuntu noble, the unattended-upgrades post-install script writes `20auto-upgrades` when `enable_auto_updates` is true, and `apt-daily-upgrade.timer` runs `apt.systemd.daily install`, which invokes `unattended-upgrade` when its periodic interval permits. Its Ubuntu allowed origins include the release and security pockets; inspect local origins and periodic settings. On CentOS Stream 9, `dnf-automatic` is a packaged subpackage. Upstream DNF 4.14.0 ships the cited `automatic.conf` defaults (`apply_updates = no` and `upgrade_type = default`) and timers; with that configuration the generic timer does not install updates. CentOS Stream 9 applies downstream dnf-automatic patches this guide has not reviewed, so its packaged defaults remain unestablished. Enable `dnf-automatic-install.timer` to install updates, and set `upgrade_type = security` when only advisory-backed security upgrades are intended. Package defaults on other Debian and RHEL-family releases remain unestablished. As this guide's reasoning, an update can restart the service it updates, such as the container engine or firewalld, and settings never stored there are then lost. So where Docker runs, first make each container that was started with `--rm` anew, and see to each one that a service or unit starts, whatever `AutoRemove` answers, as [docker.md](docker.md#before-an-ordinary-update) shows. After such an update look at `docker ps -a`, and hold automatic updates while a closing order is not finished (not run).

## 4. Verify

REASONED: listener and firewall inventory; no run on an authorized target host is recorded in this guide. For a host that section 2's check stops, this block and the next two promise nothing. Expectations follow the cited iproute2, UFW and firewalld sources; the authoring environment has no authorized target host. Per the guide's cited sudo sudoers manual, secure_path entry, where sudoers sets `secure_path`, sudo looks `ss` up in that path instead of your PATH, so the block's `command -v ss` check can refuse although sudo would find `ss`, or pass and then end with status 3 when sudo cannot run it. Per the guide's cited sudo sudoers manual, secure_path entry, where sudoers sets `secure_path`, sudo looks `ufw` up there too, so the `command -v ufw` check and its `/usr/sbin/ufw` fallback can refuse although sudo would find `ufw`, or pass and then end with status 3 when sudo cannot run it. The same holds for its `firewall-cmd` and `nft` checks. Where ufw is the firewall, this block must print `Status: active`. If ufw is inactive or not found, the block says so and asks whether firewalld runs. If firewalld runs, it lists the zones for you to judge. If not, it lists the nftables rules where it can and ends with status 3, because it does not judge them. It also ends with status 3 if an active ufw does not deny or reject incoming traffic by default. Status 0 means that every list was printed and that ufw reports such a state or firewalld runs, not that the rules are loaded or narrow enough: for ufw, run section 2's check again, which reads whether `INPUT` holds ufw's jumps, and read `sudo ufw show raw`. With ufw active this block lists ufw's rules only, so it does not show an older accept outside ufw; the probe from outside is what shows it. On GitHub's `ubuntu-26.04` runner image 20261214.36.1 (27 December 2026 UTC), with ufw active and an older accept made with `iptables`, this block ended with 0 and the probe printed `FINDING`.

```bash
(                                 # a subshell, so the exit below ends only the subshell; run it on the host you are checking
  set +e                          # errexit off here, so a command that fails is recorded below instead of ending the block
  set -- 0 ""                     # the status of the block so far: 3 (a command failed, or no firewall was shown to be in force) outranks 2 (a sudo or ss check refused), which outranks 0; then the lists printed so far, which the last line names
  if command -v sudo > /dev/null && command -v ss > /dev/null; then
    # IPv4, then IPv6, TCP and UDP listeners: only intended ones, on intended addresses
    if sudo ss -4 -tulnp; then set -- "$1" "$2, IPv4 listeners"; else echo "ss -4 exit $?: the IPv4 listener list failed; inconclusive"; set -- 3 "$2"; fi
    # as the reasoning of this guide, not tested, a *:port line in this second list may accept IPv4 too
    if sudo ss -6 -tulnp; then set -- "$1" "$2, IPv6 listeners"; else echo "ss -6 exit $?: the IPv6 listener list failed; inconclusive"; set -- 3 "$2"; fi
  else
    command -v sudo > /dev/null || echo "sudo is not installed here; not listing sockets"
    command -v ss > /dev/null || echo "ss is not installed here; not listing sockets"
    case "$1" in 0) set -- 2 "$2" ;; esac
  fi
  ufw_says=missing                # stays so if ufw is not found
  if ! command -v sudo > /dev/null; then
    echo "sudo is not installed here, so no firewall was read; not checking"; ufw_says=unread   # the status is 2 already
  elif command -v ufw > /dev/null || [ -x /usr/sbin/ufw ]; then
    if ufw_says="$(sudo env LC_ALL=C LANGUAGE=C ufw status verbose)"; then
      printf '%s\n' "$ufw_says"   # Status: active and default deny incoming; then sudo ufw show raw (status verbose omits rules loaded from /etc/ufw, and can stay the same after INPUT was emptied): every allowance that can reach the SSH port, 22 by default (a rule for that port OR a broader "from <range> to any" allow) is scoped to your admin range, never Anywhere
      set -- "$1" "$2, ufw status"
    else
      echo "ufw status exit $?: the firewall status failed; inconclusive"; set -- 3 "$2"; ufw_says=unread
    fi
  fi
  case "$ufw_says" in
    unread) ;;
    "Status: active"*"Default: deny (incoming)"*|"Status: active"*"Default: reject (incoming)"*) ;;
    "Status: active"*) echo "ufw is active, but does not deny or reject incoming traffic by default"; set -- 3 "$2" ;;
    "Status: inactive"*|missing)
      echo "ufw is inactive or was not found here; looking for another firewall"
      if command -v firewall-cmd > /dev/null && sudo firewall-cmd --state && sudo firewall-cmd --list-all-zones; then
        echo "firewalld is running: judge its zones as section 2 shows"
        set -- "$1" "$2, firewalld zones"
      else
        echo "firewalld is not running here, or its zones could not be listed; no firewall is shown to be in force"
        set -- 3 "$2"
        if command -v nft > /dev/null || [ -x /usr/sbin/nft ]; then
          # any rules listed here may filter, but this block does not judge them, so its status stays 3
          if sudo nft list ruleset; then set -- 3 "$2, nftables rules"; else echo "nft exit $?: the nftables list failed"; fi
        else
          echo "nft is not installed here; not listing nftables rules"
        fi
      fi ;;
    *) echo "ufw printed no status that this block knows; inconclusive"; set -- 3 "$2" ;;
  esac
  case "$2" in
    "") echo "block exit $1; nothing was listed, so there is nothing to judge" ;;
    *) echo "block exit $1; not classified, so judge each list against the comments: ${2#, }" ;;
  esac
  exit "$1"
)
```

```bash
# REASONED: disallowed-source SSH reachability follows the cited netcat, BusyBox, UFW and firewalld sources; no external probe machine is available in the authoring environment.
# Run this block from an address outside the admin range, once for each public address of the server, IPv4 and IPv6:
# SSH can be closed on one and open on the other. It never exits 0: a connection is the finding (1), and
# any failure to connect is inconclusive (3), because a refusal or timeout alone does not show that the host
# firewall denied it; it exits 2 if it refuses its input. If sshd listens on another port, write that port in
# place of 22 in the nc line and its message.
(                                 # a subshell, so your own script arguments are untouched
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
    *) if nc -vz -w 3 "$1" 22; then   # from an address outside the admin range: must fail to connect
         echo "FINDING: port 22 accepted a connection from this address; block exit 1"; exit 1
       else
         echo "nc exit $?: no connection; inconclusive, so confirm SSH works from an allowed source and read the effective firewall rules; block exit 3"; exit 3
       fi ;;
    # as the assessment of this guide, a refusal or timeout only means THIS connection failed, not that the host firewall denied it (a host with
    # no sshd listening refuses too): confirm SSH works from an allowed source and read ufw status or --list-all
    # for the effective rule. A local error, an unsupported option (BusyBox small nc lacks -v; its 1.10-compatible applet lists it), or exit 1 with no
    # output at all is inconclusive as the assessment of this guide; it does not establish a remote firewall result
  esac
)
```

```bash
# Run this block from a second terminal before closing your working session. Both checks are read-and-judge, and
# neither ssh exit status is a result: the keys-only check passes by failing, and the MFA check is judged by
# its prompts, so the block never exits 0: it ends with 3, not classified, or with 2 if ssh is missing.
# Exempt your admin range from bans first, as section 3 shows. Replace user@host in both ssh lines: a timeout or a
# name error tested nothing. Make sure that the host key is the one of this server, as the SSH check in post-quantum.md does:
# another server that takes only keys gives the same answer. Then repeat the first ssh line with root@host. Where the server has both an IPv4 and an IPv6 address, run the block once with -4 and
# once with -6 added to both ssh lines.
(                                 # a subshell, so the exit below ends only the subshell
  set +e                          # errexit off here, so the expected failure of the keys-only check does not end the block before the MFA check
  command -v ssh > /dev/null || { echo "ssh is not installed here; not testing; block exit 2"; exit 2; }
  # If sshd listens on another port, add -p PORT to both ssh lines.
  # guard-conventions: allow probe of an illustrative user@host; no reader-substituted placeholder in the argv of this probe
  ssh -o ControlPath=none -o PreferredAuthentications=password -o PubkeyAuthentication=no user@host   # keys-only: require immediate failure with NO password prompt AND a Permission denied (...) method list naming neither password nor keyboard-interactive. As the reasoning of this guide, the client prints the remaining methods of the server in that list; "Permission denied (publickey)" is expected when only publickey remains; a password prompt or a method list naming either method means that path is still on
  # guard-conventions: allow probe of an illustrative user@host; no reader-substituted placeholder in the argv of this probe
  ssh -o ControlPath=none user@host                     # with PAM MFA: the key is accepted, then a code is required before a shell. Also confirm a wrong or omitted code is REJECTED, that unenrolled users are denied (drop nullok), and that Duo fails closed (failmode=secure), per mfa.md; otherwise the factor is optional, not mandatory
  echo "block exit 3; both ssh results are not classified, so judge them against the comments"
  exit 3
)
```

REASONED: preceding block; key-only login and PAM MFA comparisons follow the cited OpenSSH, TOTP and Duo sources; no authorized target host is available in the authoring environment, and no exposed/fixed result is recorded. Run the SSH test from a second terminal before closing your working session. The inventory and the disallowed-source SSH reachability probe in the first two blocks carry their own declarations. The second block's `nc -vz -w 3` form is sourced for Ubuntu noble netcat-openbsd; CentOS Stream 9 packages Ncat 7.92 as an `nc` alternative, but this guide has not established the packaged version's option behaviour. Check the installed `nc` variant before treating that probe as evidence.

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- OpenSSH sshd_config manual: https://man.openbsd.org/sshd_config
- OpenSSH sshd(8) manual, for `-t`, `-T`, `-C` and a command-line port that overrides `Port` (checked December 2026): https://man.openbsd.org/sshd.8
- OpenSSH ssh(1) manual, ENVIRONMENT, for the four fields of `SSH_CONNECTION`, and for `-4` and `-6` (checked December 2026): https://man.openbsd.org/ssh.1
- CentOS Stream 9 OpenSSH patch identifier, at 0b69a3828606595828fc3b878a7c70652303ad67 (checked October 2026): https://gitlab.com/redhat/centos-stream/rpms/openssh/-/blob/0b69a3828606595828fc3b878a7c70652303ad67/openssh.spec#L135-L135
- cloud-init 20.1 default sshd_config path, at 20.1 (checked October 2026): https://github.com/canonical/cloud-init/blob/20.1/cloudinit/ssh_util.py#L17-L18
- OpenSSH 8.1 adjacent server keyword entries, at V_8_1_P1 (checked October 2026): https://github.com/openssh/openssh-portable/blob/V_8_1_P1/sshd_config.5#L793-L804
- OpenSSH 8.0 plain `sshd -T`, which tests with a blank connection, at V_8_0_P1 (checked December 2026): https://github.com/openssh/openssh-portable/blob/V_8_0_P1/sshd.c#L1839-L1848
- OpenSSH 8.0 `Match` tests and their error for a missing attribute, at V_8_0_P1 (checked December 2026): https://github.com/openssh/openssh-portable/blob/V_8_0_P1/servconf.c#L1001-L1163
- OpenSSH 8.0 attributes that `-C` takes, at V_8_0_P1 (checked December 2026): https://github.com/openssh/openssh-portable/blob/V_8_0_P1/servconf.c#L2238-L2267
- OpenSSH 7.9 plain `sshd -T`, which tests with a blank connection, at V_7_9_P1 (checked December 2026): https://github.com/openssh/openssh-portable/blob/V_7_9_P1/sshd.c#L1880-L1889
- OpenSSH 7.9 `Match` tests and their error for a missing attribute, at V_7_9_P1 (checked December 2026): https://github.com/openssh/openssh-portable/blob/V_7_9_P1/servconf.c#L988-L1150
- OpenSSH 7.9 attributes that `-C` takes, at V_7_9_P1 (checked December 2026): https://github.com/openssh/openssh-portable/blob/V_7_9_P1/servconf.c#L2220-L2249
- OpenSSH server Include entry, at V_8_2_P1 (checked October 2026): https://github.com/openssh/openssh-portable/blob/V_8_2_P1/sshd_config.5#L805-L817
- OpenSSH 8.2 server ChallengeResponseAuthentication entry, at V_8_2_P1 (checked December 2026): https://github.com/openssh/openssh-portable/blob/V_8_2_P1/sshd_config.5#L388-L393
- OpenSSH 8.2 server KbdInteractiveAuthentication entry, at V_8_2_P1 (checked December 2026): https://github.com/openssh/openssh-portable/blob/V_8_2_P1/sshd_config.5#L860-L870
- OpenSSH 8.2 server UsePAM entry, at V_8_2_P1 (checked December 2026): https://github.com/openssh/openssh-portable/blob/V_8_2_P1/sshd_config.5#L1674-L1689
- OpenSSH 8.6 server ChallengeResponseAuthentication entry, at V_8_6_P1 (checked December 2026): https://github.com/openssh/openssh-portable/blob/V_8_6_P1/sshd_config.5#L387-L392
- OpenSSH 8.6 server UsePAM entry, at V_8_6_P1 (checked December 2026): https://github.com/openssh/openssh-portable/blob/V_8_6_P1/sshd_config.5#L1747-L1762
- OpenSSH 8.6 server ChallengeResponseAuthentication default, at V_8_6_P1 (checked December 2026): https://github.com/openssh/openssh-portable/blob/V_8_6_P1/servconf.c#L368-L369
- OpenSSH 8.7 server KbdInteractiveAuthentication entry, with the deprecated alias, at V_8_7_P1 (checked December 2026): https://github.com/openssh/openssh-portable/blob/V_8_7_P1/sshd_config.5#L880-L892
- OpenSSH 8.7 server ChallengeResponseAuthentication alias, at V_8_7_P1 (checked December 2026): https://github.com/openssh/openssh-portable/blob/V_8_7_P1/servconf.c#L598-L598
- OpenSSH first-obtained-value rule, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/sshd_config.5#L51-L51
- OpenSSH lexical Include order, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/sshd_config.5#L1006-L1012
- Ubuntu focal stock sshd_config include, at 1b842ea8f368b6c7a913ae9e3f253107fb0aa1cc (checked October 2026): https://git.launchpad.net/ubuntu/+source/openssh/tree/sshd_config?id=1b842ea8f368b6c7a913ae9e3f253107fb0aa1cc#n13
- Ubuntu focal source version, at 1b842ea8f368b6c7a913ae9e3f253107fb0aa1cc (checked October 2026): https://git.launchpad.net/ubuntu/+source/openssh/tree/debian/changelog?id=1b842ea8f368b6c7a913ae9e3f253107fb0aa1cc#n1
- Ubuntu focal source changelog for drop-in packaging, at 1b842ea8f368b6c7a913ae9e3f253107fb0aa1cc (checked October 2026): https://git.launchpad.net/ubuntu/+source/openssh/tree/debian/changelog?id=1b842ea8f368b6c7a913ae9e3f253107fb0aa1cc#n4
- CentOS Stream 9 sshd_config include patch, at 0b69a3828606595828fc3b878a7c70652303ad67 (checked October 2026): https://gitlab.com/redhat/centos-stream/rpms/openssh/-/blob/0b69a3828606595828fc3b878a7c70652303ad67/openssh-7.7p1-redhat.patch#L69-L71
- CentOS Stream 9 OpenSSH patch application, at 0b69a3828606595828fc3b878a7c70652303ad67 (checked October 2026): https://gitlab.com/redhat/centos-stream/rpms/openssh/-/blob/0b69a3828606595828fc3b878a7c70652303ad67/openssh.spec#L444-L444
- cloud-init drop-in selection and writing, at 26.2 (checked October 2026): https://github.com/canonical/cloud-init/blob/26.2/cloudinit/ssh_util.py#L548-L586
- cloud-init ssh_pwauth value handling, at 26.2 (checked October 2026): https://github.com/canonical/cloud-init/blob/26.2/cloudinit/config/cc_set_passwords.py#L60-L90
- cloud-init ssh_pwauth call site, at 26.2 (checked October 2026): https://github.com/canonical/cloud-init/blob/26.2/cloudinit/config/cc_set_passwords.py#L255-L255
- cloud-init 20.1 main-file update, at 20.1 (checked October 2026): https://github.com/canonical/cloud-init/blob/20.1/cloudinit/ssh_util.py#L338-L348
- cloud-init 20.1 ssh_pwauth value handling, at 20.1 (checked October 2026): https://github.com/canonical/cloud-init/blob/20.1/cloudinit/config/cc_set_passwords.py#L97-L122
- cloud-init 20.1 ssh_pwauth call site, at 20.1 (checked October 2026): https://github.com/canonical/cloud-init/blob/20.1/cloudinit/config/cc_set_passwords.py#L230-L232
- cloud-init 20.1 change of every matching line, at 20.1 (checked December 2026): https://github.com/canonical/cloud-init/blob/20.1/cloudinit/ssh_util.py#L351-L387
- cloud-init 20.1 frequency of the password module, at 20.1 (checked December 2026): https://github.com/canonical/cloud-init/blob/20.1/cloudinit/config/cc_set_passwords.py#L49-L49
- cloud-init 26.2.1 test for the `Include` line, at 26.2.1 (checked December 2026): https://github.com/canonical/cloud-init/blob/26.2.1/cloudinit/ssh_util.py#L548-L569
- cloud-init 26.2.1 change of every matching line, at 26.2.1 (checked December 2026): https://github.com/canonical/cloud-init/blob/26.2.1/cloudinit/ssh_util.py#L589-L632
- cloud-init 26.2.1 frequency of the password module, at 26.2.1 (checked December 2026): https://github.com/canonical/cloud-init/blob/26.2.1/cloudinit/config/cc_set_passwords.py#L25-L30
- Docker default Linux firewall integration, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/packet-filtering-firewalls.md#L11-L32
- Docker and ufw published-port behaviour, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/packet-filtering-firewalls.md#L90-L102
- Docker and firewalld, the `docker` zone and the forwarding policy, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked December 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/packet-filtering-firewalls.md#L77-L88
- Docker advisory on container rules after a firewalld reload, affected releases and workarounds, as updated 10 September 2025 (checked December 2026): https://github.com/advisories/GHSA-x4rx-4gw3-53p4
- Docker `run` options, `--rm` with its anonymous volumes, and named ones that stay (checked December 2026): https://docs.docker.com/reference/cli/docker/container/run/
- Docker Engine 29.10.2, the latest release when checked in December 2026 (release tag docker-v29.10.2): https://github.com/moby/moby/releases/tag/docker-v29.10.2
- Docker Engine 29 release notes, for the caution about breaking changes in 29.0 (checked December 2026): https://docs.docker.com/engine/release-notes/29/
- Moby v28.3.3 source, the firewalld reload at the start of the daemon (pinned tag v28.3.3, checked December 2026): https://github.com/moby/moby/blob/v28.3.3/libnetwork/iptables/firewalld.go#L84-L101
- AWS Session Manager SSH tunnel (rolling) (checked October 2026): https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-getting-started-enable-ssh-connections.html#session-manager-getting-started-enable-ssh-connections
- AWS Session Manager managed-node outbound HTTPS prerequisites (rolling) (checked October 2026): https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-prerequisites.html#session-manager-prerequisites
- Google Cloud IAP TCP forwarding firewall source and SSH port (rolling) (checked October 2026): https://docs.cloud.google.com/iap/docs/using-tcp-forwarding#create-firewall-rule
- Azure Bastion target VM subnet NSG rule, at 8ef1ae8a3759ddb2ed2e437bf38083aa2268c39f (checked October 2026): https://github.com/MicrosoftDocs/azure-docs/blob/8ef1ae8a3759ddb2ed2e437bf38083aa2268c39f/articles/bastion/bastion-nsg.md#L77-L84
- Tailscale firewall ports, and the optional `ufw allow 41641/udp` (rolling) (checked December 2026): https://tailscale.com/docs/reference/faq/firewall-ports
- Tailscale SSH tailnet port 22 (rolling) (checked October 2026): https://tailscale.com/docs/features/tailscale-ssh#why-it-matters
- Tailscale v1.106.3 source, the chain names `ts-input`, `ts-forward` and `ts-postrouting` that the check in section 2 knows (pinned tag v1.106.3, checked December 2026): https://github.com/tailscale/tailscale/blob/v1.106.3/util/linuxfw/iptables_runner.go#L179-L210
- Tailscale v1.106.3 source, the rule that restores a connection mark in `mangle PREROUTING`, which the check in section 2 knows (pinned tag v1.106.3, checked December 2026): https://github.com/tailscale/tailscale/blob/v1.106.3/util/linuxfw/iptables_runner.go#L558-L576
- Tailscale v1.106.3 source, its jump at the first place of `INPUT`, and the rules that accept what arrives on its interface, IPv4 and IPv6 (pinned tag v1.106.3, checked December 2026): https://github.com/tailscale/tailscale/blob/v1.106.3/util/linuxfw/iptables_runner.go#L137-L175 ; https://github.com/tailscale/tailscale/blob/v1.106.3/util/linuxfw/iptables_runner.go#L226-L233 ; https://github.com/tailscale/tailscale/blob/v1.106.3/util/linuxfw/iptables_runner.go#L355-L359
- Tailscale v1.106.3 source, the same jump and accept rules in its nftables code, IPv4 and IPv6 (pinned tag v1.106.3, checked December 2026): https://github.com/tailscale/tailscale/blob/v1.106.3/util/linuxfw/nftables_runner.go#L1084-L1109 ; https://github.com/tailscale/tailscale/blob/v1.106.3/util/linuxfw/nftables_runner.go#L1720-L1770
- Tailscale v1.106.3 source, its netfilter modes and when it adds or removes the jumps (pinned tag v1.106.3, checked December 2026): https://github.com/tailscale/tailscale/blob/v1.106.3/wgengine/router/osrouter/router_linux.go#L776-L877
- ufw(8), for `default deny incoming`, `allow` and `status verbose`, and (checked December 2026) for `show added`, `prepend`, `route allow`, the forward policy, the first match, IPv6 and dropped connections at `enable`: https://manpages.ubuntu.com/manpages/noble/man8/ufw.8.html
- ufw 0.36.2 source archive, `conf/before.rules` and `before6.rules` for loopback, `conf/ufw.defaults` for `IPV6=yes`, `src/ufw` and `src/frontend.py` for `enable` and `default`, `src/ufw-init-functions` and `README` for `INPUT`, `MANAGE_BUILTINS` and `ENABLED`, and `src/backend_iptables.py` for `status` and `show raw`. The last file also gives the forms of `user.rules` and `user6.rules`, and `ChangeLog` the state match before 0.34 (checked December 2026): https://launchpad.net/ufw/0.36/0.36.2/+download/ufw-0.36.2.tar.gz
- firewall-cmd(1), for `--permanent --add-service`, `--add-rich-rule` and (checked December 2026) `--remove-forward-port`. Also (checked December 2026) for `--add-port`, `--remove-port`, `--list-rich-rules`, `--list-all-zones`, `--list-all-policies`, `--get-ipsets`, `--remove-service`, `--remove-rich-rule`, `--state`, status 252, direct chains, rules and passthroughs, NetworkManager and interfaces, the default zone and `--reload`: https://firewalld.org/documentation/man-pages/firewall-cmd.html
- firewalld.richlanguage(5), for the `family` / `source address` / `port` / `accept` rule form and `priority` (checked December 2026): https://firewalld.org/documentation/man-pages/firewalld.richlanguage.html
- firewalld, how to enable the service, and that a disabled one does not start by itself (rolling) (checked December 2026): https://firewalld.org/documentation/howto/enable-and-disable-firewalld.html
- podman-network-reload(1), for what a firewalld reload does to rootful Podman networking (checked December 2026): https://docs.podman.io/en/latest/markdown/podman-network-reload.1.html
- nft(8), for `list ruleset`, the order of chains, and the `accept` and `drop` verdicts (rolling) (checked December 2026): https://www.netfilter.org/projects/nftables/manpage.html
- fail2ban: https://github.com/fail2ban/fail2ban
- fail2ban 1.1.0 `jail.conf`, `jail.local`, `ignoreip`, `findtime` and `maxretry`, at 61799e15e1dd4389dea0cc7595da0a287835a177 (checked December 2026): https://github.com/fail2ban/fail2ban/blob/61799e15e1dd4389dea0cc7595da0a287835a177/config/jail.conf#L15-L110
- CrowdSec sshd collection, at 36ec1985f2abe41e371f95ec9f91750617ebb669 (checked December 2026): https://github.com/crowdsecurity/hub/blob/36ec1985f2abe41e371f95ec9f91750617ebb669/collections/crowdsecurity/sshd.md#L1-L6
- CrowdSec AllowLists for addresses and ranges (rolling) (checked December 2026): https://docs.crowdsec.net/docs/next/log_processor/whitelist/intro/
- google-authenticator-libpam: https://github.com/google/google-authenticator-libpam
- Duo Unix (`UsePAM`, `KbdInteractiveAuthentication`, `AuthenticationMethods publickey,keyboard-interactive`, and, checked December 2026, the open root shell, the local PAM test and the shared PAM files): https://duo.com/docs/duounix
- Ubuntu noble conditional automatic-update configuration, lines 47 to 58, at 0570be65234e2392d420308470d26920fa4cd21a (checked October 2026): https://git.launchpad.net/ubuntu/+source/unattended-upgrades/tree/debian/postinst?id=0570be65234e2392d420308470d26920fa4cd21a#n47
- Ubuntu noble allowed origins, lines 6 to 18, at 0570be65234e2392d420308470d26920fa4cd21a (checked October 2026): https://git.launchpad.net/ubuntu/+source/unattended-upgrades/tree/data/50unattended-upgrades.Ubuntu?id=0570be65234e2392d420308470d26920fa4cd21a#n6
- Ubuntu noble apt upgrade timer, lines 5 to 11, at 835f914ef5657b923fbb8b357f134b00de24c6fd (checked October 2026): https://git.launchpad.net/ubuntu/+source/apt/tree/debian/apt-daily-upgrade.timer?id=835f914ef5657b923fbb8b357f134b00de24c6fd#n5
- Ubuntu noble apt upgrade service, lines 7 to 12, at 835f914ef5657b923fbb8b357f134b00de24c6fd (checked October 2026): https://git.launchpad.net/ubuntu/+source/apt/tree/debian/apt-daily-upgrade.service?id=835f914ef5657b923fbb8b357f134b00de24c6fd#n7
- Ubuntu noble periodic unattended-upgrade invocation, lines 491 to 503, at 835f914ef5657b923fbb8b357f134b00de24c6fd (checked October 2026): https://git.launchpad.net/ubuntu/+source/apt/tree/debian/apt.systemd.daily?id=835f914ef5657b923fbb8b357f134b00de24c6fd#n491
- CentOS Stream 9 dnf-automatic subpackage, at 3d5ca2af8635e0ef77219625f734d503b9900208 (checked October 2026): https://gitlab.com/redhat/centos-stream/rpms/dnf/-/blob/3d5ca2af8635e0ef77219625f734d503b9900208/dnf.spec#L260-L267
- CentOS Stream 9 DNF package version, line 75, at 3d5ca2af8635e0ef77219625f734d503b9900208 (checked October 2026): https://gitlab.com/redhat/centos-stream/rpms/dnf/-/blob/3d5ca2af8635e0ef77219625f734d503b9900208/dnf.spec#L75-L75
- CentOS Stream 9 downstream DNF patch list, lines 82 to 158, at 3d5ca2af8635e0ef77219625f734d503b9900208 (checked October 2026): https://gitlab.com/redhat/centos-stream/rpms/dnf/-/blob/3d5ca2af8635e0ef77219625f734d503b9900208/dnf.spec#L82-L158
- CentOS Stream 9 downstream DNF patch application, lines 281 to 282, at 3d5ca2af8635e0ef77219625f734d503b9900208 (checked October 2026): https://gitlab.com/redhat/centos-stream/rpms/dnf/-/blob/3d5ca2af8635e0ef77219625f734d503b9900208/dnf.spec#L281-L282
- DNF 4.14.0 automatic configuration defaults, at 4.14.0 (checked October 2026): https://github.com/rpm-software-management/dnf/blob/4.14.0/etc/dnf/automatic.conf#L1-L22
- DNF 4.14.0 automatic timer behaviour, at 4.14.0 (checked October 2026): https://github.com/rpm-software-management/dnf/blob/4.14.0/doc/automatic.rst#L38-L50
- DNF 4.14.0 security upgrade type, at 4.14.0 (checked October 2026): https://github.com/rpm-software-management/dnf/blob/4.14.0/doc/automatic.rst#L86-L91
- DNF 4.14.0 automatic install timer, at 4.14.0 (checked October 2026): https://github.com/rpm-software-management/dnf/blob/4.14.0/etc/systemd/dnf-automatic-install.timer#L7-L13
- DNF 4.14.0 automatic install service, at 4.14.0 (checked October 2026): https://github.com/rpm-software-management/dnf/blob/4.14.0/etc/systemd/dnf-automatic-install.service#L7-L13
- iproute2 ss numeric output, at v6.12.0 (checked October 2026): https://github.com/iproute2/iproute2/blob/v6.12.0/man/man8/ss.8#L33-L34
- iproute2 ss listening sockets, at v6.12.0 (checked October 2026): https://github.com/iproute2/iproute2/blob/v6.12.0/man/man8/ss.8#L43-L44
- iproute2 ss process display, at v6.12.0 (checked October 2026): https://github.com/iproute2/iproute2/blob/v6.12.0/man/man8/ss.8#L162-L163
- iproute2 ss TCP sockets, at v6.12.0 (checked October 2026): https://github.com/iproute2/iproute2/blob/v6.12.0/man/man8/ss.8#L374-L375
- iproute2 ss UDP sockets, at v6.12.0 (checked October 2026): https://github.com/iproute2/iproute2/blob/v6.12.0/man/man8/ss.8#L377-L378
- iproute2 ss explicit IPv4 and IPv6 selection, at v6.12.0 (checked October 2026): https://github.com/iproute2/iproute2/blob/v6.12.0/man/man8/ss.8#L365-L369
- sudo SUDO_1_9_16p2 sudoers manual, secure_path (checked October 2026): https://github.com/sudo-project/sudo/blob/SUDO_1_9_16p2/docs/sudoers.man.in#L5650-L5655
- Ubuntu noble nc verbose flag, lines 257 to 258, at c047f1a4572e796c8643fb7e5a719a9d960a677b (checked October 2026): https://git.launchpad.net/ubuntu/+source/netcat-openbsd/tree/nc.1?id=c047f1a4572e796c8643fb7e5a719a9d960a677b#n257
- Ubuntu noble nc timeout flag, lines 263 to 266, at c047f1a4572e796c8643fb7e5a719a9d960a677b (checked October 2026): https://git.launchpad.net/ubuntu/+source/netcat-openbsd/tree/nc.1?id=c047f1a4572e796c8643fb7e5a719a9d960a677b#n263
- Ubuntu noble nc zero-I/O scan, lines 308 to 311, at c047f1a4572e796c8643fb7e5a719a9d960a677b (checked October 2026): https://git.launchpad.net/ubuntu/+source/netcat-openbsd/tree/nc.1?id=c047f1a4572e796c8643fb7e5a719a9d960a677b#n308
- Ubuntu noble nc connection and exit path, lines 899 to 953, at c047f1a4572e796c8643fb7e5a719a9d960a677b (checked October 2026): https://git.launchpad.net/ubuntu/+source/netcat-openbsd/tree/netcat.c?id=c047f1a4572e796c8643fb7e5a719a9d960a677b#n899
- CentOS Stream 9 ncat nc alternative, at 17c2b7795d821cd7fbe311cf3f885be3ea1f122f (checked October 2026): https://gitlab.com/redhat/centos-stream/rpms/nmap/-/blob/17c2b7795d821cd7fbe311cf3f885be3ea1f122f/nmap.spec#L133-L137
- OpenSSH 10.7p2 client PreferredAuthentications, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1651-L1661
- OpenSSH 10.7p2 client PubkeyAuthentication, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1782-L1795
- OpenSSH 10.7p2 client authentication failure message and method list, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/sshconnect2.c#L543-L546
- OpenSSH 10.7p2 client receipt of the server authentication method list, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/sshconnect2.c#L624-L647
- OpenSSH 10.7p2 server KexAlgorithms offer rule, default and `ssh -Q KexAlgorithms`, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/sshd_config.5#L1098-L1165
- OpenSSH 10.7p2 client KexAlgorithms selection, default and `ssh -Q kex`, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1368-L1402
- OpenSSH 10.7p2 server WarnWeakCrypto, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/sshd_config.5#L2213-L2226
- OpenSSH 10.7p2 client WarnWeakCrypto, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L2326-L2339
- OpenSSH 10.7p2 client connection sharing, ControlMaster and `ControlPath none`, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L715-L768
- OpenSSH 10.6p2 release note, PAM-disabled password authentication bypass fix, for V_10_6_P2 (checked December 2026): https://www.openssh.com/txt/release-10.6p2
- OpenSSH 10.7 release note, for V_10_7_P2: next changes to key exchange, default key type, `ssh-mldsa87-p384` by an IETF draft, P-384 hardware keys and the follow-up to the musl fix (checked January 2027): https://www.openssh.com/txt/release-10.7
- OpenSSH 10.6 release note, for V_10_6_P2: `ssh-mldsa44-ed25519` enabled, and keys of the experimental version to be made again (checked January 2027): https://www.openssh.com/txt/release-10.6
- OpenSSH 10.6p2 `ssh-keygen -t`, with Ed25519 as its default, at V_10_6_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh-keygen.1#L611-L620
- OpenSSH 10.7p2 `ssh-keygen -t`, the key types, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh-keygen.1#L627-L640
- OpenSSH 10.7p2 `ssh-keygen -b`, the sizes of ECDSA keys, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh-keygen.1#L312-L324
- OpenSSH 10.7p2 `ssh-keygen -F`, a host in `known_hosts`, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh-keygen.1#L356-L366
- OpenSSH 10.7p2 `ssh-keygen -l`, the fingerprint of a key, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh-keygen.1#L431-L438
- OpenSSH 10.7p2 client IdentitiesOnly, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1188-L1240
- OpenSSH 10.7p2 client HostKeyAlgorithms, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1120-L1187
- OpenSSH 10.7p2 client StrictHostKeyChecking, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L2090-L2201
- OpenSSH 10.7p2 client UpdateHostKeys, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L2202-L2240
- OpenSSH 10.7p2 server HostKey, its built-in list and several key files, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/sshd_config.5#L901-L924
- NIST transition timelines, updated 30 December 2026, for P-256, Ed25519 and dual signatures (checked January 2027): https://csrc.nist.gov/projects/crypto-transitions/timelines
- BusyBox 1.36.1 small nc option parser, at 1_36_1 (checked October 2026): https://github.com/mirror/busybox/blob/1_36_1/networking/nc.c#L136-L170
- BusyBox 1.36.1 compatible nc options, at 1_36_1 (checked October 2026): https://github.com/mirror/busybox/blob/1_36_1/networking/nc_bloaty.c#L61-L93
- BusyBox 1.36.1 nc compatibility build selection, at 1_36_1 (checked October 2026): https://github.com/mirror/busybox/blob/1_36_1/networking/nc.c#L30-L59
- CentOS Stream 9 nmap package version, at 17c2b7795d821cd7fbe311cf3f885be3ea1f122f (checked October 2026): https://gitlab.com/redhat/centos-stream/rpms/nmap/-/blob/17c2b7795d821cd7fbe311cf3f885be3ea1f122f/nmap.spec#L6-L8
- OpenSSH 10.7p2 default key exchange and server KexAlgorithms, at V_10_7_P2 (checked January 2027): https://github.com/openssh/openssh-portable/blob/V_10_7_P2/myproposal.h#L27-L41 ; https://github.com/openssh/openssh-portable/blob/V_10_7_P2/sshd_config.5#L1098-L1165


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- ssh: OpenSSH documentation (unknown)
- openssh82: OpenSSH 8.2 server manual (V_8_2_P1)
- openssh81: OpenSSH 8.1 server manual (V_8_1_P1)
- openssh107: OpenSSH 10.7p2 source (V_10_7_P2)
- openssh106: OpenSSH 10.6p2 source (V_10_6_P2)
- ubuntu-focal: Ubuntu focal OpenSSH source (1b842ea8f368b6c7a913ae9e3f253107fb0aa1cc)
- rhel-c9s: CentOS Stream 9 OpenSSH packaging (0b69a3828606595828fc3b878a7c70652303ad67)
- ufw: UFW documentation (unknown)
- ufw-source: ufw source (0.36.2)
- firewalld: firewalld documentation (unknown)
- nftables: nftables manual (unknown)
- podman: Podman documentation (unknown)
- ubuntu-uu: Ubuntu noble unattended-upgrades source (0570be65234e2392d420308470d26920fa4cd21a)
- ubuntu-apt: Ubuntu noble-updates apt source (835f914ef5657b923fbb8b357f134b00de24c6fd)
- c9s-dnf: CentOS Stream 9 dnf packaging (3d5ca2af8635e0ef77219625f734d503b9900208)
- dnf4: DNF (4.14.0)
- aws-ssm: AWS Session Manager (unknown)
- gcp-iap: Google Cloud IAP (unknown)
- azure-docs: Azure documentation snapshot (8ef1ae8a3759ddb2ed2e437bf38083aa2268c39f)
- tailscale-docs: Tailscale documentation (unknown)
- tailscale-source: Tailscale source (v1.106.3)
- fail2ban: fail2ban (unknown)
- fail2ban-conf: fail2ban jail.conf (61799e15e1dd4389dea0cc7595da0a287835a177)
- crowdsec: CrowdSec (unknown)
- crowdsec-hub: CrowdSec hub collections (36ec1985f2abe41e371f95ec9f91750617ebb669)
- totp: google-authenticator-libpam (unknown)
- duo: Duo Unix (unknown)
- cloudinit26: cloud-init (26.2)
- cloudinit20: cloud-init (20.1)
- docker: Docker Engine networking (4e9a5751518ed8223a8dcde53693badddd72604f)
- iproute2: iproute2 ss manual (v6.12.0)
- ubuntu-nc: Ubuntu noble netcat-openbsd source (c047f1a4572e796c8643fb7e5a719a9d960a677b)
- c9s-nmap: CentOS Stream 9 nmap packaging (17c2b7795d821cd7fbe311cf3f885be3ea1f122f)
- busybox: BusyBox (1_36_1)
- sudo: sudo sudoers manual (SUDO_1_9_16p2)
- openssh86: OpenSSH 8.6 server manual and source (V_8_6_P1)
- openssh87: OpenSSH 8.7 server manual and source (V_8_7_P1)
- openssh80: OpenSSH 8.0 source (V_8_0_P1)
- openssh79: OpenSSH 7.9 source (V_7_9_P1)
- cloudinit2621: cloud-init (26.2.1)
- docker-advisory: Docker firewalld reload advisory (unknown)
- docker-docs: Docker documentation (rolling) (unknown)
- moby-source: Docker Engine source (v28.3.3)
- nist-dates: NIST transition timelines (unknown)

Claims (full source mapping in the JSON block below):

- safe-transition (REASONED; ssh, openssh107): Guide advice: first give every account that logs in, jobs included, a tested key. Confirm non-root key login and sudo in a fresh session (ssh -o ControlPath=none -o PreferredAuthentications=publickey, so no password can admit you) before disabling password/root access; have a way in without SSH, and retain the working session while testing.
- keys-only (REASONED; ssh, openssh82, openssh86, openssh87): Guide advice: disable PasswordAuthentication and KbdInteractiveAuthentication; enable PubkeyAuthentication and prohibit root login. Before OpenSSH 8.7, where ChallengeResponseAuthentication is a separate keyword with the default yes that UsePAM uses, set it to no as well.
- include-order (REASONED; ssh, openssh81, openssh82, openssh107, ubuntu-focal, rhel-c9s, cloudinit26, cloudinit20): OpenSSH 8.2 added server Include; OpenSSH 10.7p2 documents that, unless noted otherwise, each keyword uses its first obtained value, and lexical wildcard order supporting 00-hardening.conf. The cited Ubuntu focal OpenSSH 1:8.2p1-4 configuration and CentOS Stream 9 packaging place the drop-in Include near the top, before main-file settings. With ssh_pwauth: true, cloud-init 26.2 writes PasswordAuthentication yes to 50-cloud-init.conf when the main configuration includes that directory; cloud-init 20.1 instead updated the main file. Current distribution defaults and cloud-image prevalence remain unestablished.
- effective-config (REASONED; ssh): Guide advice: validate with sshd -t before reload; inspect sshd -T global values and -T -C for Match-specific settings. sshd -T reads the files, not the running sshd. As this guide's statement, service names differ by distribution.
- pam-bypass-fix (REASONED; openssh106, openssh107): OpenSSH 10.6p2 fixes a password authentication bypass, exploitable through sshd, on Linux systems that use the musl libc, when built and run with PAM support disabled; 10.7p2 adds a follow-up, so such builds should run 10.7p2 or later. A newer release is not proof of safety: check advisories for the exact version you run.
- totp (REASONED; ssh, totp): SSH TOTP uses google-authenticator-libpam through PAM keyboard-interactive; set up and test the module and enrol or exempt each account before changing the keys-only configuration.
- duo (REASONED; ssh, duo): Duo pam_duo provides the alternative push factor through PAM keyboard-interactive.
- mfa-methods (REASONED; ssh, duo): UsePAM yes and AuthenticationMethods publickey,keyboard-interactive:pam require both methods; keep password/root login disabled and public keys enabled. Guide advice: before the change set up the PAM module, enrol or exempt every account that logs in and test it locally; keep a root session open until a new login works. No real login with a second factor was run.
- legacy-name (REASONED; ssh, duo, openssh82, openssh86, openssh87): Older configurations use ChallengeResponseAuthentication for KbdInteractiveAuthentication, a separate keyword before OpenSSH 8.7; enable the spelling present when configuring PAM MFA.
- pq-kex (REASONED; openssh107): OpenSSH 10.7p2 client and server default KexAlgorithms start with mlkem768x25519-sha256 and the server default omits diffie-hellman-group methods. ssh -Q kex lists supported methods; WarnWeakCrypto defaults to yes and flags non-post-quantum KEX. Guide advice: leave it on; hybrid KEX is recommended, not required, pure ML-KEM is approved, and home-made combiners are a finding.
- kex-next-release (REASONED; openssh107): From OpenSSH 10.7 the classical default key exchanges start with P-384 and P-521. The next release turns off finite-field Diffie-Hellman in the client and elliptic curves under 384 bits in the server by default. Guide reading: this includes Curve25519, so update clients without a post-quantum method now.
- ssh-key-type (REASONED; nist-dates, openssh107, openssh106): NIST deprecates P-256 and Ed25519 now and disallows new signatures with them after 31 December 2027. Guide advice: make ECDSA P-384 keys, or ssh-mldsa44-ed25519 (from 10.6) or ssh-mldsa87-p384 (from 10.7) where both ends have it, with a P-384 key beside it, since the hybrids follow an IETF draft.
- ssh-user-key-change (REASONED; openssh107, ssh): Guide advice: add the new user key beside the old one, prove it alone with IdentitiesOnly in a second session while the first stays open, do so for every server and job, only then comment out the old line, and last rename the backup copy. A login with a new P-384 key alone ran with OpenSSH 10.2p1, sshd -i and no network; the other commands were not run.
- ssh-host-key-change (REASONED; openssh107): sshd takes several HostKey files, and one HostKey line replaces the built-in list. UpdateHostKeys, on by default with the default UserKnownHostsFile and without VerifyHostKeyDNS, adds a server's other keys after a login with a trusted one. Both ran with OpenSSH 10.2p1, sshd -i and no network. Guide advice, not run: add the new host key beside the old, prove it on each client, remove the old last.
- ufw-default (REASONED; ufw): Guide advice: list the listeners and ask which to keep. Admit SSH first, then each kept service, and TCP 80 and 443 only on a web host whose TLS layer runs; then set deny incoming, allow outgoing unless the host already restricts outbound traffic, and enable UFW. Have console access ready. A forwarding host needs its route rules first, as ufw ships with forwarding denied.
- ufw-ssh (REASONED; ssh, ufw): Guide advice: add the admin-source allow for the port sshd listens on first and alone. Only if it succeeded and ufw show added lists it with your range and port, remove every rule that opens the SSH port to any address, which a narrower rule does not replace, except one limited to a private interface. The first matching rule wins, so an older deny or reject above the new allow can still block SSH.
- ssh-connection (REASONED; ssh, gcp-iap, azure-docs): Guide advice: check the range and the port against SSH_CONNECTION, which holds the client address first and the server port last. The range should cover every address the administrator may come from; for IAP or Bastion, use the whole documented range.
- ufw-shipped (REASONED; ufw, ufw-source): As ufw 0.36.2 ships, before.rules and before6.rules accept all loopback traffic, and ufw.defaults sets IPV6=yes, with which rules that match both address families apply to both. The ufw manual warns that enabling ufw may drop existing connections such as SSH. Over SSH, enable asks first; any answer but yes prints Aborted and still exits 0. A default command briefly stops an active ufw.
- brokered-ssh (REASONED; ufw, aws-ssm, gcp-iap, azure-docs, tailscale-docs): SSM SSH uses the agent's outbound TLS connection and needs no inbound port on the managed node; allow outbound HTTPS 443 to the documented Systems Manager endpoints. A tailnet ordinarily needs no inbound internet firewall port, and Tailscale SSH accepts tailnet traffic on port 22. IAP requires cloud ingress from 35.235.240.0/20, or 2600:2d00:1:7::/64 for IPv6 VMs, to SSH's default port 22 or its configured port; where an NSG is applied to the target VM subnet, Bastion requires an inbound SSH rule on default port 22 or a custom port with Standard or Premium SKU. Microsoft's best practice scopes that rule's source to the AzureBastionSubnet IP range. As this guide's advice, check the host firewall for the broker paths; the cited IAP and Bastion pages name no ufw or firewalld rule; Tailscale has an optional ufw allow 41641/udp.
- firewalld-zone (REASONED; firewalld): Guide advice: find the public interface zone. First add the admin rich rule for sshd's port permanently, with family ipv4 or ipv6 to match the range. Only if it is stored with your range and port, remove the zone's broad ssh service and reload; only a new login after that tests the rule. Then enable the service for boot. A reload drops runtime-only rules and can unbind an interface.
- firewalld-before-reload (REASONED; firewalld): Guide advice: a lower priority number puts your rule before an older reject or drop rule in the same zone. A reload loses running rules that are not stored, so the guide's check stops if zones or policies differ from the stored ones, or if a direct rule or an ipset exists. Store the other administrators' rules and kept services.
- firewalld-audit (REASONED; firewalld): Guide advice: inspect applicable zones for other services, port ranges, forward ports, source ports, protocol/source allowances or ACCEPT targets that reopen the SSH port. The narrow rich rule does not supersede them. The guide's check stops at a zone in use whose target is ACCEPT, except Docker's own while that holds only Docker's bridges and no source.
- other-nftables (REASONED; nftables, ufw-source, tailscale-source): Guide advice: run the check first. It reads the nftables ruleset and stops at a table, chain, or rule in INPUT or PREROUTING, it does not know by name. ufw adds its jumps after the rules already in INPUT. In nftables a drop is final. As this guide's reasoning, an allow in ufw or firewalld cannot open what such a rule drops. Tailscale, while it manages netfilter, accepts tailnet traffic before ufw.
- other-legacy (REASONED; nftables): Observed by this guide, not in a cited source: nft list ruleset did not show an iptables-legacy rule. The guide's check also reads the legacy IPv4 and IPv6 tables, and stops at a rule in them or if they are loaded and cannot be read. It also stops if a listed service may load other rules at boot, and shows where ufw's before and after files differ from the package's copies.
- firewalld-podman (REASONED; podman): Podman's documentation says that rootful Podman relies on firewall rules, that firewall-cmd --reload deletes them, and that podman network reload restores connectivity. This guide has not checked what ufw or firewalld does with a port that Podman publishes.
- docker-bypass (REASONED; docker): With Docker Engine default Linux bridge firewall rules, published container traffic is diverted before UFW settings; with firewalld, Docker adds a docker zone with target ACCEPT and a policy forwarding to it from any zone. Consult docker.md before relying on the host firewall. As this guide's assessment, other modes, including the userland proxy, need separate review there.
- fail2ban (REASONED; fail2ban, fail2ban-conf): Use fail2ban to ban repeated authentication failures against SSH/login services. Guide advice: put your admin range in ignoreip and reload fail2ban before this guide's login tests; this guide saw 1.1.0 apply an edit only after a reload.
- crowdsec (REASONED; crowdsec, crowdsec-hub): CrowdSec is the alternative: its crowdsecurity/sshd collection detects SSH brute force. As this guide's assessment, blocking also needs a remediation component. AllowLists exempt addresses and CIDR ranges.
- updates (REASONED; ubuntu-uu, ubuntu-apt, c9s-dnf, dnf4): Automate security patches with unattended-upgrades on Debian/Ubuntu or dnf-automatic on RHEL-family systems, configured to install them. Ubuntu noble's postinst conditionally writes 20auto-upgrades, and apt-daily-upgrade invokes unattended-upgrade when its periodic interval permits; its allowed origins include the release and security pockets. CentOS Stream 9 packages dnf-automatic. Upstream DNF 4.14.0 ships the cited automatic.conf defaults apply_updates=no and upgrade_type=default and the cited timers; enable dnf-automatic-install.timer and select upgrade_type=security for security-only installation. CentOS Stream 9 applies downstream dnf-automatic patches this guide has not reviewed, so its packaged defaults remain unestablished. Other Debian and RHEL-family package defaults remain unestablished.
- verify-listeners (REASONED; ufw, iproute2, ubuntu-nc, c9s-nmap, busybox, openssh107): Inventory intended TCP/UDP listeners and addresses in both IP families with explicit ss -4 and -6 runs. Ubuntu noble netcat-openbsd supports -v, -z and -w; CentOS Stream 9 packages Ncat as an nc alternative, but behaviour of packaged 7.92 remains unestablished. BusyBox 1.36.1 small nc lacks -v while its 1.10-compatible applet lists -v. As this guide's assessment, refusal or timeout proves only that this connection failed; local errors, unsupported options and exit 1 without output are inconclusive. The OpenSSH 10.7p2 client options select password, disable public key; the literal Permission denied (publickey) is this guide's reasoned expectation dependent on server-advertised methods, while immediate failure with NO password prompt and a Permission denied (...) method list naming neither password nor keyboard-interactive are required. As this guide's reasoning, the client prints the server's remaining methods in that list.
- verify-firewall (REASONED; ufw, ufw-source, firewalld, sudo): UFW status must read active, with default-deny ingress and admin-scoped SSH allowances; inspect show raw too, as status omits /etc/ufw rules and an emptied INPUT. If UFW is inactive or not found, the block looks for a running firewalld and ends with status 3 if none is shown. The probe from outside shows an older accept outside ufw. Where secure_path is set, sudo searches it, not your PATH.
- verify-external (REASONED; ufw, firewalld): Guide advice: a disallowed source must fail to reach the SSH port (TCP 22 by default) while allowed SSH works; correlate effective rules. As this guide's assessment, refusal alone, local errors and unsupported netcat options are inconclusive. Probe each public IPv4 and IPv6 address.
- verify-password (REASONED; ssh, openssh107): A password-only SSH attempt must fail immediately without a password prompt and show a Permission denied (...) method list naming neither password nor keyboard-interactive. As this guide's reasoning, the client prints the server's remaining methods in that list; a prompt or a list naming either method means that path is still on.
- verify-mfa (REASONED; ssh, totp, duo): After key acceptance require a code, reject wrong/omitted codes and unenrolled users without nullok, and use Duo failmode=secure; test before closing the working session.
- old-match-test (REASONED; openssh79, openssh80): By source, plain sshd -T of OpenSSH 7.9 and 8.0 ends with an error at a Match line of any kind but All and RDomain. Run 29 and 31 December 2026: so on upstream 8.0p1 and Debian 10, while on AlmaLinux 8 it works. With -C, AlmaLinux 8 and 8.2p1 skip a left-out host or laddr without an error. Guide advice: on any release check each Match line with -C and every attribute it uses.
- cloud-init-rerun (REASONED; cloudinit20, cloudinit2621): With ssh_pwauth: true, cloud-init 20.1 sets every PasswordAuthentication line of the main sshd_config to yes; 26.2.1 does so where that file has no Include line for the drop-in directory. The step runs once per instance; as this guide's reasoning, again on a server made from an image. Guide advice: set ssh_pwauth to false at its origin and check sshd -T there. No cloud-init was run.
- docker-reload (REASONED; docker-advisory, docker-docs): Docker Engine 28.2.0 to before 28.3.3 does not re-create all its filtering rules after a firewalld reload; the advisory's workaround is a daemon restart. Guide advice: use the latest release. First see to containers started with --rm or by a service or unit: save settings and data, remake --rm ones. Then update; restart the daemon if the old version shows; after block 2 run docker.md's check.
- docker-start-reload (REASONED; moby-source): By its v28.3.3 source, the Docker daemon reloads firewalld as it starts if it had to add its zone or forwarding policy, so stored rules can take effect before block 2. Not read at 29.10.2 and not run. Guide advice: keep the session open and test a new login directly after the restart.
- old-include-runs (REASONED; openssh81, openssh82): Run 29 and 31 December 2026 in containers: with the block only in the drop-in, password login was still yes with upstream 8.0p1, Debian 10 (7.9p1) and AlmaLinux 8 (8.0p1). On the first two an Include line is a fatal bad option; AlmaLinux 8 accepts one. Guide advice: before 8.2, put the block at the top of the main file, above every Match line, and write no Include line. OpenSSH 8.1 was not run.

````json
{
  "schema": 1,
  "checked": "2027-01-01",
  "documentation_checked": "2026-09",
  "body_sha256": "13ceb8ecdc2634223113d3bfc8a6b874afbbd2ea4072c58967299e7a3b0244e8",
  "components": {
    "ssh": {
      "name": "OpenSSH documentation",
      "basis": "unknown",
      "sources": {
        "s44f73ffcb41e": "https://man.openbsd.org/sshd_config",
        "sb997c8b05d0d": "https://man.openbsd.org/sshd.8",
        "s4bb49725d2ad": "https://man.openbsd.org/ssh.1"
      }
    },
    "openssh82": {
      "name": "OpenSSH 8.2 server manual",
      "basis": "V_8_2_P1",
      "sources": {
        "s74206a9a30dd": "https://github.com/openssh/openssh-portable/blob/V_8_2_P1/sshd_config.5#L805-L817",
        "sf83a6d5cce46": "https://github.com/openssh/openssh-portable/blob/V_8_2_P1/sshd_config.5#L388-L393",
        "sbf2d52e92ec1": "https://github.com/openssh/openssh-portable/blob/V_8_2_P1/sshd_config.5#L860-L870",
        "s638eb56bb6b6": "https://github.com/openssh/openssh-portable/blob/V_8_2_P1/sshd_config.5#L1674-L1689"
      }
    },
    "openssh81": {
      "name": "OpenSSH 8.1 server manual",
      "basis": "V_8_1_P1",
      "sources": {
        "s76bfb1ff5934": "https://github.com/openssh/openssh-portable/blob/V_8_1_P1/sshd_config.5#L793-L804"
      }
    },
    "openssh107": {
      "name": "OpenSSH 10.7p2 source",
      "basis": "V_10_7_P2",
      "sources": {
        "sacb0b7bcc9fd": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/myproposal.h#L27-L41",
        "sde3733d18b52": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/sshd_config.5#L51-L51",
        "s6627f4b24427": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/sshd_config.5#L1006-L1012",
        "sa7ae0f66b57b": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/sshconnect2.c#L543-L546",
        "s68dbefe98ae9": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/sshconnect2.c#L624-L647",
        "s6c797c1a02b0": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1651-L1661",
        "sa8cd807d2654": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1782-L1795",
        "s22a8fe948e48": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/sshd_config.5#L1098-L1165",
        "s1ceb27b21c43": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1368-L1402",
        "s8202aa1eb7f1": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/sshd_config.5#L2213-L2226",
        "scb8b8277d12e": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L2326-L2339",
        "s355c1478efd6": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L715-L768",
        "s0c3f614512c5": "https://www.openssh.com/txt/release-10.7",
        "s61d7ae26e8af": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh-keygen.1#L627-L640",
        "sdd8a4aa27053": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh-keygen.1#L312-L324",
        "sfd6e15ac0e55": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh-keygen.1#L356-L366",
        "sf88eff73f967": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh-keygen.1#L431-L438",
        "sc6f0dd2f826c": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1188-L1240",
        "s978f842555d7": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L2090-L2201",
        "s983f43b229be": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L2202-L2240",
        "s71e4d004f4e4": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/ssh_config.5#L1120-L1187",
        "s3fe30a096e45": "https://github.com/openssh/openssh-portable/blob/V_10_7_P2/sshd_config.5#L901-L924"
      }
    },
    "openssh106": {
      "name": "OpenSSH 10.6p2 source",
      "basis": "V_10_6_P2",
      "sources": {
        "see3e7d8942b5": "https://www.openssh.com/txt/release-10.6p2",
        "sff57910a10e0": "https://www.openssh.com/txt/release-10.6",
        "s4e28b5e4f69d": "https://github.com/openssh/openssh-portable/blob/V_10_6_P2/ssh-keygen.1#L611-L620"
      }
    },
    "ubuntu-focal": {
      "name": "Ubuntu focal OpenSSH source",
      "basis": "1b842ea8f368b6c7a913ae9e3f253107fb0aa1cc",
      "sources": {
        "sbc9404fbd678": "https://git.launchpad.net/ubuntu/+source/openssh/tree/sshd_config?id=1b842ea8f368b6c7a913ae9e3f253107fb0aa1cc#n13",
        "s8681449a40db": "https://git.launchpad.net/ubuntu/+source/openssh/tree/debian/changelog?id=1b842ea8f368b6c7a913ae9e3f253107fb0aa1cc#n1",
        "sc389a883f3ae": "https://git.launchpad.net/ubuntu/+source/openssh/tree/debian/changelog?id=1b842ea8f368b6c7a913ae9e3f253107fb0aa1cc#n4"
      }
    },
    "rhel-c9s": {
      "name": "CentOS Stream 9 OpenSSH packaging",
      "basis": "0b69a3828606595828fc3b878a7c70652303ad67",
      "sources": {
        "sd34862bbf569": "https://gitlab.com/redhat/centos-stream/rpms/openssh/-/blob/0b69a3828606595828fc3b878a7c70652303ad67/openssh-7.7p1-redhat.patch#L69-L71",
        "s87a3827a045e": "https://gitlab.com/redhat/centos-stream/rpms/openssh/-/blob/0b69a3828606595828fc3b878a7c70652303ad67/openssh.spec#L444-L444",
        "s0a2ed08d7a83": "https://gitlab.com/redhat/centos-stream/rpms/openssh/-/blob/0b69a3828606595828fc3b878a7c70652303ad67/openssh.spec#L135-L135"
      }
    },
    "ufw": {
      "name": "UFW documentation",
      "basis": "unknown",
      "sources": {
        "scff3a017f30b": "https://manpages.ubuntu.com/manpages/noble/man8/ufw.8.html"
      }
    },
    "ufw-source": {
      "name": "ufw source",
      "basis": "0.36.2",
      "sources": {
        "s87ce8cc44caf": "https://launchpad.net/ufw/0.36/0.36.2/+download/ufw-0.36.2.tar.gz"
      }
    },
    "firewalld": {
      "name": "firewalld documentation",
      "basis": "unknown",
      "sources": {
        "sa1a1385129f1": "https://firewalld.org/documentation/man-pages/firewall-cmd.html",
        "sc1cb4d135f3b": "https://firewalld.org/documentation/man-pages/firewalld.richlanguage.html",
        "sf901d1378b71": "https://firewalld.org/documentation/howto/enable-and-disable-firewalld.html"
      }
    },
    "nftables": {
      "name": "nftables manual",
      "basis": "unknown",
      "sources": {
        "s9feaf2cc6088": "https://www.netfilter.org/projects/nftables/manpage.html"
      }
    },
    "podman": {
      "name": "Podman documentation",
      "basis": "unknown",
      "sources": {
        "sb4c4e8c4ad6b": "https://docs.podman.io/en/latest/markdown/podman-network-reload.1.html"
      }
    },
    "ubuntu-uu": {
      "name": "Ubuntu noble unattended-upgrades source",
      "basis": "0570be65234e2392d420308470d26920fa4cd21a",
      "sources": {
        "sf087d7bd33d0": "https://git.launchpad.net/ubuntu/+source/unattended-upgrades/tree/debian/postinst?id=0570be65234e2392d420308470d26920fa4cd21a#n47",
        "s665816188e55": "https://git.launchpad.net/ubuntu/+source/unattended-upgrades/tree/data/50unattended-upgrades.Ubuntu?id=0570be65234e2392d420308470d26920fa4cd21a#n6"
      }
    },
    "ubuntu-apt": {
      "name": "Ubuntu noble-updates apt source",
      "basis": "835f914ef5657b923fbb8b357f134b00de24c6fd",
      "sources": {
        "sca779f690beb": "https://git.launchpad.net/ubuntu/+source/apt/tree/debian/apt-daily-upgrade.timer?id=835f914ef5657b923fbb8b357f134b00de24c6fd#n5",
        "sfd64eba4bd67": "https://git.launchpad.net/ubuntu/+source/apt/tree/debian/apt-daily-upgrade.service?id=835f914ef5657b923fbb8b357f134b00de24c6fd#n7",
        "s11bc9e19894d": "https://git.launchpad.net/ubuntu/+source/apt/tree/debian/apt.systemd.daily?id=835f914ef5657b923fbb8b357f134b00de24c6fd#n491"
      }
    },
    "c9s-dnf": {
      "name": "CentOS Stream 9 dnf packaging",
      "basis": "3d5ca2af8635e0ef77219625f734d503b9900208",
      "sources": {
        "s9b090e2053b2": "https://gitlab.com/redhat/centos-stream/rpms/dnf/-/blob/3d5ca2af8635e0ef77219625f734d503b9900208/dnf.spec#L260-L267",
        "s32a269377ebb": "https://gitlab.com/redhat/centos-stream/rpms/dnf/-/blob/3d5ca2af8635e0ef77219625f734d503b9900208/dnf.spec#L75-L75",
        "s006862fe84d1": "https://gitlab.com/redhat/centos-stream/rpms/dnf/-/blob/3d5ca2af8635e0ef77219625f734d503b9900208/dnf.spec#L82-L158",
        "s50216e5989bf": "https://gitlab.com/redhat/centos-stream/rpms/dnf/-/blob/3d5ca2af8635e0ef77219625f734d503b9900208/dnf.spec#L281-L282"
      }
    },
    "dnf4": {
      "name": "DNF",
      "basis": "4.14.0",
      "sources": {
        "s97934a4740a2": "https://github.com/rpm-software-management/dnf/blob/4.14.0/etc/dnf/automatic.conf#L1-L22",
        "sbd65ffa4b83c": "https://github.com/rpm-software-management/dnf/blob/4.14.0/doc/automatic.rst#L38-L50",
        "s5619c2b76401": "https://github.com/rpm-software-management/dnf/blob/4.14.0/doc/automatic.rst#L86-L91",
        "sb4ab6d87f528": "https://github.com/rpm-software-management/dnf/blob/4.14.0/etc/systemd/dnf-automatic-install.timer#L7-L13",
        "s189a68fdfaad": "https://github.com/rpm-software-management/dnf/blob/4.14.0/etc/systemd/dnf-automatic-install.service#L7-L13"
      }
    },
    "aws-ssm": {
      "name": "AWS Session Manager",
      "basis": "unknown",
      "sources": {
        "s06a2a8e07062": "https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-getting-started-enable-ssh-connections.html#session-manager-getting-started-enable-ssh-connections",
        "s0f77b30546ee": "https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-prerequisites.html#session-manager-prerequisites"
      }
    },
    "gcp-iap": {
      "name": "Google Cloud IAP",
      "basis": "unknown",
      "sources": {
        "s7e6eda97f950": "https://docs.cloud.google.com/iap/docs/using-tcp-forwarding#create-firewall-rule"
      }
    },
    "azure-docs": {
      "name": "Azure documentation snapshot",
      "basis": "8ef1ae8a3759ddb2ed2e437bf38083aa2268c39f",
      "sources": {
        "s6d46120d991b": "https://github.com/MicrosoftDocs/azure-docs/blob/8ef1ae8a3759ddb2ed2e437bf38083aa2268c39f/articles/bastion/bastion-nsg.md#L77-L84"
      }
    },
    "tailscale-docs": {
      "name": "Tailscale documentation",
      "basis": "unknown",
      "sources": {
        "scf48029376f6": "https://tailscale.com/docs/reference/faq/firewall-ports",
        "s44f0b2a0a8ba": "https://tailscale.com/docs/features/tailscale-ssh#why-it-matters"
      }
    },
    "tailscale-source": {
      "name": "Tailscale source",
      "basis": "v1.106.3",
      "sources": {
        "s7fe1ec4bdb44": "https://github.com/tailscale/tailscale/blob/v1.106.3/util/linuxfw/iptables_runner.go#L179-L210",
        "s339c472384c4": "https://github.com/tailscale/tailscale/blob/v1.106.3/util/linuxfw/iptables_runner.go#L558-L576",
        "s7291d2cefba3": "https://github.com/tailscale/tailscale/blob/v1.106.3/util/linuxfw/iptables_runner.go#L137-L175",
        "s403c3b6ba90d": "https://github.com/tailscale/tailscale/blob/v1.106.3/util/linuxfw/iptables_runner.go#L226-L233",
        "sba227e20e9cd": "https://github.com/tailscale/tailscale/blob/v1.106.3/util/linuxfw/iptables_runner.go#L355-L359",
        "s72c4c1e6af35": "https://github.com/tailscale/tailscale/blob/v1.106.3/util/linuxfw/nftables_runner.go#L1084-L1109",
        "sadc46ce364dd": "https://github.com/tailscale/tailscale/blob/v1.106.3/util/linuxfw/nftables_runner.go#L1720-L1770",
        "s230588872e05": "https://github.com/tailscale/tailscale/blob/v1.106.3/wgengine/router/osrouter/router_linux.go#L776-L877"
      }
    },
    "fail2ban": {
      "name": "fail2ban",
      "basis": "unknown",
      "sources": {
        "s7a37ae416e85": "https://github.com/fail2ban/fail2ban"
      }
    },
    "fail2ban-conf": {
      "name": "fail2ban jail.conf",
      "basis": "61799e15e1dd4389dea0cc7595da0a287835a177",
      "sources": {
        "s562d3beb5101": "https://github.com/fail2ban/fail2ban/blob/61799e15e1dd4389dea0cc7595da0a287835a177/config/jail.conf#L15-L110"
      }
    },
    "crowdsec": {
      "name": "CrowdSec",
      "basis": "unknown",
      "sources": {
        "saa5805850044": "https://docs.crowdsec.net/docs/next/log_processor/whitelist/intro/"
      }
    },
    "crowdsec-hub": {
      "name": "CrowdSec hub collections",
      "basis": "36ec1985f2abe41e371f95ec9f91750617ebb669",
      "sources": {
        "scbc61c360cb0": "https://github.com/crowdsecurity/hub/blob/36ec1985f2abe41e371f95ec9f91750617ebb669/collections/crowdsecurity/sshd.md#L1-L6"
      }
    },
    "totp": {
      "name": "google-authenticator-libpam",
      "basis": "unknown",
      "sources": {
        "s6f787f7b4f18": "https://github.com/google/google-authenticator-libpam"
      }
    },
    "duo": {
      "name": "Duo Unix",
      "basis": "unknown",
      "sources": {
        "s18b76ce18df1": "https://duo.com/docs/duounix"
      }
    },
    "cloudinit26": {
      "name": "cloud-init",
      "basis": "26.2",
      "sources": {
        "sad4ec0d2acc5": "https://github.com/canonical/cloud-init/blob/26.2/cloudinit/ssh_util.py#L548-L586",
        "s8de0318d9aa5": "https://github.com/canonical/cloud-init/blob/26.2/cloudinit/config/cc_set_passwords.py#L60-L90",
        "s368c8162762a": "https://github.com/canonical/cloud-init/blob/26.2/cloudinit/config/cc_set_passwords.py#L255-L255"
      }
    },
    "cloudinit20": {
      "name": "cloud-init",
      "basis": "20.1",
      "sources": {
        "s471abb6d2123": "https://github.com/canonical/cloud-init/blob/20.1/cloudinit/ssh_util.py#L338-L348",
        "sa8d2f85a5876": "https://github.com/canonical/cloud-init/blob/20.1/cloudinit/ssh_util.py#L17-L18",
        "s872ab5dff723": "https://github.com/canonical/cloud-init/blob/20.1/cloudinit/config/cc_set_passwords.py#L97-L122",
        "s7e40e982cb9f": "https://github.com/canonical/cloud-init/blob/20.1/cloudinit/config/cc_set_passwords.py#L230-L232",
        "s0963b02eb52a": "https://github.com/canonical/cloud-init/blob/20.1/cloudinit/ssh_util.py#L351-L387",
        "s6ef23ffda348": "https://github.com/canonical/cloud-init/blob/20.1/cloudinit/config/cc_set_passwords.py#L49-L49"
      }
    },
    "docker": {
      "name": "Docker Engine networking",
      "basis": "4e9a5751518ed8223a8dcde53693badddd72604f",
      "sources": {
        "sc920c6946fcf": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/packet-filtering-firewalls.md#L11-L32",
        "sb5ca9f87b1f3": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/packet-filtering-firewalls.md#L90-L102",
        "s45fc1f723790": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/packet-filtering-firewalls.md#L77-L88"
      }
    },
    "iproute2": {
      "name": "iproute2 ss manual",
      "basis": "v6.12.0",
      "sources": {
        "s2afc4764d5bb": "https://github.com/iproute2/iproute2/blob/v6.12.0/man/man8/ss.8#L33-L34",
        "sfaa932c2ca13": "https://github.com/iproute2/iproute2/blob/v6.12.0/man/man8/ss.8#L43-L44",
        "sd295f82d643f": "https://github.com/iproute2/iproute2/blob/v6.12.0/man/man8/ss.8#L162-L163",
        "s65278ee45850": "https://github.com/iproute2/iproute2/blob/v6.12.0/man/man8/ss.8#L374-L375",
        "s8ecdaf9e9ea7": "https://github.com/iproute2/iproute2/blob/v6.12.0/man/man8/ss.8#L377-L378",
        "s4e1c28d5adad": "https://github.com/iproute2/iproute2/blob/v6.12.0/man/man8/ss.8#L365-L369"
      }
    },
    "ubuntu-nc": {
      "name": "Ubuntu noble netcat-openbsd source",
      "basis": "c047f1a4572e796c8643fb7e5a719a9d960a677b",
      "sources": {
        "s478aaf9a8975": "https://git.launchpad.net/ubuntu/+source/netcat-openbsd/tree/nc.1?id=c047f1a4572e796c8643fb7e5a719a9d960a677b#n257",
        "sd7b31d3bc579": "https://git.launchpad.net/ubuntu/+source/netcat-openbsd/tree/nc.1?id=c047f1a4572e796c8643fb7e5a719a9d960a677b#n263",
        "scc48da80246b": "https://git.launchpad.net/ubuntu/+source/netcat-openbsd/tree/nc.1?id=c047f1a4572e796c8643fb7e5a719a9d960a677b#n308",
        "s5e260ceab82c": "https://git.launchpad.net/ubuntu/+source/netcat-openbsd/tree/netcat.c?id=c047f1a4572e796c8643fb7e5a719a9d960a677b#n899"
      }
    },
    "c9s-nmap": {
      "name": "CentOS Stream 9 nmap packaging",
      "basis": "17c2b7795d821cd7fbe311cf3f885be3ea1f122f",
      "sources": {
        "sd06e83963e39": "https://gitlab.com/redhat/centos-stream/rpms/nmap/-/blob/17c2b7795d821cd7fbe311cf3f885be3ea1f122f/nmap.spec#L133-L137",
        "s3ab25d24e37a": "https://gitlab.com/redhat/centos-stream/rpms/nmap/-/blob/17c2b7795d821cd7fbe311cf3f885be3ea1f122f/nmap.spec#L6-L8"
      }
    },
    "busybox": {
      "name": "BusyBox",
      "basis": "1_36_1",
      "sources": {
        "s34bdee292f79": "https://github.com/mirror/busybox/blob/1_36_1/networking/nc_bloaty.c#L61-L93",
        "sd707e18625cc": "https://github.com/mirror/busybox/blob/1_36_1/networking/nc.c#L136-L170",
        "s14b89daa008d": "https://github.com/mirror/busybox/blob/1_36_1/networking/nc.c#L30-L59"
      }
    },
    "sudo": {
      "name": "sudo sudoers manual",
      "basis": "SUDO_1_9_16p2",
      "sources": {
        "s8c1130b0a411": "https://github.com/sudo-project/sudo/blob/SUDO_1_9_16p2/docs/sudoers.man.in#L5650-L5655"
      }
    },
    "openssh86": {
      "name": "OpenSSH 8.6 server manual and source",
      "basis": "V_8_6_P1",
      "sources": {
        "s186454a4d9ce": "https://github.com/openssh/openssh-portable/blob/V_8_6_P1/sshd_config.5#L387-L392",
        "s45cda76498cb": "https://github.com/openssh/openssh-portable/blob/V_8_6_P1/sshd_config.5#L1747-L1762",
        "sb378b58e320c": "https://github.com/openssh/openssh-portable/blob/V_8_6_P1/servconf.c#L368-L369"
      }
    },
    "openssh87": {
      "name": "OpenSSH 8.7 server manual and source",
      "basis": "V_8_7_P1",
      "sources": {
        "sd039f0e22bc7": "https://github.com/openssh/openssh-portable/blob/V_8_7_P1/sshd_config.5#L880-L892",
        "s24b0ecfc32ef": "https://github.com/openssh/openssh-portable/blob/V_8_7_P1/servconf.c#L598-L598"
      }
    },
    "openssh80": {
      "name": "OpenSSH 8.0 source",
      "basis": "V_8_0_P1",
      "sources": {
        "s4ce6e99c4623": "https://github.com/openssh/openssh-portable/blob/V_8_0_P1/sshd.c#L1839-L1848",
        "sc63300c2e98a": "https://github.com/openssh/openssh-portable/blob/V_8_0_P1/servconf.c#L1001-L1163",
        "s1eaccebee3e6": "https://github.com/openssh/openssh-portable/blob/V_8_0_P1/servconf.c#L2238-L2267"
      }
    },
    "openssh79": {
      "name": "OpenSSH 7.9 source",
      "basis": "V_7_9_P1",
      "sources": {
        "sbef9136fcd7b": "https://github.com/openssh/openssh-portable/blob/V_7_9_P1/sshd.c#L1880-L1889",
        "s30e736efbe90": "https://github.com/openssh/openssh-portable/blob/V_7_9_P1/servconf.c#L988-L1150",
        "s0c362c6b3793": "https://github.com/openssh/openssh-portable/blob/V_7_9_P1/servconf.c#L2220-L2249"
      }
    },
    "cloudinit2621": {
      "name": "cloud-init",
      "basis": "26.2.1",
      "sources": {
        "sc60e38681017": "https://github.com/canonical/cloud-init/blob/26.2.1/cloudinit/ssh_util.py#L548-L569",
        "s0fc8a40c465b": "https://github.com/canonical/cloud-init/blob/26.2.1/cloudinit/ssh_util.py#L589-L632",
        "s021265fd3188": "https://github.com/canonical/cloud-init/blob/26.2.1/cloudinit/config/cc_set_passwords.py#L25-L30"
      }
    },
    "docker-advisory": {
      "name": "Docker firewalld reload advisory",
      "basis": "unknown",
      "sources": {
        "s16ae4ce7b239": "https://github.com/advisories/GHSA-x4rx-4gw3-53p4"
      }
    },
    "docker-docs": {
      "name": "Docker documentation (rolling)",
      "basis": "unknown",
      "sources": {
        "s5d6294cf605e": "https://docs.docker.com/reference/cli/docker/container/run/"
      }
    },
    "moby-source": {
      "name": "Docker Engine source",
      "basis": "v28.3.3",
      "sources": {
        "s3628cc930f31": "https://github.com/moby/moby/blob/v28.3.3/libnetwork/iptables/firewalld.go#L84-L101"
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
    "safe-transition": {"text": "Guide advice: first give every account that logs in, jobs included, a tested key. Confirm non-root key login and sudo in a fresh session (ssh -o ControlPath=none -o PreferredAuthentications=publickey, so no password can admit you) before disabling password/root access; have a way in without SSH, and retain the working session while testing.", "components": ["ssh", "openssh107"], "sources": ["ssh:s44f73ffcb41e", "openssh107:s355c1478efd6", "openssh107:s6c797c1a02b0"], "status": "REASONED"},
    "keys-only": {"text": "Guide advice: disable PasswordAuthentication and KbdInteractiveAuthentication; enable PubkeyAuthentication and prohibit root login. Before OpenSSH 8.7, where ChallengeResponseAuthentication is a separate keyword with the default yes that UsePAM uses, set it to no as well.", "components": ["ssh", "openssh82", "openssh86", "openssh87"], "sources": ["ssh:s44f73ffcb41e", "openssh82:sf83a6d5cce46", "openssh82:sbf2d52e92ec1", "openssh82:s638eb56bb6b6", "openssh86:s186454a4d9ce", "openssh86:s45cda76498cb", "openssh86:sb378b58e320c", "openssh87:sd039f0e22bc7", "openssh87:s24b0ecfc32ef"], "status": "REASONED"},
    "include-order": {"text": "OpenSSH 8.2 added server Include; OpenSSH 10.7p2 documents that, unless noted otherwise, each keyword uses its first obtained value, and lexical wildcard order supporting 00-hardening.conf. The cited Ubuntu focal OpenSSH 1:8.2p1-4 configuration and CentOS Stream 9 packaging place the drop-in Include near the top, before main-file settings. With ssh_pwauth: true, cloud-init 26.2 writes PasswordAuthentication yes to 50-cloud-init.conf when the main configuration includes that directory; cloud-init 20.1 instead updated the main file. Current distribution defaults and cloud-image prevalence remain unestablished.", "components": ["ssh", "openssh81", "openssh82", "openssh107", "ubuntu-focal", "rhel-c9s", "cloudinit26", "cloudinit20"], "sources": ["ssh:s44f73ffcb41e", "openssh82:s74206a9a30dd", "openssh107:sde3733d18b52", "openssh107:s6627f4b24427", "ubuntu-focal:sbc9404fbd678", "ubuntu-focal:s8681449a40db", "rhel-c9s:sd34862bbf569", "rhel-c9s:s87a3827a045e", "cloudinit26:sad4ec0d2acc5", "cloudinit26:s8de0318d9aa5", "cloudinit20:s471abb6d2123", "cloudinit20:sa8d2f85a5876", "rhel-c9s:s0a2ed08d7a83", "openssh81:s76bfb1ff5934", "ubuntu-focal:sc389a883f3ae", "cloudinit26:s368c8162762a", "cloudinit20:s872ab5dff723", "cloudinit20:s7e40e982cb9f"], "status": "REASONED"},
    "effective-config": {"text": "Guide advice: validate with sshd -t before reload; inspect sshd -T global values and -T -C for Match-specific settings. sshd -T reads the files, not the running sshd. As this guide's statement, service names differ by distribution.", "components": ["ssh"], "sources": ["ssh:sb997c8b05d0d"], "status": "REASONED"},
    "pam-bypass-fix": {"text": "OpenSSH 10.6p2 fixes a password authentication bypass, exploitable through sshd, on Linux systems that use the musl libc, when built and run with PAM support disabled; 10.7p2 adds a follow-up, so such builds should run 10.7p2 or later. A newer release is not proof of safety: check advisories for the exact version you run.", "components": ["openssh106", "openssh107"], "sources": ["openssh106:see3e7d8942b5", "openssh107:s0c3f614512c5"], "status": "REASONED"},
    "totp": {"text": "SSH TOTP uses google-authenticator-libpam through PAM keyboard-interactive; set up and test the module and enrol or exempt each account before changing the keys-only configuration.", "components": ["ssh", "totp"], "sources": ["ssh:s44f73ffcb41e", "totp:s6f787f7b4f18"], "status": "REASONED"},
    "duo": {"text": "Duo pam_duo provides the alternative push factor through PAM keyboard-interactive.", "components": ["ssh", "duo"], "sources": ["ssh:s44f73ffcb41e", "duo:s18b76ce18df1"], "status": "REASONED"},
    "mfa-methods": {"text": "UsePAM yes and AuthenticationMethods publickey,keyboard-interactive:pam require both methods; keep password/root login disabled and public keys enabled. Guide advice: before the change set up the PAM module, enrol or exempt every account that logs in and test it locally; keep a root session open until a new login works. No real login with a second factor was run.", "components": ["ssh", "duo"], "sources": ["ssh:s44f73ffcb41e", "duo:s18b76ce18df1"], "status": "REASONED"},
    "legacy-name": {"text": "Older configurations use ChallengeResponseAuthentication for KbdInteractiveAuthentication, a separate keyword before OpenSSH 8.7; enable the spelling present when configuring PAM MFA.", "components": ["ssh", "duo", "openssh82", "openssh86", "openssh87"], "sources": ["ssh:s44f73ffcb41e", "duo:s18b76ce18df1", "openssh82:sf83a6d5cce46", "openssh82:s638eb56bb6b6", "openssh86:s186454a4d9ce", "openssh86:s45cda76498cb", "openssh86:sb378b58e320c", "openssh87:sd039f0e22bc7", "openssh87:s24b0ecfc32ef"], "status": "REASONED"},
    "pq-kex": {"text": "OpenSSH 10.7p2 client and server default KexAlgorithms start with mlkem768x25519-sha256 and the server default omits diffie-hellman-group methods. ssh -Q kex lists supported methods; WarnWeakCrypto defaults to yes and flags non-post-quantum KEX. Guide advice: leave it on; hybrid KEX is recommended, not required, pure ML-KEM is approved, and home-made combiners are a finding.", "components": ["openssh107"], "sources": ["openssh107:sacb0b7bcc9fd", "openssh107:s22a8fe948e48", "openssh107:s1ceb27b21c43", "openssh107:s8202aa1eb7f1", "openssh107:scb8b8277d12e"], "status": "REASONED"},
    "kex-next-release": {"text": "From OpenSSH 10.7 the classical default key exchanges start with P-384 and P-521. The next release turns off finite-field Diffie-Hellman in the client and elliptic curves under 384 bits in the server by default. Guide reading: this includes Curve25519, so update clients without a post-quantum method now.", "components": ["openssh107"], "sources": ["openssh107:s0c3f614512c5", "openssh107:sacb0b7bcc9fd"], "status": "REASONED"},
    "ssh-key-type": {"text": "NIST deprecates P-256 and Ed25519 now and disallows new signatures with them after 31 December 2027. Guide advice: make ECDSA P-384 keys, or ssh-mldsa44-ed25519 (from 10.6) or ssh-mldsa87-p384 (from 10.7) where both ends have it, with a P-384 key beside it, since the hybrids follow an IETF draft.", "components": ["nist-dates", "openssh107", "openssh106"], "sources": ["nist-dates:s5c28117d1be6", "openssh107:s0c3f614512c5", "openssh107:s61d7ae26e8af", "openssh107:sdd8a4aa27053", "openssh106:sff57910a10e0", "openssh106:s4e28b5e4f69d"], "status": "REASONED"},
    "ssh-user-key-change": {"text": "Guide advice: add the new user key beside the old one, prove it alone with IdentitiesOnly in a second session while the first stays open, do so for every server and job, only then comment out the old line, and last rename the backup copy. A login with a new P-384 key alone ran with OpenSSH 10.2p1, sshd -i and no network; the other commands were not run.", "components": ["openssh107", "ssh"], "sources": ["openssh107:sc6f0dd2f826c", "openssh107:sf88eff73f967", "ssh:sb997c8b05d0d"], "status": "REASONED"},
    "ssh-host-key-change": {"text": "sshd takes several HostKey files, and one HostKey line replaces the built-in list. UpdateHostKeys, on by default with the default UserKnownHostsFile and without VerifyHostKeyDNS, adds a server's other keys after a login with a trusted one. Both ran with OpenSSH 10.2p1, sshd -i and no network. Guide advice, not run: add the new host key beside the old, prove it on each client, remove the old last.", "components": ["openssh107"], "sources": ["openssh107:s3fe30a096e45", "openssh107:s983f43b229be", "openssh107:s71e4d004f4e4", "openssh107:s978f842555d7", "openssh107:sfd6e15ac0e55"], "status": "REASONED"},
    "ufw-default": {"text": "Guide advice: list the listeners and ask which to keep. Admit SSH first, then each kept service, and TCP 80 and 443 only on a web host whose TLS layer runs; then set deny incoming, allow outgoing unless the host already restricts outbound traffic, and enable UFW. Have console access ready. A forwarding host needs its route rules first, as ufw ships with forwarding denied.", "components": ["ufw"], "sources": ["ufw:scff3a017f30b"], "status": "REASONED"},
    "ufw-ssh": {"text": "Guide advice: add the admin-source allow for the port sshd listens on first and alone. Only if it succeeded and ufw show added lists it with your range and port, remove every rule that opens the SSH port to any address, which a narrower rule does not replace, except one limited to a private interface. The first matching rule wins, so an older deny or reject above the new allow can still block SSH.", "components": ["ssh", "ufw"], "sources": ["ssh:sb997c8b05d0d", "ufw:scff3a017f30b"], "status": "REASONED"},
    "ssh-connection": {"text": "Guide advice: check the range and the port against SSH_CONNECTION, which holds the client address first and the server port last. The range should cover every address the administrator may come from; for IAP or Bastion, use the whole documented range.", "components": ["ssh", "gcp-iap", "azure-docs"], "sources": ["ssh:s4bb49725d2ad", "gcp-iap:s7e6eda97f950", "azure-docs:s6d46120d991b"], "status": "REASONED"},
    "ufw-shipped": {"text": "As ufw 0.36.2 ships, before.rules and before6.rules accept all loopback traffic, and ufw.defaults sets IPV6=yes, with which rules that match both address families apply to both. The ufw manual warns that enabling ufw may drop existing connections such as SSH. Over SSH, enable asks first; any answer but yes prints Aborted and still exits 0. A default command briefly stops an active ufw.", "components": ["ufw", "ufw-source"], "sources": ["ufw:scff3a017f30b", "ufw-source:s87ce8cc44caf"], "status": "REASONED"},
    "brokered-ssh": {"text": "SSM SSH uses the agent's outbound TLS connection and needs no inbound port on the managed node; allow outbound HTTPS 443 to the documented Systems Manager endpoints. A tailnet ordinarily needs no inbound internet firewall port, and Tailscale SSH accepts tailnet traffic on port 22. IAP requires cloud ingress from 35.235.240.0/20, or 2600:2d00:1:7::/64 for IPv6 VMs, to SSH's default port 22 or its configured port; where an NSG is applied to the target VM subnet, Bastion requires an inbound SSH rule on default port 22 or a custom port with Standard or Premium SKU. Microsoft's best practice scopes that rule's source to the AzureBastionSubnet IP range. As this guide's advice, check the host firewall for the broker paths; the cited IAP and Bastion pages name no ufw or firewalld rule; Tailscale has an optional ufw allow 41641/udp.", "components": ["ufw", "aws-ssm", "gcp-iap", "azure-docs", "tailscale-docs"], "sources": ["ufw:scff3a017f30b", "aws-ssm:s06a2a8e07062", "aws-ssm:s0f77b30546ee", "gcp-iap:s7e6eda97f950", "azure-docs:s6d46120d991b", "tailscale-docs:scf48029376f6", "tailscale-docs:s44f0b2a0a8ba"], "status": "REASONED"},
    "firewalld-zone": {"text": "Guide advice: find the public interface zone. First add the admin rich rule for sshd's port permanently, with family ipv4 or ipv6 to match the range. Only if it is stored with your range and port, remove the zone's broad ssh service and reload; only a new login after that tests the rule. Then enable the service for boot. A reload drops runtime-only rules and can unbind an interface.", "components": ["firewalld"], "sources": ["firewalld:sa1a1385129f1", "firewalld:sc1cb4d135f3b", "firewalld:sf901d1378b71"], "status": "REASONED"},
    "firewalld-before-reload": {"text": "Guide advice: a lower priority number puts your rule before an older reject or drop rule in the same zone. A reload loses running rules that are not stored, so the guide's check stops if zones or policies differ from the stored ones, or if a direct rule or an ipset exists. Store the other administrators' rules and kept services.", "components": ["firewalld"], "sources": ["firewalld:sa1a1385129f1", "firewalld:sc1cb4d135f3b"], "status": "REASONED"},
    "firewalld-audit": {"text": "Guide advice: inspect applicable zones for other services, port ranges, forward ports, source ports, protocol/source allowances or ACCEPT targets that reopen the SSH port. The narrow rich rule does not supersede them. The guide's check stops at a zone in use whose target is ACCEPT, except Docker's own while that holds only Docker's bridges and no source.", "components": ["firewalld"], "sources": ["firewalld:sa1a1385129f1", "firewalld:sc1cb4d135f3b"], "status": "REASONED"},
    "other-nftables": {"text": "Guide advice: run the check first. It reads the nftables ruleset and stops at a table, chain, or rule in INPUT or PREROUTING, it does not know by name. ufw adds its jumps after the rules already in INPUT. In nftables a drop is final. As this guide's reasoning, an allow in ufw or firewalld cannot open what such a rule drops. Tailscale, while it manages netfilter, accepts tailnet traffic before ufw.", "components": ["nftables", "ufw-source", "tailscale-source"], "sources": ["nftables:s9feaf2cc6088", "ufw-source:s87ce8cc44caf", "tailscale-source:s7fe1ec4bdb44", "tailscale-source:s339c472384c4", "tailscale-source:s7291d2cefba3", "tailscale-source:s403c3b6ba90d", "tailscale-source:sba227e20e9cd", "tailscale-source:s72c4c1e6af35", "tailscale-source:sadc46ce364dd", "tailscale-source:s230588872e05"], "status": "REASONED"},
    "other-legacy": {"text": "Observed by this guide, not in a cited source: nft list ruleset did not show an iptables-legacy rule. The guide's check also reads the legacy IPv4 and IPv6 tables, and stops at a rule in them or if they are loaded and cannot be read. It also stops if a listed service may load other rules at boot, and shows where ufw's before and after files differ from the package's copies.", "components": ["nftables"], "sources": ["nftables:s9feaf2cc6088"], "status": "REASONED"},
    "firewalld-podman": {"text": "Podman's documentation says that rootful Podman relies on firewall rules, that firewall-cmd --reload deletes them, and that podman network reload restores connectivity. This guide has not checked what ufw or firewalld does with a port that Podman publishes.", "components": ["podman"], "sources": ["podman:sb4c4e8c4ad6b"], "status": "REASONED"},
    "docker-bypass": {"text": "With Docker Engine default Linux bridge firewall rules, published container traffic is diverted before UFW settings; with firewalld, Docker adds a docker zone with target ACCEPT and a policy forwarding to it from any zone. Consult docker.md before relying on the host firewall. As this guide's assessment, other modes, including the userland proxy, need separate review there.", "components": ["docker"], "sources": ["docker:sc920c6946fcf", "docker:sb5ca9f87b1f3", "docker:s45fc1f723790"], "status": "REASONED"},
    "fail2ban": {"text": "Use fail2ban to ban repeated authentication failures against SSH/login services. Guide advice: put your admin range in ignoreip and reload fail2ban before this guide's login tests; this guide saw 1.1.0 apply an edit only after a reload.", "components": ["fail2ban", "fail2ban-conf"], "sources": ["fail2ban:s7a37ae416e85", "fail2ban-conf:s562d3beb5101"], "status": "REASONED"},
    "crowdsec": {"text": "CrowdSec is the alternative: its crowdsecurity/sshd collection detects SSH brute force. As this guide's assessment, blocking also needs a remediation component. AllowLists exempt addresses and CIDR ranges.", "components": ["crowdsec", "crowdsec-hub"], "sources": ["crowdsec:saa5805850044", "crowdsec-hub:scbc61c360cb0"], "status": "REASONED"},
    "updates": {"text": "Automate security patches with unattended-upgrades on Debian/Ubuntu or dnf-automatic on RHEL-family systems, configured to install them. Ubuntu noble's postinst conditionally writes 20auto-upgrades, and apt-daily-upgrade invokes unattended-upgrade when its periodic interval permits; its allowed origins include the release and security pockets. CentOS Stream 9 packages dnf-automatic. Upstream DNF 4.14.0 ships the cited automatic.conf defaults apply_updates=no and upgrade_type=default and the cited timers; enable dnf-automatic-install.timer and select upgrade_type=security for security-only installation. CentOS Stream 9 applies downstream dnf-automatic patches this guide has not reviewed, so its packaged defaults remain unestablished. Other Debian and RHEL-family package defaults remain unestablished.", "components": ["ubuntu-uu", "ubuntu-apt", "c9s-dnf", "dnf4"], "sources": ["ubuntu-uu:sf087d7bd33d0", "ubuntu-uu:s665816188e55", "ubuntu-apt:sca779f690beb", "ubuntu-apt:sfd64eba4bd67", "ubuntu-apt:s11bc9e19894d", "c9s-dnf:s9b090e2053b2", "c9s-dnf:s32a269377ebb", "c9s-dnf:s006862fe84d1", "c9s-dnf:s50216e5989bf", "dnf4:s97934a4740a2", "dnf4:sbd65ffa4b83c", "dnf4:s5619c2b76401", "dnf4:sb4ab6d87f528", "dnf4:s189a68fdfaad"], "status": "REASONED"},
    "verify-listeners": {"text": "Inventory intended TCP/UDP listeners and addresses in both IP families with explicit ss -4 and -6 runs. Ubuntu noble netcat-openbsd supports -v, -z and -w; CentOS Stream 9 packages Ncat as an nc alternative, but behaviour of packaged 7.92 remains unestablished. BusyBox 1.36.1 small nc lacks -v while its 1.10-compatible applet lists -v. As this guide's assessment, refusal or timeout proves only that this connection failed; local errors, unsupported options and exit 1 without output are inconclusive. The OpenSSH 10.7p2 client options select password, disable public key; the literal Permission denied (publickey) is this guide's reasoned expectation dependent on server-advertised methods, while immediate failure with NO password prompt and a Permission denied (...) method list naming neither password nor keyboard-interactive are required. As this guide's reasoning, the client prints the server's remaining methods in that list.", "components": ["ufw", "iproute2", "ubuntu-nc", "c9s-nmap", "busybox", "openssh107"], "sources": ["ufw:scff3a017f30b", "iproute2:s2afc4764d5bb", "iproute2:sfaa932c2ca13", "iproute2:sd295f82d643f", "iproute2:s65278ee45850", "iproute2:s8ecdaf9e9ea7", "iproute2:s4e1c28d5adad", "ubuntu-nc:s478aaf9a8975", "ubuntu-nc:sd7b31d3bc579", "ubuntu-nc:scc48da80246b", "c9s-nmap:sd06e83963e39", "busybox:sd707e18625cc", "busybox:s34bdee292f79", "busybox:s14b89daa008d", "c9s-nmap:s3ab25d24e37a", "ubuntu-nc:s5e260ceab82c", "openssh107:s6c797c1a02b0", "openssh107:sa8cd807d2654", "openssh107:sa7ae0f66b57b", "openssh107:s68dbefe98ae9"], "status": "REASONED", "verify": [1, 2, 3]},
    "verify-firewall": {"text": "UFW status must read active, with default-deny ingress and admin-scoped SSH allowances; inspect show raw too, as status omits /etc/ufw rules and an emptied INPUT. If UFW is inactive or not found, the block looks for a running firewalld and ends with status 3 if none is shown. The probe from outside shows an older accept outside ufw. Where secure_path is set, sudo searches it, not your PATH.", "components": ["ufw", "ufw-source", "firewalld", "sudo"], "sources": ["ufw:scff3a017f30b", "ufw-source:s87ce8cc44caf", "firewalld:sa1a1385129f1", "sudo:s8c1130b0a411"], "status": "REASONED", "verify": [1]},
    "verify-external": {"text": "Guide advice: a disallowed source must fail to reach the SSH port (TCP 22 by default) while allowed SSH works; correlate effective rules. As this guide's assessment, refusal alone, local errors and unsupported netcat options are inconclusive. Probe each public IPv4 and IPv6 address.", "components": ["ufw", "firewalld"], "sources": ["ufw:scff3a017f30b", "firewalld:sa1a1385129f1"], "status": "REASONED", "verify": [2]},
    "verify-password": {"text": "A password-only SSH attempt must fail immediately without a password prompt and show a Permission denied (...) method list naming neither password nor keyboard-interactive. As this guide's reasoning, the client prints the server's remaining methods in that list; a prompt or a list naming either method means that path is still on.", "components": ["ssh", "openssh107"], "sources": ["ssh:s44f73ffcb41e", "openssh107:sa7ae0f66b57b", "openssh107:s68dbefe98ae9", "openssh107:s6c797c1a02b0", "openssh107:sa8cd807d2654", "openssh107:s355c1478efd6"], "status": "REASONED", "verify": [3]},
    "verify-mfa": {"text": "After key acceptance require a code, reject wrong/omitted codes and unenrolled users without nullok, and use Duo failmode=secure; test before closing the working session.", "components": ["ssh", "totp", "duo"], "sources": ["ssh:s44f73ffcb41e", "totp:s6f787f7b4f18", "duo:s18b76ce18df1"], "status": "REASONED", "verify": [3]},
    "old-match-test": {"text": "By source, plain sshd -T of OpenSSH 7.9 and 8.0 ends with an error at a Match line of any kind but All and RDomain. Run 29 and 31 December 2026: so on upstream 8.0p1 and Debian 10, while on AlmaLinux 8 it works. With -C, AlmaLinux 8 and 8.2p1 skip a left-out host or laddr without an error. Guide advice: on any release check each Match line with -C and every attribute it uses.", "components": ["openssh79", "openssh80"], "sources": ["openssh79:sbef9136fcd7b", "openssh79:s30e736efbe90", "openssh79:s0c362c6b3793", "openssh80:s4ce6e99c4623", "openssh80:sc63300c2e98a", "openssh80:s1eaccebee3e6"], "status": "REASONED"},
    "cloud-init-rerun": {"text": "With ssh_pwauth: true, cloud-init 20.1 sets every PasswordAuthentication line of the main sshd_config to yes; 26.2.1 does so where that file has no Include line for the drop-in directory. The step runs once per instance; as this guide's reasoning, again on a server made from an image. Guide advice: set ssh_pwauth to false at its origin and check sshd -T there. No cloud-init was run.", "components": ["cloudinit20", "cloudinit2621"], "sources": ["cloudinit20:s0963b02eb52a", "cloudinit20:s6ef23ffda348", "cloudinit2621:sc60e38681017", "cloudinit2621:s0fc8a40c465b", "cloudinit2621:s021265fd3188"], "status": "REASONED"},
    "docker-reload": {"text": "Docker Engine 28.2.0 to before 28.3.3 does not re-create all its filtering rules after a firewalld reload; the advisory's workaround is a daemon restart. Guide advice: use the latest release. First see to containers started with --rm or by a service or unit: save settings and data, remake --rm ones. Then update; restart the daemon if the old version shows; after block 2 run docker.md's check.", "components": ["docker-advisory", "docker-docs"], "sources": ["docker-advisory:s16ae4ce7b239", "docker-docs:s5d6294cf605e"], "status": "REASONED"},
    "docker-start-reload": {"text": "By its v28.3.3 source, the Docker daemon reloads firewalld as it starts if it had to add its zone or forwarding policy, so stored rules can take effect before block 2. Not read at 29.10.2 and not run. Guide advice: keep the session open and test a new login directly after the restart.", "components": ["moby-source"], "sources": ["moby-source:s3628cc930f31"], "status": "REASONED"},
    "old-include-runs": {"text": "Run 29 and 31 December 2026 in containers: with the block only in the drop-in, password login was still yes with upstream 8.0p1, Debian 10 (7.9p1) and AlmaLinux 8 (8.0p1). On the first two an Include line is a fatal bad option; AlmaLinux 8 accepts one. Guide advice: before 8.2, put the block at the top of the main file, above every Match line, and write no Include line. OpenSSH 8.1 was not run.", "components": ["openssh81", "openssh82"], "sources": ["openssh81:s76bfb1ff5934", "openssh82:s74206a9a30dd"], "status": "REASONED"}
  }
}
````
<!-- version-basis:end -->
