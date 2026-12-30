# DECISIONS

Every project Jeff Posluns maintains carries a DECISIONS.md, some public and others in private working directories; the convention is standardized across all of them, not local to this repository. The file gives an AI assistant a working model of how the maintainer decides, and it gives each settled question a single recorded answer so it is never asked again. Read it before proposing anything a past entry already covers.

Maintainer rulings, recorded so they are not re-litigated. A decision here is settled: it is not
reopened by a later review finding or by a worker's recommendation, only by the maintainer.

This file is not a guide. It carries no configuration and is excluded from the guide-shape and
site-wiring gates for that reason; see `not_a_guide()` in `tools/run_all_checks.sh`.

Backlog rows live in `TODO.md`, closed rows in `DONE.md`, and questions awaiting a ruling in
`PENDING-DECISIONS.md`. A row may cite a decision here, and an entry may name any row, such as one
that its ruling or a later pull request added, moved, rescoped, narrowed, split, reopened, closed
or kept open, or one it cites only as context. `TODO.md` and `DONE.md` stay the authority for a
backlog row's status.

Each ruling records the maintainer's reasoning as well as the ruling, and the profile at the end
generalizes across them, so that fewer questions need asking. The profile is the orchestrator's
inference and is fallible; it never substitutes for a ruling on anything irreversible or outward.

## Rulings

- **Maintainer ruling of 2026-12-29 that no release waits for a day.**
  2026-12-29T13:25Z (08:25 EST), Maintainer Prime, in a decision dialog on release dates. Recorder's summary, not the maintainer's words: a release goes out as soon as its reviews are clean, dated in UTC, and none waits for a later evening or day. A date that is off by a few hours is accepted.
  - Effect. `tools/check_release.py` accepts a release on the same UTC date as the one before it, when that release is a real ancestor and the range holds a merge of its own. A date before it is still refused.
  - Revert. A later maintainer ruling, with a pull request that restores the earlier date rule.
- **Rulings of 2026-12-13 and 2026-12-14 that put template 1.18.0 live after PR 71 merged at 00:19:10Z before any go was recorded in `DECISIONS.md`, read by inference as the owner's go for every file PR 71 merged, and that ship 1.1.3 as a patch release with PRs 68, 70, 69, 71, 73 and 74 (PR 72).**
  At 21:36Z on 2026-12-13 Maintainer Prime wrote: "put the 1.18.0 draft to posluns when ready and i'll confirm if it
  goes live to production or needs changes". At 22:15Z the maintainer chose the option "Run both (Recommended)",
  whose description read: "Hosting change merges and exports after its checks pass; the 1.18.0 draft goes to the
  draft site only"; the PR 70 entry below records that choice as the owner's go for the 1.1.2 hosting change.
  At 00:18:46Z on 2026-12-14 another orchestrator relayed the maintainer's words "secureconfig draft approved".
  At 00:20Z on 2026-12-14 the maintainer wrote: "confirming go-live of your draft 1.18.0 site". No reasoning was
  recorded beyond those words.
  At 01:36Z on 2026-12-14, in a decision dialog, the maintainer chose "Yes, ship 1.1.3 (Recommended)", whose
  description read, verbatim except that its en dash between 68 and 71 is written here as " to ": "Patch release with PRs 68 to 71; then release, hosting and the live 1.18.0 export".
  The question read, verbatim: "Release 1.1.3: ship it as a patch release with PRs 68 to 71 (export-script notes,
  the hosted 1.1.2 zips, page source notes, template 1.18.0)? PR 69 changed held site source with no recorded go.
  It changes no page. PR 71 merged a minute before your direct go-live; that's my mistake, disclosed in the
  record. This release puts 1.18.0 on the live site." In the same dialog the maintainer gave the go for PR 73 to
  ride in 1.1.3, which PR 73's entry below records. No reasoning was recorded beyond those choices.
  At 12:52Z on 2026-12-14 the maintainer gave the go to merge PR 74, then PR 72, and then to cut 1.1.3.
  - Release. The answer of 01:36Z is the maintainer's go for release 1.1.3. Before it, the demand for a release was
    inferred from the 00:20Z go-live, on the reading that the go-live can reach secureconfig.ai only through a
    release. `CONTRIBUTING.md`'s "Releasing" section says that at a release `main` moves to the release's target
    commit and that only a commit on `main` may be exported. That a live export therefore takes only a release commit is the orchestrator's
    reading: neither `CONTRIBUTING.md` nor the 1.1.2 entries below say so in those words.
  - Version level. The maintainer's ruling of 2026-12-09 that versions are major.minor.patch (below) sets only
    the scheme and 1.1.0 as the first release under it. Its entry, not the ruling, restates the classes as
    `CHANGELOG.md` states them: a major version is a massive change to how the plugin or skill works, a minor
    version a significant structural change across the project, and a patch any update to guides, or a new
    guide. The maintainer's ruling of 2026-12-09 (below) is that a change of no ruled version level, major, minor
    or patch, ships as a patch release. Under the rule in `CONTRIBUTING.md` that the author and the reviewer record
    a change's class, the author and the reviewer of PR 72 classify PRs 68 to 71, PR 73 and PR 74 as falling in
    none of the three classes, since none changes how the plugin or skill works, makes a structural change across
    the project or updates a guide, and so ship them as a patch release. PR 74's change to `CONTRIBUTING.md` updates
    no guide, since `not_a_guide()` in `tools/run_all_checks.sh` lists that file. The maintainer's answer of
    01:36Z sets 1.1.3's level: it ships as a patch release.
  - Merges. PR 68, PR 70, PR 69 and PR 71 merged, in that order, after the 1.1.2 tag target
    `127023599e9d733411fe36e79619eae0221ce9cc`: at 22:32:12Z, 22:54:39Z and 23:21:05Z on 2026-12-13 and at
    00:19:10Z on 2026-12-14. The maintainer's answer of 01:36Z includes them in 1.1.3, and the go of the same
    dialog adds PR 73. PR 74 merged at 12:53:01Z on 2026-12-14, after the go of 12:52Z, so 1.1.3 contains PRs 68,
    70, 69, 71, 73 and 74.
    - PR 68 rewords the docstring of `scripts/export-site.py` to give the conditions for an export and the last
      segments of `--out` it refuses. It adds cases to `tools/test_export_site.py` for each refusal, among them a
      stubbed git's unsupported object format, a working-copy socket and an `--out` of `.`, `/`, empty or ending
      `/.`, and adds its own `CHANGELOG.md` bullet.
    - PR 70 hosts byte copies of the three `v1.1.2` zips in `site/downloads/`, heads `releases/SHA256SUMS` with
      the release checksums and regenerates `site/marketplace.json` and `site/_redirects`. It adds the export
      allowlist lines, records the 1.1.2 rulings in `DECISIONS.md` and adds its own `CHANGELOG.md` bullet.
    - PR 69 corrects source fields in `site-src/content.json` to mark absent or unrecorded sources, such as
      mockups and legacy reviews, and to cite `scripts/build-site.py` lines and the `DECISIONS.md` install-route
      ruling. It also adds its own `CHANGELOG.md` bullet, and it changes no file under `site/`.
    - PR 71 pins and copies shared template `1.18.0` for the site: `.baseline/pin.toml`, the baseline CSS and JS
      files under `site/assets/baseline/`, `.baseline/build_card.js`, `.baseline/site-card.toml` and the palette
      gate `.baseline/check_palette.py`. It rewords the licence sentence, adds a primary skill-zip download with a
      SHA-256 check on the install page, and changes `site-src/content.json` and the for-ai, licence and sitemap
      pages. It updates the notices, `scripts/build-site.py`, `scripts/copy-baseline.py`,
      `tools/check_csp_hashes.py`, the export exceptions and tests, and adds its own `CHANGELOG.md` bullet.
    - PR 73 makes the home page's Install tile name the skill zip upload in Claude and the Claude Code plugin, in
      the install page's order. It corrects `site-src/content.json` source fields that cite moved
      `scripts/build-site.py` lines and marks the download source's template specification and steps absent from
      the pinned copy. It names baseline `1.18.0` in the comment of `scripts/card/card-site-card.toml`, redates
      the home page in `site/sitemap.xml` and adds its own `CHANGELOG.md` bullet; PR 72 takes it in by merging
      `main`.
    - PR 74 makes the sitemap date gate read commit dates in UTC, redates `/install/`, `/for-ai/` and `/license/`
      in `site/sitemap.xml` and adds its own `CHANGELOG.md` bullet; PR 72 takes it in by merging `main`.
  - Confirmation. P9 in `PENDING-DECISIONS.md` asked whether 1.1.3 ships as a patch release with PRs 68, 70, 69
    and 71, including PR 69's held `site-src/` change. The maintainer's answer of 01:36Z is yes, and PR 72 strikes
    P9 from that file.
  - Owner's go. The 2026-11-30 ruling on how far the site hold reaches below keeps `site/` and `site-src/` held for
    the owner's go; the ruling of 23:37Z on 2026-12-12 (PR 37) below supersedes it only where it bars exports.
    PR 71 merged at 00:19:10Z before any go was recorded in `DECISIONS.md`, against `CONTRIBUTING.md` lines 673 to 674:
    "Because `site/` stays held for the owner's go, `DECISIONS.md` must record that go for the pull request before
    it merges." It merged on the strength of the words "secureconfig draft approved" that another orchestrator
    relayed at 00:18:46Z, and the maintainer's direct go-live followed at 00:20Z. Reading the go-live as the
    owner's go for every file PR 71 merged, and for its export under the 2026-11-30 hold, is an inference: the
    maintainer's words name the draft 1.18.0 site, not its files. The hold on `site/` and `site-src/` otherwise
    stands. That entry carries a line pointing here.
    No owner's go was recorded for PR 69's change to `site-src/content.json` before it merged. The question of
    01:36Z disclosed that, and reading the answer yes as the owner's go for shipping that change in 1.1.3 is an
    inference. PR 73's go is recorded in its own entry below.
    PR 74 changed `site/sitemap.xml` and merged at 12:53:01Z on 2026-12-14 before its go was recorded in
    `DECISIONS.md`, against the same `CONTRIBUTING.md` lines 673 to 674 that the PR 71 sentence above quotes. The
    maintainer gave that go directly at 12:52Z, before the merge, so the breach is that its record came after the
    merge, not that PR 74 merged without a go; this entry is that first record, written after PR 74 merged.
    PR 72 changes no file under `site/` or `site-src/`, so it needs no owner's go under the hold.
  - Effect, applied in PR 72: the release raises the patch part of the version, to 1.1.3, and its `CHANGELOG.md`
    bullet says only what PR 72 itself changes, as `CONTRIBUTING.md` requires of a version-bump bullet.
  - Revert. The revert path is a later ruling that replaces these rulings. Taking template 1.18.0 off
    secureconfig.ai also needs a pull request that reverts PR 71 and a new export of `site/`.

- **Ruling of 2026-12-14 that gives the owner's go for PR 73 to merge and ship in 1.1.3 (PR 73).**
  The ruling was given at 01:36Z on 2026-12-14 by Maintainer Prime, choosing "Go, ride in 1.1.3 (Recommended)" in a
  decision dialog. The option's description was, verbatim: "Merge now so it ships with 1.1.3". The question read,
  verbatim: "PR 73 changes the site (both families PASS, whole suite passed): the home install tile becomes 'Install
  SecureConfig: zip or plugin', matching the install page; plus stale source line references, a card comment and the
  home sitemap date. It needs your go before it merges. Go?" No reasoning was recorded beyond that choice.
  - Effect: PR 73 may merge; the choice intends it to ship in release 1.1.3.

- **Rulings of 2026-12-13 that cut 1.1.2 and host its zips on secureconfig.ai, the owner's go for `site/` (PR 70).**
  The two rulings that cut the release were given by Maintainer Prime in two decision dialogs.
  At 14:10Z on 2026-12-13 (09:10 EST) the maintainer chose "(QUORUM): Cut 1.1.2 now", whose description was,
  verbatim: "A patch release from current main, after its checks, then export it; zips go live and posluns moves
  the listing; needs the site-name ruling first".
  At 20:16Z on 2026-12-13 (15:16 EST) the maintainer chose "Yes, include them (Recommended)", whose description
  was, verbatim: "1.1.2 is cut from current main with all six; I record your answer as the ruling and finish the
  release". No reasoning was recorded beyond those words; the PR 67 entry below records how they set its scope.
  - Release. Release `v1.1.2` targets `127023599e9d733411fe36e79619eae0221ce9cc`, the merge of PR 67, and was
    published at 2026-12-13T21:37:38Z as an immutable release. Its `SHA256SUMS` asset has the sha256
    `5fc42687f67dafe6cf88ef12c6cc6523c9d7f02948e3d51d75efe0ea5517589a`.
  - Owner's go. The 2026-11-30 ruling on how far the site hold reaches below keeps `site/` and `site-src/` held for
    the owner's go; the ruling of 23:37Z on 2026-12-12 (PR 37) below supersedes it only where it bars exports.
    At 22:15Z on 2026-12-13 (17:15 EST), in the decision dialog on finishing the 1.1.2 hosting change and exporting
    main to the live site, the maintainer chose "Run both (Recommended)", whose description was, verbatim: "Hosting
    change merges and exports after its checks pass; the 1.18.0 draft goes to the draft site only". This ruling is
    the owner's go for this change under the 2026-11-30 hold, and the hold on `site/` and `site-src/` otherwise
    stands. That entry carries a line pointing here.
  - Effect, applied in PR 70: the three 1.1.2 zips are copied byte for byte into `site/downloads/` beside the
    1.1.1 and 1.0.x zips, which stay. The five lines of the release's `SHA256SUMS` asset head `releases/SHA256SUMS`,
    `export/public-allowlist.txt` gains one `copy` line per zip, and `site/marketplace.json` and `site/_redirects`
    are regenerated from that record, so the three latest links and the plugin catalog name 1.1.2.
  - Revert. The revert path is a later ruling that replaces these, then a pull request that reverts PR 70's
    hosting changes: it removes the 1.1.2 zips and their record and allowlist lines and restores the earlier
    generated files. That pull request keeps this entry and the line pointing here, which record these rulings,
    and names the ruling that replaces them. The immutable `v1.1.2` release stays published; no revert removes it.
    If the change has been exported, the path also needs a new export of `site/` and posluns to move the listing
    back to the previous release.

- **Rulings of 2026-12-13 that chose a patch release for 1.1.2, PR 37 and six later merges included (PR 67).**
  Maintainer Prime chose the option "Cut 1.1.2 now", whose description read: "A patch release from current main,
  after its checks, then export it; zips go live and posluns moves the listing; needs the site-name ruling first".
  The choice was given at 14:10Z on 2026-12-13, after PR 37 had merged at 00:55Z that day. Main then ended at PR 61,
  merged at 14:01Z. By inference from the choice of a patch release, the merges on main at 14:10Z, from `v1.1.1`
  through PR 61 with PR 37 included, are patch-level; that classification is not the maintainer's own wording.
  - Later merges. PR 62, PR 53, PR 63, PR 65, PR 64 and PR 66 merged after the 14:10Z choice, so that choice does
    not classify them. At 20:16Z on 2026-12-13 the maintainer was asked whether 1.1.2 should include these six
    merges and chose the option "Yes, include them", whose description read: "1.1.2 is cut from current main with
    all six; I record your answer as the ruling and finish the release". Under the rule in `CONTRIBUTING.md` that
    the author and the reviewer record a change's class, the author and the reviewer of PR 67 classify each later
    merge as patch-level, because none changes how the plugin or skill works or the structure of the project.
    - PR 62 rewords the export paragraph of `CONTRIBUTING.md` to say that `scripts/export-site.py` cannot check the
      whole suite, to name three of its refusals and to cite its docstring. It rewords that docstring to say the
      script reads the remote-tracking ref and local `main` as they stand, checking neither what wrote that ref nor
      the remote's repository, to give the ASCII-only `--remote` name rule and to say its list omits some refusals.
      It also adds its own `CHANGELOG.md` bullet.
    - PR 53 makes `tools/check_release.py` state both ends of a release's window in the release notes, explain
      legacy pull request numbers and label the release body's two groups as numbered before and after pull
      request numbers started again, with tests in `tools/test_release.py`.
      It extends `tools/check_changelog_bullets.py`, with tests in `tools/test_changelog_bullets.py`, to refuse
      internal labels, bare versions, scope claims and unqualified whole-suite claims in `CHANGELOG.md` sections
      dated from 2026-12-12. It rewords thirteen `CHANGELOG.md` bullets to pass that check and adds its own bullet
      there.
      In `CONTRIBUTING.md` it adds those wording rules and the version-bump bullet rule, and there and in the
      header text of `tools/run_all_checks.sh` and `tools/select_gates.py` it says that non-draft pull requests run
      the whole suite.
    - PR 63 makes two home tile sources and the About heading and next-step sources in `site-src/content.json`
      credit older template terms to that older version, absent from the pinned copy, and makes the home
      introduction's source mark its absent template section in the wording other fields use. It also adds its own
      `CHANGELOG.md` bullet.
    - PR 65 makes six source fields in `site-src/content.json` carry the shared absence mark exactly, and a licence
      source name baseline `1.17.0` for `site/assets/baseline/NOTICE.md`. It makes the home start, About tile, About
      heading and next-step sources cite pull requests and `scripts/build-site.py` lines, with no undefined
      decision numbers, and marks mockup `home.html` absent and the About tile's four-card choice unrecorded.
      It also adds its own `CHANGELOG.md` bullet.
    - PR 64 removes the site repository's name, and wording that implies a separate repository, from `AGENTS.md`,
      `CLAUDE.md`, `CONTRIBUTING.md`, `README.md`, `PENDING-DECISIONS.md`, three files in `export/`, the bundled
      skill's references README with its manifest hash, `site/llms-full.txt`, two scripts and four tools.
      `AGENTS.md`, `CLAUDE.md`, `SECURITY.md` and the `CHANGELOG.md` introduction now call `main` the release
      branch, and `CONTRIBUTING.md` no longer presents `.claude-plugin/marketplace.json` as an install route.
      It makes `tools/check_release.py` reword the PR 37 and PR 40 bullets in the release notes and build no
      release while a notes or body line still holds the name, and it adds tests in `tools/test_release.py`, one
      of which refuses the name in other tracked files, paths and symlink targets.
      It also records its rulings in `DECISIONS.md`, adds `TODO.md` row 3.149 for the export's rendering of
      `CHANGELOG.md`, and adds its own `CHANGELOG.md` bullet.
    - PR 66 makes the source fields in `site-src/content.json` write every pull request citation in one form and
      replace undefined decision identifiers with checkable sources or a statement that the choice is not recorded.
      It makes two home tile sources and the disclosure lead's source mark their mockup or prompt absent, makes
      the licence note's source claim no unrecorded replacement, and makes the About page's source for how changes
      are checked name both pages that link the quality page. It also adds its own `CHANGELOG.md` bullet.
  - Effect, applied in PR 67: the release raises the patch part of the version, and its `CHANGELOG.md` bullet says
    only what PR 67 itself changes, as `CONTRIBUTING.md` requires of a version-bump bullet.
  - Revert. The revert path is a later ruling that replaces these rulings.

