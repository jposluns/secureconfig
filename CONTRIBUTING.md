# Contributing

Suggestions and guides are welcome. Open a GitHub issue describing the tool or control, or send a pull request; reaching Jeff any other way also works. To request a guide for a specific application that has no guide yet, add a file to the [requests/](requests/README.md) directory per its template, one application per pull request.

## Scope

This repository covers deployment exposure: TLS, authentication, MFA, secret handling, and network exposure for services that AI-assisted projects commonly run. General application security (injection, deserialization, business logic) is out of scope; the guides point to OWASP resources for that, and the [OWASP Top 10 for LLM Applications](https://genai.owasp.org/llm-top-10/) covers LLM-specific application risks such as prompt injection.

## What a guide needs

These nine rules are the floor every guide clears to ship; the full standard a guide is scored against, and driven toward, is the Guide Quality Standard, [QUALITY.md](QUALITY.md), whose scored matrix is [tools/guide_quality.tsv](tools/guide_quality.tsv).

1. **Verified syntax.** Every configuration line, flag, or variable name must come from the vendor's documentation, with that page linked in a "Sources (checked <month year>)" section. Directly under that heading, on a line of its own with one blank line before and after, the section carries the convention sentence that `tools/gen_guide_quality.py` holds as `SOURCES_CONVENTION` (corpus rule O3), copied byte for byte and ahead of any other text in the section. The convention sentence states what the heading month means, so a later item month is read as that item's own recheck. Version-dependent syntax carries a version note; anything time-sensitive (pricing, tiers, defaults that shift) is flagged with "at the time of writing" and a pointer to the source. For whether a control exists at all, the authority is the vendor's reference or CLI documentation, not a quickstart or a quick tour: absence from an introductory page is not evidence that the tool lacks the control. Text Embeddings Inference was first recorded here as having no documented inbound authentication, read off its quick tour, while its CLI reference documents `--api-key`, an `API_KEY` environment variable, and a second listener on `--prometheus-port`.
2. **The standard structure.** Short risk statement, numbered setup steps (bind privately, TLS, authentication, MFA where viable), a Verify section with runnable checks, and Sources. Catalogue guides that cover several tools in one file (for example `admin-uis.md`, `model-servers.md`, `devops-uis.md`) use one section per tool instead of numbered steps, and `common-mistakes.md` is a checklist that links to the fixes rather than carrying its own Verify and Sources. Match the tone of the existing guides: direct, generic placeholders (`example.com`, `203.0.113.10`), no screenshots. Subdomains of `example.com` (such as `app.example.com` or `db.example.com`) and hostnames under `.internal` are fine as placeholders, as are loopback and RFC 1918 addresses when the configuration needs them. `example.net` and `example.org` are reserved by RFC 2606 alongside `example.com` and are equally acceptable. A Verify probe never targets these reserved names, because each resolves to a host the reader does not run: the probe takes the reader's host on a guarded `set --` line, as in `go.md`'s Verify block. `tools/check_guard_conventions.py`, which `tools/run_all_checks.sh` runs, reports a Verify probe aimed at one of these names, in a shell fence or in an inline Verify command in a guide that the C3 inline scan covers (a guide listed in `tools/version_basis_guides.txt`), as C4-EXAMPLE-HOST, and a general `guard-conventions: allow` waiver does not exempt it. Prose uses Oxford English with `-ize` spellings where both forms are valid, so `authorize` and `randomized` rather than `authorise` and `randomised`, while `analyse` and `paralyse` keep their `-se` because Oxford does. Quoted vendor text is never respelled.
3. **Honesty over coverage.** Where a tool has no native control (no auth, no TLS, no MFA), the guide says so plainly and gives the fronting-layer pattern instead of inventing options.
4. **Working links.** A weekly workflow checks every link; run your additions through it mentally: cite canonical documentation pages, not blog posts. A vendor's own announcement or lifecycle notice (for example a Let's Encrypt or Kubernetes project post) counts as canonical documentation when it is the authoritative statement of a change.
5. **Verify steps must discriminate, and every line must be traced.** Before a guide ships, each configuration line is checked against the vendor page it cites, opened while authoring rather than recalled from memory, and each Verify step is run against the *exposed* state as well as the fixed one. Every fenced command block in a Verify section explicitly declares **DEMONSTRATED:** or **REASONED:** with its scope and provenance. For this convention every fenced block counts, including configuration, SQL, payload and untagged blocks. DEMONSTRATED means the stated check ran against both the exposed and fixed states and records the observations. Where standing the exposed state up is impractical, because the project is deprecated or its exposure needs infrastructure the author does not have, the step may instead be REASONED from the vendor's documented behaviour under the allowance below. An unmarked block is incomplete and claims neither status. If only part was demonstrated, split the block or mark the whole block REASONED while recording which parts ran. Attach the declaration in a standalone leading comment inside the fence (`#` for shell/Python, `--` for SQL), at the start of the immediately preceding or following prose paragraph, or in its enclosing heading as `(REASONED: scope and provenance)` or `: DEMONSTRATED: scope and provenance`. Status spelling is case-insensitive; uppercase is preferred. A heading declaration covers units until the next heading; an unmarked child heading ends it, and the ancestor declaration does not resume. A paragraph between two fences must identify its target with `preceding block;` or `following block;` immediately after the declaration's colon; without that direction it marks neither block. Narrative mentions, command strings and HTML comments are not declarations, and conflicting declarations fail. The same convention applies to Verification checklist and Quick checks. Verify fences or headings inside unsupported containers, including compact nested lists, lists inside blockquotes and headings inside lists or blockquotes, fail with an unsupported-container finding. Every list item, table body row and prose paragraph in a Verify section is also a unit that must declare **DEMONSTRATED:** or **REASONED:** with scope and provenance. All prose counts, including introductions and evidence narration. `tools/check_verify_marking.py --strict` checks declarations and attachment with fingerprinted exemptions in `tools/verify_marking_baseline.txt`. The ratchet rejects new, changed or excess unmarked occurrences and stale entries; remove an exemption when its unit is marked or removed, or reduce its count when fewer occurrences remain. Baseline growth requires deliberate maintainer review; `--seed-baseline` refuses to overwrite a baseline that already has entries. The gate checks that provenance text exists, not that the demonstration occurred or the reasoned allowance is justified. The allowance is narrow, and marking a step "reasoned" is not a way to skip work: the step must still name the specific prerequisite that was unavailable, give the concrete request or command, state the expected exposed and fixed outcomes, and cite the vendor passage that distinguishes them. Every locally feasible part is still run, because missing infrastructure never waives the shell, placeholder, argument and configuration-parsing checks. Standing a service up is not impractical merely because it runs in a container, nor because a runtime, binaries, or access are currently absent where an available, authorized environment could obtain them and reproduce the exposed state; in that case the stand-up is required. Where no available, authorized environment can reproduce the exposed state, that counts as infrastructure the author does not have, and the step may be reasoned on the same terms as any other unavailable prerequisite. A reasoned step records that nobody has yet observed the behaviour in its shipped form, and any earlier-form run it rests on; it never converts an unknown into a verified result. Name the missing capability at the step, in the words that make it checkable ("no container runtime in the authoring environment"). REASONED is an accepted end state when labelled with its scope and what it rests on, using the Verify-marking vocabulary above; no demonstration backlog row is required. A guide whose every Verify step is reasoned has not been demonstrated at all, and it may ship only when each step qualifies under the impracticality allowance above and is marked as that allowance requires; the guide is recorded as not yet demonstrated and is never presented as verified. A check that passes while the service is still reachable is worse than no check at all, because it certifies the exposure. A review brief for a demonstrated step states the exposed run, the fixed run and what each observed, so the reviewer checks the pair rather than infers it. Adding a Verify run means rereading the guide's run-provenance sentence (the one saying what was run, and on what), which otherwise goes stale. `tools/check_guide_shape.py` enforces the structural half of this rule (that a Verify section exists, and that Sources is dated and cites something) and it cannot enforce the rest; tracing each line and proving each check discriminates stay with the author and the reviewer. `README.md` is held to the same contract, with its citations kept in `README.sources.md` so the front page stays readable.

   The Verify-marking gate also rejects Setext headings throughout guides; use ATX
   headings even though the guide-shape gate recognizes Setext. HTML blocks of
   CommonMark types 1 to 7 are quarantined: heading and fence candidates inside
   are unsupported and cannot open or close Verify sections. Lazy paragraph lines
   retain list ownership so a later nested heading is still rejected. Every HTML
   comment opener outside a fence or a matched backtick code span is unsupported,
   including mid-paragraph comments and indented code samples. Code spans may
   cross lines within a paragraph. These syntax findings are separate from the
   declaration requirements for fences, list items, table rows and prose. Blockquotes,
   indented code and raw HTML in Verify sections are unsupported.

   Each ordered or unordered list item is one unit, including all directly owned
   paragraphs and wrapped lines. Put its declaration at the beginning of its first
   directly owned paragraph, after the list marker; a later paragraph does not mark
   the item. Each nested item is separate. A parent item's declaration does not mark
   nested items, enclosed table rows or fences; fence attachment rules still apply.

   Each table body row is one unit. Put its declaration at the beginning of any cell,
   with provenance in that cell, covering the whole row. Table headers and delimiter
   rows are structural; headers label columns, and substantive checks belong in body
   rows. Escape literal pipes, including inside code spans, as `\|`. Table cells do
   not continue across lines; a following paragraph is separate.

   Each paragraph outside list items, table cells and code blocks is one prose unit,
   including soft wrapping and hard line breaks; a blank line or intervening block
   ends it. Put its declaration at the paragraph's beginning. Adjacent prose does
   not inherit it. A directional declaration paragraph marks itself and its target
   fence, not neighbouring units; `preceding block;` and `following block;` are not
   valid item or row declarations. Every unit kind may instead use the applicable
   heading declaration. Declaration markers must be plain text, optionally in the
   supported emphasis spellings. Markers in code spans, link text or destinations,
   image alt text, HTML or autolinks do not count, and conflicting declarations fail.

   Fingerprints for these new unit kinds include the exact source, heading ancestry,
   ancestor items' first directly owned paragraphs and, for table rows, the header
   and delimiter. A list item's source includes its nested content, so editing a
   child can invalidate an unmarked parent's exemption. Line numbers are not identity;
   update affected exemptions together. Normal checks never refresh the baseline.

   The parser, markdown-it-py, and its runtime dependency are pinned with hashes in
   `tools/requirements-gates.txt`, using the CommonMark preset with tables enabled.
   CI installs the pin and fails on any missing or mismatched version. Without the
   pin, `tools/run_all_checks.sh` stops with status 2 before any other gate runs,
   in one line that names the interpreter, the version it found and the fix. Run
   on its own without the pinned version, `tools/check_verify_marking.py` prints
   one advisory SKIP for the unit checks and still runs the fence checks, but it
   then reports a finding for each guide whose intro recognition needs the parser
   and exits 1, so on this tree it passes only with the pinned parser installed.
   The legacy fence scanner and its baseline are independent of the
   parser, including heading and adjacent-prose declarations. With the pin present,
   a separate unit layer parses each guide once and derives section selection,
   heading propagation and declarations from those tokens. A canonical Verify title
   followed by a colon or parenthesized suffix stays selected even when its suffix
   is opaque or invalid. Parser validation may add fence findings but never changes
   the legacy fence results. Both views normalize heading whitespace and closing
   hashes. Differences in Verify root spans or fence spans fail structurally and
   cannot be baselined. Every parser-selected fence must close explicitly.
   A declaration's scope and provenance must contain at least one Unicode letter or
   digit in plain inline text. Whitespace, including non-breaking and other Unicode
   spaces, punctuation alone, emphasis markers and opaque tokens (code spans, links,
   images, HTML and autolinks) do not count. The unit layer enforces this at every
   declaration site: headings and inherited heading declarations, list items, table
   rows, paragraphs, directional prose and fence declarations. With the pinned
   parser present, it also re-validates leading fence comments, including shell and
   SQL comments. Without the pin, fence provenance receives only the legacy check;
   CI requires the parser. The version-basis Sources check uses the same pin.

