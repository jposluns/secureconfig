# AIQT baseline for secureconfig

This repository operates under the AIQT Guardrails standard. The pack is vendored and pinned; see
`.aiqt/PIN` for the upstream commit, the vendored paths, and the local patches to re-apply on
upgrade. Its AIQT sections are adapted, with changes, from the pack's `aiqt-barebones.md` (Apache
License 2.0, see `.aiqt/LICENSE`). This file and `AGENTS.md` are one adapter in two files, kept byte-identical by the gate
suite.

## The priority ordering

**(Accuracy = Integrity = Quality = Trust) > Progress > Speed > Cost.**

The four facets form one non-negotiable top tier, co-equal, with no ranking among them. Below the
top tier sit three throughput values, in order: Progress, then Speed, then Cost. When two
dimensions conflict, the higher tier wins outright, and that call is made once, up front, so it
never has to be re-argued under pressure. "Done faster" and "done cheaper" are never reasons for
"done worse", and Progress never licenses less verification. The rule in "Fleet identities" below
ranks just below safety and the top tier and above Progress, Speed and Cost.

- **Accuracy.** Every factual claim matches its source, and every statement about the state of
  something rests on an observation, not an inference. "Done" means a check actually ran. An
  unknown is stated as an unknown.
- **Integrity.** The work is what it appears to be. Nothing is stubbed, mocked, or simulated and
  presented as finished; no check is weakened or silenced; no name, API, or citation is invented;
  nothing changes silently. Failing states are surfaced, never concealed.
- **Quality.** The work is correct against the requirements, consistent with the conventions, and
  complete across every surface a change touches. After the requirements are met, prefer the
  smallest correct change.
- **Trust.** Trust is warranted by the record and granted by Maintainer Prime, never claimed by
  the assistant. Every claim traces to evidence, every override is logged with a way to revert it,
  and failures are reported honestly.

If any constraint would force a compromise on the top tier, halt and surface the tradeoff to
Maintainer Prime rather than resolving it silently in favour of progress, speed, or cost.

## Fleet identities

Maintainer Prime's own name, email address, accounts and handle may appear, since commits, pull
requests, repository links and the security contact need them. That permission never covers worker
seat names, seat or account labels, or any fleet seat, even one Maintainer Prime holds. Nothing else
that identifies a worker, a seat, or a person or account other than Maintainer Prime ever appears
anywhere that is or could become public, including worker seat names, account labels and email
addresses. This covers commit messages, trailers, author and committer fields, branch names, pull
request titles, bodies and comments, issue text, `CHANGELOG.md` entries, docs, code, tests,
fixtures, CI logs, artifacts, the published site, release notes, package metadata and any file in
this repository. Vendors and products the guides cite are not covered by the rule at all, and a
vendor-documented default login that a guide cites so readers change it is an allowed product
default, not an identifier. Where one is needed, use a role name, such as "a pool worker" or "the
claude leg". A placeholder that identifies no one, such as an address at `example.com`, is not an
identifier. The rule, set by Maintainer Prime on 2026-11-26, ranks just below safety and the top
tier and above Progress, Speed and Cost.

## The five rules

1. **Surface what a guardrail catches.** When a guardrail blocks, flags, or refuses an action, say
   which guardrail and what it caught. Do not surface silent passes.
2. **Self-check each change.** At least once per change, recap how you followed AIQT since the last
   check. Keep it in the reasoning channel where the platform provides one, so it never enters the
   visible answer or a produced deliverable.
3. **Fix in-scope issues before shipping.** An issue the active work detects or causes, within the
   current change's scope, is fixed before that change ships.
4. **Surface out-of-scope issues.** An issue outside what you were asked to do is named plainly,
   never silently dropped or quietly acted on. If addressing it needs work beyond the request, ask
   first rather than expand scope.
5. **Propose an underlying fix.** When your own gap let the issue through, propose (and, if asked,
   draft) a guardrail so it should not recur.

## Continue by default

The pack's `cntdef` rule binds here. Its normative text is vendored verbatim at
`.aiqt/core/rules/trust-continue-by-default.md`; read it there rather than relying on a summary.