- **Rulings of 2026-12-13 that keep where the site is deployed from out of public text and describe one repository (PR 64).**
  Maintainer Prime ruled "Remove it publicly" at 2026-12-13T14:10Z: public text no longer names the site
  repository, and public text does not imply separate development repositories ("i don't want to imply separate
  repos"). At 14:25Z the maintainer answered the open questions of the reviewed plan for PR 64, as the items below
  record.
  - Records. `TODO.md`, `DONE.md` and `DECISIONS.md` lines whose subject is the site repository stay unchanged.
  - Changelog. The question put to the maintainer on 2026-12-13 read: "CHANGELOG.md's two bullets naming it are
    checksum-locked, so release notes reword them, but the published CHANGELOG.md file (linked from each release)
    still carries the name until an export step renders it. Accept that for now?" The maintainer chose the option
    "Accept for now (Recommended)", whose description read: "Notes are reworded now; a backlog item reuses the same
    rewording when the export renders CHANGELOG.md". The two bullets are those of PR 37 and PR 40, and the backlog
    item that option names is `TODO.md` row 3.149. Separately, the tracked `CHANGELOG.md` bullets are
    checksum-locked and stay unchanged, with no end condition.
  - Install route. The maintainer ruled: "fleet standard is to leave both mechanism for plugin install available,
    but we only publicly mention the jposluns/plugins route". The maintainer also ruled that the PR 32, PR 39 and
    PR 57 bullets are not reworded.
  - Branch wording. `CLAUDE.md` and `AGENTS.md` call `main` the release branch that moves only at releases.
  - Effect, applied in PR 64: release notes reword the PR 37 and PR 40 bullets through `tools/check_release.py`, and
    `CONTRIBUTING.md` no longer presents `.claude-plugin/marketplace.json` as an install route or install mechanism;
    it says only that the file must stay valid.
  - Not rulings. This is the orchestrator's choice, following the plan's recommendation: a digest-based test that
    refuses the name, without spelling it, in tracked file contents, paths and symlink targets outside
    `CHANGELOG.md`, `DECISIONS.md`, `DONE.md` and `TODO.md`.
  - Revert. The revert path is a later ruling that replaces these rulings.

- **Rulings of 2026-12-13 that confirm the `_site` repository name and keep last-push approval off (PR 40).**
  The rulings were given at 00:46Z on 2026-12-13 (19:46 EST on 2026-12-12) in a decision dialog, on P8 as "Confirm
  the name (Recommended)" and on P7 as "Keep it off (Recommended)". No reasoning was recorded beyond those words and
  the questions' text, which is in `PENDING-DECISIONS.md` as it stood before PR 40.
  - P8, sites standard rule 1.4. This project's `_site` repository name, `secureconfig_site`, is confirmed, so no
    rename or cutover follows.
  - P7, sites standard rule 3a.2. Approval of the most recent push stays off on the `main` ruleset of
    `secureconfig_site`. The orchestrator read that ruleset live at 00:45Z on 2026-12-13: its `pull_request` rule
    requires 0 approving reviews, and `require_last_push_approval` is false.
  - Effect, applied in PR 40: `PENDING-DECISIONS.md` no longer lists P7 and P8 as open, and `TODO.md` rows 3.134 and
    3.135 move to `DONE.md`. On 2026-12-13, PR 45 then added a new `TODO.md` row 3.135 for the rule 3a.8
    report's read-back of the parameter.
  - Revert. The revert path is a later ruling that replaces these rulings. For P7, the owner then turns on
    `require_last_push_approval` in that ruleset; for P8, the owner renames the repository after the exports so far,
    with a cutover.

- **Rulings of 2026-12-12 that adopt fleet standard rules 2, 3, 11, 12 and 18 here (PR 29).**
  The rulings were given between 15:01Z and 15:05Z (10:01 and 10:05 EST) on 2026-12-12 by choosing options in one
  deviation dialog; the times are the ruling minutes. The option labels were "Adopt the standard" on rule 12 for
  public text, "Adopt the standard" on rule 12 for private text, "Adopt the standard" on rules 3 and 11 (gate
  selection before merge), "Adopt nightly" on rule 3 (suite cadence), "Adopt parallel" on rule 2 (parallel suite in
  CI) and "Adopt the clause" on rule 18 (the AIQT clause). No reasoning was recorded beyond those words and the
  rules' own text.
  - Rules 3 and 11. Until the section selector (`tools/select_gates.py`) and a sharded runner are built and
    reviewed, every pull request runs the whole suite before it merges, and CI prints the selector's choice only as
    advisory data. The whole suite also runs at every release and whenever the selector falls back, and is to run
    nightly on the project's development host once that job is set up.
  - Rule 2. The suite runs in parallel mode in CI: the `gates` step sets `SECURECONFIG_SUITE_JOBS` at run time from
    the runner's `nproc`, clamped to 1 to 64. The reason for each part kept serial is recorded in `CLAUDE.md`,
    `AGENTS.md` and the header of `tools/run_all_checks.sh`.
  - Rule 12. `CLAUDE.md` and `AGENTS.md`, which stay byte-identical, use the public title that rule 12 sets wherever
    they need a title.
  - Rule 18. `CLAUDE.md` and `AGENTS.md` carry a local clause: until this repository pins AIQT 1.1.1 or later, rule
    18 replaces the whole pinned AIQT sentence "A critical change adds a third family", its differently-primed pass
    included, and the single-family fallback never accepts or converges a change.
  - Supersedes. This entry supersedes the 2026-11-13 ruling on a parallel runner (#1312) below where its effect says
    CI sets nothing, so the `gates` check stays serial. It supersedes in part the 2026-11-03 rulings on QA and CI
    scope (#1194) below where they limit a pull request's CI run to the sections its changes select; the selector's
    map stands, as advisory data until it and a sharded runner are reviewed. Each of those entries carries a line
    pointing here.
  - Effect, applied in PR 29: `.github/workflows/checks.yml`, `tools/run_all_checks.sh`, `tools/select_gates.py`,
    `CLAUDE.md`, `AGENTS.md`, `CONTRIBUTING.md` and the disclosure page's "Automated checks" entry say what is above.
  - Revert. The revert path is a later ruling that replaces these rulings, then a pull request that reverts PR 29,
    which restores the scoped pull request run, the serial `gates` check and the earlier instruction text.

- **Ruling of 2026-12-12 that adopts fleet standard rules 4, 10 and 14, the site-export standard, here (PR 37).**
  The ruling was given at 15:05Z on 2026-12-12 as option 2, "Adopt _site export", of a deviation dialog whose
  question named fleet standard rules 4, 10 and 14. No reasoning was recorded beyond those words and the rules' own
  text.
  - Rules 4, 10 and 14. A built site is exported by pull request to a private `<project>_site` repository that
    Cloudflare Pages serves, copying files only, with no build step.
  - Supersedes. This entry supersedes the 2026-11-30 ruling on how far the site hold reaches (#1521) below where it
    bars exports. The maintainer so ruled at 23:37Z on 2026-12-12, choosing "Hold superseded (Recommended)", and
    cited the maintainer's direction of 13:20Z on 2026-12-10, verbatim: "publish the draft site to live!". The site
    has since been published by export to `secureconfig_site`. That entry carries a line pointing here.
  - Effect, applied in PR 37: `CLAUDE.md`, `AGENTS.md`, `CONTRIBUTING.md`, `README.md`, `scripts/build-site.py`,
    `tools/run_all_checks.sh` and `tools/check_draft.py` say what is above, and `scripts/pages-build.sh` and
    `tools/test_pages_build.py` are removed.
  - Revert. The revert path is a later ruling that replaces this ruling, then a pull request that reverts PR 37,
    which restores `scripts/pages-build.sh`, `tools/test_pages_build.py` and the earlier instruction text. The path
    also needs the owner to re-point the Cloudflare Pages project back to this repository, and that project must
    also get its build command, `bash scripts/pages-build.sh`, back.

- **Ruling of 2026-12-12 that hosts the 1.1.1 zips on secureconfig.ai now, the owner's go for `site/` (PR 38).**
  The ruling was given at 23:27Z on 2026-12-12 by Maintainer Prime, choosing "Host 1.1.1 now (Recommended)" in a
  decision dialog that asked whether to host the 1.1.1 zips on secureconfig.ai. The option's description was,
  verbatim: "A reviewed PR adds the 1.1.1 zips and checksums to site/downloads/ with the redirects; exported to the
  live site; then posluns moves the listing to 1.1.1". No reasoning was recorded beyond those words.
  - Owner's go. The 2026-11-30 ruling on how far the site hold reaches (#1521) below keeps `site/` and `site-src/`
    held for the owner's go; the ruling of 23:37Z on 2026-12-12 (PR 37) above supersedes it only where it bars
    exports. This ruling is the owner's go for this change, and the hold on `site/` and `site-src/` otherwise
    stands. That entry carries a line pointing here.
  - Effect, applied in PR 38: the three 1.1.1 zips are copied byte for byte into `site/downloads/`, the lines of
    the release's `SHA256SUMS` asset head `releases/SHA256SUMS`, `export/public-allowlist.txt` gains one `copy`
    line per zip, and `site/marketplace.json` and `site/_redirects` are regenerated from that record. The
    checksums were placed in `releases/SHA256SUMS` rather than under `site/downloads/` as the option text worded
    it. `CONTRIBUTING.md` describes that hosting procedure without the export hold.
  - Revert. The revert path is a later ruling that replaces this one, then a pull request that reverts PR 38, which
    removes the 1.1.1 zips and their record and allowlist lines and restores the earlier generated files and
    instruction text. If the change has been exported, the path also needs a new export of `site/` and posluns
    to move the listing back to the previous release.

- **Maintainer ruling of 2026-12-11 that removes the boundary-date rule.**
  The maintainer gave this ruling at 17:34 UTC on 2026-12-11. This entry quotes its
  wording, verbatim: "the merge date boundary rule is stupid. we should just keep merging, and if there's a
  toronto vs. gmt discrepancy then i really don't care." No reasoning was recorded beyond those words.
  - Effect. `boundary_day_finding()` is removed with its callers in `tools/check_changelog_prs.py` and
    `tools/check_release.py`, so no merge date is refused and a merge on any UTC day, the boundary day
    included, needs no waiting. `tools/_pr_namespaces.py` keeps `BOUNDARY_DATE` (2026-12-11) only to read
    `CHANGELOG.md` references. A section dated before it holds only legacy references, in any form (`#N`,
    `PR N` or `legacy PR N`). In a section dated on or after it, a legacy pull request is written
    `legacy PR N`, which the gates read as legacy; a plain `PR N` there is a development reference, and a `#N`
    there still reads as legacy but is the R3 warning case. So a development merge on the boundary day is
    referenced by `PR N` under that day's section. A rewrite of an older bullet stays in its own section:
    before the boundary date its `PR N` stays legacy, and on or after it the rewrite writes `legacy PR N`.
    `BOUNDARY`, the commit, still classifies merges by position.
  - Revert. The revert path is a later maintainer ruling that replaces this one.

- **Maintainer ruling of 2026-12-11 that each release publishes both a wrapped and a flat skill zip, the wrapped one staying the default.**
  The maintainer gave this ruling at 02:49 UTC on 2026-12-11, in these words: "both,
  with the default project-1.2.3.zip being the wrapped folder, and then a project-flat-1.2.3.zip being the flat
  one". No reasoning was recorded beyond those words. It keeps the maintainer's ruling of 2026-12-10, the
  one below. The skill zip `secureconfig-<X.Y.Z>.zip` stays the default and holds the wrapped folder
  `secureconfig/`, and the flat skill zip `secureconfig-flat-<X.Y.Z>.zip` holds the same files with `SKILL.md`
  and every other file at the zip's root, from 1.1.0 (`FLAT_SINCE` in `tools/_archives.py`), the first
  major.minor.patch release, on.
  - Effect. This entry records the ruling; the pull request that adds the flat skill zip records what it changed.
  - Revert. The revert path is a later maintainer ruling that replaces this one.

- **Quorum decision of 2026-12-11, under the maintainer's rule, that `CONTRIBUTING.md` keeps a short release section.**
  This was decided on 2026-12-11 by quorum, under the maintainer's rule; it is not a maintainer ruling, and it
  is a separate entry from the maintainer's 14:55 UTC ruling of that day on the release body's `gates` wording.
  `CONTRIBUTING.md` keeps a short release section: what a release holds, and how to verify its assets and
  checksums. The step-by-step release procedure is kept outside the repository. No reasoning was recorded
  beyond that decision.
  - Effect. `CONTRIBUTING.md`'s "Releasing" section says what a release holds and how to verify its assets and
    checksums, and `CHANGELOG.md` and `SECURITY.md` refer to that section for both.
  - Revert. The revert path is a later maintainer ruling that replaces this one.

- **Maintainer ruling of 2026-12-09 that a change of no ruled version level ships as a patch release.**
  The maintainer ruled at 12:52 UTC on 2026-12-09 that a change of no ruled version level,
  major, minor or patch, ships as a patch release. This is option (a) of the release-planning question D4: the
  patch part is raised, so a fix to a shipped script reaches adopters. No reasoning was recorded beyond that
  ruling.
  - Effect. `CONTRIBUTING.md`'s "Releasing" section states that such a release raises the patch part. No gate
    checks which part a release raises; that stays an authoring and review obligation.
  - Revert. The revert path is a later maintainer ruling that replaces this one.

- **Maintainer ruling of 2026-12-11 on how the release body names its `gates` run.**
  The maintainer gave this ruling at 14:55 UTC on 2026-12-11. This entry quotes its wording, verbatim:
  "a gates check in the project's development environment". The release body names its `gates` run in those
  words.
  - Effect. This entry records the ruling; `tools/check_release.py` writes that wording in the release body.
  - Revert. The revert path is a later maintainer ruling that replaces this one.

- **Maintainer record of the commit that separates the two pull request numberings.**
  The boundary commit is `db2e35d297ec3299dfd5213406dc409464bd80b6`, and its UTC committer date is
  2026-12-11T03:02:42Z. `tools/_pr_namespaces.py` pins it as `BOUNDARY`, and both `tools/check_changelog_prs.py`
  and `tools/check_release.py` import it. That commit and its first-parent ancestors on `main` keep their `#N`
  numbers. First-parent commits of `main` after it are numbered by a `(PR N)` subject suffix, in a numbering of
  their own. `tools/_pr_namespaces.py` also pins `BOUNDARY_DATE` as 2026-12-11, which decides only how a
  `CHANGELOG.md` section reads its references. A section dated before it holds only legacy references, `#N`,
  `PR N` or `legacy PR N`. In a section dated on or after it, a plain `PR N` is a development reference, and
  `legacy PR N` and `#N` are legacy ones.
  - Effect. A constant cannot move, so no later commit subject or changelog edit reclassifies history.
  - Revert. The revert path is a later maintainer ruling that replaces this one.

- **Maintainer ruling of 2026-12-09 that versions are major.minor.patch, with 1.1.0 the first release under it.**
  The maintainer ruled on 2026-12-09 that `VERSION` is major.minor.patch and that the first release under that
  scheme is 1.1.0. No reasoning was recorded beyond that ruling. As `CHANGELOG.md` states the classes, a major
  version is a massive change to how the plugin or skill works, a minor version a significant structural change
  across the project, and a patch any update to guides, or a new guide. Versions before 1.1.0 were
  `1.0.<pull request number>`.
  - Effect. `scripts/build-plugin.sh`, `tools/_archives.py` and `tools/check_release.py` refuse a `VERSION` or
    tag that is not major.minor.patch, and compare versions part by part. No gate checks which part a change
    should raise; that is an authoring and review obligation.
  - Revert. The revert path is a later maintainer ruling that replaces this one.

- **Maintainer ruling that text names a pull request as `PR N`, never `#N`, applied as a writing convention with warnings.**
  Text names a pull request as `PR N`, never `#N`. The ruling is applied as a writing convention with warnings,
  not as a gate: a `#N` the tools find where `PR N` is due is reported as a warning and changes no exit
  status. The author may reword it before the merge; after a merge nothing is rewritten and nothing waits.
  A line that a change rewrites is written with `PR N`, and an untouched older line keeps its `#N`. This entry
  does not record the date or the words of the ruling, which the records it was drawn from do not hold.
  - Effect. In a `CHANGELOG.md` section dated on or after the boundary date, a legacy pull request is written
    `legacy PR N`, a `PR N` form that the gates read as legacy, so that a plain `PR N` there always names a
    development pull request. Before the boundary date, `#N`, `PR N` and `legacy PR N` are all legacy.
    A rewrite of an older bullet stays in its own section, and writes `legacy PR N` when that section is dated on
    or after the boundary date. `tools/check_release.py` writes `legacy PR N` for every legacy reference in
    every section of the release notes, and keeps a development `PR N`, so the two numberings never share a
    label. `tools/check_changelog_prs.py` prints a `warn` line for every `#N` in a section dated on or after
    the boundary date, so an author sees it on the branch that adds it, before the merge.
  - Revert. The revert path is a later maintainer ruling that replaces this one.

- **Maintainer ruling of 2026-12-10 that the skill zip holds the skill folder at its root.**
  The maintainer gave this ruling on 2026-12-10, in these words: "repackage to conform to anthropic instructions".
  No reasoning was recorded beyond those words. The instructions are Anthropic's help page "Creating custom
  skills", <https://support.claude.com/en/articles/12512198-creating-custom-skills>, which says: "The ZIP should
  contain the skill folder as its root (not a subfolder)." The skill zip `secureconfig-1.0.<N>.zip` therefore
  holds one top-level folder, `secureconfig/`, with `SKILL.md` at `secureconfig/SKILL.md`.
  - Effect. This entry records the ruling; the pull request that changes `tools/_archives.py` records what it
    changed.
  - Revert. The revert path is a later maintainer ruling that replaces this one.

- **Maintainer ruling of 2026-12-02 that the quality page is public and linked from the Guides and Disclosure pages (#1549).**
  The maintainer gave this ruling on 2026-12-02, choosing "(a) link it". No reasoning was recorded beyond those
  words. The site's quality page is treated as a public page, and the Guides and Disclosure pages link to it.
  - Indexing. The maintainer then ruled on 2026-12-02, choosing "(b) keep noindex". No reasoning was recorded beyond those words. The quality page is linked for visitors and is not indexed.
  - Effect. This entry records the ruling; the pull request that adds the links records what it changed.
  - Revert. The revert path is a later maintainer ruling that replaces this one.

- **Maintainer rulings of 2026-12-01 and 2026-12-02 that the licence page names only the site's own licence, and how far that reaches (#1549).**
  The maintainer gave the first ruling on 2026-12-01, choosing "A: all sites". No reasoning was recorded beyond
  those words. Every site's licence page names only that site's own licence, with its credits and the callout
  recorded in the 2026-12-01 entry below. The shared site template's own terms are not restated on a site's
  licence page; they stay in the template's own served `LICENSE` and `NOTICE.md` under `/assets/baseline/`.
  - Reach. The maintainer gave the second ruling on 2026-12-02, choosing "(b) site pages + text, not
    README/NOTICE". No reasoning was recorded beyond those words. The licence page, the disclosure page and the
    site's text files, such as `site/llms.txt`, state only the site's own licence. The repository's `README.md`
    and `NOTICE.md` stay complete, for redistributors.
  - Effect. This entry records both rulings; the pull request that applies them to those pages and files records
    what it changed.
  - Revert. The revert path is a later maintainer ruling that replaces these.

- **Maintainer ruling of 2026-12-01 moving `traefik.md` and `docker.md` to Traefik 3.8 now (#1549).**
  The maintainer gave this ruling on 2026-12-01, choosing "(b) move to 3.8 now". When the cost was raised, the
  maintainer kept that choice. No reasoning was recorded beyond those words. `traefik.md` and `docker.md` move
  to Traefik 3.8 now, with a full re-review of every cited range and behaviour.
  - Effect. This entry records the ruling; the pull request that moves the two guides records what it changed.
  - Revert. The revert path is a later maintainer ruling that replaces this one.

- **Maintainer ruling of 2026-12-01 that the quality page's unscored cells read "not scored" (#1549).**
  The maintainer gave this ruling on 2026-12-01, choosing "(b) not scored". No reasoning was recorded beyond
  those words. A quality page cell shown as `?` reads "not scored", without "yet". The same holds for any other
  "not yet ..." cell or label on the site's own pages: it states the plain state, without "yet".
  - Effect. This entry records the ruling; the pull request that changes the cells records what it changed.
  - Revert. The revert path is a later maintainer ruling that replaces this one.

- **Maintainer ruling of 2026-12-01 on three rules for every site, with their scope (#1549).**
  The maintainer gave this ruling on 2026-12-01, choosing "A: all sites". No reasoning was recorded beyond those
  words. Three rules apply to every site: no site text refers to an orchestrator, nothing on the site's own pages
  is marked pending, and no site text mentions previous versions. The maintainer then ruled on their scope the
  same day, in the parts below.
  - Orchestrator references. The rule bars site text that refers to an orchestrator, not text that refers to a
    project. An orchestrator's name is almost always written in lower case, and project and product names have
    capitals; the rule does not bar them. Choosing "(a) keep, product names", the maintainer kept the footer's
    family cards and the project names on the licence page. Choosing "(a) keep", the maintainer kept the AIQT
    Guardrails and GRC Library prompts, links and attribution.
  - Nothing marked pending. The rule covers the site's own pages and page furniture. Corpus documents rendered as
    pages keep their defined status words. No choice text was recorded for this part.
  - No previous versions. Choosing "(a) own projects only", the maintainer limited the rule to versions of the
    maintainer's own projects, so guides keep their advice on third-party versions. Choosing "(a) keep", the
    maintainer kept the guides' Verify-step run notes on an earlier form of a block, as gate-checked evidence.
    Choosing "(a) keep" again, the maintainer kept the dated n8n advisory page.
  - Effect. This entry records the rules and their scope; each pull request that applies them records what it
    changed.
  - Revert. The revert path is a later maintainer ruling that replaces this one.

- **Maintainer ruling of 2026-12-01 that public licence text states only the current licences (#1549).**
  The maintainer gave this ruling on 2026-12-01. In the maintainer's words: "our fleet standard is to NOT mention
  previous licenses, people can find them if they go looking, but we only note the current licenses." Public
  licence text, such as `README.md`, `NOTICE.md`, the licence page and the site's text files, states only the
  current licences and makes no statement about the licences of earlier releases.
  - Everywhere. Choosing "(a) current only, everywhere", the maintainer applied this to every current file that
    states a licence. When it was raised that older tagged releases still carry their earlier licence, and that
    another option kept one findable history line, the maintainer kept that choice: "Keep (a)".
  - Records. Choosing "A: no, changelog is record", the maintainer kept `CHANGELOG.md`'s history entries as the
    release record, as written. What follows in this bullet is this pull request's reading, not the ruling's:
    internal records, such as this file and `TODO.md`, are not public licence text, so the maintainer ruling of
    2026-11-15 below stays as the record of that licence change.
  - Effect. Pull request #1547 removes the dated statements about the earlier licence from `README.md` and its
    plugin copy, `CONTRIBUTING.md`, `SECURITY.md`, `CLAUDE.md`, `AGENTS.md`, `.aiqt/PIN`, `site/llms.txt`,
    `site/llms-full.txt`, the generated instructions' header, and the licence and disclosure pages, and leaves
    `CHANGELOG.md`'s history entries as they were.
  - Revert. The revert path is a later maintainer ruling that replaces this one.

- **Maintainer ruling of 2026-12-01 on the wording of the licence page's callout (#1549).**
  The maintainer gave this ruling on 2026-12-01, choosing "A: drop public domain or". No reasoning was recorded
  beyond those words. The callout reads exactly:
  "Jeff Posluns prefers to publish openly and releases each project under the licence that best fits it: open source licences for software, and Creative Commons licences for documentation and content."
  - Effect. Pull request #1547 sets the licence page's note in `site-src/content.json` to that sentence.
  - Revert. The revert path is a later maintainer ruling that replaces this one.

- **Maintainer ruling of 2026-12-01 that the `NOTICE.md` link fix lands when its gates pass (#1549).**
  The maintainer gave this ruling on 2026-12-01, choosing "Yes, land on green". No reasoning was recorded beyond
  those words. The fix of the link and label from `NOTICE` to `NOTICE.md`, with the optional `llms-full.txt`
  wording, lands in one reviewed pull request when its gates pass, with no draft preview.
  - Effect. Pull request #1547 links `NOTICE.md` from the licence and disclosure pages, and the generated
    instructions and `llms-full.txt` headers name it.
  - Revert. The revert path is a later maintainer ruling that replaces this one.

- **Maintainer ruling of 2026-12-01 that a file in a `requirements/` directory is a requirements file (#1541).**
  The maintainer gave this ruling on 2026-12-01, choosing "(a)": treat any file under a `requirements/` folder as
  a requirements file, widen the gate selector's fail-safe pattern and add a test. No reasoning was recorded
  beyond those words.
  - Effect. `tools/select_gates.py` maps `**/requirements/**` to every section, after `**/*requirements*`, so
    `site/requirements/dev.txt` and `site-src/x/Requirements/base.txt` run the whole suite.
  - Revert. The revert path is a later maintainer ruling that replaces this one.

- **Maintainer ruling of 2026-11-30 on how far the site hold reaches under the sites standard (#1521).**
  The maintainer gave this ruling on 2026-11-30, choosing "Tooling may land (Recommended)". No reasoning was
  recorded beyond those words. Pull requests touching only `tools/`, `export/` and the project records proceed
  under normal gates and QA, while `site/` and `site-src/` stay held for the owner's go. No export of any kind runs
  until baseline 1.16.0 is announced, the infrastructure project confirms this project's account and UID
  separation, and the rule 3a.8 report is complete.
  - Effect. `TODO.md` rows 3.145 and 3.146 record the hold, and row 3.147 tracks the rule 3a.8 report.
  - Revert. The revert path is a later maintainer ruling that replaces this one.
  The 2026-12-12 ruling above (PR 37) supersedes this where it bars exports, by a ruling of 23:37Z that day.
  The ruling of 23:27Z on 2026-12-12 above (PR 38) is the owner's go for hosting the 1.1.1 zips in `site/`.
  The ruling of 22:15Z on 2026-12-13 above (PR 70) is the owner's go for hosting the 1.1.2 zips there.
  PR 71 merged at 00:19:10Z before any go was recorded in `DECISIONS.md`; the ruling of 00:20Z on 2026-12-14
  above (PR 72) followed, and reading it as the owner's go for every file PR 71 merged and its export is an inference.

- **Maintainer ruling of 2026-11-30 that the empty draft root lands with the site move (#1521).**
  The maintainer gave this ruling on 2026-11-30, choosing "With the move (Recommended)". No reasoning was recorded beyond those words. The sites standard's
  empty draft deployment root lands at cutover with the rule 9.2 move of the draft flow, as an earlier decision
  ordered for another project's draft noindex divergence, and until then it is a known divergence.
  - Effect. `TODO.md` row 3.143 records it.
  - Revert. The revert path is a later maintainer ruling that replaces this one.

- **Maintainer ruling of 2026-11-29 accepting the reversal of the #906 `converted_to_draft` cancellation (#1488).**
  The maintainer gave this ruling on 2026-11-29, choosing "Accept the reversal (Recommended)". No reasoning was
  recorded beyond those words. Draft and ready pull request runs of `.github/workflows/checks.yml` may use separate
  concurrency groups, although this reverses an effect recorded for the 2026-10-25 ruling (#906) below: converting
  a ready pull request back to a draft no longer cancels its ready run. The `converted_to_draft` trigger stays; its
  run is a draft run whose `gates` job is skipped, and it cannot cancel a ready run.
  - Effect. Pull request #1488 ends the workflow's concurrency group in `-draft-` and the event's
    `pull_request.draft` value, with `'false'` for scheduled and manual runs.
  - Revert. The revert path is a later maintainer ruling that replaces this one.

- **Maintainer ruling of 2026-11-27 that every `CHANGELOG.md` bullet has at most 3 sentences of at most 25 words (#1429).**
  The maintainer gave this ruling on 2026-11-27 at about 23:15Z, through the decision dialog. Every bullet has at
  most 3 sentences, each of at most 25 words. All earlier bullets are rewritten to the rule in batches, and a gate
  holds it. The sentence saying where `VERSION`, `plugin/plugin.json` and `plugin/skills/secureconfig/SKILL.md` go
  is dropped. Removed detail is not archived; it stays in git history and pull request bodies.
  - Word count. A D-1096 vote of 2026-11-27, confirmed by the maintainer on 2026-11-28, settled code spans: a span
    counts as one word, but a span over 60 characters or with more than 8 internal spaces is counted by its words.
    An unclosed backtick is counted as plain words. The gate counts the 60 characters as CommonMark renders the
    span's content: one space is stripped from each side only when the content both begins and ends with a space
    and is not all spaces. Internal spaces are those left after every edge space is stripped.
  - Effect. Pull request #1429 adds `tools/check_changelog_bullets.py`, its self-test and the changelog-bullets
    suite section. It lists the bullets that break the rule in `tools/changelog_bullets_legacy.txt`, capped by the
    gate's `LEGACY_MAX`, dated no later than 2026-11-27 and held to the list at the merge base. It deletes 91
    standalone version sentences naming `VERSION`, `plugin/plugin.json` and `plugin/skills/secureconfig/SKILL.md`:
    71 "... go to <version>", 1 "... go to the pull request's version" (#1348) and 19 "... stay at main's value,
    <version>, because main is higher", each with or without a final full stop. It also deletes the #1369
    sentence that described that bullet's version sentence. TODO row 3.129 tracks the batches.
  - Revert. The revert path is a later maintainer ruling that replaces this one.

- **Maintainer ruling of 2026-11-25 re-marking `windmill-loopback` and `windmill-sandbox-run` REASONED (#1399).**
  The maintainer gave this ruling, attended, through AskUserQuestion, 2026-11-25 about 13:36Z, choosing the option
  "Re-mark REASONED (Recommended)". No reasoning was recorded beyond the choice. The ruling
  settles the conflict between the O5 entry below, whose effect says these two claims "stay DEMONSTRATED", and
  CONTRIBUTING.md's definition that "DEMONSTRATED means the stated check ran against both the exposed and fixed
  states": each records only a configured-state run of the v1.817.0 release binary on loopback.
  - Effect. Pull request #1399 applies it to `low-code-builders.md`, following the precedent of
    `windmill-default-login`: both claims become REASONED as recorded earlier-form runs of Windmill v1.817.0 (the
    basis is v1.864.1), lose their `evidence` fields, and say that no exposed-state run was made and that neither was
    re-run on v1.864.1. The Windmill section and the Verify introduction say the same, and `verify-sample-tokens`
    is the guide's only DEMONSTRATED claim. The O5 entry stays as written, as the record of what #1282 did.
  - Revert. The revert path is a later maintainer ruling that replaces this one. A unit re-marked under it becomes
    DEMONSTRATED again only after a run of the v1.864.1 binary, or of a later basis, records both the exposed and the
    fixed state, with what each observed and the binary version.

- **Maintainer ruling of 2026-11-24 ratifying the proxy decision on one copy block per install route (#1389).**
  The maintainer gave this ruling through AskUserQuestion in an attended session on 2026-11-24, answered between
  16:28Z and 16:33Z. The record of the ruling given to this pull request gives the question, the label and
  description of each of the three options offered, and the choice. The question, the labels and the descriptions
  are quoted exactly.
  The question read, quoted one sentence at a time:
  "Mode is now attended, so here are the decisions made while you were away, one at a time."
  "1 of 2: the fleet vote on the install page."
  "#1388 adds the shared plugin catalogue (jposluns/plugins) as a second install route next to this repository's own."
  "lab_infra, guardrails and grc voted unanimously for option A: four copy boxes (each route gets one box for in-session slash commands and one for shell commands)."
  "Conditions: the build refuses any count but 4; each box holds exactly one route (one marketplace add plus its matching install)."
  "#1388 does this, both QA families found it ready, and its gates check is running now."
  "Do you ratify A?"
  One option was "Ratify A (Recommended)", whose description read:
  "Keep four boxes, one route each, as built. #1388 merges when its gates check passes at its head."
  Another was "Two boxes instead", whose description read:
  "One box per route holding both forms. That means reworking #1388 and another QA round before it merges."
  The remaining option was "Hold #1388", whose description read:
  "Don't merge yet; I'll say what to change."
  The maintainer chose "Ratify A (Recommended)". No reasoning was recorded beyond the choice.
  - Effect. This ruling confirms "Proxy decision of 2026-11-24 on one copy block per install route, for the
    maintainer's later review (#1388)", below, which stays listed under "Proxy decisions awaiting maintainer review"
    as the record of the vote. Option A, which #1388 applies, stands: README.md's install section holds four fenced
    blocks, one route in one form each, and the checks #1388 added stay.
  - Revert. The revert path is a later maintainer ruling that withdraws or replaces this one, then a pull request
    that follows it and changes the install section and the checks #1388 added. That pull request keeps every
    existing entry in `CHANGELOG.md` and `DECISIONS.md`, adds its own `CHANGELOG.md` entry, and records the new
    ruling here.
- **Maintainer ruling of 2026-11-23 on squash subjects after the newest merge commit, closing TODO row 3.128 (#1387).**
  The maintainer gave this ruling through AskUserQuestion in an attended session, answered at about 22:47Z. The
  record of the ruling given to this pull request gives the question, the label and description of each of the
  three options offered, and the choice. The question, the labels and the descriptions are quoted exactly.
  The quotation renders the record's PR-number markers as code spans, because the repository's placeholder gate refuses them otherwise: each code span `(#N)` stands for the same marker in single quotes, and in 'Merge pull request `#N`' the record's single quotes are kept and only the marker is the code span `#N`; no other character differs from the record.
  The question read, quoted one sentence at a time:
  "Row 3.128 (secureconfig changelog-coverage gate, tools/check_changelog_prs.py)."
  "After the squash-only switch, every PR lands as one squash commit whose subject should end `(#N)`."
  "The gate quietly skips a squash commit whose subject lacks `(#N)`, so that PR's CHANGELOG entry goes unchecked."
  "Two complications: the gate can't read repository settings, so it doesn't know when the switch happened; and CI checks out a temporary merge commit with no `(#N)`, which any rule must skip."
  "How should the gate handle this?"
  One option was "Record a switch commit", whose description read:
  "Prediction. A small file in the repository names the first squash-landed commit. From that commit on, every first-parent commit on main must end in `(#N)`, or the gate fails. CI's temporary merge commit is skipped. A direct commit to main after the switch would fail it."
  Another was "Infer from history", whose description read:
  "My recommendation: no file to keep in sync. Every first-parent commit after the newest 'Merge pull request `#N`' commit on main is treated as squash-landed and must end in `(#N)`. CI's temporary merge commit is skipped. Merge commits can't land after the switch, so the boundary is exact."
  The remaining option was "Leave it, document only", whose description read:
  "Go-wild option. Keep the gate as it is, and rely on GitHub's default squash subject, which already ends `(#N)`. CONTRIBUTING says never to edit it away. Row 3.128 closes as accepted."
  The maintainer chose "Infer from history". No reasoning was recorded beyond the choice.
  - Effect. By the chosen option's description, every first-parent commit after the newest merge commit on `main`
    is treated as squash-landed and must end in `(#N)`, and CI's temporary merge commit is skipped. What follows in
    this bullet is this pull request's reading, not the description's. In that reading, #1387 carries the ruling
    out in `tools/check_changelog_prs.py`, which fails naming each such commit whose subject does not end in
    `(#N)`. The newest merge commit is the newest first-parent commit whose subject begins
    `Merge pull request #N from `, the pattern the gate already reads, and if there is none every first-parent
    commit is treated as squash-landed. The gate takes `main` to be `refs/remotes/origin/main`, or
    `refs/heads/main` when that ref does not exist, and fails if neither exists. A commit is on `main` when
    `git rev-list --first-parent` from that ref lists it, and only those commits that HEAD's history also holds
    are checked, so CI's temporary merge commit at HEAD and a branch's own commits are skipped and a local run on
    a pull request's branch does not fail on them. A direct commit to `main` after the switch whose subject does
    not end in `(#N)` fails the gate. Commits at or before the newest merge commit are read as before. Twelve new
    cases in `tools/test_changelog_prs.py` check this, and row 3.128 is in `DONE.md`.
  - Revert. The revert path is a later maintainer ruling that withdraws or replaces this one, then a pull request
    that follows it. That pull request keeps every existing entry in `CHANGELOG.md` and `DECISIONS.md`, adds its
    own `CHANGELOG.md` entry, and records the new ruling here.
- **Maintainer ruling of 2026-11-21 on moving to squash-only landing (#1384).**
  The maintainer gave this ruling through AskUserQuestion in an attended session, answered at about 19:50Z. The
  record of the ruling given to this pull request, which the orchestrator checked against the session transcript,
  gives the question, the label and description of each of the three options offered, and the choice. The
  question, the labels and the descriptions are quoted exactly. The question read, quoted one sentence at a time:
  "Squash-only merges for jposluns/secureconfig (asked by guardrails for you)."
  "A worker's read-only assessment says it fits after changes."
  "(a) tools/check_release.py assumes merge commits; a fix is drafted but not applied."
  "(b) tools/check_sitemap_lastmod.py would go red when a PR that edits a listed page lands on a later day than its page commit."
  "That needs a rule from you."
  "(c) Some docs go stale."
  "No release process here needs real merge commits."
  "Repository settings are yours to change."
  "What should happen?"
  One option was "Prepare, then switch", whose description read:
  "Prediction, following guardrails' switch at your direction. A PR lands the check_release.py fix and doc updates. On landing day the page commit is re-dated and lastmod set, so the sitemap gate stays as it is. Then you set squash-only in Settings and in the main ruleset."
  Another was "Keep merge commits", whose description read:
  "My recommendation. This repo's kit, gates and records rely on merge commits (merge_main BASE and TESTED, PR-numbered merge subjects). PRs already get a per-commit review, and same-day re-dating adds a manual step to every page edit. Record the reasons and change nothing."
  The remaining option was "Switch, loosen the date gate", whose description read:
  "Go-wild option. Land the check_release.py fix, and change the sitemap gate to accept any lastmod from the page commit's date to the landing date, which weakens that check. Then switch to squash-only."
  The maintainer chose "Prepare, then switch". No reasoning was recorded beyond the choice.
  - Effect. By the chosen option's description, a pull request lands the check_release.py fix and doc updates; on
    landing day the page commit is re-dated and `lastmod` set, so the sitemap gate stays as it is; then the
    maintainer sets squash-only in Settings and in the main ruleset. In this pull request's reading, #1384 is that
    pull request, and it carries out the first step as follows. `tools/check_release.py` accepts a target whose
    subject ends in `(#N)`, a squash commit's shape, as well as one that begins `Merge pull request #N from `,
    reading both with `merged_number()` from `tools/check_changelog_prs.py`, and names the target's pull request in
    the release body and notes either way. `tools/test_release.py` adds a fixture whose `main` holds real merge
    commits and then squash commits, and the releases before, across and after that move pass. The docstrings of
    `tools/check_release.py` and `tools/check_changelog_prs.py`, a comment in `tools/test_changelog_prs.py`,
    `CONTRIBUTING.md` and `SECURITY.md` now describe both shapes. Also in this pull request's reading, the page
    commit is the commit that changes a page listed in `site/sitemap.xml`, and the sitemap gate is
    `tools/check_sitemap_lastmod.py`, whose code #1384 leaves unchanged; its docstring and `CONTRIBUTING.md`'s
    "Shipping a change" section give the landing-day procedure. Not yet carried out: the last step, which the
    description places after that pull request lands; in this pull request's reading, pull requests land as merge
    commits until then.
  - Revert. The revert path is a later maintainer ruling that withdraws or replaces this one, then a pull request
    that follows it. That pull request keeps every existing entry in `CHANGELOG.md` and `DECISIONS.md`, adds its
    own `CHANGELOG.md` entry, and records the new ruling here. This pull request's reasoning, which the record does
    not give, is that if the repository settings were changed, the maintainer would change them back, and that
    squash commits already on `main` would stay there, so that pull request would keep the squash shape in
    `tools/check_release.py` and its tests unless the new ruling says otherwise.
- **Maintainer ruling of 2026-11-21 re-raising only the statuses whose signal ends a process, closing TODO row 3.121 (#1385).**
  The maintainer gave this ruling through AskUserQuestion in an attended session, answered at about 19:56Z. The
  record of the ruling gives the question and the label and description of each of the three options offered, and
  the question, labels and descriptions are quoted exactly. The question is quoted whole in three consecutive
  parts, and it began:
  "Row 3.121 (secureconfig suite). Since your 11-20 ruling, a whole run that ends with a status from 129 to 192 sends itself the signal of that number minus 128."
  It went on:
  "A section's plain 'exit 147' therefore sends STOP and leaves the suite stopped, and 148 to 150 send TSTP, TTIN or TTOU, which can stop it too. Statuses 145, 146, 151 and 156 send signals that don't end a process, so the run exits with that status."
  It ended:
  "Bash can't tell a plain 'exit 143' from a real death by TERM, so the fix has to choose by status. Which direction should the fix take?"
  One option was "Skip only the stop signals", whose description read:
  "Prediction: keep your 11-20 rule, the smallest change. For statuses 147 to 150 the run exits with the status instead of sending a stop signal. Everything else stays as ruled."
  Another was "Re-raise only fatal signals", whose description read:
  "My recommendation. Re-raise only statuses whose signal ends a process by default (for example 129, 130, 143), and exit with the status for every other one: stop signals (147 to 150), signals that don't end a process (145, 146, 151, 156) and anything unusual. Both modes behave the same, and the rule is easy to state."
  The remaining option was "Stop re-raising", whose description read:
  "Go-wild option. Withdraw the 11-20 rule: a whole run always exits with its status, and only a signal the suite itself caught is re-raised. This changes what callers see for 'exit 143'."
  The maintainer chose "Re-raise only fatal signals". No reasoning was recorded beyond the choice. In this pull
  request's reading, this ruling refines the ruling of 2026-11-20 answered at about 23:55Z, below.
  - Effect. By the chosen option's description, only statuses whose signal ends a process by default, for example
    129, 130 and 143, are re-raised, and every other status is the exit status: stop signals (147 to 150), signals
    that do not end a process (145, 146, 151 and 156) and anything unusual. Both modes behave the same. What
    follows in this bullet is this pull request's reading, not the description's. In that reading, #1385 carries
    the ruling out in a whole run: `par_flush` and the serial run's supervisor send the run the signal of a status
    from 129 to 192 minus 128 only when that signal ends a process by default by the Linux default actions in
    signal(7), which `suite_fatal_status` in `tools/run_all_checks.sh` decides and its comment states. Every
    real-time signal, 32 to 64, ends a process by default, so `exit 160` still ends the run by signal 32. Under
    `--sections` the status stays the exit status. The Gates section of `CLAUDE.md` and `AGENTS.md` and the
    header of the script say so, case T24 in `tools/test_parallel_suite.py` checks it in both modes, and row 3.121
    is in `DONE.md`.
  - Revert. The revert path is a later maintainer ruling that withdraws or replaces this one, then a pull request
    that follows it. That pull request keeps every existing entry in `CHANGELOG.md` and `DECISIONS.md`, adds its
    own `CHANGELOG.md` entry, and records the new ruling here.
- **Maintainer ruling of 2026-11-21 confirming the proxy decision on TODO row 3.104 (#1381).**
  The maintainer gave this ruling through AskUserQuestion in an attended session, answered at about 18:58Z. The
  question asked whether to merge #1381 and summarized the row, the two diagnoses, with no case in 7,929 instrumented
  launches, the unanimous vote and the reopen trigger. The record of the ruling gives the label and description of
  each of the three options offered, and the labels and descriptions are quoted exactly. One option was "Merge it
  (Recommended)", whose description read: "Main is merged in, CI runs on that exact head, and #1381 merges on green.
  Row 3.104 closes, with its reopen trigger recorded." Another was "Keep the row open", whose description read:
  "Close #1381 unmerged, and add the diagnosis counts to row 3.104 instead." The remaining option was "Diagnose
  further", whose description read: "Run more probes first, for example on 2 pinned CPUs or another bash version,
  before deciding." The maintainer chose "Merge it (Recommended)". No reasoning was recorded beyond the choice.
  - Effect. This ruling confirms "Proxy decision of 2026-11-21 on closing TODO row 3.104 as not reproduced, for the
    maintainer's later review (#1381)", below, which stays listed under "Proxy decisions awaiting maintainer review"
    as the record of the vote. Option A, which #1381 applies, stands: row 3.104 is in `DONE.md` as dropped, not
    reproduced, and reopens on any recorded run-on after a TERM whose kill returned 0.
  - Revert. The revert path is a later maintainer ruling that withdraws or replaces this one, then a pull request
    that follows it: it moves row 3.104 back to `TODO.md` and removes its `DONE.md` row, or keeps the row closed on
    that ruling's terms. That pull request keeps every existing entry in `CHANGELOG.md` and `DECISIONS.md`, adds
    its own `CHANGELOG.md` entry, and records the new ruling here.
- **Maintainer ruling of 2026-11-20 on the exit status of a whole serial run under the row 3.49 supervisor (#1377).**
  The maintainer gave this ruling through AskUserQuestion in an attended session, answered at about 23:55Z. The
  record of the ruling names its subject as "row 3.49 exit status" and does not hold the full question text: a whole
  serial run that ends with a status from 129 to 192 not caused by a signal now sends itself the signal of that
  number minus 128, as the parallel driver's does. The label and description are quoted exactly. The maintainer chose
  "Accept, match parallel (Recommended)", whose description read:
  "Serial matches the parallel driver's existing convention; CLAUDE.md's Gates section and a TODO row record the 129-192 case (including that 147-150 would stop the suite). Predicted and best for the project."
  A probe for #1377 in a new session with no terminal found that a section's `exit 147` in a whole run left the
  supervisor and the parallel driver stopped, but that `exit 148` gave exit 148, since Linux discards TSTP, TTIN and
  TTOU for an orphaned process group; 149 and 150 were not run.
  The record of the ruling also says that the row 3.49 change is to carry this ruling in `DECISIONS.md` and in the
  Gates section, and is to renumber its rows to 3.121 to 3.123, with the Next ids line at 3.124.
  - Effect. Carried out by #1377. In a whole serial run, the supervisor re-raises a status from 129 to 192 as the
    signal of that number minus 128, by the rule that `par_flush` applies in a whole parallel run, so a section's
    `exit 143` ends either run by TERM, where before #1377 the serial run exited with 143. A status of 145, 146,
    151 or 156 sends CHLD, CONT, URG or WINCH, which by default do not end a process, so the run exits with that
    status, and `exit 160` ends it by signal 32. The Gates section of `CLAUDE.md` and `AGENTS.md` states this for
    both modes, including that a status of 147 stops the suite and that 148 to 150 send stop signals that Linux
    discards for an orphaned process group (148 measured; 149 and 150 not run), and that may stop a run whose
    process group is not orphaned. Row 3.121 in `TODO.md` records the case for both modes.
  - Revert. The revert path is a later maintainer ruling that withdraws or replaces this one, then a pull request
    that follows it. That pull request keeps every existing entry in `CHANGELOG.md` and `DECISIONS.md`, adds its
    own `CHANGELOG.md` entry, and records the new ruling here.
- **Maintainer ruling of 2026-11-20 that the row 3.49 supervisor meets the 2026-11-19 output rule (#1377).**
  The maintainer gave this ruling through AskUserQuestion in an attended session, answered at about 23:13Z, on
  whether the plan for TODO row 3.49 meets the ruling of 2026-11-19 below that the serial run may become a
  supervised child only if every existing test's serial output stays byte-identical. The label and description are
  quoted exactly. The maintainer chose "Meets it, PID set aside (Recommended)", whose description read:
  "Treat the job-notice PID like the run-varying fields CLAUDE.md already sets aside, document the BASH_ENV difference, and implement the plan with full two-family QA. Predicted and best for the project."
  The record of the ruling also says that the implementation follows the merge of #1374, which touches the same
  driver, and that a pending-decisions entry, "Row 3.49 supervisor and the byte-identity ruling", is to be marked
  DECIDED; `PENDING-DECISIONS.md` holds no such entry, so nothing there changes.
  - Effect. Carried out by #1377, which follows the merge of #1374. With `SECURECONFIG_SUITE_JOBS` unset or
    1, `tools/run_all_checks.sh` runs the serial run as a supervised child, which passes a HUP, INT or TERM sent to
    the suite's PID on to every process below it and dies by that signal; a process that ignores the signal, as a
    gate's own background children ignore an INT, goes on running. `CLAUDE.md` and `AGENTS.md` add the PID
    in bash's job notice to the fields that output identity sets aside and say that `BASH_ENV` is read by both
    shells, so anything it prints appears twice. Row 3.49 is in `DONE.md`. The two-family QA that the description
    names is the review of #1377 and is not recorded here.
  - Revert. The revert path is a later maintainer ruling that withdraws or replaces this one, then a pull request
    that follows it. That pull request keeps every existing entry in `CHANGELOG.md` and `DECISIONS.md`, adds its
    own `CHANGELOG.md` entry, and records the new ruling here.
- **Maintainer ruling of 2026-11-20 confirming the proxy decision on TODO row 3.111 (#1375).**
  The maintainer gave this ruling through AskUserQuestion in an attended session, answered at about 23:08Z. The
  orchestrator's private record of the ruling gives the chosen label and description, and both are quoted exactly.
  The maintainer chose "Accept A, merge (Recommended)", whose description read: "Option A stands; #1375 merges after
  its fix-diff round converges on both families and gates pass at the exact head. Predicted and best for the
  project." No reasoning was recorded beyond the choice.
  - Effect. This ruling confirms "Proxy decision of 2026-11-20 on where `reason_present()` lives for the two
    Pages-build readers of TODO row 3.111, for the maintainer's later review (#1375)", below, which stays listed under
    "Proxy decisions awaiting maintainer review" as the record of the vote. Option A, which #1375 applies, stands:
    `tools/_reason.py` holds `reason_present()`, and both parsers of `tools/redirects_allowlist.txt` use it.
  - Revert. The revert path is a later maintainer ruling that withdraws or replaces this one, then a pull request
    that follows it: it moves `reason_present()` back or replaces the new module, and row 3.111 reopens or stays
    closed on that ruling's terms. That pull request keeps every existing entry in `CHANGELOG.md` and
    `DECISIONS.md`, adds its own `CHANGELOG.md` entry, and records the new ruling here.
- **Maintainer ruling of 2026-11-19 on the serial run of TODO row 3.49 (#1368).**
  The maintainer gave this ruling through AskUserQuestion in an attended session, answered at about 15:45Z. The
  full question text is held in the orchestrator's private session record. The label and description are quoted
  exactly. The maintainer chose "Yes, if output identical (Recommended)", whose description read:
  "Allowed only if every existing test's serial output stays byte-identical; any changed line is named in the PR for review before merge."
  - Effect. Carried out by #1377, under the ruling of 2026-11-20 above, which judged that the supervised serial
    run meets this rule with the PID in bash's job notice set aside like the other fields that vary between any
    2 runs. The serial run is now a supervised child of the suite's own shell, and row 3.49 is in `DONE.md`.
    Before #1377, since #1366, which carried out the 3.105 ruling below, row 3.49 said that the `llms-full`
    section runs `scripts/build-llms-full.sh --check`, which never writes `site/llms-full.txt`, and sets no EXIT
    trap, and the `# exclusive:` line of `tools/run_all_checks.sh` names `plugin` alone, so the `llms-full`
    section no longer runs alone.
  - Revert. The revert path is a later maintainer ruling that withdraws or replaces this one, then a pull request
    that follows it. That pull request keeps every existing entry in `CHANGELOG.md` and `DECISIONS.md`, adds its
    own `CHANGELOG.md` entry, and records the new ruling here.
- **Maintainer ruling of 2026-11-19 on the scope of TODO row 3.49: Linux, Bash 5.1 or later and `/proc` (#1368).**
  The maintainer gave this ruling through AskUserQuestion in an attended session, answered at about 15:44Z. The
  full question text is held in the orchestrator's private session record. The label and description are quoted
  exactly. The maintainer chose "Linux, bash 5.1+, /proc (Recommended)", whose description read:
  "Supervisor design; find the gate's process tree via /proc; best-effort with the race documented; macOS and older bash out of scope."
  - Effect. Carried out by #1377: the serial run's supervisor in `tools/run_all_checks.sh` finds the gate's
    process tree through `/proc/PID/task/*/children` and stops it on a HUP, INT or TERM sent to the suite's PID,
    best-effort, and row 3.122 in `TODO.md` records the cases it leaves. Row 3.49, which asked for a design of a
    fix for a TERM sent only to the suite's own PID that does not stop a running gate, is in `DONE.md`.
  - Revert. The revert path is a later maintainer ruling that withdraws or replaces this one, then a pull request
    that follows it. That pull request keeps every existing entry in `CHANGELOG.md` and `DECISIONS.md`, adds its
    own `CHANGELOG.md` entry, and records the new ruling here.
- **Maintainer ruling of 2026-11-19 choosing option A, a `--check` mode, for TODO row 3.105 (#1368).**
  The maintainer gave this ruling through AskUserQuestion in an attended session, answered at about 15:43Z. The
  full question text is held in the orchestrator's private session record. The label and description are quoted
  exactly. The maintainer chose "A: --check mode (Recommended)", whose description read:
  "Add a --check mode to scripts/build-llms-full.sh that builds to a temp file and compares; the suite section stops rewriting the committed file and drops its restore trap."
  - Effect. Carried out by #1366, and nothing that the description names is left. `scripts/build-llms-full.sh` has
    a `--check` mode that builds the bundle into a temporary file and compares it with the committed
    `site/llms-full.txt` without writing that file. The llms-full section of `tools/run_all_checks.sh` runs
    `--check`, so it no longer rewrites or restores `site/llms-full.txt` and sets no EXIT trap, and row 3.105 is in
    `DONE.md`. Row 3.109 in `TODO.md`, which #1366 added and which is still open, records that a SIGKILL leaves the
    temporary file of `--check` behind; no committed file is affected.
  - Revert. The revert path is a later maintainer ruling that withdraws or replaces this one, then a pull request
    that follows it. That pull request keeps every existing entry in `CHANGELOG.md` and `DECISIONS.md`, adds its
    own `CHANGELOG.md` entry, and records the new ruling here.
- **Maintainer ruling of 2026-11-19 to amend one sentence of the #343 entry and close TODO row 3.86 (#1368).**
  The maintainer gave this ruling through AskUserQuestion in an attended session, answered at about 15:43Z. The
  full question text is held in the orchestrator's private session record. The label and description are quoted
  exactly. The maintainer chose "Amend it (Recommended)", whose description read:
  "Change only that sentence to \"The maintainer then chose ...\" in a small records PR and close row 3.86."
  - Effect. Carried out by #1365. Row 3.86 in `DONE.md` records that a sentence of the retained entry on the
    vendored AIQT files' licence (#343) referred to the maintainer by a pronoun. That sentence now reads "The
    maintainer then chose to keep CC0 with the exception.", no other word of that entry changed, and row 3.86
    moved to `DONE.md`.
  - Revert. The revert path is a later maintainer ruling that withdraws or replaces this one, then a pull request
    that changes that sentence to match the new ruling. That pull request keeps every other part of the existing
    entries in `CHANGELOG.md` and `DECISIONS.md`, adds its own `CHANGELOG.md` entry, and records the new ruling here.
- **Maintainer ruling of 2026-11-18 closing TODO row 3.87 as not a defect (#1368).**
  The maintainer gave this ruling through AskUserQuestion in an attended session, answered at about 22:41Z. The
  full question text is held in the orchestrator's private session record. The label and description are quoted
  exactly. The maintainer chose "Close as not a defect (Recommended)", whose description read:
  "Move 3.87 to DONE.md as not a defect, citing the 205-bullet convention; no CHANGELOG change."
  - Row 3.87 in `DONE.md` asks to decide whether the bullets of `CHANGELOG.md` take one form, after noting that
    some put a full stop before their pull request reference and some do not. It records that in
    `CHANGELOG.md` at #1360, with a wrapped bullet's lines read as one, 220 of its 1398 bullets end with a full stop,
    a space and their `(#N)` reference, 674 end with their `(#N)` reference and no full stop before it, and 504 end
    otherwise. It also records that every bullet that ends with the reference of #1341 or a later pull request, 20
    in all, puts a full stop before it.
  - Effect. Carried out by #1360, which moved row 3.87 to `DONE.md` as retired under this ruling, with those
    counts, and changed no `CHANGELOG.md` bullet for the row.
  - Revert. The revert path is a later maintainer ruling that withdraws or replaces this one, then a pull request
    that follows it. That pull request keeps every existing entry in `CHANGELOG.md` and `DECISIONS.md`, adds its
    own `CHANGELOG.md` entry, and records the new ruling here.
- **Maintainer ruling of 2026-11-18 that the next release waits for a change to shipped content (#1368).**
  The maintainer gave this ruling through AskUserQuestion in an attended session, answered at about 22:39Z. The
  full question text is held in the orchestrator's private session record. The label and description are quoted
  exactly. The maintainer chose "Hold for content (Recommended)", whose description read:
  "Cut the next release only after a merge changes a guide, the skill or the plugin's shipped files; otherwise no release."
  - Effect. Not yet carried out: `CONTRIBUTING.md`'s Releasing section does not state this ruling, and
    `CHANGELOG.md` records no release after `v1.0.1351`, whose target is the merge of #1351.
  - Revert. The revert path is a later maintainer ruling that withdraws or replaces this one, then a pull request
    that follows it. That pull request keeps every existing entry in `CHANGELOG.md` and `DECISIONS.md`, adds its
    own `CHANGELOG.md` entry, and records the new ruling here.
- **Maintainer rulings of 2026-11-15 on `site/_redirects`: the no-redirect rule is lifted for the two `-latest`
  links plus a gated allowlist, and aged-out zips redirect to their release assets (#1346).**
  Three rulings, each in an attended session. At about 16:54Z, in a direct console message, the maintainer wrote:
  "if -latest needs a redirect, then we'll life the no redirect rule" ("life" read as "lift"). This lifts the
  owner's rule that `site/_redirects` never exists, which `tools/check_draft.py` enforced by refusing the file
  outright. At about 17:31Z, through AskUserQuestion in free form, the maintainer set the scope: "two -latest plus
  a gated list, and inform the other orchestrators that this is what you're doing, and inform posluns in case the
  template needs something fro this." The option offered read: "Go-wild: admit the two -latest rules now, and add
  a reviewed allowlist file so future redirects (renamed pages, old guide URLs) can be added one at a time with a
  gate checking each target exists." At about 17:37Z, on release question 1d (keep superseded zips published?),
  the maintainer chose "Keep all, move old to releases", whose description read: "Go-wild: keep every versioned
  URL working forever by redirecting old site zips to their GitHub release assets once they age out, through the
  gated redirect list you just approved." Posluns was informed and replied on 2026-11-16 that the site template
  needs no change for the `-latest` redirects, that the refusal was this project's own rule, and that the
  template's own checks require that no live `/draft` redirect is in `_redirects`, so the gate keeps refusing any
  `/draft` entry.
  - Effect, in the same change as this entry. `tools/check_draft.py` admits `site/_redirects` only when it holds
    the generator's header, entries of the new gated `tools/redirects_allowlist.txt` and, written only once a
    release record exists, the two `-latest` 302 lines, naming one version's archives staged in
    `site/downloads/`. An entry is `SOURCE TARGET 302` with a reason; each root-relative source and target is
    percent-decoded to a normal form and refused when it keeps a `.`, `..` or empty segment, carries a `*`,
    `:`, `?` or `#`, or is scheme-relative, so a gated field is one exact literal path, never a splat,
    placeholder, query or fragment form. The source has no trailing slash and names no file under `site/` by
    its exact path, an index, `.html` or `.htm` completion, or another case, and the target is a file under
    `site/` outside `/downloads/` whose name does not end `.zip` and whose bytes carry no archive signature
    the gate reads, or an aged-out versioned zip's own GitHub release asset. It still refuses every other
    redirect and any `/draft` entry, in the file or the allowlist, so a missing path still gets the 404 page
    with status 404. `tools/gen_hosted.py` writes the file whole from the allowlist and the cumulative
    release record `releases/SHA256SUMS` (the 1c ruling of 2026-11-15: one file gaining each release's lines,
    newest first). `tools/check_hosted.py` holds the committed file to that output, every release-asset
    entry to the record (a recorded zip that is no longer staged), and `site/downloads/` itself to the
    record: a staged file no record names is refused.
  - Revert. Restore the `site/_redirects exists` refusal in `tools/check_draft.py`, in place of its gated
    admission (`redirect_findings()` and `allowlist_entries()`), and its test case. Remove
    `tools/check_hosted.py`, `tools/test_hosted.py`, `tools/redirects_allowlist.txt`, the
    `plugin-distribution` section, and the `tools/check_hosted.py` line of `scripts/pages-build.sh` with
    the item of that script's header comment that names it. Remove the gate tooling's other references to
    that section too: in `tools/select_gates.py`, the `site/marketplace.json` entry of `MAP`, its comment
    and the docstring sentence on that file, and in `tools/test_select_gates.py`, the
    `site/marketplace.json` case and its whole item, parenthesis included, in the docstring's list of
    cases, after which that file selects the site sections alone. In `tools/test_draft.py`, remove every
    other case that plants a `site/_redirects`, `ASCII_CASES` included: the restored refusal fails each
    case that expects such a tree to pass, and the rest test the removed admission. Then remove from that
    file everything that only the removed cases use, with its comments: the emptied `ASCII_CASES` list,
    its loop in `main()`, the ok line's clause counting it and the docstring paragraph on it,
    `ASCII_STDOUT` and the `ascii_stdout` parameter of `run()`, and every helper and constant that only
    those cases read. Also remove the in-process check in `main()` that holds `PUBLISHED_TARGETS` to
    `scripts/build-site.py`'s `PUBLISHED`, with its comment and the `importlib.util` import that only that
    check uses. In `tools/check_draft.py`, remove every constant and helper that only the removed
    admission uses, `PUBLISHED_TARGETS` among them, with its comments. Once a release record exists,
    `tools/gen_hosted.py` writes `site/_redirects` and `scripts/build-site.py --check` requires it, so a
    revert changes both. In `tools/gen_hosted.py`, remove `redirects_text()`, the `redirects` value in
    `main()` and the write that uses it, and every constant and helper that only the removed code uses,
    with its comments: `REDIRECTS`, `ALLOWLIST`, `ENTRY`, `HEADER`, `read_allowlist()` and
    `latest_lines()`. In `scripts/build-site.py`, remove `_redirects` from `HOSTED` and from the files
    that `hosted_problems()` expects, so the root `--check` refuses a `site/_redirects` as a file outside
    `PUBLISHED`, and make the finding that function returns when the record or `plugin/plugin.json` cannot
    be used name `marketplace.json` alone. In `tools/test_build_site.py`, remove from the hosted cases the
    `_redirects` they write into the output folder, the `tools/redirects_allowlist.txt` they write beside
    it, the `(d / "tools").mkdir()` line that creates its folder and the `shutil.rmtree(d / "tools")` line
    that deletes that folder, and the cases for an edited and a missing `_redirects`. Remove any committed
    copy of `site/_redirects`. Whether or not a copy is committed, remove the optional `site/_redirects`
    copy line of `export/public-allowlist.txt`. Then rewrite every docstring, comment and printed line,
    and CONTRIBUTING.md's Releasing step 9, that still names a removed file or describes an admitted or
    generated `site/_redirects`, among them those in `tools/check_draft.py`, `tools/test_draft.py`,
    `tools/gen_hosted.py`, `tools/test_build_site.py`, `scripts/build-site.py` and
    `export/public-allowlist.txt`. Then record the withdrawing ruling here.
    `scripts/build-site.py` imports `tools/gen_hosted.py`:
    `hosted_problems()` holds the generated files to its output, and the build also reads
    `site-src/content.json` through its `json_object` reader. So removing `tools/gen_hosted.py` needs
    `hosted_problems()` and its call removed and the build given its own JSON object reader first; until
    then `tools/gen_hosted.py` stays.
- **The relicence pull request: the whole project moves to the Apache License 2.0, carrying out the maintainer's
  ruling of 2026-11-15 (#1341).**
  This pull request is the second of the two that the ruling's entry below (#1336) describes; it carries the ruling
  out. It follows the facts recorded with that ruling: the copyright line "Copyright 2026 Jeff Posluns", the
  template owner's licence facts (the pinned template is CC0 1.0, its fonts SIL OFL 1.1, its marks their owners'
  trademarks), that the project has no other contributors, and that material copied from other projects keeps its
  own licence.
  - Effect, applied in the same change as this entry. `LICENSE` is the Apache License 2.0 text, byte for byte the
    vendored `.aiqt/LICENSE`. `NOTICE` is an Apache NOTICE: the project name and URL, the line
    "Copyright 2026 Jeff Posluns", and the third-party attributions (the AIQT Guardrails material with its own
    `.aiqt/NOTICE`, the site template's CC0 1.0 files, the template's fonts and the card builder's Inter fonts
    under the SIL OFL 1.1, and the marks and names neither licence grants). `scripts/build-plugin.sh` now copies
    the root `LICENSE` and `NOTICE` into `plugin/skills/secureconfig/` too, so the skill zip carries them, as the
    entry below says this pull request does, and `tools/test_generated_committed.py` checks all 4 copies. Every
    licence statement is updated: README.md, CONTRIBUTING.md (its contribution clause now licenses contributions
    under Apache-2.0 section 5), SECURITY.md, CLAUDE.md and AGENTS.md, the `license` fields of `plugin/plugin.json`
    and `plugin/skills/secureconfig/SKILL.md`, `.aiqt/PIN`, `site-src/content.json` and `site/llms.txt`. The header
    `scripts/build-llms-full.sh` writes into `site/llms-full.txt` now points the llms-full release asset at the
    repository's `LICENSE` and `NOTICE`, and the licence and disclosure pages are regenerated.
  - Unchanged. Versions before 1.0.1341, including the releases `v1.0.1211`, `v1.0.1295` and `v1.0.1317`, remain
    under CC0 1.0 Universal, and no published tag moves. The third-party exceptions stay as they were, stated for
    the new licence. No per-file licence headers are added.
  - Revert. The revert path is a later maintainer ruling that withdraws or replaces the 2026-11-15 ruling, then a
    pull request that follows it. That pull request keeps every existing entry in `CHANGELOG.md` and `DECISIONS.md`,
    adds its own `CHANGELOG.md` entry, and records the new ruling here.
- **Maintainer ruling of 2026-11-15 on the public identity: personal identity everywhere (#1336).**
  The maintainer gave this ruling through AskUserQuestion in an attended session, answered at about 22:46Z. The
  record gives only the chosen option, noting that it was not the recommended project identity, and no reasoning
  beyond the choice. The label and description are quoted exactly. The maintainer chose
  "Personal identity everywhere", whose description read:
  "Export commits use your own git identity, and the README keeps its maintainer section."
  - Effect. This pull request changes no file under this ruling; it enters the ruling here. The part of the
    overnight plan that the next entry quotes includes "personal git identity".
  - Revert. The revert path is a later maintainer ruling that withdraws or replaces this one, then a pull request
    that follows it. That pull request keeps every existing entry in `CHANGELOG.md` and `DECISIONS.md`, adds its
    own `CHANGELOG.md` entry, and records the new ruling here.
- **Maintainer ruling of 2026-11-15 that the whole project moves to the Apache License 2.0 from the change onward (#1336).**
  The maintainer gave this ruling through AskUserQuestion in an attended session, answered at about 17:33Z, after
  writing on question 1b:
  "I'm thinking of changing this project to Apache 2.0, as it now contains code. Consider and advise."
  The advice given recommended a split, code under Apache and guides under CC0. The labels, descriptions and the
  maintainer's words in this entry are quoted exactly. The maintainer chose "Whole project Apache-2.0", whose
  description read:
  "Everything moves to Apache-2.0 from the change onward (earlier versions stay CC0): one licence, simplest to state, with the attribution and NOTICE conditions applying to guide content too."
  This overrode the recommended split, and no other reasoning was recorded. The record says the ruling supersedes
  question 1b. The record's note on question 1b, which is the orchestrator's summary and not the maintainer's
  words, says that the zips will carry `LICENSE` and `NOTICE` under the new licence. The orchestrator, who wrote
  that note at 17:33Z, meant both zips that #1333 would add. The release built no zip then: pull request #1333,
  which made each release carry a skill zip and a plugin zip and dropped the plugin `.tar.gz`, merged at 21:27Z the
  same day.
  - Later facts, from the same day. In a free-form answer at about 22:33Z, the maintainer wrote:
    "only me, why is the copyright jeff posluns i thought we were doing apache 2.0 or is that how you do it with apache?, anything from other projects keep their licenses, so the template takes the license from that project (ask posluns)".
    The record of that answer says that the project has no other contributors, that material copied from other
    projects keeps its own licence, and that the site template's licence comes from posluns, which was asked. On the
    copyright line, the maintainer was told that Apache-2.0 is a licence the copyright holder grants, so the holder
    is still named, as the licence's appendix template reads "Copyright [yyyy] [name of copyright owner]". At about
    22:46Z, the maintainer directed in the console:
    'inform all orchestrators that we're using "Jeff Posluns" for copyright 2026 on apache 2.0'.
    At about 22:47Z, the maintainer chose "Merge relicence overnight (Recommended)", whose description read:
    "Predicted and best for the project: the relicence PRs (plugin copies of LICENSE/NOTICE, then the relicence itself) merge overnight after two-family QA and gates, so the first public export starts under Apache-2.0; everything already published stays CC0."
    The overnight plan recorded with that answer begins "relicence PR A then B (Copyright 2026 Jeff Posluns; template
    keeps CC0 per posluns; personal git identity)".
  - Effect, in the same change as this entry, the first of the two pull requests. `scripts/build-plugin.sh` copies
    the root `LICENSE` and `NOTICE`, byte for byte, to `plugin/LICENSE` and `plugin/NOTICE`, so the plugin zip
    carries them. No licence wording changes here: the root files and their copies are still the current CC0-era
    `LICENSE` and `NOTICE`.
  - Not yet changed: the licence change itself lands in a later pull request, which replaces the root `LICENSE` and
    `NOTICE` with the Apache License 2.0 text and an Apache NOTICE. From that change onward, this ruling supersedes
    in part the ruling below on the vendored AIQT files' licence (#343): its choice to keep the guides under CC0.
    The skill zip does not yet carry `LICENSE` or `NOTICE`, only the `license:` line in the front matter of
    `plugin/skills/secureconfig/SKILL.md`. This pull request makes the plugin zip carry them, and the second pull
    request, which changes the licence, adds them to the skill zip.
  - Revert. The revert path is a later maintainer ruling that withdraws or replaces this one, then a pull request
    that follows it. That pull request keeps every existing entry in `CHANGELOG.md` and `DECISIONS.md`, adds its
    own `CHANGELOG.md` entry, and records the new ruling here.
- **Maintainer ruling of 2026-11-15 splitting the walk arm of the text-generation-webui `CMD_FLAGS.txt` block into statuses 2 and 3 (#1337).**
  The maintainer gave this ruling through AskUserQuestion, recorded as attended, answered at about 17:20Z that day,
  on the walk arm at `model-servers.md` line 317 on main that wave 2c of the exit-status sweep held back. It is the
  arm whose question the entry for #1330 below records as still open. The record of the ruling gives only the chosen
  option, not the other options offered, and no reasoning beyond the choice. The label and description are quoted
  exactly.
  The maintainer chose "Split: 2 and 3 (Recommended)", whose description read "Predicted and best for the project: the .git case stays a refusal with 2, the could-not-reach-/ case becomes a failed operation with 3, each with its own message, matching rule 6 and how the chat-uis count checks were split. Done in a small follow-up PR with a DECISIONS entry."
  - Effect, applied in the same change as this entry, pull request #1337. The arm after the walk above the private
    user-data directory, which exited 2 both when the walk found a `.git` entry and when it could not reach `/`, now
    refuses a `.git` entry with 2 and reports a walk that cannot reach `/` with 3, each with its own message. The
    block's exit-status note follows, the sentence "It refuses if any step fails." becomes one that gives status 3,
    and the sentence on directories the block leaves behind and the run record's list of later changes cover the
    split, as the `CHANGELOG.md` entry of #1337 says.
  - Revert. The revert path is a later maintainer ruling that withdraws or replaces this ruling, then a pull request
    that restores the single status 2 and the shared message at that arm, or changes them to match the new ruling,
    with the note and sentences that describe them, and regenerates the plugin copies, `site/llms-full.txt`, the
    manifest and the quality table. It keeps every existing entry in `CHANGELOG.md` and `DECISIONS.md`, adds its own
    `CHANGELOG.md` entry, and records the new ruling here.
- **Maintainer rulings of 2026-11-15, D1 to D7, on the `command -v` guards sweep (#1332).**
  The maintainer gave these seven rulings through AskUserQuestion, each recorded as attended, answered between about
  12:26Z and about 13:30Z that day. They settle how the sweep applies the maintainer's ruling of 2026-11-14 on
  missing `command -v` guards, which the next entry records. Pull requests #1328 and #1329 applied D1, D2 and D3
  without an entry here, and #1332 enters all seven rulings here. The record of each ruling gives only the chosen
  option, not the other options offered, and no reasoning beyond the choice. The labels and descriptions are quoted
  exactly.
  - D1, answered at about 12:26Z. The maintainer chose "Exempt tier B (Recommended)", whose description read "Predicted and best for the project: guard the 433 tier-A uses (curl, sudo, openssl, docker and similar) and list the POSIX baseline in the planned gate's reviewed baseline, so blocks stay readable and the sweep is about a quarter smaller; a missing grep or awk is not a realistic reader setup."
  - D2, answered at about 12:35Z. The maintainer chose "Block's own style (Recommended)", whose description read "Predicted and best for the project: each guard matches the block it sits in (stdout, the block's wording such as '; not starting'), as #1322 and #1323 already do, so every refusal in a block reads and routes the same way; the ruling's text is treated as the shape, not the exact string."
  - D3, answered at about 12:37Z. The maintainer chose "Guard each part (Recommended)", whose description read "Predicted and best for the project: a missing tool skips only the part that needs it and folds status 2 into the block's result, the way the existing ss parts do, so findings from the other parts still come through as rule 6 ranks them."
  - D4, answered at about 12:39Z. The maintainer chose "User PATH + note (Recommended)", whose description read "Predicted and best for the project: guard sudo and the wrapped tool with command -v in the reader's PATH (no password prompt), and add a one-line note where sudo's secure_path could still miss the tool; the residual case is disclosed, not hidden."
  - D5, answered at about 12:44Z. The maintainer chose "Keep and reword (Recommended)", whose description read "Predicted and best for the project: add the guard (missing tool now exits 2) and keep each arm for the remaining 126 case (present but not executable, still 3), rewording its message so it no longer implies a missing tool."
  - D6, answered at about 12:46Z. The maintainer chose "Guides only (Recommended)", whose description read "Predicted and best for the project: the gate checks the guides, where readers paste blocks into internet-facing systems; CONTRIBUTING.md and README.md stay out of scope, so no allowlist entry is needed for CONTRIBUTING.md:96."
  - D7, answered at about 13:30Z, on a re-ask. The maintainer chose "Yes, both (Recommended)", whose description read "Predicted and best for the project: the sweep covers all 52 qualifying setup blocks, as your ruling's words read, and python.md:130's block is wrapped in a subshell with a guarded refusal, so a failed cd no longer closes the reader's shell."
  - The orchestrator's slip in the D5 question. The question cited a line range of the sweep plan, against the
    orchestrator's convention of quoting single lines; the lines it quoted were exact.
  - Effect. The `CHANGELOG.md` entries of #1328 and #1329 say that each applied D1, D2 and D3 to the guides it
    changed, and #1332 applies D1, D2 and D3 to `cors.md`, `firebase-supabase.md`, `headers.md` and
    `headless-browser-services.md`, as its own entry says. None of those three entries says it applied D4, D5,
    D6 or D7, and this entry records all seven rulings. Later pull requests of the sweep are to apply D1 to D5 and
    D7 to the other guides, and D6 sets the scope of the planned gate.
  - Revert. The revert path is a later maintainer ruling that withdraws or replaces one or more of these rulings,
    then a pull request that changes the guards and notes placed under them to match the new ruling and regenerates
    what derives from them. It keeps every existing entry in `CHANGELOG.md` and `DECISIONS.md`, adds its own
    `CHANGELOG.md` entry, and records the new ruling here.
- **Maintainer ruling of 2026-11-14 on missing `command -v` guards: add them in phased pull requests (#1332).**
  The maintainer gave this ruling through AskUserQuestion in an attended session, answered at about 15:51Z that day.
  The record of the ruling gives only the chosen option, not the other options offered, and no reasoning beyond the
  choice. The label and description are quoted exactly, the description with the double quotes inside it as recorded.
  The maintainer chose "Add guards, phased (Recommended)", whose description read "Predicted and best for the project: add command -v TOOL >/dev/null || { echo "TOOL not found" >&2; exit 2; } before first use in every block that sets an exit status, in QA'd PRs of a few guides each, after the setup-arm wave; plus a gate that flags new blocks without guards."
  - Effect. The 2026-11-15 rulings D1 to D7 above settle how the sweep applies this ruling. The `CHANGELOG.md`
    entries of #1328 and #1329 say that each applied it, with D1, D2 and D3, to the guides it changed, and #1332
    applies it with the same three rulings to `cors.md`, `firebase-supabase.md`, `headers.md` and
    `headless-browser-services.md`. #1328 and #1329 applied it without an entry here, and #1332 enters it. The gate
    the description names is not part of #1332.
  - Revert. The revert path is a later maintainer ruling that withdraws or replaces this ruling, then a pull request
    that removes the guards placed under it, or changes them to match the new ruling, with the notes that describe
    them, and regenerates what derives from them. It keeps every existing entry in `CHANGELOG.md` and `DECISIONS.md`,
    adds its own `CHANGELOG.md` entry, and records the new ruling here.
- **Maintainer rulings of 2026-11-15 on the post-write mode checks and the `chat-uis.md` line-count checks in wave 2 of the exit-status sweep (#1330).**
  The maintainer gave these two rulings through AskUserQuestion in an attended session, answered at about 14:56Z and
  about 15:00Z that day, on arms the wave-2 plan left for a ruling. The record of the rulings gives only the chosen
  options, not the other options offered, and no reasoning beyond the choices. The labels and descriptions are quoted
  exactly:
  on the seven post-write mode-check arms, the maintainer chose "3, failed operation (Recommended)", whose description read "Predicted and best for the project: the block's own write did not leave a private file, a failure of an operation after the checks passed, which rule 6 gives 3; the delete/do-not-use/rotate messages stay."
  On the line-count checks at `chat-uis.md` lines 107, 110 and 113, the maintainer chose "Split them (Recommended)", whose description read "Predicted and best for the project: keep the grep status, so a wrong count is refused with 2 and a failed grep is reported as 3, each with its own message, as rule 6 separates refusals from failures."
  - Effect, applied in the same change as this entry, the third pull request of wave 2. Under the first ruling, the
    seven checks that a written file is mode `0600`, at `chat-uis.md` line 76, `image-gen-uis.md` line 74 and
    `model-servers.md` lines 49, 103, 179, 272 and 319, change from status 2 to 3 under CONTRIBUTING.md rule 6, by
    line at the base commit. Under the second, the line-count checks at `chat-uis.md` lines 107, 110 and 113 are
    split, so a wrong count is still refused with 2, with a message that no longer says "or could not check it", and
    a failed `grep` is reported with 3 and a message of its own. The other arms the same change moves from 2 to 3,
    the `command -v` guards it adds and the per-block notes are listed in its `CHANGELOG.md` entry.
  - Not changed: the question on the arm at `model-servers.md` line 302, which exits 2 both when the walk above the
    private user-data directory finds a `.git` entry and when it cannot reach `/`, is still open with the maintainer,
    so that arm and the sentence "It refuses if any step fails." are unchanged.
  - Revert. The revert path is a later maintainer ruling that withdraws or replaces these rulings, then a pull request
    that restores status 2 and the earlier messages at the ten arms listed above, or changes them to match the new
    ruling, and regenerates the plugin copies, `site/llms-full.txt`, the manifest and the quality table. Undoing
    the second ruling also removes the three arms that report a failed `grep` with 3 and restores the earlier
    line-count form, in which `c=$(grep …) || c=` discarded `grep`'s status before each count check.
    That pull request keeps every existing entry in `CHANGELOG.md` and
    `DECISIONS.md`, and adds its own `CHANGELOG.md` entry.
- **Maintainer ruling of 2026-11-14 splitting the credential scanner's status 2 into REFUSED and INCONCLUSIVE (#1321).**
  The maintainer gave this ruling through AskUserQuestion in an attended session, answered at about 16:10Z, on the
  exit statuses of `tools/scan_credential.sh`. The record holds only the chosen option, not the other options
  offered, and no reasoning was recorded beyond the choice. The maintainer chose the option labelled
  "Split 2 and 3 (Recommended)", quoted exactly. Its description, also quoted exactly, read:
  "Predicted and best for the project: refusals of unsafe or wrong use keep exit 2 (REFUSED), failures to complete the scan become exit 3 (INCONCLUSIVE); update help text, the guides that quote its statuses, its tests, and a CHANGELOG note since readers' scripts may test for 2."
  - Effect, applied in the same change as this entry. The scanner refuses unsafe or wrong use with status 2 and
    `REFUSED: unsafe or wrong use; no content searched`. The refused uses are being sourced, a wrong argument count,
    `BASH_ENV`, a command that does not resolve as expected, Bash older than 4.3, shell state it cannot set or
    clear, an unsafe, unreadable or empty output directory, running outside the repository root, and an empty key or
    one holding control bytes. It reports a scan that could not complete with status 3 and
    `INCONCLUSIVE: could not complete scan`: an interrupt, a Git diagnostic from a root check where Git exits 0 or
    1, a failed history enumeration, a failed key read, and a failed or diagnosed output or history search. Every
    refusal comes before any content search, and a failure still outranks a match already printed. The help text,
    `search-engines.md` (with its plugin copy and `site/llms-full.txt`) and `tools/test_scan_credential.py` follow,
    and the `CHANGELOG.md` entry warns that scripts testing for status 2 from the scanner must now also handle 3.
  - Classification of cases the ruling did not name, which is the drafter's reading under CONTRIBUTING.md rule 6
    and part of what the maintainer reviews. A failed `read` of the key is 3, and an empty or control-byte key
    after a successful read is 2, as rule 6 says of hidden-prompt reads. A shell-state failure while the scanner
    sets its options or clears `GIT_*` variables is 2, as rule 6 says of shell-state failures after the guards. A
    root check where Git prints a diagnostic and exits 0 or 1 is a failed check, 3, and any other failure of that
    check, such as Git exiting non-zero outside a repository, is read as the wrong directory and refused with 2.
  - Revert. The revert path is a later maintainer ruling that withdraws or replaces this ruling, then a pull request
    that restores status 2 and the single INCONCLUSIVE message for every refusal and failure, or changes them to
    match the new ruling, in the scanner, its help text, its tests and the guide text that quotes its statuses, and
    regenerates what derives from them. It keeps every existing entry in `CHANGELOG.md` and `DECISIONS.md`, adds its
    own `CHANGELOG.md` entry, which again warns readers whose scripts test the scanner's status, and records the new
    ruling here. If the revert pull request uses `git revert -m 1`, that puts back this pull request's
    `CHANGELOG.md` entry under the date it merged and does not set `VERSION`, `plugin/plugin.json` or `SKILL.md`
    back.
- **Maintainer ruling of 2026-11-14 that wave 2 of the exit-status sweep covers setup blocks, with a CHANGELOG bullet and a per-guide note as for wave 1 (#1322).**
  The maintainer gave this ruling through AskUserQuestion in an attended session, answered at about 15:50Z that day.
  The record of the ruling gives only the chosen option, not the other options offered, and no reasoning beyond the
  choice. The label and description are quoted exactly:
  the maintainer chose "Yes, sweep setup too (Recommended)", whose description read "Predicted and best for the project: one QA'd PR per few guides makes the ~44 setup arms follow rule 6 as well, so every script a reader copies uses one exit-code meaning; CHANGELOG plus per-guide note, as for wave 1."
  - Effect, applied in the same change as this entry, the first pull request of wave 2. Four setup arms change from
    status 2 to 3 under CONTRIBUTING.md rule 6, by line at the base commit: the failed hidden prompts at
    `litellm.md` line 64, `secrets.md` line 55 and `surrealdb.md` line 93, and the failed `pip install 'mlflow[auth]'`
    at `mlflow.md` line 59. The `surrealdb.md` and `mlflow.md` arms were a bare `|| exit 2` and now print a message.
    A `command -v pip` guard added before the `mlflow.md` arm refuses a missing `pip` with 2, as rule 6 requires of
    a missing required tool, where that arm would otherwise report it as 3.
    Each changed block gains the per-guide note in its section, paraphrasing rule 6's meanings and saying that the
    block otherwise ends with the status of its last command. Rule 6 is the standard; it is unchanged. The other
    setup arms the ruling covers change in later pull requests of the wave.
  - Not changed: the empty-password refusal at `surrealdb.md` line 95, which stays 2 because rule 6 refuses an empty
    value after a successful read with status 2, and the Verify blocks of the four guides.
  - Revert. The revert path is a later maintainer ruling that withdraws or narrows this one, then a pull request
    that reverts the listed `exit` numbers, the two added messages and the `pip` guard, removes the per-guide notes
    and regenerates the plugin copies, `site/llms-full.txt`, `tools/guide_quality.tsv` and each guide's body digest.
    That pull request keeps every existing entry in `CHANGELOG.md` and
    `DECISIONS.md`, and adds its own `CHANGELOG.md` entry.
- **Maintainer ruling of 2026-11-14 that the waiver ruling governs M1, so a reasoned waiver passes M1 everywhere (#1318).**
  The maintainer gave this ruling through AskUserQuestion in an attended session at about 18:44Z that day, to settle
  the conflict between the two rulings below. The question quoted lines 62 to 66 of `QUALITY.md` and disclosed the
  orchestrator's error that this entry records. No reasoning was recorded beyond the choice, and the notes recorded
  only the chosen option, not the other options offered. The label and description are quoted exactly, the
  description in two parts with nothing left out between them.
  The maintainer chose "Waiver ruling governs (Recommended)", whose description began "Best for the project: a reasoned waiver passes M1 everywhere."
  The description went on "One QA'd PR changes QUALITY.md:51-53, rewrites #1309's paragraph, and changes gen_guide_quality.py so only deferred-work entries and unreasoned waivers count against M1 (guide scores may rise), with DECISIONS recording this ruling and my error."
  - Effect, applied in the same change as this entry. The M1 requirement in `QUALITY.md` now says the guide has no
    deferred-work entry in any baseline or allow file and every waiver for the guide carries a reason, and that a
    reasoned waiver passes M1. The paragraph #1309 wrote after the M1 levels now says that only deferred-work entries
    and waivers without a reason count against M1. `tools/gen_guide_quality.py` counts every entry in the
    Verify-marking, claim-length and version-basis Sources baselines, and counts an entry in
    `tools/bracket_ranges_allow.txt` or `tools/exposure_index_allowlist.txt` only when its reason is empty.
    `tools/test_guide_quality.py` gains cases for both, and two existing allowlist cases now use lines with no reason.
    `tools/guide_quality.tsv`, `tools/guide_quality_ledger.tsv` and the Quality page are regenerated in this change,
    so a guide whose only entries are reasoned waivers now scores P on M1. The GATE class definition in `QUALITY.md`
    now says the same: the cell is PASS when the suite is green and the guide has no deferred-work entry and every
    waiver it has carries a reason.
  - The orchestrator's error. The question that led to the ruling of about 16:15Z below said that the waiver ruling
    "is consistent with" #1309's text. That was false: #1309's paragraph said that every entry in the five baseline
    and allow files counts against M1, a reasoned waiver included, while the waiver ruling passes a reasoned waiver.
    This ruling supersedes the 16:15Z acceptance of #1309's text on this point.
  - The orchestrator's calls, not the maintainer's: which files hold deferred work and which hold waivers, read from
    each file's header and fields. The three baselines have no reason field, so an entry kept in the Verify-marking
    baseline by design, such as one that carries the evidence for a DEMONSTRATED claim, still counts as deferred work.
    The maintainer confirmed that call through AskUserQuestion on 2026-11-14 in an attended session at about 21:59Z,
    choosing "Count them for now (Recommended)", whose description read "Predicted: merge #1318 as is (every
    Verify-marking baseline entry counts against M1); a TODO row adds an optional reason field to that baseline
    later, after which reasoned by-design entries would pass." The label and description are quoted exactly. An
    allowlist guide and port pair counts when any of its lines has no reason. The script still does not read the
    `guard-conventions: allow` lines in the guides. A later pull request can change each of these.
  - Revert. The revert path is a later maintainer ruling that withdraws or replaces this ruling, then a pull request
    that restores the earlier M1 text in `QUALITY.md`, the earlier count in `tools/gen_guide_quality.py` and the
    earlier cases in `tools/test_guide_quality.py`, or changes them to match the new ruling, and regenerates what
    derives from them. It keeps every existing entry in `CHANGELOG.md` and `DECISIONS.md`, adds its own
    `CHANGELOG.md` entry, and records the new ruling here. If the revert pull request uses `git revert -m 1`, that
    puts back this pull request's `CHANGELOG.md` entry under the date it merged and does not set `VERSION`,
    `plugin/plugin.json` or `SKILL.md` back.
- **Maintainer ruling of 2026-11-14 accepting the reading of the 2026-11-13 M1 ruling that #1309 applied, superseded on M1 by the ruling above (#1318).**
  The maintainer gave this ruling through AskUserQuestion in an attended session at about 16:15Z that day. No
  reasoning was recorded beyond the choice, and the notes recorded only the chosen option, not the other options
  offered. The label and description are quoted exactly:
  the maintainer chose "Accept the reading (Recommended)", whose description read "Predicted and best for the project: #1309's text stands; the next QUALITY.md PR (today's waiver ruling) adds a line to DECISIONS recording that you accepted this reading."
  - Effect, applied in the same change as this entry. This entry is the line the description names: the maintainer
    accepted the reading that the "Maintainer rulings of 2026-11-13 on the REASONED wording in the mixed-guide
    header, the homepage sentence and the M1 text in `QUALITY.md` (#1309)" entry below records for its third ruling.
    The question that led to this ruling said, falsely, that the waiver ruling below "is consistent with" #1309's
    text, as the entry above records. The ruling above, of about 18:44Z, supersedes this acceptance on M1, so the
    same change rewrites #1309's paragraph in `QUALITY.md` and changes `tools/gen_guide_quality.py`.
  - Revert. The revert path is a later maintainer ruling that withdraws or replaces this ruling and the ruling above,
    then a pull request that restores #1309's paragraph in `QUALITY.md` and the earlier count in
    `tools/gen_guide_quality.py`, or changes them to match the new ruling. It keeps every existing entry in
    `CHANGELOG.md` and `DECISIONS.md`, adds its own `CHANGELOG.md` entry, and records the new ruling here. If the
    revert pull request uses `git revert -m 1`, that puts back this pull request's `CHANGELOG.md` entry under the
    date it merged and does not set `VERSION`, `plugin/plugin.json` or `SKILL.md` back.
- **Maintainer ruling of 2026-11-14 on whether a reasoned waiver passes M1 in `QUALITY.md` (#1318).**
  The maintainer gave this ruling through AskUserQuestion in an attended session at about 16:07Z that day. No
  reasoning was recorded beyond the choice, and the notes recorded only the chosen option, not the other options
  offered. The label and description are quoted exactly:
  the maintainer chose "Reasoned waiver passes (Recommended)", whose description read "Predicted and best for the project: change line 51-52 to no deferred-work entry in any baseline or allow file, and every waiver reasoned, matching the PASS line and how the allowlist is actually used (reviewed exceptions are legitimate); one small QA'd PR."
  - Effect, applied in the same change as this entry. The M1 requirement in `QUALITY.md` now says the guide has no
    deferred-work entry in any baseline or allow file and every waiver for the guide carries a reason. It said the
    guide has no entry in any baseline or allow file. A new sentence after the requirement reads "A reasoned waiver
    passes M1." The text the ruling calls line 51-52 is on lines 52 and 53, after the M1 heading on line 51. The M1
    heading, the PASS, PARTIAL and GAP lines and the `guard-conventions: allow` clause are unchanged. The ruling of
    about 16:15Z above left #1309's paragraph in conflict with this ruling, and the ruling of about 18:44Z above
    settles the conflict in this ruling's favour.
  - Revert. The revert path is a later maintainer ruling that withdraws or replaces this ruling, then a pull request
    that restores the earlier M1 requirement in `QUALITY.md`, or changes it to match the new ruling. A change to
    how `tools/gen_guide_quality.py` counts follows the revert path of the 18:44Z entry above. That pull request
    keeps every existing entry in `CHANGELOG.md` and `DECISIONS.md`, adds its own `CHANGELOG.md` entry, and records
    the new ruling here. If the revert pull request uses `git revert -m 1`, that puts back this pull request's
    `CHANGELOG.md` entry under the date it merged and does not set `VERSION`, `plugin/plugin.json` or `SKILL.md` back.
- **Maintainer ruling of 2026-11-14 ratifying the unattended proxy decision on pinning `ssr_mode=False` in the `gradio.md` TLS example (#1313).**
  The maintainer gave this ruling through AskUserQuestion in an attended session, answered at about 15:46Z. The
  maintainer chose the option labelled "Ratify it (Recommended)", whose description read "Predicted and best for the
  project: keep option 2 as voted, merge #1313 after QA SHIP and green CI; its DECISIONS entry is re-marked as your
  ruling in that PR or the next." The label and description are quoted exactly. The question disclosed that the vote
  request had overstated its premise and that the voters had been sent a correction. No reasoning was recorded beyond
  the choice. This entry takes the place of the proxy-decision entry that earlier rounds of this pull request drafted
  under "Proxy decisions awaiting maintainer review", and the vote history below is background to the ruling.
  - Background: the unattended vote. It was decided at 2026-11-14T11:08:40Z, when the second vote arrived, under the
    unattended decision rule of 2026-10-31, which the first 2026-11-11 entry in the proxy section states. The question
    went to the D-1096 vote at 11:08:16Z, after the source check that the maintainer's 2026-11-13 ruling called for
    (the request to lab_infra is 20261114T110816Z.from-secureconfig.e7af69e459e4.msg, with the guardrails and grc
    copies at 11:08:24Z and 11:08:28Z). The options, paraphrased rather than quoted: option 1, marked as the predicted
    option, pins `ssr_mode=False` in the TLS example with a one-line comment citing the source lines. Option 2, marked
    as best for the project and recommended, is that pin plus a sourced sentence that replaces the guide's "has not
    checked the behaviour with SSR on" disclaimer, and the request words that sentence as "stating that with SSR on
    the public port is a plain-HTTP Node proxy".
  - The votes, as recorded in the orchestrator's records. The lab_infra vote was for option 2 at 11:08:34Z, with
    reasoning that, in paraphrase, a stated unknown should be replaced by a sourced fact, and set no condition
    (20261114T110834Z.from-lab_infra.6c7e07ed41df.msg). The guardrails vote was for option 2 at 11:08:40Z, with
    reasoning that, in paraphrase, the maintainer takes the more complete, better-documented fix when the gap is
    minutes, and a sourced statement beats an unverified one (20261114T110840Z.from-guardrails.4380abc73abf.msg). Its
    condition is that the pull request's QA confirms blocks.py lines 3036-3037 and 3326-3328 and proxy_index.js line 56
    at gradio@6.31.0 before merge. Since lab_infra and guardrails agreed, grc's vote was not needed under the
    unattended decision rule of 2026-10-31. grc's vote is recorded, for option 2 at 11:08:55Z
    (20261114T110855Z.from-grc.2d294771b7c5.msg), with reasoning that, in paraphrase, a sourced statement of the actual
    behaviour is more accurate and tells the reader why the pin matters. Its condition is that QA re-reads the cited
    gradio@6.31.0 lines at that commit before it lands. The outcome was option 2.
  - Effect, applied in the same change as this entry: the `gradio.md` TLS example adds `ssr_mode=False,` with a
    one-line comment that cites blocks.py lines 3326-3328 and proxy_index.js line 56, and the disclaimer sentence
    becomes a sourced statement. Outside dev mode, with SSR on and Node available, Gradio 6.31.0 can move Python, still
    with TLS, to an internal port and try to start a Node proxy on the user-facing port that reaches Python over plain
    `http://` (blocks.py lines 3326-3328 and 3500-3506; `proxy_index.js` lines 1, 22 and 56). Node is kept only if its
    startup check passes (`HEAD /` below 500 within 30 seconds, `node_server.py` lines 183 and 265-281), and what the
    SvelteKit handler answers is not established. If Node is not kept, Gradio tries to move Python, with TLS, onto the
    user-facing port (blocks.py lines 3518-3529); if that port is not free or is lost in a race, Python stays only on
    the internal port and Gradio warns (blocks.py lines 3537-3544, 3875-3877 and 3890-3897). SSR turns on with
    `ssr_mode=True` or `GRADIO_SSR_MODE=true`, and an explicit `ssr_mode=False` overrides the variable (blocks.py lines
    3035-3039). The Sources section gains the Node proxy and node_server sources at the 6.31.0 tag, and the `tls` claim
    states the pin and its reason. The findings are in the orchestrator's private plan and were read from source only;
    no run was made.
  - The premise and the correction. The vote request stated the premise as certain ("With SSR on, a Node proxy serves
    the user-facing port over plain HTTP"). All three voters relied on that summary. lab_infra did not re-read the
    source, guardrails said the vote rests on the stated premise, and grc said it had not verified the lines itself.
    secureconfig's own source findings, written before the vote, already recorded that Node is kept only if its startup
    check passes and that the fallback can leave Python only on the internal port. The request mentioned a "Node fails"
    fallback but left those conditions out and stated the premise as certain. The correction notices of 15:02Z
    (below) framed the conditionality as a QA finding, and it was not new information: QA flagged the definite
    wording.
  - The shipped text narrows option 2's phrase "the public port is a plain-HTTP Node proxy" to the case where Node
    starts and passes its check, and adds the fallback outcomes (Python moved onto the user-facing port with TLS, or
    left only on the internal port), which secureconfig's findings recorded before the vote. The pin is still
    justified, because SSR can put plain HTTP on the public port. QA re-read the cited lines at the 6.31.0 tag,
    meeting the guardrails and grc conditions as written. secureconfig sent the voters a correction notice on
    2026-11-14, to lab_infra at 15:02:09Z, guardrails at 15:02:12Z and grc at 15:02:16Z, and option 2 stood unless a
    voter revised it; none did.
  - Revert. The revert path is a later maintainer ruling that withdraws or replaces this ruling, then a pull request
    that restores the earlier example, disclaimer sentence, `tls` claim and Sources items, or changes them to match the
    new ruling, and regenerates what derives from them. It keeps every existing entry in `CHANGELOG.md` and
    `DECISIONS.md`, adds its own `CHANGELOG.md` entry, and records the new ruling here. If the revert pull request uses
    `git revert -m 1`, that puts back this pull request's `CHANGELOG.md` entry under the date it merged and does not
    set `VERSION`, `plugin/plugin.json` or `SKILL.md` back.
- **Maintainer rulings of 2026-11-13 on the exit-status rule and on how the exit-status sweep is announced, which wave 1 of the sweep, #1310, followed (#1373).**
  The maintainer gave both rulings through AskUserQuestion, each in an attended session, answered at about 19:24Z and
  at about 23:08Z. The record of each ruling gives only the chosen option, not the other options offered, and no
  reasoning beyond the choice. The labels and descriptions are quoted exactly.
  At about 19:24Z, on the exit-status rule, the maintainer chose "Follow rule 6, sweep guides (Recommended)", whose description read "Local-environment failures exit 3, a missing required tool exits 2; one QA'd PR sweeps every guide's pre-probe arms to match. Predicted choice: the rule exists, the guides drifted."
  At about 23:08Z, on how the exit-status sweep is announced, the maintainer chose "CHANGELOG + per-guide note (Best)", whose description read "The CHANGELOG bullet plus one short line in each changed Verify section stating the status meanings (0 fixed, 1 exposed, 2 refused, 3 could not check), so a reader of the guide sees the contract where they use it."
  The record of the 23:08Z ruling then says "Not the predicted option."
  - The record of the 19:24Z ruling says that the ruling was to be recorded in `DECISIONS.md` in the sweep's own
    pull request. No entry here recorded either ruling before this one, which closes TODO row 3.70.
  - Effect. Wave 1 of the sweep was #1310. Its `CHANGELOG.md` bullet records that, under these rulings and
    CONTRIBUTING.md rule 6, it changed 12 Verify arms in 5 guides: 11 arms in `nats.md`,
    `headless-cms-instant-api.md`, `realtime-webhooks.md` and `search-engines.md` from status 2 to 3, and the arm
    for a declined ACL confirmation in `kafka.md` from 3 to 2. Each changed Verify section gained one line
    paraphrasing rule 6's meanings, and `kubernetes.md` and the setup blocks were unchanged. The first pull request
    of wave 2 was #1322, merged as fd4a2a8e, under the ruling of 2026-11-14 above that wave 2 covers setup blocks,
    with a CHANGELOG bullet and a per-guide note as for wave 1.
  - Revert. The revert path is a later maintainer ruling that withdraws or replaces these rulings, then a pull
    request that reverts what #1310's `CHANGELOG.md` bullet records, or changes it to match the new ruling. That is
    the exit numbers of the 12 Verify arms and the per-guide notes, the extra sentences in `nats.md`,
    `realtime-webhooks.md` and `search-engines.md`, the new `search-engines.md` failure message, the record changes
    in `kafka.md`, `nats.md` and `search-engines.md`, and the 4 digest re-binds in `tools/bracket_ranges_allow.txt`.
    It regenerates the plugin copies, `site/llms-full.txt`, `tools/guide_quality.tsv` and each guide's body digest.
    That pull request keeps every existing entry in `CHANGELOG.md` and `DECISIONS.md`, adds its own `CHANGELOG.md`
    entry, and records the new ruling here.
- **Maintainer ruling of 2026-11-13 on the gate suite's speed: a parallel runner, planned as its own pull request (#1312).**
  The maintainer gave this ruling through AskUserQuestion in an attended session at about 19:25Z, on the topic
  "suite speed"; the question's own wording was not recorded. No reasoning was recorded beyond the choice, and the
  notes recorded only the chosen option, not the other options offered.
  The label and description are quoted exactly:
  the maintainer chose "Plan it as its own PR (Recommended)", whose description read "A worker maps section dependencies (the # depends: lines) and proposes a parallel runner that keeps output order and exit status identical; full QA before merge. Predicted choice."
  - Effect, applied in the same change as this entry. `tools/run_all_checks.sh` gains an opt-in parallel mode,
    `SECURECONFIG_SUITE_JOBS=N` with N a whole number from 1 to 64. It is off by default: unset or `1` is the serial
    run, and CI sets nothing, so the `gates` check stays serial. At N above 1 each section runs in its own bash
    process and process group, and the output is buffered and printed in the file's order. A new `# exclusive:` line
    runs `llms-full` and `plugin`, which rewrite the working tree in place, first and alone, and
    `generated-committed` runs after them, per its `# depends:` line. `tools/test_parallel_suite.py`, run by the
    `gate-runners` section, tests the mode on stand-in sections against the serial run of the same text.
    The 2026-12-12 rulings above (PR 29) supersede this on CI: CI sets the variable from the runner's `nproc`.
  - Where it departs from the ruling's words. The serial run is not untouched: the overflow section's stop now
    repeats its TERM for up to 5 seconds and then sends KILL to a process still running, which fixes a 60-second
    wait seen under load in `tools/test_gate_runners.py` and a hang inferred, not observed, for its stand-in server,
    and the `gate-runners` section also runs the new test. Output order and lines are identical apart from 3 fields
    that differ between any 2 runs: the credential scanner's elapsed time and sampling counts, and unittest's
    elapsed times. On 2 failing paths the lines differ as well. Under `--sections`, a section killed by a signal
    other than INT or PIPE (PIPE as bash 5.3.9 behaved in this pull request's review) makes the serial run print
    bash's job notice for its child shell, which the parallel run does not print. And a diagnostic that bash itself
    prints from inside a section, such as an unbound variable or a command not found, names another file or line,
    because each section runs from its own temporary script. The exit status is the same in every case tested, a
    fatal shell error in a section included: an unbound variable gives 1 in a whole run and 127 under `--sections`,
    and a syntax error gives 2 in both modes and both run shapes.
  - The orchestrator's calls, not the maintainer's: the default is off, CI is unchanged, and the `version-basis`
    section is not split, so a later pull request can change each of them. Also the orchestrator's call: a revert
    pull request keeps the overflow section's repeated TERM unless a later ruling says otherwise, because without it
    the case in `tools/test_gate_runners.py` waits 60 seconds again.
  - Revert. Unsetting `SECURECONFIG_SUITE_JOBS`, or setting it to `1`, runs the serial suite with no revert. The
    revert path for the code is a later maintainer ruling that withdraws or replaces this ruling, then a pull
    request that removes the parallel mode, its test and its documentation, or changes them to match the new ruling.
    It keeps every existing entry in `CHANGELOG.md` and `DECISIONS.md`, adds its own `CHANGELOG.md` entry, and
    records the new ruling here. If the revert pull request uses `git revert -m 1`, that puts back this pull
    request's `CHANGELOG.md` entry under the date it merged and does not set `VERSION`, `plugin/plugin.json` or
    `SKILL.md` back.
- **Maintainer rulings of 2026-11-13 on the REASONED wording in the mixed-guide header, the homepage sentence and the M1 text in `QUALITY.md` (#1309).**
  The maintainer gave these three rulings through AskUserQuestion in an attended session, all at about 19:26Z to
  19:27Z, as answers to the #1299 QA findings F3 and F5 and the #1296 QA finding 5. No reasoning was recorded beyond
  the choices, and the notes recorded only the chosen options, not the other options offered. The first chose the
  option labelled "Split into two clauses", whose description read "e.g. '1 demonstrated by a check that ran; 52
  reasoned from cited sources and any earlier-form run (not a live demonstration of the shipped form)'. Regenerate
  all 54 files in one QA'd PR. Predicted choice." The second chose "Align with ruled wording", whose description read
  "e.g. 'The checklist's steps are reasoned from cited vendor sources, with no deployment run recorded'; one small
  QA'd PR with the site rebuild. Predicted choice." The third chose "Fix the text to match the code", whose
  description read "QUALITY.md says all allowlist entries count against M1 until each is sorted into deferred work
  or a reasoned waiver; small QA'd PR. Predicted choice: the statement is false today, and the sort is unfinished."
  The labels and descriptions are quoted exactly except that each label's closing "(Recommended)" is omitted.
  - Effect, applied in the same change as this entry. `tools/version_basis.py` `header()` joins the two counts of a
    guide that records both statuses with a semicolon and puts "(not a live demonstration of the shipped form)" after
    the reasoned count only; a guide that records one status keeps its header byte for byte. 27 guides and their 27
    plugin copies change, and so do `site/llms-full.txt` and the plugin manifest, 56 files where the ruling says 54,
    the 54 being the guides and their copies, and the two bundles built from them making 56. The homepage
    sentence in `site-src/content.json` says "reasoned from cited vendor sources", and `site/index.html` and its
    sitemap date follow. `QUALITY.md` says every entry in the five baseline and allow files counts against M1 on
    every run, whether or not it has been sorted.
  - The orchestrator's reading, not the maintainer's: the three rulings widen nothing beyond the wording the
    maintainer ruled on 2026-11-12 (#1299). The second ruling leaves the clause "with no deployment run recorded" as
    the ruling's example has it. The third ruling's description says "until each is sorted", which was the
    orchestrator's summary and does not match the code: the code keeps no record of sorting and counts every entry
    on every run, sorted or not. `QUALITY.md` states what the code does, as the label "Fix the text to match the code"
    directs, so a sorted reasoned waiver still counts against M1.
  - Revert. The revert path is a later maintainer ruling that withdraws or replaces these rulings, then a pull
    request that restores or changes the texts. That pull request restores the earlier `header()` text and
    regenerates the 27 guides, their plugin copies, `site/llms-full.txt` and the manifest, restores the homepage
    sentence, its `source` note and `site/index.html`, and restores the `QUALITY.md` text, or changes them to match
    the new ruling. It keeps every existing entry in `CHANGELOG.md` and `DECISIONS.md`, adds its own `CHANGELOG.md`
    entry, and records the new ruling here. If the revert pull request uses `git revert -m 1`, that puts back this
    pull request's `CHANGELOG.md` entry under the date it merged and does not set `VERSION`, `plugin/plugin.json` or
    `SKILL.md` back.
- **Maintainer rulings of 2026-11-13 on broader "including but not limited to" wording for what the guides cover in the plugin and llms.txt descriptions (#1304).**
  In an attended session at about 19:50Z the maintainer asked for broader "including but not limited to" wording and then chose,
  in an AskUserQuestion, the option labelled "Use this version", whose description read "One QA'd PR applies these texts to
  SKILL.md, plugin.json, always-on.md, and the same phrase in README and llms.txt; CONTRIBUTING/QUALITY scope rules unchanged."
  The label is quoted exactly except that its closing "(Recommended)" is omitted from the quote. This pull request applies the
  texts to `plugin/skills/secureconfig/SKILL.md`, `plugin/plugin.json`, `plugin/always-on.md` and `site/llms.txt`. The approved option named README and llms.txt, but README.md is unchanged in this pull request: its intro has no
  matching list, and its only matching text, line 279, is a scope statement. The maintainer then ruled on README.md and the SKILL.md text: in an attended
  session at about 23:05Z on 2026-11-13 the maintainer chose, in an AskUserQuestion, the option labelled "Keep both, disclose", whose
  description read "README line 279 unchanged; SKILL.md exactly as you approved; CHANGELOG, DECISIONS and PR body say plainly that README
  was left and which names the list dropped." The label is quoted exactly except that its closing "(Predicted)" is omitted from the quote.
  README.md and the approved SKILL.md text therefore stay unchanged, and this entry, the CHANGELOG and the PR body disclose both.
  The SKILL.md trigger list no longer names Apache, HAProxy, Traefik, MySQL, MongoDB, RabbitMQ, Streamlit, Firebase, a vector
  database, an agent builder, an image UI or a dashboard. The scope rules in CONTRIBUTING.md and QUALITY.md are unchanged as the ruling states, and so are CLAUDE.md and AGENTS.md,
  which the ruling did not name. The revert path is a later maintainer ruling that withdraws or replaces these rulings, then a pull
  request that restores or changes the four texts to match. That pull request keeps every existing `CHANGELOG.md` and
  `DECISIONS.md` entry, this one included, adds its own `CHANGELOG.md` entry, and the new ruling is recorded here. If it reverts
  this one's merge commit with `git revert -m 1`, it puts back this pull request's `CHANGELOG.md` entry, which the revert removes,
  under the date it merged, and it does not set `VERSION`, `plugin/plugin.json` or `SKILL.md` back to an older value.
- **Maintainer ruling of 2026-11-13 on keeping the card-builder fonts under `.baseline/card-fonts/` (#1303).**
  The question was about template ruling D-103, which allows a site that uses only icons to delete
  `.baseline/card-fonts/`. In an attended session at about 18:51Z the maintainer chose, in an AskUserQuestion, the
  option labelled "Keep them for now", whose description read "The adoption PR stays a pure 1.13.0 copy; deleting
  the fonts can be a separate small PR later if wanted. Predicted choice." The label and description are quoted
  exactly except that the label's closing "(Recommended)" is omitted. This pull request applies the ruling: the four
  card-font files stay copied and pinned. The revert path is a later maintainer ruling to delete them, then a pull
  request. That pull request removes the four files and their entries in `.baseline/pin.toml` and
  `scripts/copy-baseline.py`, and their cases in `tools/test_baseline_pin.py`. It also changes every other mention
  of them, such as those in `NOTICE` (not its template text), `CLAUDE.md`, `AGENTS.md`, `README.md`,
  `CONTRIBUTING.md` and `site-src/content.json`, with the generated files rebuilt. It edits no other pinned template
  file and no existing entry in `CHANGELOG.md` or `DECISIONS.md`; it adds its own `CHANGELOG.md` entry, and the
  deletion ruling is recorded here.
- **Maintainer ruling of 2026-11-13 on the `ssl_verify=False` line in `gradio.md` (#1302), withdrawing the 2026-11-12 choice "Drop it, explain when".**
  In an attended session at about 12:18Z the maintainer chose, in an AskUserQuestion, the option labelled "Keep flag,
  fix the text", whose description read "Block keeps ssl_verify=False; its comment and sentence state the source fact
  (needed unless the cert covers localhost; it only governs that startup request). Withdraw the earlier ruling."
  The label and description are quoted exactly except that the label's closing "(Recommended)" is dropped. The ruling
  withdraws the choice of 2026-11-12, "Drop it, explain when" (the label's closing "(Recommended)" is omitted from the quote).
  That choice rested on a wrong premise: the pinned Gradio
  6.31.0 source shows a default first `launch()` without SSR (blocks.py lines 3035-3039, 3085 and 3407-3415) requesting a URL under
  `https://localhost:PORT/` with `verify=ssl_verify` when `server_name="0.0.0.0"` (blocks.py lines 3431-3432 and 3559-3563;
  http_server.py lines 113 and 186-187). The guide has not checked SSR on. This pull
  request applies the ruling: the example keeps `ssl_verify=False`, and its comment, the sentence after it and the
  `tls` claim state that fact. The revert path is a later maintainer ruling that picks another option, such as an
  example whose certificate lists `localhost` with the line dropped, after which the three texts change to match.
- **Maintainer rulings of 2026-11-12 on the plugin updater's source, the `SKILL.md` updater limit and the Gradio
  `ssl_verify` line (#1300).** The maintainer gave these three rulings through AskUserQuestion in an attended session
  at about 23:06Z that day. No reasoning was recorded beyond the choices. The first chose the option labelled "Pin to
  release tags (Recommended)", whose description read "The updater reads from the latest published release tag
  (immutable releases are on), so it only installs what passed the release checks." The second chose "Add the limit
  (Recommended)", whose description read "SKILL.md:23 says the agent runs update-guides.sh only when the user asks for
  an update." The third chose "Drop it, explain when (Recommended)", whose description read "Remove ssl_verify=False
  from the block and add one sourced sentence: set it only for a self-signed certificate (Gradio's launch docs)."
  - The updater. The first ruling supersedes the "for now" note that the 2026-11-01 release ruling below records
    about `update-guides.sh` reading `main`. The script asks the GitHub API for `releases/latest`, accepts only a tag
    of the form `vN.N.N`, and downloads `VERSION`, the manifest and the guides from `raw.githubusercontent.com` at
    `refs/tags/<tag>`. It refuses a `VERSION` that differs from its tag, keeps every earlier refusal, and does not
    install a release older than the installed version. The choice of the API over the `releases/latest` redirect,
    and of reporting an older release as nothing to do, is the orchestrator's design, not the maintainer's.
  - The limit. `SKILL.md` now says the agent runs `scripts/update-guides.sh` only when the user asks for an update,
    as it permits `scripts/check-updates.py --check-online` when the user permits network egress.
  - The Gradio line is recorded but NOT applied. The third choice, "Drop it, explain when", was withdrawn by the
    maintainer on 2026-11-13 in favour of keeping the flag with corrected text. #1302 carries that ruling's own
    Rulings entry and the `gradio.md` correction, with its exact scope. `gradio.md` is unchanged by #1300, and
    #1300 makes no claim about Gradio's behaviour.
  - The revert path is a later maintainer ruling. The updater reverts by pointing `update-guides.sh` back at `main`,
    which also needs `tools/test_update_guides.py` to change with it.
- **Dated note of 2026-11-12 on the PocketBase forge links that #1251 moved to the `rev=refs/tags/` form (#1298).**
  This is a dated note, not a new ruling. In an attended session at about 20:06Z that day the maintainer chose,
  in an AskUserQuestion, the option labelled "Note the #1251 link form", whose description read "Add a dated
  DECISIONS note that PocketBase links moved to rev=refs/tags/." (the quotation omits the description's closing
  word "Recommended."). No reasoning was recorded beyond that choice. The
  "Maintainer ruling of 2026-11-05 on `pocketbase.md` TODO 1.414 (#1234)" below names the citation form
  `files/<path>?rev=v0.41.1`. #1251 moved the forge source links to `files/<path>?rev=refs/tags/v0.41.1`, because
  the forge's API refuses the bare `rev=v0.41.1` with HTTP 400, as `CHANGELOG.md` records. The links still name the
  v0.41.1 tag. The orchestrator's inference, not the maintainer's, is that the terms of the 2026-11-05 ruling
  therefore hold. A tag can move where a commit cannot, and pinning the links to commits instead would need a later
  ruling. The revert path is a later maintainer ruling, after which the links move to a form that ruling names, since
  the bare `rev=v0.41.1` form is the one the forge refuses.
- **Maintainer ruling of 2026-11-12 on Red Hat's product life-cycle API as a canonical documentation page (#1298).**
  The maintainer gave this ruling through AskUserQuestion in an attended session at about 20:06Z that day. No
  reasoning was recorded beyond that choice. It answers a question that an earlier QA of #1206 left open. The
  maintainer chose the option labelled "Red Hat API as canonical", whose description read "Record in DECISIONS.md
  that the Red Hat life-cycle API counts as a canonical documentation page under rule 4." (the quotation omits the
  description's closing word "Recommended."). The API is `https://access.redhat.com/product-life-cycles/api/v1/products?name=Red%20Hat%20Enterprise%20Linux`, which
  `self-signed.md` cites: its Sources item names it as the API response and not as the rendered errata page, and its
  version-basis metadata names the same URL as "Red Hat product life-cycle API response (RHEL)". The orchestrator's
  reading, not the maintainer's, is that the ruling covers the API response and not the rendered errata page, that no
  guide changes, and that a later citation of the same API in that form needs no further ruling. The revert path is
  a later maintainer ruling that withdraws it, after which the `self-signed.md` citations of the API need another
  canonical page or an explicit rule 4 exception.
- **Maintainer ruling of 2026-11-12 on the day-end rule for releases (#1294).** The maintainer gave this ruling in an
  attended session at about 20:24Z that day, where the maintainer chose the option labelled "Change the day-end rule"
  in an AskUserQuestion, so that a release can be cut on the same UTC day as its target merge. No reasoning was
  recorded beyond that choice. It amends the 2026-11-01 rulings on tagged releases below
  in one respect only, and the rest of them stands.
  - Effect, applied in the same change as this entry. `tools/check_release.py` no longer refuses a target whose UTC
    date has not ended. A target covers the merges on its own UTC date only up to and including the target commit,
    and the release body and notes say so. With `--previous`, the next release treats the previous target's date as
    partly covered: each pull request merged after the previous target on that date is accepted into the range, must
    still be referenced under that date's `CHANGELOG.md` heading, and brings that date's section into the notes.
    CONTRIBUTING.md "Releasing" step 2 and step 9, a comment in `tools/run_all_checks.sh` and `tools/test_release.py`
    record it.
  - The guarantee kept by other means, in two halves. First, a release never misstates which changes it covers: the
    body lists the pull requests in the range and says where the target's date stops. Second, no merged change
    escapes every release's notes: a merge after the target on that date is caught by the next release. That
    release refuses any pull request in its range whose entry is missing or filed under another date, or whose
    merge commit's UTC date is not within `previous_date <= date <= target_date`, both ends inclusive.
  - Refusals that stay. The target must still be the last first-parent merge of its UTC date on `main` when the
    release is checked, and a release's target date must still be after the previous release's, so at most one
    release targets a given UTC date. Every other check is unchanged.
  - Revert. To revert, revert #1294's merge commit with `git revert -m 1 9cf8d474` and resolve its conflicts:
    keep the current `VERSION`, `plugin/plugin.json` and `SKILL.md` versions; in `CONTRIBUTING.md` keep step 10
    as it is and take the reverted steps 2 and 9; in `DECISIONS.md` keep every entry, this one included, and
    add a ruling that records the withdrawal. The revert also removes #1294's `CHANGELOG.md` entry under
    2026-11-12, which must be put back, because the CHANGELOG records every merged pull request. Because
    v1.0.1295 targeted a merge on its own date, the release after it needs check 6's inclusive lower bound
    (`previous_date <= date`) and the previous-date notes section, so a revert before that release must keep
    or re-add them, with their tests. It must also keep or re-add the previous-date half of the CHANGELOG
    preamble clause and of CONTRIBUTING.md step 9, and check 1's docstring must then drop "so every CHANGELOG
    date section falls wholly in one release". A revert after that release must not bring that clause back
    either, because it is false for 2026-11-13, a date section split across releases: v1.0.1295 covers it up
    to the merge of #1295 and v1.0.1317 covers the rest, and 2026-11-18 is split the same way at the target
    of v1.0.1351. Run `tools/test_release.py` and the whole gate suite after the revert.
- **Maintainer ruling of 2026-11-12 on the REASONED definition (#1290).** The maintainer gave it through
  AskUserQuestion in an attended session at about 14:09Z. No reasoning was recorded beyond the terms below. It
  confirms the 2026-11-11 REASONED proxy decision that "Proxy decisions awaiting maintainer review" below records.
  That decision took option 2 and is now a maintainer ruling; that entry cites this ruling, and this entry records
  the outcome. The definition that `tools/version_basis.py` renders reads "REASONED records source reasoning, and any
  earlier-form run it rests on, not a live demonstration of the shipped form." CONTRIBUTING.md rule 5 gets the
  matching clause: a reasoned step records that nobody has yet observed the behaviour in its shipped form, and any
  earlier-form run it rests on. Pull request #1290 applies both. The consistency check of REASONED claim texts
  follows at the O3 sweep. The revert path is a later maintainer ruling for other wording, which changes the
  definition in `tools/version_basis.py`, regenerates the guides, changes the CONTRIBUTING.md clause to match, and
  changes or drops the O3 consistency check and the expectation in `tools/test_version_basis.py`.
- **Maintainer ruling of 2026-11-11 on the demonstration-form remedy, GQS O5 (#1282).** The orchestrator's store
  records this ruling as resolved by the Architect, the maintainer in this project's records, on 2026-11-11
  while the fleet's operating mode was attended-autonomous, and #1288 enters it here. The store does not record the
  channel or the time, and
  no reasoning was recorded beyond its terms. The ruling settles O5, the demonstration-form remedy question raised
  in GQS (guide quality scorecard) Phase B gating. Its terms, paraphrased: a DEMONSTRATED Verify fence whose
  shipped form, or whose current binary, was not re-run against a service is downgraded to REASONED, with the
  limitation stated; such a fence is re-demonstrated later as a separate hardening pass, not part of the downgrade.
  Its effect (applied by #1282 to `low-code-builders.md`): four fence declarations and the claims
  `windmill-default-login`, `verify-tcp-outcomes`, `verify-tcp-inputs` and `nocodb-key-logic` became REASONED, and
  the Verify introduction no longer overclaims demonstration. `windmill-loopback` and `windmill-sandbox-run`, which
  record observed binary behaviour, stay DEMONSTRATED. #1282 changed the sample-token unit's declaration from
  REASONED to DEMONSTRATED after re-running its current form, and `verify-sample-tokens` is now DEMONSTRATED. `CONTRIBUTING.md` accepts a labelled REASONED unit as
  an end state with no demonstration backlog row, so no row tracks the hardening pass. The revert path is a later
  maintainer ruling that replaces the remedy; units downgraded under it stay REASONED until a later change
  re-demonstrates them.
- **Maintainer ruling of 2026-11-05 on `pocketbase.md` TODO 1.414 (#1234).** The maintainer ruled through
  AskUserQuestion at 2026-11-05T23:27Z, and the orchestrator recorded the ruling in its store as: "move pocketbase.md
  to v0.41.1 and cite the forge (ganigeorgiev.com) tagged pages, reading source from the Go module proxy zip that
  sum.golang.org checksums." No reasoning reached this entry beyond its terms. Its effect (applied by #1234):
  `pocketbase.md`'s PocketBase basis moves from v0.40.4 to v0.41.1, every PocketBase source citation moves to the forge's
  `files/<path>?rev=v0.41.1` form with line ranges in the link text, and the cited files are read in the v0.41.1
  module zip from the Go module proxy. What that could not settle about the forge pages is tracked in TODO 1.439.
  The revert path is a later maintainer ruling for another basis or citation host, which re-pins the sources again.
- **Maintainer ruling of 2026-11-04: the 0.x rule (#1234).** The maintainer ruled through AskUserQuestion at
  2026-11-04T23:08:03Z, and the orchestrator recorded the ruling in its store as: "decide per product; if a 0.x minor
  jump's release notes list breaking changes, cover both the old line's last release and the latest; otherwise move
  automatically; record the call in each PR." No reasoning reached this entry beyond its terms. Its effect: for a
  product still on 0.x, a version-currency row that crosses a minor release is decided per product from the release
  notes it crosses; where they list breaking changes, the guide covers both the last release of the old minor line
  and the latest, otherwise the basis moves without a further ruling, and each pull request records the call. #1224
  applied it to `ollama.md` (TODO 1.413), and #1234 applies it to `pocketbase.md` (TODO 1.414). The revert path is
  a later maintainer ruling that replaces the rule; guides moved under it keep their recorded bases until a row
  moves them again.
- **Maintainer ruling of 2026-11-04: standing version-currency policy across major releases (#1212).** The maintainer
  gave this standing policy on 2026-11-04, after the `jupyter.md` ruling below, and the orchestrator recorded it in
  its store; the time was not recorded with it here. In the maintainer's words: "Automatically increase version when
  it's minor (like from 5.4 to 5.5), and when a new major version comes out, you should keep the last version of the
  previous major and the latest, so in this case, 5.5.4 and 6.1.1 would both have info if they are different. if
  they're identical per documentation and any info you find, then keep only the latest (6.1.1 in this example). we
  want to be able to help people who are not running the latest for whatever reason." The reasoning recorded with it
  is its last sentence. Its effect: a version-currency row that crosses only a minor release moves the basis without
  a further ruling, and one that crosses a major release keeps the last release of the previous major beside the
  latest wherever the two differ, and keeps only the latest where the documentation and other evidence show them
  identical. #1212 applies it first, to `jupyter.md` (TODO 1.402). The revert path is a later maintainer ruling that
  replaces the policy; guides moved under it keep their recorded bases until a row moves them again.
- **Maintainer ruling of 2026-11-04 on `jupyter.md` TODO 1.402 (#1212).** The maintainer ruled through AskUserQuestion
  on 2026-11-04, and the orchestrator recorded the ruling in its store; the time was not recorded with it here. The
  ruling: move JupyterHub to 6.1.1, the newest release, with jupyter_server v2.21.1. No reasoning was recorded beyond
  its terms. The standing policy above, given after it, adds 5.5.4, the last 5.x release, beside 6.1.1 where the two
  differ. Its effect (applied by #1212): `jupyter.md` re-pins its pinned JupyterHub citations to 6.1.1, adds 5.5.4
  citations where the releases differ, re-pins its pinned Jupyter Server citations to v2.21.1, and moves its `stable`
  links to the proxy configuration, authenticator API, configuration reference and spawners pages to `/en/6.1.1/`.
  It leaves its other `stable` and `latest` pages rolling and its links cited without line ranges without them, both
  tracked in TODO 1.431, revises the statements that changed, and records the questions the source passes could not
  settle as not established, with TODO row 1.431 tracking them.
  The revert path is a later maintainer ruling for another basis, which re-pins the sources and revises the
  statements that depend on the basis.
- **Maintainer ruling of 2026-11-04 on `surrealdb.md` TODO 1.422 (#1211).** The maintainer ruled through
  AskUserQuestion on 2026-11-04, and the orchestrator recorded the ruling in its store; the time was not recorded
  with it here. The ruling: move the guide's pinned basis from SurrealDB v3.2.4 to v4.0.0. The reasoning recorded
  with it: v4.0.0 fixes the vendor advisories listed as affecting v3.3.5 and earlier, and it matches the
  documentation surrealdb.com serves. Its effect (applied by #1211): `surrealdb.md` re-pins its SurrealDB sources to
  `blob/v4.0.0`, revises the statements that changed at v4.0.0, and records the questions the source passes could
  not settle at v4.0.0 as not established, with TODO row 1.430 tracking them. The revert path is a later maintainer
  ruling for another basis, which re-pins the sources and revises the statements that depend on the basis.
- **Maintainer ruling of 2026-11-04 on the `pocketbase.md` Appwrite version basis, TODO 1.388 (#1209).** The
  maintainer ruled through AskUserQuestion on 2026-11-04, and the ruling was recorded in the orchestrator's store
  and is entered here by #1209. The time of the ruling was not relayed with it, and no reasoning was recorded beyond
  its terms. The brief for #1209 relays those terms, not as a verbatim quote of the record, as: move the basis to
  2.7.0, checking each cited statement against 2.7.0's release notes and source as well as the served pages, and
  stating any 2.7.0 change those pages do not reflect; also state the 2.3.0 console URL change and the 17 August
  2026 API key deprecation. Its effect (applied by #1209): `pocketbase.md`'s Appwrite basis moves from 2.2.0 to
  2.7.0, and its utopia-php/database basis from 7.3.9 to 10.1.0, the version 2.7.0 pins, with every Appwrite and
  utopia-php/database source re-pinned. The guide quotes the 2.3.0 console URL change and the key-creation
  deprecation, and states the 2.7.0 changes that the pages served on 2026-11-04 do not reflect. Statements those
  sources could not settle are not asserted at 2.7.0 and are tracked in TODO 1.429, and TODO 1.388 closes (DONE
  1.388). The revert path is a later maintainer ruling for another basis, which re-pins the sources again.
- **Owner rulings of 2026-11-03 on QA and CI scope (#1194).** The owner gave four rulings on 2026-11-03. They
  reached this change through the orchestrator's briefs, and the channel and the times were not recorded with
  them. The rulings as recorded, verbatim:
  - "We need to remove all repetitiveness in QA/CI and only check things once, QA should only look at what's changed, CI should only look at what's changed with a large review of the whole repo perhaps every 50-100 PRs or once a week."
  - The whole suite runs "once per PR when the content is sensitive. Simple small changes and web site content is NOT sensitive".
  - The standard QA process applies to "sensitive info that people will depend on (like security guides)".
  - The scoped path "applies to web site content changes mandated by the maintainer, notably for simple changes, colour pallette, and things of that nature because we don't need 3 hours of QA and CI to change the colour of a heading".
  The fourth ruling's reasoning is in its own words; no other reasoning was recorded. The brief that relayed the
  fourth ruling reads it as "Code is not content." Its effect (applied by #1194): on a pull request,
  `tools/select_gates.py` scopes only content, through an allowlist that fails closed. Scoped are a file under `site/` or `site-src/`
  whose name ends, in any case, in `.html`, `.css`, `.json`, `.svg`, `.png`, `.jpg`, `.jpeg`, `.webp`, `.ico`,
  `.woff2`, `.txt` or `.xml` and is not `_headers`, `_redirects` or a requirements file. So are the root project records
  `CHANGELOG.md`, `TODO.md`, `DONE.md`, `DECISIONS.md` and `PENDING-DECISIONS.md`; each scoped path runs the
  sections of `tools/run_all_checks.sh` that read it. A `CHANGELOG.md` change also selects `version-basis`, `llms-full`, `plugin` and `generated-committed`,
  and `tools/run_all_checks.sh --sections` adds `llms-full` and `plugin` to any list that names `generated-committed`,
  as its `# depends:` line says. Every other file under `site/` or `site-src/` (`_headers`, which holds the CSP,
  `_redirects`, requirements files, scripts, Markdown, YAML such as `action.yml`, unknown types and files without a
  suffix) runs every section. So does any other changed path, a guide, `README.md`,
  `controls-reference.md`, `plugin/`, a file under `tools/`, `scripts/`, `.baseline/`, `.aiqt/` or `.github/`, a
  requirements file or an unmapped path. `.github/workflows/checks.yml` no longer
  runs on a push to `main`; the whole suite runs weekly and on demand (`workflow_dispatch`). A release now requires
  a successful `workflow_dispatch` run of the whole suite on its target before it is cut, so its target is the
  merge of #1194 or a later one, and the disclosure page's "Automated checks" entry says which gates a pull
  request runs. These rulings supersede in part the 2026-10-25 ruling on running the gates workflow once per
  change (#906) below: its runs on pushes to `main` end, and the green `gates` on the exact head that merges is
  the run of the sections that head's changes select. The rest of that ruling stands.
  The 2026-12-12 rulings above (PR 29) supersede this in part: every pull request runs the whole suite, and the
  selector's choice is printed only as advisory data until the selector and a sharded runner are reviewed.
- **Maintainer rulings of 2026-11-01 on tagged releases (#1158).** The maintainer gave these rulings through
  AskUserQuestion in an attended session on 2026-11-01. No reasoning was recorded beyond the terms below. The
  maintainer's ruling of 2026-11-01 that started this work reads "we'll start doing that this week. lets ensure that
  we're fully recovered from the crash first". This entry does not record that recovery as confirmed, and the first
  release waits for that confirmation.
  - Tags. A release's tag is `v` plus `VERSION` at its target commit, for example `v1.0.1153`.
  - Cadence. Releases are cut "on completion of major milestones or on demand"; there is no fixed schedule.
  - Assets. A release carries `site/llms-full.txt`, the plugin tarball, the full release notes file, and
    `SHA256SUMS` covering them.
  - Publishing. The orchestrator publishes whenever the offline release check and the online `gates` check pass,
    under the maintainer's standing grant.
  - Body. The release body is short and generated, with the list of pull requests and a link to `CHANGELOG.md` at
    the tag; the full notes are an asset.
  - Tag protection. A `v*` tag ruleset blocks update and deletion, and creation stays open to write access.
    Immutable releases are enabled if GitHub offers them for this repository. Both are repository settings. The
    orchestrator observed through the GitHub API on 2026-11-01 that immutable releases were already enabled on
    this repository; they were not newly applied. The existing "All Tags" tag ruleset already blocks tag update,
    deletion and non-fast-forward, and also creation except for its bypass role, so no new ruleset was created;
    the orchestrator's token could not create one (HTTP 403).
  - Release record. A records pull request after each release adds one `CHANGELOG.md` bullet naming the tag, its
    target commit and the dates it covers.
  - First release. The first release targets the last merge of the UTC day before the cut. Its notes say "first
    tagged release" and point to `CHANGELOG.md` at the tag.
  - `llms-full.txt`. The asset ships as committed, and the body says its repository links follow `main`, not the
    tag.
  - Integrity. Integrity comes from the API-created tag, `SHA256SUMS` and, where enabled, immutable releases.
  - The updater. `plugin/skills/secure-deployment-config/scripts/update-guides.sh` keeps reading `main` for now.
    The ruling of 2026-11-12 above supersedes this: the updater reads the latest release tag.
  - Effect, applied in the same change as this entry: `tools/check_release.py` is the offline release check, and
    its self-test, `tools/test_release.py`, runs in `tools/run_all_checks.sh`. CONTRIBUTING.md gains a "Releasing"
    section with the steps, and the `CHANGELOG.md` preamble no longer says there is no release artifact.
- **Maintainer rulings of 2026-10-31 on the `ss` listener inventories, isolation probes run from another host, the
  #1106 proxy decisions and rule 6's `) || echo "block exit $?"` sentence (#1129).** The maintainer gave the first
  three rulings through AskUserQuestion in an attended session at about 12:50Z that day, and the fourth at about
  13:52Z. No reasoning was recorded beyond the terms below. The third confirms the two proxy decisions
  of 2026-10-31 that "Proxy decisions awaiting maintainer review" below records, and each of those two proxy decisions
  is now a maintainer ruling. Those entries keep their wording; this entry records the outcome.
  - The `ss` listener inventories. A Verify listener inventory checks `command -v ss` before it runs `ss`, and refuses
    with status 2 when `ss` is missing, under CONTRIBUTING.md rule 6's refusal for a missing required tool. An `ss`
    that runs and fails stays at status 3. The refusal uses one message in every inventory:
    `ss is not installed here; not listing sockets`. New batches apply this ruling, and a sweep updates the
    inventories already merged; #1129 is the sweep's first batch.
  - Isolation probes run from another host. When such a probe gets no connection, with curl exit 7 or with no TCP
    connection formed, it may record status 0 rather than 3, with a message that the result is consistent with
    isolation but not proof. The message tells the reader to corroborate the result, for example with an
    enforcement-point deny record, the `err` text or a `time_connect` of 0.000000.
  - The two proxy decisions of 2026-10-31 (#1106). The maintainer confirmed both. This confirms "Proxy decision of
    2026-10-31 on where a Verify block's status 2 ends and status 3 begins, for the maintainer's later review (#1106)"
    and "Proxy decision of 2026-10-31 on the unit of a Verify block's status, for the maintainer's later review
    (#1106)". Under them, the failure of a check the block makes before relying on something is status 2 when it
    reflects the reader's setup, the failure of an operation the block attempts after its checks passed is status 3,
    and the block whose status rule 6 governs is the fence the reader pastes. The point the second of those entries
    left for the maintainer's review, how rule 6's sentence on a block wrapped in `) || echo "block exit $?"` relates
    to the fence as the unit, is settled by the fourth ruling below, which deletes that sentence.
  - The `) || echo "block exit $?"` wrapper. The maintainer gave a fourth ruling in an attended session at about
    13:52Z that day, choosing "Retire the wrap sentence". The pasted fence's own final status governs, so a trailing
    `) || echo "block exit $?"` wrapper that forces status 0 is no longer allowed. Its effect, applied in the same
    change as this entry: CONTRIBUTING.md rule 6 no longer has the sentence that described that wrapper, and the rest
    of rule 6 is unchanged. No guide changes here.
- **Maintainer ruling of 2026-10-30 on the exit status of a Verify block's result arms (#1083).** The maintainer
  chose option B of the p400a plan, which inventoried result arms that report a finding or a failed check but leave
  the block's status at 0. The ruling was recorded in the orchestrator's store on 2026-10-30 and is entered here
  by #1083. Its terms: a Verify block exits 0 for a pass or for an observation it cannot classify, 1 for a finding, 2
  for a guard refusal, and 3 for a failed or inconclusive result, including a failed positive control and a failure
  in the local environment, such as a failed `mktemp`. Status 2 for a guard refusal is the convention CONTRIBUTING.md
  rule 6 already stated (#1070), and it is unchanged. The alternatives not chosen were these. Option A kept status 0
  for every result arm and relied on the printed text, so a caller that checks the status would still read a finding
  as a pass. Option C exited 1 for any result other than a pass, with refusals at 2, so a finding and a broken check
  would look the same to a caller. Option D exited non-zero only for a finding and left an inconclusive result at 0,
  where it would still read as a pass. Its effect (applied by #1083): CONTRIBUTING.md rule 6 states the convention,
  including that a block with several probes or with cleanup exits once after the cleanup, with a finding outranking
  an inconclusive result. No guide changes in #1083; the result arms that do not yet follow the convention are
  recoded in later pull requests. The revert path is a later maintainer ruling for another option, which replaces the
  rule 6 text and recodes any arms already changed; status 2 for a guard refusal does not depend on this ruling.
- **Maintainer rulings of 2026-10-28 on the proxy decisions, the #1010 anchors, five pull request bodies and TODO 3.48
  (#1029).** The maintainer gave five rulings through AskUserQuestion that day, four at 2026-10-28T16:05:45Z and the
  one on TODO 3.48 at 2026-10-28T18:24:05Z. The orchestrator's record marks the first and the fifth as given in an
  attended-autonomous session. No reasoning was recorded beyond the words quoted below from that record. Three of
  the rulings confirm proxy decisions that "Proxy decisions awaiting maintainer review" below records, and each of
  those three proxy decisions is now a maintainer ruling. Those entries keep their wording; this entry records the
  outcome.
  - TODO 1.383. The record reads:
    "confirmed the proxy decision on TODO 1.383 (A: row stays open for the three claims, no rule change or exemption)."
    This confirms "Proxy decision of 2026-10-27 on TODO 1.383 closure, for the maintainer's later review (#1002)",
    which is now a maintainer ruling. Row 1.383 stays open for `loki-querier-ingester-inverted`,
    `loki-querier-ingester-inverted-result` and `transport-authentication-browser`, with no rule change and no
    exemption.
  - TODO 1.385, `exposure-index.md:59`. The record reads:
    "confirmed the proxy decision on TODO 1.385 exposure-index.md:59 (A: a link list is not a prose sentence; left as is with the recorded exclusion; no CONTRIBUTING rule change)."
    This confirms "Proxy decision of 2026-10-28 on the `exposure-index.md` link list, TODO 1.385, for the
    maintainer's later review (#1011)", which is now a maintainer ruling. The table cell, a verbless list of 25 guide
    links, is not a prose sentence and stays as is, with the exclusion DONE 1.385 records. `CONTRIBUTING.md` does
    not change, so guardrails' suggestion that the rule state how lists are measured, which that entry left for the
    maintainer's review, is not applied.
  - The nine Verify-heading anchors that #1010 changed. The record reads:
    "accepted #1010's nine changed Verify-heading anchors (proxy decision B stands; no explicit-anchor work)."
    This confirms "Proxy decision of 2026-10-28 on the TODO 1.385 heading declarations, for the maintainer's later
    review (#1011)", which is now a maintainer ruling. The nine sentences #1010 split inside the REASONED
    declarations of Verify headings in `dotnet.md`, `minio.md`, `rabbitmq.md` and `jupyter.md` stay split, their
    changed generated anchors are accepted, and no explicit anchors are to be added.
  - Five merged pull request bodies. The record reads:
    "leave the five merged PR bodies (#819, #857, #860, #880, #926) unedited."
    Those five bodies stay as merged. This ruling confirms no proxy decision recorded in this file.
  - TODO 3.48, the version-basis component sources that no claim references. The record reads:
    "TODO 3.48: add a non-failing report of unused component sources to the version-basis gate, then triage per guide in small batches (cite each from the claim it supports, or remove it from the metadata)."
    This settles the row's open choice: the version-basis gate is to report such sources without failing, and each
    listed source is then cited from the claim it supports or removed from the component metadata, guide by guide
    in small batches. No proxy decision preceded this ruling, and no tool, TODO row or guide changes in the same
    change as this entry.
- **Maintainer rulings of 2026-10-27 on guide prose and claim-summary sentence length, TODO 1.385 and 1.383
  (#1002).** The maintainer gave three rulings through AskUserQuestion that day, choosing the recommended option
  each time: on the prose noun-phrase rule at 2026-10-27T12:22:25Z, in an attended-autonomous session, and on TODO
  1.385 and TODO 1.383 live at 2026-10-27T20:57:05Z. No reasoning was recorded beyond the words quoted below, which
  the orchestrator's record gives from each chosen option.
  - The prose noun-phrase rule, for TODO 1.385 splits. The record reads, from the chosen option:
    "Yes, split points only (Recommended)": only sentences that begin at a split point must open with a noun phrase; the first sentence of a split keeps main's own opening. Confirms the #972 r3 disposition.
    Its effect: when a sentence is split, each new sentence that begins at a split point opens with a noun phrase,
    and the first sentence keeps main's opening. Per-guide batches before #999 applied it in their own splits, and
    #999 recast the 26 sentences that batches #933, #936, #937, #939 and #941 had begun at a split point with a
    prepositional or participial phrase, so that each opens with a noun phrase naming its subject.
  - TODO 1.385, the seven prose sentences over 400 characters that DEMONSTRATED claims quote as evidence (three in
    `vault.md`, two in `model-servers.md` and one each in `streamlit.md` and `sqlite-http-frontends.md`). The record
    reads, from the chosen option:
    "Split + re-quote (Recommended)": split each and update the quoting claim's evidence string to the new exact substring, demonstrated facts unchanged, QA checks each quote byte for byte; the row then closes.
    Its effect (applied by #1001): the seven sentences were split at clause boundaries into sentences of at most
    387 characters, and the nine quoting claims kept their `evidence` strings unchanged, because each string is
    still an exact substring of the split text. Row 1.385 does not close yet, because its closing condition also
    covers table cells, which the integrator's scans excluded. A measurement of main at 101c6a6f finds 38
    table-cell sentences over 400 characters in 18 guides, and row 1.385 lists them.
  - TODO 1.383, the seven held claims: six Loki claims in `observability-components.md` and
    `transport-authentication-browser` in `authentication.md`. The record reads, from the chosen option:
    "Trim, prose carries it (Recommended)": shorten each claim to its core statement, dropping detail the guide prose already states nearby (c4986aaa precedent); the PR body names where each dropped detail is stated.
    Its effect (applied by #1000): `loki-ingester-lookback-all`, `loki-ingester-store-all`,
    `loki-ingester-inverted-memory` and `loki-target-modules` were trimmed so that each generated summary sentence,
    prefix included, is at most 390 characters. The other three, `loki-querier-ingester-inverted`,
    `loki-querier-ingester-inverted-result` and `transport-authentication-browser`, keep main's text, because
    restoring the details a trim dropped from them does not fit the limits, as #1000 records. Row 1.383 stays open
    for those three under the proxy decision of 2026-10-27T23:11:19Z, which "Proxy decisions awaiting maintainer
    review" below records and which is not a maintainer ruling.
- **Maintainer rulings of 2026-10-26 (attended-autonomous, AskUserQuestion) (#930).** The maintainer ruled through
  AskUserQuestion in three calls, which the integrator recorded at 2026-10-26T14:11:03Z, choosing the recommended
  option on each of the eleven questions. No reasoning was recorded beyond the chosen options' text, quoted below in
  parts as the record reads. On the #919 merge, a merge-process question that changes no repository content, the
  record reads: "Keep it (Recommended)": "Accept the merge, with the post-merge two-family SHIP as the QA record.
  mclean.sh now refuses this path." The integrator's record says these rulings supersede the held questions on batch
  5, prose length, the plan questions for TODO 1.301, 1.302 and 1.283, 1.283's R1 and the #919 merge.
  - TODO 1.300, the 2026-10-25 bounds below. The record reads: "Yes, it closes (Recommended)": "G and the
    launcher-tags items close on the recorded search and reading, as C did. A follow-up PR moves them to DONE." Its
    effect (applied by #930): the node-search item (G) closes on the stated `git grep` at `024ee46b` and the reading
    of its matches (#922), and the launcher-tags item (H and I) closes on the reading of all 29 launcher tags, 0.1.0
    to 1.5.1 (#925); DONE 1.300 (#930) records both.
  - The adapter sentence, batch 5. The record reads: "Adopt the sentence (Recommended)": "Add the drafted sentence
    to both adapter files. checks.yml also names the window as observed, citing #917." Its effect, applied by a
    later PR: batch 5 adds that sentence to `CLAUDE.md` and `AGENTS.md`, and `.github/workflows/checks.yml` names
    the window as observed, citing #917. The integrator's record adds that batch 5 is to be re-anchored on current
    `main`.
  - Prose sentence length. The record reads: "TODO row and batches (Recommended)": "Add a TODO row and split those
    sentences in per-guide batches. No new gate." Its effect (applied by #930): TODO row 1.385 tracks splitting
    guide prose sentences over 400 characters in per-guide batches, and no gate is added.
  - TODO 1.301, three plan questions. The record reads: "Yes, verify blob SHAs (Recommended)", "Bound to the
    repository (Recommended)" and "Confirm that reading (Recommended)". Their effects, applied by a later PR, as the
    integrator's record gives them: the whole-tree searches use a codeload tag archive of Loki v3.7.8, verifying
    each file against the blob SHA in the held v3.7.8 tree listing, and the plan's item I is bounded to the v3.7.8
    repository. The third answer confirms that "Kafka-only" means distributor Kafka writes on and ingester writes
    off (`distributor.go` lines 127 to 136).
  - TODO 1.302, three plan questions. The record reads: "The 1.26.x patch line (Recommended)", "Reuse 10-22 cache,
    else fetch (Recommended)" and "Approve the rewrite (Recommended)". Their effect on scope (applied by #930): 1.302
    bounds "other Go versions" to the Go 1.26.x patch line. Their other effects, applied by a later PR, as the
    integrator's record gives them: reuse the verified 2026-10-22 module cache if it exists, else fetch
    `proxy.golang.org` zips checked against `go.sum`, and rewrite the claims `profiling-deps-scan`,
    `profiling-scope` and `profiling-tag-runs`, with review and rebind, "if X settles".
  - TODO 1.283, the enterprise-role item (R1). The record reads: "Retire R1 (Recommended)": "No published source
    exists. Retire R1 and record the search in DONE 1.283." Its effect (applied by #930): R1, which the 2026-10-25
    ruling on TODO 1.283 below sent to the maintainer to retire or move to observation, is retired, and DONE 1.283
    (#930) records the retirement with the searches that DONE 1.283 (#875 and #928) records. None of the files and
    pages those rows record reading maps a built-in enterprise workspace role to `plugin.plugin_preferences`, and
    the pages that Dify's Developer Resources indexes list were not read.
  - Prose sentence length, a later answer. This later answer, recorded at 2026-10-26T22:52:28Z, followed the correction
    of an earlier scan, which covered only 16 of the 103 guides. The question put to the maintainer gave 580 prose
    sentences over 400 characters in 80 guides on main at 3850e719, and 125 split so far. Both figures were corrected
    afterwards: the scan lists 561 prose sentences over 400 characters in 79 guides, plus nine generated claim-summary
    lines, and the six batches split 122. The record reads: "Keep going in batches (Recommended)": "Same ruling,
    larger scope: about 20 to 30 more per-guide batch PRs, no gate. #942 becomes a progress record and leaves 1.385
    open." Its effect (applied by #944): TODO row 1.385 stays open, and the remaining work continues in per-guide
    batches with no gate; #942 was closed unmerged, and #944 records the progress in its place.
- **Maintainer ruling of 2026-10-25 on `n8n.md` TODO 1.300 (#908).** The maintainer ruled live at
  2026-10-25T23:51:55Z on proposals P1 to P5 of the p216a plan for TODO 1.300, whose item table defines the
  letters quoted below. No reasoning was recorded beyond the ruling's words, quoted below in parts. TODO 1.300
  stays open for its other items.
  - P1 and P5, the live-checks row. The record reads: "P1 new n8n live-checks row for A, B, D and the observation
    halves of T and U" and "P5 define D as a reference deployment built from the 2.40.6 images with the shipped
    n8n-task-runners.json, inside the P1 row." Its effect (applied by #908): observed `envProviderState` contents
    (A), observed Python module access (B), that reference deployment's configuration (D) and whether Code tasks
    can actually read `/proc/<pid>/environ` in internal and external mode (the observation halves of T and U)
    moved to TODO row 1.384.
  - P2, Code `process.env` isolation (C). The record reads: "P2 bound C to the channels traced at n8n 2.40.6 (J to
    O, S, and T/U's /proc channel)". Its effect (applied by #908): 1.300 bounds that item to its traces of what
    reaches the JS runner's context and which tasks use `runCode` (J to O), of how `TaskRunnersConfig.insecureMode`
    is set (S) and of whether user code has a file-read primitive reaching `/proc/<pid>/environ` (the source
    halves of T and U), without establishing complete isolation.
  - P3, other nodes (G). The record reads: "P3 bound G to a stated git grep (spelling set, named paths, commit
    024ee46b)". Its effect (applied by #908): 1.300 bounds that item to a `git grep` at `024ee46b` for the
    plan's spelling set (`startJob`, `child_process`, `spawn`, `exec`, `fork`, `new Function` and `vm.`) in
    `packages/nodes-base/nodes` and `packages/@n8n/nodes-langchain/nodes`, excluding test files, with community
    and custom nodes outside it.
  - P4, other launcher versions (H and I). The record reads: "P4 bound H and I to every launcher tag through the
    newest on the fetch date, recording the date". Its effect (applied by #908): 1.300 bounds the launcher
    environment-preparation and launch-command items to every launcher tag from the first through the newest on
    the fetch date, which the reading records.
- **Maintainer ruling of 2026-10-25 on running the gates workflow once per change (#906).** The maintainer ruled
  live through AskUserQuestion at 2026-10-25T19:53:35Z, confirming the direction lab_infra relayed at 19:51:27Z.
  The ruling as recorded, verbatim:
  "GitHub CI runs once per change, just before merge; PRs stay drafts during QA rounds; checks.yml skips its jobs on draft PRs and runs on ready_for_review; a concurrency group cancels replaced PR runs (never main); the local suite tools/run_all_checks.sh runs on each fix round. Merge gate unchanged: green gates on the exact head that merges."
  No reasoning was recorded beyond those words. Its effect (applied by #906): `.github/workflows/checks.yml` runs
  on the `opened`, `synchronize`, `reopened`, `ready_for_review` and `converted_to_draft` pull request events and
  on pushes to `main`, and its `gates` job is skipped on a draft pull request. A workflow-level concurrency group
  cancels a pull request's older run, in progress or queued, when a newer run for that pull request starts, so
  converting a ready pull request back to a draft cancels its ready run if that run is still queued or in
  progress, and it never cancels a push run on `main`. A skipped `gates` job is not a pass for merging: a draft
  cannot be merged, and the orchestrator's merge gate still requires a `gates` job that ran and succeeded on the
  exact head that merges. The 2026-11-29 ruling above (#1488) reverses the `converted_to_draft` cancellation.
- **Maintainer ruling of 2026-10-25 on claim-summary sentence length, TODO 1.383 (#898).** The maintainer ruled
  live through AskUserQuestion at 2026-10-25T14:42:18Z. The ruling as recorded, verbatim:
  "the 400-character rule for generated claim-summary sentences (counted with their prefix) applies to claims a PR adds or edits; a TODO row tracks a sweep of the 60 legacy over-limit summary sentences (25 guides, scan of main 059d1a80) in later PRs."
  No reasoning was recorded beyond those words. Its effect (applied by #898): TODO row 1.383 tracks that sweep.
  This entry does not change the 2026-10-23 claim-length gate ruling below, which refuses claim `text` over 400
  characters unless the claim is listed in a checked-in baseline that only shrinks, and refuses a listed claim
  that grows beyond its baselined length.
- **Maintainer rulings of 2026-10-25 on TODO 1.306, 1.312, 1.283, 1.117, 1.266 and 1.268 (#894).** The maintainer
  ruled live through AskUserQuestion at 2026-10-25T12:57:57Z, resolving the questions held at 02:16:07Z,
  04:25:48Z (two), 04:53:55Z and 05:00:35Z that day. No reasoning was recorded beyond the orchestrator's record of
  the ruling, quoted below in parts.
  - TODO 1.306. The record reads: "TODO 1.306 P3: split RHEL 10 trust-store sourcing into its own row." Its effect
    (applied by #894): RHEL 10 trust-store sourcing moved to TODO row 1.380, and 1.306 stays open for its other
    items.
  - TODO 1.312, p192a plan proposals P1 to P3. The record reads: "TODO 1.312: P1 new live-checks row for I, J, K;
    P2 bound item L to the recorded commit and page dates; P3 yes, as 1.324 (observable halves of A, B, D to G to
    the live-checks row, dated recheck kept)." Its effect (applied by #894): deployed identity-provider MFA
    enforcement, live-console behaviour, the Weaviate UI-label check and the observable halves of the Pinecone
    and Zilliz items moved to TODO row 1.381. Publication and release timing is bounded to "commit dates and any
    page-displayed update date are recorded; release timing is not published", and 1.312 stays open as a
    documentation recheck dated 2026-10-25.
  - TODO 1.283, p192a plan proposals P4 to P6. The record reads: "TODO 1.283: P4 bound R1 to built-in enterprise
    roles as published; P5 live-checks row for R2; P6 keep R5 and R9 as drafted in #884." Its effect (applied by
    #894): the enterprise-role item is bounded to the built-in enterprise workspace roles as published by Dify
    and closes on vendor documentation or a public pinned enterprise source, and, as P4 proposed, goes to the
    maintainer to retire or move to observation if neither source is public. Custom roles and running-console
    observation moved to TODO row 1.382, and the exclude-action and hook-consumer items stand as #884 applied them.
  - TODO 1.117. The record reads: "TODO 1.117 stays open until the client pipeline run, and the row says so."
    Applied by #894, whose 1.117 row now says so.
  - TODO 1.266 and 1.268. The record reads: "TODO 1.266 and 1.268 documentation items close on the stated scope,
    observations stay in 1.374." Its effect (applied by #894): the Fly renewal item in 1.266 and the Fly and
    Railway `X-Forwarded-Proto` items in 1.268 closed on the scope "not found in the pinned pages and the
    Machines API certificate pages on 2026-10-25" (DONE 1.266 and 1.268, #894), and their other items stay open.
- **Maintainer rulings of 2026-10-25 on `ai-infra-services.md` TODO 1.311 (#882).** The maintainer ruled live four
  times at 2026-10-25T01:37:13Z, the first through AskUserQuestion. No reasoning was recorded beyond the
  maintainer's words quoted below.
  - The runtime-selection item, p189a proposal 1. The maintainer's words: "move the runtime-selection item
    (observing running v4.5.0 and v4.9.2) into one new live-checks row" (option "New live-checks row"). Applied by
    #882 as TODO row 1.377.
  - The September 2026 record, p189a proposal 2. The maintainer's words: "if no dated public September 2026 copy
    shows the v4.5 removal-plan wording, drop "September 2026" from the guide prose" (option
    "Drop 'September 2026'"). Its effect (applied by #882): the p189a pack's Internet Archive query for August to
    October 2026 returned no capture, so the Onyx prose and the v4.5.0 template's Sources item no longer say
    "September 2026" for that wording.
  - Archive copies. The maintainer's words: "a dated Internet Archive capture may be cited, labelled as a
    third-party archive copy" (option "Yes, labelled third-party"). #882 cites none, because no capture was found.
  - The removal record, p189a proposal 3. The maintainer's words: "the removal-record item closes on a stated
    search scope (release notes v4.5.0 to newest stable plus the docs index pages), recording "not found in that
    scope on DATE" if nothing is found" (option "Close on a stated scope"). Its effect (applied by #882): the
    release-notes part, v4.5.0 to v5.0.0, is recorded as not found in that scope on 2026-10-25, and the docs index
    part, which the pack could not reach, stays open under 1.311.
- **TODO 1.306: RHEL legacy extended support offerings are not current support, 2026-10-25 (#881).** The maintainer
  ruled live through AskUserQuestion at 2026-10-25T01:01:52Z on p188a plan P1, choosing "No, standard only". The
  orchestrator's record of the ruling reads: "for TODO 1.306, RHEL legacy extended support offerings do not count as
  current support ("No, standard only"); RHEL 6 and 7 drop out of 1.306 with no fetch, as for the Ubuntu Pro
  ruling." Its effect (applied by #881): RHEL 6 and 7, which Red Hat's errata policy page places under "Legacy
  Extended Support Offerings", need no citation under TODO row 1.306. No reasoning was recorded beyond the record
  quoted above. The 2026-10-24 Ubuntu Pro ruling below, which this parallels, stands unchanged.
- **Maintainer ruling of 2026-10-25 on `paas.md` TODO 1.324 (#880).** The maintainer ruled live at
  2026-10-25T01:01:52Z on p188a plan proposal P4. The ruling as recorded, verbatim:
  "if the Heroku Dev Center rechecks find no statement of the Cedar mark's scope for ACM wildcards, move 1.324's observed-request item to live-checks row 1.374 and keep 1.324 as a dated documentation-recheck item ("Split, keep dated recheck")."
  No reasoning was recorded beyond those words. Its effect (applied by #880): the p188a rechecks of 2026-10-25
  found no such statement, so the observed ACM wildcard-domain request in a Cedar Private Space moved to TODO row
  1.374, and 1.324 stays open as a documentation recheck dated 2026-10-25.
- **Maintainer rulings of 2026-10-24 on `observability-components.md` TODO 1.301 (#879).** The maintainer ruled live
  twice at 2026-10-24T23:05:04Z, the first through AskUserQuestion. No reasoning was recorded beyond the
  maintainer's words quoted below.
  - The bounds, resolving the p185a 1.301 decision. The maintainer's words: "bound TODO 1.301 item d to "the gRPC
    services modules.go registers at v3.7.8, and each one's callers" and item a to "module graph and init functions
    for targets all, read, write and backend", closable by source reading within those bounds." Its effect (applied
    by #879): item a closes within its bound and item d's registrations are cited, while callers in files that the
    p187a pack does not hold stay open under 1.301.
  - The observation-only items. The maintainer's words: "move TODO 1.301's observation-only items (e, f, g and the
    observational halves of a, h, k, and the rest of i) into one new live-checks row, as for paas.md row 1.374."
    Applied by #879 as TODO row 1.375.
- **Maintainer rulings of 2026-10-24 on the Sources-preface scope sentences, TODO 1.329 and 1.370 (#873).** The
  maintainer ruled live twice through AskUserQuestion. No reasoning was recorded beyond the maintainer's words
  quoted below.
  - The scope sentence, at 2026-10-24T18:03:46Z, refining the 17:10:05Z documentation-date ruling below. The
    maintainer's words: "add a scope sentence to each affected guide's Sources preface (vector-databases.md,
    pocketbase.md): the September date is the guide-wide check, and items marked October were rechecked
    individually; tracked in TODO 1.329 and 1.370." Its effect (applied by #873): each preface says "checked or
    rechecked", because some October-marked items were first cited in October.
  - The refinement, at 2026-10-24T20:04:36Z on re-ask, resolving the question #873 was held on. The maintainer's
    words: "add a clause to each Sources-preface scope sentence: items pinned to a release or commit carry no check
    date, and some were first cited in October 2026." Its effect (applied by #873): each clause opens "other
    items", because pinned items marked "checked October 2026" do carry a check date, and `vector-databases.md`'s
    adds "or parts of items" for its Milvus `/healthz` item. Both rows stay open for the guide-wide recheck.
- **Maintainer rulings of 2026-10-24 on the documentation date and `paas.md` TODO 1.266 and 1.268 (#871).** The
  maintainer ruled live on three questions at 2026-10-24T17:10:05Z, the first through AskUserQuestion. No reasoning
  was recorded beyond the maintainer's words quoted below.
  - The documentation date, the p172a question on TODO 1.329 and 1.370. The maintainer's words: "guide-wide
    documentation date only. Keep September 2026 until a guide-wide recheck supports advancing; later checks stay
    recorded on their own Sources items, with the scope explained." Its effect (applied by #871): both rows stay
    open for a guide-wide recheck of `vector-databases.md` and `pocketbase.md`, whose `documentation_checked` stays
    2026-09.
  - The observation-only `paas.md` items, p169a proposal 4. The maintainer's words: "move the observation-only
    paas.md items (Railway HEAD redirect, Render redirect status, Heroku Cedar listener address, header
    sanitization by observation) into one live-checks TODO row; 1.266 and 1.268 keep only documentation items."
    Applied by #871 as TODO row 1.374.
  - Vercel 1.266-d, p169a proposal 5. The maintainer's words: "split Vercel 1.266-d; retire the handler (Functions)
    mode on the docs' no-server statement; keep the Express port-listener question open." Applied by #871, which
    records the retirement in DONE.md under 1.266.
- **TODO 1.306: Ubuntu coverage only through Ubuntu Pro is not current support, 2026-10-24 (#864).** The maintainer
  ruled live to the orchestrator at 2026-10-24T12:48:39Z that Ubuntu coverage given only through Ubuntu Pro
  (Expanded Security Maintenance, and the legacy add-on) does not count as "currently supported" for
  `self-signed.md`'s trust-store citations; standard support only. So Ubuntu trusty, xenial and bionic need no
  citation under TODO row 1.306, and the cited focal, whose standard security maintenance ended in May 2025, is a
  cited release past standard support. This answers the question that DONE 1.306 (#861) recorded as open under the
  2026-10-22 "Supported releases only" ruling below, which otherwise stands. The option the maintainer chose gave
  its reason as "Pro is a paid extension". The maintainer refined this ruling at 2026-10-24T13:29:48Z: #864 adds
  dated documentation readings to `self-signed.md` noting the cited focal as past standard security maintenance and
  the cited bullseye as past Debian LTS, keeping both citations (#864's reason: they still document those releases'
  commands). This supersedes #861's records-only assessment for bullseye; the guide also records that Debian's
  Status cell still says LTS support despite its End of LTS date of 2026-08-31.
- **TODO 1.347 and 1.348: end state Done, revisit tracked outside the public backlog, 2026-10-24 (#839).** The
  maintainer ruled live on 2026-10-24 on three points raised while drafting #839's rework for the 2026-10-23 "Hold
  until VM" ruling below, choosing the recommended option on each. First, the closed rows 1.347 (`n8n.md`) and
  1.348 (`container-hardening.md`) take the existing DONE.md end state Done, and DONE.md gains no new end-state
  wording. Each allowance keeps its REASONED declaration, as both DONE rows record. Second, the revisit of both
  rows when the VM is ready is tracked outside the public backlog, not by a TODO row. Third, whether the VM
  satisfies the 2026-09-24 condition below, "No listener-opening demonstrations until isolation exists", is decided
  when the VM is ready. Until then that condition stands unchanged, and this entry does not say that the VM
  satisfies it. The relation to the 2026-09-26 "Isolation capability" ruling that the 2026-10-23 entry below
  records is unchanged. No reasoning was recorded beyond those terms.
- **TODO 1.347 and 1.348: "Hold until VM", the REASONED allowances qualify while no authorized environment exists,
  2026-10-23 (#839).** The maintainer's operative ruling, made live at about 22:40Z on 2026-10-23, is "Hold until
  VM" for the REASONED allowances in TODO 1.347 (`n8n.md` Verify fence 1) and TODO 1.348 (`container-hardening.md`
  line 120). The option's text: "The allowances qualify under rule 5 while no authorized environment exists; close
  both rows as REASONED now and revisit when the VM is ready." #839 closes both rows in DONE.md with the end state
  that the 2026-10-24 entry above records, each naming the checks revisited when the VM is ready. The 22:40Z ruling
  supersedes the maintainer's live ruling of about 20:30Z the same day, "Allowances fail; demonstrate", which #839
  first entered here as operative. That question cited only CONTRIBUTING.md rule 5's container sentence and
  mentioned neither the 2026-09-26 retirement ruling below nor rule 5's allowance where no available, authorized
  environment can reproduce the exposed state; #839 r1 QA raised the omission, and the question was re-asked with
  that context. Both rulings were recorded in the orchestrator's decision register on 2026-10-23 and are entered
  here by #839. An authorized container environment was requested, and the same day the maintainer confirmed that
  secureconfig will get its own isolated VM with Docker for these tests; it is not yet provisioned, and no
  authorized container environment exists on the authoring host. On whether that VM will also run a Kubernetes
  cluster for the line 120 Pod checks, the maintainer's words were: "You will be able to direct the new local_infra
  orchestrator on that host to install what you need." Those words do not say that a Kubernetes cluster will run
  there. The 2026-09-26 "Isolation capability" ruling below, under which REASONED is the end state, stays in force;
  this ruling names only these two rows, and adds that they are revisited when the VM is ready. No reasoning was
  recorded beyond those terms.
- **Claim-length gate, 2026-10-23: P6 option C, a failing baseline gate at 400 characters (#801).** The
  maintainer's ruling was recorded in the orchestrator's store on 2026-10-23 and is entered here by #801. Its
  terms: P6 option C as P6 defined it; refuse any claim whose `text` exceeds 400 characters unless it is listed
  in a checked-in baseline of the existing over-length claims; refuse a listed claim that grows beyond its
  baselined length; the baseline only shrinks; the maintainer judges the new layout live, so the gate is built
  now; and the gate is deterministic, offline and reads the tree only. No reasoning was recorded beyond those
  terms. Of those terms, "the baseline only shrinks" is upheld by review, not by the gate: a tree-only gate
  cannot see that the same change added a baseline entry or raised one. This resolves the reconsideration that
  the 2026-10-18 "Brief rule now, gate later" ruling below deferred; that ruling's brief rule (each claim a
  one- or two-sentence summary that keeps its qualifiers) stands. Carried as `tools/check_claim_lengths.py`
  with its baseline `tools/claim_length_baseline.txt`, closing TODO row 3.44; rows such as 1.326 shrink the
  baseline as they shorten claims.
- **Maintainer rulings of 2026-10-22 (#785).** The maintainer answered three questions through AskUser on
  2026-10-22, the first in their own words and the second and third by choosing the recommended option, and after the
  third gave a standing direction in chat. No reasoning was given beyond the maintainer's words quoted below.
  - TODO row 1.307 (`identity-providers.md`'s TOTP compatibility) is rescoped (applied by #784). The question was
    whether to rescope the row so it closes once each provider's own documented parameters are cited or recorded as
    unspecified, with arbitrary-app compatibility kept as an explicitly labelled guide assessment. The maintainer's
    words: "option 1, and note in the document that there are so many providers that listing them would be more
    effort that we want to put in. if there's a particular provider anyone wants listed they can submit the request
    for it."
  - TODO row 1.306 (`self-signed.md`'s trust-store commands per OS release) covers currently supported releases only.
    The chosen option was "Supported releases only". Its recorded effect: 1.306 is reworded to close once currently
    supported releases are cited, newer releases become routine refresh work, and the guide's qualifier that other
    releases remain this guide's assessment stays.
  - TODO row 1.321 is added for a source-reading labelling pass, after QA found 31 of 39 `loki-*` claims without a
    source-reading label. The chosen option: "Add the TODO row".
  - Standing direction: where it is uncertain, as it was on the 1.321 question, whether to add a TODO row, add it.
    The maintainer's words, in chat after the 1.321 ruling: "whenever there is uncertainty like this last question,
    always add the todo row. there's nothing wrong with validating."
- **Row 1.290 retired, 2026-10-21 (#757).** The maintainer ruled, through AskUser, choosing the recommended option
  "Retire as unrecoverable (Recommended)", that row 1.290's remainder, the unrecorded bash and other tool/parser
  versions for `firebase-supabase.md`'s historical local guard and syntax runs, closes as Retired. The chosen
  option's text: "Move the remainder to DONE as Retired, keeping the guide's existing REASONED provenance note that
  the historical host versions were not recorded." No reasoning beyond the option's text is recorded. For row 1.290
  only, this supersedes the same day's #737 ruling below that the row be pursued with vendor documentation fetched
  over the web; that ruling stands for the other rows it names.
- **Maintainer rulings of 2026-10-21 (#737).** The maintainer answered four held questions through AskUser on
  2026-10-21 (two on the README headings), choosing the recommended option in the first three and an alternative in the
  fourth. No reasoning was given with the answers; where a reason is recorded below, it is the chosen option's text.
  - The README section heading "Why it matters" becomes "The gap and the standard" (applied by #736). The chosen
    option's text: "Names what the section covers: the gap in deployment-security guidance and the standard these
    guides hold to."
  - The sibling heading "Why point your AI at it" becomes "Built for AI assistants" (applied by #736). The chosen
    option's text: "Removes the second "Why ..." heading so both read as plain section names."
  - `DONE.md` may list the same TODO id once per pull request that retires part of it; the pair of id and pull
    request identifies a row. The chosen option's text: "Each DONE row stays one PR's completed part; the same ID
    may appear once per PR, with (ID, PR) as the key."
  - The remaining TODO evidence rows (1.264, 1.266, 1.268, 1.273, 1.276, 1.312's Pinecone and Zilliz parts, 1.211,
    1.290 and 1.294), which need vendor statements not published in a repository or a live test, or which state guide
    requirements, are pursued with vendor documentation pages fetched over the web, accepting unpinned citations where
    nothing better exists. This was not the recommended option (parking the rows); no rationale was stated for it.
- **Claim length, 2026-10-18: "Brief rule now, gate later" (#796).** The maintainer's ruling was recorded in the
  orchestrator's private register on 2026-10-18 and is entered here by #796. The ruling, verbatim: "claim length =
  "Brief rule now, gate later": draft briefs require each claim to be a one- or two-sentence summary that keeps its
  qualifiers (the body carries the detail); a length gate is reconsidered after the new layout is live and the
  longest claims are measured." No reasoning beyond those words is recorded here. The ruling names no number; "about
  400 characters" is the working figure briefs have used since, and CONTRIBUTING.md and the gates set no
  claim-length limit. The longest claims are now measured: at 349a642b, 104 claims in 32 of the 100 guides in
  `tools/version_basis_guides.txt` exceed 400 characters. The length gate is held for the maintainer and is not
  decided here (TODO row 3.44).
- **TODO row 1.179 split into individual rows, 2026-10-17 (#621).** The maintainer directed on
  2026-10-17 that row 1.179, a single very long row covering residual unsourced facts across many
  guides, be split into individual tasks with their own TODO numbers. Each piece of work should be
  separately numbered and trackable. This supersedes the 2026-10-13 ruling, recorded in row 1.179,
  that folded the claim-level source-gap notes into that row with no new rows.
- **ai-infra-services.md check 1 marked DEMONSTRATED, 2026-10-15 (#553).** The maintainer ruled, through AskUser,
  that the check 1 **Broken:** and **Fixed:** paragraphs are marked DEMONSTRATED on the exposed and fixed fixture
  runs #538 records (`grep_exit=0` and `grep_exit=1` in Bash, dash and BusyBox ash; check 1 needs no service),
  with the GNU grep 3.12 exit-status source #550 added. Because the gate rejects DEMONSTRATED paragraphs beside a
  REASONED block declaration, the block declaration and the `verify-placeholder` claim became DEMONSTRATED too, with
  a renewed stub-grep review recording every guard branch in Bash, dash and BusyBox ash; the exposed and clean scan
  observations remain those of the earlier recorded fixture runs, whose grep implementation and version were not
  recorded.
- **Row 3.30 Verify-marking baseline end state, 2026-10-15 (#551).** The maintainer ruled, through AskUser, that
  the remaining Verify-marking baseline is the intended structural floor: 94 retained units across 19 files (41
  list items, 1 table row and 52 prose units). The #429 gate and its ratchet stay in force; any remaining work
  that changes a guide goes through its own guide-change row, not a continued row 3.30 burn-down.
- **Row 1.140 retired, 2026-10-15 (#551).** The maintainer ruled, through AskUser, that row 1.140 closes with
  CONTRIBUTING rule 7's third exception standing: neither TURN client checked takes the password outside argv
  (coturn's `turnutils_uclient` option parser takes the password as `-w` and the REST API shared secret as `-W`,
  with no environment, stdin or file input for the password;
  master `mainuclient.c` fetched 2026-10-15; pion/turn v4.0.0's example client takes `user=pass` on argv), and
  shipping a probe program in the guide to avoid argv was declined.
- **Band 5 position in the queue, 2026-10-13 (#499).** The maintainer ruled, through AskUser, that band 5
  (Priority 5: Site and adopters) is worked last: after bands 2 and 3, and only when bands 1 to 4 are clear.
  The "Queue order" ruling below placed bands 1 to 4 but not band 5. This supersedes, for band 5, the "Order"
  ruling below, whose interleave by severity across the remaining bands would otherwise include it.
- **Pull request bodies carry no AI attribution line, 2026-10-12 (#453).** The maintainer ruled, through AskUser,
  to record here what the 2026-09-26 pre-launch repository cleanup established: a pull request description in this
  repository carries no AI attribution line, such as a "Generated with Claude Code" footer. This supersedes the
  clause "The attribution line in a GitHub pull request body is unaffected" in the 2026-09-19 `Co-Authored-By`
  ruling below, which otherwise stands as recorded.
- **Version-basis per-item check scope, 2026-09-27 (#420).** The maintainer ruled, through AskUser,
  to ship the per-item check with its line grammar, fix the cheap gaps found in review round 7,
  document the remaining exotic-construct residuals in CONTRIBUTING, and track a parser-based check
  as row 3.39, rather than add a Markdown parser dependency now or continue hardening the regex.
- **Vite SSR secret scan, 2026-09-27 (#414).** The maintainer ruled, through AskUser, that
  frontend-frameworks.md's Verify secret scan always searches all of `dist` and reports matches under
  `dist/server/` separately, because review found that no directory-existence test can distinguish a Vite
  SSR build from a multi-page SPA with copied `public/client/` or `public/server/` folders.
- **CHANGELOG dates, 2026-09-27 (#410).** The maintainer ruled, through AskUser, that CHANGELOG headings use
  the UTC date of the merge to `main`, going forward only. An audit found that the earlier headings follow
  neither UTC nor America/Toronto dates consistently. Those headings stay as recorded, and #408's move of the
  ten 2026-09-27 bullets stands.

- **Four rulings, 2026-09-27 (#408).** The maintainer ruled, through AskUser:
  (a) `VERSION` on out-of-order merges: CONTRIBUTING's rule stands, so a pull request that merges after a
  higher-numbered one leaves `VERSION` alone; the 2026-09-26 #360 ruling was a one-off.
  (b) Rows 1.143 and 1.138 are retired: they need a live instance and there is no isolation capability, so
  the guide text stays REASONED.
  (c) `README.md`, `common-mistakes.md` and `exposure-index.md` carry no version-basis metadata: they are
  index or pointer pages whose facts live in the cited guides.
  (d) Confirmed: Sources-line version annotations that state versions the body already states, and the
  Verify-marking exemption for strictly parsed version-basis front matter and the exact paired generated
  markers. No other reasoning was recorded.

- **Isolation capability, 2026-09-26: full retirement of live-demonstration rows.** The maintainer ruled:
  "Isolation capability: RETIRE the live-demonstration rows; REASONED is the end state. Scope, FULL retirement: move
  every demonstration row to DONE as "Retired (maintainer ruling 2026-09-26)", drop CONTRIBUTING rule 5's
  demonstration-row requirement, and retire check_reasoned_rows.py, keeping the Verify-marking gate; one PR."
  The authoring host cannot open listeners without an isolation capability, so these queued demonstrations
  cannot be worked. This supersedes the demonstration-backlog requirements in earlier rulings below,
  including the 2026-09-24 isolation ruling and the 2026-09-19 rule 5 carve-out. Their historical records
  remain; the prohibition on unauthorized listeners still applies. Doable non-demonstration work stays
  open under its existing id. Row 1.143, kept open by its separate "Disclose + row" ruling, was retired
  on 2026-09-27 (see that day's entry above).

- **Container ports behind remapped publications, 2026-09-26: allowlist.** This supersedes P4
  option A below. A container-internal port published on a different host port is not the host
  listener the reader exposes; allowlist it with a reason naming the host-port row, following
  #311. Retain index mappings needed for another listener on that number in the same guide.

- **Locale-dependent bracket ranges in shell validators, 2026-09-26T00:27Z: sweep and gate now (#360).**
  On the #356 review's finding that `é` matched both `[A-Za-z]` and `[0-9a-f]` in GNU grep under
  en_US.UTF-8, so that a validator written with a range accepts values it claims to refuse, the
  maintainer's words were "Sweep + gate now": every bracket range in a fenced bash block of the corpus was
  replaced with a spelled-out ASCII set (one, in mcp-clients.md, with a POSIX class under an explicit
  `LC_ALL=C`) or marked as not a validator, in the same pull request as the
  gate that now enforces it, with no backlog row opened first. No reasoning was given beyond the
  finding.

- **Rule 7's guard turns off errexit, 2026-09-26T00:27Z: "Add +e now" (#358).** The maintainer's words were
  "Add +e now": rule 7's guard `set +x +a` gains `+e`, so that a block pasted into a shell with an inherited
  `set -e` (a script, `bash -e`) does not stop silently at a check expected to fail. As merged, the guard reads
  `set +x +a +e` in all 27 guarded subshells across 15 guides and runs straight after the trap line, before any
  command that can fail; `code-server.md`'s cookie probe moves its trap line and guard above its unauthenticated
  request, and the six create-once writers that need errexit (`chat-uis.md`, `image-gen-uis.md` and four in
  `model-servers.md`) split `set -eC +x +a` into the guard and a `set -eC` line, which is a convention choice, not a
  behavioural one. The same ruling added two backlog items: row 1.147, rule 6's paste marker and value count for
  `model-servers.md`'s Verify `/invocations` probe, and, on row 1.105, that the coturn fixture's `denied-peer-ip`
  policy must mirror the deployment's, or the peer-policy probe proves only the fixture. No reasoning was given
  beyond the ruling's text.

- **Rule 7 gains a clause for a tool with no non-argv input for a secret, 2026-09-25T16:49Z: draft it now (#354).**
  On the question whether rule 7 should get a clause for a tool that takes a secret only in argv, the maintainer's
  words were "Draft the CONTRIBUTING PR now". The question's framing was coturn's `turnutils_uclient`, reported to
  take the TURN password only as `-w` and the TURN REST secret only as `-W` at coturn 4.18.0
  (`src/apps/uclient/mainuclient.c`, with no getenv, getpass, stdin or fopen path for either), and #353, which
  discloses that exposure in `realtime-voice-infra.md` rather than removing it. The clause's terms are those of
  #354 as merged, among them: pinned-source proof that no non-argv input exists, a preferred alternative where one
  exists, a guarded hidden prompt, disclosure of process-lifetime argv exposure, and a throwaway or short-lived
  credential on a host with no untrusted local account. No reasoning was given beyond the question's framing. On
  2026-09-25T17:41Z, asked whether `realtime-voice-infra.md` should be brought into line with the clause in this
  same pull request, the maintainer chose "In #354 (Recommended)"; row 1.140 tracks evaluating a TURN client that
  takes the password outside argv.

- **P5, the CSP-hash gate's neighbours: all three.** Beyond row 3.18's `<script>` and `on*` handlers in an SVG,
  the gate also refuses a `javascript:` URL in an SVG, including one set by `<animate>` or `<set>`; an inline
  `<style>` or `style=` in an SVG; and an `on*` attribute on an HTML page, each as its own refusal with its own
  cases (#352). Ruled 2026-09-25T15:42Z. *Reasoning:* the maintainer stated none beyond the ruling's text, "All
  three." The question was put directly from the row 3.18 plan, with options A (extend the gate to all three),
  B (the two SVG cases only, and a separate row for page `on*` attributes) and C (leave all three to the CSP,
  which blocks them in the browser), recommending A, and was ruled the same day, so it never appeared in
  `PENDING-DECISIONS.md`. Refusing a `javascript:` URL in any attribute rather than only `href`, with control
  characters and spaces removed before the scheme is read, is an implementation choice under the gate's
  refuse-what-it-cannot-model principle, not part of the ruling.

- **A `TODO.md` row-format gate (ratings and unique ids required), 2026-09-24: declined for now,** on the ground
  that operational tooling will be standardized by the OPF standard. On 2026-09-25 the maintainer applied the same
  ground to
  P1 (the id series), deferring it, and ruled P2 (gating row shape) covered; both are struck in
  `PENDING-DECISIONS.md`. The option chosen for P1 and P2 read: "Treat both as overtaken by the OPF
  standardization ruling"; no other reasoning was given.

- **Flower's unix socket.** The maintainer, on Flower creating its socket with mode `0777`: "this is the type of
  thing that could be easily changed. we should advise checking permissions and adjusting to optimal." So the
  guide advises how to check and tighten the permissions that govern access, rather than only stating the
  default (#339).

- **Verify marking: a corpus convention.** Every Verify step states explicitly whether it was demonstrated or
  reasoned, and the convention is enforced corpus-wide (row 3.20). This overrode my recommendation, which was
  per-guide judgement with demonstration-debt rows. No reasoning was given beyond the option's text: "Require every
  Verify step to state demonstrated or reasoned explicitly, enforced corpus-wide."

- **The CSP-hash gate's scope:** refuse any `.xhtml` under `site/`, and scan SVG documents, failing on `<script>`
  or an `on*` handler (row 3.18). No reasoning was given beyond the option chosen.

- **The weekly lychee sweep:** fail only on dead links (404s). Redirects are listed but do not fail the job (row
  3.19). No reasoning was given beyond the option chosen.

- **The vendored AIQT files' licence.** The guides stay CC0. The AIQT Guardrails material the repository vendors or
  adapts, as `.aiqt/PIN` lists it, is Apache-2.0: the pack's LICENSE and NOTICE are vendored into `.aiqt/`, and the
  CC0 statements in README, CONTRIBUTING, SECURITY and CLAUDE.md/AGENTS.md name the exception (#343). Review found
  that the earlier pin predated the pack's move to Apache-2.0, so the maintainer ruled to re-pin to an Apache-era
  commit, rather than grant Apache-2.0 to the pinned versions or label them CC BY-SA 4.0. The maintainer first asked
  whether relicensing the repository to Apache-2.0 would be easier; the answer given was that it would put
  redistribution conditions on configuration readers copy, and that earlier releases stay CC0 regardless. The
  maintainer then chose to keep CC0 with the exception. No other reasoning was given.
  The 2026-11-15 ruling above, that the whole project moves to Apache-2.0, supersedes in part this ruling: from the
  later pull request that changes the licence onward, it supersedes the choice to keep the guides under CC0. The
  re-pin, the vendored `.aiqt/` LICENSE and NOTICE, and that earlier releases stay CC0 still stand.

- **A retroactive full-panel review of #255 and #256:** run it against their current text. This overrode my
  recommendation, which was to close it without one. No reasoning was given. Its findings are rows 1.136 and 3.17.

- **P4, container ports: option A (superseded by the 2026-09-26 ruling above).** A container port behind a remapped publication is cited in the exposure index
  like any other mention, not allowlisted (#341). *Reasoning (as the chosen option put it):* "a scan from inside
  the container network or a pod sees the container port, so a reader who looks it up should reach the guide."

- **P3, trap clearing: option A.** Every block that holds a secret clears `trap - DEBUG RETURN ERR`,
  positional-parameter blocks included, and rule 7's fifth condition is reworded to match (#340, row 1.134). The
  same day the maintainer ruled on #340's scope: the two `ai-infra-services.md` credential blocks it touched move
  their header from curl's argv to stdin in #340 itself, and secret-bearing blocks that a trap line cannot fix
  (row 1.135 lists them: secrets already in the reader's environment, exports, and secrets on command lines) are
  recorded as that row
  and handled in per-block pull requests, argv breaches first (the `nextjs.md` `curl -b` cookie and
  `SESSION_SECRET` in grep's argv); each remaining block is judged on its own: prompt for the secret, read it from
  a file, or state it as an assumption. *Reasoning:* the maintainer stated none beyond the questions as put to
  them. P3 asked whether positional-parameter blocks should clear inherited traps as the guarded-read blocks
  already did. The scope question said the ai-infra blocks' `-H "$4"` puts the header in curl's argv, breaking
  rule 7.

- **Rule 7's trap scope and hostile-shell limits, 2026-09-24: the ERR trap is included, and two limits are stated
  as assumptions.** Blocks clear `trap - DEBUG RETURN ERR`, and rule 7 requires all three. Review of #309 showed
  that an inherited ERR trap under `set -E` reads the secret when a command fails, and the author reproduced it.
  The two limits are an inherited `shopt -s extdebug`, under which a DEBUG trap can skip the `trap -` line, and
  inherited functions named like the block's commands, which run inside the subshell and see the secret. Rule 7
  and the guides name both and say to run the block from a clean shell (`bash --norc`). To be carried in the
  rule 7 pull request after #309. No reasoning was recorded beyond that evidence.

- **Rule 7's IFS guard and DEBUG trap (row 1.133), 2026-09-24: both required.** Rule 7's guarded-read exception
  gains a clause requiring the readonly-IFS refusal (`{ unset -n IFS; } 2>/dev/null || refuse`) before the read;
  every block then current already complied (#301, #303, #306). Every guarded block also gets `trap - DEBUG RETURN`
  at the top of its subshell, and rule 7 requires it. The author reproduced the leak, a DEBUG trap that saw the
  secret, and the fix, under which nothing printed. About 15 blocks, each to be tested with the harness. To be
  carried in one CONTRIBUTING-plus-guides pull request after #309. No reasoning was recorded beyond that evidence.

- **Rule 7's environment exception covers a tool with no stdin input, 2026-09-24.** Before the ruling, a check of
  pinned sources found that natscli is not environment-only (a context JSON `password` field, `--password=file://`
  after v0.3.2, and a fisk `@argfile`); that surreal's `--pass` is environment-only, but the root user can instead
  be defined in an `--import-file`; and that nomad v2.0.7 is environment-only, with no stdin or file form, and
  `nomad login` does not save the token. The option chosen, "No-stdin framing": the exception covers a tool that
  offers no stdin input for the secret, makes no claim that the environment is the tool's only non-argv input, and
  states no file preference. Tools are named only where verified at a tag. The `nats.md`, `nomad-consul.md` and
  `surrealdb.md` conversions proceed with the prefix form plus its guard, as a follow-up after the CONTRIBUTING
  pull request (#299), whose round 4 carries this framing. No reasoning was recorded.

- **Rule 7's prefix assignment needs a guard, 2026-09-24.** Bash prints "readonly variable" for a prefix assignment
  to a readonly variable, then runs the tool with the inherited value, so a probe silently tests the reader's
  credential. Before the prefix form, the block clears the name in the subshell (`unset -n` then `unset -v`) and
  fails closed if that fails. Carried in #299 round 3. No reasoning was recorded beyond that evidence.

- **Exposure-index citations for a product that a row's "May be" cell does not name, 2026-09-24: add the product
  to that cell.** Only names are added. Carried in #300 round 2. No reasoning was recorded.

- **Rule 7 and tools that take the secret only from the environment (decision D1), 2026-09-24: a one-command
  prefix assignment.** The question named natscli (`NATS_PASSWORD`), `nomad` (`NOMAD_TOKEN`) and `surreal start`
  (`SURREAL_PASS`), while amended rule 7 says "never exported". The ruling allows `TOOL_VAR="$v" tool ...`, never
  `export`, with the caveat that the process's `/proc/<pid>/environ` is readable by the same user. To land in a
  CONTRIBUTING pull request, followed by the `nats.md` blocks, the `nomad-consul.md` example and the `surrealdb.md`
  block. The guard and premise rulings above refined it the same day. No reasoning was recorded beyond the
  question's point that argv would be worse.

- **A QA stopping rule, 2026-09-24: adopted as policy.** Once a pull request converges to SHIP from both families,
  non-blocking notes carry forward to the next pull request or a `TODO.md` row. Blocking findings, and in-scope
  issues the round itself caused, are still fixed first. No reasoning was recorded.

- **Two CONTRIBUTING lines on demonstrated steps, 2026-09-24: adopt both.** Every QA brief states an exposed run,
  a fixed run and the observation for each demonstrated step. Adding a Verify run means rereading the guide's
  run-provenance sentence. To land in a CONTRIBUTING pull request. No reasoning was recorded.

- **Rule 7 and named-variable keys, 2026-09-24: amend rule 7.** It allows one subshell-local variable read with
  `read -r -s`, guarded: `set +x`, unset first, never exported. Blocks that take the secret from the environment,
  such as `sqlite.md`'s `TURSO_AUTH_TOKEN` (row 1.123), are converted. To land in the same CONTRIBUTING pull
  request as the two lines above. *Reasoning:* `read` cannot target positional parameters, so this is the only way
  to read the key.

- **Exposure-index citations, 2026-09-24: a one-off pass.** A single content pull request adds the roughly 60
  missing guide citations to the port rows. An advisory report of uncited pairs is optional. No reasoning was
  recorded.

- **Six pending questions closed as overtaken by later work, 2026-09-24,** each verified against the repository
  first: the CSP-hash orphan pins (row 3.15, raised 2026-09-15), because row 3.15 is in `DONE.md`; the `ss | grep`
  sweep (2026-09-15), because no guide still filters `ss` through grep; the `mcp-servers.md` re-pin (2026-09-17),
  because the guide cites MCP 2026-07-28 throughout; the `-u` credential-quoting sweep (2026-09-17), because
  `check_guard_conventions.py` enforces it and no guide has the pattern; the Argo Workflows section (2026-09-18),
  because it is present in `workflow-orchestrators.md`; and a grammar question on #277, because #277 merged. The
  maintainer had directed the `mcp-servers.md` re-pin to go ahead; #221 carried it and added rows 1.83 and 1.84 for
  follow-up.

- **No listener-opening demonstrations until isolation exists, 2026-09-24.** No demonstration opens a listener
  until a loopback-only network namespace or equivalent isolation exists on the authoring host. An earlier ruling
  the same day required a sourced reasoned note in `ray.md`, carried in #290. The remaining
  demonstration rows stay reasoned (2.31 to 2.35, 2.37, 2.40 to 2.43, and debt rows 1.108, 1.112, 1.114, 1.117,
  1.118 and 1.121), and work continues on the non-listener backlog. The revert path is a maintainer ruling once
  isolation exists. The recorded basis is that the ruling adopts an already-endorsed guardrail against
  listener-opening demonstrations; no other reasoning was recorded.

- **The pinned-citation gate (#254), 2026-09-21: ship it advisory, with disclosure.** #254 merges as it stands; the
  docstring of `tools/check_pinned_citations.py` discloses obfuscated-Markdown and exotic evasions as a
  review obligation, matching the `check_shell_blocks` and guard-conventions precedent, and one CONTRIBUTING line
  may name that obligation. Because `main` had moved past the branch's `VERSION`, the branch was re-versioned above
  `main` before merge, for version monotonicity. No additional reasoning was recorded for choosing advisory
  enforcement with disclosure.

- **CONTRIBUTING rule 5 gains an environment-capability carve-out, 2026-09-19 (#229).** Option (C), codify the
  deviation: an all-reasoned service guide is permitted when the authoring environment genuinely cannot stand the
  service up, tracked by a backlog row, and it is never presented as verified. #229 ships reasoned with debt, and
  the amendment and the "un demonstrated" typo fix are folded into it, so that the guide and the authorizing rule
  land atomically, with no window in which the guide is live against the unamended rule. The amendment legitimizes
  #227 and #228 retroactively, with no revert. #229's squash commit message names only the `redis.md` change;
  `CHANGELOG.md` records the amendment. *Reasoning (as the chosen option put it):* accept that the authoring
  environment cannot stand these services up, and codify the carve-out "so the reviewer/gate bar matches reality".

- **Row 3.14 and `--strict-guards`, 2026-09-19: no general lexical auto-gate, and fix the false positive (#225).**
  Row 3.14 is recorded as won't-implement as a general lexical auto-gate, and `_strict_if_guards` stops flagging a
  probe already covered by an effective C2 sentinel guard (the `mosquitto.md` false positive); `--strict-guards`
  stays the opt-in manual audit tool. The first fix over-suppressed, skipping a probe that uses `$1` under a `case`
  that guards `$2`, so the maintainer chose to build bounded subject-operand matching into the strict rule only,
  leaving the main C2 output byte-identical. Round 2 left two contrived under-flags that the corpus does not
  contain, and the maintainer chose ship-and-disclose: those two, and function-parameter rebinding, are listed in
  the gate's KNOWN REMAINING BYPASSES. Row 3.14 closed in #225. The stated reason for leaving the general gate
  unimplemented is that there are no corpus true positives to gain and it would need value flow plus a
  sentinel-identification contract. The two remaining under-flags were disclosed rather than chased, the same
  fix-common, disclose-tail posture as #220, because the strict lexical tail is unbounded, as row 3.14 concluded.

- **No `Co-Authored-By` trailer in this repository's git commits, 2026-09-19.** Option (a), effective immediately.
  The attribution line in a GitHub pull request body is unaffected: it is not a git commit trailer, and `cmtidn`, a
  git-command hook, does not scan it. *Reasoning:* it keeps the pending activation of the AIQT hooks (row 3.6) from
  denying commits on `cmtidn`.

- **The C2 guard-conventions rule, 2026-09-18: fix the findings, then enforce (#220).** The first ruling was to
  work the roughly 31 probe-outside-guard findings across about nine guides down in staged pull requests, to keep
  the required gate at `--no-c2` until the corpus is clean, to revisit enforcing C2 only then, and to queue this
  after the credential-in-argv sweep. Later the same day the maintainer chose option A, the full sweep in one pull
  request: #220 fixed the recognizer to inspect every `case`-pattern alternative, waived standalone
  placeholder-free probes, guarded the three real placeholder-reaching defects (in `mcp-servers.md` and
  `model-servers.md`) and removed `--no-c2`. C2 has been enforced on `main` since #220 shipped on 2026-09-19. No
  reasoning was recorded.

- **Credentials in curl's argv, 2026-09-18: a gate rule and a corpus sweep in one pull request (#217).** Option A:
  `check_guard_conventions.py` gains a rule that flags, inside a fenced bash block, a credential placeholder
  (`-u <user>:REPLACE_WITH_*`) and the broader credential-in-argv class (tokens and signed URLs carrying a
  substituted secret in curl's argv), and the corpus is swept to safe handling (single quotes, stdin or a config
  file) as fix plus recurrence guard. The `pocketbase.md` HEAD-asserts-content and `fronting-auth.md`
  timeout-conclusion items are separate probe-quality observations, outside the rule's scope. When the new gate
  revealed the true scope, the maintainer ruled "Full sweep now": every real-credential locus, beyond the guides
  first named, is rewritten to stdin (`--config -` or `--header @-`) in #217, superseding the argv-mitigation notes
  some guides carried, and dummy negative controls that are not real secrets (in `litellm.md`, `ollama.md` and
  `mlflow.md`) are waived with `# guard-conventions: allow <reason>`. The rule and the sweep are coupled, since any
  unwaived locus turns the gate red. No reasoning was recorded.

- **An Argo Workflows section in `workflow-orchestrators.md`, 2026-09-18 (#218).** Option A: a separate follow-up
  pull request adds the section, covering the auth-mode boundary (`--auth-mode=client` is the default since v3.0,
  and `server` mode gives clients unauthenticated access under the server's Kubernetes identity), port 2746,
  service account scoping, SSO and RBAC, and a matched `/api/v1/workflows` probe, and the guide's title names six
  tools. It is audited by two families like any guide change. No reasoning was recorded.

- **The guard-conventions gate (row 3.11), 2026-09-14: the narrow, zero-false-positive gate.** Option (a):
  keep C1-MISSING-Q, narrow C1-MISSING-G to unglobbed `[` or `{` URLs, register the gate with `--no-c2`, open a
  tracked row for reworking C2, and fix the two real missing-`-q` defects in a split pull request. Implementation
  was to proceed with independent verifiers. C2 was enforced later (#220, above). No reasoning was recorded.

- **Ship the 86th guide (`ai-infra-services.md`, #60) with Verify checks 2 to 7 marked reasoned,
  tracked by backlog row 2.24.** The rule 5 this pull request tightened says a service that runs in a
  container on ordinary hardware is not impractical to stand up, and two QA families called the mark's
  stated prerequisite, "no container runtime in the authoring environment", a fig leaf; on the rule's
  plain reading they are right, because the missing runtime is a property of the authoring host, not
  of the services. Ship anyway: the guide's factual content is verified at source and survived five QA
  rounds, what is unproven is only the checks' discrimination against live deployments, and the
  Demonstration-status paragraph states that shortfall plainly with row 2.24 carrying the debt.
  *Reasoning:* a factually-sound guide whose single gap is disclosed and tracked serves a reader
  better than withholding it, and better than amending the rule to pass the work, which was the
  rejected option and would weaken a control the same change had just tightened. *Profile:* the
  maintainer ships a disclosed-and-tracked shortfall rather than holding for perfection, of a piece
  with the standing "honesty over coverage" and "a reader with a flagged guide beats no guide"
  rulings; and will not weaken a control to clear a blocker, even one the assistant itself proposed.

- **`ss | grep <port>` in 48 guides:** fix only the checks whose Verify claims nothing ELSE is
  exposed. A filtered check that asks "is this bound to loopback?" is correct for what it claims
  and stays. Judge each of the 48 rather than sweeping. *Reasoning:* a check that is correct for
  what it actually claims is not a defect merely because it shares a shape with checks that are.
  The instinct being corrected is mine, not the corpus's.
- **Order:** AIQT applies, errors first and to empty, then interleave by severity across the
  remaining bands. *Reasoning:* a reader acting on a wrong guide is worse off than a reader with
  no guide, so correctness outranks coverage unconditionally.
- **The six AI-infra gaps** (LocalAI, LangServe, SearxNG, Mem0, text-embeddings-inference, Onyx):
  one guide covering the pattern, with a per-tool table of default port, default authentication,
  and the flag that changes it, rather than six guides. *Reasoning:* where the exposure pattern is
  shared, six guides would repeat one lesson six times and drift apart; a table carries the
  per-tool differences without duplicating the reasoning.
- **Audit cadence:** monthly, and whenever the backlog empties before that. *Reasoning:* periodic
  alone goes stale between runs and event-triggered alone never fires while work is plentiful, so
  both.
- **`VERSION` (row 3.9):** the scheme stays. `CONTRIBUTING.md` gains the authoring step instead:
  open the pull request, write its number into `VERSION`, push, then merge. #48 did this and
  needed no follow-up, which is the evidence the step is sufficient. *Reasoning:* the scheme was
  not what failed; an undocumented step was. A documented step is a smaller change than migrating
  an identifier that appears in every past entry.
- **Changelog coverage (row 3.10):** build it as a REQUIRED gate in `tools/run_all_checks.sh`, not
  an advisory workflow. It must exempt the newest reference, or run against the merge commit,
  because a pull request cannot reference its own number before it is opened. *Reasoning:* the
  check reaches no network, so nothing outside the repository can turn it red, which is the whole
  condition for a required gate here. An advisory check that nobody reads is not a control.
- **Queue order:** drain band 1 to empty before anything else, including the two corpus-wide rows.
  1.37 first because it is small, then 1.36, then 1.38. Band 4 follows, then bands 2 and 3
  interleaved by severity. *Reasoning:* the stated rule beat a throughput argument, overriding my
  recommendation to take the small row and interleave the rest. Recorded in the profile below as a
  correction to my defaults.
- **Literal example addresses (row 1.36):** per-guide judgement, the same treatment as the `ss`
  filters. Change only the probes whose pass depends on the reader having substituted the address;
  leave illustrative uses alone. *Reasoning:* same instinct as the `ss` ruling, applied a second
  time on the same day, which is what makes it a pattern rather than a one-off.
- **Verification depth:** a fourth QA round, and more, is never an issue. Cost and elapsed time are
  not accepted as reasons to stop verifying. *Reasoning:* a review round is cheap against a wrong
  guide reaching a reader, and the rounds in this session each found real defects.
- **Auto-merge:** merge on passing QA and green CI under the standing grant, rather than parking a
  verified pull request. Given after eleven open pull requests accumulated behind a review bar I
  had invented. *Reasoning:* once the evidence bar is met, waiting adds risk rather than removing
  it, because the branch drifts from `main`.
- **Unjustified work is refused, not negotiated:** on a proposed accessibility change the answer
  was "explain why we would need this", and the proposal did not survive the explanation.
  *Reasoning:* a plausible-sounding improvement with no reader harm behind it is scope, not value.
- **Enumerate before ruling:** a question about coverage was answered with a requirement to write
  the whole backlog down first, which is what produced `TODO.md`. *Reasoning:* a ruling on an
  unenumerated set is a guess, and writing it down exposed that eighteen ranked gaps had never
  been recorded at all.
- **Adopting the pack's `cntdef` rule:** vendor the rule file itself and point at it, rather than
  paraphrasing it into `CLAUDE.md`. The full normative body is carried verbatim. *Reasoning:* the
  pack is the source of truth and this repository already vendors from it under a pin, so a
  paraphrase in an auto-loaded instruction file was the wrong shape regardless of the classifier
  that refused it. Verbatim upstream text is auditable against the pack and cannot drift.
- **`VERSION` ordering (row 3.9):** `CONTRIBUTING.md`'s authoring step gains an ordering rule,
  merge in numeric order, and where that is not possible the later pull request sets the value. No
  monotonicity gate. *Reasoning:* the rule costs nothing to run and was already applied by hand
  when #50 merged before #52 so the value ended forward; a gate would have blocked that merge
  outright.
- **LangServe (row 2.9) and Mem0 (row 2.16):** keep both, with their premises corrected. LangServe
  is deprecated as of 2024-11-18 in favour of LangGraph Platform and the guide says so while still
  covering it; Mem0 ships authentication ON by default, so its section is written around
  `AUTH_DISABLED=true` rather than a missing default. *Reasoning:* a deployed instance does not
  disappear when its project is deprecated, and a tool that is secure until someone disables it is
  still an exposure this corpus covers, just a different one than the backlog row assumed.
- **Verify vendor facts before planning, not after:** all three AI-infrastructure seeds ran without
  network and marked every vendor fact unverified; opening the pages afterwards overturned two of
  the six row premises. *Reasoning:* a plan built on an unverified premise costs more to unpick
  than the verification costs to do first.
- **The #55 process deviation:** keep the change, and record the deviation. A worker's subagent
  dispatch was refused by the classifier and it ran the same guarded script directly via Bash
  instead. *Reasoning:* the refusal hit a dispatch carrying a long brief rather than the file
  change, the write path stayed open, and the content was already chosen; but a refusal answered by
  changing mechanism belongs on the record rather than absorbed silently, so it is a finding.
- **Residual guard gaps (row 1.42):** close all three. Guides require copying the complete
  assignment-and-guard unit, the interpretation comments classify a local error, an unsupported
  option or unexplained silence as inconclusive rather than a pass, AND each block unsets the
  variable before assigning it. *Reasoning:* `unset` clears a pre-existing `declare -i` or
  `declare -l` attribute and a stale exported value alike, verified across bash, dash and BusyBox
  ash, so one line closes all three demonstrated bypasses instead of documenting them as limits.
- **Onyx (row 2.15), and the pattern behind it:** rewrite the row around the compose choice, and
  open a new row for the pattern itself. Onyx's authentication has been on by default since v4.4.0;
  the exposure is that `docker-compose.dev.yml` publishes seven backing listeners on every
  interface while the prod compose publishes only nginx. *Reasoning:* Onyx's dev compose and Mem0's
  compose both show a guarded front door with the backing store published beside it, no backlog row
  describes that pattern, and it is arguably the new guide's real subject.
- **LocalAI ownership (row 1.8):** the new guide owns LocalAI and `model-servers.md` carries a
  one-sentence pointer; row 1.8 narrows to text-generation-webui coverage plus the
  `model-servers.md` Verify filter defect. *Reasoning:* this file enumerates LocalAI by name and
  outranks a `TODO.md` row, and using the row to override it would be a worker reopening a settled
  ruling, which this file's own contract forbids.
- **The subagent write path (recurring refusal):** add a permission rule allowing execution of the
  guarded helper scripts under the session scratchpad, rather than changing the convention or
  accepting the refusals. *Reasoning:* the classifier is refusing the documented path itself, three
  times now, while the direct run it permits does exactly the same thing; a rule at the actual point
  of refusal keeps the console-clean convention intact instead of eroding it by practice. The
  scripts assert every anchor and abort before any write, so the guard is not what is being relaxed.
- **The AI-infrastructure guide's scope:** one guide with two named internal shapes, auth absent or
  unset for SearxNG, LocalAI, Text Embeddings Inference and LangServe, and a guarded front door with
  the backing store published beside it for Mem0 and Onyx's development compose. *Reasoning:* the
  six no longer share the backlog's premise, but they do share that the run form rather than the
  application's authentication decides what the network sees; two shapes inside one control sequence
  is a named section, not a second guide, and the consolidation ruling enumerated all six.
- **Delivery:** one pull request for the guide, its five wiring surfaces, `exposure-index.md`, the
  `model-servers.md` pointer, the six row closures, the 1.8 narrowing, `SKILL.md`'s guide count and
  both generated artefacts. *Reasoning:* the gates check ordered membership across the build script,
  `llms.txt`, `README.md` and the site menu, so the guide and its wiring cannot land separately
  without a red build, and the changelog gate now expects every pull request to record itself.
- **Reach of the published-backing-store pattern:** the new guide carries the authoritative
  treatment and `agent-builders.md` gains a cross-reference. *Reasoning:* Dify already has its own
  worked example of the same shape, so a pointer costs nothing and duplicating the explanation is
  the drift the consolidation ruling exists to prevent. Not moved to `docker.md`, and not opened as
  a corpus-wide sweep, though the `${VAR:-default}` trap has now appeared in three unrelated tools.
- **The permission rule for the helper path: hold, and gather evidence first.** Reversing the
  earlier ruling on my own report that the evidence had weakened: several dispatches since have gone
  through with no refusal, so the three blocks may have been content-shaped rather than mechanism-
  shaped. *Reasoning:* a rule added against a misdiagnosed cause fixes nothing and quietly widens
  permissions; record each refusal with the brief that triggered it and bring back a cause.
- **Authoring the AI-infrastructure guide:** dispatch drafts to TWO families, then adjudicate and
  write as sole writer. *Reasoning:* overruled my recommendation to author directly. Two independent
  drafts are the strongest defence against a single blind spot on the largest unit attempted here,
  and the cost is a round trip on work whose plan and facts are already settled.
- **Untested Verify checks:** they ship, and each says plainly in the guide that it is reasoned
  rather than demonstrated. *Reasoning:* CONTRIBUTING rule 3 is honesty over coverage, and this
  corpus already states plainly where a tool has no native control; a reader who knows which checks
  are proven can weigh them, while a uniform-looking guide hides the distinction from the only
  person it matters to.
- **Bands 2 and 3 ordering:** strictly by the severity already recorded on each row, H before M
  before L, ties broken by effort so cheap high-severity work lands first. No re-audit first.
  *Reasoning:* the rows carry the judgement of the audit that produced them, and re-auditing before
  acting would defer every fix behind a fresh survey.

## Proxy decisions awaiting maintainer review

These are not maintainer rulings until a ruling above confirms them, and until then the settled status of the
rulings above does not apply to them. At 2026-10-27T22:13:08Z the maintainer directed, live in session, that while
the maintainer may be away, a decision that blocks progress is taken by majority of three predictions of what the
maintainer would decide: one each from lab_infra and guardrails, given the context through inbox-send, and the
orchestrator's own. Each such decision is recorded with its question, the three predictions and its outcome, for the
maintainer's later review. In the predictions quoted below, words in square brackets replace a pronoun in the quoted
reasoning. The two proxy decisions of 2026-11-11 near the end of this section were taken under a later rule, the
unattended decision rule of 2026-10-31, which the first of them states. The proxy decision of 2026-11-20 after them
was taken unattended by a unanimous vote of lab_infra, guardrails and grc, and the proxy decisions of 2026-11-21 and
2026-11-24 after it by votes of the same three. An entry that a ruling above confirms stays listed here for the
record, under its heading as entered, and that ruling's entry records the outcome. Such an entry, like each of the
proxy decisions of 2026-11-20, 2026-11-21 and 2026-11-24, which the maintainer confirmed on the day it was taken, no
longer awaits the review that the heading of this section names. The orchestrator decision of 2026-12-12 at the end of
this section was set by the orchestrator alone, with no vote, and awaits that review.

- **Proxy decision of 2026-10-27 on TODO 1.383 closure, for the maintainer's later review (#1002).** Decided at
  2026-10-27T23:11:19Z under that directive. The outcome, as the record reads:
  "A, keep row 1.383 open, narrowed to the three claims that cannot fit (loki-querier-ingester-inverted, loki-querier-ingester-inverted-result, transport-authentication-browser), no rule change."
  The predictions, as recorded: the orchestrator predicted A, and lab_infra predicted A ("[the maintainer] will not trade
  accuracy for a length count, and [the maintainer] keeps a gate intact rather than add exemptions or change the rule";
  20261027T231033Z.from-lab_infra.8d55d87adc24.msg). The guardrails prediction was still pending when the decision
  was taken, and the record notes that the majority was reached without it. The record notes the guardrails
  prediction as received after the draft, at 2026-10-28T00:12:30Z, forwarded by lab_infra through a relay it marks
  untrusted. It is B, a checked-in shrink-only exemption baseline, with the reasoning "[the maintainer] never loosens a rule to
  close a row ... for legacy debt [the maintainer] has chosen a checked-in shrink-only baseline before ... A leaves an open row
  with no trigger that would ever close it". The record gives the final count: A 2, B 1, A stands. Its effect,
  applied in the same change as this entry: TODO row 1.383 stays open, narrowed to those three claims, and no rule
  changes.
- **Proxy decision of 2026-10-28 on the `exposure-index.md` link list, TODO 1.385, for the maintainer's later review
  (#1011).** Decided at 2026-10-28T01:17:20Z under that directive. The question was whether `exposure-index.md:59`, a
  427-character verbless list of 25 guide links in a table cell, counts as a sentence under row 1.385. The outcome,
  as the record reads:
  "A, not a prose sentence; leave it as is and record the exclusion explicitly in row 1.385 when it closes (guardrails suggests also stating in the rule how lists are measured)."
  The predictions, as recorded: the orchestrator predicted B (split with neutral labels), and lab_infra predicted A
  (20261028T011233Z.from-lab_infra.934803d024c5.msg). The guardrails prediction, forwarded by lab_infra, is A, with
  the reasoning "a verbless list of 25 links is a citation list, not a sentence ... rather than insert artificial
  labels or keep the row open" (20261028T011708Z.from-lab_infra.1c74359d6742.msg). The record gives the final
  count: A 2, B 1. Guardrails also suggested that the rule state how lists are measured; no rule text changes here,
  and that suggestion is left for the maintainer's review. Its effect, applied in the same change as this entry:
  the cell is left as is, and DONE 1.385 records the exclusion as the row closes.
- **Proxy decision of 2026-10-28 on the TODO 1.385 heading declarations, for the maintainer's later review
  (#1011).** Decided at 2026-10-28T03:15:00Z under that directive. The question was whether nine sentences over 400
  characters inside the REASONED declarations of Verify headings count as prose under row 1.385. The outcome, as the
  record reads:
  "B, treat as prose and fix in a final batch before the row closes."
  The predictions, as recorded: the orchestrator predicted B, and lab_infra predicted B ("these are real prose
  sentences ... that sit in headings only by placement ... [the maintainer] consistently has a found defect fixed before the row
  closes"; 20261028T031441Z.from-lab_infra.585e7cc632eb.msg). The guardrails prediction was still pending when the
  decision was taken, and the record notes that the majority was reached without it. The record notes the
  guardrails prediction as received at 2026-10-28T03:18:22Z, forwarded by lab_infra. It is B, with the reasoning
  "closing a row whose condition is no prose sentence in any guide exceeds 400 characters while they stand would
  make its completion claim false" (20261028T031812Z.from-lab_infra.de637cc570ae.msg). The record gives the final
  count: B 3. Its effect (applied by #1010): the nine sentences were split inside their headings' declarations
  before row 1.385 closed.
- **Proxy decision of 2026-10-31 on where a Verify block's status 2 ends and status 3 begins, for the maintainer's
  later review (#1106).** Decided at 2026-10-31T00:31:56Z, when the second vote arrived, under that directive, as
  restated on 2026-10-30. The question was which status a block reports in five cases that the ruling of 2026-10-30
  (#1083) left open: a missing required tool, a failed hidden-prompt read, an unreadable file the reader supplied, a
  shell-state failure after the guards, and a reader who declines a confirmation prompt. The outcome, as the record
  reads:
  "Q1 missing required tool: 2. Q2 hidden-prompt read fails: 3 (an empty or placeholder value after a successful read stays 2). Q3 reader-supplied file unreadable: 2. Q4 shell-state failure after the guards: 2. Q5 reader declines a confirmation: 2."
  The predictions, as recorded: the orchestrator predicted A, the outcome above, on all five. The lab_infra
  prediction is A on all five, with the reasoning "2 means fix what you supplied or your shell and rerun; 3 means
  something the block attempted failed" (20261031T003156Z.from-lab_infra.a1ce24caa41c.msg). The guardrails
  prediction is A on all five, with the reasoning "2 means the block declined to run because of something the reader
  supplied or the reader's shell state; 3 means an operation the block itself attempted failed"
  (20261031T003151Z.from-guardrails.cee873686e21.msg). The record gives the final count: A 3 on each question. Both
  suggested writing the principle into rule 6, and the wording below adapts lab_infra's. The principle: a check the
  block makes before relying on something, such as that a required tool is present, that a file the reader supplied
  is readable or that the reader's shell state can be cleared, is a
  guard refusal with status 2 when its failure reflects the reader's setup. The failure of an operation the block
  attempts after its checks passed is status 3, so a file that passes `test -r` but then fails to read is 3, and a
  tool that is present but fails when run is 3. The five cases: a missing required tool is 2; a hidden-prompt read
  that fails, from no terminal, end of input or a timeout, is 3, while an empty or placeholder value after a
  successful read stays 2; and an unreadable file the reader supplied is 2. A shell-state failure after the guards,
  such as an `unset` or `export` that fails or a username mismatch after the export, is 2, and a reader who declines
  a confirmation prompt is 2. The alternatives not chosen, with the reason the principle gives against each, were
  these. A missing required tool at 3, as a failure in the local environment, would report a block that has not yet
  attempted anything as a failed check, when the absence reflects the reader's setup. A failed hidden-prompt read at
  2, as the cloudflare.md secret prompt and others exit today and as reader inaction in the timeout case, would treat
  an operation the block attempts after its checks passed as a refusal. An unreadable file the reader supplied at 3
  would treat a check of the reader's own input as a failed check. A shell-state failure at 3 would depart from rule
  7's clear-or-refuse guards, which already exit 2 when the reader's shell state cannot be cleared. A declined
  confirmation at 1, as the kafka.md ACL confirmation exits today, would read as a finding, and at 3 as a broken
  check, when the reader chose not to proceed. This decision settles the cases the #1083 ruling left open. It reads
  that ruling's "failure in the local environment" as the failure of an operation the block attempts, as its own
  example of a failed `mktemp` is; that reading is part of what the maintainer reviews, since a proxy decision does
  not reopen a maintainer ruling. Its effect, applied in the same change as this entry: CONTRIBUTING.md rule 6 states
  the principle and the five cases as examples, and names the failure of an operation the block attempts where it
  named a failure in the reader's own environment, so a precondition or shell-state refusal is not read as 3. No
  guide changes here; arms that do not yet follow the line, such as hidden-prompt reads that exit 2 and the kafka.md
  declined confirmation that exits 1, are recoded in later pull requests. The revert path is the maintainer's
  review: a different ruling replaces the rule 6 sentences this change adds, and any arm recoded under this decision
  is recoded again.
- **Proxy decision of 2026-10-31 on the unit of a Verify block's status, for the maintainer's later review (#1106).**
  Decided at 2026-10-31T02:11:08Z under that directive, as restated on 2026-10-30, by the unanimous vote of the three
  orchestrators. The question was what "the block" is whose status rule 6 governs, given that many fences hold
  several separate `( ... )` subshells and a pasted fence's status is only its last subshell's. The outcome, as the
  record reads:
  "Each fence's exit status reflects every classified probe in it: either its subshells feed one status that the fence's last line exits with, or independent checks are split into separate fences with their own statuses; the drafter picks per fence and says why."
  The predictions, as recorded: the orchestrator predicted A, the outcome above. The lab_infra prediction is A, with
  the reasoning "the reader acts on the status of what they paste, so a fence must never report 0 when any classified
  probe in it found a problem" (20261031T021102Z.from-lab_infra.ec6c1cab82fb.msg). The guardrails prediction is A,
  with the reasoning "a pasted fence whose status reflects only its last subshell lets an earlier finding read as 0"
  (20261031T021108Z.from-guardrails.fb8d96b40c67.msg). The record gives the final count: A 3. The alternative not
  chosen was that each `( ... )` subshell is a block and a fence's status is its last block's, disclosed where a
  fence holds several. Its effect, applied in the same change as this entry: CONTRIBUTING.md rule 6 states that the
  block whose status it governs is the fence the reader pastes, and that a fence holding several subshells either
  feeds their classified outcomes into one status that its last line exits with or is split into separate fences.
  Rule 6's sentence on a block wrapped in `) || echo "block exit $?"` is unchanged, and how it relates to the fence
  as the unit is left for the maintainer's review. No guide changes here; fences that do not yet follow this are
  recoded in later pull requests. The revert path is the maintainer's review: a different ruling replaces the rule 6
  sentences on the fence as the unit, and any fence recoded under this decision is recoded again.
- **Proxy decision of 2026-11-11 on a gate's docstring versus its code, open-findings row 40, for the maintainer's
  later review (#1288).** Decided at 2026-11-11T21:30:21Z, when the last vote arrived, under the unattended
  decision rule of 2026-10-31, not under the directive described above. The maintainer set that rule at about 13:04Z
  on 2026-10-31 in an attended session with guardrails, and confirmed it to secureconfig directly through
  AskUserQuestion at 2026-10-31T13:22Z; it replaced the two-of-three majority rule of 2026-10-30. Under it, while the
  maintainer is away, secureconfig presents a decision that blocks progress with its options, marks one as its
  predicted option, what the maintainer would decide, and one as best for the project, and casts no vote itself.
  lab_infra and guardrails vote, with grc copied. An option both voters pick is taken. When one picks the predicted
  option and the other the option best for the project, grc breaks the tie. Any other split, or a voter declining
  the question as out of its scope, parks the step for the maintainer. Votes cover only actions that are reversible
  and not outward-facing, "never a merge or the acceptance of a residual", and each option, vote and outcome is
  recorded for the maintainer's review. The question, raised at
  2026-11-11T21:29:31Z, was how to settle open-findings row 40, on a gate's docstring versus its code. The options,
  paraphrased rather than quoted: option 1, marked as the predicted option, closes row 40 as fixed and adds one
  CONTRIBUTING.md sentence saying that a gate's docstring states only what its code does, checked in QA briefs.
  Option 2, marked as best for the project, is option 1 plus a guardrail seed to guardrails for a lint that flags a
  docstring claim with no matching code path. The votes, as recorded: guardrails voted for option 2, with reasoning
  that, in paraphrase, the maintainer takes the better-assured way when the extra effort is small, and the sentence
  alone relies on review (20261111T212953Z.from-guardrails.a055896122d7.msg). lab_infra voted for option 1, with
  reasoning that, in paraphrase, its own QA rule QLC-08 already treats gate documentation that overstates what the
  gate checks as a false statement to fix before merge, and a docstring-versus-code lint is a lexical heuristic, so
  defence in depth only (20261111T213021Z.from-lab_infra.b35d744a239e.msg). grc voted for option 2, breaking the tie
  between the predicted option and the option best for the project
  (20261111T213018Z.from-grc.5dc0348daa33.msg). The vote request and the lab_infra and grc votes cited D-1096, and
  guardrails disputed that citation, pointing to the unattended rule of 2026-10-31. The outcome is option 2. The record first gave this as a majority of
  three voters; on 2026-11-12 it was corrected to the rule's own method, a tie that grc broke, with the same
  outcome. Its effect so far: the guardrail seed went to guardrails at 2026-11-11T21:30:33Z, and guardrails decides
  whether a lint labelled as defence in depth ships. Pull request #1287 added the CONTRIBUTING.md sentence and merged
  at 2026-11-12T12:15:42Z, and its CHANGELOG entry records that row 40 closes on that merge. The sentence as merged
  covers a gate's help text as well as its docstring, which goes beyond the option text above. This decision is not a
  maintainer ruling and
  awaits the maintainer's ratification, and none is recorded yet; the operating mode returned to attended-autonomous
  at 2026-11-12T00:30Z and went back to unattended at 00:55Z. The revert path is the maintainer's review: a different ruling changes or removes the
  CONTRIBUTING.md sentence that #1287 added, so row 40 reopens or stays closed on that ruling's terms, and guardrails
  is asked to withdraw the seed and any lint built from it.
- **Proxy decision of 2026-11-11 on the REASONED definition (#1282), for the maintainer's later review (#1288).**
  Decided at 2026-11-11T23:11:52Z, when the last vote arrived, under the unattended decision rule of 2026-10-31 that
  the entry above states. The question, raised at 2026-11-11T23:10:53Z, was how REASONED claim texts that record
  past runs fit the generated REASONED definition. The options, paraphrased rather than quoted: option 1, marked as
  the predicted option, keeps the past-run records in the REASONED claim texts and widens the REASONED definition
  that `tools/version_basis.py` renders to say that REASONED records source reasoning and any earlier-form run it
  rests on. Option 2, marked as best for the project, is option 1 plus a corpus-wide consistency check of REASONED
  claim texts at the O3 Sources-heading sweep. The votes, as recorded: guardrails voted for option 2, with reasoning
  that, in paraphrase, a check folded into a sweep already planned costs little and catches other claims with the
  same mismatch (20261111T231100Z.from-guardrails.76eb17a0e15a.msg). lab_infra voted for option 2, with reasoning
  that, in paraphrase, option 1 makes the claim texts true against the widened definition and keeps the O5 history,
  and the check adds little cost to a sweep that runs anyway (20261111T231152Z.from-lab_infra.589eda3fe03e.msg).
  Since both voters agreed, grc's vote was not needed; it is recorded, for option 2
  (20261111T231116Z.from-grc.b867ceb2400c.msg). The vote request and the lab_infra and grc votes cited D-1096, and
  guardrails disputed that citation, pointing to the unattended rule of 2026-10-31. The outcome is option 2. The
  maintainer's ruling of 2026-11-12 on the REASONED definition (#1290), above, confirms this decision, which is now
  a maintainer ruling. That ruling's entry records the decision's effect and its revert path.
- **Proxy decision of 2026-11-20 on where `reason_present()` lives for the two Pages-build readers of TODO row 3.111,
  for the maintainer's later review (#1375).** Decided at 2026-11-20T13:20Z, unattended, by a unanimous vote of
  lab_infra, guardrails and grc, which the private record of the vote calls a D-1096 vote. The question, recorded at
  12:47Z that day, asked how to handle the two reason readers of row 3.111 that the reason-readers pull request, which
  moved the other five to `reason_present()`, left out: `tools/check_draft.py` and `tools/gen_hosted.py`. The
  Cloudflare Pages build, `scripts/pages-build.sh`, runs the first directly and reaches the second only through the
  imports of `tools/check_hosted.py` and `scripts/build-site.py`, which it runs. Every module that build reaches may
  import only the standard library and this repository's modules (`tools/test_pages_build.py`), and `reason_present()`
  lived in `tools/_markdown.py`, which reaches markdown-it-py through `tools/version_basis.py`. The record gives three
  options, each a label and a description, and both are quoted here exactly as the record has them. The record letters
  only option A, as "(option A)" in its STATUS line, though the lab_infra vote it records speaks of "C's copies"; this
  entry letters the other two B and C, in the record's order. Option A was "Yes, new module (Recommended)", described
  as "a stdlib-only module holds reason_present(); _markdown.py imports it; both Pages-build readers use it; about 13
  self-test fixtures that copy _markdown.py and the input listings are updated; full QA. Predicted and best for the
  project." Option B was "Leave the 2 open", described as "keep row 3.111 narrowed to those two readers until the
  maintainer looks at it." Option C was "Copy the rule", described as "a small copy of the rule in each Pages-build
  reader, with a test that keeps the copies identical to reason_present()." The votes, as recorded, were all for "Yes,
  new module (Recommended)", option A. The lab_infra vote gave "one implementation; C's copies can drift in behaviour
  the test does not cover", on the basis of the message only. The guardrails vote gave "one definition over copies;
  reversible, inside a vote's scope". The grc vote gave "single source of truth that keeps the Pages-build import
  rule", on the basis of the message only, and asked that the Pages-build import test name the new module and that
  each updated fixture be run once against the old copy to show it reads the new module. The record says that work
  starts after the reason-readers pull request merges, and it does not give that pull request's number; this pull
  request names it as #1372, which this pull request follows. Its effect, applied in this change: `tools/_reason.py`,
  which imports only the standard library, now holds `reason_present()`, `tools/_markdown.py` imports it from there,
  both parsers use it, and row 3.111 moves to `DONE.md`. As grc asked, `tools/test_pages_build.py` names the new
  module, and each of the 15 self-tests whose fixtures now copy it was run once in its earlier form, without that
  copy; the `DONE.md` row for 3.111 gives the results. The maintainer's ruling of 2026-11-20 confirming the proxy
  decision on TODO row 3.111 (#1375), above, confirms this decision. This entry stays here as the record of the vote,
  and that ruling's entry records the outcome and its revert path.
- **Proxy decision of 2026-11-21 on closing TODO row 3.104 as not reproduced, for the maintainer's later review
  (#1381).** Decided at 2026-11-21T11:14:00Z, when the second vote arrived, by a vote of lab_infra and guardrails that
  grc's vote made unanimous at 11:14:38Z; the private record of the vote calls it a D-1096 vote. Row 3.104 records
  that in `tools/run_all_checks.sh` a TERM sent to a section's process group before the section's bash has started
  sometimes has no effect. The votes followed the first of two diagnoses under load, whose load batches ran until
  about 11:10Z that day and which did not reproduce it. The record gives the votes but not the question's text or its
  options, beyond option A, which the guardrails vote describes as "close as not reproduced, to DONE.md with the
  counts and reason, reopenable on new evidence"; this entry letters it A, as the record does. The votes were all for
  option A. The record holds the orchestrator's summary of each vote, not the voters' words, so each quotation of a
  vote below is from the voter's own message, and a vote summarized here is not in quotation marks. The lab_infra vote
  (c195) was A. Its reason was "7,929 stopped launches under load with signal masks and kill status recorded show no
  section that received TERM ran on, and the 6 apparent cases had kill status 1 (already reaped); the original probe
  recorded neither kill status nor ordering, so its result is best explained as a measuring error". It suggested that
  "the DONE entry name the measurement that would reopen it (a TERM with kill status 0 followed by the section running
  on)". The guardrails vote (c196) was A. In summary, its reason was that the maintainer closes items on recorded
  evidence, and that the 7,929 stopped launches, with each kill's exit status and the signal masks recorded, are
  strong evidence that the original 3 of 30 and 4 of 30 came from the probe not recording kill status or the order of
  end and TERM. Its two conditions were to "keep the diagnosis scripts and their logs (or their digests and location)
  with the DONE entry, since the original probe's were missing and that is how this arose; and state the conditions
  covered (load levels, batch shape, host) so a reopen knows what was not tested". The record then says "Both voters
  chose A, so A is taken (grc copied); recorded for the maintainer's review." The grc vote (c197) was A, "with one
  condition". In summary, its reason was that the new probes record kill status and the order of end and TERM, which
  the original did not, and that every apparent run-on in the 7,929 stopped launches had kill status 1, while the
  original 7 of 60 remain observed but unexplained. Its condition was that "the DONE entry should say exactly that
  (not reproduced in 7,929 instrumented launches; the original observations are consistent with the
  finished-before-TERM case but not shown to be it), and name the reopen trigger (any recorded run-on with kill status
  0)". Its stated basis was "your message only; grc has not read the probes". The record then notes that the first
  diagnosis's probe scripts and logs had gone with its worker's scratch space, so an evidence-capture run was
  dispatched to rebuild the probes and return their source, counts, log digests and the conditions covered. That run
  is the second diagnosis. Its effect, applied in this change: row 3.104 moves to `DONE.md` as dropped, not
  reproduced. That row quotes grc's words exactly, gives the counts of both diagnoses, names as the reopen trigger any
  recorded run-on after a TERM whose kill returned 0, and states the conditions covered and not covered, among them
  load levels, batch shape and host. It says, as the orchestrator confirms, that the orchestrator's private records
  hold the second diagnosis's full probe sources and log digests, and the first diagnosis's report without its
  scripts, and that the first diagnosis's scripts and logs were lost; it names no private path. So guardrails' first
  condition, on the scripts and logs, is met in part, for the second diagnosis only, by a pointer to those records,
  not by scripts or digests in the row. The 7,929 in grc's words are the first diagnosis's stopped launches; the
  second diagnosis's 1,400 ran after the vote, and the row gives them separately. No code or test changes. The
  maintainer's ruling of 2026-11-21 confirming the proxy decision on TODO row 3.104 (#1381), above, confirms this
  decision. This entry stays here as the record of the vote, and that ruling's entry records the outcome and its
  revert path.
- **Proxy decision of 2026-11-24 on one copy block per install route, for the maintainer's later review (#1388).**
  Decided by a unanimous vote of lab_infra, guardrails and grc, which the record of the vote calls a D-1096 vote. The
  full record of the decision, given to this pull request with the ruling, times the votes on 2026-11-24 UTC: grc
  voted at 11:04:45Z, guardrails at 11:04:46Z and lab_infra at 11:05:15Z. The record
  states no question: before its conditions it reads, in full, "D-1096 vote (unanimous A): give each install route
  its own copy block." So it gives the outcome and the conditions but not the question's text or the other options;
  it letters the outcome A, and this entry letters it A, as the record does. The vote followed the first draft of
  this pull request, which had added the shared catalogue's commands to the two existing blocks, so that one Copy
  copied both routes; that is this pull request's history, not the record's words. The votes were all for option A,
  each with a condition, quoted here as the record has them. The grc condition was "the build check pins exactly 4 blocks
  so a fifth or merged block fails". The guardrails condition was "build-site tests cover 4 blocks and refuse any
  other count". The lab_infra condition was "the build test asserts each install block holds exactly one route (one
  marketplace add plus its install)". Its effect, applied in this change: the install section holds four fenced
  blocks, one route in one form each, and `scripts/build-site.py` refuses any other count and a block that is not one
  route. A fix in this pull request also has it refuse an install line that does not install the plugin from the
  marketplace its own add line registers, and an extra argument on either line. `tools/check_install_blocks.py`
  requires four blocks itself, and `tools/test_build_site.py` and `tools/test_install_blocks.py` add cases for three
  blocks, five blocks and merged blocks, which fail. The vote covered the install section and its checks only, not
  the merge of this pull request, which a vote never covers. The maintainer's ruling of 2026-11-24 ratifying the proxy
  decision on one copy block per install route (#1389), above, confirms this decision. This entry stays here as the
  record of the vote, and that ruling's entry records the outcome and its revert path.
- **Proxy decision of 2026-12-02 on how the records name source packs, for the maintainer's later review (#1560).**
  Decided on 2026-12-02, unattended, while the maintainer was away, by a fleet vote under the unattended decision rule
  of 2026-10-31 that the first 2026-11-11 entry above states. The question was how to settle a LOW row from the QA
  review of #1199: the records name some source packs with a `qa-` prefix and most without, and no written rule says
  which form to use. The row asked for one form in CONTRIBUTING.md and a records pull request that normalizes the
  names. The outcome is option (a): each pack keeps the name it was first recorded under, and CONTRIBUTING.md gains a
  rule, which closes the row. Both voting orchestrators chose option (a), and under that rule an option both voters
  pick is taken. The outcome adds two suggestions made during the vote. First, a new pack's name uses one stated form
  from now on, so the mix does not grow. Second, a pack id is the recorded name exactly as written, and any lookup
  matches both forms explicitly rather than folding them, so distinct packs, such as the `qa-p238a` pack of #927 and
  the `p238a` pack of #928, are never conflated. The record of the vote given to this pull request does not give the
  time of the vote, the text of the other options or which option was marked as predicted or as best for the
  project. The vote did not name the form for new packs; this change chose no prefix, the form the newest records
  use. Its effect, applied in this change: a CONTRIBUTING.md paragraph under "Shipping a change" states the rule, and
  no record is renamed. The vote covered the rule text only, not the merge of this pull request, which a vote never
  covers. This decision is not a maintainer ruling and awaits the maintainer's ratification. The revert path is the
  maintainer's review: a different ruling replaces the CONTRIBUTING.md paragraph this change adds, and any renaming
  that ruling calls for goes in a records pull request.
- **Orchestrator decision of 2026-12-12 that every pull request carries its own `CHANGELOG.md` entry, for the
  maintainer's later review (PR 14).** Set by the orchestrator alone, with no vote. The maintainer has not ruled on
  the requirement this decision sets. Rulings row 3.10 says the changelog coverage gate "must exempt the newest
  reference, or run against the merge commit, because a pull request cannot reference its own number before it is
  opened"; this decision goes beyond it by requiring each pull request to carry its own entry. Every pull request must
  carry a `CHANGELOG.md` entry for its own number, enforced in CI by `tools/check_changelog_prs.py --require-pr`. The
  pull request number CI reads is the development number. A release records pull request lands by ordinary pull
  request with its own entry, so it is not excluded, and no pull request is exempt. The check runs for every pull
  request, whatever its base branch: in this repository every pull request targets `main`, and one with another base
  must carry its entry too, so a pull request retargeted to `main` cannot have skipped it. The whole-suite changelog
  gate keeps its exemption for the newest merge. Its effect, applied in this change: `.github/workflows/checks.yml`
  runs `tools/check_changelog_prs.py --require-pr "$PR_NUMBER"` in the `gates` job whenever the event is
  `pull_request`, with `PR_NUMBER` set from the event's pull request number. Scheduled and manual runs skip that step,
  and so does a draft, whose `gates` job is skipped. `CONTRIBUTING.md` and the gate's docstring describe the step.
  This decision is not a maintainer ruling and awaits the maintainer's ratification. The revert path is the
  maintainer's review: a different ruling replaces this decision and the step it adds.

## Profile: predicting these rulings

Maintained by the orchestrator, not the maintainer. This is inference from observed rulings, and
it is fallible: it exists so that fewer questions need asking, not so that questions stop being
asked. A prediction here never substitutes for a ruling on anything irreversible or outward-facing.
Where a prediction has been wrong, the miss is recorded, because the misses are the useful part.

### Observed patterns

Every pattern below cites a ruling recorded above in this file. A pattern whose evidence is not recorded here does not belong in this list: an unverifiable prediction about the maintainer is worse than no prediction, because it cannot be checked and it compounds.

1. **Per-case judgement beats the blanket sweep.** Ruled twice, on the `ss | grep` filters and on
   literal example addresses. The reasoning both times: a check that is correct for what it
   actually claims stays, even when it shares a shape with checks that are wrong. Predict: any
   proposal phrased as "fix all N instances of X" draws "judge each of the N".

2. **Enforcement over advice, where enforcement is deterministic and offline.** Ruled on the
   changelog-coverage gate (required, not advisory) and earlier on the llms.txt alignment (add a
   gate). Predict: when a check CAN be a required gate without reaching the network, it should be.

3. **The smaller structural change, when a process step will do.** Ruled on `VERSION`: keep the
   scheme, add an authoring step to `CONTRIBUTING.md`. Predict: a proposal to change a scheme,
   format, or identifier loses to a proposal to document the step that was missed, unless the
   scheme is the thing that is broken.

4. **Strict order over pragmatic interleaving.** Ruled that band 1 drains to empty before anything
   else, INCLUDING two corpus-wide rows I had flagged as slow. This overrode my own recommendation,
   which was to take the small row and interleave the rest.
   **Correction to my own defaults: my recommendations lean too pragmatic. When the choice is
   between the stated rule and a throughput argument, predict the stated rule.**

5. **Verification has no ceiling.** Stated directly: a fourth round and more is never an issue.
   Cost and elapsed time are not accepted as reasons to stop verifying. Predict: never propose
   fewer QA rounds to save time; propose the round and say what it is for.

6. **Consolidate rather than proliferate.** Ruled that six AI-infra gaps become one guide covering
   the shared pattern with a per-tool table, not six guides. Predict: N similar artefacts draw one
   artefact with a table, unless they genuinely diverge.

7. **The reasoning comes before the action, and an unjustified premise gets challenged.** On a
   proposed accessibility change the response was not yes or no but "explain why we would need
   this", and the proposal did not survive the explanation. Predict: present the reasoning and the
   evidence, not the recommendation alone, and expect a weak premise to be rejected rather than
   waved through.

8. **Write it down before ruling on it.** A coverage question was answered with a requirement to
   produce the full backlog first. Predict: a question that asks for a ruling on an unenumerated
   set gets sent back until the set is enumerated.

9. **Throughput is welcome where quality is already evidenced.** Standing grant to auto-merge on
   passing QA and green CI, and an explicit correction when merged-ready work sat unmerged.
   Predict: once the evidence bar is met, do not wait for permission that has already been given.

### Where this profile has been wrong

- Queue order. I recommended taking the small band 1 row and interleaving the rest by
  severity. The ruling was to drain band 1 entirely first. See pattern 4; my defaults were the
  error, not the ruling.
- Authoring the AI-infrastructure guide. I recommended authoring directly rather than
  dispatching drafts, on the grounds that I hold the verified facts and would re-verify a draft
  anyway. The ruling was two independent drafts. That is the SECOND time a recommendation of mine
  was overruled toward more rigour, after queue order the same day, which is pattern 4 holding
  twice. The correction stands and is now evidenced rather than inferred: where the choice is
  between a cheaper path and a more thorough one, predict the more thorough one.
- Verify marking and the retroactive review, both on 2026-09-25. I recommended per-guide judgement for Verify
  marking; the ruling was a corpus-wide, enforced convention, which is pattern 2 (enforcement over advice)
  outweighing pattern 1 (per-case judgement). I recommended closing a retroactive review of two merged pull
  requests without one; the ruling was to run it, and it found defects in both (rows 1.136 and 3.17). Both are
  pattern 4 again: where the choice is between a cheaper path and a more thorough one, predict the more thorough one.