6. **Angle-bracket placeholders in a shell block, which no gate reliably catches.** `<public-ip>`, `<service-user>` and `<user@host>` read as placeholders and run as redirections: `curl -s http://<public-ip>:11434/api/tags` is a read from a file called `public-ip` and a write to one called `:11434/api/tags`, and it fails in whatever way the surrounding command fails, quietly only because `-s` is quiet. Use a house placeholder instead: a reserved address such as `203.0.113.10`, or `REPLACE_WITH_A_NAME` for a value the reader supplies. Which of the two depends on what failing to substitute looks like. A reserved address is usually right in a configuration value or an illustration, though not always: an unreplaced SAN generates a valid certificate for the wrong address, so judge each case on whether leaving the placeholder produces a result the reader would read as success. It is wrong in a Verify probe whose pass is "nothing answered": an unreplaced `203.0.113.10` times out exactly like a blocked port, so the check passes for the wrong reason. Those take `REPLACE_WITH_A_NAME`, and the check must REJECT the unsubstituted value locally rather than rely on it failing to resolve. Resolution is not a guarantee: a wildcard resolver answers anything, an `http_proxy` in the environment makes the target's name irrelevant, and a local socket error produces the same exit code as a remote refusal. Guard it in the block, and put the command INSIDE the guard so it cannot run unsubstituted; a guard that only prints a warning and then runs the command anyway leaves the original false pass intact. Carry the value in the shell's positional parameters inside a subshell rather than in a named variable, and handle the empty case for a reader who pastes only part of the block. A named variable belongs to the reader's environment as much as to the block: five successive guard designs were beaten in turn by a prefix-only pattern, a partial paste, `set -u`, a placeholder embedded in a longer value, and finally a `readonly` variable already set in the reader's shell, which makes the block's own assignment fail while the probe runs on the inherited value. Positional parameters close the attribute and inheritance bypasses together, because they cannot be made `readonly`, cannot carry `declare -i` or `declare -l`, and are never inherited from the environment. They do not close the partial paste, and on that one case they are worse than the variable they replaced: an omitted assignment left a variable unset and the guard caught it, whereas an omitted `set --` line leaves the caller's own arguments in place and the guard reads those instead. The partial paste is narrowed by two checks together, and it is worth being exact about what they do and do not reach. The block's `set --` line opens with a fixed marker, and the guard lines below it check that marker and then count the values. A fragment that keeps those guard lines but omits or shortens the `set --` line is caught by them; a fragment pasted from below the guard lines is unguarded, as any paste that starts past a guard would be, so the protection is in pasting whole blocks, not in the guard reaching code that precedes it. Measured: a marker alone lets a short assignment crash on an unset positional under `set -u` instead of printing the guard message, and a count alone is passed by any shell holding the expected number of plausible values. Quote the count as `"$#"`. Unquoted it is a bypass and not a nuisance: a reader whose `IFS` contains a digit that ends the count has that expansion split apart, so under `IFS=0` a block requiring one value accepts ten, the test reads `1 -eq 1`, and the command runs. Give every probe `-g` as well, because curl expands `[...]` and `{...}` in a URL whatever the shell did with the quotes. Neither reaches the last case: a shell that already holds the marker AND the right number of values is indistinguishable, from inside the block, from the block having set them. That case is irreducible in a pasted fragment, and this is the fifth successive design in this lineage, so the rule to draw is the one about claims rather than about shells. State per-case what a guard was measured to catch, never an aggregate that it closes a class. Two assumptions remain, and a guide should not pretend otherwise: the block needs a shell whose builtins are the real ones, since a reader who has shadowed `set` or `[` with a function or alias defeats every guard at once, and a value containing a literal apostrophe cannot simply be dropped inside the quotes. Single-quote the placeholder on the `set --` line, and say in the guide that the reader substitutes inside the quotes. A guard cannot help with what happens before it runs: an unquoted substitution site is evaluated by the shell as it parses the line, so a pasted URL containing `&` backgrounds the `set --` itself and leaves the parameters empty while the remainder of the line runs as its own command, and one containing `$(...)` or a backtick simply executes. That is a sixth way past a guard that the first five fixes do not touch, because it lands before the guard exists:

   ```bash
   (                                       # a subshell, so your own script arguments are untouched
     set -- PASTE_WHOLE_BLOCK 'REPLACE_WITH_YOUR_PUBLIC_IP'
     [ "${1-}" = PASTE_WHOLE_BLOCK ] || { echo "paste the whole block, including its set -- line; not probing"; exit 2; }
     shift
     [ "$#" -eq 1 ] || { echo "the set -- line needs exactly 1 value; not probing"; exit 2; }
     case "$1" in
       *REPLACE_WITH_*|*YOUR_PUBLIC_IP*|"") echo "substitute your own address on the set -- line above; not probing"; exit 2 ;;
       *) curl -q -g -s -o /dev/null --noproxy '*' --connect-timeout 5 --max-time 20 \
            -w 'http=%{http_code} exit=%{exitcode} err=%{errormsg}\n' "http://$1:3000/" ;;
     esac
   )
   ```

   The subshell also contains `exit 2`, so a guard may end the block early at the cost of a subshell rather than the reader's interactive session; the same `exit 2` pasted at top level would close that session, so keep the parentheses when adapting the shape. A guard refusal exits non-zero, with status 2, so a refused block never reads as success to a caller that checks its status. A guard refusal is the failure of a check the block makes before relying on something, such as that a required tool is present, that a file the reader supplied is readable or that the reader's shell state can be cleared, where the failure reflects the reader's setup. The failure of an operation the block attempts after its checks passed is status 3 instead, so a file that passes `test -r` but then fails to read exits 3, and so does a tool that is present but fails when run. A missing required tool, an unreadable file the reader supplied and a reader who declines a confirmation prompt therefore each exit 2, as does a shell-state failure after the guards, such as an `unset` or `export` that fails or a username that does not match after the export, in line with rule 7's clear-or-refuse guards. A hidden-prompt `read` that fails, because there is no terminal, the input has ended or the read timed out, exits 3, while an empty or placeholder value after a successful read is refused with status 2, as rule 7 refuses an empty value. A block that runs reports its result in its exit status as well as in its text: 0 for a pass, or for an observation the block cannot classify and says so; 1 for a finding; 3 for a failed or inconclusive check, including a failed positive control and the failure of an operation the block attempts in the reader's own environment, such as a `mktemp` that fails. Status 2 stays reserved for a guard refusal, so a caller can tell the four statuses apart with `case $?`. A block with several probes, or with cleanup to run, records the status as it goes and exits once after its cleanup, and a finding outranks an inconclusive result when both occur. The block whose status this rule governs is the fence the reader pastes, not each `( ... )` subshell in it, since a pasted fence's status is only that of its last command. A fence that holds several subshells either feeds their classified outcomes into one status that its last line exits with, or is split into separate fences with their own statuses, and the guide's author chooses per fence and says why. `exit` is safe inside a `( ... )` subshell of the block, where it ends only the subshell; an arm at top level moves into a subshell first, because the same `exit` pasted at top level would close the reader's interactive session. Some existing blocks predate this convention, and their result arms may still end with status 0, or with 1 or 2 for an inconclusive result; until they are brought in line, read a block's printed result as well as its status. Add `--noproxy '*'` to any probe described as direct, since an `http_proxy` in the environment otherwise produces the documented pass without the address mattering, and report `err=%{errormsg}` alongside `exit=%{exitcode}` (both added in curl 7.75.0) so the reader judges the error text rather than a bare number, which certifies nothing about the remote state. Some shapes do trip an existing check, by accident rather than design: shellcheck reports SC2217 or SC2261 for a few of them, and `check_prose_conventions.py` catches a bracketed host outside the house placeholder set. That is not coverage, and three shapes are recorded as passing in `tools/test_shell_blocks.py`. Treat it as a review obligation: five successive rules were written to catch it and all five were beaten by legal shell a guide could plausibly carry, the last by an ordinary `sed` substitution, so the gate that tried was removed rather than left producing false alarms. The docstring of `tools/check_shell_blocks.py` records what each attempt lost to.

   Every Verify block assumes a fresh shell. A variable already set in the reader's shell can carry an attribute that the block's own assignment does not clear: a `readonly` attribute makes that assignment fail, which can abort the block's subshell, and an integer attribute (`declare -i`) evaluates the assigned text arithmetically, so a field can be mis-assigned without any error. Start an interactive shell with `bash --norc --noprofile -i`, which skips the profile and bashrc files; a variable it inherits through the environment arrives as an exported value without a readonly or integer attribute. If POSIX mode is inherited through `POSIXLY_CORRECT` or `SHELLOPTS`, that shell still expands the value of `ENV` and reads the file the result names, and because the expansion includes command substitution, the value itself can run commands (measured in bash 5.3.9: an `ENV` value holding a command substitution ran that command, and the shell then read the file the expanded value named). That shell still imports exported functions, and any shell options exported through `SHELLOPTS` or `BASHOPTS`, such as errexit, allexport or xtrace, are still turned on in it. It does not remove the other interception that rule 7 describes either, so blocks under rule 7 still say at each block that they assume a clean shell. The assumption is stated once for every guide, in the introduction to the README's verification checklist, rather than by a guard on each variable; a block that names the variables its check relies on, as the API-server check in `kubernetes.md` does, also says to run it in a fresh shell.

