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
- **Trust.** Trust is warranted by the record and granted by the maintainer, never claimed by the
  assistant. Every claim traces to evidence, every override is logged with a way to revert it, and
  failures are reported honestly.

If any constraint would force a compromise on the top tier, halt and surface the tradeoff to the
maintainer rather than resolving it silently in favour of progress, speed, or cost.

## Fleet identities

The maintainer's own name, email address, accounts and handle may appear, since commits, pull
requests, repository links and the security contact need them. That permission never covers worker
seat names, seat or account labels, or any fleet seat, even one the maintainer holds. Nothing else
that identifies a worker, a seat, or a person or account other than the maintainer ever appears
anywhere that is or could become public, including worker seat names, account labels and email
addresses. This covers commit messages, trailers, author and committer fields, branch names, pull
request titles, bodies and comments, issue text, `CHANGELOG.md` entries, docs, code, tests,
fixtures, CI logs, artifacts, the published site, release notes, package metadata and any file in
this repository. Vendors and products the guides cite are not covered by the rule at all, and a
vendor-documented default login that a guide cites so readers change it is an allowed product
default, not an identifier. Where one is needed, use a role name, such as "a pool worker" or "the
claude leg". A placeholder that identifies no one, such as an address at `example.com`, is not an
identifier. The rule, set by the maintainer on 2026-11-26, ranks just below safety and the top tier
and above Progress, Speed and Cost.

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

