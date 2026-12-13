# Security policy

secureconfig publishes deployment-exposure hardening guides, all licensed under the Apache License
2.0, and the site template's copied files are under the Apache License 2.0 too. The template's
fonts are under the SIL Open Font License 1.1, and its GitHub, LinkedIn and ORCID marks are their
owners' trademarks, as `NOTICE.md` records. The Apache License 2.0 grants no permission for the project
names the template's logos carry or the projects' domain names beyond its section 6. The guides are
documentation; the code that ships is the Agent Plugin under `plugin/` and
the helper scripts under `tools/` and `scripts/`, and the site serves the
template's copy, rail and scheme scripts from `site/assets/baseline/`.

## Reporting a vulnerability

Report privately through GitHub's private vulnerability reporting: open the repository's **Security**
tab and choose **Report a vulnerability**, which opens a private advisory rather than a public issue.
GitHub adds you to that advisory as a collaborator, so the discussion stays between you and the
maintainers. Please do not open a public issue for a security report.

Private reporting has to be enabled on the repository for that button to appear. If it is not there,
report by email as below, or open a regular issue asking only for a private security contact, with
no vulnerability details, and the maintainer will follow up.

You can also report by email to jeff@posluns.ca, the contact that
<https://secureconfig.ai/.well-known/security.txt> publishes. The maintainer's vulnerability
disclosure policy is at <https://posluns.ca/security/>, and security.txt names
<https://posluns.ca/security/pgp-key.txt> as the key for an encrypted report.

Helpful things to include: the affected guide, script, or file; the exact commit; what a reader or a
running system would do wrong as a result; and how you confirmed it. A proof of concept helps, but a
clear description of the defect is enough.

## What is in scope

This policy covers defects in secureconfig's own guidance and code, not vulnerabilities in the
third-party products the guides document; report those to their respective vendors. Examples of
in-scope issues:

- A guide that instructs a reader to apply an insecure configuration, or a Verify step that passes
  while the exposure it is meant to catch is still live.
- A plugin or helper script that writes outside its intended path, executes untrusted input, or
  mishandles a secret.
- An invented flag, a stale default, or a broken command that a reader would copy onto an
  internet-facing system.

Documentation accuracy is a security property here, because a reader copies these configurations onto
systems that face the internet, so a factual defect that could lead a reader to deploy insecurely is
in scope. Ordinary editorial corrections are welcome as normal issues or pull requests instead.

## Handling and supported versions

Reports are triaged privately. A confirmed issue is fixed through the normal pull-request and gate
process, and the advisory names the affected and fixed commits; you are credited unless you ask
otherwise. `main` is the release branch, moved only at releases, and each release is versioned
major.minor.patch, starting at `1.1.0`; earlier versions were `1.0.<pull request number>`.
Releases are GitHub releases on `v<major>.<minor>.<patch>` tags, each naming the commit `main`
moves to, and are cut on completion of major milestones or on demand, on no fixed schedule. A
published release's tag is never moved, so a fix reaches `main` and a release only when a later
release that includes it is cut. An installed plugin bundle or a copied guide must be refreshed
from a release that includes the fix, or from `main` once it has moved to that release, to pick up
a correction. CONTRIBUTING.md's "Releasing" section says what a release holds and how to
verify its assets and checksums.