7. **Credentials go on stdin, never in curl's argv.** A password, token, API key, service-token secret, or a presigned URL passed on the command line (`-u user:PASSWORD`, `-H "Authorization: Bearer TOKEN"`, a signed `"$URL"` operand) is readable through `ps` and `/proc/<pid>/cmdline` to local observers while it is there, including before curl scrubs supported arguments on some platforms, and single-quoting does not change that: quoting stops the shell interpreting the value, but the value still lands in argv once expanded. Feed the secret to curl on stdin. For a header, pipe the built line to `--header @-` (`printf 'Authorization: Bearer %s\n' "$1" | curl ... --header @-`); for basic auth, a request body, or a signed URL, pipe a curl config file to `--config -` (`printf 'user = "admin:%s"\n' "$1" | curl ... --config -`, and `data-binary = "..."` or `url = "..."` for the other two). Because a config value is double-quoted, escape a backslash and then a double quote in the substituted value (`set -- "${1//\\/\\\\}"` then `set -- "${1//\"/\\\"}"`) and reject a control character in the guard, so a pasted newline cannot inject a second directive or header. Every block that brings a secret into its subshell, on a `set --` line (including a later one that captures a command substitution) or through the `read` exception below, clears inherited traps first, with `trap - DEBUG RETURN ERR`, because a DEBUG or RETURN trap under `set -T`, or an ERR trap under `set -E`, inherited from the reader's shell runs inside the subshell and can read the positional parameters or the variable. A secret already in the reader's own shell environment gains nothing from this; prompt for it instead, as below. Keep the secret in the subshell's positional parameters and the builtin `printf`, never export it, and do not copy it into a named variable (rule 6), with one exception. `read` cannot write to the positional parameters, so a secret prompted with `read -r -s` may land in a single variable local to the block's subshell. Five conditions apply. First, the guard `set +x +a +e` turns tracing, allexport and errexit off before the read and before any command whose failure could trigger an inherited errexit. Bash's errexit ignores a failure in some positions, such as an `if`, `while` or `until` condition, a command negated with `!`, or a command before the final `&&` or `||` of a list, but not in the last command of such a list (`bash -e -c 'true && false; echo reached'` prints nothing), so in practice the guard is the subshell's second line, straight after `trap - DEBUG RETURN ERR`, which cannot fail. Under an inherited `set -a`, `read` would give the variable the export attribute; under an inherited `set -e`, as in a script or `bash -e`, the first check that fails as expected, such as a clean `grep` or a refused anonymous probe, ends the subshell silently and skips every check after it, so a partial run reads as a finished one (measured in bash 5.3.9: under `bash -e`, `set +x +a` followed by a clean `grep` printed nothing and exited 1, and `set +x +a +e` printed the result and went on). Tracing and allexport must still be off when the read runs, but errexit need not be: a block whose correctness needs errexit may turn it back on after the guard, on its own line (`set -eC` in the create-once key writers; `chat-uis.md`'s `read` then runs under it), so that errexit is the block's stated choice and not the reader's shell's, and it then handles every expected nonzero status explicitly. The guard governs the subshell only. The status the subshell ends with, from an explicit `exit` or from its last command, becomes the status of the subshell command in the calling shell: a nonzero status stops a caller that runs under `set -e` only where errexit applies to that command, and not, for example, in an `if` condition or before a `&&`, while a zero status, as from `(set +e; exit 0)`, leaves the caller running. Second, the variable is cleared first with `unset -n` and then `unset -v`, and the block fails closed if either fails, because a readonly or nameref'd name can come from the reader's shell and a plain `unset -v` on a nameref clears its target instead. Third, the variable is never exported. Fourth, the block refuses a readonly `IFS` before the read, with `{ unset -n IFS; } 2>/dev/null || { echo '...; not probing'; exit 2; }`, because `IFS= read` still reads under a readonly `IFS` and can strip or alter the secret; the same `unset -n` removes an `IFS` nameref. Fifth, before the read, the subshell runs `trap - DEBUG RETURN ERR` to clear inherited DEBUG, RETURN and ERR traps, as every block that brings a secret into its subshell must. `search-engines.md`'s paired block is the model. Say at each block that uses this exception to paste the secret alone at its hidden prompt: `read -r` takes only the first line of a paste, so every later line goes to the block's next prompt or to the reader's shell, which runs it. A secret the reader already holds in an environment variable is not covered by this exception; prompt for it instead. This closes the argv channel only: it does not hide a secret typed into the pasted text or the `set --` line from shell history, and it does not hide the secret from `set -x` tracing or the account owner's own view of the process, so say as much and do not sell it as complete secret protection. The guards also assume a calling shell that has not been altered to intercept the block. For example, an inherited DEBUG trap still runs once before the `trap -` line and, under an inherited `shopt -s extdebug`, can skip it; an inherited function named like a command the block calls, or an alias on a word the block uses in command position (reserved words such as `if` included) when the block is pasted into an interactive shell, runs inside the subshell and can read the secret; a `command_not_found_handle` function runs, and can read the secret, when a command the block calls is missing; and a `hash -p` entry or a builtin disabled with `enable -n` can redirect a command. These are examples, not a complete list. No command typed into such a shell reliably escapes it: `bash --norc` still imports exported functions, and even `command env -i HOME="$HOME" PATH="$PATH" TERM="$TERM" bash --norc --noprofile` can be taken over by a `hash -p` entry for `env` or a redefined `command`. Run such blocks in a shell you started fresh and whose startup files you trust, and say at each block that it assumes a clean shell. A second exception, to the stdin rule rather than to the named-variable one, covers a tool that takes a secret through its environment and offers no stdin input for it, as `nomad` takes `NOMAD_TOKEN` (checked at v2.0.7) and `surreal start` takes `SURREAL_PASS` (checked at v3.2.4). The tool may have other inputs outside argv, such as a file; the rule does not prefer them. Stdin is required where the tool offers it, as above. Pass the secret as a one-command prefix assignment (`NOMAD_TOKEN="$1" nomad ...`), with the value taken from the positional parameters or the `read` exception's variable as above, and never `export` it. The prefix form requires a guard. Before the prefix assignment, and before the `read` if the secret is read into that same name, the block clears the name in its subshell with `unset -n` and then `unset -v`, and fails closed if either fails, as the `read` exception's guard does: `{ unset -n NOMAD_TOKEN && unset -v NOMAD_TOKEN; } 2>/dev/null || { echo 'cannot clear NOMAD_TOKEN in this shell; not probing'; exit 2; }`. Without the guard, a name that is readonly in the reader's shell defeats the assignment: bash reports `readonly variable` and still runs the command, which receives any value the reader's shell exported under that name, so the tool can silently use the reader's own credential. This moves the secret out of argv, not out of reach. The value can remain readable through `/proc/<pid>/environ` by the same user and by root while the tool, or any process that inherited it, runs; unsetting the variable alone does not remove it there, though overwriting that memory or replacing the environment, as an `exec` does, can. Treat the secret as exposed for as long as the tool or any process that inherited it runs, which for a server such as `surreal start` is its whole lifetime. Say as much in the guide. A third exception, to the argv rule itself, covers a tool that has no input for the secret outside argv, as `turnutils_uclient` takes the TURN password only as `-w` (checked at coturn 4.18.0). It never covers curl, which always offers stdin, and it relaxes neither the stdin rule nor the second exception: where the tool offers stdin, use it; where it offers no stdin but does offer the environment, a file, an argument file or a prompt of its own, use one of those (the environment under the second exception, which prefers none of them); this exception applies only where none of those exists. The guide carries the burden of proof. It cites, at a pinned tag or commit, the vendor source that takes the secret from argv, and states that the tool has no stdin, environment, file, argument-file or prompt input for that secret, from a trace of the secret's input paths across every source file the tool's own build target compiles (listed from its build file), not only the file that parses its options, or of every write to the buffer that holds the secret together with every read or use of the credential; the libraries it links are in scope only where that trace leads into them. A vendor page's silence is not that evidence (rule 1), and neither is a search that is not reported: say what was traced and at what tag. Where a different tool performs the same check and takes the secret outside argv, prefer it, and say which alternatives were considered. The block cannot remove this exposure; it can only keep the secret out of the pasted text, shell history and the terminal. Prompt for the secret under the `read` exception's five conditions, refuse an empty value or a control character before the tool runs, and pass the variable as one quoted word (`-w "$pw"`), never typed into the pasted text. That keeps the secret out of shell history, the terminal's scrollback and the block's `set --` line, and nothing more. Say at the block that the secret is in the tool's argv for the whole of the process's lifetime, readable through `ps` and `/proc/<pid>/cmdline` by other local accounts as well as by the same account and root; where the tool overwrites its own arguments, that they stay readable until the overwrite runs; and that command-line auditing on the host can record the value beyond that. Say to run it only when two conditions both hold. First, the credential is throwaway or short-lived: created for the check with no more access than it needs, used nowhere else, and revoked or expired afterwards; a reusable production credential never qualifies. Second, the host has no local account, beyond the reader's own and root, that is not trusted with the credential. A long-lived secret from which credentials are derived, such as the TURN REST API shared secret that `turnutils_uclient` takes as `-W`, never qualifies: derive a short-lived credential without placing the long-lived secret in any command's argv, and pass only that. A deliberate NON-secret in a probe (a dummy bad key, or a known-wrong password whose whole point is to be refused) is not a credential: leave it in argv and mark the line `# guard-conventions: allow <reason>` so the gate does not flag it. In a Verify inline code span, put the standalone code span `guard-conventions: allow <C3-code> <reason>` on the line immediately before instead; it waives that one C3 code on that line only. `tools/check_guard_conventions.py` enforces this as checks C3-USER-ARGV, C3-HEADER-ARGV, C3-BODY-ARGV and C3-URL-ARGV for curl, and C3-TOOL-ARGV for the non-curl tool and argument allowlist in `_tool_credential_flags`, over every fenced shell block in every guide, and over every command-like inline code span in the Verify sections of the guides enrolled in `tools/version_basis_guides.txt`; it recognizes the `@-` and `--config -` stdin forms. It is a bounded lexical scan with disclosed blind spots, not a full curl parser: a credential in a shell variable or command substitution, a curl reached through a variable, alias, or `eval`, and an opaque `--cookie`/`--netrc` secret are known false negatives that rule 5's tracing obligation still covers. The non-curl check flags literals, placeholders and expansions in known credential arguments, while accepting documented prompt, file and stdin forms. It shares the command parser and preceding-line waiver mechanism, and inherits their disclosed limits. It does not validate the prefix-assignment exception or the justification for an argv waiver: whether an environment-borne secret is prefixed to one command or exported, whether the guard precedes the assignment, and whether an argv-only tool's pinned citation, disclosure and conditions are in the guide, are all left to rule 5's tracing.