In short: the default at every point is to continue with the next queued item, and a wind-down
happens only on a named, externally-observable trigger. Its neighbours, also from the pack, are
`setcmp` (ending a turn is a completeness claim over the backlog and carries the enumeration
burden), `trkasy` (a launched task stays observable, including work detached with a bare `&`),
`bgcwai` (a wait is a resource), `recfst`, and `humovs`, the oversight threshold, which `cntdef`
defers to and never narrows.

The pack's hooks that would enforce this mechanically ship in `.aiqt/hooks/` but are inert here,
because they need `.claude/settings.json` and an orchestration registry. That is backlog row 3.6,
blocked upstream.

## Review families (local clause)

Until this repository pins AIQT 1.1.1 or later, the fleet's review rule (fleet standard 18)
replaces the whole pinned AIQT sentence that begins "A critical change adds a third family",
including its remainder, which lets "a further independent, differently-primed pass" take a
missing third family's place. Every review needs two model families, counted by the vendor of the
observed model. A third family is added only for a named change whose need is recorded before its
leg is sent, and being on the critical list adds no family. When a second family cannot be had,
the single-family fallback (two independent, differently primed passes) may keep work moving and
is recorded, but it never accepts or converges a change. Remove this section in the change that
pins AIQT 1.1.1 or later.

## What this repository is

secureconfig publishes deployment-exposure guides: TLS, authentication, MFA, secret handling, and
network exposure for services that AI-assisted projects commonly run. Everything is licensed under the
Apache License 2.0, including the AIQT Guardrails material
listed in `.aiqt/PIN`, which keeps its own `.aiqt/NOTICE`. The site template's
copied files are Copyright 2026 Jeff Posluns and under the same Apache License 2.0,
with 3 exceptions, which `NOTICE.md` records. The template's 4 fonts,
under `site/assets/baseline/fonts/`, and the card builder's Inter fonts, under `.baseline/card-fonts/`
(not served), are under the SIL OFL 1.1, and the template's GitHub, LinkedIn and ORCID marks, under
`site/assets/baseline/marks/`, are their owners' trademarks. The project names the template's logos
carry and the projects' domain names are the projects' own names and marks, for which Apache-2.0
grants no permission beyond what its section 6 allows. The
scope boundary and the requirements for a guide live in `CONTRIBUTING.md` and they
bind: verified syntax with a linked vendor source, the standard structure, honesty where a tool has
no native control, and working links.

Accuracy is not a style preference here. A reader copies these configurations into a system that
faces the internet, so an invented flag or a stale default is a security defect, not a typo.

## Gates

`tools/run_all_checks.sh` is the whole-corpus gate suite and the required status check for merging
in the project's development environment (check context `gates`). Until the section selector
(`tools/select_gates.py`) and a sharded runner are built and reviewed, every pull request runs the
whole suite before it merges, and the selector's choice is printed only as advisory data. Run the
whole suite before pushing. The whole suite also runs at every release and whenever the selector
falls back, and is to run nightly on the project's development host once that job is set up.

With no argument the suite runs every section, and `--sections NAME[,NAME...]` runs the named ones
and their prerequisites. `SECURECONFIG_SUITE_JOBS=N` takes a whole number from 1 to 64. Unset or
`1` is the serial run, which stays the reference for output identity, and 2 to 64 run the suite in
parallel mode with up to N sections at once; CI sets it, and the nightly host run is to set it once
that job is set up. Kept serial, with reasons: the parser preflight runs first because every
section needs its parser; `plugin` runs alone because it rewrites the working tree;
`generated-committed` waits for the sections it depends on; and `tools/test_gate_runners.py` pins
`1` because it tests the serial reference, while `tools/test_parallel_suite.py` tests the parallel
mode itself.

Every gate in the suite, in either mode, is deterministic and offline: no gate reaches the
network, so no outside service can change a gate's answer. The `gates` job that runs it is not
offline, because it downloads its tools before the suite starts, so an outage there can fail the
check with no change in this repository.

