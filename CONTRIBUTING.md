# Contributing

Corrections, suggestions and new guides are welcome.

## How to reach the project

- **Report an error.** Open a GitHub issue. Name the guide, the line, what is wrong and the vendor page that shows it. A wrong setting that could leave a reader exposed is a security report: send it through a channel that [SECURITY.md](SECURITY.md) lists, not a public issue.
- **Ask for a guide.** Add one file to [requests/](requests/README.md) from its template, one application per pull request. An issue that names the application works too.
- **Suggest a change.** Open a pull request. Keep it to one subject, and link the vendor page behind each changed line.

Jeff Posluns is the project's lead maintainer; reaching Jeff any other way also works.

## What happens to a pull request

The maintainer reviews it. An accepted change ships with the next release.

## Scope

This repository covers deployment exposure: TLS, authentication, MFA, secret handling, and network exposure for services that AI-assisted projects commonly run. General application security (injection, deserialization, business logic) is out of scope; the guides point to OWASP resources for that, and the [OWASP Top 10 for LLM Applications](https://genai.owasp.org/llm-top-10/) covers LLM-specific application risks such as prompt injection.

## What a guide needs

The guides cite these rules by number.

1. **Verified syntax.** Every configuration line, flag and variable name comes from the vendor's documentation, and the guide links that page in a "Sources (checked <month year>)" section. Text that depends on a version says which one. Whether a control exists at all is read from the vendor's reference, not from a quickstart.
2. **The standard structure.** A short risk statement, numbered setup steps (bind privately, TLS, authentication, MFA where viable), a Verify section with checks the reader can run, and Sources. A guide that covers several tools uses one section per tool. Placeholders are reserved names and addresses such as `example.com` and `203.0.113.10`. The spelling is Oxford English with `-ize`, and quoted vendor text is never respelled.
3. **Honesty over coverage.** Where a tool has no native control, the guide says so and shows how to put a login or TLS in front of it. It never invents an option.
4. **Working links.** Cite the vendor's own pages, not blog posts. A vendor's announcement counts when it is the authoritative statement of a change.
5. **Verify steps that tell the two states apart.** A check must give one result on the exposed state and another on the fixed state. Each step says **DEMONSTRATED:** when it ran against both states, or **REASONED:** when it rests on the vendor's documented behaviour. A reasoned step names what was missing for a real run and is never presented as verified.
6. **Safe blocks to paste.**
   - No angle-bracket placeholder stands in a shell block, because a shell reads `<name>` as a redirection.
   - A block that probes a host takes the reader's value on one `set --` line inside a subshell, and refuses to run while the placeholder is still there.
   - A block reports its result in its exit status: 0 for a pass or for an observation it says it cannot classify, 1 for a finding, 2 when it refuses to run, and 3 for a failed or inconclusive check. Some older blocks do not follow this yet, so read the printed result too.
   - Every Verify block assumes a fresh shell, such as one started with `bash --norc --noprofile -i`, because a variable or option from the reader's own shell can change what a block does.
7. **Secrets stay off the command line.** Other local accounts can read a command's arguments while it runs, so a block gives curl a password, token, key or signed URL on standard input.
   - The `read` exception: a block may ask for a secret at a hidden prompt and keep it in one variable inside its subshell, never exported. Paste the secret alone at the prompt.
   - The second exception, the environment: a tool that offers no standard input for the secret, but reads it from its environment, gets it as an assignment in front of that one command. The secret stays readable in `/proc/<pid>/environ` while the tool runs, and the guide says so.
   - The third exception, the command line: only for a tool that takes the secret in no other way, shown from the vendor's source at a pinned version, and only with a short-lived credential on a host whose accounts are trusted with it. It never covers curl.
   - A block that handles a secret assumes a clean shell: one started fresh, with startup files the reader trusts and no inherited trap, function or alias that could read the secret. The guide says so at the block.
8. **Accepted characters are spelled out.** A check that accepts or refuses input lists each character it accepts. In some languages and shells, a range such as `[a-z]` also matches letters outside ASCII. A named class such as `[[:space:]]` in a list of refused characters is sound in any locale, because a locale that widens the class only refuses more.
9. **A check for every new control.** A new setup step that tells the reader to bind, restrict, require, disable or rotate something comes with a check in the Verify section that tests it. `common-mistakes.md` has no Verify section and is exempt.

**Fixed flaws.** Where a fixed release exists for a flaw, the guide says what the flaw allows, tells the reader to update to the latest release, and names that release with the month it was checked.

## Licence

Everything here is licensed under the [Apache License 2.0](LICENSE) (see [NOTICE.md](NOTICE.md)). Submitting a contribution means licensing it under the Apache License 2.0 (its section 5).
