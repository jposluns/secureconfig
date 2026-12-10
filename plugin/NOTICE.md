secureconfig
https://github.com/jposluns/secureconfig
Copyright 2026 Jeff Posluns

Licensed under the Apache License, Version 2.0 (LICENSE), with the exceptions below.

AIQT Guardrails material: the files listed in .aiqt/PIN and the AIQT sections of CLAUDE.md and
AGENTS.md, by Jeff Posluns, are under the same Apache License 2.0 and carry their own attribution
notices in .aiqt/NOTICE, which travels with them (see also .aiqt/LICENSE).

Site template: the shared site template (baseline 1.17.0, https://posluns.ca/baseline/) is Copyright 2026 Jeff Posluns and is licensed under the Apache License, Version 2.0, with 3 exceptions; its licence text and its NOTICE.md travel with the copied files. The fonts Newsreader, Public Sans, JetBrains Mono and Dancing Script and, where present, the card builder's Inter fonts are licensed by their authors under the SIL Open Font License 1.1; each font's licence file travels with its font files. The GitHub Invertocat, the LinkedIn [in] bug and the ORCID iD icon are trademarks of their owners, used under their owners' published terms as recorded in the NOTICE.md that travels with the marks, and are not covered by the Apache License 2.0 grant. The project names that the logos carry (SecureConfig, OPFiles, AuditThis, CleanLanguage, AIQT, GRC Library, VendorReplies and NodeKeeper) and the projects' domain names are the projects' own names and marks, for which the Apache License 2.0 grants no permission beyond what its section 6 allows.

In this repository the template's assets/baseline/ folder is site/assets/baseline/, copied
unchanged and pinned in .baseline/pin.toml. The template's palette gate, tools/check_palette.py,
is copied unchanged to .baseline/check_palette.py and pinned there; it is not served. The
template's overflow check, tools/check_overflow.js, is copied unchanged to
.baseline/check_overflow.js and pinned there; it is not served either. The template's card
builder is copied unchanged to .baseline/build_card.js, and its Inter fonts, with
inter-LICENSE.txt, to .baseline/card-fonts/; they are pinned there and are not served. This
site's own files, not pinned, are .baseline/site-card.toml, the card builder's data file, and
site/favicon.ico, served at /favicon.ico, which the card builder built from that data file. The
licence files of the 4 fonts Newsreader, Public Sans, JetBrains Mono and Dancing Script are in
site/assets/baseline/fonts/, the Inter fonts' licence is .baseline/card-fonts/inter-LICENSE.txt,
and the terms of the marks are in site/assets/baseline/marks/NOTICE.md.

The plugin and the skill carry the site's logo, one of the template's logos that its NOTICE.md
item 3 offers under the Apache License 2.0 as artwork, to the extent that any rights exist in
them. scripts/build-plugin.sh copies 2 pinned files, unchanged, to plugin/assets/ and to
plugin/skills/secureconfig/assets/. The first is site/assets/baseline/logos/secureconfig.svg,
copied as secureconfig.svg (SHA-256
a74c1604acb4032e763afe0cf0a9ed9b4e5f4bdb76790d24a3de16a48eda5c1b). The second is
site/assets/baseline/logos/secureconfig-touch.png, renamed only, copied as secureconfig.png
(SHA-256 5897da9f6f9a556358584faee1d33b210a96de56b7ef6177d32a5bd940f0c0c7). The name SecureConfig
that the logo carries is the project's own name and mark, as stated above.