8. **A validator's character set is spelled out, never written as a range.** Outside the C locale, GNU grep, GNU sed and bash `[[ =~ ]]` let a bracket range such as `[A-Za-z]` or `[0-9a-f]` match non-ASCII letters and digits (`é` matched both in the #356 review), and bash `case` is ASCII only while its `globasciiranges` option is on, which a build or a `shopt -u` can change; a reader pastes a block into whatever locale their terminal has. A guard that accepts or refuses input writes its set out, as in `*[!ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.-]*` for a host name or `[0123456789abcdef]` for a generated hex value, which means the same thing in every locale, tool and shell. A POSIX class in an accept list is not a fix on its own: `[[:alnum:]]` matches non-ASCII letters under C.UTF-8 too, so a class that decides what to accept is sound only inside a check that runs entirely under an explicit `LC_ALL=C`, as the token search in `mcp-clients.md` does. A class in a reject list is sound in any locale, because a locale that widens the class only refuses more: refusing the locale's whitespace and control characters with `*[[:space:][:cntrl:]]*`, as `chat-uis.md` does and documents, needs neither a spelled-out set nor `LC_ALL=C`. A false positive is waived in `tools/bracket_ranges_allow.txt`, never in the guide. Each entry has four TAB-separated fields: `<guide-file> TAB sha256:<span digest> TAB sha256:<block digest> TAB <reason>`, with each digest 64 lowercase hex digits. Hash SHA-256 of UTF-8 of the extracted, newline-normalized text: `blocks_of` converts CRLF and bare CR to LF and removes fence indentation. The span is the opener line or, when any scanned opener on it retains a spanning reading, all lines from it through Bash block end, joined with LF and no added trailing LF. The block digest hashes the whole extracted body, excluding fence lines. Preserve backslashes and remaining whitespace; do not hash joined or quote-stripped readings. These are not raw-file byte digests: changing only LF to CRLF or bare CR keeps the waiver. One entry covers the findings attributed to one opener-line occurrence; later independent openers need their own entries, and duplicate occurrences consume duplicate entries. Moving a span to a different block body or editing any extracted line of its enclosing block makes the entry stale, including lines before or after the span. Absolute line numbers are not bound: edits elsewhere in the guide and movement of a whole unchanged block within it keep the waiver. A range-free validator false positive needs a reason distinguishing it from a real range. Malformed digests, empty reasons, stale entries and retired in-guide waiver markers fail the gate. The gate `tools/check_bracket_ranges.py` scans every fenced bash block in the guides, README.md, controls-reference.md and this file, including comments and heredocs, without shell lexing. Quote-free closed prefixes settle the lexical reading; ambiguous alternatives retain the span through block end. The test-word exemption requires a same-line standalone close and excludes bare one-word literal tests. Under threat model (B), the target is accidental locale-dependent ranges in accept-list validators, and structural defects must be fixed. Runtime expansion that changes the list, test-word-shaped data and constructed multiline quoting are disclosed residual classes, not hardening targets. In particular, empty-variable expansion in `[!$a]` across a quoted newline (codex round-8 P1-1) and `re='^ [ a-z x ] +$'` (P1-2) remain disclosed misses. Other residuals include bracket-free tr ranges, POSIX classes, \w, runtime assembly, non-bash fences and fence-extraction limits. The ship criterion is that neither review family finds a realistic, accidental fail-open. The gate reports the current bash-block, guide and waived-expression counts; every finding must be covered by a valid allowlist entry. At #360, after merging main, the delta against qa/360-r9 was 1 added and 0 removed findings: Python sys.argv[1] indexing in the vLLM TCP probe. Four entries were rebound after main's rule-7 guard sweep; their spans and reasons are unchanged. All span and block bindings match, and individual block-line edits each invalidate their waiver and leave a stale entry; `tools/test_bracket_ranges.py` edits each line of every waived block and prints the current binding and edit counts. The deterministic suite has 2892 cases (2830 ordinary, 41 allowlist, 4 quote-removal and 17 joining), 2884 checked behaviours, 8 disclosed blind spots and 17 entry-point runs. Mutations removing block binding, using a partial block, accepting legacy entries or malformed block digests, preserving raw line endings, binding only the opener or skipping stale detection fail the suite. The fuzzer has 17 regression tests. Its length-5 run with `--multiline-length 4` generates 2,129,785 candidates per engine under C and en_US.utf8. Glob: 645,833 parsed, 157,068 live and flagged, 0 missed; grep -E: 1,250,035 parsed, 18,010 live and flagged, 0 missed; Bash regex: 1,895,043 parsed, 250,686 live and flagged, 0 missed. These bounded counts match round 8. The gate's docstring details the settlement argument, false positives and residuals.

9. **Every new control section gets a concrete Verify check.** A pull request that adds a control section to a guide, meaning a numbered setup step, or a per-tool section in a catalogue guide, that tells the reader to bind, restrict, require, disable or rotate something, adds in the same pull request at least one check in that guide's Verify section that tests the new control. The check is concrete: it names the command or request, where it runs, and the outcome that tells the exposed state from the fixed one, so the reader can run it and a reviewer can trace it. It may be REASONED rather than DEMONSTRATED, under rule 5's allowance and marked as rule 5 requires; a line pointing back at the section, or a generic instruction to confirm the setting took effect, is not a check. If the check cannot be executed, it is still given as a concrete REASONED check under rule 5: the command or request, with the outcome expected in the exposed state and the outcome expected in the fixed one. If no concrete check can be specified, the new control section is deferred to a later pull request rather than added without one. A review brief for such a pull request lists each new control section beside the Verify check that covers it. No gate enforces this item: `tools/check_guide_shape.py` checks that a Verify section exists and `tools/check_verify_marking.py` that each Verify unit declares its status, and neither can tell which control a check tests, so it stays with the author and the reviewer. `common-mistakes.md`, which carries no Verify section of its own, is exempt.

## Root Markdown URLs

In every tracked root Markdown body, write an HTTP(S) URL containing `__` as an
autolink or a link destination, or put it in a code span. Escaped `\_\_` and
character references for underscores count. `tools/check_bare_urls.py` uses the
pinned markdown-it-py CommonMark parser with tables enabled. For each inline
token, including those in paragraphs, headings, table cells, lists and quotes,
it counts URL occurrences in raw content and subtracts code spans and parsed
inline link and image destinations only when a whole raw URL sits at a position
confirmed by the inline parse and normalizes to the destination. A confirmed
autolink removes its own raw occurrence once and cannot cancel another URL.
A destination whose scheme is written with an entity or escape has no counted
raw URL there and cannot cancel a separate bare occurrence. A destination with
a parser-encoded URL-ending character (`"`, `[`, `]`, `<`, `>`, a backtick or
space) cannot cancel a separate bare URL written with that encoding. An
author-written encoded destination such as `%22` remains exempt. Autolinks
with entity or escaped underscores are exempt too. Reference-style link and image destinations come
from definitions outside the inline block, so they are not subtracted; an inline
link, image or autolink sharing a normalized URL with a definition can therefore
produce one extra finding. Every
remaining occurrence is bare, including link text, image alt text and URLs in
inline HTML content. A link whose text and
destination are the same URL has one finding.
The reported line is the first line of the inline block, even if the URL appears
later in that block. A bare CR counts as a line break to the parser but not to
the gate's LF-based line map: two bare CRs before a URL on LF line 3 can make
the finding report line 5. Block code, HTML blocks and reference definitions have no
inline tokens to scan. Parsed front matter is excluded. Without the pinned
parser, the gate run on its own prints one advisory SKIP and runs the existing
lexical fallback, which is less exact but can pass, unlike the standalone
fallbacks of `tools/check_verify_marking.py` and `tools/version_basis.py`;
`tools/run_all_checks.sh` stops at its parser preflight first. CI and
`--require-parser` fail if the parser is
absent or mismatched. The URL rule requires a literal HTTP(S) scheme: a bare
URL written as `https&#58;//` or `https\://` exits zero even if it contains `__`.
The gate does not recognize GFM `www.` autolinks or single-underscore pairs.
A root file that starts with `---` but
has invalid `version_basis` front matter fails closed before its body is scanned.
For this gate, `'`, `"`, `[`, `]` and backticks end a URL. An autolink or inline
link destination with one of these characters after `__` can therefore report a
finding, even when it renders as a link. Link titles, inline HTML comments and a `__…__` emphasis wrapper around a URL can report findings. A
code span inside image alt text can produce one extra finding. Write an accepted
citation as an autolink, an inline
link destination or a code span outside image alt text.

## Version basis

The enrolled guides are listed in `tools/version_basis_guides.txt`. During the transition each
listed guide must use exactly one of two layouts. This tooling phase migrates no guides.
The legacy layout uses restricted JSON-in-YAML front matter: `---`, then `version_basis: ` followed by one strict JSON object,
then `---`, each delimiter on its own line. Use double-quoted JSON keys and strings. YAML aliases,
tags, comments, block scalars, trailing commas, duplicate keys, non-JSON numbers and unknown fields
are rejected. `--write` emits one component source and one claim per line. For legacy guides use
a renderer that understands front matter; the llms bundle strips it and retains the visible summary.
The legacy summary follows the H1. Both summaries list each component once as
`- <id>: <name> (<basis>)`, then each claim with its status, component IDs and full text in
metadata order. Claim text preserves balanced, equal-length backtick code spans verbatim unless
the pinned markdown-it-py parser finds raw HTML in the rendered claim; the whole claim, code spans
included, is then escaped as before. Outside preserved spans, claim text retains the existing HTML,
pipe and backtick escaping, and unmatched backticks remain escaped. A rendered claim candidate
that still contains a literal `<` needs the pinned parser for this check. Component fields and the plain header retain their existing
escaping.

The two-section layout has no front matter. After the H1, write one short intro paragraph
describing the tool, application or service and explaining that this guide helps the reader's
AI assistant check that it is configured securely. The generated top block follows that
paragraph: the `ai-assistant-prompt` HTML anchor, the invitation line, the unchanged per-guide
`text` prompt with its raw URL, and the versions/dates header. The intro is ordinary digested
body text. The rest of the body and Sources follow the generated top block.
The single EOF marker pair wraps the fixed H2 "About the AI assistant section below", a
two-sentence note linking back to the prompt anchor, the summary, and the complete metadata
in a four-backtick `json` fence. The prompt appears only at the top. END is the last non-blank
line. Other headings, fences and HTML inside the pair are refused.
The JSON generator refuses fence-looking payload lines. The llms bundle and plugin retain the
whole two-section guide, including the JSON. Legacy link-check preprocessing remains active;
two-section JSON is already fenced, and its component URLs must also occur in Sources.

For incremental migration, the exact new top block may also immediately follow the H1.
The parser first tries that boundary; otherwise it accepts only the boundary immediately
after the first paragraph. H1 and paragraph separators are exactly two LFs. The paragraph
must parse as one unindented CommonMark paragraph with the pinned parser, without HTML,
blank lines or control characters other than LF; wrapped prose is allowed. Other placements,
edited generated bytes and duplicate generated blocks fail closed, even during rebind.
The historical two-section form (header after H1, prompt in the EOF note) remains supported
byte for byte. Its EOF text fence selects that historical grammar, which cannot be combined
with a new top block. Ordinary check/write operations preserve all these positions.
Verify marking masks only an exact new top block before scanning, retaining physical line
numbers; its prompt is never a guide Verify fence. TLS safety masks it only after canonical
guide validation. Bare-URL checks retain their ordinary prose/code rules, as for the old header.

The header names the first component in metadata order first, with its release basis or
`(pinned to a commit)` for a lowercase 7-to-40-digit hexadecimal basis, otherwise
`(no recorded version)` for `unknown`. It merges identical component names in metadata order
and folds other commit-pinned and unknown components into counts, excluding the named headline.
Its versions sentence keeps at most eight merged entries and 400 characters, dropping entries
from the tail. The merged headline and truncation and folded counts are always kept; if the
sentence still exceeds 400 characters with only that entry, generation raises `ValueError`.
Zero status counts are omitted.
Keep headline components first.
The fixed note title also supplies the header anchor.

Later batches use `python3 tools/version_basis.py --migrate GUIDE...` with explicit enrolled
legacy filenames. All targets are validated before any is written; duplicate, unlisted, already
migrated, stale or invalid targets fail. Migration compares old and new digested body bytes and
metadata, refusing any difference. It never rebinds. Rebuild both bundles and run the gates in
the same change as each migration batch. `--check` and `--write` preserve each guide's layout.

For a two-section guide with its generated block immediately after the H1, run
`python3 tools/version_basis.py --introduce GUIDE --intro 'The reviewed intro paragraph.'`.
Intro paragraphs may be drafted by a worker; each is reviewed against its guide before it is
applied. This accepts the historical form as well as a new top prompt without an intro. It
validates the original guide, inserts the supplied paragraph, moves the prompt/header below
it, shortens the EOF note and rebinds the digest. Before writing, it asserts that the new body
equals the old body with only that paragraph and its two separator LFs inserted after the H1,
that no other metadata changed, and that the result validates and renders identically. It
refuses legacy front matter, an existing intro before a top prompt, and invalid or stale
inputs. Review the intro for meaning; paragraph syntax cannot establish its accuracy. Rebuild
both bundles and run the gates for each migration batch.