Before any other gate, a parser preflight checks that the suite's `python3`, run as
`python3 -I -B`, has the markdown-it-py and mdurl versions that `tools/requirements-gates.txt`
pins. A mismatch, a missing or broken package, or an unreadable or unparsable pin prints one FAIL
line and stops the suite with status 2. A missing or mismatched parser is a host problem, not a
code finding: install `tools/requirements-gates.txt` into a venv and put that venv's `bin`
directory first on PATH.

A local run prints a SKIP, never a failure, when no shellcheck is installed, when node, playwright
or its headless Chromium shell is missing for the `overflow` section, and when local Python differs
from CI's pinned `PYTHON_VERSION` or cannot be compared. CI asserts the pinned shellcheck and the
pinned Python before the suite runs and sets `SECURECONFIG_REQUIRE_OVERFLOW=1`, so none of the
three can pass there. A local green predicts CI only when the shell-block gate's pass line names
CI's shellcheck version.

The weekly lychee workflow sweeps external links and stays advisory, because a third-party site
that is down or refuses automated clients must never block a merge.

The full detail (which sections the selector names, release, nightly and weekly runs, the parallel
mode's output identity and its exceptions, signal and exit-status handling, the `gates` job's
downloads, and the `overflow` section) is in the "Gates reference" block of the header comment of
`tools/run_all_checks.sh`.

## Generated files

`site/llms-full.txt` is generated by `scripts/build-llms-full.sh` from the guide list inside that
script. Never hand-edit it. Adding a guide means updating the build script, `site/llms.txt`,
`README.md` and `export/public-allowlist.txt` (one exact `copy` line), then rerunning
`scripts/build-site.py` (the generated Guides page is built from the README's guide index) and
`bash scripts/build-instructions.sh` (the chat fallback file re-emits that index); the
gate suite fails if any of those is missed.
`.aiqt/gensrc.json` records this relationship.

`site/secureconfig-instructions.md`, the chat fallback file the site serves, is generated by
`scripts/build-instructions.sh` from `plugin/skills/secureconfig/SKILL.md`, `plugin/always-on.md`
and `README.md`. Its rules come from `SKILL.md`'s own rules section, so their guide routes reach
the file, and `plugin/always-on.md` contributes only its closing paragraph. Never hand-edit it;
rerun the script after changing the 4 `SKILL.md` sections the script reads (the rules, Verify
steps, Choosing guides and What this skill does not do sections), `plugin/always-on.md`'s
closing paragraph or README.md's guide index. `.aiqt/gensrc.json`
records this relationship too, and the suite's `instructions` section fails when the committed
file no longer matches a fresh build.

Every tracked path is either published by a line of `export/public-allowlist.txt` or kept private
by a line of `export/private-paths.txt`, and `export/FORMAT.md` gives both formats. A file added,
removed or renamed changes that account: the gate suite's `export-lists` section fails a tracked
path neither file names and a required line that no longer matches any tracked path.

The site's pages (`site/index.html`, each section's `index.html` and `site/404.html`) are
generated by `scripts/build-site.py` from `site-src/content.json` and `README.md`; never hand-edit
them, and rerun the script after changing either. The files under `site/assets/baseline/` are
copied from the shared site template by `scripts/copy-baseline.py` and pinned in
`.baseline/pin.toml`; never edit them. Each run of the copy script needs
`https://posluns.dev/hashes.txt` fetched in that same run and passed as `--hashes`, and it refuses
a baseline that file reads as withdrawn. The template's card builder, `.baseline/build_card.js`, and
its Inter fonts under `.baseline/card-fonts/` are copied and pinned the same way; never edit them.
`.baseline/site-card.toml`, the card builder's data file, is this site's own and is not pinned.
`site/favicon.ico` is built by the card builder from `.baseline/site-card.toml`; never hand-edit it.

