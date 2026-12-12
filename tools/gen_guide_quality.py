#!/usr/bin/env python3
"""Merge the mechanical cells of tools/guide_quality.tsv with its hand-entered judgment scores.

This computes the four tool-derived lead criteria for every enrolled guide and MERGES them into the
existing matrix: it recomputes the mechanical leads from the tree on every run, and it preserves the
hand-entered judgment cell values already in tools/guide_quality.tsv. It is the committed, offline
port of the audit's gen_table.py; it reads the tree and the existing matrix only.

The mechanical leads this tool owns (QUALITY.md 3.6) are the criteria M1, D3, F1 and G1. Every other
criterion is JUDGMENT: two families score those by hand and edit the TSV directly (QUALITY.md 1,
3.6). Those judgment scores are the source of truth; a rerun recomputes only the four leads, keeps
each judgment criterion at its recorded value, and uses `?` (unscored) for a judgment criterion only
when there is no existing value (a newly enrolled guide, or a guide absent from the current matrix).
Because the leads sit in the same group cells as judgment criteria (group D holds D1, D2 and the lead
D3; group F holds the lead F1 and F2; group G holds the lead G1 and G2, G3), the merge is per
criterion, not per cell: it rewrites a cell from the merged per-criterion levels. The verdict is then
recomputed from the merged cells (QUALITY.md 3.3) and each row's body_sha256 is kept current.

The output is byte-stable when nothing changed, so a run after a guide edit that moved no judgment
score produces no diff. `fix_round` runs this on every guide edit, so that property matters.

The four mechanical leads (QUALITY.md 3.6):
  M (M1): the count of deferred-work entries and waivers without a reason in the five baseline and
          allow files whose guide field is exactly the guide (QUALITY.md M1, Maintainer Prime's
          rulings of 2026-11-14). Every entry in the three DEFERRED_WORK files counts except a
          Verify-marking baseline entry with a reason; an entry in the two WAIVERS files counts
          only when its reason is empty, so a reasoned waiver does not.
          Comment lines and reason text do not count, and an allowlist line counts only as the
          exposure gate loads it, once per distinct guide and port; zero is P, else PARTIAL(M1).
  D (D3): the Sources heading month against each item month; an earlier item is GAP(D3), a later
          one with no stated meaning is PARTIAL(D3), otherwise P (n/a when there is no Sources).
          The meaning is stated only by SOURCES_CONVENTION on its own line directly under the
          heading (corpus rule O3); any other wording or place does not count.
  F (F1): PARTIAL(F1) when a Verify H2 carries its declaration, else `?` (the rest is judgment).
  G (G1): PARTIAL(G1) when a sentence of 80+ characters repeats more than twice, else `?`.

The findings ledger (tools/guide_quality_ledger.tsv) is advisory in GQS 1.0: no gate reads it, and
every row it writes is derived from the four mechanical leads (basis `computed`). It is regenerated
in full on every run; any hand-entered row (a basis other than `computed`) is carried forward
unchanged after the regenerated rows, so a future advisory note is not lost.

Usage: python3 -I -B tools/gen_guide_quality.py            merge and write the TSV and the ledger
       python3 -I -B tools/gen_guide_quality.py --stdout   print the merged TSV, write nothing
       python3 -I -B tools/gen_guide_quality.py --rebuild  ignore existing judgment scores, reset
                                                            every judgment criterion to `?`
"""
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, "tools")
import check_guide_quality as c  # noqa: E402
from _markdown import reason_present  # noqa: E402

ROOT = c.ROOT
TSV = c.TSV
LEDGER = ROOT / "tools" / "guide_quality_ledger.tsv"
SCORED_ON = "2026-11-10"
SCORED_BY = "tool"

# The lead criteria this tool computes, grouped by their compliance-matrix group. Every other
# criterion in these groups, and every criterion in the other groups, is judgment and is preserved.
MECH_LEADS = {"M": {"M1"}, "D": {"D3"}, "F": {"F1"}, "G": {"G1"}}

MONTHS = {m: i for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July", "August",
     "September", "October", "November", "December"], start=1)}

# The four TAB files carry the guide in field 1; the exposure allowlist is `<guide> <port>  # reason` (its `stale-pending` lines hold no pair and are skipped).
EXPOSURE_ALLOWLIST = "tools/exposure_index_allowlist.txt"
BRACKET_ALLOW = "tools/bracket_ranges_allow.txt"
VERIFY_BASELINE = "tools/verify_marking_baseline.txt"
BASELINES = [VERIFY_BASELINE, "tools/version_basis_sources_baseline.txt",
             "tools/claim_length_baseline.txt", BRACKET_ALLOW, EXPOSURE_ALLOWLIST]

