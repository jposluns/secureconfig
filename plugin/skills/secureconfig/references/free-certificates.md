# Free publicly trusted certificates (ACME)

ACME is the protocol Let's Encrypt and similar authorities use to issue TLS certificates automatically after a client proves domain control. This guide helps your AI assistant obtain them securely, including a suitable challenge, Certbot or a built-in ACME client, automated renewal, testing against staging first, and CAA records.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/free-certificates.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against Let's Encrypt documentation (no recorded version), Certbot reconfigure minimum 2.3.0, acme.sh 3.1.8, Certbot user guide and source v5.12.1, Certbot Cloudflare DNS plugin v5.12.1, Caddy automatic HTTPS v2.11.9, and certmagic ACME implementation v0.25.6, plus 12 more recorded bases; 1 further source is pinned to a commit and 2 carry no recorded version. Metadata reviewed 2027-01-01; documentation checked September 2026. The guide records 46 claims: 1 demonstrated by a check that ran; 45 reasoned from cited sources and any earlier-form run (not a live demonstration of the shipped form).

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

Publicly trusted certificates are free through ACME certificate authorities such as Let's Encrypt and ZeroSSL. Browsers and libraries accept them without any client-side configuration, which is why this guide assesses them as the correct choice for every service with a public DNS name. Use [self-signed.md](self-signed.md) only when no public domain exists; a host that cannot accept inbound connections can still get a publicly trusted certificate through the DNS-01 challenge (below), or serve behind [cloudflare.md](cloudflare.md).

**With a certificate from Let's Encrypt you need to do nothing about P-256 CA keys. With any other public certificate, check its chain now, before 23 February 2027.** Windows and then the browsers stop trusting public CAs with P-256 keys, and Google Trust Services revokes its own: see [P-256 CA keys](#p-256-ca-keys-check-your-chain-before-23-february-2027).

## Prerequisites

- A public DNS record (`A`/`AAAA` or `CNAME`) pointing at the server, for the HTTP-01 and TLS-ALPN-01 challenges; the DNS-01 challenge instead needs only control of the challenge `TXT` record and can certify a host with no public address record or inbound port.
- For the HTTP-01 challenge: inbound port 80 reachable from the internet.
- For the TLS-ALPN-01 challenge: inbound port 443. Caddy's ACME issuer enables this challenge when DNS-01 is not configured and TLS-ALPN-01 is not disabled; Traefik also uses it. Caddy can use an alternate local port if port 443 forwards to it.
- For the DNS-01 challenge (required for wildcard certificates), automated issuance and renewal need an automated way to update the provider's TXT record; this guide advises using a DNS plugin and scoped API credentials, while Certbot also documents manual authentication hooks for automated challenges. Manual DNS-01 is also possible with `certbot certonly --manual --preferred-challenges dns`, creating the TXT record by hand; the Certbot v5.12.1 guide says certificates obtained this way do not auto-renew without an authentication hook (`--manual-auth-hook`) that automates the challenge.

If none of these is possible, use [cloudflare.md](cloudflare.md) instead.

## Certbot with Let's Encrypt

Certbot is the reference ACME client. Install it from your distribution or via snap:

```bash
# Debian/Ubuntu
sudo apt install certbot python3-certbot-nginx python3-certbot-apache

# Any distribution with snapd
sudo snap install --classic certbot
sudo ln -s /snap/bin/certbot /usr/bin/certbot
```

Issue and install in one step when certbot supports your web server:

```bash
sudo certbot --nginx  -d example.com -d www.example.com
sudo certbot --apache -d example.com -d www.example.com
```

Issue only the certificate when you configure the server yourself, or when no web server is running yet:

```bash
# Standalone: certbot binds port 80 itself; stop anything using it first (and for a host whose web server will own :80, switch this certificate to --webroot or the server plugin, or add pre/post hooks that free the port, so unattended renewal can still bind)
sudo certbot certonly --standalone -d example.com

# Webroot: upgrade to Certbot 5.10.0 or later before running this command.
# The existing web server keeps running and serves the challenge files.
sudo certbot certonly --webroot -w /var/www/html -d example.com
```

Certbot advisory GHSA-9qv6-9g6h-3x7x, rated high, describes a symlink race in the webroot plugin that lets an unprivileged webroot owner make Certbot's root process change the owner and mode of an arbitrary file, and lists every version before 5.10.0, 2.3.0 included, as vulnerable ([Certbot GHSA-9qv6-9g6h-3x7x](https://github.com/certbot/certbot/security/advisories/GHSA-9qv6-9g6h-3x7x)). The Certbot change log records the fix in its 5.10.0 entry ([Certbot change log (v5.12.1, 5.10.0 entry)](https://github.com/certbot/certbot/blob/v5.12.1/certbot/CHANGELOG.md#L53-L57)). The advisory says the race recurs on every issuance and renewal and affects a webroot, or its parent directory, that an account other than the one running Certbot can write to ([Certbot GHSA-9qv6-9g6h-3x7x](https://github.com/certbot/certbot/security/advisories/GHSA-9qv6-9g6h-3x7x)). Upgrade to Certbot 5.10.0 or later before issuing or renewing with the webroot plugin. Until Certbot is updated, do not issue or renew with the webroot plugin in that case, including the scheduled `certbot renew` of a certificate first obtained with `--webroot`, since renewal reuses the original plugin ([Certbot v5.12.1 renew selection](https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L686-L699)) (this guide's reading).

