# Kubernetes: Gateway API TLS and authentication

Kubernetes runs containerized applications across a cluster of machines. This guide helps your AI assistant configure cluster exposure securely, including a Gateway API entry point that terminates TLS with automatic certificates, authentication at that entry point, no casually public Services, and a protected control plane.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/kubernetes.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against Kubernetes kubelet/kubeadm source v1.37.1, Kubernetes security and encryption documentation v1.37, Envoy Gateway v1.10.1, cert-manager Gateway support minimum 1.15, and GKE new-cluster read-only-port boundary 1.32; 1 further source is pinned to a commit and 12 carry no recorded version. Metadata reviewed 2026-09-27; documentation checked September 2026. The guide records 57 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

The cluster equivalents of this repository's rules: nothing reaches a workload except through the TLS-terminating entry point (a Gateway API `Gateway`), and no Service becomes public through a casual `type: LoadBalancer` or `NodePort`; the entry point's own Service is the only exception.

**If you run ingress-nginx today, migrate.** The Kubernetes project retired it in March 2026: per the Kubernetes Steering and Security Response Committees, "there will be no more releases for bug fixes, security patches, or any updates of any kind after the project is retired", and "choosing to remain with Ingress NGINX after its retirement leaves you and your users vulnerable to attack" (as of September 2026; statement linked in Sources). Detect it with cluster-admin permissions: `kubectl get pods --all-namespaces --selector app.kubernetes.io/name=ingress-nginx`. Any pod returned means migration is required; the `nginx.ingress.kubernetes.io/*` annotations die with the controller. Kubernetes recommends Gateway API over Ingress (whose API is now frozen) and links a migration guide from its Gateway API page. The rest of this guide sets out this repository's rules in Gateway API form.

## 1. Gateway API with a maintained implementation