# M1 sorts an entry by the file that holds it (QUALITY.md M1). The three baselines record work a
# guide still owes, and their headers say to remove an entry when the work is done. The
# Verify-marking baseline has an optional reason field, TAB field 5, and an entry whose reason is
# filled in is kept by design and does not count; every other entry in the three counts. The two
# allow files record waivers with a reason field, and an entry there counts only when that reason
# is empty.
DEFERRED_WORK = {VERIFY_BASELINE, "tools/version_basis_sources_baseline.txt",
                 "tools/claim_length_baseline.txt"}
REASONED_DEFERRED = {VERIFY_BASELINE}
WAIVERS = {BRACKET_ALLOW, EXPOSURE_ALLOWLIST}

# Provisional type assignment from the 2026-11-09 audit (gen_table.py), confirmed by the hardening
# lane. Everything not named here is type S; the two K index guides are pinned in check_guide_quality.
TYPE_C = {
    "admin-uis.md", "devops-uis.md", "model-servers.md", "server-admin-panels.md", "chat-uis.md",
    "agent-builders.md", "ai-infra-services.md", "bi-dashboards.md", "image-gen-uis.md",
    "low-code-builders.md", "llm-observability.md", "observability-components.md",
    "workflow-orchestrators.md", "vector-databases.md", "time-series-metrics-stores.md", "tunnels.md",
    "search-engines.md", "sqlite-http-frontends.md", "self-hosted-error-trackers.md",
    "self-hosted-idp.md", "identity-providers.md", "connection-poolers.md",
    "headless-cms-instant-api.md", "headless-browser-services.md", "gitops-controllers.md",
    "realtime-voice-infra.md", "self-hosted-ci-runners.md", "nomad-consul.md", "elasticsearch.md",
    "paas.md", "gpu-clouds.md", "cloud-firewalls.md", "cloud-identity-proxies.md",
    "object-storage.md", "firebase-supabase.md", "frontend-frameworks.md", "pocketbase.md",
    "mcp-clients.md",
}
TYPE_X = {
    "cors.md", "headers.md", "authentication.md", "mfa.md", "secrets.md", "self-signed.md",
    "free-certificates.md", "oidc-integration.md", "machine-auth.md", "container-hardening.md",
    "egress-metadata.md", "web-exposure.md", "deployment-lifecycle.md",
    "transactional-email-posture.md", "realtime-webhooks.md", "fronting-auth.md", "host.md",
    "post-quantum.md",
}


def gtype(guide):
    if guide in c.K_GUIDES:
        return "K"
    if guide in TYPE_C:
        return "C"
    if guide in TYPE_X:
        return "X"
    return "S"


def allow_entry(line):
    """The (guide, port) an exposure allowlist line holds, or None for any other line.

    Parsed as check_exposure_index.load_allowlist does: text before `#`, split on whitespace, kept
    only when it has exactly 2 tokens and the second is all digits.
    """
    body = line.split("#", 1)[0].split()
    if len(body) == 2 and body[1].isdigit():
        return body[0], int(body[1])
    return None


def entry_guide(path, line):
    """The guide an entry line names, or None for a blank, comment or non-entry line.

    The allowlist follows allow_entry; every other file is TAB-separated with the guide in field 1.
    """
    if not line.strip() or line.startswith("#"):
        return None
    if path == EXPOSURE_ALLOWLIST:
        entry = allow_entry(line)
        return entry[0] if entry else None
    return line.split("\t", 1)[0]


def waiver_reasoned(path, line):
    """Whether a waiver or Verify-marking entry line carries a reason, as reason_present judges it.

    The bracket-range allow file holds the reason in TAB field 4, the Verify-marking baseline in
    TAB field 5, and the exposure allowlist after the first `#`, as each file's header comment says.
    A reason made only of whitespace and invisible format characters, such as U+200B, is no reason.
    """
    if path == EXPOSURE_ALLOWLIST:
        parts = line.split("#", 1)
        return len(parts) == 2 and reason_present(parts[1])
    if path == VERIFY_BASELINE:
        fields = line.split("\t", 4)
        return len(fields) == 5 and reason_present(fields[4])
    fields = line.split("\t", 3)
    return len(fields) == 4 and reason_present(fields[3])