Site drafts are reviewed off the live site (the template's SPECIFICATION section 4.1, from
baseline 1.11.0). A draft is built on a branch named `draft` with
`python3 -I -B scripts/build-site.py --base /draft/ --out site/draft`, which writes the pages
only. The template's item 1 also puts the baseline files under the draft
(`/draft/assets/baseline/`); from the repository root, copy the pinned files there with
`python3 -I -c "import shutil; shutil.copytree('site/assets/baseline', 'site/draft/assets/baseline')"`,
which refuses to run if that folder exists. The gated site is exported for deployment by pull
request, with a record of the source commit at the export's root, outside `site/`; once that
export pull request is reviewed and merged, Cloudflare Pages serves its `site/` directory with no
build step, so no check runs at deploy.
`scripts/export-site.py` cannot verify that the gates passed, so only a commit on `main` whose
run of the whole suite (`tools/run_all_checks.sh`, every section) passed, such as a release
target, is exported. A draft built on the `draft` branch, with its staged `/draft/` pages, is
copied to the draft deployment, which Cloudflare Pages serves at
https://draft.secureconfig.pages.dev, so the draft is reviewed at
https://draft.secureconfig.pages.dev/draft/. The export destination is the one `DECISIONS.md`'s
rulings of 2026-12-13 (PR 40) confirm. `scripts/export-site.py` does not do that copy: it
exports `main` only and refuses `site/draft`. `main` never carries
`/draft/`: the root build writes no page there, `scripts/build-site.py --check` refuses every file
under `site/draft/` but skips folders, so an empty folder there passes it, and
`tools/check_draft.py` refuses any `site/` entry named `draft` in any case, folder or file, empty
or not. Those checks refuse the staged tree on the `draft` branch too, and no gate excludes
`/draft/` today. The checks found so far to refuse the staged tree are the root `--check`,
`tools/check_draft.py`, `tools/check_csp_hashes.py`, the gate suite's overflow page list in
`tools/run_all_checks.sh` and `tools/check_site.py` (the suite's `aiqt-baseline` section); this
list is not known to be complete. `tools/check_csp_hashes.py`'s head-line and script models refuse
the staged pages, and it refuses any `X-Robots-Tag` rule, so that branch's exclusion must admit
the `X-Robots-Tag: noindex` rule for `/draft/*` that item 2 requires. The overflow list refuses
every `.html` or `.htm` page under the draft, though not other files or an empty folder, and
`tools/check_site.py` refuses every internal link it cannot resolve. Before review, the `draft`
branch runs the whole suite (`tools/run_all_checks.sh`), and gives every check that refuses the
staged tree an explicit `/draft/` exclusion or makes it cover the draft under the template's
rules (item 3),
removing each exclusion at promotion. The gates' self-tests that copy the real `site/`, for
example `tools/test_draft.py`, change together with each exclusion. The staged For AI and Guides
pages link `/draft/llms.txt` and `/draft/llms-full.txt`, which the build and copy above do not
create, so the `draft` branch must make those links resolve: copy `site/llms.txt` and
`site/llms-full.txt` under `site/draft/`, or have the staged pages link the live files, which
item 1 allows. The current build needs the copy: it prefixes every root-relative link with the
base, so its staged pages link only the `/draft/` paths, and linking the live files needs a build
change. If the files are copied, the staged `--check` (`--check --base /draft/ --out site/draft`)
refuses them too, because at that base it refuses every file outside the pages,
`assets/baseline/` and the optional `assets/site.css`, so it then needs the same handling. Promotion follows the template's item 5: only after Maintainer Prime
approves, 1 pull request from the `draft` branch takes every step that item lists, among them
rebuilding the draft at base `/` and removing the `/draft/` noindex rules and any gate exclusion.

`.claude/settings.json` is merged by `tools/gen_aiqt_settings.py` from the vendored hooks manifest.
It also carries hooks this repository does not own, so never overwrite it by hand.

## Branch protection

Pull requests are squash-merged in the project's development environment, and a pull request will
not merge there unless `gates` passes. GitHub reports a `gates` job skipped on a draft pull request
to branch protection as a success; what keeps that skip from merging is that a draft cannot be
merged and that the orchestrator's merge gate requires a `gates` job that ran and succeeded on the
exact head that merges (`.github/workflows/checks.yml`). Push a branch and open a pull request;
that is the only way a change of yours is merged. `main` is the release branch: it forbids
force-push and deletion and moves only at releases, when the release process fast-forwards it,
never by force-push, to the release's target commit, under a ruleset bypass after its checks.