Schema 1 requires exactly these top-level fields:

- `schema`: integer `1`.
- `checked`: calendar date `YYYY-MM-DD`, no later than the newest exact `## YYYY-MM-DD`
  heading in `CHANGELOG.md`. This is a deterministic checkout bound, not a wall-clock freshness check.
- `documentation_checked`: `YYYY-MM`, matching the Sources heading and no later than `checked`.
  Preserve the recorded precision; a metadata review does not establish a new documentation check.
- `body_sha256`: lowercase SHA-256 of the UTF-8 body returned by `without_summary()` after `split()`
  in `tools/version_basis.py`. Legacy front matter and the summary are excluded. For the new
  layout, the EOF section and exactly two separator LFs are removed, and validation recomputes
  and strips only the exact generated top block (or historical header). Non-generated body bytes, including trailing whitespace,
  retain their old meaning. Do not hash the complete Markdown file. A changed or stale header
  fails even with `--write` or `--rebind`; after changing metadata that affects the header,
  replace the block with `top_block(data, guide)` (historical form: `header(data)`) before regenerating. Do not rebind
  to excuse a header mismatch.
- `components`: nonempty object keyed by IDs matching `[a-z][a-z0-9-]*`. Each component has exactly
  `name`, `basis` and `sources`. Use `unknown` when no version is recorded, but a source URL
  recognized as pinned by the lexical URL check requires a component with a basis other than
  `unknown`. The check treats these forms as pins: a 7-to-40-character hexadecimal commit ref, a
  digit-bearing ref (including a slash ref such as `release/1.2`) in a generic `/blob/`, `/tree/`,
  `/raw/`, `/blame/` or `/commit/` path; a non-moving ref in `/releases/tag/`, GitLab `/-/tags/`
  or `/-/releases/`; a tag in `raw.githubusercontent.com/.../refs/tags/`; a SHA or digit-bearing
  ref in its ordinary or `refs/heads/` path; a non-moving `h=` or `id=` value on any host with a
  cgit view segment (`/tree/`, `/plain/`, `/commit/`, `/log/`, `/blob/`, `/diff/` or `/patch/`);
  and a 7-to-40-character hexadecimal GitHub wiki revision on `github.com` or `www.github.com`.
  For cgit queries, `id=` takes precedence over `h=`; moving values are skipped, and the
  path rules apply if neither key pins a ref. GitLab `/-/blob/`,
  `/-/tree/`, `/-/raw/`, `/-/blame/` and `/-/commit/` use the generic ref rule. The moving refs
  `main`, `master`, `HEAD`, `trunk` and `develop` are excluded case-sensitively. Classification is
  lexical and fails closed: a pin-shaped branch counts as a pin; in a generic or GitLab path,
  a digit in the next path segment, even a file name, also makes the ref a pin. It cannot
  identify a digit-free tag in a generic path, a SHA shorter than seven characters as a SHA
  (a digit-bearing value can still match the tag shape), or forms outside this list, including
  other cgit views, Gitea `/src/tag/`, `/releases/download/`, Bitbucket and googlesource paths.
  A known basis is
  not compared with the URL's ref. Sources map
  `s` plus the first 12 lowercase SHA-256 hex digits of the exact URL to that absolute HTTP(S) URL.
  Each URL must occur in Sources; a known basis must occur in every Sources list item citing
  that URL. Wrapped lines and continuation paragraphs in the same item count together; separate
  or nested items cannot supply each other's basis. Repeating a URL requires the basis in every
  item that cites it. For a known basis, every citation of the URL must be parsed as its own
  list item: one in a nested compact list (`- - ...`), a heading item, a quote or loose prose
  fails, and such failures are never baselined. For that count, Sources runs to the next ATX
  heading of the same or higher level with no leading whitespace; a Setext underline never
  ends it. Basis matching is
  literal and case-sensitive, with no adjacent ASCII letter, digit or dot: `v2.51.0` and
  `2.51.0` are not interchangeable. Both paths require a match in the raw item text.
  With the parser, the basis must also occur in the item's decoded visible text or,
  for a link or autolink, in its own scheme and authority with the declared URL's
  path, query and fragment. The parser path is stricter, never looser.
  Components with basis `unknown` are exempt from the basis requirement. With the pinned
  `markdown-it-py` parser, citation presence uses decoded rendered text and link or autolink
  `href` targets. Bare URLs in rendered text count; code spans and link labels
  do not supply citations. HTML comments remain forbidden by the Verify-markup check.
  CI requires the parser. Local runs of `tools/version_basis.py` on its own without the
  pin print an advisory SKIP and count citations with the raw-text fallback, but exit 1 at
  the first guide whose intro recognition needs the parser, so on this tree they pass only
  with the pin; `tools/run_all_checks.sh` stops at its parser preflight first. The rendered
  check rejects vertical tab (U+000B), form feed (U+000C), file separator (U+001C), group
  separator (U+001D), record separator (U+001E), next line (U+0085), line separator (U+2028)
  and paragraph separator (U+2029) anywhere in a guide, because they can skew parser line
  numbers. `v1.0&#46;` can pass the raw-text basis boundary check but fail the
  rendered one. `--no-advisory` is accepted only with `--bundle`. Both paths run
  the raw URL presence and unsupported-container checks, reference-definition and Sources
  grammar checks, component URL escape and encoding checks, and guide-wide HTML, heading
  and angle-destination checks. Outside fences, any line CommonMark could read as a link reference
  definition fails, that is, a bracketed label and then `:` at the start of a line (after any
  list or quote markers). That includes a label that spans lines, a label followed by `:` with
  the destination on a later line, and `[note]: text`, which is a definition because `text`
  is a valid destination. So no bracketed label can become a link. Sources cite URLs only as
  bare URLs, `<autolinks>` or inline links (bracketed text, then the URL in parentheses). In
  an enrolled guide's Sources, outside fences, every line closes what it opens: each backtick
  lies in a code span that ends on that line, and outside code spans each opening bracket is
  closed on that line, with no stray closing bracket. A backslash-escaped bracket, parenthesis
  or backtick fails on any Sources line below the heading, outside fences and HTML comments,
  even in a code span. Anywhere in an enrolled guide outside fences, any `a`, `img`, `link` or
  `area` element fails, even in a code span or HTML comment, and so does a line that could
  open a CommonMark HTML block, because its lines are raw HTML, where backticks are literal:
  after indentation and any list or quote markers, `<` followed by a letter, `/`, `!` or `?`,
  unless the line starts with a whole autolink such as `<https://...>`. The only exemption is
  the generated summary's marker pair, which the check removes before it scans. Also
  guide-wide outside fences, an ATX heading with leading whitespace fails, since CommonMark
  can keep it inside a list item, and outside code spans so does a link destination in angle
  brackets, whose spaces and line breaks render percent-encoded. A Sources heading must be an
  ATX heading with only words before `Sources` and nothing after `(checked <Month> <Year>)`.
  In Sources, outside fences and code spans, these also fail, and none of these failures is
  ever baselined: a raw HTML tag with attributes (a
  `<PLACEHOLDER>` without attributes is fine); a reference-style link (bracketed text, then
  a bracketed label); a character reference (`&amp;`, `&#47;`) or backslash escape on a line
  with a URL or link; and, on such a line, a percent-encoded unreserved character (letter,
  digit, `-`, `.`, `_` or `~`, such as `%61`). A component URL may not contain a character
  reference, an escape or an encoded unreserved character either. Without the parser, each
  component URL is matched as written in the raw Sources text, as link text or as a link target.
  The scheme and the host, with any userinfo and port, match case-insensitively and the rest
  exactly, so `HTTPS://EXAMPLE.com/p` cites `https://example.com/p` but `https://example.com/P`
  does not. Fragments and query strings are part of a URL's identity, so `url#frag` and
  `url?q=1` cite different URLs than `url`. A match cannot follow a letter, digit or URL
  character such as `/`, `=` or `.`, and cannot run into a longer URL: trailing `?!.,:;_` are
  punctuation unless a URL character follows them, so `url.` cites `url`, but `url.json`,
  `url/v2` and `url_v2` do not. A `*` or `~` right after the URL, or a `_` after a URL that a
  `_` opened, always ends it, so `**url**x`, `~~url~~x` and `_url_x` cite `url`.
  For an allowed inline link whose destination begins on the next line, the parser counts its
  target in the owning item; the fallback counts it when the URL appears contiguously there.
  For a URL only in a code span or link label, the fallback can count the raw spelling, while
  the parser excludes it. An image target is excluded from parser counting; the raw presence
  and basis checks still apply to an image citation. An image-only citation can therefore pass
  with the fallback and fail with the parser. A basis found only in a link title can pass with
  the fallback and fail with the parser. An image alt spelling inside a link label can pass
  with the fallback and fail with the parser. An image-only citation fails the rendered
  item check even when its raw basis violation has a valid baseline entry.
  Content inside `<template>`, `<details>` or `<script>` elements can count as text in both
  paths; this behaviour predates the parser check. Citations in fenced or indented code
  blocks still fail the raw container check when they exceed parsed list-item citations.
  With the parser, emphasis can join rendered text to a basis: `v1.0**x**` reads as `v1.0x` and does not
  satisfy the basis boundary. A code span splits a basis: ``v1`.0` `` does not satisfy it.
  Decoded emphasis, character references and backslash escapes cannot supply a
  basis missing from raw text, even on a separate line without a URL.
  For a bare URL, the parser applies a textual boundary check, so emphasis can split a
  URL that a reader sees as continuous. For link targets containing non-ASCII characters
  or punctuation that the parser encodes, the parser's normalized href is accepted; the
  declared URL and basis must still occur in raw Sources text. A basis appearing only
  after punycode or percent-encoding of a host or user name does not pass. A basis
  appearing only after percent-decoding an autolink's visible text does not pass.
  Internationalized host names are checked according to the pinned parser's URL
  conversion, which may differ from another renderer.
  `tools/version_basis_sources_baseline.txt` grandfathers existing violations by guide and a
  counted SHA-256 fingerprint of component ID, basis, URL and item paragraph text. Each
  violating Sources item counts once per component URL, even if it cites that URL more
  than once; distinct violating items count separately. New, changed or excess items
  fail, and fixed or removed items require removing their stale baseline entries.
  A raw violation consumes its baseline allowance in both paths;
  the parser cannot mark that entry stale or count the same violation twice. This
  baseline has no automatic refresh; retained counts remain visible.
- `claims`: nonempty object with the same ID grammar. Each claim requires `text`, a nonempty unique
  `components` list, a nonempty `sources` list of `component-id:source-id` references, and `status`
  (`DEMONSTRATED` or `REASONED`). Every claim component needs a source; every component must be used.
  A component source that no claim's `sources` references does not fail: `--check` and `--write`
  print one `note` line with the count when it is nonzero, and `--check --unreferenced` lists each
  such key by guide.
  `evidence` is required only for DEMONSTRATED and quotes the whitespace-normalized historical body.
  Optional `verify` lists unique, one-based bash-fence ordinals within Verify sections; every such
  fence needs a mapping. Names, bases, claim text, URLs and evidence are nonempty single-line strings.
  Evidence presence and fence coverage do not prove truth or completeness.
  Claim text is limited to 400 characters, counted in Unicode code points (maintainer ruling
  2026-10-23): the existing over-length claims are listed, at their exact current lengths, in
  `tools/claim_length_baseline.txt`. `tools/check_claim_lengths.py` refuses an over-length claim
  with no entry, a claim whose length differs from its entry, and stale entries. Adding an entry
  or raising a length is a baseline edit that only review can refuse, because the gate reads the
  tree only.