def m1_count(guide, files):
    """M1 entries for `guide` across {path: text}: deferred work, and waivers with no reason.

    A line of a file in WAIVERS or REASONED_DEFERRED counts only when waiver_reasoned is false for
    it; a line of any other file is deferred work and counts. Each occurrence line of a
    TAB-separated file counts once. The allowlist counts distinct (guide, port) pairs, as the
    gate's dict of entries does, and a pair counts when any of its lines has no reason.
    """
    n = 0
    for path, text in files.items():
        lines = text.split("\n")
        if path == EXPOSURE_ALLOWLIST:
            n += len({e for e, line in zip(map(allow_entry, lines), lines)
                      if e and e[0] == guide and not waiver_reasoned(path, line)})
        elif path in WAIVERS or path in REASONED_DEFERRED:
            n += sum(1 for line in lines
                     if entry_guide(path, line) == guide and not waiver_reasoned(path, line))
        else:
            n += sum(1 for line in lines if entry_guide(path, line) == guide)
    return n


def m1(guide):
    """The M1 lead cell and entry count for one guide, read from the five files in BASELINES."""
    files = {b: (ROOT / b).read_text(encoding="utf-8") for b in BASELINES}
    n = m1_count(guide, files)
    return ("P", 0) if n == 0 else ("PARTIAL(M1)", n)


def f1(text):
    for line in text.splitlines():
        if re.match(r"^## [0-9. ]*Verify\b.*\((?:REASONED|DEMONSTRATED):", line) or \
           re.match(r"^## [0-9. ]*Verify\b.*: (?:REASONED|DEMONSTRATED):", line):
            return "PARTIAL(F1)"
    return "?"


def month_key(name, year):
    return int(year) * 12 + MONTHS[name]


# Corpus rule O3 (Maintainer Prime's rulings of 2026-11-25): the one sentence that states what the
# Sources heading month means (QUALITY.md D3), matched exactly, so a near-miss does not count.
SOURCES_CONVENTION = (
    "The month in this heading is the month of the whole-guide documentation pass, and an item "
    "that carries its own later \"checked\" month was rechecked individually after that pass, so "
    "the later month applies to that item only.")


def states_meaning(sources):
    """Whether the Sources section, from the heading's closing parenthesis on, opens with the
    convention sentence: the heading line ends there, then one blank line, SOURCES_CONVENTION
    exactly on a line of its own, then a blank line. Any other wording, spacing, case or line
    ending, or the sentence anywhere else, is no statement of the meaning. Only those 4 lines are
    read: more blank lines after the sentence, or the end of the section right after its line
    break, still count."""
    return sources.split("\n")[:4] == ["", "", SOURCES_CONVENTION, ""]


def d3(text):
    m = re.search(r"^## Sources \(checked ([A-Z][a-z]+) (\d{4})\)", text, re.M)
    if not m:
        return "n/a", 0, 0
    head = month_key(m.group(1), m.group(2))
    body = text[m.end():]
    nxt = re.search(r"^## ", body, re.M)
    sources = body[:nxt.start()] if nxt else body
    earlier = later = 0
    for mm in re.finditer(r"checked ([A-Z][a-z]+) (20\d\d)", sources):
        if mm.group(1) not in MONTHS:
            continue
        k = month_key(mm.group(1), mm.group(2))
        if k < head:
            earlier += 1
        elif k > head:
            later += 1
    if earlier:
        return "GAP(D3)", earlier, later
    if later and not states_meaning(sources):
        return "PARTIAL(D3)", earlier, later
    return "P", 0, 0


def g1(text):
    out, fence = [], False
    for line in text.splitlines():
        if line.startswith("```") or line.startswith("````"):
            fence = not fence
            continue
        if not fence:
            out.append(line)
    prose = " ".join(out)
    sents = [s.strip() for s in re.split(r"(?<=[.;])\s+", prose)]
    counts = Counter(s for s in sents if len(s) >= 80)
    rep = [(s, n) for s, n in counts.items() if n > 2]
    if not rep:
        return "?", 0, 0
    return "PARTIAL(G1)", len(rep), max(n for _, n in rep)


