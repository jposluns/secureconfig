# PENDING DECISIONS

Questions awaiting a maintainer ruling. This file exists for unattended operation: a question that
needs a ruling must not block the queue and must not be answered by guessing, so it is written
here with the options and a recommendation, work continues on everything that does not depend on
it, and this file is the agenda at the next attended boundary.

A question graduates to `DECISIONS.md` when ruled, and is struck from here the same change. A
question that turns out not to need a ruling is struck with the reason, so it is not re-raised.

This file is not a guide. It carries no configuration and is excluded from the guide-shape and
site-wiring gates for that reason; see `not_a_guide()` in `tools/run_all_checks.sh`.

## Open

Two questions are open, P7 and P8 below. P3, P4 and P5 were ruled on 2026-09-25, and P6 (a claim-length gate, raised 2026-10-22 by
#796) was ruled on 2026-10-23 as option C, a failing baseline gate at 400 characters; all four are recorded in
`DECISIONS.md` (P5 was put to the maintainer directly from the row 3.18 plan and ruled the same day, so it was
never listed here; the id is taken). P1 and P2 are struck below.

- **P7. How is the `_site` ruleset's extra-approval parameter set?** Raised 2026-11-30 as a sites standard rule
  10 item (rule 3a.2). Whether the parameter is GitHub's require-approval-of-the-most-recent-push setting, and what
  it demands, is not established. Options: A, set it off, as rule 3a.2 recommends unless the comment round
  confirms it demands no approving review; B, set it on once that is confirmed. Recommendation: A, because if it is
  that setting it would demand a second identity's approval, which the single exporter identity cannot give. The
  owner disposes of it on the read-back facts in this project's rule 3a.8 report; TODO row 3.135 tracks it.
- **P8. Is this project's `_site` repository name confirmed?** Raised 2026-11-30 as a sites standard rule 10 item
  (rule 1.4): the owner confirms each remaining `_site` name at creation. Whether this project's name is
  confirmed is not recorded. The first export to `secureconfig_site` has already happened. Options: A, the owner
  confirms the name; B, the owner chooses another name and the repository is renamed after the exports so far, with
  a cutover. Recommendation: A, unless the owner has a reason to choose another; none is recorded here. TODO row
  3.134 tracks it.

Two sites standard questions, the site hold scope and the empty draft root timing, were put to the maintainer
directly and ruled on 2026-11-30, so they were never listed here; both are recorded in `DECISIONS.md`. TODO
rows 3.143 and 3.146 cite them, as does row 3.145, which PR 37 moved to `DONE.md`.

## Struck

- **P1. Should the id series stop being numeric?** Struck 2026-09-25: the maintainer deferred it to the OPF
  standard, on the same ground as their 2026-09-24 decision on a row-format gate (recorded in `DECISIONS.md`). It
  was not ruled on its merits; ids stay numeric in the meantime.
- **P2. Should backlog row shape be gated?** Struck 2026-09-25: the maintainer ruled it covered by that same
  2026-09-24 decision.