After a body edit, review the entire claim inventory against the changed body and cited sources,
including version qualifications, status, evidence and Verify mappings. Correct the metadata first.
A body-change failure prints the expected digest and the exact per-guide rebind command. For example,
run `python3 tools/version_basis.py --rebind vault.md` only after that review. The command asserts
that the inventory was reviewed, validates it, and changes only the digest token. It does not update
the review dates, claims or summary, and does not claim a new demonstration. Ordinary `--write`
continues to refuse an unbound body edit.

Then run `python3 tools/version_basis.py --write`, `python3 tools/version_basis.py --check`,
`bash scripts/build-llms-full.sh`, `bash scripts/build-plugin.sh`,
`bash scripts/build-instructions.sh` and `bash tools/run_all_checks.sh`.
`SECURECONFIG_SUITE_JOBS=8 bash tools/run_all_checks.sh` runs up to 8 sections at once, opt in:
unset or `1` is the serial run, which stays the reference. The output holds the same lines in the
same order and the status is the same, because each section's output is buffered and printed in
the script's order once it and every section before it finish. The one section run alone,
`plugin`, which rewrites the working tree in place, runs first. On a passing run, the only
lines that differ between 2 runs of either mode are the credential scanner's line, in its elapsed
time and sampling counts, and unittest's elapsed times. On 2 failing paths the modes differ in
more. Under `--sections`, a section killed by a signal other than INT or PIPE (PIPE as bash 5.3.9 behaved in
the #1312 review) makes the serial run print bash's job notice for its child shell, which the parallel run does
not print. And a diagnostic that bash itself prints from inside a section, such as an unbound variable or a
command not found, names another file or line. `python3 tools/test_parallel_suite.py --differential` compares the 2
modes on the real tree and doubles the cost of a run, so no gate runs it. Use `python3 tools/version_basis.py --check vault.md` for a single enrolled guide. Review the source
and generated diffs together. Verify mappings use the same fence-level declaration and attachment grammar as the Verify-marking
gate. Every mapped claim must agree with its fence's declaration; later per-command comments do not
change that status. Review every ordinal affected by a split.

## Shipping a change

`VERSION` names the most recently merged pull request, as `1.0.<number>`. That number is knowable
only once the pull request exists, so the authoring step is: open the pull request, write its number
into `VERSION`, push, then merge. A pull request that sets its predecessor's number is stale the
moment it lands, which is what #46 did and #47 corrected.

Merge in numeric order. Where that is not possible, the higher-numbered pull request sets the value,
whichever of the two merges last, because the rule read literally makes the number go backwards when
an older one merges last: #50 merged after #51 and set `1.0.50` against a `main` already at
`1.0.51`. So a pull request that merges after a higher-numbered one leaves `VERSION` alone. No gate
enforces this; the suite is offline by policy and a pull request number is only knowable from
outside.

A pull request lands on `main` as a merge commit, whose subject begins
`Merge pull request #N from `, until the maintainer changes the repository settings to allow
squash merges only, as the ruling of 2026-11-21 in `DECISIONS.md` sets out; from then on it
lands as a squash commit, whose subject must end in its `(#N)`. `main` keeps the merge commits
from before that move, and `tools/check_changelog_prs.py` and `tools/check_release.py` read
both shapes. A squash commit whose subject does not end in `(#N)` records no pull request, so
the changelog gate does not count it and the release check refuses it as a target. By the
ruling of 2026-11-23 in `DECISIONS.md`, the changelog gate also fails naming such a commit when
it is a first-parent commit of `main` after the newest `Merge pull request #N from ` commit;
CI's temporary merge commit and a branch's own commits are not on `main` and are skipped. The
gate takes `main` to be `refs/remotes/origin/main` when that ref exists, so a local run checks
`origin/main`, and a direct commit on local `main` that has not been pushed is not checked
locally; the gate checks it once it reaches `origin/main`. Inside a
release's range the release check skips such a commit silently, with no finding: the release
body's list of the pull requests merged in that range leaves it out, no `CHANGELOG.md` entry is
required for it, and it does not count as a later merge on its UTC date.

Under squash merges, a pull request that changes a page listed in `site/sitemap.xml` keeps that
page's `lastmod` right by landing on the day it names. The squash commit is then the last commit
that changed the page, and `tools/check_sitemap_lastmod.py` compares the `lastmod` with that
commit's committer date, in the offset that commit records, which the pull request's own run
cannot see. On the day it is to land, recommit the change to the page so that its commit carries
that day's date (an amend does), set the page's `lastmod` to that date, rerun the gates, and
squash it on that same day. If the squash commit records another date, because it lands on a
later day or because its committer offset gives a different date even on the same day, the gate
fails on `main` until a pull request that changes only `site/sitemap.xml` sets the `lastmod` to
the date the gate names. The gate's docstring gives the rule and this procedure.

A pull request that changes `VERSION` or a guide also runs `bash scripts/build-llms-full.sh` and
`bash scripts/build-plugin.sh` and commits every file they change. One that changes the root
`LICENSE` or `NOTICE.md` runs `bash scripts/build-plugin.sh`, which copies both, byte for byte, to
`plugin/LICENSE` and `plugin/NOTICE.md` and to `plugin/skills/secureconfig/LICENSE` and
`plugin/skills/secureconfig/NOTICE.md`, and commits all 4 copies. One that changes any of the 4
sections of the plugin's `SKILL.md` that the chat fallback build reads (the rules, Verify steps,
Choosing guides and What this skill does not do sections), `plugin/always-on.md`'s closing
paragraph or README.md's guide index also runs
`bash scripts/build-instructions.sh` and commits `site/secureconfig-instructions.md`. That is the
generated chat fallback file the site serves beside `site/llms.txt`. The suite's instructions
section runs that script's `--check` form, which compares in memory and rewrites nothing, and
`.aiqt/gensrc.json` records the file's sources. The suite's 3 staleness gates, its llms-full,
plugin and instructions sections, check the working tree, so they pass when a rebuilt file was
left unstaged.
`tools/check_generated_committed.py` exports `HEAD` with `git archive` and fails unless the
committed `plugin/plugin.json` and the plugin's `SKILL.md` name the committed `VERSION` and
`SKILL.md` states the committed guide count; when the working tree differs from
`HEAD`, it also rebuilds the export and compares. It reads `HEAD`, so run the suite again after
committing.

Two files beside the plugin are kept by hand, not built. `.claude-plugin/marketplace.json` makes
this repository a Claude Code plugin marketplace whose one plugin is `./plugin`; it carries no
version, so `VERSION` and the builds never touch it, and `plugin/plugin.json` stays the plugin's
versioned manifest. `plugin/always-on.md` is the always-on snippet that README.md's "Install in
Claude Code" section offers for a project's `CLAUDE.md` or `AGENTS.md`: the "Rules that apply to
every deployment" section of the plugin's `SKILL.md`, its heading, lead line and rules as that
section words them, each rule on one line, and one line pointing at the skill. The only changes
are to the `references/` paths, which would not resolve from a project: rules 5, 7 and 8 drop
their parenthesised paths, and rule 2 names its guides by file name without the folder. A pull
request that changes that section changes the snippet with it; no gate compares the two, and the
placeholder gate scans the snippet though it skips the rest of `plugin/`. The For AI assistants
page takes its install commands from README.md's section itself, so the page never carries a
copy. `scripts/build-site.py` reads the section with a small standard-library fence reader,
because the Cloudflare Pages build that runs it needs only bash and Python and installs nothing,
and refuses to build unless the section holds exactly 2 fenced blocks, the in-session block and
then the shell block, each closed by a fence of the same character and length as its opening
one. That reader does not know HTML comments or indented code blocks, so
`tools/check_install_blocks.py`, the suite's `install-blocks` section, reads the same section
with the pinned parser and fails unless it finds exactly those 2 blocks with the same content.
Neither reader counts commands that raw HTML shows, such as a `pre` element, and nothing refuses
raw HTML in the section.

Record the change in `CHANGELOG.md` in the same pull request, not in a later bookkeeping one. A
required gate checks that every merged pull request is referenced, exempting only the newest. It
runs on a pull request that changes `CHANGELOG.md`, as each should, and in every whole-suite run:
on a pull request that changes anything but site content and the project records, weekly and on
demand, so a second unrecorded merge turns the next such run red. Eight pull requests had gone
unrecorded before that
gate existed. A second gate, `tools/check_changelog_format.py`, requires an empty line after each
`## YYYY-MM-DD` heading, strictly descending dated headings and no date with two headings.
A third, `tools/check_changelog_bullets.py`, holds each new or changed bullet to at most 3
sentences of at most 25 words each, as the maintainer ruled on 2026-11-27 (`DECISIONS.md`). It
splits sentences with `tools/sentence_split.py` and drops a trailing `(#N)`. It counts a code span
as one word, unless the span's content is over 60 characters or holds more than 8 internal spaces.
The 60-character test counts the content as CommonMark renders it: one space is stripped from each
side only when the content both begins and ends with a space and is not all spaces. A backtick
that no run closes is plain text, so its words count.
Zero-width and other invisible characters (Unicode categories Cf,
Zs, Zl and Zp) separate words, and a new or changed bullet holding a Cf character fails. A bullet
does not restate the version, which `VERSION` holds: the gate rejects `VERSION` listed with
`plugin.json`, with or without `SKILL.md`, then go to, move to, stay at, remain at, are bumped,
updated or set, carry the or this, or are and a digit. #1429 deleted the 91 standalone sentences
that name the three full paths, `VERSION`, `plugin/plugin.json` and
`plugin/skills/secureconfig/SKILL.md`: 71 "... go to <version>", 1 "... go to the pull request's
version" (#1348) and 19 "... stay at main's value, <version>, because main is higher", each with
or without a final full stop. The other forms, and 6 longer sentences that name the three full
paths and other files, are in 38 listed bullets and wait for their batch. Every entry under a dated
heading is a `- ` bullet: other text, fence lines (one opened on a bullet's own first line
included) and two bullets with the same text fail. The bullets that broke the rule when the gate
was added are listed by hash in `tools/changelog_bullets_legacy.txt` until a batch rewrites them,
and an entry dated after 2026-11-27 fails. The list must hold exactly `LEGACY_MAX` entries, a
constant in the gate. A batch deletes its lines and lowers `LEGACY_MAX` by the same number, and
nothing raises it. Every entry must also be in the list as committed at the merge base of `HEAD`
and `$BASE_SHA`, which CI sets on a pull request, or else `origin/main`, so an edited legacy
bullet cannot be relisted under its new hash. The gate reads that copy with local git only. A
`$BASE_SHA` that git cannot resolve, a failed `git merge-base`, `git ls-tree` or `git cat-file`,
or a base copy that is not UTF-8 fails, locally and under GitHub Actions. A base that has neither
the list nor the gate, as for #1429, skips the comparison with a SKIP line. A local run also skips
it when the base has the gate but no list, when the root is not the top of a git work tree (any
failed `git rev-parse --show-toplevel` included), when git cannot run, or when `$BASE_SHA` is
unset or empty and `origin/main` does not name a commit; under GitHub Actions those four fail.