Gateway API is a set of CRDs, not part of core Kubernetes; a controller you install implements them. This guide uses [Envoy Gateway](https://gateway.envoyproxy.io/): `helm install eg oci://docker.io/envoyproxy/gateway-helm --version v1.10.1 -n envoy-gateway-system --create-namespace` (the release the v1.10 Helm install page gives, checked December 2026; the default chart also installs the Gateway API CRDs, from the experimental channel). If your provider already manages the Gateway API CRDs for the cluster, as GKE can when Gateway API is enabled, that page says to confirm, against the Envoy Gateway compatibility matrix, that their version and channel are compatible with this release and the Gateway API resources you use, install only the Envoy Gateway CRDs, and run the chart with `--set crds.enabled=false`. Its subsection "Clusters with compatible provider-managed Gateway API CRDs", under "Installing CRDs separately", shows how to install only the Envoy Gateway CRDs. The page adds that the chart renders the Gateway API safe-upgrade `ValidatingAdmissionPolicy` and its binding by default and says to disable them when they are managed outside the chart, though its command shows only `--set crds.enabled=false`. If the provider's CRDs are not compatible, the page says not to mix them with a second copy from Envoy Gateway, but to install compatible Gateway API CRDs another way first and still use `--set crds.enabled=false`. When upgrading from an earlier release, the same page's upgrade section says Helm does not update the chart's CRDs, so upgrade them by hand first, the Envoy Gateway CRDs and the Gateway API CRDs (to v1.6, as this release reconciles `TCPRoute` and `UDPRoute` through the `v1` API group), and only then Envoy Gateway, which might otherwise fail to reconcile existing resources. For standard-channel users, that section says Gateway API v1.6 no longer serves `v1alpha2` on that channel, so every `TCPRoute` and `UDPRoute` manifest must move to `apiVersion: gateway.networking.k8s.io/v1` before the CRDs are upgraded, or those routes stop being served and traffic is dropped. For experimental-channel users, both `v1alpha2` and `v1` are served after the CRD upgrade, and moving to `v1` is still recommended. If the v1.6 CRDs are not installed before Envoy Gateway is upgraded, TCP and UDP routes are silently skipped until they are. The page also advises planning a storage-version migration for `TCPRoute` and `UDPRoute` before `v1alpha2` is eventually removed. On the Helm page, a separate step after the chart install applies the whole quickstart manifest, which holds the `GatewayClass` and also an example app, an `HTTPRoute` and a `Gateway` with the same name, `eg`, as this guide's. Apply only the `GatewayClass` shown below, not that manifest; the `Gateway` below refers to it by name, so apply it first and confirm that the controller accepted it:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: eg
spec:
  controllerName: gateway.envoyproxy.io/gatewayclass-controller
```

```bash
kubectl get gatewayclass eg -o jsonpath='{.status.conditions[?(@.type=="Accepted")].status}'   # True
```

Traefik's Gateway API provider (`providers.kubernetesGateway`) and Cilium (`gatewayAPI.enabled=true`, requires kube-proxy replacement) are maintained alternatives, linked in Sources. The `Gateway` is the entry point; keep its HTTP listener only for redirects and ACME challenges:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: eg
  annotations: { cert-manager.io/cluster-issuer: letsencrypt }   # section 2
spec:
  gatewayClassName: eg
  listeners:
    - { name: http, protocol: HTTP, port: 80 }
    - name: https
      protocol: HTTPS
      port: 443
      hostname: app.example.com
      tls: { mode: Terminate, certificateRefs: [{ kind: Secret, name: app-tls }] }
```

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata: { name: app }
spec:
  parentRefs: [{ name: eg, sectionName: https }]        # sectionName binds the route to one listener
  hostnames: [app.example.com]
  rules: [{ backendRefs: [{ name: app, port: 80 }] }]   # a ClusterIP Service
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata: { name: app-redirect }
spec:
  parentRefs: [{ name: eg, sectionName: http }]
  hostnames: [app.example.com]
  rules: [{ filters: [{ type: RequestRedirect, requestRedirect: { scheme: https, statusCode: 301 } }] }]
```

## 2. Automatic certificates with cert-manager

Install [cert-manager](https://cert-manager.io/docs/) with Gateway API support turned on: `--set config.gatewayAPI.enabled=true` on its Helm chart (cert-manager 1.15 and later per its docs; the Gateway API CRDs must exist before cert-manager starts, or restart its Deployment afterwards). Define an ACME issuer once, with the HTTP-01 solver pointed at the Gateway (adjust `namespace` to where the Gateway lives). The `cert-manager.io/cluster-issuer` (or `cert-manager.io/issuer`) annotation goes on the Gateway, not on routes: cert-manager creates one Certificate per Secret named in the HTTPS listeners, with `dnsNames` taken from each listener's `hostname`, issues into `app-tls`, and renews it.

```yaml
apiVersion: cert-manager.io/v1
kind: ClusterIssuer
metadata: { name: letsencrypt }
spec:
  acme:
    email: admin@example.com
    server: https://acme-v02.api.letsencrypt.org/directory
    privateKeySecretRef: { name: letsencrypt-account }
    solvers:
      - http01:
          gatewayHTTPRoute: { parentRefs: [{ name: eg, namespace: default, kind: Gateway }] }
```

## 3. Authentication at the entry point

Gateway API defines no authentication filter; each implementation adds its own. Envoy Gateway's `SecurityPolicy` attaches basic auth to a Gateway, HTTPRoute, or GRPCRoute from a Secret holding an htpasswd file. Its docs state that only SHA hashes are supported, which falls short of the bcrypt rule in [authentication.md](authentication.md): treat it as a gate over TLS with long random passwords, and keep the application's own login in place. At each of the block's two hidden prompts, paste the password alone: a multi-line paste feeds every line after the first to the next prompt or to your shell, which runs it.

```bash
# -b would take the password from the command line, where `ps` and your shell history can
# read it. Apache's own page says of it: "This option should be used with extreme care,
# since the password is clearly visible on the command line. For script use see the -i
# option." -i reads it from stdin instead. Envoy Gateway's example uses -b; this does not.
# The hidden prompts keep the password out of shell history and set +x keeps it out of set -x
# tracing. Stdin closes the argv channel only: the account owner and root can still read it in the
# subshell and htpasswd.
(
  trap - DEBUG RETURN ERR  # assumes a clean shell (CONTRIBUTING rule 7): no inherited DEBUG trap, extdebug, function or alias
  set +x +a +e
  { unset -n PASSWORD confirm && unset -v PASSWORD confirm; } 2>/dev/null ||
    { echo 'cannot clear PASSWORD or confirm in this shell; not creating the secret'; exit 2; }
  { unset -n IFS; } 2>/dev/null || { echo 'a readonly IFS is set in this shell; not creating the secret'; exit 2; }
  command -v mktemp > /dev/null || { echo 'mktemp is not on PATH; not creating the secret'; exit 2; }
  command -v htpasswd > /dev/null || { echo 'htpasswd is not on PATH; not creating the secret'; exit 2; }
  IFS= read -r -s -p 'basic auth password: ' PASSWORD < /dev/tty || { echo; echo 'password input failed; not creating the secret'; exit 3; }
  echo
  IFS= read -r -s -p 'again, to confirm: ' confirm < /dev/tty || { echo; echo 'confirmation input failed; not creating the secret'; exit 3; }
  echo
  [ -n "$PASSWORD" ] || { echo 'no password supplied; not creating the secret'; exit 2; }
  [ "$PASSWORD" = "$confirm" ] || { echo 'the two entries differ; not creating the secret'; exit 2; }
  set -o pipefail  # so a failure anywhere in a pipeline below, not only in htpasswd, fails it
  # htpasswd -c writes a file. It goes in a private directory from mktemp -d (mode 0700), not the
  # current one. The EXIT trap removes that directory when the subshell reaches its end, whatever
  # kubectl returns, or leaves through one of the `exit` lines below, and the HUP, INT and TERM
  # traps after it turn a hangup, Ctrl-C or SIGTERM into such an exit. SIGKILL leaves the directory
  # and its .htpasswd behind, as can a signal before those traps are set, and in some measured runs
  # where the shell running the block was the terminal's session leader and was itself ended by the
  # signal (run directly as the terminal's process, without job control), so its exit hung up the
  # terminal, a hangup or SIGTERM did too; if that happens, remove it from your temporary directory
  # by hand.
  set -- "$(mktemp -d)"
  [ -d "$1" ] || { echo 'cannot create a private directory; not creating the secret'; exit 3; }
  trap 'rm -rf -- "$1"' EXIT
  trap 'exit 129' HUP
  trap 'exit 130' INT
  trap 'exit 143' TERM
  printf '%s' "$PASSWORD" | htpasswd -cis "$1/.htpasswd" admin ||
    { echo 'password-file creation failed; not creating the secret'; exit 3; }
  # -i does no verification, so the block asks twice and refuses a mismatch; `-vi` below then
  # confirms the file holds that value, and the secret is created only if it does. Paste the block by
  # itself: the shell reads the whole subshell before either `read` runs. Without bracketed paste,
  # lines pasted after the closing `)` feed the two prompts instead, and the block refuses unless both
  # are identical; with bracketed paste, they run as commands once the block finishes.
  printf '%s' "$PASSWORD" | htpasswd -vi "$1/.htpasswd" admin ||
    { echo 'htpasswd could not verify the file; not creating the secret'; exit 3; }
  # Sources has no kubectl reference for the key name this gives the file in the Secret, and the
  # runs recorded below used a stub kubectl, so before Envoy Gateway uses app-basic-auth, confirm
  # that the Secret has a .htpasswd key, listing its key names only and never printing its value.
  kubectl create secret generic app-basic-auth --from-file="$1/.htpasswd"
)
```

REASONED: exit status meanings, per CONTRIBUTING.md rule 6. A block that sets its exit status uses 0 for a pass, or for an observation the block cannot classify and says so; 1 for a finding; 2 for a guard refusal; and 3 for a failed or inconclusive check. The block above sets its own status with 2 when a guard refuses, as when `mktemp` or `htpasswd` is not on PATH, and with 3 when a hidden prompt fails to read, or creating the private directory or writing or verifying the password file fails. Once its traps are set, a hangup, Ctrl-C or SIGTERM ends it with 129, 130 or 143; otherwise it ends with the status of its last command, `kubectl create secret`.

The block's runs on 2026-10-13 (UTC) used Bash 5.3.9 on a pty, a dummy password typed at the hidden prompts, stub `htpasswd` and `kubectl` executables, and logging wrappers around the real `mktemp` and `rm`. The block removed its directory in the 2026-10-13 runs after normal completion, a failed creation, a failed verification and a failed `kubectl`, and after Ctrl-C, SIGHUP or SIGTERM sent to its process group while `kubectl` waited, both pasted into an interactive shell and run as a script; SIGKILL left the directory and its `.htpasswd` behind. Those runs covered an earlier form of the block, in which a failed creation or verification exited 2 as a refusal; no demonstration was re-run on the current form, which exits 3 for those failures and for a failed hidden prompt or private directory, and refuses a missing `mktemp` or `htpasswd` with 2. On 2026-12-30 bash -n and ShellCheck 0.11.0 reported nothing on the current form. The block, when the shell running it was the terminal's session leader (run directly as the terminal's process, without job control), removed the directory after 50 Ctrl-C, 49 SIGHUP and 50 SIGTERM runs in 50 repeats, and after 20, 19 and 17 in an earlier 20 repeats of the same commands. Fifty repeats of the block without the HUP, INT and TERM traps, in the same session-leader setup, removed the directory after 50, 2 and 1. The session-leader shell was itself ended by the signal in the SIGHUP and SIGTERM runs, so its exit hung up the terminal. The dummy password reached the `htpasswd` stub only on stdin, never in any stub's argv, the `bash -x` trace or the terminal output. Stubs stood in for the cluster, so these runs do not show which key `kubectl` gives the file in the Secret.

`-s` is SHA-1, which Apache describes as "insecure by today's standards", and it is not a
choice here: Envoy Gateway's basic auth documentation says "only SHA hash algorithm is
supported for now", so `-B` for bcrypt produces a file it cannot read. Treat this credential
accordingly. It is a single shared secret protecting an entry point, it is only as strong as
its own length, and a long random value is doing all of the work. Where that is not enough,
the `oidc` block below moves the decision to an identity provider instead.

```yaml
apiVersion: gateway.envoyproxy.io/v1alpha1
kind: SecurityPolicy
metadata: { name: app-basic-auth }
spec:
  targetRefs: [{ group: gateway.networking.k8s.io, kind: HTTPRoute, name: app }]
  basicAuth: { users: { name: app-basic-auth } }
```

For SSO, the same `SecurityPolicy` takes an `oidc` block (`provider.issuer`, `clientID`, a `clientSecret` Secret, `redirectURL`) so Envoy Gateway sends users to an OpenID Connect provider; enforce MFA at that provider ([mfa.md](mfa.md), [identity-providers.md](identity-providers.md)). The portable alternative for any Gateway implementation is oauth2-proxy deployed in the cluster as the route's backend in front of the app, per [mfa.md](mfa.md). Authelia does not proxy traffic; the proxy calls its authorization endpoint, so it needs an implementation with external authorization. On Envoy Gateway the same `SecurityPolicy` takes an `extAuth.http` block whose `backendRefs` point at the Authelia Service and whose `path` is `/api/authz/ext-authz/`, per Authelia's Envoy Gateway page. Publishing through [cloudflare.md](cloudflare.md) is the other option.

## 4. Cluster posture

- Expose workloads through the Gateway only; the Service Envoy Gateway creates for it in `envoy-gateway-system` is the one `LoadBalancer` in the cluster.
- Databases stay `type: ClusterIP` (the default) and never get a route; NetworkPolicies limit which pods reach them, and their guides' TLS and auth still apply inside the cluster ([postgresql.md](postgresql.md), [mysql.md](mysql.md), [redis.md](redis.md), [mongodb.md](mongodb.md)).
- Store credentials in Secrets (or an external secrets operator), not ConfigMaps or env literals in manifests committed to git ([secrets.md](secrets.md)).
- Grant RBAC at the namespace level where possible, with RoleBindings rather than ClusterRoleBindings, and avoid wildcard permissions, which cover object types created later as well as those that exist now. Keep `cluster-admin` for where it is specifically needed, and do not add users to the `system:masters` group: its members bypass every RBAC check, and removing bindings cannot revoke that access.
- A pod that does not call the Kubernetes API does not need the ServiceAccount credentials Kubernetes mounts into it by default. Set `automountServiceAccountToken: false` on its ServiceAccount or in the Pod spec, where the Pod's value takes precedence. A workload that needs a token can still mount one; bind its ServiceAccount to a Role that holds only the permissions it uses.

## 5. The control plane is a separate exposure

Sections 1 to 4 cover how traffic reaches your workloads. None of it touches the cluster's own
management surface, and a reader can apply every one of them while the API server answers the whole
internet.

**Managed clusters start public.** AWS documents that "[b]y default, this API server endpoint is public
to the internet" for EKS. Restrict it: EKS supports private endpoint access and CIDR restrictions on the
public one, GKE calls the same control "authorized networks", and AKS calls it authorized IP ranges.
Whichever you run, the question to answer is which addresses can reach the API server, and the default
answer is everyone. GKE needs a second look, because it has two control-plane endpoints and authorized
networks only govern one. The vendor says authorized networks "provide an IP-based firewall that
controls access to the GKE control plane", and that reaching the DNS-based endpoint is a different
question entirely: "To access the control plane endpoint, you need to configure IAM roles and policies,
and authentication tokens." So a GKE reader who restricts authorized networks exactly as this section
says, and then probes the address in their kubeconfig, can still have a DNS-based endpoint answering
from anywhere, gated by IAM alone. Check both, and if you do not use the DNS-based endpoint, disable it
rather than leaving it to IAM.

**A kubeconfig may be a credential, or only a pointer to one.** A file with an embedded token, or with
a client certificate and its key, is the credential: anyone holding it has whatever it is bound to, with
no second factor. A file that names an exec credential plugin is usually not, because the plugin fetches
a fresh token when it runs, which is how EKS works with `aws eks get-token`, and copying it without the
provider credentials the plugin depends on confers nothing. Usually, not always: the exec block carries
`args` and `env`, and Kubernetes documents `env` as defining "additional environment variables to expose
to the process", so a plugin can be handed its own credentials right there in the file. Read the whole
block before you decide it is only a pointer. Open yours and find out which kind it is before you decide
how to handle it. Treat the credential-bearing kind as a secret ([secrets.md](secrets.md)), scope every
kubeconfig with RBAC, as section 4 describes, rather than handing out cluster-admin, and prefer the plugin form.

**Self-managed clusters expose more ports.** Kubernetes documents the control plane's inbound ports as
6443 for the API server, 2379 and 2380 for etcd, 10250 for the kubelet API, 10259 for the scheduler and
10257 for the controller manager. Worker nodes have their own inbound list on the same page: 10250
again for the kubelet API, 10256 for kube-proxy health, and the NodePort range 30000 to 32767 over
TCP and UDP. These are defaults, not fixtures. The same page notes that "One common
example is API server port that is sometimes switched to 443", which is the port the managed providers
serve on, so read the port out of your own kubeconfig rather than assuming 6443. Only the API server has
any business being reachable beyond the cluster, and only from addresses you list. Kubernetes states that
"By default, the API server stores plain-text representations of resources into etcd, with no at-rest
encryption", so what is on that disk is every Secret in the cluster in the clear. Reaching 2379 is not
the same as reading it, because Kubernetes' operating-etcd guide says "Once etcd is configured
correctly, only clients with valid certificates can access it"; the point is that the certificate is
the entire boundary, and there is no second one behind it. Kubernetes puts the consequence plainly:
"Access to etcd is equivalent to root permission in the cluster so ideally only the API server should
have access to it." Require client certificates on both the client and peer ports, and keep the client
listener off any public interface. Do not simply move it to the private address: kubeadm points the
API server at loopback, `127.0.0.1:2379` or `::1` depending on the address family it advertises, and
configures etcd to listen there as well as on the advertised address, so dropping the loopback
listener breaks the API server on that node. Keep whichever one your cluster configured rather than
the literal written here. Keep issuance narrow rather than absolute, because kubeadm issues an
`etcd-healthcheck-client` certificate of its own and backups need one too; the rule is that you should
be able to name every holder. A firewall rule in front of an etcd still listening on `0.0.0.0` is one
misconfiguration away from the same outcome.

**Encrypt Secrets at rest, preferably through a KMS.** The kube-apiserver's `--encryption-provider-config`
flag names "The file containing configuration for encryption providers to be used for storing secrets in
etcd". Without that flag there is no encryption at rest, and the same holds when the file lists
`identity` first, because the first provider encrypts every write and `identity` "does not encrypt stored
data and provides no additional confidentiality protection". The other providers are not equally strong.
The Kubernetes provider table rates `kms` v2 "Strongest" and `secretbox` "Strong". It rates `aescbc`
"Weak" and says it is "Not recommended due to CBC's vulnerability to padding oracle attacks". For
`aesgcm` it says the key "Must be rotated every 200,000 writes", and calls it "Not recommended for use
except when an automated key rotation scheme is implemented". Use KMS v2. Kubernetes' v1.37
documentation calls KMS v1 "deprecated (since Kubernetes v1.28) and disabled by default (since
Kubernetes v1.29)". If you cannot run a KMS plugin, `secretbox` is the next choice, though the table
notes that it "Uses relatively new encryption technologies that may not be considered acceptable in
environments that require high levels of review". Do not use `aescbc`, and use `aesgcm` only with
automated key rotation. The local `aescbc`, `aesgcm` and `secretbox` providers keep their keys in the
configuration file on the control-plane host, which "protects against an etcd compromise, but it fails
to protect against a host compromise". With KMS v2 the key encryption key stays in a remote KMS, reached
through a plugin that runs on the same hosts as the API server; for a cloud provider's plugin, follow
that provider's instructions. A minimal file for Secrets:

```yaml
apiVersion: apiserver.config.k8s.io/v1
kind: EncryptionConfiguration
resources:
  - resources:
      - secrets
    providers:
      - kms:
          apiVersion: v2
          name: myKmsPlugin                             # cannot be changed once set
          endpoint: unix:///var/run/kms-provider.sock   # your KMS plugin's socket
          timeout: 3s
      - identity: {}   # reads Secrets still stored in plain text; remove it only after checking that every Secret is encrypted
```

Use the same file on every control-plane host and restart each API server. Encryption happens on write,
so Secrets stored before the change stay in plain text until they are rewritten. As an administrator who
can read and write all Secrets, run `kubectl get secrets --all-namespaces -o json | kubectl replace -f -`.
Kubernetes says: "If an error occurs due to a conflicting write, retry the command. It is safe to run
that command more than once." Rerun it until it completes without an error. Do not remove `identity`
yet. Removing it "prevents the API server from retrieving resources that are marked as encrypted at
rest, but are actually stored in the clear", so first, in the page's words, "you must ensure that all
those resources in this cluster really are encrypted at rest. Check this before you carry on with the
next steps." Read existing Secrets straight out of etcd, as the fourth Verify block below does for its
test Secret, and confirm that each stored form starts with a `k8s:enc:` prefix and not with readable
data. Then remove the `identity` line and restart each API server in turn, which "prevents the API
server from accessing a plain-text Secret, even by accident". A local provider's file holds key
material, so if you use one, only the user who runs the kube-apiserver should be able to read that file.

**The kubelet's defaults depend on how it is configured.** At Kubernetes v1.37.1
(commit `f78e722310e50bcaca9276be22276d9e91d91308`), the legacy command-line defaults are
`--anonymous-auth=true`, `--authentication-token-webhook=false` and
`--authorization-mode=AlwaysAllow`. The v1beta1 `KubeletConfiguration` defaults instead are
`authentication.anonymous.enabled: false`, `authentication.webhook.enabled: true` and
`authorization.mode: Webhook`. These are defaults for omitted settings, not enforced policy.
An explicitly supplied command-line flag overrides the configuration file, as the pinned `--config`
help states, and drop-in files in a `--config-dir` directory override both the defaults and the `--config` file, as the pinned `--config-dir` help states. Read the configuration file, any drop-in directory and the node's actual startup arguments together. Where flags
configure these controls, set `--anonymous-auth=false`, `--authentication-token-webhook=true` and
`--authorization-mode=Webhook`. The authentication documentation in Sources explains the resulting
anonymous identity and webhook checks.

kubeadm's v1.37.1 `KubeletConfiguration` sets anonymous authentication to false, token webhook
authentication to true and authorization to `Webhook`, and leaves `readOnlyPort` at 0. Its source
warns when a user supplies different values for these controls; it preserves those overrides rather
than forcing the recommended values. A default kubeadm configuration therefore disables anonymous
access and the read-only service, but kubeadm's involvement alone does not prove a node is safe.
The separately pinned EKS AMI bootstrap cited below writes `Anonymous.Enabled: false`,
`Mode: "Webhook"` and `ReadOnlyPort: 0`; do not generalize that snapshot to every managed distribution.

**Both ports need a bind and network boundary.** The v1.37.1 default `address` is `0.0.0.0`,
with the secured API on port 10250. The read-only server takes a bind address from its caller;
that caller is outside the offline source subset, so its wiring to `address` was not verified here. The pinned `--address` help describes both `0.0.0.0` and `::` as listening on all interfaces
and IP address families. Do not interpret `0.0.0.0` as an IPv4-only restriction: IPv6 can be included
where the host supports dual-stack wildcard sockets. Bind `address` (or `--address`) to the node's
intended private address and restrict access to the control plane and other authorized cluster
clients. Check both address families. Port 10250 can expose container execution through its
debugging handlers, so authentication does not make public reachability appropriate.

**Disable the separate read-only service.** The command-line reference gives `--read-only-port`
a default of 10255; the pinned legacy-default code assigns `ports.KubeletReadOnlyPort`, which `pkg/cluster/ports/ports.go:37` sets to 10255. The v1beta1
`readOnlyPort` field defaults to 0 (disabled). Set `readOnlyPort: 0` in the configuration file or
`--read-only-port=0`, and remove any overriding startup flag that enables it. In v1.37.1 the
read-only server uses plain HTTP and installs no authentication or authorization filter.
It exposes `/pods` (pod specifications), `/stats/summary`, `/metrics`, `/metrics/cadvisor`,
`/metrics/resource`, `/metrics/probes` and health checks. This version has no `/spec` handler;
do not rely on historical endpoint lists. Securing 10250 does not secure 10255.

GKE's cited documentation says the read-only port is disabled by default in **new clusters running
1.32 or later**. That is not proof that every older cluster still has it enabled, or that an upgraded
cluster has it disabled. Check the provider's effective node configuration. The provider citations
are retained context; this offline source audit did not recheck their current contents.

## Verify

REASONED: following block; workload exposure and Gateway TLS/authentication, per the guide's cited Envoy Gateway tasks, secure gateways and TLS listener, and Kubernetes ports and protocols. No Kubernetes cluster or external probe hosts are available; local listeners and isolated network namespaces are denied. bash -n and ShellCheck 0.11.0 exited 0 without diagnostics on an earlier form of this block, which also held the API reachability check and the node scans, before its app checks took the host on a guarded `set --` line. The form before this change runs every part in one subshell and classifies the redirect, the request without credentials and the credentialed positive control, and it lowercased the app host and the redirect line with `tr` before refusing a reserved name and comparing the redirect. On that form, bash -n exited 0 and stub runs with kubectl and curl stubbed gave the statuses its comments describe; the project's gate suite runs ShellCheck 0.11.0 over every block, and no live demonstration was re-run. The current form refuses a reserved name, and compares the redirect's Location with the host, under bash's `nocasematch` option instead of through `tr`, and its app-check part refuses with 2, saying the block needs bash, when `shopt` fails, as it does in dash. That form, before the bash and tool checks were added, is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes and by kubectl and curl stub runs on 2026-11-01 with no network. In bash, that part refused `example.com`, `EXAMPLE.NET`, `App.Example.COM`, `api.EXAMPLE.org` and seven other reserved spellings with 2 and no curl call, also with `tr` absent from PATH or failing and under an inherited `nocasematch`, `readonly`, `declare -i` or `set -e`, and a host name outside the reserved names reached its probes. In those runs a 301 to the host in another letter case, with or without `:443`, passed the redirect check, also with `tr` absent or failing, and a 301 to another host was inconclusive. That part compares the redirect's Location with the host in a nested subshell that unsets LC_ALL and sets LC_ALL=C, because `nocasematch` folds case through the locale and a Turkish or Azerbaijani locale does not fold `I` to `i`; the C locale folds A to Z only, so the Location matches the host in any letter case in every locale, and a non-ASCII letter must match exactly. Its `grep -i` for the basic-auth challenge runs as `LC_ALL=C grep -i` for the same reason, so it does not miss an all-capital `WWW-AUTHENTICATE` header in a Turkish locale. Its requests, listing and other matches keep your locale, which curl uses to convert a non-ASCII host name. If LC_ALL is read-only, that part exits 2 before any request: in the current form its non-ASCII refusal stops it first, saying it could not switch to the C locale, so the read-only message and the `unset` attempt are not reached. In stub runs on 2026-11-01 without the LC_ALL lines, LC_ALL=tr_TR.UTF-8 or LANG=tr_TR.UTF-8 made a 301 from `WIKI.ACME.TEST` to `https://wiki.acme.test/`, or from `wiki.acme.test` to `https://WIKI.ACME.TEST:443/`, inconclusive with 3, and let a credentialed answer carrying `WWW-AUTHENTICATE: Basic` pass the positive control. With them, both 301s passed and that answer was inconclusive under C, C.UTF-8 and both Turkish settings, also under an inherited `nocasematch`, `set -a` or `set -e`, a 301 to another host stayed inconclusive, and a read-only LC_ALL gave 2 and its message with no curl call. With real curl pointed at a missing Unix socket, so that nothing was looked up or connected, a non-ASCII host name reached curl's connect step in the form before its non-ASCII refusal, with a UTF-8 locale set in LC_ALL, in LANG or in both, also under `set -a`, as before this change. Under dash, that part refused every host name with 2 and the bash message before its probes, and the whole block exited 3, because dash reads the first part's `$'\n'` differently and that part reported an inconclusive result. The block now checks for bash, kubectl, grep and curl before its first kubectl call. In stub runs on 2026-11-29 of the form before its non-ASCII refusal, with kubectl and curl stubbed and no network, it exited 2 with the bash message and no kubectl call under dash and `dash -e`, where the form without those checks exited 3 after its kubectl calls. With kubectl, grep or curl absent from PATH and a substituted host, it exited 2 naming that tool, where that form ran on and exited 3. In bash with every tool present, both forms exited 3, since the stub's 401 is not a redirect, and both refused the unsubstituted host with 2. The current form's app-check part also refuses a host name that holds a non-ASCII character with status 2 before its requests; no run of it is recorded here. Five YAML blocks parsed. Live exposed and fixed outcomes described below remain unobserved. **REASONED, not demonstrated:** the live checks below need a cluster, which is unavailable;
the authoring host forbids opening listeners without an isolated network namespace, and has none.
The existing commands state the expected workload and API outcomes: exposed endpoints answer
untrusted sources, while fixed workloads use the authenticated Gateway. The node-scan and kubelet
expectations, with their sources, are stated after the node-scan block, in the marker for that block.

```bash
# Run this where kubectl reaches the cluster. Every part runs in one subshell and the block exits once:
# 1 for a finding, 3 for a failed command or an inconclusive result, 2 if the shell is not bash, if kubectl, grep
# or curl is missing, or if the app checks refused their input, and 0 otherwise.
(                                       # the whole block in one subshell, so one exit status covers every part of it
  set +e                                # errexit off here, so a part that ends nonzero is folded into the status below instead of ending the block
  (shopt -u nocasematch) || { echo "this block needs bash; run it in bash; not probing"; exit 2; }   # checked before kubectl runs, because other shells read the $'\n' lines below differently; the check runs in its own subshell, so the nocasematch setting stays as your shell left it
  command -v kubectl > /dev/null || { echo "kubectl not found; not probing"; exit 2; }
  command -v grep > /dev/null || { echo "grep not found; not probing"; exit 2; }
  command -v curl > /dev/null || { echo "curl not found; not probing"; exit 2; }
  set -- 0                              # the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 2 (a part refused its input), which outranks 0
  set -- "$1" "$(if kubectl get svc -A; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "${2%$'\n'*}" "${2##*$'\n'}"   # status, the Service list, then kubectl's exit status
  if printf '%s' "$2" | grep -E 'NodePort|LoadBalancer'; then :; else   # only the Gateway's Service
    case "$?" in 1) ;; *) echo "grep could not read the Service list; inconclusive"; [ "$1" = 1 ] || set -- 3 "$2" "$3" ;; esac
  fi
  [ "$3" = 0 ] || { echo "kubectl get svc exit $3; inconclusive"; [ "$1" = 1 ] || set -- 3 "$2" "$3"; }
  kubectl get gateway/eg -o jsonpath='{.status.addresses[0].value}' ||   # the public address; DNS points here
    { echo "kubectl get gateway exit $?; inconclusive"; [ "$1" = 1 ] || set -- 3; }
  kubectl get certificate -A ||                                          # Ready=True
    { echo "kubectl get certificate exit $?; inconclusive"; [ "$1" = 1 ] || set -- 3; }
  # The node scans in the third Verify block, two blocks below, need every node's public addresses, worker nodes included.
  kubectl get nodes -o wide ||       # control-plane nodes and workers alike, but see below
    { echo "kubectl get nodes exit $?; inconclusive"; [ "$1" = 1 ] || set -- 3; }
  kubectl get nodes -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.status.addresses[*].address}{"\n"}{end}' ||
    { echo "kubectl get nodes exit $?; inconclusive"; [ "$1" = 1 ] || set -- 3; }
                                     # -o wide prints only the FIRST external address per node
  # App checks, run directly with client proxies disabled (--noproxy '*' on every request).
  (                                     # a subshell, so your own script arguments are untouched
    set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_APP_HOST'   # the public host name your Gateway listener and HTTPRoute serve, no scheme, user name, port, path, query, fragment, percent sign or trailing dot: replace inside the quotes, keeping them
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
    ( unset -v LC_ALL ) 2>/dev/null || { echo "LC_ALL is read-only in this shell, so the redirect's Location cannot be compared with your host name; not probing"; exit 2; }   # unset only in a subshell of its own, so every command in this part keeps your locale
    set -- "$1" 0                       # the 2nd value is this part's status so far, ranked as above
    set -- "$1" "$2" "$(if curl -q -g --noproxy '*' -sI -w 'http=%{http_code} location=%{redirect_url}\n' "http://$1/"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "$1" "$2" "${3##*$'\n'}" "${3%$'\n'*}"   # curl's exit status, then the headers and the http= line
    printf '%s' "$4"                    # 301 with Location: https:// and your host name
    set -- "$1" "$2" "$3" "${4%$'\n'}"
    set -- "$1" "$2" "$3" "${4##*$'\n'}"
    (                                   # a nested subshell, so only this comparison runs in the C locale and every other command keeps your locale
      { unset -v LC_ALL; } 2>/dev/null || exit 4
      LC_ALL=C   # nocasematch folds case by locale, and the C locale folds A to Z only, as host names need
      shopt -s nocasematch || exit 5   # the Location's scheme and host name ignore letter case, so this case matches them in any case through a bash option, not an outside command that could fail
      case "$3:$4" in
        "0:http=301 location=https://$1/"*|"0:http=301 location=https://$1:443/"*) exit 0 ;;
        0:*) exit 6 ;;
      esac
      exit 7
    )
    case "$?" in                        # the comparison's result; the messages are printed out here, in your locale
      0) ;;
      4) echo "LC_ALL is read-only in this shell, so the redirect's Location cannot be compared with your host name; not probing"; exit 2 ;;
      5) echo "this block needs bash; run it in bash; not probing"; exit 2 ;;
      6) echo "the plain HTTP request did not get a 301 to https://$1/; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
      7) echo "curl exit $3: the plain HTTP request failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
      *) echo "the redirect comparison did not finish; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
    esac
    set -- "$1" "$2" "$(if curl -q -g --noproxy '*' -sS -o /dev/null -w 'http=%{http_code}\n' "https://$1/"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "$1" "$2" "${3##*$'\n'}" "${3%%$'\n'*}"  # curl's exit status, then the http= line
    printf '%s\n' "$4"                  # no credentials: 401 where basic auth is set
    case "$3:$4" in
      0:http=401) ;;
      0:http=2??) echo "FINDING: / answered without credentials, so the gateway's basic auth does not cover it"; set -- "$1" 1 ;;
      0:*) echo "the request without credentials got neither the 401 pass nor a 2xx finding; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
      *) echo "curl exit $3: the request without credentials failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;;
    esac
    # Positive control: confirm the SecurityPolicy attached, and that a valid basic-auth credential (from a
    # mode-0600 ~/.netrc-style file, never argv) is ACCEPTED by the gateway, so it reaches the app rather than
    # drawing the gateway's basic-auth 401. The app's own login may then answer, so the test is that you NO
    # LONGER get the gateway's 401 with `WWW-Authenticate: Basic`, not that `/` returns 2xx.
    kubectl get securitypolicy app-basic-auth -o yaml ||   # an Accepted "True" condition under .status.ancestors (PolicyStatus)
      { echo "kubectl get securitypolicy exit $?; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3; }
    if [ -r "$HOME/.secureconfig-app.netrc" ]; then
      set -- "$1" "$2" "$(if curl -q -g --noproxy '*' -sS --netrc-file "$HOME/.secureconfig-app.netrc" -D - -o /dev/null "https://$1/"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
      set -- "$1" "$2" "${3##*$'\n'}" "${3%$'\n'*}"   # curl's exit status, then the response headers
      printf '%s\n' "$4"
      if [ "$3" != 0 ]; then
        echo "curl exit $3: the credentialed request failed, so the positive control failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3
      elif printf '%s\n' "$4" | LC_ALL=C grep -i '^www-authenticate: *basic' > /dev/null; then   # LC_ALL=C for grep alone, so -i folds A to Z only, in every locale
        echo "the gateway's basic-auth challenge answered the credentialed request, so the positive control failed; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3
      else
        case "$?" in 1) ;; *) echo "grep could not read the response headers; inconclusive"; [ "$2" = 1 ] || set -- "$1" 3 ;; esac
      fi
    else                                # a guard: the positive control needs its credential file
      echo "no readable ~/.secureconfig-app.netrc for the positive control: create it, mode 0600, with a valid credential; not probing with it"
      case "$2" in 0) set -- "$1" 2 ;; esac
    fi
    exit "$2"
  )
  case "$?:$1" in 0:*) ;; 1:*) set -- 1 ;; 2:0) set -- 2 ;; 2:*|*:1) ;; *) set -- 3 ;; esac   # fold that part's status into the block's, ranked as above
  echo "block exit $1; the Service, Gateway, Certificate, node and SecurityPolicy listings and the response headers are not classified, so read them against the comments above"
  exit "$1"
)
```

REASONED: following block; API targeting and access, per the guide's cited Kubernetes ports and protocols, Amazon EKS cluster endpoint access and curl exit codes. No Kubernetes cluster or external probe hosts are available. ShellCheck 0.11.0 and bash -n exited 0 without diagnostics on the earlier single Verify block that held this check. Both tools also exited 0 without diagnostics on an intermediate form whose check read HOST, PORT and URL with `read` and its field separator fixed to a space; stub runs of that form under `bash -u -c`, with the parser, nc and curl stubbed, reached both probes with the parsed URL for a normal parse and with `IFS=:` set beforehand. The same runs reached neither probe for a failed parse, a parser output without its URL field, a readonly `HOST`, `PORT`, `URL`, `PARSED` or `IFS=:`, or an integer `PARSED` after a failed parse; an integer `PARSED` given a parsed endpoint ended that shell with an arithmetic error before either probe. Fed on standard input to `bash -u -s`, the integer and readonly `PARSED` cases with a parsed endpoint abandoned the check, reached neither probe and let the next line run. A later stub run of that intermediate form with `readonly IFS=t` set beforehand reached both probes with mis-split fields, curl receiving ` 443 https://api.test/version`. Both tools exited 0 without diagnostics on the form that followed, whose check splits the parsed endpoint by parameter expansion rather than `read` and needs a non-empty HOST, an all-digit PORT, a URL that starts with https:// or http:// and holds no space, and the three fields to rejoin to the parsed line. Stub runs of that form under `bash -u -c`, with the parser, nc and curl stubbed, reached both probes with host api.test, port 443 and URL https://api.test/version for a normal parse, with `IFS=:` set beforehand and with `readonly IFS=t` set beforehand. The same runs printed the failure message and reached neither probe for a failed parse, a parser output without its URL field, a nonnumeric port and an integer `PARSED` after a failed parse; a readonly `URL` or `PARSED` abandoned the check with an error, reached neither probe and let the next line run. An integer `HOST` given a single-label name, and an integer `PARSED` given a parsed endpoint, each ended that shell with an unbound-variable or arithmetic error before either probe; under `bash +u -c` the integer `HOST` case printed the failure message instead, and fed to `bash -u -s` the integer and readonly `PARSED` cases abandoned the check and let the next line run. All of these runs covered forms whose check ran at top level, where its parse-failure arm ended with status 0, and none covered the later form that ran the check in a subshell whose parse-failure arm exited 3. The current form runs the whole block in one subshell, holds the endpoint in positional parameters instead of named variables, refuses with status 2 when the kubeconfig cannot be read or parsed, and classifies the nc and curl results. On that form, before its parser gained `python3 -I`, bash -n exited 0, and stub runs with kubectl, nc and curl stubbed and the real parser gave the statuses its comments describe; the project's gate suite runs ShellCheck 0.11.0 over every block, and no live demonstration was re-run. The embedded endpoint parser printed expected host, port and URL for five valid cases, rejected empty input with cannot parse an API server out of: and rejected a nonnumeric port with ValueError. The parser now runs as `python3 -I`, so Python does not import a module from your working directory. Its program is unchanged, and the runs recorded above covered the form before this change. The user entry is now read in its own kubectl call, as a range over the users, so a context with no user entry counts as no client certificate while a failed server, cluster or user read still exits 2. Stub runs of that form, with kubectl, nc and curl stubbed and the real parser, reached both probes on port 443 with a cluster CA and on port 80 without one for a schemeless server whose context had no user entry, and exited 2 when the server, cluster or user read failed; bash -n and ShellCheck 0.11.0 exited 0 on it. That stubbed kubectl assumed a range over an empty users list prints nothing and succeeds, which real kubectl was not run to confirm. Live reachability outcomes described below remain unobserved.

```bash
# The API server endpoint, taken WHOLE. Do not rebuild it with :6443. Managed providers
# serve the API on 443, and a probe of 6443 times out against a cluster that is answering
# the internet on 443, which reads as a pass.
# From a machine OUTSIDE any allowed range, against a cluster you are authorized to test.
# This step needs python3 and nc on the machine you run it from, neither of which the
# cluster provides for you. The node scans in the next block also need nmap there.
# Run this block in a fresh shell: a function or alias named like a command it calls runs
# in place of that command.
(                                                   # the whole block in one subshell, so an exit or an error below ends only this check
  set +e                                            # errexit off here, so a probe that fails is classified below instead of ending the block
  if command -v python3 > /dev/null && command -v nc > /dev/null; then :; else
    echo "this check needs python3 and nc on the machine you run it from; not probing"
    exit 2
  fi
  set -- "$(if kubectl config view --minify -o jsonpath='{.clusters[0].cluster.server}'; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  # Whether a schemeless server means HTTP or HTTPS is decided by the TLS settings in the
  # same kubeconfig, on the cluster entry and the user entry both, so read those rather
  # than guessing.
  set -- "$1" "$(if kubectl config view --minify -o jsonpath='{.clusters[0].cluster.certificate-authority}{.clusters[0].cluster.certificate-authority-data}{.clusters[0].cluster.insecure-skip-tls-verify}'; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  # The user entry is read on its own, as a range over the users, so a context with no user
  # entry prints nothing and counts as an empty user, as it carries no client certificate.
  # A failed server, cluster or user read still stops the check below.
  set -- "$1" "$2" "$(if kubectl config view --minify -o jsonpath='{range .users[*]}{.user.client-certificate}{.user.client-certificate-data}{end}'; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  case "${1##*$'\n'}:${2##*$'\n'}:${3##*$'\n'}" in
    0:0:0) set -- "${1%$'\n'*}" "${2%$'\n'*}${3%$'\n'*}" ;;     # the server, then the cluster and user TLS settings
    *) echo "kubectl config view could not read the API server or its TLS settings from your kubeconfig; not probing"; exit 2 ;;
  esac

  # Neutralize the proxy settings, all of them. curl reads ALL_PROXY and all_proxy as well as
  # the per-scheme variables, and it reads ~/.curlrc, which can also turn verification off.
  unset HTTP_PROXY HTTPS_PROXY http_proxy https_proxy ALL_PROXY all_proxy NO_PROXY no_proxy ||
    { echo "cannot clear the proxy variables in this shell; not probing"; exit 2; }

  # First at the TCP layer, because this is the only part with a clean answer. Did anything
  # accept a connection?
  parse_api_server() {   # a function, not a multiline $(...), so the guard checker keeps its scope tracking for this block
    python3 -I - "$1" "$2" <<'PY'
import sys, urllib.parse
raw, tls = sys.argv[1].strip(), sys.argv[2].strip()
if "://" not in raw:
    # Kubernetes starts at http:// and moves to https:// only when the config carries a
    # CA or insecure-skip-tls-verify on the cluster entry, or a client certificate on the
    # user entry. Guessing https here sent the probe to 443 against a cluster the client
    # would reach on 80.
    raw = ("https://" if tls else "http://") + raw
p = urllib.parse.urlsplit(raw)
if not p.hostname:
    sys.exit("cannot parse an API server out of: " + sys.argv[1])
print(p.hostname, p.port or (80 if p.scheme == "http" else 443),
      p.scheme + "://" + p.netloc)
PY
  }
  # Parsed with python3 rather than cut with sed. A bracketed IPv6 address breaks on the
  # colons, and the failure looks exactly like the clean drop you were hoping for.
  # A bare host with no scheme is also legal in a kubeconfig, and the scheme it implies depends
  # on the TLS settings beside it rather than on a convention, so those are read and the URL the
  # probe uses is the normalized one. Getting that wrong sends both layers of this check at a
  # port the cluster was never using, where a refusal proves nothing.
  # "succeeded" means something is listening and reachable from here, whatever it does next.

  # Both probes run only when the parse succeeded and parameter expansion, not `read`, split its
  # output into a non-empty host, an all-digit port and a URL that starts with https:// or http://
  # and holds no space, and only when those three fields rejoin to exactly the parsed line, so a
  # failure skips both and curl never reaches an empty URL. The fields stay in positional
  # parameters, so no variable inherited from your shell can alter them.
  set -- "$(if parse_api_server "$1" "$2"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "${1##*$'\n'}" "${1%$'\n'*}"                # the parser's exit status, then its output
  set -- "$1" "${2%$'\n'}"                           # the status, then the parsed line
  set -- "$1" "$2" "${2%% *}" "${2#* }"              # the status, the parsed line, the host, then the port and URL
  set -- "$1" "$2" "$3" "${4%% *}" "${4#* }"         # the status, the parsed line, the host, the port, the URL
  if [ "$1" = 0 ] && [ "$3 $4 $5" = "$2" ] && [ -n "$3" ] && [ -n "${4##*[!0123456789]*}" ] &&
     case $5 in *' '*) false ;; https://?*|http://?*) true ;; *) false ;; esac; then
    set -- "$3" "$4" "$5"                            # the host, the port, the URL
  else
    echo "could not parse the API server endpoint into a host, a numeric port and an http or https URL; skipping both probes" >&2
    exit 2
  fi
  echo "$3"
  # guard-conventions: allow probe of the API server endpoint read from your own kubeconfig; no reader-substituted placeholder in this probe's argv
  if nc -vz -w 3 "$1" "$2"; then set -- "$1" "$2" "$3" 0; else set -- "$1" "$2" "$3" "$?"; fi   # the 4th value is nc's exit status

  # Then at the HTTP layer, with verification left ON, under the same check as the TCP probe.
  # guard-conventions: allow probe of the API server endpoint read from your own kubeconfig; no reader-substituted placeholder in this probe's argv
  set -- "$1" "$2" "$3" "$4" "$(if curl -q -g --noproxy '*' -sS -o /dev/null --connect-timeout 3 -m 10 -w '%{http_code} time_connect=%{time_connect}\n' "$3/version"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "$3" "$4" "${5##*$'\n'}" "${5%%$'\n'*}"   # nc's exit status, curl's exit status, then the HTTP code and time_connect
  printf '%s\n' "$6"; echo "curl exit $5"
  # Exit 0 with ANY status, 200, 401, 403 and 404 alike, means it answered.
  # So does exit 60: curl reached a TLS peer, received a certificate and refused to trust it.
  # That is not necessarily a completed handshake, and it does not need to be: something on
  # that address answered in TLS, and the 000 printed beside it is not a pass.
  # Exit 7 is "failed to connect", which is the outcome you want. Exit 28 is a TIMEOUT and it
  # is NOT clean evidence either way: a dropped packet and an endpoint that accepted the
  # connection and then stalled both produce it. If you get 28, the time_connect printed beside
  # the HTTP code tells you which one you had: it stays 0.000000 only when no connection
  # completed, so a 28 passes only then, and only when nc did not connect either.
  # Any other exit is neither, and two are worth naming.
  # Exit 6 is a name that did not resolve. Do not read that as proof of a private cluster:
  # EKS documents that a private-only endpoint is still "resolved by public DNS servers to a
  # private IP address from the VPC", so a correctly private cluster usually resolves fine
  # and simply refuses the connection. Exit 6 means your resolver had no answer, which is
  # worth understanding before you call it anything.
  # And a TLS-intercepting middlebox on your own network answers every outbound 443 with its own
  # certificate, so it prints exit 60 whether or not the cluster is reachable. Exit 60 means
  # SOMETHING answered, and on a network like that it may not be the thing you aimed at; the
  # unset above defeats a configured proxy and nothing defeats a transparent one except
  # testing from somewhere else.
  case "$4:$5:$6" in
    0:*) echo "FINDING: nc connected to port $2, so something accepts TCP connections there from this host"; set -- 1 ;;
    *:0:*|*:60:*) echo "FINDING: curl exit $5, so something answered at $3 from this host"; set -- 1 ;;
    *:7:*|*:28:*' time_connect=0.000000') echo "nc did not connect and curl exit $5: nothing accepted a connection from this host"; set -- 0 ;;
    *:28:*) echo "curl exit 28 after a connection completed (time_connect above is not 0.000000), so something accepted the connection and then stalled; inconclusive"; set -- 3 ;;
    *:6:*) echo "curl exit 6: the name did not resolve, which is not proof of a private cluster; inconclusive"; set -- 3 ;;
    *) echo "curl exit $5 is neither an answer nor a refused or dropped connection; inconclusive"; set -- 3 ;;
  esac
  echo "block exit $1; a 0 says only that this host, at this moment, over this address family, could not reach the endpoint, so read the paragraphs below before you rely on it"
  exit "$1"
)
```

```bash
# Scan the control-plane nodes FIRST, because a worker shows 6443 and 2379 closed while
# the control-plane host serves both, and a scan of a worker alone therefore passes on an
# exposed control plane. Then scan every node that has a public address, worker nodes
# included: 10250 and 10256 are worker ports, 10250 runs commands in containers, and a
# kubeadm or k3s cluster built on cloud instances commonly gives every node a public
# address. A managed cluster hides the control-plane nodes from you, but not its workers,
# and the kubectl get nodes lines in the first Verify block tell you which nodes have a
# public address. Scan the ones that do.
# Paste the whole block once per node, with its IPv4 address and its IPv6 address, or NONE for a
# node with no IPv6 address, substituted inside the quotes. A scan that names no host, or a name
# that failed to resolve, scanned nothing and is inconclusive, never closed.
(                                       # a subshell, so your own script arguments are untouched
  set +e                                # errexit off here, so a scan that fails is classified below instead of ending the block
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_ONE_NODE_ADDRESS' 'REPLACE_WITH_ITS_IPV6_ADDRESS_OR_NONE'   # one public address of the node, then the same node's IPv6 address or NONE: replace inside the quotes, keeping them
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
  shift
  [ "$#" -eq 2 ] || { echo "the set -- line needs exactly 2 values; not probing"; exit 2; }
  case "$(LC_ALL=C; case "$1" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the address holds a non-ASCII character: give an ASCII IP address or the host's punycode (xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$(LC_ALL=C; case "$2" in *[![:print:][:cntrl:]]*) printf n ;; *) test "$LC_ALL" = C && printf a ;; esac)" in   # in the C locale every byte above 127 is outside these two classes, whatever your locale
    a) ;;
    n) echo "the address holds a non-ASCII character: give an ASCII IP address or the host's punycode (xn--) form; not probing"; exit 2 ;;
    *) echo "could not switch to the C locale; not probing"; exit 2 ;;
  esac
  case "$1" in
    ""|*REPLACE_WITH_*|-*|*[[:space:][:cntrl:]]*) echo "substitute one public address of the node inside the quotes on the set -- line above; not probing"; exit 2 ;;
  esac
  case "$2" in
    ""|*REPLACE_WITH_*|-*|*[[:space:][:cntrl:]]*) echo "substitute the node's IPv6 address, or NONE if it has none, inside the quotes on the set -- line above; not probing"; exit 2 ;;
  esac
  set -- "$1" "$2" 0                    # the 3rd value is the block's status so far: 1 (a finding) outranks 3 (inconclusive), which outranks 0
  # From outside, every listed port should be closed or filtered: 10250 runs commands in
  # containers, and 2379 is the whole of etcd.
  set -- "$1" "$2" "$3" "$(if nmap -Pn -p 6443,2379,2380,10250,10255,10256,10257,10259 "$1"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  set -- "$1" "$2" "$3" "${4##*$'\n'}" "${4%$'\n'*}"   # nmap's exit status, then its report
  printf '%s\n' "$5"
  if [ "$4" != 0 ]; then
    echo "nmap exit $4: the IPv4 scan failed; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3
  elif printf '%s\n' "$5" | grep -E '^[0123456789]+/tcp +open( |$)' > /dev/null; then
    echo "FINDING: a listed port is open on $1 from this host"; set -- "$1" "$2" 1
  else
    case "$?:$5" in
      1:*'Nmap done: 1 IP address (1 host up)'*) ;;
      1:*) echo "the IPv4 scan named no host or the name did not resolve, so it scanned nothing; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
      *) echo "grep could not read the IPv4 scan report; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
    esac
  fi
  if [ "$2" != NONE ]; then             # the same scan over IPv6
    set -- "$1" "$2" "$3" "$(if nmap -6 -Pn -p 6443,2379,2380,10250,10255,10256,10257,10259 "$2"; then printf '\n0'; else printf '\n%s' "$?"; fi)"
    set -- "$1" "$2" "$3" "${4##*$'\n'}" "${4%$'\n'*}"   # nmap's exit status, then its report
    printf '%s\n' "$5"
    if [ "$4" != 0 ]; then
      echo "nmap exit $4: the IPv6 scan failed; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3
    elif printf '%s\n' "$5" | grep -E '^[0123456789]+/tcp +open( |$)' > /dev/null; then
      echo "FINDING: a listed port is open on $2 from this host"; set -- "$1" "$2" 1
    else
      case "$?:$5" in
        1:*'Nmap done: 1 IP address (1 host up)'*) ;;
        1:*) echo "the IPv6 scan named no host or the name did not resolve, so it scanned nothing; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
        *) echo "grep could not read the IPv6 scan report; inconclusive"; [ "$3" = 1 ] || set -- "$1" "$2" 3 ;;
      esac
    fi
  else
    echo "IPv6 not scanned: NONE was given for this node's IPv6 address"
  fi
  echo "block exit $3; a 0 says only that every listed port was closed or filtered from this host, so keep the authorized positive control described below"
  exit "$3"
)
```

REASONED: preceding block; node, kubelet and etcd scans with complete address coverage (the Gateway, service and node inventory, TLS/authentication and API reachability checks sit in the two blocks before it), per the guide's cited Kubernetes ports and protocols; Kubernetes, operating etcd clusters; Kubernetes v1.37.1 server; Kubernetes v1.37.1 source, v1beta1 defaults; and Nmap host discovery. No cluster, node inventory or external probe hosts are available. bash -n and ShellCheck 0.11.0 exited 0 without diagnostics on the earlier single block, before these node scans were split out and guarded. On the form before its non-ASCII refusals, which takes the node's IPv4 address and its IPv6 address or NONE on one guarded `set --` line and classifies the scan report, bash -n exited 0 and stub runs with nmap stubbed gave the statuses its comments describe; the project's gate suite runs ShellCheck 0.11.0 over every block. The current form also refuses an address that holds a non-ASCII character with status 2 before any scan; no run of it is recorded here. No live scan ran: exposed endpoints answer untrusted sources; in the fixed state, restricted infrastructure stays reachable only from allowed sources, across all listed hosts and address families.
For the node scans, an exposed kubelet is expected to show 10250 open and, when enabled, 10255 open;
after private binding and network restrictions, neither should be reachable from an untrusted network,
while an authorized cluster client must still reach 10250. With `readOnlyPort: 0`, 10255 should have
no kubelet listener even from that authorized client. Check every configured address family and retain
an authorized positive control so an unavailable node is not mistaken for successful isolation. The
pinned listener/default sources below support these expectations; no live result is claimed.
One name is not one address and one node is not the cluster. Repeat the scan for every node that has a
public address, worker nodes included, and every address each one answers on, in both families: a host
filtered on IPv4 while it answers on IPv6 passes every check above and is still reachable. The
`kubectl get svc` line catches NodePort Services that exist, but nothing here probes the 30000 to 32767
NodePort range itself, over TCP or UDP, so scan that too if you run self-managed nodes with
public addresses. And a cluster whose etcd runs on its own machines has hosts that `kubectl get nodes`
never lists, because they carry no kubelet; take their client and peer addresses from wherever you
configured them and scan those too.

REASONED: multi-vantage corroboration and effective provider ranges, per the guide's cited Amazon EKS cluster endpoint access, GKE control plane network isolation, including how authorized networks work and AKS API server authorized IP ranges. No cluster configuration or separate probe networks are available. Related shell checks exited 0 without diagnostics on earlier forms of the Verify blocks above, in which the API-server check ran at top level. The second Verify block, the API reachability check, now runs that check in one subshell; bash -n and stub runs covered that form, as the marker before that block records, and no live demonstration was re-run. The endpoint parser, which that change left unchanged, produced the expected host, port and URL for five valid fixtures and rejected two invalid inputs. No live reachability was observed: exposed configuration admits an untrusted source; fixed configuration restricts every intended boundary while an allowed control still works. A failed probe alone remains inconclusive. Be clear about what a pass here is worth. It says that this host, at this moment, over this address
family, could not reach that endpoint. It does not say the cluster is restricted, because your own
egress, a stale kubeconfig context, a resolver, a tunnel that is down, or a transient failure at the far
end all produce the same result, and because an allowlist that admits one network you forgot about is
still an allowlist that admits it. Run it from more than one place before you believe it, and read the
allowed ranges out of the provider's own configuration rather than inferring them from a probe.

REASONED: following block; Secrets encryption at rest in etcd and the strength of the provider that stored it, per the guide's cited Kubernetes encrypting confidential data at rest, using a KMS provider for data encryption and kube-apiserver reference (Kubernetes v1.37 documentation). No Kubernetes cluster, control-plane host or etcd is available. On the form shown, bash -n and ShellCheck 0.11.0 exited 0 without diagnostics. Then 19 stub runs on 2026-11-29 under Bash 5.3.9, with kubectl and etcdctl stubbed and the stub kubectl refusing to create a Secret that already existed, gave the statuses its comments describe. They gave 0 for a `k8s:enc:kms:v2:` or `k8s:enc:secretbox:v1:` prefix, 0 with a printed warning for `k8s:enc:aesgcm:v1:` and `k8s:enc:kms:v1:`, 1 for `k8s:enc:aescbc:v1:` and for stored output holding the readable `mydata`. They gave 3 for an unrecognized `k8s:enc:` prefix, empty output, a failing etcdctl, a failing create, an existing Secret of the same name, a failing delete after a pass, three Ctrl-C interrupts during the create and one during the etcdctl read, and 2 with kubectl or etcdctl absent from PATH. A failing delete after a finding kept status 1. Only the runs whose own create had succeeded ran the delete. The existing Secret was left unchanged, with and without an interrupt, and an interrupt after the stub create had taken effect left that Secret in place and printed a note to delete it by hand. The same 19 cases on the block's previous form, which set its delete trap before the create, deleted the existing Secret, with and without an interrupt. Bash warned of an ignored null byte on the stubbed binary output, and the checks still classified it. No live run was made. In the exposed state the stored Secret holds the readable value, since by default the API server stores plain-text representations of resources in etcd, or carries the `k8s:enc:aescbc:v1:` prefix of a provider the Kubernetes table rates "Weak"; in the fixed state its stored form is "prefixed with k8s:enc:kms:v2: for KMS v2". The `aescbc`, `kms` v1 and `kms` v2 prefixes are quoted from the cited pages; the `secretbox` and `aesgcm` prefixes follow the same documented pattern and are not quoted there, so a different real prefix would exit 3, not 0. The block tests only the API server that handled its create, so it cannot detect another control-plane host that does not encrypt unless you also compare each host's `--encryption-provider-config` file. It writes one new Secret only, so it does not show that Secrets written before encryption were rewritten as section 5 describes.

```bash
# Run this on a control-plane host where kubectl reaches the cluster and etcdctl reaches etcd. The
# certificate paths and the /registry prefix are kubeadm's and the API server's defaults, as in the
# Kubernetes example; adjust them to your cluster. Run it in a fresh shell. It creates a throwaway
# Secret, reads its stored form straight out of etcd, and deletes that Secret again on every exit,
# Ctrl-C included, once its own kubectl create has succeeded. It never deletes a Secret it did not
# create: if secureconfig-enc-check already exists in namespace default, the create fails and the
# block exits 3 without touching it. It tests only the API server that handled its kubectl create:
# with several control-plane hosts, also compare the --encryption-provider-config file on every
# control-plane host. Otherwise it cannot detect a host that does not encrypt.
# Status: 0 for KMS v2 or secretbox, and for aesgcm or KMS v1, which it prints a warning for and does
# not classify; 1 for plain text or aescbc; 2 when a tool is missing; 3 when a step failed, the
# test Secret could not be deleted, or the stored form is unrecognized.
(
  set +e                                # errexit off here, so a failed step is classified below instead of ending the block
  command -v kubectl > /dev/null || { echo "kubectl is not on PATH; not probing"; exit 2; }
  command -v etcdctl > /dev/null || { echo "etcdctl is not on PATH; not probing"; exit 2; }
  created=0                             # 1 only once this block's own create has succeeded; the EXIT trap deletes nothing otherwise
  # On any exit, and on Ctrl-C, delete the test Secret if this block created it. A failed delete turns the status into 3 unless it is a finding (1).
  # An exit while the create runs deletes nothing, because the block cannot tell whether the create took effect; it prints a note instead.
  trap 'set -- "$?"; if [ "$created" = 1 ]; then kubectl delete secret secureconfig-enc-check -n default > /dev/null || { echo "kubectl delete secret failed; delete secureconfig-enc-check in namespace default by hand"; [ "$1" -eq 1 ] || set -- 3; }; elif [ "$created" = during ]; then echo "stopped during kubectl create; if secureconfig-enc-check now exists in namespace default and did not before this block ran, delete it by hand"; fi; exit "$1"' EXIT
  trap 'exit 3' INT TERM HUP
  created=during
  # guard-conventions: allow a dummy value written only to test how Secrets are stored, not a credential
  kubectl create secret generic secureconfig-enc-check -n default --from-literal=mykey=mydata > /dev/null ||
    { set -- "$?"; created=0; echo "kubectl create secret exit $1; this block deleted nothing, so a secureconfig-enc-check that already existed in namespace default is untouched; inconclusive"; exit 3; }
  created=1
  # Bash may warn here that it ignored a null byte: that is the stored binary form, and the checks below still read it.
  set -- "$(if ETCDCTL_API=3 etcdctl --cacert=/etc/kubernetes/pki/etcd/ca.crt --cert=/etc/kubernetes/pki/etcd/server.crt --key=/etc/kubernetes/pki/etcd/server.key get /registry/secrets/default/secureconfig-enc-check; then printf '\n0'; else printf '\n%s' "$?"; fi)"
  case "${1##*$'\n'}" in
    0) ;;
    *) echo "etcdctl exit ${1##*$'\n'}; inconclusive"; exit 3 ;;
  esac
  case "${1%$'\n'*}" in
    *k8s:enc:kms:v2:*) echo "stored encrypted by a KMS v2 provider"; exit 0 ;;
    *k8s:enc:secretbox:v1:*) echo "stored encrypted by secretbox, rated Strong; its key sits on the control-plane host, and section 5 prefers KMS v2"; exit 0 ;;
    *k8s:enc:aescbc:v1:*) echo "FINDING: stored encrypted by aescbc, which Kubernetes rates Weak and does not recommend"; exit 1 ;;
    *k8s:enc:aesgcm:v1:*) echo "WARNING, not classified: stored encrypted by aesgcm, whose key must be rotated every 200,000 writes; confirm that automated key rotation is in place"; exit 0 ;;
    *k8s:enc:kms:v1:*) echo "WARNING, not classified: stored encrypted by KMS v1, which Kubernetes deprecates; move to KMS v2"; exit 0 ;;
    *k8s:enc:*) echo "stored with a k8s:enc: prefix this block does not recognize; inconclusive"; exit 3 ;;
    *mydata*) echo "FINDING: the Secret is stored in etcd in plain text"; exit 1 ;;
    *) echo "etcd returned no recognizable stored form for the Secret; inconclusive"; exit 3 ;;
  esac
)
```

REASONED: following block; least-privilege RBAC and ServiceAccount token automounting, per the guide's cited Kubernetes RBAC good practices, using RBAC authorization and configure service accounts for Pods (Kubernetes v1.37 documentation), and kubectl JSONPath. No Kubernetes cluster is available. The form shown filters the bindings with `awk` under `pipefail`. On that form, bash -n and ShellCheck 0.11.0 exited 0 without diagnostics, and 7 stub runs on 2026-11-29 under Bash 5.3.9, with kubectl stubbed, gave the statuses its comments describe: 0 with all four listings printed, 3 for an empty binding listing, a failed binding, role or pod listing and a role listing with no wildcard, and 2 with kubectl absent from PATH. In 4 further stub runs the binding listing kept exactly the rows whose roleRef name is cluster-admin, leaving out `cluster-admin-lite` and `xcluster-admin`, and the block read kubectl exit statuses 0, 1 and 5 unchanged although kubectl printed rows each time. The stub printed the binding rows with the roleRef name first, as the jsonpath template asks; kubectl's own output for that template was not observed here. A binding whose name or roleRef name holds a tab or a line break can add a row of its own to the binding listing and satisfy the `system:masters` check, so confirm each listed row with `kubectl get` before you rely on it. The stub printed each role's rules as a JSON list; that kubectl prints `{.rules}` in that form was not observed here, and if it does not, the wildcard listing comes back empty and the block exits 3, not 0. The block lists and does not classify, because only you know which subjects should hold cluster-admin, which roles need a wildcard and which pods call the API. Its positive controls rest on the `system:masters` group, which "is bound to the "cluster-admin" super-user role by the default bindings", and on the default `cluster-admin` ClusterRole carrying wildcard rules, which the cited pages describe as allowing "super-user access to perform any action on any resource" without quoting its rules. No live run was made. In the exposed state a subject other than the `system:masters` group holds cluster-admin through a ClusterRoleBinding, or through a RoleBinding, where it "gives full control over every resource in the role binding's namespace". It is also exposed when a role you did not intend carries a wildcard, or when a pod that never calls the API shows `automountServiceAccountToken` as false neither on itself nor on its ServiceAccount. In the fixed state every cluster-admin subject and every wildcard role is one you can name, and those pods show false.

```bash
# Run this where kubectl reaches the cluster with rights to list ClusterRoleBindings, RoleBindings,
# ClusterRoles, Roles, pods and ServiceAccounts in every namespace. It prints four listings and does
# not classify them: the ClusterRoleBindings and RoleBindings whose roleRef names cluster-admin, the
# ClusterRoles and Roles with "*" in their rules, each pod's automountServiceAccountToken, and each
# ServiceAccount's. It exits 2 if kubectl, grep, cut or awk is missing, 3 if a listing failed, if no
# cluster-admin binding names system:masters, or if no role carries a wildcard (the default
# cluster-admin ClusterRole does), and 0 otherwise.
(
  set +e                                # errexit off here, so a failed listing is folded into the status below instead of ending the block
  command -v kubectl > /dev/null || { echo "kubectl is not on PATH; not listing"; exit 2; }
  command -v grep > /dev/null || { echo "grep is not on PATH; not listing"; exit 2; }
  command -v cut > /dev/null || { echo "cut is not on PATH; not listing"; exit 2; }
  command -v awk > /dev/null || { echo "awk is not on PATH; not listing"; exit 2; }
  set -- 0                              # the block's status so far: 3 if any listing or positive control failed, otherwise 0
  # 1. Bindings to cluster-admin, cluster-wide and per namespace: kind, namespace (blank for a
  # ClusterRoleBinding), name, roleRef kind, subject kinds, subject names. A RoleBinding to the
  # ClusterRole cluster-admin gives full control of its namespace. A roleRef kind of Role is a
  # namespaced Role that happens to be named cluster-admin.
  set -- "$1" "$(set -o pipefail; kubectl get clusterrolebindings,rolebindings --all-namespaces -o jsonpath='{range .items[*]}{.roleRef.name}{"\t"}{.kind}{"\t"}{.metadata.namespace}{"\t"}{.metadata.name}{"\t"}{.roleRef.kind}{"\t"}{.subjects[*].kind}{"\t"}{.subjects[*].name}{"\n"}{end}' | awk -F '\t' '$1 == "cluster-admin"' | cut -f 2-; printf '\n%s' "$?")"
  case "${2##*$'\n'}" in
    0) printf '%s\n' "${2%$'\n'*}"
       case "${2%$'\n'*}" in
         *system:masters*) set -- "$1" ;;
         *) echo "no cluster-admin binding names system:masters, which the default bindings bind to it; inconclusive"; set -- 3 ;;
       esac ;;
    *) echo "kubectl get clusterrolebindings,rolebindings exit ${2##*$'\n'}; inconclusive"; set -- 3 ;;
  esac
  # 2. Roles and ClusterRoles with "*" in apiGroups, resources, verbs or another rule field: kind,
  # namespace (blank for a ClusterRole), name. Read a role's rules with kubectl get and its name.
  set -- "$1" "$(kubectl get clusterroles,roles --all-namespaces -o jsonpath='{range .items[*]}{.kind}{"\t"}{.metadata.namespace}{"\t"}{.metadata.name}{"\t"}{.rules}{"\n"}{end}'; printf '\n%s' "$?")"
  case "${2##*$'\n'}" in
    0) set -- "$1" "$(printf '%s\n' "${2%$'\n'*}" | grep -F '"*"' | cut -f 1-3)"
       case "$2" in
         "") echo "no role carries a wildcard, not even the default cluster-admin ClusterRole; inconclusive"; set -- 3 ;;
         *) printf '%s\n' "$2"; set -- "$1" ;;
       esac ;;
    *) echo "kubectl get clusterroles,roles exit ${2##*$'\n'}; inconclusive"; set -- 3 ;;
  esac
  # 3. Each pod's ServiceAccount and its own automountServiceAccountToken: blank when the Pod does not set it,
  # so the ServiceAccount's value below applies. A pod that never calls the API should show false here or
  # run under a ServiceAccount that shows false.
  kubectl get pods --all-namespaces -o jsonpath='{range .items[*]}{.metadata.namespace}{"\t"}{.metadata.name}{"\t"}{.spec.serviceAccountName}{"\t"}{.spec.automountServiceAccountToken}{"\n"}{end}' ||
    { echo "kubectl get pods exit $?; inconclusive"; set -- 3; }
  # 4. Each ServiceAccount's automountServiceAccountToken.
  kubectl get serviceaccounts --all-namespaces -o jsonpath='{range .items[*]}{.metadata.namespace}{"\t"}{.metadata.name}{"\t"}{.automountServiceAccountToken}{"\n"}{end}' ||
    { echo "kubectl get serviceaccounts exit $?; inconclusive"; set -- 3; }
  echo "block exit $1; the listings are not classified, so read them against section 4"
  exit "$1"
)
```

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- Ingress NGINX: Statement from the Kubernetes Steering and Security Response Committees (retirement, detection command): https://kubernetes.io/blog/2026/01/29/ingress-nginx-statement/ . Kubernetes sources: Kubernetes docs, Gateway API (migration guide from Ingress): https://kubernetes.io/docs/concepts/services-networking/gateway/ ; Kubernetes docs, Ingress (the project recommends Gateway; the Ingress API is frozen): https://kubernetes.io/docs/concepts/services-networking/ingress/
- Gateway API getting started (CRD install): https://gateway-api.sigs.k8s.io/guides/getting-started/introduction/ ; TLS: https://gateway-api.sigs.k8s.io/guides/user-guides/tls/ ; HTTP routing: https://gateway-api.sigs.k8s.io/guides/user-guides/http-routing/ ; redirects: https://gateway-api.sigs.k8s.io/guides/user-guides/http-redirect-rewrite/
- Envoy Gateway (rolling documentation, checked September 2026): https://gateway.envoyproxy.io/ ; Helm install (v1.10 documentation line, checked December 2026): https://gateway.envoyproxy.io/v1.10/install/install-helm/ ; quickstart (v1.10 documentation line, checked December 2026): https://gateway.envoyproxy.io/v1.10/tasks/quickstart/
- Envoy Gateway v1.10.1 quickstart manifest (GatewayClass `controllerName`, checked December 2026): https://github.com/envoyproxy/gateway/releases/download/v1.10.1/quickstart.yaml
- Envoy Gateway tasks, secure gateways and TLS listener (rolling documentation, checked September 2026): https://gateway.envoyproxy.io/docs/tasks/security/secure-gateways/ . Envoy Gateway documentation sources (1 of 2): basic auth: https://gateway.envoyproxy.io/docs/tasks/security/basic-auth/ ; OIDC: https://gateway.envoyproxy.io/docs/tasks/security/oidc/. Envoy Gateway documentation sources (2 of 2): external authorization (`extAuth`): https://gateway.envoyproxy.io/docs/tasks/security/ext-auth/ ; HTTP redirect: https://gateway.envoyproxy.io/docs/tasks/traffic/http-redirect/
- htpasswd, for `-i` rather than `-b` and what SHA-1 costs: https://httpd.apache.org/docs/2.4/programs/htpasswd.html
- Authelia: proxy integration (the proxy calls the authorization endpoint): https://www.authelia.com/integration/proxies/introduction/ ; Envoy Gateway `SecurityPolicy` example: https://www.authelia.com/integration/kubernetes/envoy/gateway/
- kubectl JSONPath filter syntax: https://kubernetes.io/docs/reference/kubectl/jsonpath/
- curl exit codes, used to read the API server probe (6 could not resolve, 7 failed to connect, 28 timed out, 60 peer certificate not trusted): https://curl.se/libcurl/c/libcurl-errors.html
- curl manual (`--noproxy '*'` disables proxies; `--netrc-file` reads credentials from a file): https://curl.se/docs/manpage.html
- Nmap host discovery (`-Pn`): https://nmap.org/book/man-host-discovery.html ; port specification (`-p`): https://nmap.org/book/man-port-specification.html ; IPv6 scanning (`-6`): https://nmap.org/book/man-misc-options.html
- Kubernetes ports and protocols (6443 API server, 2379 and 2380 etcd, 10250 kubelet, 10259 scheduler, 10257 controller manager): https://kubernetes.io/docs/reference/networking/ports-and-protocols/
- Kubernetes kubelet authentication and authorization (unrejected requests treated as anonymous, `--anonymous-auth`, `--authorization-mode=Webhook`): https://kubernetes.io/docs/reference/access-authn-authz/kubelet-authn-authz/
- Kubernetes v1.37.1 source, legacy flag defaults (anonymous true, webhook false, AlwaysAllow, read-only port constant): https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/cmd/kubelet/app/options/options.go#L196-L224 . Kubernetes v1.37.1 sources (1 of 3): explicit flags override the file (`--config` help): https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/cmd/kubelet/app/options/options.go#L281. Kubernetes v1.37.1 sources (2 of 3): drop-in `--config-dir` files override defaults and the file (`--config-dir` help): https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/cmd/kubelet/app/options/options.go#L282. Kubernetes v1.37.1 sources (3 of 3): wildcard address families and read-only flag semantics: https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/cmd/kubelet/app/options/options.go#L373-L398 ; read-only port constant 10255: https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/pkg/cluster/ports/ports.go#L32-L37
- Kubernetes v1.37.1 source, v1beta1 defaults (`address`, secured port, anonymous false, webhook true, Webhook authorization): https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/pkg/kubelet/apis/config/v1beta1/defaults.go#L85-L102 . Kubernetes v1.37.1 sources: field contract (`0.0.0.0`, 10250, `readOnlyPort: 0`): https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/staging/src/k8s.io/kubelet/config/v1beta1/types.go#L160-L176
- Kubernetes v1.37.1 kubeadm configuration (read-only port 0, anonymous false, webhook true): https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/cmd/kubeadm/app/componentconfigs/kubelet.go#L33-L48 . Kubernetes v1.37.1 sources (1 of 2): serialization: https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/cmd/kubeadm/app/componentconfigs/kubelet.go#L95-L100. Kubernetes v1.37.1 sources (2 of 2): authentication/authorization defaults and override warnings: https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/cmd/kubeadm/app/componentconfigs/kubelet.go#L144-L188 ; warning text: https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/cmd/kubeadm/app/componentconfigs/utils.go#L66-L71
- Kubernetes v1.37.1 server (secured address/port, read-only HTTP with nil auth): https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/pkg/kubelet/server/server.go#L181-L250 . Kubernetes v1.37.1 sources (1 of 3): conditional auth filter and debugging handlers: https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/pkg/kubelet/server/server.go#L339-L375. Kubernetes v1.37.1 sources (2 of 3): auth-required container run and exec handlers: https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/pkg/kubelet/server/server.go#L577-L610 ; read-only handlers, with no `/spec` registration: https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/pkg/kubelet/server/server.go#L477-L572. Kubernetes v1.37.1 sources (3 of 3): `/stats/summary`: https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/pkg/kubelet/server/stats/handler.go#L109-L133
- Kubernetes command-line and configuration references (usage context; the legacy port constant 10255 is pinned above in pkg/cluster/ports/ports.go): https://kubernetes.io/docs/reference/command-line-tools-reference/kubelet/ ; https://kubernetes.io/docs/reference/config-api/kubelet-config.v1beta1/
- Amazon EKS AMI node bootstrap, the default `KubeletConfiguration` it writes (`Anonymous.Enabled: false`, `Mode: "Webhook"`, `ReadOnlyPort: 0`): https://github.com/awslabs/amazon-eks-ami/blob/6caf8311a3c6a8da71ac7e5e83f9c2e06287039a/nodeadm/internal/kubelet/config.go
- Kubernetes kubeconfig API reference (`ExecConfig`, whose `env` "defines additional environment variables to expose to the process"): https://kubernetes.io/docs/reference/config-api/kubeconfig.v1/
- Kubernetes encrypting confidential data at rest: "By default, the API server stores plain-text representations of resources into etcd, with no at-rest encryption". Rechecked November 2026, when the page documented Kubernetes v1.37, for `--encryption-provider-config`, provider order, the provider strength table, rewriting existing Secrets, the check before removing `identity` and the `k8s:enc:` prefix in etcd: https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/
- Kubernetes v1.37 documentation, using a KMS provider for data encryption (checked November 2026; KMS v2 recommended, KMS v1 deprecated since v1.28 and disabled by default since v1.29, the `kms` fields `apiVersion`, `name`, `endpoint` and `timeout`, and the `k8s:enc:kms:v2:` prefix): https://kubernetes.io/docs/tasks/administer-cluster/kms-provider/
- Kubernetes v1.37 kube-apiserver reference (checked November 2026; `--encryption-provider-config`, `--etcd-prefix` default `/registry`): https://kubernetes.io/docs/reference/command-line-tools-reference/kube-apiserver/ ; API server configuration API v1 (`EncryptionConfiguration`, `KMSConfiguration`): https://kubernetes.io/docs/reference/config-api/apiserver-config.v1/
- Kubernetes v1.37 RBAC documentation (checked November 2026): RBAC good practices (least privilege, wildcards, `system:masters`, `automountServiceAccountToken: false`): https://kubernetes.io/docs/concepts/security/rbac-good-practices/
- Kubernetes v1.37 RBAC documentation (checked November 2026): using RBAC authorization (Role, RoleBinding, `roleRef`, the default `cluster-admin` binding to `system:masters`, `cluster-admin` in a RoleBinding): https://kubernetes.io/docs/reference/access-authn-authz/rbac/
- Kubernetes v1.37 service account documentation (checked November 2026): configure service accounts for Pods (opting out of automounting, the Pod spec taking precedence): https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/ ; service accounts (credentials provided by default): https://kubernetes.io/docs/concepts/security/service-accounts/
- Kubernetes, operating etcd clusters, including securing communication and limiting access ("Access to etcd is equivalent to root permission in the cluster"): https://kubernetes.io/docs/tasks/administer-cluster/configure-upgrade-etcd/
- GKE, disable the kubelet read-only port (disabled by default only in new clusters running 1.32 or later): https://docs.cloud.google.com/kubernetes-engine/docs/how-to/disable-kubelet-readonly-port
- Amazon EKS cluster endpoint access ("[b]y default, this API server endpoint is public to the internet"; private endpoint DNS, "resolved by public DNS servers to a private IP address from the VPC"): https://docs.aws.amazon.com/eks/latest/userguide/cluster-endpoint.html
- GKE control plane network isolation, including how authorized networks work: https://docs.cloud.google.com/kubernetes-engine/docs/concepts/network-isolation#how_authorized_networks_work
- AKS API server authorized IP ranges: https://learn.microsoft.com/en-us/azure/aks/api-server-authorized-ip-ranges
- cert-manager Gateway API usage (enabling support, annotations; since cert-manager 1.15, Gateway API support no longer requires a feature gate but still requires explicit enablement): https://cert-manager.io/docs/usage/gateway/ ; ACME HTTP-01 `gatewayHTTPRoute` solver: https://cert-manager.io/docs/configuration/acme/http01/
- Traefik Kubernetes Gateway API provider: https://doc.traefik.io/traefik/reference/install-configuration/providers/kubernetes/kubernetes-gateway/ ; Cilium Gateway API support: https://docs.cilium.io/en/stable/network/servicemesh/gateway-api/gateway-api/


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- kubelet: Kubernetes kubelet/kubeadm source (v1.37.1)
- kubernetes: Kubernetes documentation (unknown)
- kubernetes-security: Kubernetes security and encryption documentation (v1.37)
- gateway: Gateway API documentation (unknown)
- envoy: Envoy Gateway (v1.10.1)
- cert-manager: cert-manager Gateway support minimum (1.15)
- apache: Apache htpasswd documentation (unknown)
- authelia: Authelia documentation (unknown)
- eks: Amazon EKS documentation (unknown)
- eks-ami: Amazon EKS AMI bootstrap (6caf8311a3c6a8da71ac7e5e83f9c2e06287039a)
- gke: GKE documentation (unknown)
- gke-min: GKE new-cluster read-only-port boundary (1.32)
- aks: AKS documentation (unknown)
- traefik: Traefik documentation (unknown)
- cilium: Cilium documentation (unknown)
- envoy-rolling: Envoy Gateway documentation (rolling) (unknown)
- curl: curl documentation (unknown)
- nmap: Nmap documentation (unknown)

Claims (full source mapping in the JSON block below):

- ingress-migration (REASONED; kubernetes): ingress-nginx retired in March 2026 with no subsequent updates. The Kubernetes Steering and Security Response Committees state that users reliant on Ingress NGINX must begin planning for migration. Guide advice: detect its labeled pods and migrate. Gateway API is recommended and Ingress API is frozen.
- gateway-install (REASONED; envoy, gateway, envoy-rolling): Install Envoy Gateway chart v1.10.1 with default CRDs; with compatible provider-managed Gateway API CRDs, install only Envoy Gateway CRDs and set crds.enabled=false. Apply only the quickstart's GatewayClass eg, with its controllerName, not the whole file; confirm Accepted=True. Upgrade steps: 1 standard-channel TCPRoute/UDPRoute to v1; 2 Gateway API (v1.6) and Envoy Gateway CRDs; 3 Envoy Gateway.
- gateway-alternatives (REASONED; traefik, cilium): Traefik uses providers.kubernetesGateway; Cilium uses gatewayAPI.enabled=true and requires kube-proxy replacement.
- gateway-tls (REASONED; gateway, envoy-rolling): Gateway HTTPS listener 443 terminates TLS using app-tls for app.example.com; HTTP 80 is for redirect and ACME challenges.
- gateway-route (REASONED; gateway): HTTPRoute app attaches only to the HTTPS listener via sectionName and forwards to the ClusterIP app Service on port 80.
- gateway-redirect (REASONED; gateway, envoy-rolling): The HTTP route uses RequestRedirect with scheme https and statusCode 301.
- cert-manager-enable (REASONED; cert-manager): As the cert-manager Gateway documentation advises, from cert-manager 1.15, enable config.gatewayAPI.enabled; install Gateway CRDs before startup or restart cert-manager afterwards.
- cert-manager-issue (REASONED; cert-manager): Gateway issuer annotations produce Certificates per HTTPS-listener Secret using listener hostnames; ACME gatewayHTTPRoute parentRefs selects the challenge Gateway.
- basic-auth-policy (REASONED; gateway, envoy-rolling): Gateway API has no standard auth filter; Envoy SecurityPolicy attaches Basic auth to Gateway/HTTPRoute/GRPCRoute using an htpasswd Secret.
- basic-auth-hash (REASONED; apache, envoy-rolling): Envoy supports SHA hashes only; htpasswd -s is weak SHA-1, so use long random passwords over TLS and keep application login.
- basic-auth-input (REASONED; apache, envoy-rolling): htpasswd -i reads stdin, unlike argv-exposing -b. Guide advice: confirm twice, create with -cis, verify with -vi and only then create the Kubernetes Secret.
- oidc (REASONED; envoy-rolling): Envoy SecurityPolicy oidc uses issuer, clientID, clientSecret and redirectURL. Guide advice: enforce MFA at the identity provider.
- external-auth (REASONED; authelia, envoy-rolling): Authelia is an authorization endpoint, not a traffic proxy; Envoy extAuth.http targets its Service and /api/authz/ext-authz/.
- workload-exposure (REASONED; envoy-rolling, kubernetes): Guide advice: expose workloads only through the Gateway LoadBalancer; keep databases on ClusterIP without routes and enforce pod access with NetworkPolicies plus database TLS/auth.
- secrets (REASONED; kubernetes): Guide advice: store credentials in Secrets or an external operator, not committed ConfigMaps or environment literals; kubeconfigs containing credentials also need secret handling.
- rbac-least-privilege (REASONED; kubernetes-security): Guide advice: grant RBAC with namespaced RoleBindings where possible, avoid wildcards, reserve cluster-admin, and keep users out of system:masters, whose members bypass RBAC and cannot be revoked by removing bindings.
- sa-automount (REASONED; kubernetes-security): Pods get their ServiceAccount credentials by default. Guide advice: set automountServiceAccountToken false on the ServiceAccount or Pod for workloads that do not call the API; the Pod value takes precedence.
- eks-endpoint (REASONED; eks): EKS API defaults public. The Amazon EKS documentation says "You can, optionally, use the list of public access CIDRs to control access to the public endpoint". Guide advice: restrict public CIDRs or use private access. Private-only endpoints can resolve publicly to private VPC addresses.
- gke-endpoints (REASONED; gke): GKE authorized networks constrain IP-based access, not its separately IAM-gated DNS endpoint. Guide advice: inspect both and disable unused DNS access.
- aks-endpoint (REASONED; aks): Guide advice: restrict AKS API access with authorized IP ranges. Workload Gateway protection does not secure the control plane.
- kubeconfig (REASONED; kubernetes): Embedded tokens or client keys confer their RBAC access without another factor; exec-plugin configs may be only pointers, but args/env can themselves hold credentials.
- api-port (REASONED; kubernetes, eks): API server commonly uses 6443, but providers may use 443. Guide advice: use the complete kubeconfig endpoint and its actual port.
- etcd-ports (REASONED; kubernetes): etcd client/peer defaults are 2379/2380. The Kubernetes etcd documentation recommends granting permission only to nodes that require etcd access. Guide advice: require certificates, restrict holders and private access, and retain loopback listeners used by the local API server.
- etcd-storage (REASONED; kubernetes): API resources default to plaintext storage in etcd; valid client certificates are the boundary and etcd access is equivalent to cluster root.
- etcd-encryption (REASONED; kubernetes, kubernetes-security): Without kube-apiserver --encryption-provider-config, or with identity as the first provider, Secrets have no encryption at rest. Guide advice: use the same EncryptionConfiguration on every control-plane host.
- etcd-kms (REASONED; kubernetes-security, kubernetes): Kubernetes v1.37 documentation rates kms v2 Strongest, secretbox Strong and aescbc Weak, says aesgcm keys must be rotated every 200,000 writes, and recommends KMS v2; KMS v1 is deprecated since v1.28 and disabled by default since v1.29. Local provider keys sit in the file on the control-plane host.
- etcd-rewrite (REASONED; kubernetes, kubernetes-security): Encryption applies on write. Guide advice: replace all Secrets through the API, retrying after a conflicting write, confirm in etcd that all are encrypted, then remove the identity fallback and restart each API server so plain-text Secrets can no longer be read.
- scheduler-port (REASONED; kubernetes): Scheduler default 10259 must remain restricted to cluster clients.
- controller-port (REASONED; kubernetes): Controller-manager default 10257 must remain restricted to cluster clients.
- proxy-port (REASONED; kubernetes): Worker kube-proxy health default 10256 needs separate node exposure checks.
- nodeports (REASONED; kubernetes): NodePort defaults span 30000 to 32767 TCP/UDP; Service listings do not actively probe that range.
- kubelet-legacy-anonymous (REASONED; kubelet): Legacy kubelet flags default anonymous-auth=true; explicitly disable it where flags control authentication.
- kubelet-legacy-webhook (REASONED; kubelet): Legacy authentication-token-webhook defaults false; explicitly enable it where flags configure authentication.
- kubelet-legacy-authz (REASONED; kubelet, kubernetes): Legacy authorization-mode defaults AlwaysAllow. Guide advice: set Webhook where flags configure authorization.
- kubelet-file-anonymous (REASONED; kubelet): v1beta1 KubeletConfiguration instead defaults authentication.anonymous.enabled=false.
- kubelet-file-webhook (REASONED; kubelet): v1beta1 KubeletConfiguration defaults authentication.webhook.enabled=true.
- kubelet-file-authz (REASONED; kubelet): v1beta1 KubeletConfiguration defaults authorization.mode=Webhook.
- kubelet-precedence (REASONED; kubelet): Explicit flags override --config; --config-dir drop-ins override defaults and the file. Guide advice: inspect all effective settings together.
- kubeadm (REASONED; kubelet): kubeadm sets anonymous false, token webhook true, Webhook authorization and readOnlyPort 0; user overrides are preserved with warnings.
- eks-bootstrap (REASONED; eks-ami): The pinned EKS AMI bootstrap writes Anonymous.Enabled=false, Mode=Webhook and ReadOnlyPort=0. Guide advice: do not generalize to all managed nodes.
- kubelet-bind (REASONED; kubelet): Secured kubelet defaults to address 0.0.0.0 on 10250; wildcard help includes both families. Guide advice: bind private addresses and restrict authorized callers.
- kubelet-exec (REASONED; kubelet): 10250 debugging handlers can execute in containers; authentication does not justify public reachability.
- readonly-default (REASONED; kubelet): Legacy read-only port defaults 10255, while v1beta1 readOnlyPort defaults 0; explicitly disable it and remove enabling overrides.
- readonly-auth (REASONED; kubelet): Read-only server uses plain HTTP with no authentication or authorization filter; its caller-supplied bind wiring was outside the inspected source subset.
- readonly-paths (REASONED; kubelet): Read-only handlers expose /pods, /stats/summary, metrics variants and health; v1.37.1 has no /spec handler. Securing 10250 does not secure 10255.
- gke-readonly (REASONED; gke-min): GKE disables the read-only port by default only for new clusters running 1.32+. Guide advice: inspect effective configuration on older or upgraded clusters.
- verify-services (REASONED; kubernetes, envoy-rolling, cert-manager): Guide advice: only the Gateway should have NodePort/LoadBalancer exposure; verify its public address/DNS and Certificate Ready=True.
- verify-redirect (REASONED; gateway): HTTP should return 301 to the HTTPS application URL.
- verify-basic (REASONED; curl, envoy-rolling): Anonymous Basic-protected access should return 401. Guide advice: require SecurityPolicy Accepted=True and a valid credential reaching the app without the gateway Basic challenge.
- verify-api-target (REASONED; kubernetes): Guide advice: use the whole kubeconfig endpoint, preserving IPv6 and inferring a schemeless endpoint from both cluster and user TLS settings, not a hardcoded 6443.
- verify-proxies (REASONED; curl): Guide advice: disable curl config and configured proxies for direct probes. A transparent TLS middlebox can still answer for an unreachable target.
- verify-api-tcp (REASONED; kubernetes, eks): Outside allowed ranges, nc success proves something accepted TCP. Guide advice: corroborate failed probes with provider ranges and multiple vantage points.
- verify-api-http (REASONED; curl, eks): Any HTTP status with curl exit 0 means answered; exit 60 means a TLS peer answered, 7 failed connect, 28 is ambiguous timeout and 6 is DNS failure, not privacy proof.
- verify-node-scan (REASONED; kubernetes, nmap): Guide advice: scan control-plane hosts first and every public node address in both families. Workers alone miss API/etcd and separate etcd hosts are absent from kubectl nodes.
- verify-kubelet (REASONED; kubelet): Guide advice: untrusted clients should reach neither kubelet port after isolation, while authorized clients still reach 10250. readOnlyPort=0 should leave no 10255 listener even for authorized clients.
- verify-etcd-encryption (REASONED; kubernetes, kubernetes-security): Guide advice: write a throwaway Secret through one API server and read it from etcd; kms v2 or secretbox passes, aescbc or a readable value is a finding, and aesgcm or KMS v1 prints a warning. It tests one API server, so compare each host's config; existing Secrets are not checked.
- verify-rbac (REASONED; kubernetes-security, kubernetes): Guide advice: list ClusterRoleBindings and RoleBindings to cluster-admin, which by default binds system:masters, roles with wildcard rules, and each pod and ServiceAccount automountServiceAccountToken value; the block reports without classifying.

````json
{
  "schema": 1,
  "checked": "2026-09-27",
  "documentation_checked": "2026-09",
  "body_sha256": "ccb4085496adf152782867c67c988e31b187c284b3fa6596fbe3800646757c9d",
  "components": {
    "kubelet": {
      "name": "Kubernetes kubelet/kubeadm source",
      "basis": "v1.37.1",
      "sources": {
        "sc6056d6413a0": "https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/cmd/kubelet/app/options/options.go#L196-L224",
        "s227d2a259fd3": "https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/cmd/kubelet/app/options/options.go#L373-L398",
        "s568cd52cc674": "https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/pkg/kubelet/apis/config/v1beta1/defaults.go#L85-L102",
        "s2daf96dabbdf": "https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/cmd/kubelet/app/options/options.go#L281",
        "s24ba323c3dab": "https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/cmd/kubelet/app/options/options.go#L282",
        "sd81692a1876f": "https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/cmd/kubeadm/app/componentconfigs/kubelet.go#L33-L48",
        "s0eb30acf2f46": "https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/cmd/kubeadm/app/componentconfigs/kubelet.go#L95-L100",
        "s1c86aaef7307": "https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/cmd/kubeadm/app/componentconfigs/kubelet.go#L144-L188",
        "sb98bd327db92": "https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/cmd/kubeadm/app/componentconfigs/utils.go#L66-L71",
        "s3fc405855b4a": "https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/staging/src/k8s.io/kubelet/config/v1beta1/types.go#L160-L176",
        "s98cf98130201": "https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/pkg/kubelet/server/server.go#L181-L250",
        "s8bea69523ed9": "https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/pkg/kubelet/server/server.go#L339-L375",
        "sa02a895a475c": "https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/pkg/cluster/ports/ports.go#L32-L37",
        "s6b753b247f8a": "https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/pkg/kubelet/server/server.go#L477-L572",
        "sd00d4cdb9276": "https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/pkg/kubelet/server/stats/handler.go#L109-L133",
        "s02441dcae3cf": "https://github.com/kubernetes/kubernetes/blob/f78e722310e50bcaca9276be22276d9e91d91308/pkg/kubelet/server/server.go#L577-L610"
      }
    },
    "kubernetes": {
      "name": "Kubernetes documentation",
      "basis": "unknown",
      "sources": {
        "s0f11d6ed39b7": "https://kubernetes.io/blog/2026/01/29/ingress-nginx-statement/",
        "sca23283c5a9b": "https://kubernetes.io/docs/concepts/services-networking/gateway/",
        "sd8c8df3b9ddc": "https://kubernetes.io/docs/concepts/services-networking/ingress/",
        "se41a53ea6778": "https://kubernetes.io/docs/reference/config-api/kubeconfig.v1/",
        "sae633285120e": "https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/",
        "sd59fb2f35cd7": "https://kubernetes.io/docs/reference/networking/ports-and-protocols/",
        "s01f081fed0ff": "https://kubernetes.io/docs/tasks/administer-cluster/configure-upgrade-etcd/",
        "s49a29258961b": "https://kubernetes.io/docs/reference/access-authn-authz/kubelet-authn-authz/",
        "s04f0c3099fd7": "https://kubernetes.io/docs/reference/kubectl/jsonpath/"
      }
    },
    "kubernetes-security": {
      "name": "Kubernetes security and encryption documentation",
      "basis": "v1.37",
      "sources": {
        "sddb9f9864e3e": "https://kubernetes.io/docs/tasks/administer-cluster/kms-provider/",
        "sfadbdf5f206a": "https://kubernetes.io/docs/reference/command-line-tools-reference/kube-apiserver/",
        "sbe08b642ca6e": "https://kubernetes.io/docs/reference/config-api/apiserver-config.v1/",
        "sf9926ce80696": "https://kubernetes.io/docs/concepts/security/rbac-good-practices/",
        "s6be4067ddcf7": "https://kubernetes.io/docs/reference/access-authn-authz/rbac/",
        "sa6b522d38bd9": "https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/",
        "s2e4cf2b58418": "https://kubernetes.io/docs/concepts/security/service-accounts/"
      }
    },
    "gateway": {
      "name": "Gateway API documentation",
      "basis": "unknown",
      "sources": {
        "se0e45c61dc65": "https://gateway-api.sigs.k8s.io/guides/getting-started/introduction/",
        "se1f28d98d168": "https://gateway-api.sigs.k8s.io/guides/user-guides/tls/",
        "s4a971425e1d1": "https://gateway-api.sigs.k8s.io/guides/user-guides/http-routing/",
        "s8d02fbc742ba": "https://gateway-api.sigs.k8s.io/guides/user-guides/http-redirect-rewrite/"
      }
    },
    "envoy": {
      "name": "Envoy Gateway",
      "basis": "v1.10.1",
      "sources": {
        "s2073ed3da831": "https://github.com/envoyproxy/gateway/releases/download/v1.10.1/quickstart.yaml"
      }
    },
    "cert-manager": {
      "name": "cert-manager Gateway support minimum",
      "basis": "1.15",
      "sources": {
        "s72bdb97928a8": "https://cert-manager.io/docs/usage/gateway/",
        "s8d82244c2d6d": "https://cert-manager.io/docs/configuration/acme/http01/"
      }
    },
    "apache": {
      "name": "Apache htpasswd documentation",
      "basis": "unknown",
      "sources": {
        "scde9004bb967": "https://httpd.apache.org/docs/2.4/programs/htpasswd.html"
      }
    },
    "authelia": {
      "name": "Authelia documentation",
      "basis": "unknown",
      "sources": {
        "s0cb4f49871b5": "https://www.authelia.com/integration/proxies/introduction/",
        "scfa9e2cc2ef5": "https://www.authelia.com/integration/kubernetes/envoy/gateway/"
      }
    },
    "eks": {
      "name": "Amazon EKS documentation",
      "basis": "unknown",
      "sources": {
        "s9724ce882930": "https://docs.aws.amazon.com/eks/latest/userguide/cluster-endpoint.html"
      }
    },
    "eks-ami": {
      "name": "Amazon EKS AMI bootstrap",
      "basis": "6caf8311a3c6a8da71ac7e5e83f9c2e06287039a",
      "sources": {
        "sbe1fce93c7b2": "https://github.com/awslabs/amazon-eks-ami/blob/6caf8311a3c6a8da71ac7e5e83f9c2e06287039a/nodeadm/internal/kubelet/config.go"
      }
    },
    "gke": {
      "name": "GKE documentation",
      "basis": "unknown",
      "sources": {
        "s0f44d89575ed": "https://docs.cloud.google.com/kubernetes-engine/docs/concepts/network-isolation#how_authorized_networks_work"
      }
    },
    "gke-min": {
      "name": "GKE new-cluster read-only-port boundary",
      "basis": "1.32",
      "sources": {
        "s4c7be4adcab4": "https://docs.cloud.google.com/kubernetes-engine/docs/how-to/disable-kubelet-readonly-port"
      }
    },
    "aks": {
      "name": "AKS documentation",
      "basis": "unknown",
      "sources": {
        "s897dd27ab9a1": "https://learn.microsoft.com/en-us/azure/aks/api-server-authorized-ip-ranges"
      }
    },
    "traefik": {
      "name": "Traefik documentation",
      "basis": "unknown",
      "sources": {
        "s06f2ee45331e": "https://doc.traefik.io/traefik/reference/install-configuration/providers/kubernetes/kubernetes-gateway/"
      }
    },
    "cilium": {
      "name": "Cilium documentation",
      "basis": "unknown",
      "sources": {
        "sacaa7a78461d": "https://docs.cilium.io/en/stable/network/servicemesh/gateway-api/gateway-api/"
      }
    },
    "envoy-rolling": {
      "name": "Envoy Gateway documentation (rolling)",
      "basis": "unknown",
      "sources": {
        "se833317feea7": "https://gateway.envoyproxy.io/docs/tasks/security/secure-gateways/",
        "sb5fa4f4ffa1a": "https://gateway.envoyproxy.io/docs/tasks/security/basic-auth/",
        "s7fdd76c5d549": "https://gateway.envoyproxy.io/docs/tasks/security/oidc/",
        "s100049c74adf": "https://gateway.envoyproxy.io/docs/tasks/security/ext-auth/",
        "s9b1d646cb718": "https://gateway.envoyproxy.io/docs/tasks/traffic/http-redirect/",
        "s96c45e480706": "https://gateway.envoyproxy.io/v1.10/install/install-helm/",
        "s5d8e588fdd57": "https://gateway.envoyproxy.io/v1.10/tasks/quickstart/"
      }
    },
    "curl": {
      "name": "curl documentation",
      "basis": "unknown",
      "sources": {
        "s2b2686afaf41": "https://curl.se/docs/manpage.html",
        "s7d4a6e627b1b": "https://curl.se/libcurl/c/libcurl-errors.html"
      }
    },
    "nmap": {
      "name": "Nmap documentation",
      "basis": "unknown",
      "sources": {
        "sb7d0e7eb5141": "https://nmap.org/book/man-host-discovery.html",
        "s1818abeb3f92": "https://nmap.org/book/man-port-specification.html",
        "s79c95712dd8d": "https://nmap.org/book/man-misc-options.html"
      }
    }
  },
  "claims": {
    "ingress-migration": {"text": "ingress-nginx retired in March 2026 with no subsequent updates. The Kubernetes Steering and Security Response Committees state that users reliant on Ingress NGINX must begin planning for migration. Guide advice: detect its labeled pods and migrate. Gateway API is recommended and Ingress API is frozen.", "components": ["kubernetes"], "sources": ["kubernetes:s0f11d6ed39b7", "kubernetes:sca23283c5a9b", "kubernetes:sd8c8df3b9ddc"], "status": "REASONED"},
    "gateway-install": {"text": "Install Envoy Gateway chart v1.10.1 with default CRDs; with compatible provider-managed Gateway API CRDs, install only Envoy Gateway CRDs and set crds.enabled=false. Apply only the quickstart's GatewayClass eg, with its controllerName, not the whole file; confirm Accepted=True. Upgrade steps: 1 standard-channel TCPRoute/UDPRoute to v1; 2 Gateway API (v1.6) and Envoy Gateway CRDs; 3 Envoy Gateway.", "components": ["envoy", "gateway", "envoy-rolling"], "sources": ["envoy-rolling:s96c45e480706", "envoy:s2073ed3da831", "gateway:se0e45c61dc65"], "status": "REASONED"},
    "gateway-alternatives": {"text": "Traefik uses providers.kubernetesGateway; Cilium uses gatewayAPI.enabled=true and requires kube-proxy replacement.", "components": ["traefik", "cilium"], "sources": ["traefik:s06f2ee45331e", "cilium:sacaa7a78461d"], "status": "REASONED"},
    "gateway-tls": {"text": "Gateway HTTPS listener 443 terminates TLS using app-tls for app.example.com; HTTP 80 is for redirect and ACME challenges.", "components": ["gateway", "envoy-rolling"], "sources": ["gateway:se1f28d98d168", "envoy-rolling:se833317feea7"], "status": "REASONED"},
    "gateway-route": {"text": "HTTPRoute app attaches only to the HTTPS listener via sectionName and forwards to the ClusterIP app Service on port 80.", "components": ["gateway"], "sources": ["gateway:s4a971425e1d1"], "status": "REASONED"},
    "gateway-redirect": {"text": "The HTTP route uses RequestRedirect with scheme https and statusCode 301.", "components": ["gateway", "envoy-rolling"], "sources": ["gateway:s8d02fbc742ba", "envoy-rolling:s9b1d646cb718"], "status": "REASONED"},
    "cert-manager-enable": {"text": "As the cert-manager Gateway documentation advises, from cert-manager 1.15, enable config.gatewayAPI.enabled; install Gateway CRDs before startup or restart cert-manager afterwards.", "components": ["cert-manager"], "sources": ["cert-manager:s72bdb97928a8"], "status": "REASONED"},
    "cert-manager-issue": {"text": "Gateway issuer annotations produce Certificates per HTTPS-listener Secret using listener hostnames; ACME gatewayHTTPRoute parentRefs selects the challenge Gateway.", "components": ["cert-manager"], "sources": ["cert-manager:s72bdb97928a8", "cert-manager:s8d82244c2d6d"], "status": "REASONED"},
    "basic-auth-policy": {"text": "Gateway API has no standard auth filter; Envoy SecurityPolicy attaches Basic auth to Gateway/HTTPRoute/GRPCRoute using an htpasswd Secret.", "components": ["gateway", "envoy-rolling"], "sources": ["gateway:s4a971425e1d1", "envoy-rolling:sb5fa4f4ffa1a"], "status": "REASONED"},
    "basic-auth-hash": {"text": "Envoy supports SHA hashes only; htpasswd -s is weak SHA-1, so use long random passwords over TLS and keep application login.", "components": ["apache", "envoy-rolling"], "sources": ["envoy-rolling:sb5fa4f4ffa1a", "apache:scde9004bb967"], "status": "REASONED"},
    "basic-auth-input": {"text": "htpasswd -i reads stdin, unlike argv-exposing -b. Guide advice: confirm twice, create with -cis, verify with -vi and only then create the Kubernetes Secret.", "components": ["apache", "envoy-rolling"], "sources": ["apache:scde9004bb967", "envoy-rolling:sb5fa4f4ffa1a"], "status": "REASONED"},
    "oidc": {"text": "Envoy SecurityPolicy oidc uses issuer, clientID, clientSecret and redirectURL. Guide advice: enforce MFA at the identity provider.", "components": ["envoy-rolling"], "sources": ["envoy-rolling:s7fdd76c5d549"], "status": "REASONED"},
    "external-auth": {"text": "Authelia is an authorization endpoint, not a traffic proxy; Envoy extAuth.http targets its Service and /api/authz/ext-authz/.", "components": ["authelia", "envoy-rolling"], "sources": ["authelia:s0cb4f49871b5", "authelia:scfa9e2cc2ef5", "envoy-rolling:s100049c74adf"], "status": "REASONED"},
    "workload-exposure": {"text": "Guide advice: expose workloads only through the Gateway LoadBalancer; keep databases on ClusterIP without routes and enforce pod access with NetworkPolicies plus database TLS/auth.", "components": ["envoy-rolling", "kubernetes"], "sources": ["envoy-rolling:s5d8e588fdd57", "kubernetes:sca23283c5a9b"], "status": "REASONED"},
    "secrets": {"text": "Guide advice: store credentials in Secrets or an external operator, not committed ConfigMaps or environment literals; kubeconfigs containing credentials also need secret handling.", "components": ["kubernetes"], "sources": ["kubernetes:se41a53ea6778", "kubernetes:sae633285120e"], "status": "REASONED"},
    "rbac-least-privilege": {"text": "Guide advice: grant RBAC with namespaced RoleBindings where possible, avoid wildcards, reserve cluster-admin, and keep users out of system:masters, whose members bypass RBAC and cannot be revoked by removing bindings.", "components": ["kubernetes-security"], "sources": ["kubernetes-security:sf9926ce80696", "kubernetes-security:s6be4067ddcf7"], "status": "REASONED"},
    "sa-automount": {"text": "Pods get their ServiceAccount credentials by default. Guide advice: set automountServiceAccountToken false on the ServiceAccount or Pod for workloads that do not call the API; the Pod value takes precedence.", "components": ["kubernetes-security"], "sources": ["kubernetes-security:sa6b522d38bd9", "kubernetes-security:s2e4cf2b58418", "kubernetes-security:sf9926ce80696"], "status": "REASONED"},
    "eks-endpoint": {"text": "EKS API defaults public. The Amazon EKS documentation says \"You can, optionally, use the list of public access CIDRs to control access to the public endpoint\". Guide advice: restrict public CIDRs or use private access. Private-only endpoints can resolve publicly to private VPC addresses.", "components": ["eks"], "sources": ["eks:s9724ce882930"], "status": "REASONED"},
    "gke-endpoints": {"text": "GKE authorized networks constrain IP-based access, not its separately IAM-gated DNS endpoint. Guide advice: inspect both and disable unused DNS access.", "components": ["gke"], "sources": ["gke:s0f44d89575ed"], "status": "REASONED"},
    "aks-endpoint": {"text": "Guide advice: restrict AKS API access with authorized IP ranges. Workload Gateway protection does not secure the control plane.", "components": ["aks"], "sources": ["aks:s897dd27ab9a1"], "status": "REASONED"},
    "kubeconfig": {"text": "Embedded tokens or client keys confer their RBAC access without another factor; exec-plugin configs may be only pointers, but args/env can themselves hold credentials.", "components": ["kubernetes"], "sources": ["kubernetes:se41a53ea6778"], "status": "REASONED"},
    "api-port": {"text": "API server commonly uses 6443, but providers may use 443. Guide advice: use the complete kubeconfig endpoint and its actual port.", "components": ["kubernetes", "eks"], "sources": ["kubernetes:sd59fb2f35cd7", "eks:s9724ce882930"], "status": "REASONED"},
    "etcd-ports": {"text": "etcd client/peer defaults are 2379/2380. The Kubernetes etcd documentation recommends granting permission only to nodes that require etcd access. Guide advice: require certificates, restrict holders and private access, and retain loopback listeners used by the local API server.", "components": ["kubernetes"], "sources": ["kubernetes:sd59fb2f35cd7", "kubernetes:s01f081fed0ff"], "status": "REASONED"},
    "etcd-storage": {"text": "API resources default to plaintext storage in etcd; valid client certificates are the boundary and etcd access is equivalent to cluster root.", "components": ["kubernetes"], "sources": ["kubernetes:sae633285120e", "kubernetes:s01f081fed0ff"], "status": "REASONED"},
    "etcd-encryption": {"text": "Without kube-apiserver --encryption-provider-config, or with identity as the first provider, Secrets have no encryption at rest. Guide advice: use the same EncryptionConfiguration on every control-plane host.", "components": ["kubernetes", "kubernetes-security"], "sources": ["kubernetes:sae633285120e", "kubernetes-security:sfadbdf5f206a"], "status": "REASONED"},
    "etcd-kms": {"text": "Kubernetes v1.37 documentation rates kms v2 Strongest, secretbox Strong and aescbc Weak, says aesgcm keys must be rotated every 200,000 writes, and recommends KMS v2; KMS v1 is deprecated since v1.28 and disabled by default since v1.29. Local provider keys sit in the file on the control-plane host.", "components": ["kubernetes-security", "kubernetes"], "sources": ["kubernetes-security:sddb9f9864e3e", "kubernetes-security:sbe08b642ca6e", "kubernetes:sae633285120e"], "status": "REASONED"},
    "etcd-rewrite": {"text": "Encryption applies on write. Guide advice: replace all Secrets through the API, retrying after a conflicting write, confirm in etcd that all are encrypted, then remove the identity fallback and restart each API server so plain-text Secrets can no longer be read.", "components": ["kubernetes", "kubernetes-security"], "sources": ["kubernetes:sae633285120e", "kubernetes-security:sddb9f9864e3e"], "status": "REASONED"},
    "scheduler-port": {"text": "Scheduler default 10259 must remain restricted to cluster clients.", "components": ["kubernetes"], "sources": ["kubernetes:sd59fb2f35cd7"], "status": "REASONED"},
    "controller-port": {"text": "Controller-manager default 10257 must remain restricted to cluster clients.", "components": ["kubernetes"], "sources": ["kubernetes:sd59fb2f35cd7"], "status": "REASONED"},
    "proxy-port": {"text": "Worker kube-proxy health default 10256 needs separate node exposure checks.", "components": ["kubernetes"], "sources": ["kubernetes:sd59fb2f35cd7"], "status": "REASONED"},
    "nodeports": {"text": "NodePort defaults span 30000 to 32767 TCP/UDP; Service listings do not actively probe that range.", "components": ["kubernetes"], "sources": ["kubernetes:sd59fb2f35cd7"], "status": "REASONED"},
    "kubelet-legacy-anonymous": {"text": "Legacy kubelet flags default anonymous-auth=true; explicitly disable it where flags control authentication.", "components": ["kubelet"], "sources": ["kubelet:sc6056d6413a0", "kubelet:s227d2a259fd3"], "status": "REASONED"},
    "kubelet-legacy-webhook": {"text": "Legacy authentication-token-webhook defaults false; explicitly enable it where flags configure authentication.", "components": ["kubelet"], "sources": ["kubelet:sc6056d6413a0"], "status": "REASONED"},
    "kubelet-legacy-authz": {"text": "Legacy authorization-mode defaults AlwaysAllow. Guide advice: set Webhook where flags configure authorization.", "components": ["kubelet", "kubernetes"], "sources": ["kubelet:sc6056d6413a0", "kubernetes:s49a29258961b"], "status": "REASONED"},
    "kubelet-file-anonymous": {"text": "v1beta1 KubeletConfiguration instead defaults authentication.anonymous.enabled=false.", "components": ["kubelet"], "sources": ["kubelet:s568cd52cc674"], "status": "REASONED"},
    "kubelet-file-webhook": {"text": "v1beta1 KubeletConfiguration defaults authentication.webhook.enabled=true.", "components": ["kubelet"], "sources": ["kubelet:s568cd52cc674"], "status": "REASONED"},
    "kubelet-file-authz": {"text": "v1beta1 KubeletConfiguration defaults authorization.mode=Webhook.", "components": ["kubelet"], "sources": ["kubelet:s568cd52cc674"], "status": "REASONED"},
    "kubelet-precedence": {"text": "Explicit flags override --config; --config-dir drop-ins override defaults and the file. Guide advice: inspect all effective settings together.", "components": ["kubelet"], "sources": ["kubelet:s2daf96dabbdf", "kubelet:s24ba323c3dab"], "status": "REASONED"},
    "kubeadm": {"text": "kubeadm sets anonymous false, token webhook true, Webhook authorization and readOnlyPort 0; user overrides are preserved with warnings.", "components": ["kubelet"], "sources": ["kubelet:sd81692a1876f", "kubelet:s0eb30acf2f46", "kubelet:s1c86aaef7307", "kubelet:sb98bd327db92"], "status": "REASONED"},
    "eks-bootstrap": {"text": "The pinned EKS AMI bootstrap writes Anonymous.Enabled=false, Mode=Webhook and ReadOnlyPort=0. Guide advice: do not generalize to all managed nodes.", "components": ["eks-ami"], "sources": ["eks-ami:sbe1fce93c7b2"], "status": "REASONED"},
    "kubelet-bind": {"text": "Secured kubelet defaults to address 0.0.0.0 on 10250; wildcard help includes both families. Guide advice: bind private addresses and restrict authorized callers.", "components": ["kubelet"], "sources": ["kubelet:s568cd52cc674", "kubelet:s3fc405855b4a", "kubelet:s227d2a259fd3", "kubelet:s98cf98130201"], "status": "REASONED"},
    "kubelet-exec": {"text": "10250 debugging handlers can execute in containers; authentication does not justify public reachability.", "components": ["kubelet"], "sources": ["kubelet:s8bea69523ed9", "kubelet:s3fc405855b4a", "kubelet:s98cf98130201", "kubelet:s02441dcae3cf"], "status": "REASONED"},
    "readonly-default": {"text": "Legacy read-only port defaults 10255, while v1beta1 readOnlyPort defaults 0; explicitly disable it and remove enabling overrides.", "components": ["kubelet"], "sources": ["kubelet:sc6056d6413a0", "kubelet:sa02a895a475c", "kubelet:s3fc405855b4a"], "status": "REASONED"},
    "readonly-auth": {"text": "Read-only server uses plain HTTP with no authentication or authorization filter; its caller-supplied bind wiring was outside the inspected source subset.", "components": ["kubelet"], "sources": ["kubelet:s98cf98130201", "kubelet:s8bea69523ed9"], "status": "REASONED"},
    "readonly-paths": {"text": "Read-only handlers expose /pods, /stats/summary, metrics variants and health; v1.37.1 has no /spec handler. Securing 10250 does not secure 10255.", "components": ["kubelet"], "sources": ["kubelet:s6b753b247f8a", "kubelet:sd00d4cdb9276"], "status": "REASONED"},
    "gke-readonly": {"text": "GKE disables the read-only port by default only for new clusters running 1.32+. Guide advice: inspect effective configuration on older or upgraded clusters.", "components": ["gke-min"], "sources": ["gke-min:s4c7be4adcab4"], "status": "REASONED"},
    "verify-services": {"text": "Guide advice: only the Gateway should have NodePort/LoadBalancer exposure; verify its public address/DNS and Certificate Ready=True.", "components": ["kubernetes", "envoy-rolling", "cert-manager"], "sources": ["kubernetes:s04f0c3099fd7", "envoy-rolling:s5d8e588fdd57", "cert-manager:s72bdb97928a8"], "status": "REASONED", "verify": [1]},
    "verify-redirect": {"text": "HTTP should return 301 to the HTTPS application URL.", "components": ["gateway"], "sources": ["gateway:s8d02fbc742ba"], "status": "REASONED", "verify": [1]},
    "verify-basic": {"text": "Anonymous Basic-protected access should return 401. Guide advice: require SecurityPolicy Accepted=True and a valid credential reaching the app without the gateway Basic challenge.", "components": ["curl", "envoy-rolling"], "sources": ["envoy-rolling:sb5fa4f4ffa1a", "curl:s2b2686afaf41"], "status": "REASONED", "verify": [1]},
    "verify-api-target": {"text": "Guide advice: use the whole kubeconfig endpoint, preserving IPv6 and inferring a schemeless endpoint from both cluster and user TLS settings, not a hardcoded 6443.", "components": ["kubernetes"], "sources": ["kubernetes:se41a53ea6778", "kubernetes:sd59fb2f35cd7"], "status": "REASONED", "verify": [2]},
    "verify-proxies": {"text": "Guide advice: disable curl config and configured proxies for direct probes. A transparent TLS middlebox can still answer for an unreachable target.", "components": ["curl"], "sources": ["curl:s2b2686afaf41", "curl:s7d4a6e627b1b"], "status": "REASONED", "verify": [2]},
    "verify-api-tcp": {"text": "Outside allowed ranges, nc success proves something accepted TCP. Guide advice: corroborate failed probes with provider ranges and multiple vantage points.", "components": ["kubernetes", "eks"], "sources": ["kubernetes:sd59fb2f35cd7", "eks:s9724ce882930"], "status": "REASONED", "verify": [2]},
    "verify-api-http": {"text": "Any HTTP status with curl exit 0 means answered; exit 60 means a TLS peer answered, 7 failed connect, 28 is ambiguous timeout and 6 is DNS failure, not privacy proof.", "components": ["curl", "eks"], "sources": ["curl:s7d4a6e627b1b", "eks:s9724ce882930"], "status": "REASONED", "verify": [2]},
    "verify-node-scan": {"text": "Guide advice: scan control-plane hosts first and every public node address in both families. Workers alone miss API/etcd and separate etcd hosts are absent from kubectl nodes.", "components": ["kubernetes", "nmap"], "sources": ["kubernetes:sd59fb2f35cd7", "kubernetes:s01f081fed0ff", "nmap:sb7d0e7eb5141", "nmap:s1818abeb3f92", "nmap:s79c95712dd8d"], "status": "REASONED", "verify": [1, 3]},
    "verify-kubelet": {"text": "Guide advice: untrusted clients should reach neither kubelet port after isolation, while authorized clients still reach 10250. readOnlyPort=0 should leave no 10255 listener even for authorized clients.", "components": ["kubelet"], "sources": ["kubelet:s98cf98130201", "kubelet:s3fc405855b4a"], "status": "REASONED", "verify": [3]},
    "verify-etcd-encryption": {"text": "Guide advice: write a throwaway Secret through one API server and read it from etcd; kms v2 or secretbox passes, aescbc or a readable value is a finding, and aesgcm or KMS v1 prints a warning. It tests one API server, so compare each host's config; existing Secrets are not checked.", "components": ["kubernetes", "kubernetes-security"], "sources": ["kubernetes:sae633285120e", "kubernetes-security:sddb9f9864e3e", "kubernetes-security:sfadbdf5f206a"], "status": "REASONED", "verify": [4]},
    "verify-rbac": {"text": "Guide advice: list ClusterRoleBindings and RoleBindings to cluster-admin, which by default binds system:masters, roles with wildcard rules, and each pod and ServiceAccount automountServiceAccountToken value; the block reports without classifying.", "components": ["kubernetes-security", "kubernetes"], "sources": ["kubernetes-security:s6be4067ddcf7", "kubernetes-security:sf9926ce80696", "kubernetes-security:sa6b522d38bd9", "kubernetes:s04f0c3099fd7"], "status": "REASONED", "verify": [5]}
  }
}
````
<!-- version-basis:end -->
