# Cloud firewalls: security groups and network rules

Cloud firewalls are the network rules AWS, Google Cloud and Azure apply before traffic reaches your servers. This guide helps your AI assistant configure them securely, including only 80 and 443 public, databases reachable from private sources only, SSH limited to your addresses or brokered access, and default deny.

<a id="ai-assistant-prompt"></a>

If an AI assistant is helping you secure a deployment, give it the prompt below:

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/cloud-firewalls.md
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```

Written against AWS security groups and CLI (no recorded version); 2 further sources are pinned to a commit and 3 carry no recorded version. Metadata reviewed 2026-10-18; documentation checked September 2026. The guide records 18 claims, all reasoned from cited sources and any earlier-form run, not a live demonstration of the shipped form.

A newer release of any of this software can make version-specific details here outdated. To prioritize an update, open a GitHub issue, send a pull request, add a request under [requests/](requests/README.md), or reach the lead maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes. The machine-readable version basis and claim list are in [the section for AI assistants](#about-the-ai-assistant-section-below) at the end of this guide.

On AWS (security groups), Google Cloud (VPC firewall rules), and Azure (network security groups), the recurring hole is one rule wide open to the world: `0.0.0.0/0` (or `::/0`) on a database, admin, or SSH port, added once to unblock a remote connection and never removed.

## Rules

1. **Public means 80/443 on the TLS layer, nothing else.** Only the load balancer, reverse proxy, or tunnel endpoint accepts traffic from `0.0.0.0/0`, and only on 80 (redirect) and 443.
2. **Databases and internal services accept traffic from private sources only**: the application's security group, subnet, or VPC, never the internet. The per-database guides' TLS and auth still apply on top; the firewall is a layer, not the control.
3. **SSH is not public.** Restrict port 22 to your addresses, or remove the public rule and use brokered access. AWS SSM Session Manager SSH uses the SSM Agent's outbound TLS connection to Session Manager endpoints and needs no inbound port on the managed node; allow outbound HTTPS 443 to the documented endpoints. GCP IAP TCP forwarding requires a cloud ingress allow from `35.235.240.0/20` (`2600:2d00:1:7::/64` for IPv6 VMs) to SSH's default port 22 or its configured port; where an NSG is applied to the target VM subnet, Azure Bastion requires an inbound SSH rule on default port 22 or a custom port with Standard or Premium SKU. Microsoft's best practice scopes that rule's source to the `AzureBastionSubnet` IP address range. Or use a tailnet ([tailscale.md](tailscale.md)): Tailscale ordinarily needs no inbound internet firewall port, and Tailscale SSH accepts traffic from the tailnet on port 22. As this guide's reasoning, these broker paths avoid a public SSH rule. As this guide's advice, check the host firewall separately; the cited IAP and Bastion pages name no ufw or firewalld rule. Tailscale's page gives an optional one, to help direct connections to a device on its default port: `sudo ufw allow 41641/udp`. Then harden the host per [host.md](host.md).
4. **Default deny, explicit allow.** Start from no inbound rules and add the minimum; review rules whenever a service is retired. Reference security-group IDs rather than IP ranges where the provider supports it, so app-to-database access survives IP changes without widening.
5. **Both layers matter on VMs running Docker**: as this guide's advice, use both the cloud firewall and the host's rules, remembering that Docker documents published container traffic bypassing host UFW settings ([docker.md](docker.md)).
6. **RDP (TCP 3389) is never open to the internet.** As this guide's advice, no security group, VPC firewall rule, firewall policy rule, NSG rule or Azure Virtual Network Manager security admin rule admits an internet source to a port range that includes 3389, whether `0.0.0.0/0`, `::/0`, `Internet`, `*`, `Any` or a set of ranges that together cover the internet; reach RDP through a provider broker or from a named address. As this guide's reading, none of the cited AWS WAF, Google Cloud Armor or Azure Web Application Firewall overview pages mentions RDP, so a WAF does not replace this rule.

   On AWS, the EC2 security group rules reference gives the inbound RDP rule a source of "The public IPv4 address of your computer, or a range of IP addresses in your local network", and Security Hub control EC2.14 fails "if the security group allows ingress from 0.0.0.0/0 or ::/0 to port 3389". Remove a world-open IPv4 rule whose From and To ports are both 3389 with `aws ec2 revoke-security-group-ingress --group-id REPLACE_WITH_GROUP_ID --protocol tcp --port 3389 --cidr 0.0.0.0/0`. The CLI reference says the values you specify must match the existing rule exactly, and that in a default VPC a mismatch returns no error. Revoke a wider port range or an all-protocols (`-1`) rule by its rule ID with `--security-group-rule-ids`, and an IPv6 `::/0` rule with the reference's `--ip-permissions` form, then list the rules again. Fleet Manager Remote Desktop connects to Windows Server instances "using the Remote Desktop Protocol (RDP)" from the Systems Manager console, and AWS says "You are not explicitly required to open any inbound ports to use Remote Desktop." Session Manager port forwarding (`--document-name AWS-StartPortForwardingSession` with `portNumber="3389"`) reaches a Windows node's RDP port. EC2 Instance Connect Endpoint's `aws ec2-instance-connect open-tunnel --instance-id i-1234567890abcdef0 --remote-port 3389 --local-port any-port` (replace `any-port` with a free local port) connects "to a Windows instance without a public IPv4 address or public DNS name". AWS WAF monitors "the HTTP and HTTPS requests that are forwarded to your protected web application resources", such as CloudFront, API Gateway and Application Load Balancer; as this guide's reading, it is not an RDP filter. AWS Network Firewall filters "traffic at the perimeter of your VPC" with Suricata-compatible stateful rules, but its cited overview names no RDP-specific rule, so this guide makes no RDP inspection claim for it.

   On Google Cloud, the default network's pre-populated `default-allow-rdp` rule allows `tcp:3389` from `0.0.0.0/0`, and Google's IAP page says the default SSH and RDP rules "allow SSH and RDP connections from all IP addresses, not only from IAP". Delete it with `gcloud compute firewall-rules delete default-allow-rdp`, the documented `gcloud compute firewall-rules delete RULE_NAME` form. Compute Engine's Windows RDP page says "By default, Compute Engine creates firewall rules that allow RDP access on TCP port 3389" and asks you to verify that they exist; as this guide's advice, do not keep or recreate an internet-sourced rule to satisfy that step. IAP TCP forwarding reaches "Windows instances that don't have an external IP address" with `gcloud compute start-iap-tunnel INSTANCE_NAME 3389 --local-host-port=localhost:LOCAL_PORT --zone=ZONE`, given an ingress allow from `35.235.240.0/20` (`2600:2d00:1:7::/64` for IPv6 VMs) to `tcp:3389`. Cloud Armor's preconfigured WAF rules "mitigate OWASP top 10 web application vulnerability risks". Its security policies attach to load balancer backend services, including the "Regional external passthrough Network Load Balancer (TCP/UDP)", and "permit or deny access to your deployment at the Google Cloud edge"; the cited overview does not mention RDP. Cloud NGFW intrusion detection and prevention scans packets "for configured threat signatures", and its cited overview names no RDP signature. Security Command Center's `OPEN_RDP_PORT` finding reports "A firewall is configured to have an open RDP port that allows generic access."

   On Azure, an NSG rule's source can be "Any, an individual IP address, a CIDR block (for example, 10.0.0.0/24), a service tag, or an application security group"; `Internet` is a service tag, and for `0.0.0.0/0` clients "can use * or Any". Microsoft's network best practices say: "Disable direct RDP and SSH access to your Azure virtual machines from the internet." Azure Bastion provides "RDP/SSH connectivity to your virtual machines directly over TLS", and with it "your virtual machines don't need a public IP address". Where an NSG is applied to the target VM subnet, Bastion needs an inbound rule there on 3389 (or a custom port with Standard or Premium SKU), and Microsoft's best practice is to "scope the source to the AzureBastionSubnet IP address range so that only Bastion can open these ports". Defender for Servers Plan 2 just-in-time access ensures "deny all inbound traffic rules exist for your selected ports in the network security group (NSG) and Azure Firewall rules", and for an approved request allows inbound traffic "from the relevant IP address (or range) for the specified amount of time". Microsoft warns that "If other rules already exist for the selected ports, those existing rules take priority over the new deny all inbound traffic rules", so, as this guide's advice, remove an internet allow on 3389 first; in AWS, the same feature revokes "the relevant rules in the attached EC2 security groups for the selected ports". Azure Web Application Firewall can be deployed with Application Gateway, Application Gateway for Containers, Front Door and, in preview, Azure Content Delivery Network, and protects "your web applications from common exploits and vulnerabilities"; as this guide's reading, it is not an RDP filter. Azure Firewall Premium's IDPS "detects attacks on all ports and protocols for non-encrypted traffic", but the cited page names no RDP signature and does not say whether it treats RDP traffic as encrypted.

## Verify

REASONED: rule-enumeration scope and the one allowed public pattern, per the cited AWS security group rules, Google Cloud VPC firewall rules, Google firewall policy, evaluation-order and gcloud references, Azure network security group rule properties, the cited Session Manager, IAP, Bastion and Tailscale pages, and the Azure security-admin rule and applied-rules pages. No authorized AWS, Google Cloud or Azure account is available in the authoring environment, so no rule inventory was read here, while the fenced commands below passed bash -n and ShellCheck 0.11.0 at marking time with no diagnostics, in an earlier form; for the port-probe block, that form's guard refusals left the subshell with status 0. The rule inventory is now one fence per cloud, and the gate suite's bash -n and ShellCheck 0.11.0 passes cover the current form of those fences and of the port-probe block. Stub runs with no network reached cover the inventory fences and the port-probe block's form before its non-ASCII refusal; no stub run of the port-probe block's current form is recorded here. The Google Cloud and Azure fences exit 2 when their guard refuses an unsubstituted value, and each inventory fence exits 3 if a listing command fails and otherwise 0, because you judge every rule it lists. For a project with no organization, the Google Cloud fence takes `none` in place of the organization ID: it then lists the VPC firewall rules and network firewall policies, skips the hierarchical policy listing and prints an unclassified line saying that hierarchical policies were not listed. Enumerate every inbound rule, then, for each one whose source reaches the internet, confirm that the destination port is 80 or 443 on the front layer, nothing else. Rule 3's administrative SSH access is the one other source that may reach 22, and it is a named address or a documented broker source (an IAP `35.235.240.0/20` rule, its IPv6 range for IPv6 VMs, or an Azure Bastion inbound SSH rule on the target VM subnet where an NSG is applied, is expected; Microsoft recommends scoping the Bastion source to `AzureBastionSubnet`), never `0.0.0.0/0`. These commands list rather than select, because no filter catches the exposure class.

REASONED: cloud-rule inventory and external reachability checks; no exposed/fixed run is recorded in this guide. Expectations follow the cited provider rule documentation, Google firewall policy and evaluation-order references, and the Azure security-admin rule and applied-rules pages; the authoring environment has no authorized cloud accounts or allowed/disallowed probe hosts.

```bash
# AWS, once per region. Every rule, not a selection: no filter catches the exposure class, because
# 0.0.0.0/1 together with 128.0.0.0/1 admits every IPv4 address while matching neither literal, and
# a source can be a prefix list or another security group instead of a CIDR.
(                                       # a subshell, so the exits below end only the subshell
  aws ec2 describe-security-group-rules \
    --query "SecurityGroupRules[].{Group:GroupId,Egress:IsEgress,Proto:IpProtocol,From:FromPort,To:ToPort,V4:CidrIpv4,V6:CidrIpv6,Prefix:PrefixListId,SG:ReferencedGroupInfo.GroupId}" \
    --output table ||
    { echo "aws exit $?: the security group rule listing failed; inconclusive; block exit 3"; exit 3; }
  # read every row whose Egress column reads False. Its source must be a private CIDR, a security
  # group, a prefix list you have resolved and trust, or, where the destination port is 80 or 443,
  # the internet. A public source on any other port is a finding, except the single administrative
  # address rule 3 allows on 22 or rule 6 allows on 3389. A row whose source is 0.0.0.0/0 or ::/0 is rule 6's
  # exposed state when its From/To range includes 3389 or its Proto is -1, which allows all ports. Rows reading True
  # are outbound, a separate question.
  echo "block exit 0; unclassified observation: judge every rule listed above yourself, as the comments in this block describe"
  exit 0
)
```

```bash
# REASONED: Google Cloud rule and policy inventory follows the cited VPC firewall rule, firewall policy,
# evaluation-order and gcloud references; no authorized Google Cloud account is available here.
# Google Cloud, once per project. Whole records, because a table projection drops the enforcement
# state: an enforced world-open rule and the same rule with "disabled": true project identically.
(                                       # a subshell, so your own script arguments are untouched
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_ORG_ID'   # your organization ID, or none for a project with no organization, which skips the hierarchical policy listing: replace inside the quotes, keeping them
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not listing"; exit 2; }
  shift
  [ "$#" -eq 1 ] || { echo "the set -- line needs exactly 1 value; not listing"; exit 2; }
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the organization ID, value 1, an identifier or the word none that its own case checks for white space and control characters and that goes only to gcloud's --organization option and a test against none, never in a host name or URL
  case "$1" in
    ""|*REPLACE_WITH_*|*[[:space:][:cntrl:]]*) echo "substitute your organization ID inside the quotes on the set -- line above; not listing"; exit 2 ;;
  esac
  set -- "$1" 0                         # your organization ID or none, then the block's status so far: 3 (a listing failed, inconclusive) outranks 0
  gcloud compute firewall-rules list --format=json ||
    { echo "gcloud exit $?: the VPC firewall rule listing failed; inconclusive"; set -- "$1" 3; }
  # for each entry with "direction": "INGRESS", "disabled": false and an "allowed" list, work out what
  # its "sourceRanges" actually reach, by the same reasoning as the AWS command above: 0.0.0.0/0 and
  # ::/0 are the obvious cases, and so is any set of ranges that together cover the internet. An entry
  # with "denied" restricts rather than exposes.
  # Rule 6: an enabled allow from such a source whose ports include 3389, or that lists no ports, which
  # covers every port of its protocol, is a finding, such as the default network's default-allow-rdp;
  # 35.235.240.0/20 or 2600:2d00:1:7::/64 (IAP) is an expected source.
  # firewall-rules list displays Compute Engine firewall rules in this project; also enumerate the policy resources:
  if [ "$1" = none ]; then
    echo "unclassified observation: none was given for the organization ID, so hierarchical firewall policies were not listed"
  else
    gcloud compute firewall-policies list --organization="$1" ||   # repeat with --folder=REPLACE_WITH_FOLDER_ID for each relevant folder
      { echo "gcloud exit $?: the hierarchical firewall policy listing failed; inconclusive"; set -- "$1" 3; }
  fi
  gcloud compute network-firewall-policies list ||               # no scope flag lists global and regional policies in this project
    { echo "gcloud exit $?: the network firewall policy listing failed; inconclusive"; set -- "$1" 3; }
  # inspect each hierarchical policy with `gcloud compute firewall-policies describe POLICY_ID --format=json`.
  # inspect each global network policy with `gcloud compute network-firewall-policies describe POLICY_NAME --global --format=json`;
  # for each regional policy, use `gcloud compute network-firewall-policies describe POLICY_NAME --region=REGION --format=json`.
  # Hierarchical policy rules can override or delegate to global network and VPC rules. Read the effective order and matching
  # rule: as this guide's reasoning, a policy allow with an internet source can expose the port even when the VPC list
  # above is clean, unless an earlier rule denies it. Google documents the VPC network's networkFirewallPolicyEnforcementOrder:
  # AFTER_CLASSIC_FIREWALL (default) evaluates hierarchical and regional system policies, VPC rules, then global and
  # regional network policies; BEFORE_CLASSIC_FIREWALL puts global and regional network policies after hierarchical and
  # regional system policies but before VPC rules.
  # A matching allow or deny stops evaluation; goto_next continues it. See
  # https://docs.cloud.google.com/firewall/docs/firewall-policies-rule-eval-order#determine-rule-evaluation
  # and https://docs.cloud.google.com/firewall/docs/firewall-policies-rule-eval-order#default-rule-evaluation
  echo "block exit $2; unclassified observation: judge every rule and policy listed above yourself, as the comments in this block describe"
  exit "$2"
)
```

```bash
# REASONED: Azure rule inventory follows the cited network security group rule properties and the Azure
# security-admin rule and applied-rules pages; no authorized Azure account is available here.
# Azure, once per network security group. JSON, not a table: the table formatter omits array-valued
# columns, so a rule carrying sourceAddressPrefixes rather than sourceAddressPrefix would print an
# empty cell in the exposed state and the safe state alike. --include-default because the platform's
# own rules are inbound rules too, and this step claims to enumerate every one.
(                                       # a subshell, so your own script arguments are untouched
  set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_RESOURCE_GROUP' 'REPLACE_WITH_NSG_NAME'   # the resource group, then the network security group's name: replace inside the quotes, keeping them
  [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not listing"; exit 2; }
  shift
  [ "$#" -eq 2 ] || { echo "the set -- line needs exactly 2 values; not listing"; exit 2; }
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the resource group, value 1, an Azure resource name that its own case checks for white space and control characters and that goes only to az's --resource-group option, never in a host name or URL
  case "$1" in
    ""|*REPLACE_WITH_*|*[[:space:][:cntrl:]]*) echo "substitute your resource group inside the quotes on the set -- line above; not listing"; exit 2 ;;
  esac
  # guard-conventions: allow C5-NON-ASCII-TARGET not a host: the network security group's name, value 2, an Azure resource name that its own case checks for white space and control characters and that goes only to az's --nsg-name option, never in a host name or URL
  case "$2" in
    ""|*REPLACE_WITH_*|*[[:space:][:cntrl:]]*) echo "substitute your network security group's name inside the quotes on the set -- line above; not listing"; exit 2 ;;
  esac
  az network nsg rule list \
    --resource-group "$1" --nsg-name "$2" \
    --include-default --output json ||
    { echo "az exit $?: the network security group rule listing failed; inconclusive; block exit 3"; exit 3; }
  # for each rule with "direction": "Inbound" and "access": "Allow", work out what its
  # "sourceAddressPrefix" and "sourceAddressPrefixes" actually reach: "*", "Internet", "0.0.0.0/0" and
  # "::/0" are the obvious cases, and so is any set of ranges that together cover the internet.
  # Rule 6: an inbound Allow whose destination ports include 3389 from such a source is a finding;
  # the AzureBastionSubnet range is the expected source for Bastion.
  # NSG rules are not the whole story: Azure Virtual Network Manager security admin rules run before NSG rules.
  # Allow continues to NSG evaluation; Always Allow bypasses it; Deny stops traffic. For a target VM
  # whose virtual network has a Virtual Network Manager configuration applied, use the Azure portal:
  # Networking > network interface > Support + troubleshooting > Effective security rules, then select
  # the Azure Virtual Network Manager to inspect its applied security admin rules.
  # As this guide's advice, when none is applied, the NSG review above alone covers that VM.
  # As this guide's reasoning, this check passes when no applied Always Allow from an unauthorized or
  # internet source reaches a restricted port, including SSH's default port 22 or its configured port.
  # Any such rule is a finding even if the NSG list above looks safe; inspect its source, destination,
  # action and port.
  # The cited pages give a portal path for applied rules; this guide has no sourced CLI command to list them.
  echo "block exit 0; unclassified observation: judge every rule listed above, and any applied security admin rules in the portal, yourself"
  exit 0
)
```

- REASONED: disallowed-source port probes and their failure interpretation, per the guide's cited AWS security group rules and Azure network security group rule properties. No authorized cloud endpoints or allowed/disallowed probe hosts are available. bash -n and ShellCheck 0.11.0 exited 0 without diagnostics; original, missing-assignment, short, empty and embedded-placeholder cases printed refusal messages without reaching nc, while a substituted address reached five nc stubs. The bash -n, ShellCheck and stub runs recorded here covered the port-probe block in an earlier form, whose guard refusals left the subshell with status 0. The form with 3389 added, before its non-ASCII refusal, passed bash -n and ShellCheck 0.11.0 without diagnostics in the authoring environment. In stub runs there, the unsubstituted block exited 2 without reaching nc, a substituted address reached six nc stubs (22, 3306, 5432, 6379, 27017 and 3389), an accepted 3389 connection printed a FINDING line and exited 1, and an nc failure with no output or with usage text exited 3, and with nc missing it exited 2. The current form also refuses an address that holds a non-ASCII character with status 2, a message asking for an ASCII IP address or the host's xn-- form and no nc call; no run of it is recorded here. Live exposed connections and fixed refusals/timeouts remain unobserved; local errors are inconclusive. From an address outside the range you administer from:

  REASONED: cloud-rule inventory and external reachability checks; no exposed/fixed run is recorded in this guide. Expectations follow the cited provider rule documentation and Google firewall policy and evaluation-order references; the authoring environment has no authorized cloud accounts or allowed/disallowed probe hosts.

  ```bash
  (                                       # a subshell, so your own script arguments are untouched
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
    command -v nc >/dev/null 2>&1 || { echo "nc is not installed; not probing"; exit 2; }
    set -- "$1" 0 22 3306 5432 6379 27017 3389   # your address, the block's status so far (1, a finding, outranks 3, inconclusive, which outranks 0), then the ports
    while [ "$#" -gt 2 ]; do                # one pass per port; each pass drops the port it probed
      set -- "$(if nc -vz -w 3 "$1" "$3" 2>&1; then printf '\n0'; else printf '\n%s' "$?"; fi)" "$@"
      printf '%s' "${1%$'\n'*}"             # what nc printed; the values above now follow nc's output and exit status
      case "${1##*$'\n'}:${1%$'\n'*}" in
        0:*) echo "FINDING: port $4 accepted a connection from here"; set -- "$2" 1 "${@:5}" ;;
        *:) echo "nc exit ${1##*$'\n'} with no output for port $4: nothing reached the network; inconclusive"
            case "$3" in 1) set -- "$2" 1 "${@:5}" ;; *) set -- "$2" 3 "${@:5}" ;; esac ;;
        *[Uu]sage:*|*"invalid option"*|*"unrecognized option"*|*"illegal option"*)
            echo "nc exit ${1##*$'\n'} with a usage error for port $4: nothing reached the network; inconclusive"
            case "$3" in 1) set -- "$2" 1 "${@:5}" ;; *) set -- "$2" 3 "${@:5}" ;; esac ;;
        *) set -- "$2" "$3" "${@:5}" ;;     # refused, timed out or another error: read the line yourself
      esac
    done
    echo "block exit $2; a failed nc line passes only if it reports a refused or timed-out connection, and a usage error is inconclusive, so read each one yourself"
    exit "$2"
  )
  ```

  Each port must report a refused or timed-out connection; a usage error from `nc` (some netcat variants take one port or a range per invocation) is not a passing result, and neither is exit 1 with no output at all, which is what a denied local socket looks like: in both cases nothing reached the network, so the check is inconclusive rather than passed.
- REASONED: complete address/port coverage and allowed/disallowed controls, per the guide's cited AWS security group rules, Google Cloud VPC firewall rules and Azure network security group rule properties. No authorized cloud endpoints or separate source networks are available. The related shell blocks passed bash -n and ShellCheck 0.11.0 without diagnostics; rejected placeholder cases reached no nc stub and a substituted address reached five. For the port-probe block, the bash -n, ShellCheck and stub runs recorded here used an earlier form, whose guard refusals left the subshell with status 0; the form before its non-ASCII refusal is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes and by the stub runs recorded in the item above. The current form is covered by the gate suite's bash -n and ShellCheck 0.11.0 passes; no stub run of it is recorded here. No real scan ran. Exposed services answer disallowed sources; fixed services answer only allowed sources, corroborated by effective rules, with unused or failed services remaining inconclusive. The `nc` list above is a non-exhaustive spot-check (it includes RDP 3389 but omits application ports such as 8080 or 9200), and a refused or timed-out port only means nothing answered from here, not that the cloud firewall denies it (an allowed port with no listener refuses too). The strongest reachability test is a full-range external scan of every public IPv4 and IPv6 address (for example with nmap, against your own infrastructure only) from a disallowed source: distinguish open, closed, and filtered, since a closed or refused port is not proof the firewall denies it (a port with no listener also reads closed). For each restricted service, confirm it is reachable from its allowed source and unreachable from a disallowed one, and correlate that with the effective firewall rules before crediting the block to the cloud firewall.
- REASONED: rule 6's RDP 3389 check, per the cited AWS security group rules reference and Security Hub EC2.14 control, Google's default-network and IAP TCP forwarding pages, and the Azure NSG overview, Bastion NSG and just-in-time pages. No authorized AWS, Google Cloud or Azure account and no outside probe host were available in the authoring environment, so no inventory or probe ran against a cloud. In the three inventory blocks above, the exposed state is an enabled inbound allow whose port range includes 3389 and whose source reaches the internet, such as an enabled `default-allow-rdp` on Google Cloud. In the fixed state no such rule exists: 3389 is allowed only from a named address, from `35.235.240.0/20` or `2600:2d00:1:7::/64` for IAP, or from the `AzureBastionSubnet` range. From a disallowed source, the port-probe block prints a FINDING line for 3389 and exits 1 in the exposed state, and prints a refused or timed-out line for 3389 in the fixed state. As the item above says, a refused 3389 alone does not prove the firewall denies it, so correlate it with the inventory.

## Sources (checked September 2026)

The month in this heading is the month of the whole-guide documentation pass, and an item that carries its own later "checked" month was rechecked individually after that pass, so the later month applies to that item only.

- AWS Session Manager SSH tunnel (rolling) (checked October 2026): https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-getting-started-enable-ssh-connections.html#session-manager-getting-started-enable-ssh-connections
- AWS Session Manager managed-node outbound HTTPS prerequisites (rolling) (checked October 2026): https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-prerequisites.html#session-manager-prerequisites
- Google Cloud IAP TCP forwarding firewall source and SSH port (rolling) (checked October 2026): https://docs.cloud.google.com/iap/docs/using-tcp-forwarding#create-firewall-rule
- Azure Bastion target VM subnet NSG rule, at 8ef1ae8a3759ddb2ed2e437bf38083aa2268c39f (checked October 2026): https://github.com/MicrosoftDocs/azure-docs/blob/8ef1ae8a3759ddb2ed2e437bf38083aa2268c39f/articles/bastion/bastion-nsg.md#L77-L84
- Azure security-admin actions and NSG evaluation order, at 8ef1ae8a3759ddb2ed2e437bf38083aa2268c39f (checked October 2026): https://github.com/MicrosoftDocs/azure-docs/blob/8ef1ae8a3759ddb2ed2e437bf38083aa2268c39f/articles/virtual-network-manager/concept-security-admins.md#L50-L67
- Azure portal view of applied VM security-admin rules, at 8ef1ae8a3759ddb2ed2e437bf38083aa2268c39f (checked October 2026): https://github.com/MicrosoftDocs/azure-docs/blob/8ef1ae8a3759ddb2ed2e437bf38083aa2268c39f/articles/virtual-network-manager/how-to-view-applied-configurations.md#L70-L100
- Tailscale firewall ports, and the optional `ufw allow 41641/udp` (rolling) (checked December 2026): https://tailscale.com/docs/reference/faq/firewall-ports
- Tailscale SSH tailnet port 22 (rolling) (checked October 2026): https://tailscale.com/docs/features/tailscale-ssh#why-it-matters
- AWS CLI `describe-security-group-rules` (the `IsEgress`, `CidrIpv4`, `CidrIpv6`, `FromPort` and `ToPort` fields): https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-security-group-rules.html
- AWS security group rules (`0.0.0.0/0` as every IPv4 address): https://docs.aws.amazon.com/vpc/latest/userguide/security-group-rules.html
- Google Cloud VPC firewall rules, including the `gcloud compute firewall-rules list --format` projection used above and the `gcloud compute firewall-rules delete RULE_NAME` form (rolling) (checked November 2026): https://docs.cloud.google.com/firewall/docs/using-firewalls
- Azure CLI `az network nsg rule list`: https://learn.microsoft.com/en-us/cli/azure/network/nsg/rule?view=azure-cli-latest
- Azure network security group rule properties (`direction`, `access`, `sourceAddressPrefix`, `sourceAddressPrefixes`): https://learn.microsoft.com/en-us/rest/api/virtualnetwork/network-security-groups/get?view=rest-virtualnetwork-2026-01-01
- AWS managed prefix lists (a rule source that is neither a CIDR nor a security group): https://docs.aws.amazon.com/vpc/latest/userguide/managed-prefix-lists.html
- gcloud output formats, for the `json` format value used above: https://docs.cloud.google.com/sdk/gcloud/reference/topic/formats
- Docker and UFW published-port traffic, at 4e9a5751518ed8223a8dcde53693badddd72604f (checked October 2026): https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/packet-filtering-firewalls.md#L90-L102
- Google Cloud regional network firewall policies (rolling) (checked October 2026): https://docs.cloud.google.com/firewall/docs/firewall-policies-overview#regional_network_firewall_policies
- Google Cloud hierarchical policy resource order and delegation to lower-level rules (rolling) (checked October 2026): https://docs.cloud.google.com/firewall/docs/firewall-policies#resource_hierarchy
- gcloud hierarchical policy list syntax (rolling) (checked October 2026): https://docs.cloud.google.com/sdk/gcloud/reference/compute/firewall-policies/list
- gcloud hierarchical policy describe syntax (rolling) (checked October 2026): https://docs.cloud.google.com/sdk/gcloud/reference/compute/firewall-policies/describe
- gcloud network policy list scope, including unflagged global and regional enumeration (rolling) (checked October 2026): https://docs.cloud.google.com/sdk/gcloud/reference/compute/network-firewall-policies/list
- gcloud network policy describe global/region syntax (rolling) (checked October 2026): https://docs.cloud.google.com/sdk/gcloud/reference/compute/network-firewall-policies/describe
- gcloud Compute Engine firewall-rule list project scope (rolling) (checked October 2026): https://docs.cloud.google.com/sdk/gcloud/reference/compute/firewall-rules/list
- Google Cloud firewall policy evaluation order and enforcement setting (rolling) (checked October 2026): https://docs.cloud.google.com/firewall/docs/firewall-policies-rule-eval-order
- AWS EC2 security group rules reference, RDP 3389 inbound rule source (rolling) (checked November 2026): https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/security-group-rules-reference.html
- AWS Security Hub EC2 controls, EC2.14 on 0.0.0.0/0 or ::/0 to port 3389 (rolling) (checked November 2026): https://docs.aws.amazon.com/securityhub/latest/userguide/ec2-controls.html
- AWS CLI `revoke-security-group-ingress` options (rolling) (checked November 2026): https://docs.aws.amazon.com/cli/latest/reference/ec2/revoke-security-group-ingress.html
- AWS Systems Manager Fleet Manager Remote Desktop, no inbound port required (rolling) (checked November 2026): https://docs.aws.amazon.com/systems-manager/latest/userguide/fleet-manager-remote-desktop-connections.html
- AWS Session Manager port forwarding to 3389 (rolling) (checked November 2026): https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-sessions-start.html
- AWS EC2 Instance Connect Endpoint RDP tunnel (rolling) (checked November 2026): https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/connect-using-eice.html
- AWS WAF protected HTTP and HTTPS resource types (rolling) (checked November 2026): https://docs.aws.amazon.com/waf/latest/developerguide/what-is-aws-waf.html
- AWS Network Firewall overview (rolling) (checked November 2026): https://docs.aws.amazon.com/network-firewall/latest/developerguide/what-is-aws-network-firewall.html
- Google Cloud default network pre-populated rules, including `default-allow-rdp` (rolling) (checked November 2026): https://docs.cloud.google.com/firewall/docs/firewalls
- Google Cloud IAP TCP forwarding, default SSH and RDP rules and RDP tunnelling (rolling) (checked November 2026): https://docs.cloud.google.com/iap/docs/using-tcp-forwarding
- Google Compute Engine RDP to Windows VMs and its default 3389 rules (rolling) (checked November 2026): https://docs.cloud.google.com/compute/docs/instances/connecting-to-windows
- Google Cloud Armor overview, WAF rules and supported load balancers (rolling) (checked November 2026): https://docs.cloud.google.com/armor/docs/cloud-armor-overview
- Google Cloud NGFW intrusion detection and prevention overview (rolling) (checked November 2026): https://docs.cloud.google.com/firewall/docs/about-intrusion-prevention
- Google Security Command Center `OPEN_RDP_PORT` finding (rolling) (checked November 2026): https://docs.cloud.google.com/security-command-center/docs/concepts-vulnerabilities-findings
- Azure network security group overview, rule sources and the `Internet` service tag (rolling) (checked November 2026): https://learn.microsoft.com/en-us/azure/virtual-network/network-security-groups-overview
- Azure network security best practices, disabling direct internet RDP and SSH (rolling) (checked November 2026): https://learn.microsoft.com/en-us/azure/security/fundamentals/network-best-practices
- Azure Bastion overview, RDP over TLS without a VM public IP address (rolling) (checked November 2026): https://learn.microsoft.com/en-us/azure/bastion/bastion-overview
- Azure Bastion NSG rules, 3389 from `AzureBastionSubnet` to the target VM subnet (rolling) (checked November 2026): https://learn.microsoft.com/en-us/azure/bastion/bastion-nsg
- Microsoft Defender for Cloud just-in-time machine access (rolling) (checked November 2026): https://learn.microsoft.com/en-us/azure/defender-for-cloud/just-in-time-access-overview
- Azure Web Application Firewall supported services (rolling) (checked November 2026): https://learn.microsoft.com/en-us/azure/web-application-firewall/overview
- Azure Firewall Premium IDPS (rolling) (checked November 2026): https://learn.microsoft.com/en-us/azure/firewall/premium-features


<!-- version-basis:start -->
## About the AI assistant section below

This generated section holds the recorded versions, claim statuses and source mappings for AI assistants; use [the prompt at the top](#ai-assistant-prompt). This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard.

**Version basis**

AI assistants must compare the versions listed below with current releases and treat this guide as guidance, re-verifying version-specific defaults when newer releases exist.

DEMONSTRATED refers to historical evidence in this guide; REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.

Components (recorded basis):

- aws: AWS security groups and CLI (unknown)
- gcp: Google Cloud firewall and CLI (unknown)
- azure: Azure NSG and CLI (unknown)
- azure-docs: Azure documentation snapshot (8ef1ae8a3759ddb2ed2e437bf38083aa2268c39f)
- docker-docs: Docker Engine networking documentation (4e9a5751518ed8223a8dcde53693badddd72604f)
- tailscale-docs: Tailscale documentation (unknown)

Claims (full source mapping in the JSON block below):

- public-front (REASONED; aws, gcp, azure): Allow internet sources only to the front TLS layer on 80 for redirects and 443; private sources alone reach databases/internal services, with TLS/authentication still required.
- ssh (REASONED; aws, gcp, azure): Restrict 22 to named administrative addresses or documented broker sources, never unrestricted internet ranges.
- ssm (REASONED; aws): SSM SSH uses the agent's outbound TLS connection and needs no inbound port on the managed node; as the AWS Session Manager prerequisites require, allow outbound HTTPS 443 to the documented Systems Manager endpoints.
- iap (REASONED; gcp): IAP requires cloud ingress from 35.235.240.0/20, or 2600:2d00:1:7::/64 for IPv6 VMs, to SSH's default port 22 or its configured port.
- bastion (REASONED; azure, azure-docs, tailscale-docs, gcp): Where an NSG is applied to the target VM subnet, Bastion requires an inbound SSH rule on default port 22 or a custom port with Standard or Premium SKU. Microsoft's best practice scopes that rule's source to the AzureBastionSubnet IP range. A tailnet ordinarily needs no inbound internet firewall port, and Tailscale SSH accepts tailnet traffic on port 22. As this guide's advice, check the host firewall for these paths; the cited IAP and Bastion pages name no ufw or firewalld rule; Tailscale has an optional ufw allow 41641/udp.
- least-access (REASONED; aws, gcp, azure): Start default-deny, add minimum allowances and retire obsolete rules; use security-group references where supported to survive app IP changes.
- docker (REASONED; docker-docs): On VMs running Docker, use both cloud and host firewall layers as this guide's advice; Docker documents that published container traffic bypasses UFW settings, as the linked Docker guide explains.
- verify-aws (REASONED; aws): Per region inspect all inbound rules, protocol/port ranges, IPv4/IPv6 CIDRs, resolved prefix lists and group references; combinations of narrower ranges can still expose the internet.
- verify-gcp (REASONED; gcp): Per project read JSON classic VPC rules, including direction, disabled state, allowed/denied and source ranges; a table can hide whether enforcement is disabled.
- gcp-policies (REASONED; gcp): Also list/describe hierarchical and global/regional network policies and read their effective order. Hierarchical policy rules can override or delegate to global network and VPC rules. The VPC network's networkFirewallPolicyEnforcementOrder defaults to AFTER_CLASSIC_FIREWALL: hierarchical and regional system policies, VPC rules, then global and regional network policies; BEFORE_CLASSIC_FIREWALL puts global and regional network policies after hierarchical and regional system policies but before VPC rules. A matching allow or deny stops evaluation; goto_next continues it. As this guide's reasoning, a policy allow with an internet source can expose a port even when the VPC list is clean, unless an earlier rule denies it.
- verify-azure (REASONED; azure): Per NSG include default rules and read JSON direction/access plus singular/plural source prefixes; tables omit arrays and can conceal exposure.
- azure-admin (REASONED; azure, azure-docs): Azure Virtual Network Manager security admin rules run before NSG rules: Allow continues to NSG evaluation, Always Allow bypasses NSG evaluation, and Deny stops traffic. For a target VM whose virtual network has a Virtual Network Manager configuration applied, review its applied rules in the Azure portal; as this guide's advice, when none is applied, the NSG review alone covers that VM. As this guide's reasoning, this check passes when no applied Always Allow from an unauthorized or internet source reaches a restricted port, including SSH's default port 22 or its configured port; any such rule fails even if the NSG list looks safe. This guide has no sourced CLI command to list applied rules.
- verify-ports (REASONED; aws, gcp, azure): Outside the admin range, spot-check 22, 3306, 5432, 6379, 27017 and 3389; refusal/timeout is expected, while netcat usage errors or silent local failure are inconclusive.
- verify-complete (REASONED; aws, gcp, azure): The spot-check includes RDP 3389 but omits apps such as 8080/9200; scan all public IPv4/IPv6 ports, distinguish open/closed/filtered, and correlate allowed/disallowed controls with effective rules.
- rdp-aws (REASONED; aws): RDP 3389 is never open to the internet. On AWS, scope RDP to your own address (EC2.14 fails 0.0.0.0/0 or ::/0 to 3389) or use Fleet Manager, Session Manager port forwarding or EC2 Instance Connect Endpoint. AWS WAF covers HTTP(S) requests; the cited Network Firewall overview names no RDP rule.
- rdp-gcp (REASONED; gcp): On Google Cloud, delete the default network's default-allow-rdp (0.0.0.0/0 to tcp:3389) and use IAP TCP forwarding with 35.235.240.0/20 or 2600:2d00:1:7::/64 to 3389; OPEN_RDP_PORT flags open RDP. The cited Cloud Armor and Cloud NGFW IPS pages do not mention RDP.
- rdp-azure (REASONED; azure): On Azure, no NSG allow admits Internet, *, Any or 0.0.0.0/0 to 3389; use Bastion with 3389 from AzureBastionSubnet only, or Defender for Servers Plan 2 just-in-time access, whose deny rules yield to existing rules. Azure WAF fronts web applications; the Firewall Premium IDPS page names no RDP signature.
- verify-rdp (REASONED; aws, gcp, azure): An enabled inbound allow covering 3389 from an internet source fails; a named address, the IAP ranges or AzureBastionSubnet pass. The port probe prints FINDING and exits 1 when 3389 accepts from a disallowed source.

````json
{
  "schema": 1,
  "checked": "2026-10-18",
  "documentation_checked": "2026-09",
  "body_sha256": "af5445ccc52c819b64d91663cc53109e8572099c42019263ce565e4e9c107554",
  "components": {
    "aws": {
      "name": "AWS security groups and CLI",
      "basis": "unknown",
      "sources": {
        "s0c459e0aa7a1": "https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-security-group-rules.html",
        "s5594f61a25d6": "https://docs.aws.amazon.com/vpc/latest/userguide/security-group-rules.html",
        "sf8813f7c4057": "https://docs.aws.amazon.com/vpc/latest/userguide/managed-prefix-lists.html",
        "s06a2a8e07062": "https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-getting-started-enable-ssh-connections.html#session-manager-getting-started-enable-ssh-connections",
        "s0f77b30546ee": "https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-prerequisites.html#session-manager-prerequisites",
        "s287bc47939bc": "https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/security-group-rules-reference.html",
        "se917eba16c87": "https://docs.aws.amazon.com/securityhub/latest/userguide/ec2-controls.html",
        "sc5ce02bfeaea": "https://docs.aws.amazon.com/cli/latest/reference/ec2/revoke-security-group-ingress.html",
        "scc1bccd989e5": "https://docs.aws.amazon.com/systems-manager/latest/userguide/fleet-manager-remote-desktop-connections.html",
        "s7046ff8fff0f": "https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-sessions-start.html",
        "sb313b8d6c8e6": "https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/connect-using-eice.html",
        "s75b0771bae45": "https://docs.aws.amazon.com/waf/latest/developerguide/what-is-aws-waf.html",
        "s6d99358b5862": "https://docs.aws.amazon.com/network-firewall/latest/developerguide/what-is-aws-network-firewall.html"
      }
    },
    "gcp": {
      "name": "Google Cloud firewall and CLI",
      "basis": "unknown",
      "sources": {
        "s1c06c98a99c9": "https://docs.cloud.google.com/firewall/docs/using-firewalls",
        "s3a90bf10d4eb": "https://docs.cloud.google.com/sdk/gcloud/reference/topic/formats",
        "s68e82eab648c": "https://docs.cloud.google.com/firewall/docs/firewall-policies-overview#regional_network_firewall_policies",
        "s633352524069": "https://docs.cloud.google.com/firewall/docs/firewall-policies#resource_hierarchy",
        "sbfb2e25c9059": "https://docs.cloud.google.com/sdk/gcloud/reference/compute/firewall-policies/list",
        "s12d2856bf552": "https://docs.cloud.google.com/sdk/gcloud/reference/compute/firewall-policies/describe",
        "sef4965908f7b": "https://docs.cloud.google.com/sdk/gcloud/reference/compute/network-firewall-policies/list",
        "s652edf39de2a": "https://docs.cloud.google.com/sdk/gcloud/reference/compute/network-firewall-policies/describe",
        "s57189bff8b8f": "https://docs.cloud.google.com/sdk/gcloud/reference/compute/firewall-rules/list",
        "sd9ee642a0bff": "https://docs.cloud.google.com/firewall/docs/firewall-policies-rule-eval-order",
        "s7e6eda97f950": "https://docs.cloud.google.com/iap/docs/using-tcp-forwarding#create-firewall-rule",
        "s2c8b7ee2152e": "https://docs.cloud.google.com/firewall/docs/firewalls",
        "s2c425bc1af2c": "https://docs.cloud.google.com/iap/docs/using-tcp-forwarding",
        "sa9c8c83a772e": "https://docs.cloud.google.com/compute/docs/instances/connecting-to-windows",
        "s741cdfecce29": "https://docs.cloud.google.com/armor/docs/cloud-armor-overview",
        "s51a9053ea335": "https://docs.cloud.google.com/firewall/docs/about-intrusion-prevention",
        "s56eb181055c1": "https://docs.cloud.google.com/security-command-center/docs/concepts-vulnerabilities-findings"
      }
    },
    "azure": {
      "name": "Azure NSG and CLI",
      "basis": "unknown",
      "sources": {
        "sfdd568ca0dea": "https://learn.microsoft.com/en-us/cli/azure/network/nsg/rule?view=azure-cli-latest",
        "s3d55deda04f8": "https://learn.microsoft.com/en-us/rest/api/virtualnetwork/network-security-groups/get?view=rest-virtualnetwork-2026-01-01",
        "sdcde1d24a25a": "https://learn.microsoft.com/en-us/azure/virtual-network/network-security-groups-overview",
        "s8686eacfabe1": "https://learn.microsoft.com/en-us/azure/security/fundamentals/network-best-practices",
        "sd51bcd6e1a21": "https://learn.microsoft.com/en-us/azure/bastion/bastion-overview",
        "s4e292b3bbcdb": "https://learn.microsoft.com/en-us/azure/bastion/bastion-nsg",
        "s5811075d29ef": "https://learn.microsoft.com/en-us/azure/defender-for-cloud/just-in-time-access-overview",
        "sf4c15f1fa410": "https://learn.microsoft.com/en-us/azure/web-application-firewall/overview",
        "sfef839169000": "https://learn.microsoft.com/en-us/azure/firewall/premium-features"
      }
    },
    "azure-docs": {
      "name": "Azure documentation snapshot",
      "basis": "8ef1ae8a3759ddb2ed2e437bf38083aa2268c39f",
      "sources": {
        "s6d46120d991b": "https://github.com/MicrosoftDocs/azure-docs/blob/8ef1ae8a3759ddb2ed2e437bf38083aa2268c39f/articles/bastion/bastion-nsg.md#L77-L84",
        "s03ca867c4276": "https://github.com/MicrosoftDocs/azure-docs/blob/8ef1ae8a3759ddb2ed2e437bf38083aa2268c39f/articles/virtual-network-manager/concept-security-admins.md#L50-L67",
        "s382379ec555c": "https://github.com/MicrosoftDocs/azure-docs/blob/8ef1ae8a3759ddb2ed2e437bf38083aa2268c39f/articles/virtual-network-manager/how-to-view-applied-configurations.md#L70-L100"
      }
    },
    "docker-docs": {
      "name": "Docker Engine networking documentation",
      "basis": "4e9a5751518ed8223a8dcde53693badddd72604f",
      "sources": {
        "sb5ca9f87b1f3": "https://github.com/docker/docs/blob/4e9a5751518ed8223a8dcde53693badddd72604f/content/manuals/engine/network/packet-filtering-firewalls.md#L90-L102"
      }
    },
    "tailscale-docs": {
      "name": "Tailscale documentation",
      "basis": "unknown",
      "sources": {
        "scf48029376f6": "https://tailscale.com/docs/reference/faq/firewall-ports",
        "s44f0b2a0a8ba": "https://tailscale.com/docs/features/tailscale-ssh#why-it-matters"
      }
    }
  },
  "claims": {
    "public-front": {"text": "Allow internet sources only to the front TLS layer on 80 for redirects and 443; private sources alone reach databases/internal services, with TLS/authentication still required.", "components": ["aws", "gcp", "azure"], "sources": ["aws:s5594f61a25d6", "gcp:s1c06c98a99c9", "azure:s3d55deda04f8"], "status": "REASONED"},
    "ssh": {"text": "Restrict 22 to named administrative addresses or documented broker sources, never unrestricted internet ranges.", "components": ["aws", "gcp", "azure"], "sources": ["aws:s5594f61a25d6", "gcp:s1c06c98a99c9", "azure:s3d55deda04f8"], "status": "REASONED"},
    "ssm": {"text": "SSM SSH uses the agent's outbound TLS connection and needs no inbound port on the managed node; as the AWS Session Manager prerequisites require, allow outbound HTTPS 443 to the documented Systems Manager endpoints.", "components": ["aws"], "sources": ["aws:s5594f61a25d6", "aws:s06a2a8e07062", "aws:s0f77b30546ee"], "status": "REASONED"},
    "iap": {"text": "IAP requires cloud ingress from 35.235.240.0/20, or 2600:2d00:1:7::/64 for IPv6 VMs, to SSH's default port 22 or its configured port.", "components": ["gcp"], "sources": ["gcp:s1c06c98a99c9", "gcp:s7e6eda97f950"], "status": "REASONED"},
    "bastion": {"text": "Where an NSG is applied to the target VM subnet, Bastion requires an inbound SSH rule on default port 22 or a custom port with Standard or Premium SKU. Microsoft's best practice scopes that rule's source to the AzureBastionSubnet IP range. A tailnet ordinarily needs no inbound internet firewall port, and Tailscale SSH accepts tailnet traffic on port 22. As this guide's advice, check the host firewall for these paths; the cited IAP and Bastion pages name no ufw or firewalld rule; Tailscale has an optional ufw allow 41641/udp.", "components": ["azure", "azure-docs", "tailscale-docs", "gcp"], "sources": ["azure:s3d55deda04f8", "azure-docs:s6d46120d991b", "tailscale-docs:scf48029376f6", "tailscale-docs:s44f0b2a0a8ba", "gcp:s7e6eda97f950"], "status": "REASONED"},
    "least-access": {"text": "Start default-deny, add minimum allowances and retire obsolete rules; use security-group references where supported to survive app IP changes.", "components": ["aws", "gcp", "azure"], "sources": ["aws:s5594f61a25d6", "gcp:s1c06c98a99c9", "azure:s3d55deda04f8"], "status": "REASONED"},
    "docker": {"text": "On VMs running Docker, use both cloud and host firewall layers as this guide's advice; Docker documents that published container traffic bypasses UFW settings, as the linked Docker guide explains.", "components": ["docker-docs"], "sources": ["docker-docs:sb5ca9f87b1f3"], "status": "REASONED"},
    "verify-aws": {"text": "Per region inspect all inbound rules, protocol/port ranges, IPv4/IPv6 CIDRs, resolved prefix lists and group references; combinations of narrower ranges can still expose the internet.", "components": ["aws"], "sources": ["aws:s0c459e0aa7a1", "aws:s5594f61a25d6", "aws:sf8813f7c4057"], "status": "REASONED", "verify": [1]},
    "verify-gcp": {"text": "Per project read JSON classic VPC rules, including direction, disabled state, allowed/denied and source ranges; a table can hide whether enforcement is disabled.", "components": ["gcp"], "sources": ["gcp:s1c06c98a99c9", "gcp:s3a90bf10d4eb"], "status": "REASONED", "verify": [2]},
    "gcp-policies": {"text": "Also list/describe hierarchical and global/regional network policies and read their effective order. Hierarchical policy rules can override or delegate to global network and VPC rules. The VPC network's networkFirewallPolicyEnforcementOrder defaults to AFTER_CLASSIC_FIREWALL: hierarchical and regional system policies, VPC rules, then global and regional network policies; BEFORE_CLASSIC_FIREWALL puts global and regional network policies after hierarchical and regional system policies but before VPC rules. A matching allow or deny stops evaluation; goto_next continues it. As this guide's reasoning, a policy allow with an internet source can expose a port even when the VPC list is clean, unless an earlier rule denies it.", "components": ["gcp"], "sources": ["gcp:s1c06c98a99c9", "gcp:s68e82eab648c", "gcp:s633352524069", "gcp:sbfb2e25c9059", "gcp:s12d2856bf552", "gcp:sef4965908f7b", "gcp:s652edf39de2a", "gcp:s57189bff8b8f", "gcp:sd9ee642a0bff"], "status": "REASONED", "verify": [2]},
    "verify-azure": {"text": "Per NSG include default rules and read JSON direction/access plus singular/plural source prefixes; tables omit arrays and can conceal exposure.", "components": ["azure"], "sources": ["azure:sfdd568ca0dea", "azure:s3d55deda04f8"], "status": "REASONED", "verify": [3]},
    "azure-admin": {"text": "Azure Virtual Network Manager security admin rules run before NSG rules: Allow continues to NSG evaluation, Always Allow bypasses NSG evaluation, and Deny stops traffic. For a target VM whose virtual network has a Virtual Network Manager configuration applied, review its applied rules in the Azure portal; as this guide's advice, when none is applied, the NSG review alone covers that VM. As this guide's reasoning, this check passes when no applied Always Allow from an unauthorized or internet source reaches a restricted port, including SSH's default port 22 or its configured port; any such rule fails even if the NSG list looks safe. This guide has no sourced CLI command to list applied rules.", "components": ["azure", "azure-docs"], "sources": ["azure:s3d55deda04f8", "azure-docs:s03ca867c4276", "azure-docs:s382379ec555c"], "status": "REASONED", "verify": [3]},
    "verify-ports": {"text": "Outside the admin range, spot-check 22, 3306, 5432, 6379, 27017 and 3389; refusal/timeout is expected, while netcat usage errors or silent local failure are inconclusive.", "components": ["aws", "gcp", "azure"], "sources": ["aws:s5594f61a25d6", "gcp:s1c06c98a99c9", "azure:s3d55deda04f8"], "status": "REASONED", "verify": [4]},
    "verify-complete": {"text": "The spot-check includes RDP 3389 but omits apps such as 8080/9200; scan all public IPv4/IPv6 ports, distinguish open/closed/filtered, and correlate allowed/disallowed controls with effective rules.", "components": ["aws", "gcp", "azure"], "sources": ["aws:s5594f61a25d6", "gcp:s1c06c98a99c9", "azure:s3d55deda04f8"], "status": "REASONED", "verify": [4]},
    "rdp-aws": {"text": "RDP 3389 is never open to the internet. On AWS, scope RDP to your own address (EC2.14 fails 0.0.0.0/0 or ::/0 to 3389) or use Fleet Manager, Session Manager port forwarding or EC2 Instance Connect Endpoint. AWS WAF covers HTTP(S) requests; the cited Network Firewall overview names no RDP rule.", "components": ["aws"], "sources": ["aws:s287bc47939bc", "aws:se917eba16c87", "aws:sc5ce02bfeaea", "aws:scc1bccd989e5", "aws:s7046ff8fff0f", "aws:sb313b8d6c8e6", "aws:s75b0771bae45", "aws:s6d99358b5862"], "status": "REASONED"},
    "rdp-gcp": {"text": "On Google Cloud, delete the default network's default-allow-rdp (0.0.0.0/0 to tcp:3389) and use IAP TCP forwarding with 35.235.240.0/20 or 2600:2d00:1:7::/64 to 3389; OPEN_RDP_PORT flags open RDP. The cited Cloud Armor and Cloud NGFW IPS pages do not mention RDP.", "components": ["gcp"], "sources": ["gcp:s1c06c98a99c9", "gcp:s2c8b7ee2152e", "gcp:s2c425bc1af2c", "gcp:sa9c8c83a772e", "gcp:s741cdfecce29", "gcp:s51a9053ea335", "gcp:s56eb181055c1"], "status": "REASONED"},
    "rdp-azure": {"text": "On Azure, no NSG allow admits Internet, *, Any or 0.0.0.0/0 to 3389; use Bastion with 3389 from AzureBastionSubnet only, or Defender for Servers Plan 2 just-in-time access, whose deny rules yield to existing rules. Azure WAF fronts web applications; the Firewall Premium IDPS page names no RDP signature.", "components": ["azure"], "sources": ["azure:sdcde1d24a25a", "azure:s8686eacfabe1", "azure:sd51bcd6e1a21", "azure:s4e292b3bbcdb", "azure:s5811075d29ef", "azure:sf4c15f1fa410", "azure:sfef839169000"], "status": "REASONED"},
    "verify-rdp": {"text": "An enabled inbound allow covering 3389 from an internet source fails; a named address, the IAP ranges or AzureBastionSubnet pass. The port probe prints FINDING and exits 1 when 3389 accepts from a disallowed source.", "components": ["aws", "gcp", "azure"], "sources": ["aws:s287bc47939bc", "aws:se917eba16c87", "gcp:s2c8b7ee2152e", "gcp:s2c425bc1af2c", "azure:sdcde1d24a25a", "azure:s4e292b3bbcdb", "azure:s5811075d29ef"], "status": "REASONED", "verify": [1, 2, 3, 4]}
  }
}
````
<!-- version-basis:end -->