Wildcard certificates require the DNS-01 challenge. For automated issuance and renewal, use a DNS plugin as this guide advises (for example `python3-certbot-dns-cloudflare`). DNS plugins are not included in a default Certbot installation and must be installed separately ([Certbot v5.12.1 DNS plugins](https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L194-L220)). For a Python installation, the Cloudflare plugin requires version 4.0 or newer of the Cloudflare Python library as of Certbot 5.6.0 ([Certbot change log](https://github.com/certbot/certbot/blob/v5.12.1/certbot/CHANGELOG.md#L91-L95)). Scope provider API credentials to least privilege: use a Cloudflare API token with `Zone:DNS:Edit` on only the required zones; never use the account-wide Global API Key. Keep the credentials file readable only by root (`chmod 600` the file in a `700` directory; Certbot warns when other users can read it):

```bash
sudo certbot certonly --dns-cloudflare \
  --dns-cloudflare-credentials /root/.secrets/cloudflare.ini \
  -d example.com -d "*.example.com"
```

Certificates land in stable paths that server configuration should reference directly:

```
/etc/letsencrypt/live/example.com/fullchain.pem   # certificate plus chain
/etc/letsencrypt/live/example.com/privkey.pem     # private key
```

This guide advises keeping the private key on the server: do not copy it into a repository, image or ticket, and give read access only to the account that runs the server or the deploy hook. Certbot v5.12.1 creates the `live`, `archive` and `renewal` directories with mode `0700` when they do not exist, and writes each new private key under `archive` with mode `0600`, linked from `live` ([Certbot v5.12.1 storage.py](https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/storage.py#L1035-L1076)). Its user guide says private keys for new certificates default to `0600` as of Certbot 0.29.0 and that changes to the key's group mode or group owner are kept on renewal; for a server that drops root before reading the key, it gives `chgrp` and `chmod 0640` ([Certbot v5.12.1 user guide](https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L1040-L1063)).

As of Certbot 5.11.0, new certificates default to ECDSA P-384 (`secp384r1`) private keys, Certbot says that for most users renewals also switch to P-384, and existing RSA certificates keep renewing with RSA ([Certbot v5.12.1 key types](https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L511-L518)). The v5.12.1 CLI help gives `secp384r1` as the `--elliptic-curve` default ([Certbot v5.12.1 CLI help](https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/cli-help.txt#L221-L222)), and Certbot documents `--elliptic-curve secp256r1` for anyone who must keep P-256 ([Certbot v5.12.1 P-256 option](https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L516-L517)). Keep P-256 only for a client that cannot use P-384: NIST has deprecated it and disallows new signatures with it after 31 December 2027 ([NIST timelines](https://csrc.nist.gov/projects/crypto-transitions/timelines)). The cited Certbot documentation does not say which users fall outside "most users". This guide read the following in the v5.12.1 source and did not run it: Certbot saves an option to the renewal configuration only when the user set it ([Certbot v5.12.1 saved options](https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/storage.py#L301-L305)), apart from a few values such as `server` and `key_type`, which it always saves ([Certbot v5.12.1 saved values](https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/storage.py#L298-L315)). It lists `elliptic_curve` among the options restored on renewal ([Certbot v5.12.1 restored options](https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/renewal.py#L54-L54)), and restores a stored value unless the command line sets it ([Certbot v5.12.1 restore step](https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/renewal.py#L244-L247)). So a lineage whose renewal configuration stores `elliptic_curve`, such as `secp256r1`, likely keeps that curve on renewal (this guide's reading). Since Certbot 5.12.0, `certbot certificates` shows each certificate's key strength, so check it after the next renewal ([Certbot v5.12.1 change log, 5.12.0 entry](https://github.com/certbot/certbot/blob/v5.12.1/certbot/CHANGELOG.md#L18-L18)). In Apache built with OpenSSL 3.5.0 or later, the options file that Certbot 5.12.0 installs allows ML-KEM hybrid handshakes ([Certbot v5.12.1 change log, Apache options file](https://github.com/certbot/certbot/blob/v5.12.1/certbot/CHANGELOG.md#L23-L23)).

**If you used `--reuse-key`, act yourself: a renewal keeps your old P-256 key.** Certbot calls that insecure. First look for what depends on the old key, such as a DNS record or an app that pins it, and plan its change: that can be why the option was set. The way back is the old numbered files in `/etc/letsencrypt/archive/NAME/`, as in [What to do](#p-256-ca-keys-check-your-chain-before-23-february-2027) below. Then, for each such certificate, run once `sudo certbot renew --force-renewal --reuse-key --new-key --elliptic-curve secp384r1 --cert-name NAME` ([Certbot v5.12.1 reuse-key warning](https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L520-L529)). Forcing renewal may run into rate limits. `certbot certonly` generally does not keep settings such as `reuse_key`, so repeat them on its command line ([Certbot v5.12.1 change log, 5.11.0 entry](https://github.com/certbot/certbot/blob/v5.12.1/certbot/CHANGELOG.md#L39-L50)).

## Renewal

Let's Encrypt certificates are valid for 90 days at the time of writing, so renewal must be automated. The Certbot v5.12.1 guide says most installations come with a scheduled `certbot renew` task and says that, on Linux and BSD, you can check cron or systemd timers if unsure ([Certbot v5.12.1 user guide](https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L957-L974)). Confirm that your installation (package and snap installs included) has a working scheduled `certbot renew` task, and reload the server after each renewal:

```bash
sudo systemctl list-timers | grep -i certbot       # a certbot timer must be listed; for cron, /etc/crontab or /etc/cron.*/* must contain certbot renew
sudo certbot renew --dry-run --run-deploy-hooks    # test renewal and run applicable deploy hooks after success
```

By default, this dry run uses Let's Encrypt staging ([Certbot v5.12.1 dry-run note](https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L1244-L1245)). With `--run-deploy-hooks`, a successful dry run runs applicable deploy hooks against the current certificate. Check the hook output for errors because a failing hook does not by itself make Certbot exit nonzero ([CLI help](https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/cli-help.txt#L254-L264), [hook behavior](https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L709-L714)).

Install the reload hook durably: pass `--deploy-hook "systemctl reload nginx"` on the initial `certonly`/`run` (Certbot saves it to the renewal config only when a certificate is actually obtained or renewed). Alternatively, drop an executable script into `/etc/letsencrypt/renewal-hooks/deploy/` (when directory hooks are enabled, it runs after successful renewal and, since Certbot 5.3.0, after a new certificate from `certonly` or `run` ([Certbot v5.12.1 change log](https://github.com/certbot/certbot/blob/v5.12.1/certbot/CHANGELOG.md#L137-L137), [Certbot v5.12.1 deploy hook code](https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/hooks.py#L220-L223))), or add it later with `certbot reconfigure` (Certbot 2.3.0 and later) ([Certbot v5.12.1 deploy hooks](https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L718-L749)). In v5.12.1, `reconfigure` saves options after a successful test renewal, using staging for the default Let's Encrypt server ([Certbot user guide](https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L903-L912)). When changing the deploy hook, add `--run-deploy-hooks` to test it ([CLI help](https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/cli-help.txt#L254-L264)). In Certbot v5.12.1, a bare `certbot renew --deploy-hook ...` skips renewal when no certificate is due and does not save that hook to a renewal configuration; use one of the durable methods above. Certbot 4.0.0 replaced the fixed 30-day threshold with a lifetime-based default ([Certbot v5.12.1 renew selection](https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L686-L699)). In v5.12.1, the fallback is one-third of the lifetime remaining, or one-half for certificates valid for less than 10 days ([Certbot v5.12.1 renewal default](https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/renewal.py#L415-L433)). Certbot uses the fallback only when neither a CA-suggested ACME Renewal Information (ARI) time nor `renew_before_expiry` is available. Either can make the certificate due, and a revocation check can also trigger renewal ([Certbot v5.12.1 renewal decision](https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/renewal.py#L435-L491)). This guide assesses a certificate that issues once and then expires in production as the most common ACME failure, so monitor the served certificate's expiry and alert on renewal failure rather than relying on CA reminder emails; the dry run belongs in your deployment checklist.

Lifetimes are getting shorter. Per Let's Encrypt as of September 2026: 6-day short-lived certificates are available now to every subscriber; the default `classic` profile moves to 64-day certificates on 2027-02-10 and to 45-day certificates on 2028-02-16. Industry rules cap the life of a new public certificate at 200 days now, at 100 days from 2027-03-15 and at 47 days from 2029-03-15 ([Baseline Requirements 2.3.2, section 6.3.2](https://cabforum.org/working-groups/server/baseline-requirements/requirements/)). This guide assesses that any renewal step involving a person will fail at those lifetimes and that the automation above is the only viable path. Let's Encrypt also switched off its OCSP service on 2025-08-06 and publishes revocation only through CRLs, so do not add OCSP stapling directives for Let's Encrypt certificates.

## Rate limits

Let's Encrypt enforces per-domain issuance limits. Test against the staging environment (`certbot --staging` or `--test-cert`) until the configuration works, then issue the real certificate. Current limits: https://letsencrypt.org/docs/rate-limits/

## CAA records

A CAA DNS record restricts which certificate authorities may issue for your domain, limiting mis-issuance. Set it to the CA you use, for example `example.com. CAA 0 issue "letsencrypt.org"` for Let's Encrypt. Certificate-transparency monitoring detects mis-issuance after the fact; CAA constrains it beforehand, so treat the two as complementary, not as alternatives. A CA checks the closest CAA record set: it looks up the requested name, following any alias (CNAME), and climbs one label at a time toward, but not including, the DNS root until it finds a set, so a set on your registered domain also covers its subdomains unless a subdomain has its own. Properties tagged `issuewild`, when present, control wildcard issuance. The second block under Verify finds that set for your host name with `dig`.

## P-256 CA keys: check your chain before 23 February 2027

**Who needs to do nothing.** You, if your certificate comes from Let's Encrypt: its roots and intermediates have P-384 or RSA keys ([Let's Encrypt chains](https://letsencrypt.org/certificates/), [key sizes](https://letsencrypt.org/2026/12/03/crypto-algorithms.html)).

**Who must act.**

- **Your certificate comes from Google Trust Services, from WE1, WE2, WE3, WE4 or WE5: renew it now.** The issuer line of the certificate names the CA.
- **A host or CDN manages your certificate:** ask that service, or wait for it. Cloudflare says that it finishes by 15 January 2027 ([Cloudflare](https://blog.cloudflare.com/pq-your-domain/)).
- **Any other public CA:** check your chain now. This guide did not read the CA key types of ZeroSSL, which acme.sh uses by default.

**What happens, and when.**

- On or before 15 March 2027, "in the near future": Google Trust Services revokes WE1 to WE5, which have P-256 keys, and asks you to replace their certificates as soon as possible ([revocation](https://developers.google.com/public-key-infrastructure/updates/december2026-ecdsa-intermediate-revocation), [last day](https://developers.google.com/public-key-infrastructure/updates/december2026-issuing-ca-defaults)). So do not wait for 23 February. Since 18 December 2026 its new ECDSA chains come from WE6, which has a P-384 key. RSA stays its default, so you get WE6 only with `?chain_attributes=ecc` on the ACME directory URL; the RSA chain has no P-256 CA either ([chains](https://developers.google.com/public-key-infrastructure/updates/december2026-default-chains)).
- 23 February 2027: Windows removes ECDSA P-256 root certificates ([Microsoft](https://github.com/TrustedRootProgram/Program-Requirements/blob/b0096788702a93d7061eb491d5eeb9c7cfa1b07d/Announcements.md)).
- 15 March 2027: Edge stops trusting a site certificate that chains to any CA with a P-256 key ([Edge](https://blogs.windows.com/msedgedev/2026/12/04/post-quantum-certificate-changes-coming-to-microsoft-edge/)).
- 15 March 2027: Chrome 164 and later block a chain with a P-256 key in any CA certificate, root or subordinate ([Chrome](https://groups.google.com/a/ccadb.org/g/public/c/E4M_IG6VT_o/m/F3coxh88BgAJ)).
- 15 March 2027: Apple blocks the CA certificates in its program that have a P-256 key ([Apple](https://github.com/apple/apple-root-program/pull/3)).

**What these dates leave alone.** A P-256 key in your own certificate does not trigger the Chrome or Apple block, but Chrome and Edge both ask site owners to move it off P-256. A private CA that you trust locally is not part of Chrome's change ([Google](https://blog.google/security/keeping-https-connections-safe-in-chrome/)); for that case see [self-signed.md](self-signed.md).

**What to do.**

1. Run the block in [CA key types in the chain](#ca-key-types-in-the-chain) for each public host name.
2. On a finding, ask your CA or hosting provider for a certificate with no P-256 key in any CA above it, or issue one from Let's Encrypt as above. Give its own key the type P-384. If it comes from Google Trust Services, first take a fixed issuer such as WE1 out of your ACME settings ([chains](https://developers.google.com/public-key-infrastructure/updates/december2026-default-chains)).
3. Know the way back before you change anything: keep the old certificate and key files; to go back, point the server at them and reload. That way back ends with the dates above. Certbot keeps them for you: each renewal writes new numbered files in `/etc/letsencrypt/archive/NAME/`, for example `fullchain4.pem` and `privkey4.pem`, and points `live` at the newest ([Certbot v5.12.1 numbered files](https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/storage.py#L1178-L1220), [Certbot v5.12.1 user guide](https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L1020-L1025)). To go back, point the server at the files there with the number before. Point it at `live` again as soon as the fault is mended. Otherwise it serves no later renewal, and its certificate expires one day (this guide's reading).
4. Get the new certificate. With Certbot, `sudo certbot renew --force-renewal --cert-name NAME` renews before the certificate is due (not run). Without Certbot, install the new files beside the old ones and point the server at them. Reload, and run the block again.
5. Do the same wherever else this certificate is used, also where no person looks: a mail server, a load balancer, or a job that copies the files to another machine.
6. Delete old files only after the new certificate has passed everywhere. With Certbot, leave its `archive` folder alone.

P-384 and RSA are a step, not post-quantum: [post-quantum.md section 8](post-quantum.md#8-signatures-and-certificates-replace-p-256-and-ed25519-first) says what comes next.

## Alternatives

- **ZeroSSL**: free certificates over ACME. ZeroSSL's ACME documentation says its ACME service needs External Account Binding (EAB) credentials, created in the ZeroSSL dashboard or through its API, and that they are not stored in your account, are reusable, and all remain functional when you generate more ([ZeroSSL ACME documentation](https://zerossl.com/documentation/acme/)). Its API returns them as `eab_kid` and `eab_hmac_key` ([ZeroSSL EAB credentials API](https://zerossl.com/documentation/acme/generate-eab-credentials/)). This guide treats both values as secrets: keep them out of shell history, repositories and tickets, and store them where only the account that registers can read them. ZeroSSL's ACME page says each click on "Generate" creates a new set of EAB credentials and that "all of them will remain functional"; the three cited pages describe no way to disable a set (this guide's reading), so treat a leaked set as still usable (this guide's reading). acme.sh 3.1.8 lists ZeroSSL as its default CA ([acme.sh 3.1.8 README](https://github.com/acmesh-official/acme.sh/blob/3.1.8/README.md#L149-L153)). When you register with `--eab-kid` and `--eab-hmac-key`, it saves the values as `CA_EAB_KEY_ID` and `CA_EAB_HMAC_KEY` in its CA configuration file, which it creates with mode `600` ([acme.sh 3.1.8](https://github.com/acmesh-official/acme.sh/blob/3.1.8/acme.sh#L4614-L4684)).
- **acme.sh**: a dependency-light shell ACME client supporting many DNS providers, useful where certbot is unavailable ([acme.sh 3.1.8 README](https://github.com/acmesh-official/acme.sh/blob/3.1.8/README.md#L405-L411)). Install from the repository release rather than piping a downloaded script straight into a shell. Use 3.1.8 or later: it makes P-384 keys by default, refuses a new P-256 key unless you add `--force`, and moves a P-256 certificate to P-384 at renewal ([acme.sh 3.1.8 key lengths](https://github.com/acmesh-official/acme.sh/blob/3.1.8/README.md#L501-L506)). It keeps P-256 where you issued with `--force` or signed from your own CSR, so change those yourself. This guide gives no acme.sh walk-through, because it has no verified acme.sh command for issuance, renewal or DNS credentials: follow the project's documentation for release 3.1.8, or use Certbot, Caddy or Traefik as this guide covers them.
- **Caddy and Traefik**: obtain and renew certificates themselves with no external client; see [caddy.md](caddy.md) and [traefik.md](traefik.md). This guide assesses it as the lowest-effort correct option for new deployments.
- **Cloudflare origin certificates**: at the time of writing, Cloudflare's Origin CA page (checked October 2026, cited in Sources) lists them as available on its Free plan, and plan features can change, so confirm there before relying on it; Cloudflare's page refers to long-lived origin CA certificates and says the validity period is chosen at creation. Cloudflare says they only encrypt traffic between Cloudflare and the origin server, not traffic from client browsers to the origin, and that visitors may see untrusted certificate errors if Cloudflare is paused or proxying is disabled; use them only for origins that receive traffic only through Cloudflare-proxied records; see [cloudflare.md](cloudflare.md).

## Verify

REASONED: certificate inventory, HTTPS access and served-certificate hostname, trust, issuer and date inspection follow the cited Certbot and Let's Encrypt guidance and the cited curl and OpenSSL documentation. A demonstration was not run because it needs a public host name with a publicly issued certificate; a local listener with a self-made certificate would test a private CA, not the public trust this block checks. To see the exposed state, point the block at a host serving a Let's Encrypt staging certificate: the staging page says its roots are not in browser or client trust stores ([Let's Encrypt staging environment](https://letsencrypt.org/docs/staging-environment/)). Run the whole block on the server host that holds `/etc/letsencrypt`: `certbot certificates` lists the certificates Certbot knows about on the host it runs on ([Certbot v5.12.1 user guide](https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L398-L403)), so a run on a workstation does not show the server's certificates. Fixed: `certbot certificates` lists the certificate with days remaining, `curl` and `s_client` exit 0, and `x509` prints a public CA as the issuer and a `notAfter` date in the future. Exposed: `curl` exits 60, which libcurl names CURLE_PEER_FAILED_VERIFICATION ([curl curl-8_23_0 error codes](https://github.com/curl/curl/blob/curl-8_23_0/docs/libcurl/libcurl-errors.md#L317-L321)), or `s_client` fails verification. OpenSSL names such verification errors X509_V_ERR_CERT_HAS_EXPIRED, X509_V_ERR_HOSTNAME_MISMATCH and X509_V_ERR_DEPTH_ZERO_SELF_SIGNED_CERT, among others ([OpenSSL 4.1 verify errors](https://docs.openssl.org/4.1/man3/X509_STORE_CTX_get_error/)). The block exits 1 with a FINDING when `curl` exits 60, which curl's OpenSSL backend returns for an untrusted chain, an expired certificate and a name mismatch alike ([curl curl-8_23_0 verification failure](https://github.com/curl/curl/blob/curl-8_23_0/lib/vtls/openssl.c#L4236-L4243), [name mismatch](https://github.com/curl/curl/blob/curl-8_23_0/lib/vtls/openssl.c#L2135-L2137)); `-S` keeps curl's error text, which says which ([curl curl-8_23_0 `--show-error`](https://github.com/curl/curl/blob/curl-8_23_0/docs/cmdline-opts/show-error.md#L19-L19)). In curl-8_23_0, curl checks OpenSSL's verification result after the handshake. When peer verification is enabled and the result remains unverified, curl returns exit 60 ([curl OpenSSL peer verification](https://github.com/curl/curl/blob/curl-8_23_0/lib/vtls/openssl.c#L4829-L4859)). The separate handshake branch checks the peer's expired-certificate alert only when OpenSSL defines that alert reason ([curl OpenSSL handshake error handling](https://github.com/curl/curl/blob/curl-8_23_0/lib/vtls/openssl.c#L4236-L4243)). Every other nonzero `curl` exit is inconclusive (3), including 51, which curl-8_23_0 lists as obsolete ([curl curl-8_23_0 obsolete errors](https://github.com/curl/curl/blob/curl-8_23_0/docs/libcurl/libcurl-errors.md#L280-L282)); without `-f`, `curl` exits 0 for an HTTP error status too ([curl curl-8_23_0 `--fail`](https://github.com/curl/curl/blob/curl-8_23_0/docs/cmdline-opts/fail.md#L21-L29)). `s_client` starts with status 1 ([OpenSSL 4.1.1 s_client.c](https://github.com/openssl/openssl/blob/openssl-4.1.1/apps/s_client.c#L1037-L1037)), and this guide takes its exit status to show only that it failed, not why (this guide's reading). On a failed `s_client` run, the block reads the `verify error:num=N:` diagnostic on standard error ([OpenSSL 4.1.1 s_cb.c](https://github.com/openssl/openssl/blob/openssl-4.1.1/apps/lib/s_cb.c#L68-L70)). It exits 1 for N of 9, 10, 18, 19, 20, 21 or 62 ([OpenSSL 4.1.1 verify error numbers](https://github.com/openssl/openssl/blob/openssl-4.1.1/include/openssl/x509_vfy.h.in#L224-L283)). Any other `s_client` failure is inconclusive (3). A finding outranks an inconclusive result. When `certbot certificates`, `curl`, `s_client` and `openssl x509` all exit 0 it prints PASS and exits 0, which means this host's trust store accepted the chain, the dates and the name; it does not show that the issuer is a public CA, so read the issuer line yourself (this guide's reading). If the name resolves to a CDN or proxy, such as a Cloudflare-proxied record, the block checks that edge's certificate, not the one Certbot holds (this guide's reasoning). On a name with several addresses, `curl` and `s_client` each test one, normally the first the name resolves to, so another address can still serve a bad certificate (this guide's reasoning). Like the CAA block, it first clears inherited DEBUG, RETURN and ERR traps and turns tracing, allexport and errexit off. It assumes a clean shell, with no function or alias named `curl`, `openssl`, `sudo`, `certbot`, `set`, `shift`, `shopt`, `printf`, `echo`, `exit`, `trap` or `[`, no builtin disabled with `enable -n` and no alias on a reserved word such as `case` or `if`. It also assumes the host's default trust store, with `SSL_CERT_FILE`, `SSL_CERT_DIR` and `CURL_CA_BUNDLE` unset: a trust store those variables name can make `curl` and `s_client` accept a certificate that public clients reject (this guide's reasoning). Authoring records are in the Verification record below. The block takes your public host name on a guarded `set --` line that refuses example.com, example.net, example.org and their subdomains, exits 2 when a guard refuses, and otherwise exits once with one status for all of its checks. When `sudo` or `certbot` is not installed, it skips only `certbot certificates`, still runs `curl` and `s_client`, and exits 2 unless a finding (1) or an inconclusive result (3) outranks that. Per the guide's cited sudo sudoers manual, secure_path entry, where sudoers sets `secure_path`, sudo looks `certbot` up in that path instead of your PATH, so the `command -v certbot` check can skip the list although sudo would find `certbot`, or pass and then end with status 3 when sudo cannot run it. If the tool is installed outside your PATH, for example in `/usr/sbin`, run `PATH=$PATH:/usr/sbin:/sbin` and paste the block again. A certificate alone does not protect anything: continue with the server guide for your stack and with [authentication.md](authentication.md). These TLS checks inspect the served certificate only: a newest release is not by itself safe, so check advisories for the exact OpenSSL version you run, and see [post-quantum.md](post-quantum.md) for hybrid key exchange, which this guide recommends rather than requires.

```bash
(                                       # the whole block in one subshell, so one exit status covers every part of it
  trap - DEBUG RETURN ERR               # assumes a clean shell (CONTRIBUTING rule 7)
  set +x +a +e                          # no tracing, no allexport, errexit off, so a check that ends nonzero is recorded in the status below instead of ending the block
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_HOSTNAME'   # your deployment's public hostname, not example.com (which serves a live page and would pass spuriously), with no scheme, user name, port, path, query, fragment, percent sign or trailing dot: replace inside the quotes, keeping them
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
  set -- "$1" 0                         # the 2nd value is the block's status so far: 1 (finding) outranks 3 (inconclusive), which outranks 2 (sudo or certbot is not installed), which outranks 0
  if command -v sudo >/dev/null && command -v certbot >/dev/null; then
    sudo certbot certificates ||        # what is issued and when it expires
      { echo "certbot certificates exit $?: the certificate list could not be read; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3; }
  else
    echo "sudo or certbot is not installed here; not listing certificates"; [ "$2" = 0 ] && set -- "$1" 2
  fi
  curl -q -g -sSI "https://$1/"         # -S prints curl's error text despite -s; with normal certificate verification
  set -- "$1" "$2" "$?"                 # the host, the status so far, then curl's exit status
  case "$3" in
    0) ;;                               # verified TLS and an HTTP reply of any status, since this probe has no -f
    60) echo "FINDING: curl exit 60: the served certificate failed verification (untrusted chain, expiry or name mismatch; the error text above says which)"; set -- "$1" 1 ;;
    *) echo "curl exit $3: the HTTPS request failed before a certificate verdict this block classifies; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
  esac
  set -- "$1" "$2" "$(if openssl s_client -connect "$1:443" -servername "$1" \
    -verify_hostname "$1" -verify_return_error </dev/null 2>&1; then printf '\n0'; else printf '\n%s' "$?"; fi)"   # s_client's own status, captured with its error text before x509 reads its output
  set -- "$1" "$2" "${3%$'\n'*}" "${3##*$'\n'}"   # the host, the status so far, s_client's output, then its exit status
  if [ "$4" = 0 ]; then
    printf '%s\n' "$3" \
      | openssl x509 -noout -issuer -dates ||
      { echo "openssl x509 exit $?: it could not read the served certificate; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3; }
  else
    printf '%s\n' "$3"                  # s_client's output and error text, since its exit status alone does not say why it failed
    case "$3" in
      *'verify error:num=9:'*|*'verify error:num=10:'*|*'verify error:num=18:'*|*'verify error:num=19:'*|*'verify error:num=20:'*|*'verify error:num=21:'*|*'verify error:num=62:'*)
        echo "FINDING: s_client exit $4 with a verify error above (not yet valid, expired, self-signed, untrusted issuer or hostname mismatch)"; set -- "$1" 1 ;;
      *) echo "s_client exit $4 without a verify error this block classifies (a refused connection, a protocol error or another verify error); inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
    esac
  fi
  [ "$2" = 0 ] && echo "PASS: curl and s_client verified the chain, dates and name of the certificate served for $1 against this host's trust store"
  echo "block exit $2; the certificate list and the issuer and dates are not classified, so judge them yourself"
  exit "$2"
)
```

REASONED: following block; the CAA check for the CAA records section above, per RFC 8659 sections 3, 4.1, 4.1.1, 4.2 and 4.3, the Let's Encrypt CAA page and the BIND v9.20.31 `dig` manual and source cited in Sources. No deployment was run, so no live result for a reader's deployment is recorded. Authoring records are in the Verification record below. Run it on any host whose resolver offers recursion and answers as public DNS does. It runs `dig -r +noall +comments +answer NAME. CAA` for your host name and then for each parent name up to the top-level domain, stopping at the first reply that holds CAA lines, which is the set a CA checks. With `-r`, `dig` reads no options from `~/.digrc`, so a setting there cannot change the output the block reads. The recursive resolver follows an alias (CNAME), so the block exits 3 for any reply whose flags lack `ra` (recursion available), before it classifies that reply or climbs past it. It also exits 3, before it climbs, for an answer line that is not a comment (a line whose first word is `;` or `;;`) or an `IN CAA`, `IN CNAME` or `IN DNAME` line, such as the generic form `TYPE257 \# ...`: BIND `dig` 9.20.24 printed CAA in that form when given `+unknownformat`, which the block does not pass; a `dig` without CAA support or a non-BIND `dig` may print it. The block never reads `+short` output, which is empty alike for no records, NXDOMAIN and SERVFAIL. Exposed: no name up to the top-level domain has a CAA set, or the set has no `issue` property and has either `issuewild` (a CA ignores `issuewild` for a name that is not a wildcard) or only `iodef`, so any public CA may issue for your host name; it prints FINDING and exits 1. Fixed: an `issue` property, its tag in any letter case, whose value names `letsencrypt.org`, alone or before well-formed `;` parameters, with any spaces around it; it prints PASS and exits 0. A parameter such as `accounturi=` or `validationmethods=` limits only the `issue` property it is on, and the issuer alone defines what a parameter means (RFC 8659 section 4.2 and the Let's Encrypt CAA page); authorizations add up, so another `issue` property naming `letsencrypt.org` with no parameters authorizes Let's Encrypt without the limit. The block does not check parameters against your account or challenge. The block compares the CA name itself exactly, so a value such as `LetsEncrypt.org` counts as another CA. BIND's CAA text form, cited in Sources, prints a tab, another control byte or a non-ASCII byte in a value as a `\` and three digits, such as `\009`, and prints a `"` or `\` after a `\`; the block does not read a value holding a `\`, so it exits 3. RFC 8659 section 4.2 treats an `issue` value that breaks its grammar as one with an empty issuer, which authorizes no CA. The block therefore counts the parameters after `letsencrypt.org;` as well formed only when each is a tag of letters and digits, with hyphens only between them, then `=` and a value of printable ASCII characters other than space and `;`, with optional spaces around each `=` and `;`, no empty parameter and no `;` after the last. Otherwise it counts the property as an empty issuer, as it does `issue ";"`. Under the same section authorizations add up, so an empty or malformed `issue` beside a well-formed one naming `letsencrypt.org` still gives PASS. A set that has `issue` properties but no well-formed one naming `letsencrypt.org` (they name other CAs, are empty or break the grammar) also exits 0, printed as NOT LET'S ENCRYPT and not classified: it is not the exposure, but it does not authorize Let's Encrypt, so issuance and renewal from Let's Encrypt fail; on another CA, check that the set names that CA. The wildcard line reports `issuewild`, which controls wildcard issuance when present, and is not classified; it does not check `issuewild` parameters, not even against the section 4.2 grammar, so when an `issuewild` value names `letsencrypt.org`, the line adds that its parameters are not checked. The block exits 3 when `dig` exits nonzero, when a reply has no single header, when the reply status is not NOERROR (the `dig` manual gives exit 0 for NXDOMAIN, and `dig` 9.20.24 exited 0 on SERVFAIL when observed on 2026-11-11), when a reply has no flags line or no `ra` flag, when an answer line is not a comment or an `IN CAA`, `IN CNAME` or `IN DNAME` line, when a CAA line's flags or value is in a form it does not read (including a value holding a `\`), when a critical property has a tag it does not classify, and when the set has no `issue` or `issuewild` property but has a tag other than `iodef` that it does not classify; it exits 2 when a guard refuses or `dig` is missing. It reads your own resolver, so a split-horizon or filtering resolver or a cached answer can make it differ from what a CA sees. It takes your host name on a guarded `set --` line that refuses example.com, example.net, example.org and their subdomains, needs no sudo, and assumes a clean shell.

```bash
(                                       # the whole block in one subshell, so one exit status covers it
  trap - DEBUG RETURN ERR               # assumes a clean shell (CONTRIBUTING rule 7)
  set +x +a +e                          # no tracing, no allexport, errexit off, so each lookup's result is classified below instead of ending the block
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_HOSTNAME'   # the public host name you request certificates for (for a wildcard *.name, the name after "*."), not example.com, with no scheme, user name, port, path, query, fragment, percent sign or trailing dot: replace inside the quotes, keeping them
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
  case "$1" in
    *[!ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.-]*|.*|*..*|-*|*.-*) echo "use letters, digits, dots and hyphens only, with no empty label and no label that starts with a hyphen (dig would read it as an option); not probing"; exit 2 ;;
    *.*) ;;
    *) echo "a single-label name is not a public host name: substitute the full name; not probing"; exit 2 ;;
  esac
  shopt -s nocasematch || { echo "this block needs bash; run it in bash; not probing"; exit 2; }   # host names ignore letter case, so this case matches them in any case through a bash option, not an outside command that could fail
  case "$1" in
    example.com|example.net|example.org|*.example.com|*.example.net|*.example.org) echo "example.com, example.net, example.org and their subdomains are not your deployment: substitute your own host name on the set -- line above; not probing"; exit 2 ;;
  esac
  shopt -u nocasematch   # letter case counts again in every match below, except the CAA tag match, which turns this option on for its one case statement
  command -v dig >/dev/null 2>&1 || { echo "dig is not on PATH: install BIND's dig, or run this where it is installed; not probing"; exit 2; }
  { unset -n IFS o t c y f g v p q seen && unset -v IFS o t c y f g v p q seen; } 2>/dev/null || { echo "IFS or a name this block uses (o t c y f g v p q seen) is readonly in this shell: run the block in a fresh bash; not probing"; exit 2; }   # with IFS unset, read splits on any run of spaces and tabs, as dig's columns need
  set -- "$1" "$1" 0                    # the 2nd value is the name looked up now, starting at your host; the 3rd is the block's status
  while :; do
    set -- "$1" "$2" "$3" "$(if dig -r +noall +comments +answer "$2." CAA; then printf '\n0'; else printf '\n%s' "$?"; fi)"   # -r: dig reads no options from ~/.digrc, which its manual calls useful for scripts that need predictable behavior; dig's search list is off by default, and no option here turns it on
    set -- "$1" "$2" "$3" "${4%$'\n'*}" "${4##*$'\n'}"   # the host, the name, the status, dig's output, then dig's exit status
    printf '%s\n' "-- dig -r +noall +comments +answer $2. CAA, exit $5:" "$4"
    [ "$5" = 0 ] || { echo "dig exit $5 for $2. is not 0, the status dig's manual gives for a DNS response received, so this block reads no reply; inconclusive"; set -- "$1" "$2" 3; break; }
    seen=" "
    while read -r o t c y f g v; do     # dig's header and flags lines, then answer lines: name, TTL, class, type, CAA flags, tag, value
      case "$o $t $c $f" in
        ';; ->>HEADER<<- opcode: status:') seen="${seen}header:$g "; continue ;;   # g is the status and its comma, as dig prints the header
      esac
      case "$o $t" in
        ';; flags:'*)                   # the reply's flag words end at the first ";", and dig prints ra among them when the reply says recursion is available
          v=" $c $y $f $g $v"
          case "${v%%;*} " in *' ra '*) seen="${seen}ra " ;; *) seen="${seen}nora " ;; esac
          continue ;;
      esac
      case "$o" in ''|';'|';;') continue ;; esac   # blank lines and dig's other comment lines, whose first word is ; or ;; alone, are printed above, not classified; every other line, including one whose owner name starts with ;, is classified below
      case "$c $y" in
        'IN CAA') seen="${seen}caa " ;;
        'IN CNAME'|'IN DNAME') continue ;;   # alias lines are printed above, not classified
        *) seen="${seen}unread "; continue ;;   # any other answer line, such as a CAA record in the generic form (TYPE257), is a form this block does not read
      esac
      case "$f" in 0|128) ;; *) seen="${seen}badflags " ;; esac
      case "$v" in
        *\\*) seen="${seen}badvalue "; v="" ;;   # dig prints a control byte in a value as \ and three digits (a tab as \009), and a " or \ after a \; this block does not read a value holding a \
        '"'*'"') v="${v#?}"; v="${v%?}"; p="${v#"${v%%;*}"}"; p="${p#;}"; v="${v%%;*}"; read -r v <<< "$v" ;;   # v is the CA identifier: the quoted value up to any ";" parameters, without the spaces RFC 8659 section 4.2 allows around it, which read drops because IFS is unset (it would drop raw tabs too, which dig does not print); p is the text after the first ";"
        *) seen="${seen}badvalue "; v="" ;;
      esac
      shopt -s nocasematch              # RFC 8659 section 4.1: tags match in any letter case, so this case writes each tag it knows in lower case
      case "$g" in issue) g=issue ;; issuewild) g=issuewild ;; iodef) g=iodef ;; esac
      shopt -u nocasematch              # the CA identifier below is compared exactly, letter case included
      case "$g" in
        issue)
          if [ "$v" = letsencrypt.org ]; then   # RFC 8659 section 4.2: after the ";" come nothing or parameters, each tag *WSP "=" *WSP value, separated by *WSP ";" *WSP; an issue value that breaks this grammar counts as an empty issuer, which authorizes no CA, so v is emptied
            read -r p <<< "$p"          # the parameters, without the spaces around them
            while [ -n "$p" ]; do
              q="${p%%;*}"; p="${p#"$q"}"   # q is the next parameter; p keeps the rest, from its ";"
              read -r o t c <<< "${q/=/ = }"   # o, t and c are free once the line is classified: here they take the tag, the first "=" and the value
              case "$o" in ""|-*|*-|*[!ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-]*) v=""; break ;; esac   # a tag: letters and digits, with hyphens only between them
              [ "$t" = '=' ] || { v=""; break; }
              case "$c" in *[[:space:][:cntrl:]]*|*[![:ascii:]]*) v=""; break ;; esac   # a value: printable ASCII other than space and ";" (q holds no ";", and a \ was refused above), so it refuses a space, a control character or a non-ASCII character
              [ -z "$p" ] || { read -r p <<< "${p#;}"; [ -n "$p" ] || { v=""; break; }; }   # a ";" must be followed by another parameter
            done
          fi
          if [ "$v" = letsencrypt.org ]; then seen="${seen}issue-le "; else seen="${seen}issue-other "; fi ;;
        issuewild) if [ "$v" = letsencrypt.org ]; then seen="${seen}wild-le "; else seen="${seen}wild-other "; fi ;;
        iodef) ;;
        *) if [ "$f" = 128 ]; then seen="${seen}critical-other "; else seen="${seen}other "; fi ;;
      esac
    done <<< "$4"
    case "$seen" in
      *' header:'*' header:'*) echo "dig printed more than one reply header for $2.; this block reads a single reply only; inconclusive"; set -- "$1" "$2" 3; break ;;
      *' header:NOERROR, '*) ;;
      *' header:'*) echo "the reply status for $2. is not NOERROR, and this block does not classify any other status (dig's manual gives exit 0 for NXDOMAIN, and dig 9.20.24 exited 0 on SERVFAIL when observed on 2026-11-11); inconclusive"; set -- "$1" "$2" 3; break ;;
      *) echo "dig printed no reply header for $2., so this block cannot read the reply; inconclusive"; set -- "$1" "$2" 3; break ;;
    esac
    case "$seen" in
      *' nora '*) echo "the reply for $2. lacks the ra flag, so recursion was not available and an alias (CNAME) in it may come without its target's records; this block reads only a recursive resolver's reply; inconclusive"; set -- "$1" "$2" 3; break ;;
      *' ra '*) ;;
      *) echo "dig printed no flags line for $2., so whether recursion was available is unknown; inconclusive"; set -- "$1" "$2" 3; break ;;
    esac
    case "$seen" in
      *' unread '*) echo "an answer line in the reply for $2. is in a form this block does not read (it reads IN CAA lines and passes over comments and IN CNAME and IN DNAME alias lines); inconclusive"; set -- "$1" "$2" 3; break ;;
    esac
    case "$seen" in
      *' caa '*) ;;
      *) case "$2" in
           *.*) set -- "$1" "${2#*.}" "$3"; continue ;;   # no CAA set at this name: climb one label toward the root
           *) echo "FINDING: no CAA record set at $1. or at any parent name up to $2., so any public CA may issue for $1"; set -- "$1" "$2" 1; break ;;
         esac ;;
    esac
    echo "the relevant CAA set is the one in the reply for $2. (this block does not check the owner names of its CAA lines)"
    case "$seen" in
      *' badflags '*|*' badvalue '*) echo "a CAA line's flags or value is in a form this block does not read; inconclusive"; set -- "$1" "$2" 3 ;;
      *' critical-other '*) echo "a CAA property marked critical (flags 128) has a tag other than issue, issuewild or iodef; a CA that does not recognize it must not issue, and this block does not classify it; inconclusive"; set -- "$1" "$2" 3 ;;
      *' issue-le '*) echo "PASS: a well-formed issue property names letsencrypt.org, so the set restricts which CAs may issue and authorizes Let's Encrypt for $1; a parameter such as accounturi= (ACME account) or validationmethods= (validation methods) limits only the property it is on, and authorizations add up, so another issue property naming letsencrypt.org with no parameters authorizes Let's Encrypt without the limit; this block does not check parameters against your account or challenge"; set -- "$1" "$2" 0 ;;
      *' issue-other '*) echo "NOT LET'S ENCRYPT: the set restricts issuance, but no well-formed issue property names letsencrypt.org (RFC 8659 section 4.2 treats an issue value that breaks its grammar as an empty issuer, which authorizes no CA), so it does not authorize Let's Encrypt to issue or renew for $1; if you use another CA, check that the set names that CA; not classified"; set -- "$1" "$2" 0 ;;
      *' wild-'*) echo "FINDING: the set has issuewild but no issue property, and a CA ignores issuewild for a name that is not a wildcard, so CAA does not restrict issuance for $1"; set -- "$1" "$2" 1 ;;
      *' other '*) echo "the set has no issue or issuewild property, and it has a tag other than iodef that this block does not classify; inconclusive"; set -- "$1" "$2" 3 ;;
      *) echo "FINDING: the set has no issue or issuewild property (iodef only), so CAA does not restrict issuance for $1"; set -- "$1" "$2" 1 ;;
    esac
    case "$seen" in
      *' wild-le '*) echo "wildcard *.$1: an issuewild property names letsencrypt.org (its parameters are not checked)" ;;
      *' wild-other '*) echo "wildcard *.$1: the set has issuewild properties and none names letsencrypt.org, so it does not authorize Let's Encrypt for a wildcard" ;;
      *) echo "wildcard *.$1: no issuewild property, so the issue result above governs wildcard issuance too" ;;
    esac
    break
  done
  echo "block exit $3; the dig output and the wildcard line are not classified, so judge them yourself"
  exit "$3"
)
```

REASONED: following block; the credentials-file check for the DNS-01 step above, from the GNU coreutils `stat` manual (rolling documentation, checked November 2026) and the cited Certbot v5.12.1 source. Run it on the host that runs Certbot: under `sudo` it reads `stat -L -c '%a %U %n'` for `/root/.secrets` and `/root/.secrets/cloudflare.ini`, the octal permission bits, owner and name ([GNU coreutils stat](https://www.gnu.org/software/coreutils/manual/html_node/stat-invocation.html)), and `-L` reads what a link points to. It compares the bits as octal numbers, so `600` and `0600` read alike (this guide's reasoning). Exposed: the directory has a group or other bit, the file has a group or other bit, or either is not owned by root; it prints FINDING and exits 1. Certbot v5.12.1 warns only when other users have a permission bit on the credentials file ([Certbot v5.12.1 dns_common.py](https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/plugins/dns_common.py#L344-L350), [filesystem.py](https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/compat/filesystem.py#L494-L503)), so a FINDING for a group bit or for the directory is this guide's stricter rule, not Certbot's. Fixed: both are owned by root with no group or other bit, such as `700` and `600`; it prints PASS and exits 0. It exits 3 when `stat` fails, as it does for a file kept at another path, which this block does not search for, or prints a form it does not read, and 2 when a name it uses is readonly; for another path, change both paths in the block. It assumes a clean shell, with no function or alias named `sudo`, `stat` or `[`. It does not check the private key: Certbot keeps a key's changed group mode on renewal, and its user guide gives `chmod 0640` for a server that drops root, so a key check would have to accept `640` as well as `600`. Authoring records are in the Verification record below.

```bash
(                                       # the whole block in one subshell, so one exit status covers it
  set +e                                # errexit off, so a nonzero stat is classified below instead of ending the block
  { unset -n IFS dm du dn fm fu fn && unset -v IFS dm du dn fm fu fn; } 2>/dev/null || { echo "IFS or a name this block uses (dm du dn fm fu fn) is readonly in this shell: run the block in a fresh bash; not probing"; exit 2; }   # with IFS unset, read splits stat's line on spaces
  set -- 0 "$(if sudo stat -L -c '%a %U %n' /root/.secrets /root/.secrets/cloudflare.ini; then printf '\n0'; else printf '\n%s' "$?"; fi)"   # -L reads the mode of what a link points to, as Certbot's own check does
  set -- "$1" "${2%$'\n'*}" "${2##*$'\n'}"   # the status so far, stat's output, then stat's exit status
  printf '%s\n' "-- stat -L -c '%a %U %n', exit $3:" "$2"
  [ "$3" = 0 ] || { echo "stat exit $3: the mode of /root/.secrets or of its cloudflare.ini could not be read (missing, kept at another path, or sudo refused); inconclusive"; exit 3; }
  { read -r dm du dn && read -r fm fu fn; } <<< "$2"   # mode, owner and name of the directory, then of the file
  case "$dm $fm" in ' '*|*' ') echo "a mode is not in the octal form this block reads; inconclusive"; exit 3 ;; esac; case "${dm// }${fm// }" in *[!01234567]*) echo "a mode is not in the octal form this block reads; inconclusive"; exit 3 ;; esac
  [ "$dn" = /root/.secrets ] && [ "$fn" = /root/.secrets/cloudflare.ini ] && [ "${#dm}" -le 4 ] && [ "${#fm}" -le 4 ] || { echo "stat printed lines this block does not read; inconclusive"; exit 3; }
  [ "$du" = root ] || { echo "FINDING: /root/.secrets is owned by $du, not root"; set -- 1; }
  [ $((8#$dm & 8#077)) = 0 ] || { echo "FINDING: /root/.secrets has mode $dm, so its group or other users can list or enter it; this guide asks for 700 (Certbot does not check the directory)"; set -- 1; }
  [ "$fu" = root ] || { echo "FINDING: /root/.secrets/cloudflare.ini is owned by $fu, not root"; set -- 1; }
  [ $((8#$fm & 8#007)) = 0 ] || { echo "FINDING: /root/.secrets/cloudflare.ini has mode $fm, so other users can read or change it; Certbot warns about this too"; set -- 1; }
  [ $((8#$fm & 8#070)) = 0 ] || { echo "FINDING: /root/.secrets/cloudflare.ini has mode $fm, so its group can read or change it; this guide asks for 600, which is stricter than Certbot's warning on other users only"; set -- 1; }
  [ "$1" = 0 ] && echo "PASS: /root/.secrets is mode $dm and cloudflare.ini mode $fm, both owned by root, with no group or other bits"
  echo "block exit $1"
  exit "$1"
)
```

### Verification record

REASONED: what was run on the three blocks above, and on what. The first block's classification of `curl` exit 60 and of OpenSSL verify errors was not run against a real untrusted, expired or mismatched certificate: that needs a public host name with an issued certificate, and no listener may be started on the authoring host. No deployment hostname or issued certificate was supplied for live checks, and no live result is recorded. The third block passed `bash -n` and ShellCheck 0.11.0 on 2026-11-26, as did the first block before its trap and option guard were added. On 2026-11-29 the first block, in its form before the non-ASCII refusal, passed `bash -n` and ShellCheck 0.11.0 and ran in bash with stub `sudo`, `curl` and `openssl` and no network. All checks passing exited 0, and curl exit 60 or s_client verify error 10 exited 1. Curl exit 7, an s_client failure without a classified verify error, a failed `certbot certificates` or a failed `x509` exited 3, curl exit 60 with a failed `certbot certificates` exited 1, and a reserved name or an unsubstituted value exited 2. Under an inherited `set -T` DEBUG trap the trap ran once, before the `trap -` line, where the earlier form ran it before every command in the block, and under an inherited `set -x` two lines were traced, against 25. Under an inherited `set -E` ERR trap with curl exit 60, the trap no longer ran inside the block, against once in the earlier form. The current forms of the first block and of the CAA block also refuse a host name that holds a non-ASCII character with status 2 before any request or lookup. The gate suite's bash -n and ShellCheck 0.11.0 passes cover the CAA block's current form and the first block's form before its `command -v` checks for sudo and `certbot`. No run of either block's current form is recorded here. On 2026-11-26 the third ran in bash 5.3.9 with a stub `sudo` printing 12 `stat` outputs: `700` and `600`, `0700` and `0600`, and `1700` and `600`, owned by root, gave PASS; a file at `640` or `604`, a directory at `755` and a file owned by another user gave FINDING; a failed `stat` and four unread forms gave 3. It was not run against a real credentials directory.

REASONED: The next sentences record the second block, the CAA check, which was the final block of this section when they were written. The final block, before its PASS message was reworded to name an `issue` property with no parameters, passed `bash -n` and ShellCheck 0.11.0. On 2026-11-12, that same form ran with real `dig` 9.20.24 through the host's systemd-resolved resolver against public domains: two Let's Encrypt sets, a CNAME whose target has CAA lines and one that falls back to its parent, another CA only, no CAA set at two names, NXDOMAIN and SERVFAIL. The no-reply case did not use that resolver: it ran the real `dig` through a wrapper that added `+time=1 +tries=1` and sent the query to a closed port on 127.0.0.1. Each exited with its expected status, as did the reserved-name refusal. A fake `dig` supplied the iodef-only and issuewild-only cases, an `issuewild "letsencrypt.org; %%%"`-only set, which exited 1 with a FINDING and a wildcard line that names letsencrypt.org and says its parameters are not checked, two iodef-only sets at a child name under a parent whose set authorizes Let's Encrypt, one whose owner name starts with a raw `;` and one whose owner name starts with an escaped `\;`, each of which exited 1 with a FINDING, three replies without the `ra` flag (one holding only a CNAME) and one with `ra` and `ad`, `issue`, `issuewild` and `iodef` tags in upper and mixed case, spaces and parameters around the CA name, a CA name in mixed case, an `issue ";"` beside `issuewild`, `iodef` with an unknown tag and a critical unknown tag beside a Let's Encrypt `issue`, and, for exit 3, an `issue` value holding `\009` and one holding `\"`, a `TYPE257` generic line, in `IN` and in `CLASS1` form, at a child name under a parent whose set authorizes Let's Encrypt, and an RRSIG line beside a Let's Encrypt `issue`; for exit 0 with NOT LET'S ENCRYPT, `issue "letsencrypt.org; %%%"` in two reply forms, parameters that end in `;`, whose tag starts with a hyphen or whose value holds a space or a non-ASCII character, and a word after the CA name; for exit 0 with PASS, that malformed value beside a well-formed Let's Encrypt `issue`, well-formed parameters, among them an `accounturi=` parameter, punctuation-only parameters, nothing after the `;`, a DNAME and CNAME before the target's set, and a CNAME to a set with an upper-case tag; and, for exit 3, replies with no flags line, an empty flags line, two reply headers, an upper-case `RA` and a lower-case status. Each exited with its expected status and result.

### CA key types in the chain

DEMONSTRATED: following block; the check for the P-256 CA keys section above, for a public certificate only. It prints the key type of each certificate that your server sends, and the key type of the CA that signed it. That covers a root the server does not send, because public CAs must sign with SHA-256 on a P-256 key and with SHA-384 on a P-384 key ([Baseline Requirements 2.3.2, section 7.1.3.2.2](https://cabforum.org/working-groups/server/baseline-requirements/requirements/)). `-showcerts` lists what the server sent, in its order, and is not a verified chain ([OpenSSL 4.1.1 s_client manual](https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-s_client.pod.in#L459-L463)), so a browser may build another path (this guide's reasoning). Exposed: a CA certificate has a P-256 key, or a P-256 key signed one of the certificates; it prints FINDING and exits 1. Fixed: every CA key is P-384, P-521 or RSA; it prints PASS and exits 0. A P-256 key in your own certificate gives a NOTE, not a finding. It exits 3 when no certificate arrived, when this computer did not verify the chain and the name, or when a key or signature has a form it does not read; it exits 2 when a guard refuses. Behind a CDN it shows the CDN's certificate, and on a name with several addresses it reads one of them (this guide's reasoning). On 1 January 2027 it ran for real with OpenSSL 3.5.5: a public site under a CA with a P-256 key gave 1, four sites without such a CA gave 0, and an expired, a self-signed and a wrong-name site gave 3. Other cases ran on the same day only with a stub `openssl` that printed made-up text: a P-256 intermediate, a P-256 signature on the last certificate and a P-256 root gave 1, P-384 and RSA chains gave 0, with a NOTE for a P-256 site key, and no certificate, an unread key or a failed verification gave 3.

```bash
(                                       # the whole block in one subshell, so one exit status covers it
  trap - DEBUG RETURN ERR               # assumes a clean shell (CONTRIBUTING rule 7)
  set +x +a +e                          # no tracing, no allexport, errexit off, so each result is classified below instead of ending the block
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_HOSTNAME'   # your public host name, not example.com, with no scheme, user name, port, path, query, fragment, percent sign or trailing dot: replace inside the quotes, keeping them
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "the set -- line needs exactly 1 value; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the host name holds a non-ASCII character: give its ASCII (punycode, xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    ""|*REPLACE_WITH_*) echo "substitute your public host name inside the quotes on the set -- line above; not probing"; exit 2 ;;
    *[!ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.-]*|.*|*.|*..*|-*|*.-*) echo "use letters, digits, dots and hyphens only (the xn-- form for other letters), with no empty label and no label that starts with a hyphen; not probing"; exit 2 ;;
  esac
  shopt -s nocasematch || { echo "this block needs bash; run it in bash; not probing"; exit 2; }   # host names ignore letter case
  case "$1" in
    example.com|example.net|example.org|*.example.com|*.example.net|*.example.org) echo "example.com, example.net, example.org and their subdomains are not your deployment: substitute your own host name on the set -- line above; not probing"; exit 2 ;;
  esac
  shopt -u nocasematch                  # every match below compares letter case exactly again
  command -v openssl >/dev/null 2>&1 || { echo "openssl is not on PATH; not probing"; exit 2; }
  { unset -n n c t k s r rest && unset -v n c t k s r rest; } 2>/dev/null || { echo "a name this block uses (n c t k s r rest) is readonly in this shell: run the block in a fresh bash; not probing"; exit 2; }
  set -- "$1" 0                         # the 2nd value is the block's status so far: 1 (finding) outranks 3 (inconclusive), which outranks 0
  n=0
  rest="$(if openssl s_client -connect "$1:443" -servername "$1" -showcerts \
    -verify_hostname "$1" -verify_return_error </dev/null 2>/dev/null; then printf '\n0'; else printf '\n%s' "$?"; fi)"   # every certificate the server sends, in its order, then s_client's own status
  r="${rest##*$'\n'}"
  rest="${rest%$'\n'*}"
  while :; do
    case "$rest" in *'-----BEGIN CERTIFICATE-----'*'-----END CERTIFICATE-----'*) ;; *) break ;; esac
    c="-----BEGIN CERTIFICATE-----${rest#*'-----BEGIN CERTIFICATE-----'}"
    rest="${c#*'-----END CERTIFICATE-----'}"
    c="${c%%'-----END CERTIFICATE-----'*}-----END CERTIFICATE-----"
    n=$((n + 1))
    t="$(printf '%s\n' "$c" | openssl x509 -noout -subject -issuer -text 2>/dev/null)"
    case "$t" in                        # the certificate's own key
      *'ASN1 OID: prime256v1'*) k=P-256 ;;
      *'ASN1 OID: secp384r1'*) k=P-384 ;;
      *'ASN1 OID: secp521r1'*) k=P-521 ;;
      *'Public Key Algorithm: rsaEncryption'*) k=RSA ;;
      *) k=unread ;;
    esac
    case "$t" in                        # the issuer's key, from the signature: public CAs sign with SHA-256 on P-256, SHA-384 on P-384 and SHA-512 on P-521
      *'Signature Algorithm: ecdsa-with-SHA256'*) s=P-256 ;;
      *'Signature Algorithm: ecdsa-with-SHA384'*) s=P-384 ;;
      *'Signature Algorithm: ecdsa-with-SHA512'*) s=P-521 ;;
      *'Signature Algorithm: '*WithRSAEncryption*|*'Signature Algorithm: rsassaPss'*) s=RSA ;;
      *) s=unread ;;
    esac
    printf '%s\n' "-- certificate $n: its key is $k, its issuer's key is $s" "${t%%$'\n'*}"
    case "$k $s" in *unread*) echo "certificate $n has a key or signature in a form this block does not read; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;; esac
    [ "$s" = P-256 ] && { echo "FINDING: certificate $n is signed by a CA with a P-256 key"; set -- "$1" 1; }
    case "$k $t" in
      'P-256 '*CA:TRUE*) echo "FINDING: certificate $n is a CA certificate with a P-256 key"; set -- "$1" 1 ;;
      'P-256 '*) echo "NOTE: certificate $n is not a CA certificate; its P-256 key does not trigger the 2027 blocks, but move it to P-384" ;;
    esac
  done
  [ "$r" = 0 ] || { echo "s_client exit $r: the connection failed, or this computer did not verify the chain and the name, so certificates may be missing above; inconclusive unless there is a FINDING"; [ "$2" = 1 ] || set -- "$1" 3; }
  [ "$n" -gt 0 ] || { echo "no certificate arrived from $1:443, so nothing was checked; inconclusive"; set -- "$1" 3; }
  [ "$2" = 0 ] && echo "PASS: $n certificates read, and no CA key among them or above them is P-256"
  echo "block exit $2"
  exit "$2"
)
```

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- Let's Encrypt documentation (rolling documentation, checked September 2026): https://letsencrypt.org/docs/
- Certbot instructions (rolling documentation, checked September 2026): https://certbot.eff.org/
- Certbot reconfigure (2.3.0 and later; v5.12.1 user guide): https://raw.githubusercontent.com/certbot/certbot/v5.12.1/certbot/docs/using.rst
- Certbot manual DNS-01 and renewal hooks (rolling documentation, checked September 2026): https://eff-certbot.readthedocs.io/en/stable/using.html#manual
- Certbot DNS plugins (rolling documentation, checked September 2026): https://eff-certbot.readthedocs.io/en/stable/using.html#dns-plugins
- ZeroSSL ACME documentation, EAB credentials required, not stored in the account and reusable (rolling documentation, checked November 2026): https://zerossl.com/documentation/acme/
- ZeroSSL EAB credentials API, `eab_kid` and `eab_hmac_key` fields (rolling documentation, checked November 2026): https://zerossl.com/documentation/acme/generate-eab-credentials/
- acme.sh 3.1.8 README, ZeroSSL as the default CA (checked January 2027): https://github.com/acmesh-official/acme.sh/blob/3.1.8/README.md#L149-L153
- acme.sh 3.1.8 README, DNS provider API support (checked January 2027): https://github.com/acmesh-official/acme.sh/blob/3.1.8/README.md#L405-L411
- acme.sh 3.1.8 account registration saves EAB credentials to the CA configuration (checked January 2027): https://github.com/acmesh-official/acme.sh/blob/3.1.8/acme.sh#L4614-L4684
- acme.sh 3.1.8 `_savecaconf` writes to the CA configuration file (checked January 2027): https://github.com/acmesh-official/acme.sh/blob/3.1.8/acme.sh#L3170-L3172
- acme.sh 3.1.8 `_save_conf` writes through `_setopt` (checked January 2027): https://github.com/acmesh-official/acme.sh/blob/3.1.8/acme.sh#L2994-L3016
- acme.sh 3.1.8 `_setopt` creates a missing configuration file with mode 600 (checked January 2027): https://github.com/acmesh-official/acme.sh/blob/3.1.8/acme.sh#L2931-L2945
- Let's Encrypt staging environment, roots not in trust stores (rolling documentation, checked November 2026): https://letsencrypt.org/docs/staging-environment/
- Let's Encrypt certificate lifetimes (rolling documentation, checked September 2026): https://letsencrypt.org/docs/cert-lifetimes/
- Let's Encrypt lifetime reduction schedule (announcement dated 2025-12-02, checked September 2026): https://letsencrypt.org/2025/12/02/from-90-to-45
- Let's Encrypt OCSP end of life (announcement dated 2025-08-06, checked September 2026): https://letsencrypt.org/2025/08/06/ocsp-service-has-reached-end-of-life
- Let's Encrypt CAA requirements (rolling documentation, checked November 2026): https://letsencrypt.org/docs/caa/
- RFC 8659 CAA relevant record set, its climb toward the root and alias chasing, section 3 (checked November 2026): https://www.rfc-editor.org/rfc/rfc8659#section-3
- RFC 8659 CAA tags match case-insensitively, section 4.1 (checked November 2026): https://www.rfc-editor.org/rfc/rfc8659#section-4.1
- RFC 8659 CAA canonical presentation format, section 4.1.1 (checked November 2026): https://www.rfc-editor.org/rfc/rfc8659#section-4.1.1
- RFC 8659 CAA issue value grammar, with optional whitespace (WSP) around the issuer domain name, section 4.2 (checked November 2026): https://www.rfc-editor.org/rfc/rfc8659#section-4.2
- RFC 8659 CAA issuewild ignored for a name that is not a wildcard, section 4.3 (checked November 2026): https://www.rfc-editor.org/rfc/rfc8659#section-4.3
- BIND v9.20.31 `dig` return codes, with exit 0 on NXDOMAIN (checked December 2026): https://gitlab.isc.org/isc-projects/bind9/-/blob/v9.20.31/bin/dig/dig.rst#L788-L806
- BIND v9.20.31 `dig` `+noall` and `+answer` display options (checked December 2026): https://gitlab.isc.org/isc-projects/bind9/-/blob/v9.20.31/bin/dig/dig.rst#L255-L262
- BIND v9.20.31 `dig` `+comments` header display (checked December 2026): https://gitlab.isc.org/isc-projects/bind9/-/blob/v9.20.31/bin/dig/dig.rst#L308-L312
- BIND v9.20.31 `dig` search list off by default (checked December 2026): https://gitlab.isc.org/isc-projects/bind9/-/blob/v9.20.31/bin/dig/dig.rst#L598-L606
- BIND v9.20.31 `dig` `-r` reads no options from `${HOME}/.digrc` (checked December 2026): https://gitlab.isc.org/isc-projects/bind9/-/blob/v9.20.31/bin/dig/dig.rst#L160-L163
- BIND v9.20.31 `dig` reply header line format (checked December 2026): https://gitlab.isc.org/isc-projects/bind9/-/blob/v9.20.31/bin/dig/dig.c#L866-L886
- BIND v9.20.31 `dig` reply flags line, including `ra`, and its recursion-not-available warning (checked December 2026): https://gitlab.isc.org/isc-projects/bind9/-/blob/v9.20.31/bin/dig/dig.c#L887-L926
- BIND v9.20.31 `dig` `+short` prints every answer record, aliases included (checked December 2026): https://gitlab.isc.org/isc-projects/bind9/-/blob/v9.20.31/bin/dig/dig.c#L588-L632
- BIND v9.20.31 CAA text form prints the value as a quoted string (checked December 2026): https://gitlab.isc.org/isc-projects/bind9/-/blob/v9.20.31/lib/dns/rdata/generic/caa_257.c#L331-L362
- BIND v9.20.31 quoted-string text form escapes a byte below 0x20 or from 0x7f as a backslash and three decimal digits, and a double quote or backslash with a backslash (checked December 2026): https://gitlab.isc.org/isc-projects/bind9/-/blob/v9.20.31/lib/dns/rdata.c#L1888-L1946
- Caddy v2.11.9 automatic certificate acquisition and renewal (checked December 2026): https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/autohttps.go#L62-L63
- Caddy v2.11.9 ACME TLS-ALPN challenge settings (checked December 2026): https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddytls/acmeissuer.go#L284-L300
- Caddy v2.11.9 builds its ACME issuer template at provisioning (checked December 2026): https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddytls/acmeissuer.go#L246-L250
- Caddy v2.11.9 passes its ACME issuer template to certmagic (checked December 2026): https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddytls/acmeissuer.go#L325-L332
- Caddy v2.11.9 pins certmagic v0.25.6 (checked December 2026): https://github.com/caddyserver/caddy/blob/v2.11.9/go.mod#L13-L13
- certmagic v0.25.6 TLS-ALPN-01 solver selection (checked December 2026): https://github.com/caddyserver/certmagic/blob/v0.25.6/acmeclient.go#L188-L226
- certmagic v0.25.6 TLS-ALPN challenge listener port (checked December 2026): https://github.com/caddyserver/certmagic/blob/v0.25.6/acmeclient.go#L304-L313
- certmagic v0.25.6 alternate TLS-ALPN port forwarding (checked December 2026): https://github.com/caddyserver/certmagic/blob/v0.25.6/acmeissuer.go#L116-L120
- certmagic v0.25.6 issuer defaults for the DNS-01 solver and TLS-ALPN setting (checked December 2026): https://github.com/caddyserver/certmagic/blob/v0.25.6/acmeissuer.go#L222-L236
- certmagic v0.25.6 TLS-ALPN challenge port 443 (checked December 2026): https://github.com/caddyserver/certmagic/blob/v0.25.6/certmagic.go#L473-L475
- certmagic v0.25.6 `DefaultACME` values (checked December 2026): https://github.com/caddyserver/certmagic/blob/v0.25.6/acmeissuer.go#L647-L654
- Traefik v3.5 ACME renewal and challenges (checked October 2026): https://doc.traefik.io/traefik/v3.5/reference/install-configuration/tls/certificate-resolvers/acme/
- OpenSSL 4.1 `s_client` connection and certificate verification (checked December 2026): https://docs.openssl.org/4.1/man1/openssl-s_client/
- OpenSSL 4.1 `x509` issuer and validity dates (checked December 2026): https://docs.openssl.org/4.1/man1/openssl-x509/
- OpenSSL 4.1 certificate verification error names (rolling documentation, checked December 2026): https://docs.openssl.org/4.1/man3/X509_STORE_CTX_get_error/
- OpenSSL 4.1.1 `s_client` status starts at 1 (checked December 2026): https://github.com/openssl/openssl/blob/openssl-4.1.1/apps/s_client.c#L1037-L1037
- OpenSSL 4.1.1 verify callback prints `verify error:num=` on standard error (checked December 2026): https://github.com/openssl/openssl/blob/openssl-4.1.1/apps/lib/s_cb.c#L68-L70
- OpenSSL 4.1.1 verify error numbers (checked December 2026): https://github.com/openssl/openssl/blob/openssl-4.1.1/include/openssl/x509_vfy.h.in#L224-L283
- curl curl-8_23_0 HEAD requests (checked December 2026): https://github.com/curl/curl/blob/curl-8_23_0/docs/cmdline-opts/head.md#L21-L22
- curl curl-8_23_0 normal certificate verification and `--insecure` (checked December 2026): https://github.com/curl/curl/blob/curl-8_23_0/docs/cmdline-opts/insecure.md#L21-L28
- curl curl-8_23_0 exit code 60 (checked December 2026): https://github.com/curl/curl/blob/curl-8_23_0/docs/cmdline-opts/_EXITCODES.md#L125-L126
- curl curl-8_23_0 CURLE_PEER_FAILED_VERIFICATION (60) (checked December 2026): https://github.com/curl/curl/blob/curl-8_23_0/docs/libcurl/libcurl-errors.md#L317-L321
- curl curl-8_23_0 OpenSSL handshake maps a certificate verification error or an expired-certificate alert recognized by the build to CURLE_PEER_FAILED_VERIFICATION (checked December 2026): https://github.com/curl/curl/blob/curl-8_23_0/lib/vtls/openssl.c#L4236-L4243
- curl curl-8_23_0 OpenSSL backend reports an unverified peer after the handshake as CURLE_PEER_FAILED_VERIFICATION (checked December 2026): https://github.com/curl/curl/blob/curl-8_23_0/lib/vtls/openssl.c#L4829-L4859
- curl curl-8_23_0 OpenSSL backend maps a subject alternative name mismatch to CURLE_PEER_FAILED_VERIFICATION (checked December 2026): https://github.com/curl/curl/blob/curl-8_23_0/lib/vtls/openssl.c#L2135-L2137
- curl curl-8_23_0 `--show-error` with `--silent` (checked December 2026): https://github.com/curl/curl/blob/curl-8_23_0/docs/cmdline-opts/show-error.md#L19-L19
- curl curl-8_23_0 obsolete errors 50 and 51 (checked December 2026): https://github.com/curl/curl/blob/curl-8_23_0/docs/libcurl/libcurl-errors.md#L280-L282
- curl curl-8_23_0 `--fail`; HTTP status is not a failure by default (checked December 2026): https://github.com/curl/curl/blob/curl-8_23_0/docs/cmdline-opts/fail.md#L21-L29
- Certbot v5.12.1 numbered files of each renewal in the archive folder (checked January 2027): https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/storage.py#L1178-L1220
- Certbot v5.12.1 `live` folder updated at renewal (checked January 2027): https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L1020-L1025
- Certbot v5.12.1 scheduled renewal guidance (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L957-L974
- Certbot v5.12.1 renew selection (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L686-L699
- Certbot v5.12.1 renewal option persistence (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L775-L781
- Certbot v5.12.1 deploy hooks (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L718-L749
- Certbot v5.12.1 DNS plugins (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L194-L220
- Certbot v5.12.1 manual DNS-01 and renewal (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L222-L265
- Certbot v5.12.1 `--renew-hook` stored as `deploy_hook`, and `--deploy-hook` for certonly, renew, reconfigure and run (checked December 2026): <https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/cli/__init__.py#L432-L441>
- Certbot v5.12.1 renewal option list (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/renewal.py#L45-L61
- Certbot v5.12.1 due-renewal branch (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/renewal.py#L704-L730
- Certbot v5.12.1 lifetime-based renewal default (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/renewal.py#L415-L433
- Certbot v5.12.1 renewal decision: ARI time, revocation, `renew_before_expiry`, then the lifetime default (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/renewal.py#L435-L491
- Certbot v5.12.1 relevant saved values (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/storage.py#L298-L315
- Certbot v5.12.1 initial renewal configuration (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/storage.py#L1090-L1094
- Certbot v5.12.1 renewal configuration built from the relevant saved values (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/storage.py#L198-L226
- Certbot v5.12.1 renewed configuration (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/storage.py#L1220-L1226
- Certbot v5.12.1 private key mode constant (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/storage.py#L44-L44
- Certbot v5.12.1 directory modes and first private key (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/storage.py#L1035-L1076
- Certbot v5.12.1 renewed private key mode (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/storage.py#L1199-L1207
- Certbot v5.12.1 key and directory permissions (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L1040-L1063
- Certbot v5.12.1 `certificates` subcommand (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L398-L403
- Certbot v5.12.1 Cloudflare DNS credentials (checked December 2026): <https://github.com/certbot/certbot/blob/v5.12.1/certbot-dns-cloudflare/src/certbot_dns_cloudflare/__init__.py#L24-L39>
- Certbot v5.12.1 Cloudflare DNS credential permissions (checked December 2026): <https://github.com/certbot/certbot/blob/v5.12.1/certbot-dns-cloudflare/src/certbot_dns_cloudflare/__init__.py#L61-L78>
- Certbot v5.12.1 credentials-file permission warning (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/plugins/dns_common.py#L344-L350
- Certbot v5.12.1 other-user permission test (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/compat/filesystem.py#L494-L503
- Certbot security advisory GHSA-9qv6-9g6h-3x7x, webroot symlink race, high, every version before 5.10.0 vulnerable (advisory published 2026-11-20, checked December 2026): https://github.com/certbot/certbot/security/advisories/GHSA-9qv6-9g6h-3x7x
- Certbot v5.12.1 change log, 5.10.0 webroot race fix (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/CHANGELOG.md#L53-L57
- Certbot v5.12.1 change log, deploy directory hooks also run for certonly and run as of 5.3.0 (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/CHANGELOG.md#L137-L137
- Certbot v5.12.1 directory deploy hooks run only when directory hooks are enabled (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/hooks.py#L220-L223
- Certbot v5.12.1 `--run-deploy-hooks` with `--dry-run` or `reconfigure` (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/cli-help.txt#L254-L264
- Certbot v5.12.1 failing hooks and exit status (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L709-L714
- Certbot v5.12.1 `reconfigure` test renewal and saved options (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L903-L912
- Certbot v5.12.1 `--dry-run` uses the Let's Encrypt staging server (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L1244-L1245
- Certbot v5.12.1 change log, Cloudflare plugin requires the Cloudflare Python library 4.0 or newer as of 5.6.0 (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/CHANGELOG.md#L91-L95
- Certbot v5.12.1 ECDSA P-384 default for new certificates and, for most users, renewals, RSA kept for RSA certificates (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L511-L518
- Certbot v5.12.1 `--reuse-key` P-256 migration and `certonly` settings (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L520-L529
- Certbot v5.12.1 `--elliptic-curve` option and its default `secp384r1` (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/cli-help.txt#L221-L222
- Certbot v5.12.1 change log, P-384 default and reuse-key migration as of 5.11.0 (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/CHANGELOG.md#L39-L50
- Certbot v5.12.1 `--elliptic-curve secp256r1` for keeping P-256 keys (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L516-L517
- Certbot v5.12.1 renewal configuration saves only options the user set (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/storage.py#L301-L305
- Certbot v5.12.1 `elliptic_curve` among the options restored on renewal (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/renewal.py#L54-L54
- Certbot v5.12.1 stored renewal values restored unless set on the command line (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/renewal.py#L244-L247
- Certbot v5.12.1 change log, key strength in `certbot certificates` as of 5.12.0 (checked December 2026): https://github.com/certbot/certbot/blob/v5.12.1/certbot/CHANGELOG.md#L18-L18
- Certbot v5.12.1 change log, ML-KEM hybrids in the Apache options file as of 5.12.0 (checked January 2027): https://github.com/certbot/certbot/blob/v5.12.1/certbot/CHANGELOG.md#L23-L23
- GNU coreutils `stat`: `%a`, `%U`, `%n` and `-L` (rolling documentation, checked November 2026): https://www.gnu.org/software/coreutils/manual/html_node/stat-invocation.html
- sudo SUDO_1_9_16p2 sudoers manual, secure_path (checked October 2026): https://github.com/sudo-project/sudo/blob/SUDO_1_9_16p2/docs/sudoers.man.in#L5650-L5655
- Cloudflare Origin CA (rolling documentation, checked October 2026): https://developers.cloudflare.com/ssl/origin-configuration/origin-ca/
- NIST transition timelines, page updated 30 December 2026, statuses of P-256, Ed25519, P-384, RSA and ML-DSA (checked January 2027): https://csrc.nist.gov/projects/crypto-transitions/timelines
- Microsoft Trusted Root Program, removal of P-256 roots, announcement of 4 December 2026, at commit b0096788702a93d7061eb491d5eeb9c7cfa1b07d (checked January 2027): https://github.com/TrustedRootProgram/Program-Requirements/blob/b0096788702a93d7061eb491d5eeb9c7cfa1b07d/Announcements.md
- Google Trust Services, revocation of its P-256 intermediates, notice of 4 December 2026 (checked January 2027): https://developers.google.com/public-key-infrastructure/updates/december2026-ecdsa-intermediate-revocation
- Google Trust Services, last day of that revocation, 15 March 2027 (checked January 2027): https://developers.google.com/public-key-infrastructure/updates/december2026-issuing-ca-defaults
- Google Trust Services, WE1 to WE5 (P-256) and WE6 (P-384), notice updated 18 December 2026 (checked January 2027): https://developers.google.com/public-key-infrastructure/updates/december2026-default-chains
- Cloudflare, new chains for the certificates it manages by 15 January 2027 (checked January 2027): https://blog.cloudflare.com/pq-your-domain/
- Microsoft Edge, end of trust in chains with a P-256 CA key, post of 4 December 2026 (checked January 2027): https://blogs.windows.com/msedgedev/2026/12/04/post-quantum-certificate-changes-coming-to-microsoft-edge/
- Chrome Root Program, block of chains with a P-256 CA key, notice of 3 December 2026 (checked January 2027): https://groups.google.com/a/ccadb.org/g/public/c/E4M_IG6VT_o/m/F3coxh88BgAJ
- Google, private PKIs not part of Chrome's change, post updated 11 December 2026 (checked January 2027): https://blog.google/security/keeping-https-connections-safe-in-chrome/
- Apple Root Program policy 2.1, section 1.7.1, P-256 CA keys, in force 10 December 2026 (checked January 2027): https://github.com/apple/apple-root-program/pull/3
- Let's Encrypt roots and intermediates with their key types (page updated 2026-11-11, checked January 2027): https://letsencrypt.org/certificates/
- Let's Encrypt key sizes and recommendations (announcement dated 2026-12-03, checked January 2027): https://letsencrypt.org/2026/12/03/crypto-algorithms.html
- CA/Browser Forum TLS Baseline Requirements 2.3.2, sections 6.3.2 (validity periods) and 7.1.3.2.2 (ECDSA signatures) (checked January 2027): https://cabforum.org/working-groups/server/baseline-requirements/requirements/
- OpenSSL 4.1.1 `s_client` `-showcerts` (checked January 2027): https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-s_client.pod.in#L459-L463
- acme.sh 3.1.8 README, key lengths, P-384 default and P-256 refusal (checked January 2027): https://github.com/acmesh-official/acme.sh/blob/3.1.8/README.md#L501-L506


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- le: Let's Encrypt documentation (unknown)
- zerossl: ZeroSSL (unknown)
- certbot: Certbot documentation (unknown)
- reconfigure: Certbot reconfigure minimum (2.3.0)
- acme: acme.sh (3.1.8)
- certbot-v230: Certbot user guide and source (v5.12.1)
- certbot-dns-cloudflare-v230: Certbot Cloudflare DNS plugin (v5.12.1)
- caddy: Caddy automatic HTTPS (v2.11.9)
- certmagic: certmagic ACME implementation (v0.25.6)
- traefik: Traefik ACME documentation (v3.5)
- cloudflare-origin-ca: Cloudflare Origin CA documentation (checked October 2026)
- openssl-cli: OpenSSL certificate commands (4.1)
- curl-source: curl command documentation (curl-8_23_0)
- openssl-source: OpenSSL source (openssl-4.1.1)
- coreutils-stat: GNU coreutils stat manual (checked November 2026)
- bind-dig: BIND dig manual and source (v9.20.31)
- rfc8659: CAA specification (RFC 8659)
- nist: NIST transition timelines (30 December 2026)
- ca-key-notices: Cloudflare, browser and Apple notices on P-256 CA keys (checked January 2027)
- baseline-requirements: CA/Browser Forum TLS Baseline Requirements (2.3.2)
- microsoft-roots: Microsoft Trusted Root Program announcements (b0096788702a93d7061eb491d5eeb9c7cfa1b07d)
- google-trust: Google Trust Services notices on P-256 intermediates (checked January 2027)

Claims (full source mapping in the JSON block below):

- public-trust (REASONED; le, zerossl): ACME CAs such as Let's Encrypt and ZeroSSL issue free publicly trusted certificates; this guide advises preferring them for public DNS names, including private hosts using DNS-01.
- http-challenge (REASONED; le): HTTP-01 needs a public A/AAAA or CNAME pointing to the server and inbound internet access to port 80.
- alpn-challenge (REASONED; le, caddy, certmagic, traefik): TLS-ALPN-01 needs a public DNS record and inbound port 443; Caddy's ACME issuer enables the TLS-ALPN-01 solver when DNS-01 is not configured and TLS-ALPN-01 is not disabled, and can use an alternate local port if port 443 forwards to it; Traefik also uses TLS-ALPN-01.
- dns-challenge (REASONED; le, certbot, certbot-v230): DNS-01 needs control of the challenge TXT record, no public address record or inbound port, and supports wildcards. Automated issuance and renewal need an automated way to update TXT records, and this guide advises a provider DNS plugin and scoped API credentials, while Certbot also supports manual DNS-01 and an authentication hook for automatic renewal.
- certbot-install (REASONED; certbot): Guide advice: install Certbot and nginx/Apache plugins from the distribution, or the classic snap with /usr/bin/certbot pointing to /snap/bin/certbot.
- server-plugins (REASONED; certbot): certbot --nginx or --apache issues and installs certificates for the supplied domain names when the server is supported.
- standalone (REASONED; certbot): certonly --standalone binds port 80. Guide advice: stop its current owner and arrange webroot, a server plugin or port-freeing hooks for unattended renewal.
- webroot (REASONED; certbot, certbot-v230): certonly --webroot uses /var/www/html to serve challenge files while the existing web server keeps running. Certbot advisory GHSA-9qv6-9g6h-3x7x (high) lists every version before 5.10.0 as vulnerable to a webroot symlink race. Guide advice: run Certbot 5.10.0 or later.
- dns-credentials (REASONED; certbot, certbot-dns-cloudflare-v230): The Cloudflare DNS plugin uses a credentials file and a Zone:DNS:Edit token limited to required zones; this guide requires never using the Global API Key and protecting the file with mode 600 in a 700 directory.
- certificate-paths (REASONED; certbot): Configure servers against stable /etc/letsencrypt/live/example.com/fullchain.pem and privkey.pem paths for the chain and private key.
- renewal-schedule (REASONED; certbot, certbot-v230): The Certbot v5.12.1 user guide says most installations have a scheduled task running certbot renew and says that, on Linux and BSD, you can check cron or systemd timers if unsure; this guide requires confirming the task and testing renewal plus reload with --dry-run --run-deploy-hooks, including package and snap installations.
- deploy-hook (REASONED; certbot, certbot-v230): This guide requires persisting a reload hook during successful initial issuance or successful renewal, or installing an executable in renewal-hooks/deploy; Certbot v5.12.1 saves the renewal-relevant options set on the command line to a lineage after successful renewal, and a renew --deploy-hook invocation with no renewal due does not save that hook.
- reconfigure (REASONED; reconfigure): certbot reconfigure can add the reload hook later on Certbot 2.3.0 and later.
- expiry-monitoring (REASONED; le, certbot): Monitor the served certificate's expiry and renewal failures instead of relying on CA reminder emails; include a dry run in the deployment checklist. This guide assesses that any renewal step involving a person will fail at those scheduled shorter certificate lifetimes and that unattended automation is the only viable path.
- default-lifetime (REASONED; le): At the guide's September 2026 documentation check, Let's Encrypt's default certificate lifetime is 90 days.
- short-lifetime (REASONED; le): Optional 6-day short-lived certificates are available to every subscriber as of the guide's September 2026 check.
- lifetime-schedule (REASONED; le, baseline-requirements): The classic profile moves to 64 days on 2027-02-10 and 45 days on 2028-02-16; industry rules cap new public certificates at 200 days now, 100 days from 2027-03-15 and 47 days from 2029-03-15.
- revocation (REASONED; le): Let's Encrypt ended OCSP on 2025-08-06 and publishes revocation through CRLs only. Guide advice: do not add OCSP stapling directives for its certificates.
- staging (REASONED; le, certbot): Let's Encrypt limits per-domain issuance. Guide advice: test with certbot --staging or --test-cert before real issuance.
- caa (REASONED; le, rfc8659): CAA restricts issuing CAs, using issue letsencrypt.org for Let's Encrypt; certificate-transparency monitoring detects mis-issuance afterwards and complements CAA. A CA uses the closest CAA set, following aliases and climbing from the requested name toward the root, so a registered-domain set covers subdomains without their own; issuewild, when present, controls wildcard issuance.
- zerossl-eab (REASONED; zerossl): ZeroSSL offers free ACME certificates; its ACME service needs EAB credentials, eab_kid and eab_hmac_key, from the dashboard or its API, which ZeroSSL says are not stored in the account, are reusable and all stay functional; this guide treats them as secrets kept out of shell history and repositories.
- acme-default (REASONED; acme): acme.sh 3.1.8 lists ZeroSSL as its default CA.
- acme-install (REASONED; acme): acme.sh is a shell ACME client supporting many DNS providers; the guide recommends installation from a repository release instead of piping a download into a shell, and gives no acme.sh walk-through because it has no verified acme.sh command.
- acme-eab-storage (REASONED; acme): acme.sh 3.1.8 saves EAB credentials given at registration as CA_EAB_KEY_ID and CA_EAB_HMAC_KEY in its CA configuration file, which it creates with mode 600 when the file does not exist.
- server-automation (REASONED; le, caddy, traefik): This guide advises Caddy or Traefik for built-in issuance and renewal without an external client; it assesses them as the lowest-effort correct option for new deployments.
- origin-certificates (REASONED; le, cloudflare-origin-ca): At the guide's October 2026 check, Cloudflare listed Origin CA certificates on its Free plan, which can change; it says they only encrypt traffic between Cloudflare and the origin, and that visitors may see untrusted certificate errors when Cloudflare is paused or proxying is disabled. This guide restricts their use to origins that receive traffic only through Cloudflare-proxied records.
- verify-inventory (REASONED; certbot): certbot certificates lists issued certificates and their expiry dates.
- verify-https (REASONED; le, curl-source): Use the deployment's public hostname rather than example.com; curl HTTPS should succeed without -k.
- verify-certificate (REASONED; le, openssl-cli): The OpenSSL probe targets the hostname on port 443 with SNI, hostname verification and verification errors enabled, then displays issuer and dates.
- verify-caa (REASONED; le, bind-dig, rfc8659): dig -r +noall +comments +answer CAA for the host, then parents, until a CAA set. Exit 1 (exposed): no set, or only iodef or issuewild. Exit 0: a well-formed letsencrypt.org issue (fixed), or only other issues (unclassified). Exit 2: guard refusal or no dig. Exit 3: dig nonzero, not one NOERROR header, no ra flag, an unread form, a critical unknown tag, or unknown tags but no issue or issuewild.
- authentication (REASONED; le): A certificate alone is insufficient protection; continue with server controls and authentication. Guide advice: check advisories for your exact OpenSSL release and see post-quantum.md for recommended, not required, hybrid key exchange.
- dns-automation (REASONED; certbot, certbot-v230): For automated DNS-01 issuance and renewal, this guide advises using a provider DNS plugin and least-privilege API credentials; Certbot also documents manual TXT entry and authentication hooks that automate the challenge.
- dns-manual (REASONED; certbot, certbot-v230): certbot certonly --manual --preferred-challenges dns permits hand-created TXT records; the Certbot v5.12.1 guide says certificates created with --manual do not support automatic renewal without a --manual-auth-hook that automates the challenge.
- key-default (REASONED; certbot-v230): As of Certbot 5.11.0, new certificates default to ECDSA P-384 keys; Certbot says that for most users renewals also switch, RSA keeps RSA, a --reuse-key P-256 key is reused until migrated once with renew --force-renewal --reuse-key --new-key --elliptic-curve secp384r1, and certonly generally does not keep such settings. Read in source, not run: a stored elliptic_curve likely persists.
- renewal-archive (REASONED; certbot-v230): Certbot v5.12.1 writes each renewal as new numbered files in the archive folder and points live at the newest, so the older numbered files are the way back after a renewal. Guide advice: point the server at live again once the fault is mended, or it serves no later renewal. Read in source and manual, not run.
- private-key-at-rest (REASONED; certbot-v230): This guide advises keeping the private key on the server, readable only by the account that runs the server or deploy hook; Certbot v5.12.1 creates the live, archive and renewal directories with mode 0700, writes each new private key with mode 0600, and keeps a changed key group mode or group owner on renewal.
- verify-outcomes (REASONED; certbot-v230, curl-source, openssl-cli, openssl-source): Run Verify block 1 on the Certbot host. Fixed: the certificate is listed, curl and s_client exit 0, and the issuer is a public CA with notAfter in the future. Exposed: curl exit 60 (CURLE_PEER_FAILED_VERIFICATION) or s_client verify error 9, 10, 18-21 or 62, such as X509_V_ERR_CERT_HAS_EXPIRED; it exits 1 for these, 3 for curl 51 or any other failure, 2 for a refused guard.
- verify-classification (REASONED; curl-source, openssl-source): Verify block 1 exits 1 when curl exits 60, which the OpenSSL backend returns for an untrusted chain, expiry or name mismatch, or when s_client fails with verify error 9, 10, 18, 19, 20, 21 or 62; 2 for a refused guard; 3 for any other failure, curl 51 included; 0 only when certbot, curl, s_client and x509 all exit 0, judged against the host trust store, which does not prove a public CA.
- verify-credential-mode (REASONED; certbot-dns-cloudflare-v230, certbot-v230, coreutils-stat): Verify block 3 runs sudo stat -L -c %a %U %n on /root/.secrets and cloudflare.ini on the Certbot host: exit 1 for a group or other bit or a non-root owner (the group and directory rules are this guide's, stricter than Certbot's other-users warning), 0 when clean, 3 when stat fails or prints an unread form, 2 when a name it uses is readonly.
- verify-demonstration (REASONED; le): Verify block 1 was not demonstrated: it needs a public host name with a publicly issued certificate; a Let's Encrypt staging certificate, whose roots are not in browser or client trust stores, gives a reader the exposed state.
- ca-key-dates (REASONED; microsoft-roots, ca-key-notices): Windows removes ECDSA P-256 roots on 2027-02-23. From 2027-03-15 Edge, Chrome 164 and Apple refuse public chains with a P-256 CA key. A P-256 key in the site certificate does not trigger the Chrome or Apple block, and Chrome's change leaves locally trusted private CAs alone. Guide advice: replace an affected certificate before 2027-02-23.
- ca-key-lets-encrypt (REASONED; le): Let's Encrypt's roots and intermediates have P-384 or RSA keys, so the 2027 dates for P-256 CA keys do not concern its chains.
- p256-option (REASONED; nist): NIST lists P-256 as deprecated now and disallows new signatures with it after 2027-12-31. Guide advice: use Certbot's secp256r1 option only for a client that cannot use P-384.
- acme-key-length (REASONED; acme): acme.sh 3.1.8 defaults to ec-384, refuses a new ec-256 key without --force, and moves an ec-256 certificate to ec-384 at renewal unless it was issued with --force or signed from the user's own CSR.
- verify-ca-keys (DEMONSTRATED; baseline-requirements, openssl-source, ca-key-notices): Verify block 4 reads each certificate that s_client -showcerts lists: exit 1 when a CA certificate has a P-256 key or a certificate carries ecdsa-with-SHA256, which public CAs make only with a P-256 key; 0 when every CA key is P-384, P-521 or RSA; 3 when the chain did not verify or a form is unread; 2 for a refused guard.
- google-trust-revocation (REASONED; google-trust, ca-key-notices): Google Trust Services revokes its P-256 intermediates WE1 to WE5 in the near future, on or before 2027-03-15, and asks subscribers to replace their certificates as soon as possible. Its default chain is RSA; WE6 (P-384) needs chain_attributes=ecc. Guide advice: renew now; if a service manages the certificate, ask or wait for it. Cloudflare says it finishes by 2027-01-15.

````json
{
  "schema": 1,
  "checked": "2027-01-01",
  "documentation_checked": "2026-09",
  "body_sha256": "72f8786cde62208dbcc178a9ddd2c5bc664724d9da4639eaf4f4d69dab4fdf6c",
  "components": {
    "le": {
      "name": "Let's Encrypt documentation",
      "basis": "unknown",
      "sources": {
        "s9ff2d787c618": "https://letsencrypt.org/docs/",
        "s01388c85c5d6": "https://letsencrypt.org/docs/cert-lifetimes/",
        "s4406ef210fff": "https://letsencrypt.org/2025/12/02/from-90-to-45",
        "s21efa5995c48": "https://letsencrypt.org/2025/08/06/ocsp-service-has-reached-end-of-life",
        "saf908bcd2143": "https://letsencrypt.org/docs/caa/",
        "s82d02dd253fe": "https://letsencrypt.org/docs/staging-environment/",
        "sddb622173ca8": "https://letsencrypt.org/certificates/",
        "s3967f7d052c2": "https://letsencrypt.org/2026/12/03/crypto-algorithms.html"
      }
    },
    "zerossl": {
      "name": "ZeroSSL",
      "basis": "unknown",
      "sources": {
        "s0504194a1b2c": "https://zerossl.com/documentation/acme/",
        "s7a78f859618d": "https://zerossl.com/documentation/acme/generate-eab-credentials/"
      }
    },
    "certbot": {
      "name": "Certbot documentation",
      "basis": "unknown",
      "sources": {
        "s44faaf4eb7d7": "https://certbot.eff.org/",
        "s7b60a00cadf3": "https://eff-certbot.readthedocs.io/en/stable/using.html#manual",
        "s875be163b4c1": "https://eff-certbot.readthedocs.io/en/stable/using.html#dns-plugins",
        "sad52bd56cd9f": "https://github.com/certbot/certbot/security/advisories/GHSA-9qv6-9g6h-3x7x"
      }
    },
    "reconfigure": {
      "name": "Certbot reconfigure minimum",
      "basis": "2.3.0",
      "sources": {
        "sf8d0b0bc70dd": "https://raw.githubusercontent.com/certbot/certbot/v5.12.1/certbot/docs/using.rst"
      }
    },
    "acme": {
      "name": "acme.sh",
      "basis": "3.1.8",
      "sources": {
        "s9449c52da3d0": "https://github.com/acmesh-official/acme.sh/blob/3.1.8/README.md#L149-L153",
        "s358634af7cc6": "https://github.com/acmesh-official/acme.sh/blob/3.1.8/README.md#L405-L411",
        "s95ab23766a16": "https://github.com/acmesh-official/acme.sh/blob/3.1.8/acme.sh#L4614-L4684",
        "sf886604ec0b2": "https://github.com/acmesh-official/acme.sh/blob/3.1.8/acme.sh#L3170-L3172",
        "s0af8360ab288": "https://github.com/acmesh-official/acme.sh/blob/3.1.8/acme.sh#L2994-L3016",
        "sb38144b6d08e": "https://github.com/acmesh-official/acme.sh/blob/3.1.8/acme.sh#L2931-L2945",
        "s202537693c3a": "https://github.com/acmesh-official/acme.sh/blob/3.1.8/README.md#L501-L506"
      }
    },
    "certbot-v230": {
      "name": "Certbot user guide and source",
      "basis": "v5.12.1",
      "sources": {
        "s016a483c6197": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/storage.py#L1178-L1220",
        "s079ac8427b63": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L1020-L1025",
        "sd1a017529e3e": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L957-L974",
        "sb20b6b7d2f2d": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L686-L699",
        "s391d356a6dfb": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L775-L781",
        "s498b28d0ccb8": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L718-L749",
        "s2ee190c110cf": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L194-L220",
        "sfb88045ea1fc": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L222-L265",
        "sdd5ea90a993f": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/cli/__init__.py#L432-L441",
        "s634b6e74dfc0": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/renewal.py#L45-L61",
        "s99d886c956b0": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/renewal.py#L704-L730",
        "sd0e3c43cec6c": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/storage.py#L298-L315",
        "s40676af4cedf": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/storage.py#L1090-L1094",
        "s13c958ae59c9": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/storage.py#L1220-L1226",
        "sf7a6efb78de1": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/storage.py#L44-L44",
        "s2a8de4e38812": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/storage.py#L1035-L1076",
        "s452958e48a9d": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/storage.py#L1199-L1207",
        "sc77f76539afc": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L1040-L1063",
        "se5507eb559d8": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L398-L403",
        "s1cb786507980": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/plugins/dns_common.py#L344-L350",
        "s3136196af777": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/compat/filesystem.py#L494-L503",
        "s5feb45a5934b": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/CHANGELOG.md#L53-L57",
        "s893a30f8a895": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/CHANGELOG.md#L137-L137",
        "s51946d1d1462": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/renewal.py#L415-L433",
        "saf6770474749": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/renewal.py#L435-L491",
        "sc0287a85ee13": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/storage.py#L198-L226",
        "sdbc00e99b1ba": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/hooks.py#L220-L223",
        "s58f67bc5df61": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/cli-help.txt#L254-L264",
        "s7c19d8b0563f": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L709-L714",
        "s3dc2dc090b46": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L903-L912",
        "sd883d9f0f1b7": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L1244-L1245",
        "s6d20602de35b": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/CHANGELOG.md#L91-L95",
        "s9e38f851522a": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L511-L518",
        "sac43a27f9826": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L520-L529",
        "sac8de11c5632": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/cli-help.txt#L221-L222",
        "s5a2608799250": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/CHANGELOG.md#L39-L50",
        "sd39883e225ec": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/docs/using.rst#L516-L517",
        "s024b6e481908": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/storage.py#L301-L305",
        "s06e06f593110": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/renewal.py#L54-L54",
        "s5dabf16ef58c": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/src/certbot/_internal/renewal.py#L244-L247",
        "s5cd3fe13b015": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/CHANGELOG.md#L18-L18",
        "sa454da0436bd": "https://github.com/certbot/certbot/blob/v5.12.1/certbot/CHANGELOG.md#L23-L23"
      }
    },
    "certbot-dns-cloudflare-v230": {
      "name": "Certbot Cloudflare DNS plugin",
      "basis": "v5.12.1",
      "sources": {
        "s78435b1a4b18": "https://github.com/certbot/certbot/blob/v5.12.1/certbot-dns-cloudflare/src/certbot_dns_cloudflare/__init__.py#L24-L39",
        "s503c0706592a": "https://github.com/certbot/certbot/blob/v5.12.1/certbot-dns-cloudflare/src/certbot_dns_cloudflare/__init__.py#L61-L78"
      }
    },
    "caddy": {
      "name": "Caddy automatic HTTPS",
      "basis": "v2.11.9",
      "sources": {
        "s91380a4cf03d": "https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddyhttp/autohttps.go#L62-L63",
        "s6030d05de09b": "https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddytls/acmeissuer.go#L284-L300",
        "sa9382e853a50": "https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddytls/acmeissuer.go#L246-L250",
        "sce1305863b31": "https://github.com/caddyserver/caddy/blob/v2.11.9/modules/caddytls/acmeissuer.go#L325-L332"
      }
    },
    "certmagic": {
      "name": "certmagic ACME implementation",
      "basis": "v0.25.6",
      "sources": {
        "sf3e999ef7371": "https://github.com/caddyserver/caddy/blob/v2.11.9/go.mod#L13-L13",
        "s7505f2b8da0b": "https://github.com/caddyserver/certmagic/blob/v0.25.6/acmeclient.go#L188-L226",
        "s1db66abdcaad": "https://github.com/caddyserver/certmagic/blob/v0.25.6/acmeclient.go#L304-L313",
        "s5e54c41f3272": "https://github.com/caddyserver/certmagic/blob/v0.25.6/acmeissuer.go#L116-L120",
        "s4e14d06ca06d": "https://github.com/caddyserver/certmagic/blob/v0.25.6/acmeissuer.go#L222-L236",
        "s5c569606e871": "https://github.com/caddyserver/certmagic/blob/v0.25.6/certmagic.go#L473-L475",
        "sbd6600a3bab9": "https://github.com/caddyserver/certmagic/blob/v0.25.6/acmeissuer.go#L647-L654"
      }
    },
    "traefik": {
      "name": "Traefik ACME documentation",
      "basis": "v3.5",
      "sources": {
        "s418a6b1ad09b": "https://doc.traefik.io/traefik/v3.5/reference/install-configuration/tls/certificate-resolvers/acme/"
      }
    },
    "cloudflare-origin-ca": {
      "name": "Cloudflare Origin CA documentation",
      "basis": "checked October 2026",
      "sources": {
        "s1e15de5c9f36": "https://developers.cloudflare.com/ssl/origin-configuration/origin-ca/"
      }
    },
    "openssl-cli": {
      "name": "OpenSSL certificate commands",
      "basis": "4.1",
      "sources": {
        "s614edfca91aa": "https://docs.openssl.org/4.1/man1/openssl-s_client/",
        "s53805b660a6e": "https://docs.openssl.org/4.1/man1/openssl-x509/",
        "sdcb818bfd322": "https://docs.openssl.org/4.1/man3/X509_STORE_CTX_get_error/"
      }
    },
    "curl-source": {
      "name": "curl command documentation",
      "basis": "curl-8_23_0",
      "sources": {
        "s2ed6bcb855f8": "https://github.com/curl/curl/blob/curl-8_23_0/docs/cmdline-opts/head.md#L21-L22",
        "sa481ad0c871f": "https://github.com/curl/curl/blob/curl-8_23_0/docs/cmdline-opts/insecure.md#L21-L28",
        "s904bd9ee9168": "https://github.com/curl/curl/blob/curl-8_23_0/docs/cmdline-opts/_EXITCODES.md#L125-L126",
        "s6d3af6715790": "https://github.com/curl/curl/blob/curl-8_23_0/docs/libcurl/libcurl-errors.md#L317-L321",
        "s163d49582e10": "https://github.com/curl/curl/blob/curl-8_23_0/lib/vtls/openssl.c#L4236-L4243",
        "sb68971781bc9": "https://github.com/curl/curl/blob/curl-8_23_0/lib/vtls/openssl.c#L2135-L2137",
        "se2fc942f4e47": "https://github.com/curl/curl/blob/curl-8_23_0/docs/cmdline-opts/show-error.md#L19-L19",
        "sc5dabc326058": "https://github.com/curl/curl/blob/curl-8_23_0/docs/libcurl/libcurl-errors.md#L280-L282",
        "s6c917240df15": "https://github.com/curl/curl/blob/curl-8_23_0/docs/cmdline-opts/fail.md#L21-L29",
        "se3dc8f0e6132": "https://github.com/curl/curl/blob/curl-8_23_0/lib/vtls/openssl.c#L4829-L4859"
      }
    },
    "openssl-source": {
      "name": "OpenSSL source",
      "basis": "openssl-4.1.1",
      "sources": {
        "sbf335c2f04ec": "https://github.com/openssl/openssl/blob/openssl-4.1.1/apps/s_client.c#L1037-L1037",
        "sfe9f6b0435a8": "https://github.com/openssl/openssl/blob/openssl-4.1.1/apps/lib/s_cb.c#L68-L70",
        "s15a08465b689": "https://github.com/openssl/openssl/blob/openssl-4.1.1/include/openssl/x509_vfy.h.in#L224-L283",
        "s2bed2014b14b": "https://github.com/openssl/openssl/blob/openssl-4.1.1/doc/man1/openssl-s_client.pod.in#L459-L463"
      }
    },
    "coreutils-stat": {
      "name": "GNU coreutils stat manual",
      "basis": "checked November 2026",
      "sources": {
        "s49db2bb3c454": "https://www.gnu.org/software/coreutils/manual/html_node/stat-invocation.html"
      }
    },
    "bind-dig": {
      "name": "BIND dig manual and source",
      "basis": "v9.20.31",
      "sources": {
        "s03ce3a8645ea": "https://gitlab.isc.org/isc-projects/bind9/-/blob/v9.20.31/bin/dig/dig.rst#L788-L806",
        "s61fc6fc34962": "https://gitlab.isc.org/isc-projects/bind9/-/blob/v9.20.31/bin/dig/dig.rst#L255-L262",
        "s6563483086b2": "https://gitlab.isc.org/isc-projects/bind9/-/blob/v9.20.31/bin/dig/dig.rst#L308-L312",
        "s797f9a0f7e9c": "https://gitlab.isc.org/isc-projects/bind9/-/blob/v9.20.31/bin/dig/dig.rst#L598-L606",
        "s7241b3a0f9ce": "https://gitlab.isc.org/isc-projects/bind9/-/blob/v9.20.31/bin/dig/dig.rst#L160-L163",
        "se05950b1f786": "https://gitlab.isc.org/isc-projects/bind9/-/blob/v9.20.31/bin/dig/dig.c#L866-L886",
        "s2735229aafe2": "https://gitlab.isc.org/isc-projects/bind9/-/blob/v9.20.31/bin/dig/dig.c#L887-L926",
        "sfb09df5cdba6": "https://gitlab.isc.org/isc-projects/bind9/-/blob/v9.20.31/bin/dig/dig.c#L588-L632",
        "sa696745590b8": "https://gitlab.isc.org/isc-projects/bind9/-/blob/v9.20.31/lib/dns/rdata/generic/caa_257.c#L331-L362",
        "sa95e11a31094": "https://gitlab.isc.org/isc-projects/bind9/-/blob/v9.20.31/lib/dns/rdata.c#L1888-L1946"
      }
    },
    "rfc8659": {
      "name": "CAA specification",
      "basis": "RFC 8659",
      "sources": {
        "s8aedfb08aff2": "https://www.rfc-editor.org/rfc/rfc8659#section-3",
        "s25ad17065812": "https://www.rfc-editor.org/rfc/rfc8659#section-4.1",
        "se86efc2c3dd3": "https://www.rfc-editor.org/rfc/rfc8659#section-4.1.1",
        "s547d1c56334d": "https://www.rfc-editor.org/rfc/rfc8659#section-4.2",
        "s27775a13cb28": "https://www.rfc-editor.org/rfc/rfc8659#section-4.3"
      }
    },
    "nist": {
      "name": "NIST transition timelines",
      "basis": "30 December 2026",
      "sources": {
        "s5c28117d1be6": "https://csrc.nist.gov/projects/crypto-transitions/timelines"
      }
    },
    "ca-key-notices": {
      "name": "Cloudflare, browser and Apple notices on P-256 CA keys",
      "basis": "checked January 2027",
      "sources": {
        "s136ecec649a4": "https://blog.cloudflare.com/pq-your-domain/",
        "s485876c8b45d": "https://blogs.windows.com/msedgedev/2026/12/04/post-quantum-certificate-changes-coming-to-microsoft-edge/",
        "s0f287aaba03d": "https://groups.google.com/a/ccadb.org/g/public/c/E4M_IG6VT_o/m/F3coxh88BgAJ",
        "se5f2440055ec": "https://blog.google/security/keeping-https-connections-safe-in-chrome/",
        "s95781ece9d03": "https://github.com/apple/apple-root-program/pull/3"
      }
    },
    "baseline-requirements": {
      "name": "CA/Browser Forum TLS Baseline Requirements",
      "basis": "2.3.2",
      "sources": {
        "sa9898dbbd2a7": "https://cabforum.org/working-groups/server/baseline-requirements/requirements/"
      }
    },
    "microsoft-roots": {
      "name": "Microsoft Trusted Root Program announcements",
      "basis": "b0096788702a93d7061eb491d5eeb9c7cfa1b07d",
      "sources": {
        "sf8c6fb335a9c": "https://github.com/TrustedRootProgram/Program-Requirements/blob/b0096788702a93d7061eb491d5eeb9c7cfa1b07d/Announcements.md"
      }
    },
    "google-trust": {
      "name": "Google Trust Services notices on P-256 intermediates",
      "basis": "checked January 2027",
      "sources": {
        "sb4e3a8be76a9": "https://developers.google.com/public-key-infrastructure/updates/december2026-ecdsa-intermediate-revocation",
        "s359087197f0a": "https://developers.google.com/public-key-infrastructure/updates/december2026-issuing-ca-defaults",
        "s024f4a2dec20": "https://developers.google.com/public-key-infrastructure/updates/december2026-default-chains"
      }
    }
  },
  "claims": {
    "public-trust": {"text": "ACME CAs such as Let's Encrypt and ZeroSSL issue free publicly trusted certificates; this guide advises preferring them for public DNS names, including private hosts using DNS-01.", "components": ["le", "zerossl"], "sources": ["le:s9ff2d787c618", "zerossl:s0504194a1b2c"], "status": "REASONED"},
    "http-challenge": {"text": "HTTP-01 needs a public A/AAAA or CNAME pointing to the server and inbound internet access to port 80.", "components": ["le"], "sources": ["le:s9ff2d787c618"], "status": "REASONED"},
    "alpn-challenge": {"text": "TLS-ALPN-01 needs a public DNS record and inbound port 443; Caddy's ACME issuer enables the TLS-ALPN-01 solver when DNS-01 is not configured and TLS-ALPN-01 is not disabled, and can use an alternate local port if port 443 forwards to it; Traefik also uses TLS-ALPN-01.", "components": ["le", "caddy", "certmagic", "traefik"], "sources": ["le:s9ff2d787c618", "caddy:s6030d05de09b", "caddy:sa9382e853a50", "caddy:sce1305863b31", "certmagic:sf3e999ef7371", "certmagic:s7505f2b8da0b", "certmagic:s1db66abdcaad", "certmagic:s5e54c41f3272", "certmagic:s4e14d06ca06d", "certmagic:s5c569606e871", "certmagic:sbd6600a3bab9", "traefik:s418a6b1ad09b"], "status": "REASONED"},
    "dns-challenge": {"text": "DNS-01 needs control of the challenge TXT record, no public address record or inbound port, and supports wildcards. Automated issuance and renewal need an automated way to update TXT records, and this guide advises a provider DNS plugin and scoped API credentials, while Certbot also supports manual DNS-01 and an authentication hook for automatic renewal.", "components": ["le", "certbot", "certbot-v230"], "sources": ["le:s9ff2d787c618", "certbot:s7b60a00cadf3", "certbot:s875be163b4c1", "certbot-v230:s2ee190c110cf", "certbot-v230:sfb88045ea1fc"], "status": "REASONED"},
    "certbot-install": {"text": "Guide advice: install Certbot and nginx/Apache plugins from the distribution, or the classic snap with /usr/bin/certbot pointing to /snap/bin/certbot.", "components": ["certbot"], "sources": ["certbot:s44faaf4eb7d7"], "status": "REASONED"},
    "server-plugins": {"text": "certbot --nginx or --apache issues and installs certificates for the supplied domain names when the server is supported.", "components": ["certbot"], "sources": ["certbot:s44faaf4eb7d7"], "status": "REASONED"},
    "standalone": {"text": "certonly --standalone binds port 80. Guide advice: stop its current owner and arrange webroot, a server plugin or port-freeing hooks for unattended renewal.", "components": ["certbot"], "sources": ["certbot:s44faaf4eb7d7"], "status": "REASONED"},
    "webroot": {"text": "certonly --webroot uses /var/www/html to serve challenge files while the existing web server keeps running. Certbot advisory GHSA-9qv6-9g6h-3x7x (high) lists every version before 5.10.0 as vulnerable to a webroot symlink race. Guide advice: run Certbot 5.10.0 or later.", "components": ["certbot", "certbot-v230"], "sources": ["certbot:s44faaf4eb7d7", "certbot:sad52bd56cd9f", "certbot-v230:s5feb45a5934b"], "status": "REASONED"},
    "dns-credentials": {"text": "The Cloudflare DNS plugin uses a credentials file and a Zone:DNS:Edit token limited to required zones; this guide requires never using the Global API Key and protecting the file with mode 600 in a 700 directory.", "components": ["certbot", "certbot-dns-cloudflare-v230"], "sources": ["certbot:s44faaf4eb7d7", "certbot-dns-cloudflare-v230:s78435b1a4b18", "certbot-dns-cloudflare-v230:s503c0706592a"], "status": "REASONED"},
    "certificate-paths": {"text": "Configure servers against stable /etc/letsencrypt/live/example.com/fullchain.pem and privkey.pem paths for the chain and private key.", "components": ["certbot"], "sources": ["certbot:s44faaf4eb7d7"], "status": "REASONED"},
    "renewal-schedule": {"text": "The Certbot v5.12.1 user guide says most installations have a scheduled task running certbot renew and says that, on Linux and BSD, you can check cron or systemd timers if unsure; this guide requires confirming the task and testing renewal plus reload with --dry-run --run-deploy-hooks, including package and snap installations.", "components": ["certbot", "certbot-v230"], "sources": ["certbot:s44faaf4eb7d7", "certbot-v230:sd1a017529e3e"], "status": "REASONED"},
    "deploy-hook": {"text": "This guide requires persisting a reload hook during successful initial issuance or successful renewal, or installing an executable in renewal-hooks/deploy; Certbot v5.12.1 saves the renewal-relevant options set on the command line to a lineage after successful renewal, and a renew --deploy-hook invocation with no renewal due does not save that hook.", "components": ["certbot", "certbot-v230"], "sources": ["certbot:s44faaf4eb7d7", "certbot-v230:sb20b6b7d2f2d", "certbot-v230:s391d356a6dfb", "certbot-v230:s498b28d0ccb8", "certbot-v230:sdd5ea90a993f", "certbot-v230:s634b6e74dfc0", "certbot-v230:s99d886c956b0", "certbot-v230:sd0e3c43cec6c", "certbot-v230:s40676af4cedf", "certbot-v230:s13c958ae59c9", "certbot-v230:s893a30f8a895", "certbot-v230:s51946d1d1462", "certbot-v230:saf6770474749", "certbot-v230:sc0287a85ee13", "certbot-v230:sdbc00e99b1ba", "certbot-v230:s58f67bc5df61", "certbot-v230:s7c19d8b0563f", "certbot-v230:s3dc2dc090b46", "certbot-v230:sd883d9f0f1b7"], "status": "REASONED"},
    "reconfigure": {"text": "certbot reconfigure can add the reload hook later on Certbot 2.3.0 and later.", "components": ["reconfigure"], "sources": ["reconfigure:sf8d0b0bc70dd"], "status": "REASONED"},
    "expiry-monitoring": {"text": "Monitor the served certificate's expiry and renewal failures instead of relying on CA reminder emails; include a dry run in the deployment checklist. This guide assesses that any renewal step involving a person will fail at those scheduled shorter certificate lifetimes and that unattended automation is the only viable path.", "components": ["le", "certbot"], "sources": ["le:s4406ef210fff", "certbot:s44faaf4eb7d7"], "status": "REASONED"},
    "default-lifetime": {"text": "At the guide's September 2026 documentation check, Let's Encrypt's default certificate lifetime is 90 days.", "components": ["le"], "sources": ["le:s01388c85c5d6"], "status": "REASONED"},
    "short-lifetime": {"text": "Optional 6-day short-lived certificates are available to every subscriber as of the guide's September 2026 check.", "components": ["le"], "sources": ["le:s01388c85c5d6"], "status": "REASONED"},
    "lifetime-schedule": {"text": "The classic profile moves to 64 days on 2027-02-10 and 45 days on 2028-02-16; industry rules cap new public certificates at 200 days now, 100 days from 2027-03-15 and 47 days from 2029-03-15.", "components": ["le", "baseline-requirements"], "sources": ["le:s01388c85c5d6", "le:s4406ef210fff", "baseline-requirements:sa9898dbbd2a7"], "status": "REASONED"},
    "revocation": {"text": "Let's Encrypt ended OCSP on 2025-08-06 and publishes revocation through CRLs only. Guide advice: do not add OCSP stapling directives for its certificates.", "components": ["le"], "sources": ["le:s21efa5995c48"], "status": "REASONED"},
    "staging": {"text": "Let's Encrypt limits per-domain issuance. Guide advice: test with certbot --staging or --test-cert before real issuance.", "components": ["le", "certbot"], "sources": ["le:s9ff2d787c618", "certbot:s44faaf4eb7d7"], "status": "REASONED"},
    "caa": {"text": "CAA restricts issuing CAs, using issue letsencrypt.org for Let's Encrypt; certificate-transparency monitoring detects mis-issuance afterwards and complements CAA. A CA uses the closest CAA set, following aliases and climbing from the requested name toward the root, so a registered-domain set covers subdomains without their own; issuewild, when present, controls wildcard issuance.", "components": ["le", "rfc8659"], "sources": ["le:saf908bcd2143", "le:s9ff2d787c618", "rfc8659:s8aedfb08aff2"], "status": "REASONED"},
    "zerossl-eab": {"text": "ZeroSSL offers free ACME certificates; its ACME service needs EAB credentials, eab_kid and eab_hmac_key, from the dashboard or its API, which ZeroSSL says are not stored in the account, are reusable and all stay functional; this guide treats them as secrets kept out of shell history and repositories.", "components": ["zerossl"], "sources": ["zerossl:s0504194a1b2c", "zerossl:s7a78f859618d"], "status": "REASONED"},
    "acme-default": {"text": "acme.sh 3.1.8 lists ZeroSSL as its default CA.", "components": ["acme"], "sources": ["acme:s9449c52da3d0"], "status": "REASONED"},
    "acme-install": {"text": "acme.sh is a shell ACME client supporting many DNS providers; the guide recommends installation from a repository release instead of piping a download into a shell, and gives no acme.sh walk-through because it has no verified acme.sh command.", "components": ["acme"], "sources": ["acme:s358634af7cc6"], "status": "REASONED"},
    "acme-eab-storage": {"text": "acme.sh 3.1.8 saves EAB credentials given at registration as CA_EAB_KEY_ID and CA_EAB_HMAC_KEY in its CA configuration file, which it creates with mode 600 when the file does not exist.", "components": ["acme"], "sources": ["acme:s95ab23766a16", "acme:sf886604ec0b2", "acme:s0af8360ab288", "acme:sb38144b6d08e"], "status": "REASONED"},
    "server-automation": {"text": "This guide advises Caddy or Traefik for built-in issuance and renewal without an external client; it assesses them as the lowest-effort correct option for new deployments.", "components": ["le", "caddy", "traefik"], "sources": ["le:s9ff2d787c618", "caddy:s91380a4cf03d", "traefik:s418a6b1ad09b"], "status": "REASONED"},
    "origin-certificates": {"text": "At the guide's October 2026 check, Cloudflare listed Origin CA certificates on its Free plan, which can change; it says they only encrypt traffic between Cloudflare and the origin, and that visitors may see untrusted certificate errors when Cloudflare is paused or proxying is disabled. This guide restricts their use to origins that receive traffic only through Cloudflare-proxied records.", "components": ["le", "cloudflare-origin-ca"], "sources": ["le:s9ff2d787c618", "cloudflare-origin-ca:s1e15de5c9f36"], "status": "REASONED"},
    "verify-inventory": {"text": "certbot certificates lists issued certificates and their expiry dates.", "components": ["certbot"], "sources": ["certbot:s44faaf4eb7d7"], "status": "REASONED", "verify": [1]},
    "verify-https": {"text": "Use the deployment's public hostname rather than example.com; curl HTTPS should succeed without -k.", "components": ["le", "curl-source"], "sources": ["le:s9ff2d787c618", "curl-source:s2ed6bcb855f8", "curl-source:sa481ad0c871f"], "status": "REASONED", "verify": [1]},
    "verify-certificate": {"text": "The OpenSSL probe targets the hostname on port 443 with SNI, hostname verification and verification errors enabled, then displays issuer and dates.", "components": ["le", "openssl-cli"], "sources": ["le:s9ff2d787c618", "openssl-cli:s614edfca91aa", "openssl-cli:s53805b660a6e"], "status": "REASONED", "verify": [1]},
    "verify-caa": {"text": "dig -r +noall +comments +answer CAA for the host, then parents, until a CAA set. Exit 1 (exposed): no set, or only iodef or issuewild. Exit 0: a well-formed letsencrypt.org issue (fixed), or only other issues (unclassified). Exit 2: guard refusal or no dig. Exit 3: dig nonzero, not one NOERROR header, no ra flag, an unread form, a critical unknown tag, or unknown tags but no issue or issuewild.", "components": ["le", "bind-dig", "rfc8659"], "sources": ["le:saf908bcd2143", "bind-dig:s03ce3a8645ea", "bind-dig:s61fc6fc34962", "bind-dig:s6563483086b2", "bind-dig:s797f9a0f7e9c", "bind-dig:s7241b3a0f9ce", "bind-dig:se05950b1f786", "bind-dig:s2735229aafe2", "bind-dig:sfb09df5cdba6", "bind-dig:sa696745590b8", "bind-dig:sa95e11a31094", "rfc8659:s8aedfb08aff2", "rfc8659:s25ad17065812", "rfc8659:se86efc2c3dd3", "rfc8659:s547d1c56334d", "rfc8659:s27775a13cb28"], "status": "REASONED", "verify": [2]},
    "authentication": {"text": "A certificate alone is insufficient protection; continue with server controls and authentication. Guide advice: check advisories for your exact OpenSSL release and see post-quantum.md for recommended, not required, hybrid key exchange.", "components": ["le"], "sources": ["le:s9ff2d787c618"], "status": "REASONED"},
    "dns-automation": {"text": "For automated DNS-01 issuance and renewal, this guide advises using a provider DNS plugin and least-privilege API credentials; Certbot also documents manual TXT entry and authentication hooks that automate the challenge.", "components": ["certbot", "certbot-v230"], "sources": ["certbot:s875be163b4c1", "certbot:s7b60a00cadf3", "certbot-v230:s2ee190c110cf", "certbot-v230:sfb88045ea1fc", "certbot-v230:s6d20602de35b"], "status": "REASONED"},
    "dns-manual": {"text": "certbot certonly --manual --preferred-challenges dns permits hand-created TXT records; the Certbot v5.12.1 guide says certificates created with --manual do not support automatic renewal without a --manual-auth-hook that automates the challenge.", "components": ["certbot", "certbot-v230"], "sources": ["certbot:s7b60a00cadf3", "certbot-v230:sfb88045ea1fc"], "status": "REASONED"},
    "key-default": {"text": "As of Certbot 5.11.0, new certificates default to ECDSA P-384 keys; Certbot says that for most users renewals also switch, RSA keeps RSA, a --reuse-key P-256 key is reused until migrated once with renew --force-renewal --reuse-key --new-key --elliptic-curve secp384r1, and certonly generally does not keep such settings. Read in source, not run: a stored elliptic_curve likely persists.", "components": ["certbot-v230"], "sources": ["certbot-v230:s9e38f851522a", "certbot-v230:sac43a27f9826", "certbot-v230:sac8de11c5632", "certbot-v230:s5a2608799250", "certbot-v230:sd39883e225ec", "certbot-v230:s024b6e481908", "certbot-v230:s06e06f593110", "certbot-v230:s5dabf16ef58c", "certbot-v230:s5cd3fe13b015", "certbot-v230:sa454da0436bd"], "status": "REASONED"},
    "renewal-archive": {"text": "Certbot v5.12.1 writes each renewal as new numbered files in the archive folder and points live at the newest, so the older numbered files are the way back after a renewal. Guide advice: point the server at live again once the fault is mended, or it serves no later renewal. Read in source and manual, not run.", "components": ["certbot-v230"], "sources": ["certbot-v230:s016a483c6197", "certbot-v230:s079ac8427b63"], "status": "REASONED"},
    "private-key-at-rest": {"text": "This guide advises keeping the private key on the server, readable only by the account that runs the server or deploy hook; Certbot v5.12.1 creates the live, archive and renewal directories with mode 0700, writes each new private key with mode 0600, and keeps a changed key group mode or group owner on renewal.", "components": ["certbot-v230"], "sources": ["certbot-v230:sf7a6efb78de1", "certbot-v230:s2a8de4e38812", "certbot-v230:s452958e48a9d", "certbot-v230:sc77f76539afc"], "status": "REASONED"},
    "verify-outcomes": {"text": "Run Verify block 1 on the Certbot host. Fixed: the certificate is listed, curl and s_client exit 0, and the issuer is a public CA with notAfter in the future. Exposed: curl exit 60 (CURLE_PEER_FAILED_VERIFICATION) or s_client verify error 9, 10, 18-21 or 62, such as X509_V_ERR_CERT_HAS_EXPIRED; it exits 1 for these, 3 for curl 51 or any other failure, 2 for a refused guard.", "components": ["certbot-v230", "curl-source", "openssl-cli", "openssl-source"], "sources": ["certbot-v230:se5507eb559d8", "curl-source:s904bd9ee9168", "curl-source:s6d3af6715790", "openssl-cli:sdcb818bfd322", "openssl-cli:s614edfca91aa", "openssl-cli:s53805b660a6e", "openssl-source:s15a08465b689"], "status": "REASONED", "verify": [1]},
    "verify-classification": {"text": "Verify block 1 exits 1 when curl exits 60, which the OpenSSL backend returns for an untrusted chain, expiry or name mismatch, or when s_client fails with verify error 9, 10, 18, 19, 20, 21 or 62; 2 for a refused guard; 3 for any other failure, curl 51 included; 0 only when certbot, curl, s_client and x509 all exit 0, judged against the host trust store, which does not prove a public CA.", "components": ["curl-source", "openssl-source"], "sources": ["curl-source:s904bd9ee9168", "curl-source:s163d49582e10", "curl-source:sb68971781bc9", "curl-source:se2fc942f4e47", "curl-source:sc5dabc326058", "curl-source:s6c917240df15", "curl-source:se3dc8f0e6132", "openssl-source:sbf335c2f04ec", "openssl-source:sfe9f6b0435a8", "openssl-source:s15a08465b689"], "status": "REASONED", "verify": [1]},
    "verify-credential-mode": {"text": "Verify block 3 runs sudo stat -L -c %a %U %n on /root/.secrets and cloudflare.ini on the Certbot host: exit 1 for a group or other bit or a non-root owner (the group and directory rules are this guide's, stricter than Certbot's other-users warning), 0 when clean, 3 when stat fails or prints an unread form, 2 when a name it uses is readonly.", "components": ["certbot-dns-cloudflare-v230", "certbot-v230", "coreutils-stat"], "sources": ["certbot-dns-cloudflare-v230:s503c0706592a", "certbot-v230:s1cb786507980", "certbot-v230:s3136196af777", "certbot-v230:sc77f76539afc", "coreutils-stat:s49db2bb3c454"], "status": "REASONED", "verify": [3]},
    "verify-demonstration": {"text": "Verify block 1 was not demonstrated: it needs a public host name with a publicly issued certificate; a Let's Encrypt staging certificate, whose roots are not in browser or client trust stores, gives a reader the exposed state.", "components": ["le"], "sources": ["le:s82d02dd253fe"], "status": "REASONED", "verify": [1]},
    "ca-key-dates": {"text": "Windows removes ECDSA P-256 roots on 2027-02-23. From 2027-03-15 Edge, Chrome 164 and Apple refuse public chains with a P-256 CA key. A P-256 key in the site certificate does not trigger the Chrome or Apple block, and Chrome's change leaves locally trusted private CAs alone. Guide advice: replace an affected certificate before 2027-02-23.", "components": ["microsoft-roots", "ca-key-notices"], "sources": ["microsoft-roots:sf8c6fb335a9c", "ca-key-notices:s485876c8b45d", "ca-key-notices:s0f287aaba03d", "ca-key-notices:se5f2440055ec", "ca-key-notices:s95781ece9d03"], "status": "REASONED"},
    "ca-key-lets-encrypt": {"text": "Let's Encrypt's roots and intermediates have P-384 or RSA keys, so the 2027 dates for P-256 CA keys do not concern its chains.", "components": ["le"], "sources": ["le:sddb622173ca8", "le:s3967f7d052c2"], "status": "REASONED"},
    "p256-option": {"text": "NIST lists P-256 as deprecated now and disallows new signatures with it after 2027-12-31. Guide advice: use Certbot's secp256r1 option only for a client that cannot use P-384.", "components": ["nist"], "sources": ["nist:s5c28117d1be6"], "status": "REASONED"},
    "acme-key-length": {"text": "acme.sh 3.1.8 defaults to ec-384, refuses a new ec-256 key without --force, and moves an ec-256 certificate to ec-384 at renewal unless it was issued with --force or signed from the user's own CSR.", "components": ["acme"], "sources": ["acme:s202537693c3a"], "status": "REASONED"},
    "verify-ca-keys": {"text": "Verify block 4 reads each certificate that s_client -showcerts lists: exit 1 when a CA certificate has a P-256 key or a certificate carries ecdsa-with-SHA256, which public CAs make only with a P-256 key; 0 when every CA key is P-384, P-521 or RSA; 3 when the chain did not verify or a form is unread; 2 for a refused guard.", "components": ["baseline-requirements", "openssl-source", "ca-key-notices"], "sources": ["baseline-requirements:sa9898dbbd2a7", "openssl-source:s2bed2014b14b", "ca-key-notices:s0f287aaba03d"], "status": "DEMONSTRATED", "evidence": "On 1 January 2027 it ran for real with OpenSSL 3.5.5: a public site under a CA with a P-256 key gave 1, four sites without such a CA gave 0, and an expired, a self-signed and a wrong-name site gave 3.", "verify": [4]},
    "google-trust-revocation": {"text": "Google Trust Services revokes its P-256 intermediates WE1 to WE5 in the near future, on or before 2027-03-15, and asks subscribers to replace their certificates as soon as possible. Its default chain is RSA; WE6 (P-384) needs chain_attributes=ecc. Guide advice: renew now; if a service manages the certificate, ask or wait for it. Cloudflare says it finishes by 2027-01-15.", "components": ["google-trust", "ca-key-notices"], "sources": ["google-trust:sb4e3a8be76a9", "google-trust:s359087197f0a", "google-trust:s024f4a2dec20", "ca-key-notices:s136ecec649a4"], "status": "REASONED"}
  }
}
````
<!-- version-basis:end -->