`tools/run_all_checks.sh` is the whole-corpus gate suite and the required status check on `main`
(check context `gates`). A pull request runs the gates its changes affect: `tools/select_gates.py`
names the suite's sections from the paths changed since the base commit. Only content is scoped,
through an allowlist that fails closed. A file under `site/` or `site-src/` whose name ends, in
any case, in `.html`, `.css`, `.json`, `.svg`, `.png`, `.jpg`, `.jpeg`, `.webp`, `.ico`,
`.woff2`, `.txt` or `.xml` and is not `_headers`, `_redirects` or a requirements file, and the
root project records `CHANGELOG.md`, `TODO.md`, `DONE.md`, `DECISIONS.md` and
`PENDING-DECISIONS.md`, run their mapped sections. By the maintainer's ruling of 2026-12-07 in
`DECISIONS.md`, one exact path under `tools/` is scoped too: the private ledger
`tools/changelog_prs.tsv`, matched literally with no glob, selects only the `changelog-prs`
section and the sections every scoped path takes, and any other path in the same change keeps its
own selection, as `tools/test_select_gates.py` pins. A requirements file is a file whose name
contains `requirements`, or any file in a directory named `requirements`, in any case. A
`CHANGELOG.md` change also selects
`version-basis`, `llms-full`, `plugin` and `generated-committed`, and
`tools/run_all_checks.sh --sections` adds `llms-full`, `plugin` and `instructions` to any list
that names `generated-committed`, as its `# depends:` line says. Every other file under `site/` or
`site-src/` (`_headers`, which holds the CSP, `_redirects`, requirements files, scripts,
Markdown, YAML such as `action.yml`, unknown types and files without a suffix) runs the whole
suite. So does any other changed path: every guide,
`README.md`, `controls-reference.md`, `plugin/`, every file under `tools/` but the ledger, every
file under `scripts/`, `.baseline/`, `.aiqt/` and `.github/`, any requirements file, `CLAUDE.md`,
`AGENTS.md`, `CONTRIBUTING.md`, `SECURITY.md`, `NOTICE.md`, `LICENSE`, `VERSION` and any path the
map does not name; so does an empty change. The whole suite also runs weekly and on demand
(`workflow_dispatch`), not on a push to `main`, and a release requires a successful
`workflow_dispatch` run of it on the target, so a release targets the merge of #1194 or a
later one. A local run can do either: with no argument the suite runs every section, and with
`--sections NAME[,NAME...]` the named ones and their prerequisites, refusing an unknown name or one holding
anything but letters, digits and hyphens.
`SECURECONFIG_SUITE_JOBS=N`, a whole number from 1 to 64, is an opt-in parallel mode of the same
script for either run. Unset or `1` is the serial run, which is the reference; CI sets nothing,
so it stays serial. The suite's own shell runs the serial run as a supervised child in its process
group, and a HUP, INT or TERM sent only to the suite's PID is passed on to every process below it
and is re-raised; a process that ignores the signal goes on running, as a gate's own background
children do with an INT (row 3.49). When the suite's shell ends without waiting for the child, as by
a KILL or a signal it does not trap such as USR1, a watcher stops the child and every process below
it, with TERM and then KILL after 10 seconds. `BASH_ENV` is read by both shells, so anything it
prints appears twice.
At N above 1 each section runs in its own bash process and process group, with its standard
output and standard error merged into one buffer, and the buffers print in the file's order as each section and every one before it finish, so the output
holds the same lines in the same order and the status is the same. The summary is the same code.
`plugin`, which rewrites the working tree in place, runs first and alone (the `# exclusive:`
line of the script); `llms-full` builds into a temporary file through
`scripts/build-llms-full.sh --check` and never writes `site/llms-full.txt`. `generated-committed` runs
after `llms-full`, `plugin` and `instructions` (its `# depends:` line). A section that exits early or dies by a signal ends the run as in the
serial one, and HUP, INT and TERM stop every section's process group and are re-raised. Any other
value, an empty one included, is refused with status 2 before any gate runs. Output identity
sets aside 4 fields that vary between any 2 runs: the credential scanner's elapsed time and
sampling counts, unittest's elapsed times, and the PID in bash's job notice. On 2 failing paths
the lines differ too. Under `--sections`, a section killed by a signal other than INT or PIPE (PIPE as bash 5.3.9 behaved in the #1312
review) makes the serial run print bash's job notice for its child shell, which the parallel run does not
print. And a diagnostic that bash itself prints from inside a section, such as an unbound variable or a
command not found, names another file or line.
In either mode, a whole run that ends with a status from 129 to 192 that no signal caused, such as a
section's `exit 143`, sends itself the signal of that number minus 128 only when that signal ends a
process by default by the Linux default actions in signal(7): `exit 143` dies by TERM and `exit 160`
by signal 32, since every real-time signal, 32 to 64, ends a process by default. The serial run's
supervisor matches the parallel driver here, by the maintainer's rulings of 2026-11-20 and
2026-11-21. Any other status is the exit status: 145, 146, 151 and 156, whose CHLD, CONT, URG and
WINCH by default do not end a process, and 147 to 150, whose STOP, TSTP, TTIN and TTOU would stop
the run, so the run is never left stopped (row 3.121). Under `--sections` such a status stays the
exit status.
Every gate in the suite, in either mode, is deterministic and offline: no gate reaches the
network, so no outside service can change a gate's answer. The `gates` job that runs it is not
offline. Before the suite starts, `.github/workflows/checks.yml` fetches its pinned actions, Python,
a SHA-256-verified shellcheck, and playwright 1.64.1, locked by npm integrity hash, with its
Chromium, whose download is not checked against a digest. `npx playwright install --with-deps
chromium` also installs Chromium's system libraries as apt packages, so an outage at GitHub or in
any of those downloads can fail the check with no change in this repository. Run the suite before pushing. A
local run lints with whatever shellcheck is on PATH and skips the lint, without failing, when none
is installed; CI installs the pinned version and asserts it before the suite runs, so a local
green predicts CI only when the shell-block gate's pass line names that version. The `overflow`
section serves `site/` on 127.0.0.1 and runs the template's `.baseline/check_overflow.js` on every
generated page that answers 200, failing a page that scrolls sideways at 320, 360, 390 or 1512 px
in either scheme. The check's request routing refuses every HTTP request a page makes to another
origin, and the `site-draft` section holds the site to being self-contained, so the check reaches
no network. A listed page with no generated file fails before the server starts, and so does any
other `.html` or `.htm` file under `site/` but `404.html` and the files under `assets/`. It needs
node and playwright with its Chromium: set `NODE_PATH` to the `node_modules` folder holding
playwright and `PLAYWRIGHT_BROWSERS_PATH` to the folder holding its Chromium. A local run where node
is not on PATH, cannot load playwright, or finds no file at the path of the headless Chromium shell
that the check's headless launch runs (which `npx playwright install chromium` installs beside the
full Chromium) prints a SKIP, never a failure; CI installs the pinned playwright and sets
`SECURECONFIG_REQUIRE_OVERFLOW=1`, under which any of those fails. The suite also compares local Python with CI's pinned `PYTHON_VERSION`: a mismatch or unavailable comparison
prints an advisory SKIP, never a failure, because `html.parser` behaviour can differ between
releases.
A matching release prints an ok line. Before any other gate, the suite checks that its `python3`,
run as `python3 -I -B`, imports the markdown-it-py version that `tools/requirements-gates.txt`
pins and has the installed version that lock pins for every package in it, markdown-it-py and
mdurl, and a match prints an ok line. A mismatch, a missing or broken package, or an unreadable
or unparsable pin prints one FAIL line naming the interpreter, what it found and the pin, and the
suite stops with status 2 before any other gate runs. A missing or mismatched parser is a host
problem, not a code finding: install `tools/requirements-gates.txt` into a venv and put that
venv's `bin` directory first on PATH.