Before merging, replace draft PR, backlog-id and version placeholders with their assigned
values. The offline gate `tools/check_no_placeholders.py` checks tracked Markdown and
`VERSION`, including comments and code blocks, excluding the generated `site/` and
`plugin/` trees. It reads only selected tracked inputs and fails closed if one is missing or
unreadable. Marker boundaries use ASCII letters and digits. An adjacent underscore is a
boundary unless its other neighbour is an ASCII letter or digit, so underscore emphasis
does not hide a marker and underscore-joined identifiers stay clean. Backlog ids have a
single digit and allow an optional hyphen and one uppercase ASCII word; version markers
allow any numeric major and minor components. The gate also rejects
stale draft completion phrasing; record integrated work as "Done" with its assigned PR.
It checks for leftover markers, not whether an assigned number is correct.

A source pack's id is the name it was first recorded under, exactly as written, with or without a
`qa-` prefix, and every record keeps that name, so a records pull request never adds or drops the
prefix to make the names uniform. The two forms are not one name: the `qa-p238a` pack of #927
(Loki v3.7.8 files) and the `p238a` pack of #928 (Dify documentation) are different packs, both
fetched on 2026-10-26. A new pack's name has no prefix, as the `p425a` pack of the newest records
has. A lookup for a pack searches for both forms, with and without `qa-`, and
reports each match under the name it carries, so it never folds one form into the other.

The shared walker (`tools/_walk.py`) used by the prose, no-dashes, shell-block,
bracket-range, TLS-bypass, workflow-pin, site and new-tab gates selects tracked
working-tree files only, retaining each caller's suffix and directory exclusions.
Untracked files and ignored files absent from the index are not scanned. Git and a
readable checkout are required; enumeration errors fail closed, with no filesystem
fallback. Selected tracked paths that are missing or inaccessible also fail closed.
This does not change independent scanners or explicitly named inputs such as the
no-dashes gate's optional `NOTICE` and `.aiqt/attribution.toml`.

A gate's docstring and help text state only what the gate's code does, and for a pull request
that adds or changes a gate, its docstring or help text, or code it imports or runs, the review
brief checks that they do. No gate enforces this; it stays with the author and the reviewer.

## Releasing