def cells_for(guide, text):
    """The ten fresh group cells and the ledger facts for one guide, computed from the tree.

    Judgment groups and judgment criteria carry `?` here; the merge later overlays any recorded
    judgment value. The mechanical lead in each of groups M, D, F and G is authoritative.
    """
    t = gtype(guide)
    m_cell, m_n = m1(guide)
    facts = {}
    if t == "K":
        cells = {"M": m_cell, "A": "n/a", "B": "?", "C": "n/a", "D": "n/a", "E": "n/a",
                 "F": "?", "G": "?", "H": "n/a", "I": "?"}
    else:
        d_cell, d_earlier, d_later = d3(text)
        f_cell = f1(text)
        g_cell, g_rep, g_max = g1(text)
        cells = {"M": m_cell, "A": "?", "B": "?", "C": "?", "D": d_cell, "E": "?",
                 "F": f_cell, "G": g_cell, "H": "?", "I": "?"}
        if d_cell != "P" and d_cell != "n/a":
            facts["D3"] = (d_cell.split("(")[0], d_earlier, d_later)
        if f_cell != "?":
            facts["F1"] = ("PARTIAL", 0, 0)
        if g_cell != "?":
            facts["G1"] = ("PARTIAL", g_rep, g_max)
    if m_cell != "P":
        facts["M1"] = ("PARTIAL", m_n, 0)
    return cells, facts


def cell_levels(cell, group):
    """Map each criterion in `group` to its level in `cell`, or None when the cell is n/a.

    Levels are `GAP`, `PARTIAL`, `?` (unscored) or `PASS` (listed in no segment). A bare `?`
    expands to every criterion in the group (QUALITY.md 3.2). Raises CellError on a malformed cell.
    """
    if cell is None or cell == "n/a":
        return None
    gaps, partials, unknowns = c.parse_cell(cell, group)
    levels = {}
    for crit in c.GROUP_CRITERIA[group]:
        if crit in gaps:
            levels[crit] = "GAP"
        elif crit in partials:
            levels[crit] = "PARTIAL"
        elif crit in unknowns:
            levels[crit] = "?"
        else:
            levels[crit] = "PASS"
    return levels


def serialize_cell(levels, group):
    """Render per-criterion levels back to a QUALITY.md 3.2 cell string.

    All PASS is `P`; a whole group unscored is a bare `?`; otherwise GAP ids, then PARTIAL ids,
    then `?` ids, each segment listing its criteria in group order.
    """
    criteria = c.GROUP_CRITERIA[group]
    gaps = [k for k in criteria if levels[k] == "GAP"]
    partials = [k for k in criteria if levels[k] == "PARTIAL"]
    unknowns = [k for k in criteria if levels[k] == "?"]
    if not gaps and not partials and not unknowns:
        return "P"
    if not gaps and not partials and len(unknowns) == len(criteria):
        return "?"
    segs = []
    if gaps:
        segs.append("GAP(" + ",".join(gaps) + ")")
    if partials:
        segs.append("PARTIAL(" + ",".join(partials) + ")")
    if unknowns:
        segs.append("?(" + ",".join(unknowns) + ")")
    return " ".join(segs)


def merge_group(group, fresh_cell, old_cell):
    """One merged group cell: the mechanical lead from `fresh_cell`, judgment from `old_cell`.

    `fresh_cell` is this run's computed cell (the lead is authoritative); `old_cell` is the recorded
    cell (None for a guide with no prior row). A structural n/a from the tree wins outright. A
    judgment criterion takes its recorded level, or the fresh default (`?`) when no row is recorded.
    """
    if fresh_cell == "n/a":
        return "n/a"
    fresh_levels = cell_levels(fresh_cell, group)
    try:
        old_levels = cell_levels(old_cell, group)
    except c.CellError:
        old_levels = None
    leads = MECH_LEADS.get(group, set())
    merged = {}
    for crit in c.GROUP_CRITERIA[group]:
        if crit in leads or old_levels is None:
            merged[crit] = fresh_levels[crit]
        else:
            merged[crit] = old_levels[crit]
    return serialize_cell(merged, group)


def merge_cells(fresh_cells, old_cells):
    """Merge the ten fresh group cells with the recorded ones (old_cells may be None)."""
    return {g: merge_group(g, fresh_cells[g], old_cells[g] if old_cells else None)
            for g in c.GROUPS}


def load_existing(path):
    """Read the current matrix into {guide: {"cells": {group: cell}, "meta": {...}}}.

    Returns {} when the file is absent. Rows that do not have the expected column count are skipped,
    so a partly written or malformed file degrades to a rebuild of the affected rows, not a crash.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return {}
    out = {}
    for line in text.split("\n"):
        if not line or line.startswith("#"):
            continue
        fields = line.split("\t")
        if len(fields) != c.COLUMNS:
            continue
        guide = fields[0]
        cells = {g: fields[2 + i] for i, g in enumerate(c.GROUPS)}
        out[guide] = {"cells": cells,
                      "meta": {"scored_on": fields[14], "scored_by": fields[15]}}
    return out


def load_ledger_extras(path):
    """Hand-entered ledger rows (basis other than `computed`), to carry forward past the rebuild."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return []
    extras = []
    for line in text.split("\n"):
        if not line or line.startswith("#"):
            continue
        fields = line.split("\t")
        if len(fields) >= 11 and fields[10] != "computed":
            extras.append(line)
    return extras