The weekly lychee workflow sweeps external links and stays advisory, because a third-party site
that is down or refuses automated clients must never block a merge.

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
which refuses to run if that folder exists. Cloudflare Pages (project `secureconfig`) deploys
that branch at `https://draft.secureconfig.pages.dev` once its Pages build passes, so the owner
reviews the draft at `https://draft.secureconfig.pages.dev/draft/`. `main` never carries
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
`tools/check_site.py` refuses every internal link it cannot resolve. `scripts/pages-build.sh` runs
the first 3, so the `draft` branch's Pages build fails until they are handled; the other 2 run
only in the gate suite. Before review, the `draft` branch runs `scripts/pages-build.sh` and the
whole suite (`tools/run_all_checks.sh`), and gives every check that refuses the staged tree an
explicit `/draft/` exclusion or makes it cover the draft under the template's rules (item 3),
removing each exclusion at promotion. The gates' self-tests that copy the real `site/`, for
example `tools/test_draft.py`, change together with each exclusion. The staged For AI and Guides
pages link `/draft/llms.txt` and `/draft/llms-full.txt`, which the build and copy above do not
create, so the `draft` branch must make those links resolve: copy `site/llms.txt` and
`site/llms-full.txt` under `site/draft/`, or have the staged pages link the live files, which
item 1 allows. The current build needs the copy: it prefixes every root-relative link with the
base, so its staged pages link only the `/draft/` paths, and linking the live files needs a build
change. If the files are copied, the staged `--check` (`--check --base /draft/ --out site/draft`)
refuses them too, because at that base it refuses every file outside the pages,
`assets/baseline/` and the optional `assets/site.css`, so it then needs the same handling. Promotion follows the template's item 5: only after the owner
approves, 1 pull request from `draft` to `main` takes every step that item lists, among them
rebuilding the draft at base `/` and removing the `/draft/` noindex rules and any gate exclusion.

`.claude/settings.json` is merged by `tools/gen_aiqt_settings.py` from the vendored hooks manifest.
It also carries hooks this repository does not own, so never overwrite it by hand.

## Branch protection

`main` requires a pull request, forbids force-push and deletion, and will not merge unless `gates`
passes. GitHub reports a `gates` job skipped on a draft pull request to branch protection as a
success; what keeps that skip from merging is that a draft cannot be merged and that the
orchestrator's merge gate requires a `gates` job that ran and succeeded on the exact head that
merges (`.github/workflows/checks.yml`). Push a branch and open a pull request; there is no
direct path to `main`.