A release is a GitHub release on a tag `v1.0.<N>` that names the commit one pull request landed
on `main`, a merge commit or a squash commit, where
`1.0.<N>` is `VERSION` at that commit, for example `v1.0.1153`. Releases are cut "on
completion of major milestones or on demand", on no fixed schedule, under the maintainer's
rulings of 2026-11-01 in `DECISIONS.md`. A release changes nothing on `main`, and its tag is
never moved or removed once published. Those rulings call for a `v*` tag ruleset that blocks
update and deletion, with creation open to write access, and for immutable releases if GitHub
offers them; both are repository settings. When the orchestrator read them from the GitHub API
on 2026-11-01, immutable releases were already enabled, and the existing "All Tags" tag ruleset
already blocked tag update, deletion and non-fast-forward, and also creation except for its
bypass role, so no new ruleset was created; `DECISIONS.md` records that observation. A
release has five assets: `site/llms-full.txt` as committed, the skill zip
`secureconfig-1.0.<N>.zip` (the `plugin/skills/secureconfig/` folder, with `SKILL.md` at the
zip's root), the plugin zip `secureconfig-plugin-1.0.<N>.zip` (the `plugin/` folder), the full
release notes and `SHA256SUMS`, which lists the other four. `tools/_archives.py` builds both zips
from the target's tree, which `tools/check_release.py` reads blob by blob through its hardened
Git wrapper, in a fresh repository holding only the pinned objects, rather than with
`git archive`, so no repository-local attribute (such as an `export-ignore` line in
`.git/info/attributes`) and no Git configuration changes a byte. The zips
have sorted file entries, fixed dates and modes and no directory entries, so identical pins give
the same bytes. The skill zip is also what a claude.ai
chat skill upload takes, so the build refuses it unless it holds exactly one `SKILL.md`, the one
at its root, no `.claude-plugin/` entry and at most 200 files, the limits an upload test of
2026-11-15 found. No asset has a `-latest` name: the latest
links will be 302 redirects with no bytes of their own. Its body is short and generated, with the
list of pull requests and a link to `CHANGELOG.md` at the tag.

### Ledger-based release inputs

The release checker reads the interval's pull requests from the private ledger, not from
references in `CHANGELOG.md`. It takes three private JSON records. The baseline record names the
last published final tag and its covered ledger row. The cutover record names the changelog
rewrite's pull request and landing. The cutover mapping, only for a boundary before the cutover,
maps the rewritten changelog's entries to their original landings. The `SCHEMAS` table in
`tools/release_records.py` defines each record's members, and that module's `parse_record()`
applies the value rules: one strict UTF-8 JSON object without a BOM, no duplicate, unknown or
missing key, no `null`, and pull request numbers as JSON integer tokens. The docstring of
`tools/check_release.py` lists the ordered checks and exits.

The baseline record is the only tracked record. It is `tools/release-baseline.json`, which the
existing private `tools/**` export rule keeps out of the public export. The checker refuses a
record path inside the checkout or the release directory. So pass it a copy of the record's
exact blob at the pinned target, written outside both. The cutover record and the cutover mapping
are not tracked; keep them outside the checkout and the release directory too. The legacy
`--first` and `--previous` options are retired, and a first release is out of scope.

Before each attempt, the publisher fetches `main` and the tags again and confirms online that
the baseline record names the last published final tag in the authoritative tag inventory. A
local tag that was never published fails this publisher check even when both local modes pass,
and publication is held until the record names the published tag. Advance the baseline record
only after full verification and publication. Refresh verification whenever a pin or the tag
inventory changes.

For the first ledger-based release, compare the baseline record's Git blob at the changelog
rewrite's landing with its blob at the pinned release target with
`python3 -I -B tools/check_release.py --compare-baseline-blob --rewrite <rewrite landing OID> --target <target OID>`,
and materialize the checked blob outside the checkout and release output for both modes. Exit 1
(either blob is missing or the two differ) or exit 2 (either cannot be read) holds publication
for reviewed recovery: restore the approved blob through a reviewed, ledger-covered correction
and verify the refreshed target.

At cutover landing, before publishing, verify the actual cutover landing against the reviewed
landing with
`python3 -I -B tools/check_release.py --verify-landing --actual <actual landing OID> --reviewed <reviewed landing OID>`.
It compares the first parent, approved tree, recognized pull request, UTC committer date, exact
subject bytes, commit encoding header, ledger transition and changelog blob. Its exit 1 (a
difference) or exit 2 (an input it cannot read) holds publication, and core recovery applies. A
failed admission or an unresolved strict failure holds publication on its own too.

### The one-time cutover comparison

The owner performs this once, before the changelog rewrite merges, on the final pins. Neither
column runs the legacy checker or a legacy scan, and the legacy checker is retired at cutover.

1. Confirm the last published final tag against the authoritative inventory, refresh the local
   tags, then work offline. Pin the peeled boundary, the cutover base, the ready head and the
   proposed landing by full OID, in a full checkout with the required local objects.
2. Column (a), the merged pull requests in Git's first-parent history:
   `python3 -I -B tools/check_release.py --print-git-pr-sets --boundary <oid> --base <oid> --head <oid> --target <oid>`.
   It prints one JSON string per entry, oldest first. Each entry is `#N` or
   `UNMAPPED <full OID>`, then a tab, the UTC date, a tab and the whole subject.
3. Column (b), the ledger set:
   `python3 -I -B tools/check_changelog_prs.py --print-cutover-pr-sets --repo <checkout> --baseline-record <file> --boundary <oid> --base <oid> --head <oid> --target <oid>`,
   with `--dir <dir>` when a release directory is in use. Materialize the exact ready head
   blob of the baseline record outside the checkout and the release output first.
4. A failed column exits 1 or 2, prints no column, and leaves the comparison pending. Each
   column exits 2 in a shallow clone, which is not a full checkout. Keep intermediate output
   temporary.
5. Post only the two complete columns and the owner's finding in the cutover pull request. The
   finding states that the columns match, or what differs and why, and accounts for every
   `UNMAPPED` entry even when the numbered sets agree. Refresh both columns and the finding if
   any reviewed input changes. A current, explained difference satisfies migration verification
   through merge and publication.

### Cutting a release

1. Fetch `main` and the release tags with `git fetch origin main 'refs/tags/v*:refs/tags/v*'`,
   and confirm that `git rev-parse main origin/main` prints one commit twice and that the
   working tree is clean.
2. Choose the target: a first-parent landing on `main` that is the last landing of its UTC
   date so far. That date may be today's: the maintainer ruled on 2026-11-12 that a release
   can be cut on the day of its target. A release may also share its UTC date with the
   previous release. The interval runs by first-parent commit position, from the boundary
   commit of the last published final tag, excluded, to the target, included. So a landing
   later on the target's date belongs to the next release, and the checker refuses a target
   that a later recognized landing on its date follows.
   `TZ=UTC git log --first-parent --date=format-local:%Y-%m-%dT%H:%M:%SZ --format='%H %cd %s' main`
   lists the landings with their UTC times. The target's subject begins
   `Merge pull request #N from ` for a merge commit or ends in `(#N)` for a squash commit, and
   `tools/check_release.py` takes either shape, so the merge commits from before the move to
   squash merges stay valid targets. The tag is `v` plus `git show <sha>:VERSION`. The target
   is the merge of #1194 or a later one, as step 3 explains. It must also be the changelog
   rewrite's landing, the cutover record's `rewrite_commit`, or a later commit on the
   first-parent chain of `main`, since the checker refuses a target before that landing.
   The release body lists exactly the interval's pull requests from the ledger. The notes
   copy only the dated `CHANGELOG.md` bullets that the interval adds or changes, keyed by date
   and guide path, byte for byte under their headings. They do not copy whole date sections.
   For a boundary before the cutover, the mapping also selects the cutover changelog's bullets
   that an interval landing contributed.
3. Before cutting the release, run the whole suite on the target through a temporary branch and
   require it to succeed. From #1194 on, no run starts on a push to `main`, and a pull request's
   run checks the pull request, possibly only some sections, not the merge commit or squash
   commit it lands as, so no earlier
   run stands in for this one. `workflow_dispatch` runs on a branch or tag, not on a bare
   commit, and the target is usually no longer the head of `main`, so push a temporary branch
   `release-check/v1.0.<N>` at the target with
   `git push origin <sha>:refs/heads/release-check/v1.0.<N>`. Start the workflow on that branch
   with `workflow_dispatch`, setting both release inputs, from the Actions tab or with
   `gh workflow run checks.yml --ref release-check/v1.0.<N> -f release_boundary=<boundary> -f release_target=<sha>`,
   and wait for it to finish. `<boundary>` is the full commit OID of the last published final
   tag, and `<sha>` is the full target OID. The run fails on a `release-check/` branch when
   either input is blank. It also fails when release inputs are set on any other branch, or
   when its checkout is not the target. A run on a tag named `release-check/v1.0.<N>` fails
   too, since the release dispatch requires a branch.
   With both inputs, the suite's changelog coverage
   section runs pinned interval coverage for that pair instead of the default coverage run.
   Confirm online that the run's event is `workflow_dispatch` and that its branch is
   `release-check/v1.0.<N>`. Confirm that its input pair is exactly `<boundary>` and `<sha>`.
   The log of its `Run the gate suite` step shows `RELEASE_BOUNDARY_INPUT` and
   `RELEASE_TARGET_INPUT` in full, and the suite's `release coverage:` line names both commits
   by their first 12 hexadecimal digits. Confirm
   that its `gates` check run concluded `success` on exactly the
   target commit, its head commit being `<sha>`, for example on the run's page in the Actions
   tab and with
   `gh api 'repos/jposluns/secureconfig/commits/<sha>/check-runs?check_name=gates'`. Note
   the workflow run's id, the number after `/actions/runs/` in the run's URL, which is what
   `--gates-check-run` takes; a check run's id is a different number. Another run on the same
   commit, such as a scheduled one, does not count. Then delete the branch with
   `git push origin --delete release-check/v1.0.<N>`. If the
   run failed, never completed, had another event, branch or input pair, or ran on any other
   commit, the release stops; delete the branch in that case too. Every release dispatches this way, so a
   release must target a commit at or after the merge of #1194, the first merge on `main` whose
   `.github/workflows/checks.yml` has the `workflow_dispatch` trigger. `tools/check_release.py`
   reads that file at the target from local git with its own standard-library strict line
   model, which tracks block indentation across the whole file. The model is not a YAML parser:
   it accepts only the forms its docstring lists and refuses every other form. The check refuses
   the release unless the file uses only those forms and its top-level `on:` block mapping has a
   plain `workflow_dispatch:` key directly under it, in the trigger forms its docstring names.
   It runs neither GitHub's workflow parser nor its schema, so whether GitHub loads the file and
   offers the trigger rests on the successful `workflow_dispatch` run confirmed above. The body
   it generates states that the publisher confirmed this run online with this boundary and
   target; the offline check records the run ID and does not verify it.
4. Build the release twice, into two new directories outside the repository, and compare
   them with `diff -r`; any difference stops the release. Each build is
   `python3 -I -B tools/check_release.py --target <sha> --tag v1.0.<N> --gates-check-run <id> --dir <dir> --baseline-record <file> --cutover-record <file> --build`,
   adding `--cutover-mapping <file>` only for a boundary before the cutover. A build stages
   its output in a new directory beside `<dir>` and publishes it with one rename that refuses
   any existing entry, so a build that fails or is interrupted leaves no `<dir>`, and an existing
   destination is never replaced.
5. Check the release with the same command without `--build`, on one of the two directories.
   This full verification also checks squash form, the release directory and the target-tree
   suite. The docstring of `tools/check_release.py` lists what it refuses. It runs
   `tools/run_all_checks.sh` in a worktree of the target with the boundary and target OIDs, so
   the suite's changelog coverage section runs pinned interval coverage in place of its default
   run. Both release modes, both comparison columns and that suite read history in a fresh
   temporary repository made for the run, into which only the pinned commits' history and the
   trees and blobs each check reads are copied (the suite's repository gets every object of
   the target's history that your clone can supply). So nothing local to your clone (a
   `.git/info/grafts` or `.git/info/attributes` file, a filter or `core.autocrlf` setting, a
   commit-graph file) changes a result, and neither does an object no check reads; your clone
   is read only for its refs and gains no worktree. Run every check in a clone your own account
   owns: the checks read no system or user Git configuration, so no `safe.directory` entry
   applies, and Git refuses a repository another account owns as of dubious ownership, which
   the checks report as exit 2. Their Git calls in your clone open no transport, a remote
   helper's included, whatever its configuration allows. The check refuses any line beginning
   `  FAIL  ` and any line beginning `  SKIP  ` but two: the one for the untracked
   `.claude/settings.json`, and the suite's advisory line saying the local `python3` differs
   from CI's pinned `PYTHON_VERSION`. So it needs shellcheck installed, though not CI's pinned
   release, and not CI's Python release: CI's pinned shellcheck, like its Python, is covered by
   the online `gates` check of step 3 on the target. The overflow section's SKIP is refused too,
   so a release run also needs node 20 or later and playwright 1.64.1 with its Chromium, with
   `NODE_PATH` set to the `node_modules` folder holding playwright and `PLAYWRIGHT_BROWSERS_PATH`
   to the folder holding its Chromium. The pass line names the shellcheck version
   the suite reported, says so when that Python line was printed, and always says the online
   `gates` result is recorded, not verified. The check gives the suite the caller's environment
   without any `GIT_` variable, and with Git's system and user configuration, replacement
   objects, lazy fetching, every transport protocol, repository hooks and the file system
   monitor switched off, so the suite is serial unless the caller sets
   `SECURECONFIG_SUITE_JOBS` above 1.
6. Create the release as a draft once the offline release check and the online `gates` check
   pass. Under the maintainer's standing grant of 2026-11-01 the orchestrator creates it with
   `gh release create v1.0.<N> --draft --target <sha> --title "secureconfig v1.0.<N>" --notes-file <dir>/body.md <dir>/assets/*`.
   Never run `git push --tags`, which would publish the local `qa/` tags.
7. Download the draft's assets into a new directory with
   `gh release download v1.0.<N> --dir <new>`, run `sha256sum -c SHA256SUMS` there, which must
   report each of the other four assets, both zips among them, as `OK`. Compare that
   directory with `<dir>/assets` using `diff -r`, so it holds exactly the five assets and no
   `-latest` name, and run `git ls-remote origin refs/tags/v1.0.<N>`, which must print nothing
   while the release is a draft. Any failure, difference or tag stops the release, and the draft
   is fixed or discarded before anything is published.
8. Only then publish the draft with `gh release edit v1.0.<N> --draft=false`, and confirm with
   `git ls-remote origin refs/tags/v1.0.<N>` that the tag names the target. Immutable releases
   were enabled on this repository when this procedure was written (read from the GitHub API on
   2026-11-01), so once a release is published its assets and tag cannot be changed, which is
   why its assets are verified while it is a draft. Five online behaviours of steps 6 to 8 could
   not be verified offline, and the first release, v1.0.1211 on 2026-11-05, confirmed each: a
   draft creates no tag before it is published; `gh release download v1.0.<N>` finds a draft by
   its tag; `gh release edit --draft=false` creates the tag at the draft's `--target`; the
   download holds exactly the four uploaded assets, as step 7's `diff -r` assumes; and the
   "All Tags" ruleset's bypass role let the publisher create the tag. Step 7's checks, the
   publish command's exit status and the `git ls-remote` check still show any of them failing
   on a later release. That download was confirmed for the four assets of that release; the
   first release with the five assets above confirms again online that the download holds
   exactly the five uploaded assets, and until then that is unverified.
9. Record the release in a records pull request through the normal flow, with its own ledger
   row. It adds no `CHANGELOG.md` bullet for the release: the strict changelog holds only dated
   guide additions and updates, and the published release and `releases/SHA256SUMS` record the
   tag. The same pull
   request advances `tools/release-baseline.json` to name this tag as `last_release_tag` and
   the target's pull request as `covered_ledger_row`, with no `seed_index`. Advance it only
   after full verification and publication. The same pull request publishes the release on the site.
   Download the published assets again with `gh release download v1.0.<N>` into a new
   directory and run `sha256sum -c SHA256SUMS` there. Copy the two zips byte for byte into
   `site/downloads/`, and prepend the lines of the release's `SHA256SUMS` asset, byte for
   byte, to the one cumulative release record `releases/SHA256SUMS`, so the newest release's
   lines come first and each release's lines sit together. Then run
   `python3 -I -B tools/gen_hosted.py`, which writes `site/marketplace.json` and
   `site/_redirects` from the record and `tools/redirects_allowlist.txt`, and commit both
   generated files; never edit either by hand. Add one exact `copy` line, marked `required`,
   to `export/public-allowlist.txt` for each zip now staged in `site/downloads/`, and remove
   the line of any zip that has aged out of `site/downloads/`; the record itself is covered by
   that file's optional `releases/SHA256SUMS` line, and `tools/export_lists.py --check` fails
   a staged zip no line names. `tools/check_hosted.py` holds the committed
   files to the record, so a typed zip digest, a stale latest link or a missing staged zip fails
   the suite. The digests on a release's `llms-full.txt` and notes lines are checked against
   nothing offline, since no gate compares those lines with any file, so a wrong one, all
   zeros included, passes the gates; only the `sha256sum -c` run above checks them, in the
   downloaded asset before its lines are copied.
10. Ask the posluns orchestrator, which owns https://posluns.dev/hashes.txt, to add the release:
    send the project, the version, the release date (UTC), the tag, its target commit, the
    artefact location and the SHA-256 of the release's `SHA256SUMS` asset, which
    `sha256sum <dir>/assets/SHA256SUMS` prints, and how to reproduce that digest. Also send
    each zip's name, its SHA-256 as `SHA256SUMS` lists it, and its location as a GitHub release
    asset; posluns owns the format of its lines. Once posluns reports the lines live, fetch
    https://posluns.dev/hashes.txt and compare its `secureconfig` lines for the release with
    those digests; a missing or different line is reported to posluns and corrected.

The released `llms-full.txt` is the committed file, so its repository links point at `main`,
not at the tag, and the body says so. The bundled
`plugin/skills/secureconfig/scripts/update-guides.sh` reads the latest published release, not
`main`: it asks the GitHub API for `releases/latest`, which never names a draft or a
pre-release, accepts only a tag of the form `vN.N.N`, and downloads the manifest and the
guides from `raw.githubusercontent.com` at `refs/tags/<tag>`, so it installs only what passed
the release checks. It refuses a `VERSION` at the tag that differs from the tag, and it never
installs a release older than the installed version.

## Licence

Everything here is licensed under the [Apache License 2.0](LICENSE) (see [NOTICE.md](NOTICE.md)). The AIQT Guardrails material that [`.aiqt/PIN`](.aiqt/PIN) lists (the files vendored under `.aiqt/` and `tools/`, and the AIQT sections adapted into `CLAUDE.md` and `AGENTS.md`) is under the same Apache License 2.0 and keeps its own attribution notices (see [`.aiqt/LICENSE`](.aiqt/LICENSE) and [`.aiqt/NOTICE`](.aiqt/NOTICE)). The site template's copied files are Copyright 2026 Jeff Posluns and under the same Apache License 2.0, with 3 exceptions, which [NOTICE.md](NOTICE.md) records. The template's 4 fonts, under `site/assets/baseline/fonts/`, and the card builder's Inter fonts, under `.baseline/card-fonts/`, are under the SIL Open Font License 1.1, and the template's GitHub, LinkedIn and ORCID marks, under `site/assets/baseline/marks/`, are their owners' trademarks; these files are never edited. The project names the template's logos carry and the projects' domain names are the projects' own names and marks, for which the Apache License 2.0 grants no permission beyond what its section 6 allows. Submitting a contribution means licensing it under the Apache License 2.0 (its section 5); a change to the AIQT Guardrails material also carries a `LOCAL PATCH` notice in the file (its section 4(b)) and is recorded in `.aiqt/PIN`.