LEDGER_FINDING = {
    "M1": "deferred-work entries and waivers without a reason across the five baseline and allow files",
    "D3": "Sources item month(s) out of step with the heading month",
    "F1": "the Verify declaration sits on the Verify H2",
    "G1": "a sentence of 80+ characters repeats more than twice",
}
LEDGER_FIX = {
    "M1": "finish the deferred work and remove its entry, or give each waiver its reason",
    "D3": "add the Sources convention sentence on its own line directly under the heading",
    "F1": "move the declaration to the Verify H2's first paragraph or its H3 children",
    "G1": "state the shared limitation once at the top of Verify and reference it",
}
# A D3 GAP is an item dated earlier than the heading, which the convention sentence cannot settle.
LEDGER_FIX_D3_GAP = "date no Sources item earlier than the heading month"


def build(rebuild=False):
    enrolled = c.enrolled_guides()
    existing = {} if rebuild else load_existing(TSV)
    ledger_extras = [] if rebuild else load_ledger_extras(LEDGER)
    rows, ledger = [], []
    for guide in sorted(enrolled):
        # Bytes decoded as they are, so a CR reaches d3() and a near-miss line ending stays one;
        # F1 and G1 split with splitlines(), which ends a line at CR, LF or CRLF either way.
        text = (ROOT / guide).read_bytes().decode("utf-8")
        # d3() finds the Sources heading with re.M, whose ^ follows LF only, so a guide whose lines
        # end in a bare CR would score D3 as n/a; refuse it rather than score it.
        if re.search(r"\r(?!\n)", text):
            raise SystemExit(f"{guide}: a carriage return not followed by a line feed; "
                             "use LF or CRLF line endings")
        fresh_cells, facts = cells_for(guide, text)
        old = existing.get(guide)
        merged = merge_cells(fresh_cells, old["cells"] if old else None)
        parsed = {g: c.parse_cell(merged[g], g) for g in c.GROUPS}
        verdict = c.compute_verdict(parsed)
        body = c.recorded_digest(guide)
        scored_on = old["meta"]["scored_on"] if old else SCORED_ON
        scored_by = old["meta"]["scored_by"] if old else SCORED_BY
        rows.append("\t".join([guide, gtype(guide), *[merged[g] for g in c.GROUPS],
                               verdict, body, scored_on, scored_by, "current"]))
        for crit in ("M1", "D3", "F1", "G1"):
            if crit not in facts:
                continue
            level, a, b = facts[crit]
            if crit == "M1":
                detail = f"{a} {LEDGER_FINDING[crit]}"
            elif crit == "D3":
                detail = (f"{a} item(s) dated earlier than the heading"
                          if level == "GAP" else f"{b} item(s) dated later than the heading; "
                          "meaning unstated")
            elif crit == "G1":
                detail = f"{a} sentence(s) repeated, max {b} times"
            else:
                detail = LEDGER_FINDING[crit]
            high = "yes" if crit in c.HIGH and level == "GAP" else "no"
            fix = LEDGER_FIX_D3_GAP if crit == "D3" and level == "GAP" else LEDGER_FIX[crit]
            ledger.append("\t".join([guide, crit, level, high, "", detail,
                                     fix, "", SCORED_ON, "", "computed"]))
    tsv = "\n".join([c.HEADER1, c.HEADER2, *rows]) + "\n"
    ledger_header = ("# gqs\t1.0 ledger (advisory)\n# columns: guide\tcriterion\tlevel\t"
                     "high_class\tlines\tfinding\tfix\ttodo_row\topened\tclosed_by_pr\tbasis")
    ledger_tsv = "\n".join([ledger_header, *ledger, *ledger_extras]) + "\n"
    return tsv, ledger_tsv


def main():
    args = sys.argv[1:]
    tsv, ledger_tsv = build(rebuild="--rebuild" in args)
    if "--stdout" in args:
        sys.stdout.write(tsv)
        return 0
    TSV.write_text(tsv, encoding="utf-8")
    LEDGER.write_text(ledger_tsv, encoding="utf-8")
    rows = tsv.count("\n") - 2
    print(f"wrote {TSV} ({rows} rows) and {LEDGER} ({ledger_tsv.count(chr(10)) - 2} ledger rows)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
