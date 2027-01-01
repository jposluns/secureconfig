# Updating the guides and checking them for drift

`SKILL.md` sends you here before you run either script in `scripts/`. Its limits on when to run
them, on verifying a drift and on who files an issue apply throughout this file.

This file is part of the installed skill, like `SKILL.md` and the scripts. `scripts/update-guides.sh`
replaces the guides in `references/` and the recorded version, and leaves this file, the scripts and
the rest of `SKILL.md` as they were installed. To refresh those, reinstall the plugin or copy the
skill folder again.

## Why the guides exist

Publicly reachable services built with AI assistance are routinely deployed on plain HTTP with no
authentication. The guides close that gap.

## Updating the bundled guides

The guides are bundled so this skill works with no network, which means they are frozen at the
version in `SKILL.md`'s `metadata.version` (and in `plugin.json` in a plugin install). Run
`scripts/update-guides.sh` only when the user asks for an update, and only when you have network.

It works in a plugin install and in a skill-only install, which has no `plugin.json`. It downloads
the guides of the latest published release, never the moving `main` branch, replaces the bundled
copies and re-pins that version in `metadata.version` and in `plugin.json` where there is one. It
refuses when the two disagree, and it never installs an older release than the one bundled.

One `python3 -I` program reads the manifest once and accepts only a small manifest, with no NUL or
CR byte, of well-formed digest lines for `.md` guides. After the fetch it checks each guide's SHA-256
against that read and refuses a missing or an extra file. The bundle is replaced only once all of
them match, so an update that fails before that replacement, on a fetch or a digest, leaves the
working bundle exactly as it was.

## Checking the guides for newer upstream releases

The bundled guides are frozen at the version in `metadata.version`, and each guide's version-basis
block records the release of each component it was written against. Only when the user permits
network egress, run `python3 scripts/check-updates.py --check-online` from this skill's folder to
find the guides whose upstream has published a newer release than that recorded basis.

Without `--check-online` the script makes no network request and only lists what it would check.
With it, the script asks GitHub's API for each upstream repository's latest release, using
`GITHUB_TOKEN` or `GH_TOKEN` when either is set, and `--guide NAME` limits the run to the guides
that matter to the deployment.

It prints a report in four groups (currency drift, major available, could not check, and not
automatically checkable) with a prefilled issue link for each drift or major row. It skips the
cases it can detect that it cannot establish: no github.com blob, tree or releases source,
sources in more than one GitHub repository, a basis that is not a clean dotted-numeric release
(such as a commit or a range), and a failed, rate-limited, draft or pre-release answer. Those
are listed for a manual check and never reported as drift.

## Before you report a drift

A reported drift is a prompt to verify, not a certainty. A repository that releases several
packages under plain version tags with no package prefix can return a latest release that is
not this component's, and the script does not look for an issue that is already open for the
same drift.

Drift means only that a newer upstream release exists, not that the guide is wrong. First confirm
that the newer release is this component's, and check any default that matters against the linked
vendor page rather than trusting the bundled copy, or say that you could not verify it. Then tell
the user which guides it affects, and share the issue links so the maintainer can update the guide.

## Filing an issue

Never file an issue yourself: only the user files one, from their own terminal. The script files
issues only from an interactive terminal: when standard input is not one, `--file` asks nothing,
files nothing and points to the report links. So when the user asks for the issues to be filed with
their own authenticated `gh` or token, give them the `--check-online --file` command to run in their
own terminal. The script then asks for a typed `yes` before each issue and otherwise files nothing.
