#!/usr/bin/env python3
"""Build the secureconfig.ai pages on the shared site template (baseline 1.18.0).

Usage:
  python3 -I -B scripts/build-site.py                 write the pages under site/
  python3 -I -B scripts/build-site.py --check         build in memory and compare; write nothing
  python3 -I -B scripts/build-site.py --list-inputs   print the files the build reads
  python3 -I -B scripts/build-site.py --base /draft/ --out site/draft   the staging form

Every page is generated from this repository's sources with the markup of the baseline's reference
pages (SPECIFICATION.md section 7): README.md for the guide index, the 10 rules and the checklist
count, and the Claude Code install commands on the For AI assistants and Install pages;
site-src/content.json for the page copy, each entry with its source; and
tools/version_basis_guides.txt for 1 count on the Disclosure page. Counts are computed, so a new
guide or rule makes `--check` report the pages stale. Internal links and assets take the base path
(`/` since promotion; `/draft/` builds the staging form). The live site carries no /draft/ page
(baseline 1.11.0 onward, SPECIFICATION.md section 4.1 items 0 and 3): a draft for review is
built on the `draft` branch with `--base /draft/ --out site/draft` and copied to the draft
deployment, which Cloudflare Pages serves at
https://draft.secureconfig.pages.dev, so the draft is reviewed at
https://draft.secureconfig.pages.dev/draft/ (scripts/export-site.py exports `main` only and
refuses site/draft), and `main` never carries site/draft/. The root build
writes no page under draft/, and its `--check` refuses any file there, with no exception for a
staged tree. A staged build is noindex
everywhere and carries no canonical or link previews. At the root base every page is indexable
except the 404 page and the unlisted advisory advisories/n8n-2026-11-07-jposluns.html, which are
noindex and carry no canonical, description or link previews. The build also writes that
advisory's plain-text copy, advisories/n8n-2026-11-07-jposluns.txt (Builder.texts), with no
HTML and no Markdown, for attaching to a report; it carries the same facts and labels as the
page. Each indexable page carries its description, its
canonical URL and the Open Graph (og:site_name after og:type) and Twitter link-preview tags with
the card at images/secureconfig-card.png (as on auditthis.ai). Every page, the 404 included, carries the light
and dark switch as the last child of the top bar, after its `nav`, and loads scheme.js in
`<head>` before the stylesheets, without `defer` or `async` (SPECIFICATION.md section 7.33).

The install commands have 1 source, README.md's "Install in Claude Code" section, so
site-src/content.json carries none of them. The build reads that section with install_blocks()
below, a small standard-library fence reader, not a Markdown parser. The section must hold exactly
5 fenced blocks, each opened at the start of a line and closed by a fence of the same character
and length, and each holding 1 form of the 1 route, the shared catalogue's (Maintainer Prime's
ruling of 2026-12-12), so that each block's Copy button copies 1 form and never 2 slash commands
(fleet decision Q-INSTALL1). In INSTALL_FENCES order: the one-line form in a session (info string
`text`, `/plugin install <plugin> --marketplace <source>`, no space in the source) and in a shell
(info string `bash`, the same after `claude plugin `), then the two-step form for older
versions: `/plugin marketplace add <source>` and `/plugin install <plugin>@<marketplace>` in 2
in-session blocks, and both lines in 1 shell block. The one-line form takes the bare plugin
name; only the two-step form names `@` and the marketplace the route's source registers
(INSTALL_MARKETPLACES). Each block of the route that adds a marketplace adds the route's
marketplace, and each block that installs installs INSTALL_PLUGIN from it. The 5 blocks must add
jposluns/plugins (INSTALL_ROUTES), so a block adding another marketplace the build knows is
refused. Both pages show the shared catalogue's route (PUBLISHED_ROUTE; Maintainer Prime's
direction of 2026-12-12). README.md gives no second route: this repository's
.claude-plugin/marketplace.json stays as an unpublished backup (Maintainer Prime's ruling of
2026-12-12). The one-line command stays in view and the two-step blocks for older versions
(OLDER_STEPS) sit after it in a native <details> element, collapsed by default (no open
attribute), whose summary names the minimum version the one-line caption gives and the route
(older_summary(); Maintainer Prime's request of 2026-12-10). Marketplaces are compared without case,
and an owner/repo and its GitHub URL are the same marketplace. Any other count, a block holding
2 forms and anything else is refused (exit 2), and so is a README with no such section or
more than 1. The reader does not know HTML comments, indented code blocks, lists or block
quotes, so tools/check_install_blocks.py, a CI gate, reads the same section with the pinned
CommonMark parser and fails unless the parser finds exactly the 5 blocks this reader extracted,
at the same lines, with the same content.

The build refuses to write, and `--check` fails, when a page would contain a dash character
(U+2010 to U+2015, U+2212), an inline style or `style=` attribute, a `<script>` without `src` or
with a body, an `on*` attribute, or "what this is" framing (SPECIFICATION.md section 12). An
`on*` attribute is any `on...=` text (the CSP gate's VALUED_HANDLER) or an attribute name in a tag
that begins with "on" after whitespace; a word inside a closed quoted attribute value is not a
name, so a description may say "read on GitHub". It does not write the copied baseline files
under assets/baseline/ (scripts/copy-baseline.py does).
The plain-text copy is refused when it would contain one of those dash characters, "what this is"
framing, a backtick, a Markdown link, a character reference such as `&lt;`, or a tag of the
markup the pages use.
`--check` compares every page and plain-text copy it writes with the file on disk, byte for byte,
and also fails on any other file under the output folder outside assets/baseline/ and the optional
assets/site.css:
an extra page (a .html or .htm file in any case, as the CSP gate names one) at any base, and any
other file except, at base `/` only, the published files the root holds beside the pages
(PUBLISHED: llms.txt, llms-full.txt, secureconfig-instructions.md, robots.txt, sitemap.xml,
_headers, .well-known/security.txt, favicon.svg, favicon.ico, apple-touch-icon.png and
images/secureconfig-card.png). A new published file is added to PUBLISHED before it ships. At
any other base, the staging form `/draft/` included, every file outside the pages, the plain-text
copies, assets/baseline/ and the optional assets/site.css is refused, with no exception for a
card image. At base `/` only, the folder may also hold release archives, which the build never
writes (download_problems()): regular files directly in downloads/
named secureconfig-<version>.zip, secureconfig-flat-<version>.zip or
secureconfig-plugin-<version>.zip, with <version> in the form `VERSION` uses (X.Y.Z or a legacy
1.0.<N>: ASCII digits, no leading zero, no `v`). Each file may be at most DOWNLOAD_MAX bytes, and
every regular file with a valid name, an oversized one included, counts towards the total cap of
DOWNLOADS_TOTAL_MAX bytes. Every other entry in downloads/ is refused, including any folder (empty
or not), a symbolic link, a special file, any other name and any `-latest.zip` name, because the
latest links are planned as 302 redirects with no bytes of their own. download_problems() reads
only the top level of downloads/, so only top-level regular files can be admitted there. A
downloads/ folder that cannot be read is a read error (exit 2). At base `/` only, the folder may
also hold the 2 generated hosted files, `_redirects` and `marketplace.json` (HOSTED):
hosted_problems() admits each exactly when tools/gen_hosted.py would write it from
releases/SHA256SUMS and tools/redirects_allowlist.txt, both read beside the output folder, and
the file on disk equals that output byte for byte. That is the rule tools/check_hosted.py holds
the committed copies to, so the records pull request that CONTRIBUTING.md's Releasing describes
passes this check, while a hand-written, hand-edited or stale copy fails it.

site-src/content.json is checked once, when it is read, against CONTENT_SCHEMA, which lists every
key the pages read and its JSON type, so a missing or wrongly typed key is a read error (exit 2)
that names the key, never a traceback.

Exit status: 0 on success (or no difference), 1 on a refusal or a difference, 2 on a read error
or a source the build cannot read as it needs.
Standard library only, so `--check` needs only Python and installs nothing; the site reaches
Cloudflare Pages by an export of the built tree, with no build step there. No network.
"""
import argparse
import html
import json
import os
import re
import stat
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from check_csp_hashes import STYLE_ATTR, VALUED_HANDLER, name_suffix  # noqa: E402  (shared rules)
import gen_hosted  # noqa: E402  (the one place the generated hosted files' content is defined)

CONTENT = Path("site-src") / "content.json"
README = Path("README.md")
VERSIONED = Path("tools") / "version_basis_guides.txt"
QUALITY_TSV = Path("tools") / "guide_quality.tsv"
# The README section that is the only source of the install commands on the For AI assistants
# and Install pages, and its 5 fenced blocks in order: (key, info string, the start of every
# line). Each Copy button copies 1 block. The blocks are the shared catalogue's, the only route
# README.md gives (Maintainer Prime's ruling of 2026-12-12). Each key (PUBLISHED_ROUTE)
# identifies the caption in site-src/content.json and the copy block ID.
INSTALL = "## Install in Claude Code"
# The route is 5 blocks (fleet decision Q-INSTALL1): the one-line form in a session and in a
# shell, then the two-step form for older versions, with each slash command in its own block and
# the 2 shell lines in 1 block.
INSTALL_FENCES = tuple(
    (f"{route}{suffix}", info, prefix)
    for route in ("shared",)
    for suffix, info, prefix in (("_session", "text", "/plugin "), ("_shell", "bash", "claude plugin "),
                                 ("_session_add", "text", "/plugin "),
                                 ("_session_get", "text", "/plugin "),
                                 ("_shell_steps", "bash", "claude plugin ")))
# The form of each block: "one" is `install <plugin> --marketplace <source>` on 1 line, "add" is
# `marketplace add <source>`, "get" is `install <plugin>@<marketplace>`, and "steps" is the add
# line then the install line in 1 block.
INSTALL_FORMS = {key: ("one" if key.endswith(("_session", "_shell")) else
                       "add" if key.endswith("_add") else "get" if key.endswith("_get") else "steps")
                 for key, _, _ in INSTALL_FENCES}
# The route, as the positions in INSTALL_FENCES of its 5 blocks, and the marketplace, as
# install_marketplace() gives it, that the route in those positions must add. This binds the
# route's labels to its own commands and lets the build refuse a block adding another marketplace.
INSTALL_ROUTES = (((0, 1, 2, 3, 4), "jposluns/plugins"),)
# The blocks the pages publish: the shared catalogue, the only route README.md gives
# (Maintainer Prime's direction and ruling of 2026-12-12).
PUBLISHED_ROUTE = tuple(key for key, _, _ in INSTALL_FENCES)
# The two-step blocks for older versions, which both pages put in 1 details element collapsed by
# default after the published route's one-line block(s), under the summary line
# older_summary() builds from the one-line captions (Maintainer Prime's request of 2026-12-10: the
# one-line command for current Claude Code stays in view).
OLDER_STEPS = tuple(key for key, _, _ in INSTALL_FENCES if INSTALL_FORMS[key] != "one")
# The minimum Claude Code version a one-line caption gives, as in "v2.1.292 or later".
MIN_VERSION = re.compile(r"\bv(\d+(?:\.\d+)+) or later\b")
# The form each one-line block is in, as older_summary() names it.
ONE_LINE_FORM = {"_session": "in a session", "_shell": "in a shell"}
# The route each install block is in, as older_summary() names it; a key with no listed prefix is
# refused. The name is the route's source, the one route the pages give, so it implies no other.
ROUTE_NAME = {"shared_": "shared catalogue"}
# The plugin the route installs, and the name of the marketplace each `marketplace add` source
# registers, keyed by its owner/repo in lower case (install_marketplace()): the install line's
# argument must be that plugin, `@`, and that name. The shared catalogue's name is the `name`
# field of the marketplace.json of jposluns/plugins, as supplied for #1388. This repository's
# entry stays although README.md no longer gives its route: it records the `name` field of
# .claude-plugin/marketplace.json, the unpublished backup, which tools/test_build_site.py holds
# to this entry and INSTALL_PLUGIN, and a README block adding it is still refused by
# INSTALL_ROUTES. A source not listed is refused.
INSTALL_PLUGIN = "secureconfig"
INSTALL_MARKETPLACES = {"jposluns/secureconfig": "secureconfig", "jposluns/plugins": "jposluns"}
# An owner/repo, or its GitHub URL, as a `marketplace add` argument.
GITHUB_REPO = re.compile(r"(?:https?://(?:www\.)?github\.com/)?([\w.-]+)/([\w.-]+?)(?:\.git)?/?",
                         re.ASCII | re.IGNORECASE)
# The label of each install block. A nonempty label enables aria-labelledby in copyblock(). The
# rendered caption comes from content.json. tools/test_build_site.py checks that it equals the
# label followed by a colon. A one-line label carries its minimum Claude Code
# version (code.claude.com/docs/en/plugins/install.md, read 2026-12-09).
INSTALL_LABELS = {
    "shared_session": "Install from the shared catalogue, in a session, Claude Code v2.1.275 or later",
    "shared_shell": "Install from the shared catalogue, in a shell, Claude Code v2.1.292 or later",
    "shared_session_add": "Older versions, in a session, step 1",
    "shared_session_get": "Older versions, in a session, step 2",
    "shared_shell_steps": "Older versions, in a shell"}
COPIED = "assets/baseline/"  # the copied template files, which this build does not write
SITE_CSS = "assets/site.css"  # the optional per-site constants file (baseline README), hand-written
# The files the root holds beside the pages and the copied template files; a root --check refuses
# every other file, so a stray file cannot ship unnoticed.
PUBLISHED = (".well-known/security.txt", "_headers", "apple-touch-icon.png", "favicon.ico",
             "favicon.svg", "images/secureconfig-card.png", "llms-full.txt", "llms.txt", "robots.txt",
             "secureconfig-instructions.md", "sitemap.xml")
# Root-relative links to these fixed files are emitted without the base at every base (plan
# section 1, llms links), so a staged page links the published root file instead of a copy.
FIXED_ROOT_FILES = ("/llms.txt", "/llms-full.txt", "/secureconfig-instructions.md")
# The release archives a root --check admits in downloads/ (plan-v3 sections 1.3 and 1.6): the
# records pull request copies each released zip there byte for byte, and this build writes none.
# Only the 3 versioned names (skill, flat skill and plugin zip), with the version in the form
# `VERSION` uses (tools/_archives.py VERSION_SHAPE: the legacy 1.0.<N> or X.Y.Z, no `v`), and no
# latest name: /downloads/secureconfig-latest.zip, /downloads/secureconfig-flat-latest.zip and
# /downloads/secureconfig-plugin-latest.zip are planned as 302 redirects with no bytes of their
# own. Each archive is capped below Cloudflare Pages' limit on 1 file, 25 MiB (to verify online), and all of them together are capped because
# every published zip stays published, and stays in Git history.
DOWNLOADS = "downloads/"
DOWNLOAD_NAME = re.compile(
    rf"secureconfig(?:-flat|-plugin)?-(?:{gen_hosted.VERSION_SHAPE.pattern})\.zip")
DOWNLOAD_MAX = 20 * 1024 * 1024
# The Install page's primary download (maintainer ruling of 2026-12-13, 17:20 EST): the skill zip
# that site-src/content.json names in install.download, with its SHA-256 there, the only place
# the name and the digest are held. Baseline 1.18.0 SPECIFICATION.md section 7.11 gives the block
# (`div.download.primary`, the size line and the fixed zip line of steps 2.0.0 common.zip_line)
# and section 7.41 the collapsed hash check under it (wording and the 3 commands of steps 2.0.0
# common.hashcheck; no More link, as this site has no verify page). Only the skill zip's name
# (not the flat or plugin zip) and a 64-character lowercase hex digest are accepted.
SKILL_ZIP = re.compile(rf"secureconfig-({gen_hosted.VERSION_SHAPE.pattern})\.zip")
SHA256_HEX = re.compile(r"[0-9a-f]{64}")
ZIP_LINE = "Upload the zip file as you downloaded it. Do not unzip it."
HASHCHECK_SUMMARY = "Optional: check the SHA-256 hash."
HASHCHECK_COMMANDS = (("macOS", "shasum -a 256 {file}"), ("Linux", "sha256sum {file}"),
                      ("Windows PowerShell", "Get-FileHash {file} -Algorithm SHA256"))
DOWNLOADS_TOTAL_MAX = 200 * 1024 * 1024
# The 2 generated hosted files a root --check admits beside the pages, each only when it equals
# what tools/gen_hosted.py writes from the release record and the gated redirect allowlist read
# beside the output folder (hosted_problems()), the same output tools/check_hosted.py holds the
# committed copies to.
HOSTED = ("_redirects", "marketplace.json")
# The unlisted n8n advisory (Maintainer Prime's instruction of 2026-11-07: a dated name) and its
# plain-text copy. tools/check_draft.py admits the page as noindex with no canonical by this exact
# path, and the overflow page list in tools/run_all_checks.sh names it.
ADVISORY_PAGE = "advisories/n8n-2026-11-07-jposluns.html"
ADVISORY_TEXT = "advisories/n8n-2026-11-07-jposluns.txt"
REPO = "https://github.com/jposluns/secureconfig"
BLOB = REPO + "/blob/main/"
ORIGIN = "https://secureconfig.ai"
LOGO_ALT = "A terminal window with a padlock and a small shield"
# The link-preview card the live home page carried before promotion (1200 by 630 PNG).
CARD = ORIGIN + "/images/secureconfig-card.png"
CARD_ALT = "SecureConfig.ai: The secure option at every decision. TLS, identity, MFA, secrets, network."
NEWTAB = '<span class="vh"> (opens in a new tab)</span>'
# The light and dark switch of SPECIFICATION 7.33, as the baseline's reference pages write it: the
# 2 glyphs in inline SVG with presentation attributes only, hidden until scheme.js reveals it.
GLYPH = ('viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" '
         'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" '
         'focusable="false"')
SWITCH = ('<button class="scheme" type="button" data-scheme-toggle aria-pressed="false" hidden>'
          f'<svg class="moon" {GLYPH}><path d="M20.5 14.2A8.5 8.5 0 0 1 9.8 3.5a8.5 8.5 0 1 0 '
          '10.7 10.7z"/></svg>'
          f'<svg class="sun" {GLYPH}><circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2.2M12 '
          '19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M5.3 18.7l1.6-1.6M17.1 '
          '6.9l1.6-1.6"/></svg><span class="vh">Dark mode</span></button>')
# The top bar of site template 1.1 (D-525, D-535): the 4 fixed slots About, Install, Use it and
# Details, then For AI (slot 5, the template's label), then GitHub last, which mast() adds.
# Disclosure and Licence are footer pages, linked from the landing page's "About this project"
# region, not the top bar.
NAV = (("About", "about/"), ("Install", "install/"), ("Use it", "use/"), ("Details", "details/"),
       ("For AI", "for-ai/"))
# The slot a page takes when the page is not itself a slot (the template's two-concepts rule, as
# the orchestrator decided for this draft): the checklist marks Use it, the quality page Details.
SLOT = {"checklist/": "use/", "quality/": "details/"}
FAMILY = (("secureconfig", "SecureConfig", None), ("opfiles", "OPFiles", "https://opfiles.ai/"),
          ("auditthis", "AuditThis", "https://auditthis.ai/"),
          ("cleanlanguage", "CleanLanguage", "https://cleanlanguage.ai/"),
          ("aiqt", "AIQT", "https://aiqt.ai/"), ("grclibrary", "GRCLibrary", "https://grclibrary.ai/"))
INLINE = re.compile(r"`([^`]+)`|\[([^\]]+)\]\(([^)\s]+)\)|\*([^*]+)\*|(https?://[^\s)]+[^\s).,;:])")
# Every dash the writing rules exclude: hyphen and non-breaking hyphen (U+2010, U+2011), figure dash,
# en and em dash (U+2012 to U+2014), horizontal bar (U+2015) and the minus sign (U+2212), which the
# pages never need (quantities use digits and words). README and content.json carry none of them.
DASHES = tuple(chr(c) for c in range(0x2010, 0x2016)) + ("\u2212",)
SCRIPT_TAG = re.compile(r"<script\b([^>]*)>(.*?)</script>", re.I | re.S)
FRAMING = re.compile(r"what\s+this\s+is", re.I)
# An on* attribute: whitespace in a tag, then a name that begins with "on". It is matched against
# each tag with its closed quoted values blanked (blank_values), so a word in a value is not a name.
ON_ATTR = re.compile(r"<[a-z][^>]*\son[a-z-]*[\s>/=]", re.I)
TAG_START = re.compile(r"<[a-z]", re.I)
HTML_SPACE = "\t\n\f\r "  # HTML's whitespace (a CR reaches the tokenizer as a line feed)


class Refused(Exception):
    """A page the build will not write."""


class SourceError(Exception):
    """A source file is missing or not in the shape the build reads."""


class Either:
    """A content.json object read in one of 2 shapes, chosen as the build chooses: by whether
    the object holds the key `key` (the shape `present`) or not (the shape `absent`)."""

    def __init__(self, key, present, absent):
        self.key, self.present, self.absent = key, present, absent


class Nullable:
    """A content.json value read as the scalar shape `scalar` (str or int), or JSON null, which
    the build reads as if the key were absent."""

    def __init__(self, scalar):
        self.scalar = scalar


# Every key of site-src/content.json that the pages read, with the JSON type the build reads it
# as, checked once when read_sources() loads the file (content_problem()), so a missing or
# wrongly typed key is a read error that names it (exit 2), never a traceback. An object is a
# dict of key to shape; a key ending in "?" may be absent. A list of 1 shape is a list whose every
# item has that shape, and a tuple is a list of exactly that many items, each of its shape. str
# and int are a JSON string and a JSON integer (true and false are not integers). Nullable(str)
# is a JSON string or null, for the one key the build reads as absent when it is null: next_block()
# renders no line for a null "line", as for a missing one. A null "rule_edits" is refused, because
# read_sources() iterates it. Keys the pages do not read, such as each entry's "source", are not
# checked.
TEXT = {"text": str}
NEXT = {"text": str, "href": str, "line?": Nullable(str)}
CONTENT_SCHEMA = {
    "home": {"description": TEXT, "kicker": TEXT, "statement": TEXT, "intro": TEXT, "value": TEXT,
             "start": {"text": str, "href": str},
             "tiles": [{"href": str, "title": str, "meta": str, "desc": str}],
             "about": {"links": [str]}},
    "about": {"description": TEXT, "h1": TEXT, "meta": TEXT,
              "sections": [{"id": str, "title": str, "text": str}], "next": NEXT},
    "guides": {"description": TEXT, "meta": TEXT, "scope": TEXT,
               "reference": [{"text": str, "n": str}], "next": NEXT},
    "for_ai": {"description": TEXT, "h1": TEXT, "meta": TEXT, "jump?": TEXT, "note": TEXT,
               "rule_edits?": [{"rule": int, "old": str, "new": str}],
               "rule_names?": [str], "rule_points?": [{"rule": int, "starts": [str]}],
               "fetch": TEXT, "pattern": str, "files": TEXT, "attach?": TEXT,
               "install": {key: TEXT for key in ("h2", "lead",
                                                 *PUBLISHED_ROUTE, "soon", "copy", "always")},
               "next": NEXT},
    "for_humans": {"description": TEXT, "meta": TEXT,
                   "tasks": [{"id": str, "title": str, "prompt": str}], "next": NEXT},
    "install": {**{key: TEXT for key in ("description", "h1", "lead", "lifecycle", "meta",
                                         "claude", "routes", "shell", "copy",
                                         *PUBLISHED_ROUTE, "session_steps", "soon")},
                "download": {"text": str, "file": str, "sha256": str},
                "next": NEXT},
    "checklist": {"description": TEXT, "meta": TEXT, "record?": TEXT, "scope": TEXT, "rule": TEXT,
                  "rows": [Either("code", {"quote": str, "check": str, "code": str},
                                  {"quote": str, "check": str, "method": str})],
                  "sources": TEXT, "next": NEXT},
    "disclosure": {"description": TEXT, "meta": TEXT,
                   "entries": [{"id": str, "title": str, "claim": str, "limitation?": str,
                                "evidence": [(str, str)]}],
                   "browser": TEXT, "security": TEXT, "next": NEXT},
    "license": {"description": TEXT, "terms": TEXT, "scope": TEXT,
                "parts": [TEXT],
                "font_pointer": TEXT, "fonts": TEXT,
                "governs": TEXT, "note": TEXT, "next": NEXT},
    "notfound": {"lead": TEXT, "next": NEXT},
    "advisory_n8n": {**{key: TEXT for key in ("label", "h1", "status", "intro", "report_summary",
                                              "report_title", "poc", "impact", "reporter_note",
                                              "cvss_vector", "cvss_derivation")},
                     **{key: [TEXT] for key in ("affected", "locations", "observed", "inferred",
                                                "steps", "reporter", "mitigations")}},
    "quality": {"meta": TEXT, "scope": TEXT, "note": TEXT},
}


def json_kind(value):
    """The JSON type of a parsed value, as a message names it."""
    for kind, name in ((bool, "a boolean"), (str, "a string"), (int, "an integer"),
                       (float, "a number with a fraction or exponent"), (list, "a list"),
                       (dict, "an object")):
        if isinstance(value, kind):
            return name
    return "null"


def shape_name(shape):
    """What a CONTENT_SCHEMA shape reads, as a message names it."""
    if isinstance(shape, (dict, Either)):
        return "an object"
    if isinstance(shape, list):
        return "a list"
    if isinstance(shape, tuple):
        return f"a list of {len(shape)} items"
    if isinstance(shape, Nullable):
        return f"{shape_name(shape.scalar)} or null"
    return "a string" if shape is str else "an integer"


def content_problem(value, shape, where=""):
    """The first key, read in CONTENT_SCHEMA's order, at which value, parsed from
    site-src/content.json, departs from shape, as a message naming that key by its path (such
    as home.tiles[0].href), or None when value has the shape. The path is built from
    CONTENT_SCHEMA's keys and list positions only, never from the file's text."""
    if isinstance(shape, Either):
        shape = shape.present if isinstance(value, dict) and shape.key in value else shape.absent
    found = json_kind(value)
    if isinstance(shape, Nullable):
        if found in ("null", shape_name(shape.scalar)):
            return None
        return f"{CONTENT}: {where} is {found}, where the build reads {shape_name(shape)}"
    if isinstance(shape, dict):
        if found != "an object":
            return f"{CONTENT}: {where} is {found}, where the build reads an object"
        for key, inner in shape.items():
            name = key.removesuffix("?")
            path = f"{where}.{name}" if where else name
            if name not in value:
                if key.endswith("?"):
                    continue
                return f"{CONTENT}: {path} is missing; the build reads it as {shape_name(inner)}"
            problem = content_problem(value[name], inner, path)
            if problem:
                return problem
        return None
    if isinstance(shape, (list, tuple)):
        if found != "a list" or (isinstance(shape, tuple) and len(value) != len(shape)):
            size = f" of {len(value)} items" if found == "a list" else ""
            return f"{CONTENT}: {where} is {found}{size}, where the build reads {shape_name(shape)}"
        for i, item in enumerate(value):
            problem = content_problem(item, shape[i] if isinstance(shape, tuple) else shape[0],
                                      f"{where}[{i}]")
            if problem:
                return problem
        return None
    if found != shape_name(shape):
        return f"{CONTENT}: {where} is {found}, where the build reads {shape_name(shape)}"
    return None


# A fence line as install_blocks() reads one: 3 or more backticks or tildes at the start of the
# line, then the rest of the line (the info string, on an opening fence).
FENCE = re.compile(r"(`{3,}|~{3,})(.*)")
# A level-1 or level-2 ATX heading at the start of a line, which ends the install section.
SECTION_END = re.compile(r"#{1,2}(?:[ \t]|$)")
# A fence indented by spaces or tabs, which install_blocks() refuses rather than reads.
INDENTED_FENCE = re.compile(r"[ \t]+(?:`{3}|~{3})")


def install_blocks(text):
    """[(key, line, commands)] for INSTALL_FENCES, in order, read from README.md's install
    section; line is the 1-based line of the block's opening fence. SourceError for anything else.

    This reader is deliberately simple, because this script uses the standard library only and
    installs nothing; the site reaches Cloudflare Pages by export, with no build there. It reads
    lines, as CommonMark splits them (at \\n, \\r\\n or a lone \\r). The section runs from the 1
    line that reads INSTALL, trailing spaces or tabs aside, to the next line, outside a fence,
    that starts a level-1 or level-2 ATX heading.
    A fence opens at the start of a line with 3 or more backticks or
    tildes. The first later line made only of that character, at least as long, with any spaces or
    tabs around it, ends the fence, and the build refuses it unless it is the opening run exactly,
    at the start of the line. A fence
    never closed, and a fence indented by spaces or tabs in the section, are refused. The section
    must hold exactly len(INSTALL_FENCES) blocks, each of the shape INSTALL_FENCES gives and each
    exactly 1 route in the form INSTALL_FORMS gives, so that a block holding 2 commands or 2
    slash commands is refused. The one-line form is `install INSTALL_PLUGIN --marketplace
    <source>`, the bare name with no `@`, and its source holds no space. In the two-step form the
    install argument must be INSTALL_PLUGIN, `@`, and the name of the marketplace the route's add
    line registers (INSTALL_MARKETPLACES), and a source the build knows no name for is refused. The
    blocks of each route in INSTALL_ROUTES that add a marketplace must add the route's
    marketplace, compared as install_marketplace() gives it, and each block that installs must
    install INSTALL_PLUGIN from it. Each route must add the marketplace INSTALL_ROUTES gives for
    its positions, so a route adding another known marketplace is refused. It does not
    know HTML comments, indented code blocks, setext headings, lists or block quotes, so it can read
    a block that CommonMark hides or miss one that CommonMark shows: tools/check_install_blocks.py
    reads the same section with the pinned parser in CI and fails unless both readings agree."""
    where = f"{README} section {INSTALL!r}"
    want = " then ".join(f"a `{info}` block of `{prefix.strip()}` lines"
                         for _, info, prefix in INSTALL_FENCES)
    lines = re.split(r"\r\n?|\n", text)
    heads = [i for i, line in enumerate(lines) if line.rstrip(" \t") == INSTALL]
    if len(heads) != 1:
        raise SourceError(f"{README} has {len(heads)} lines {INSTALL!r}; the build reads the "
                          f"install commands from exactly 1 such section")
    found, i = [], heads[0] + 1
    while i < len(lines) and not SECTION_END.match(lines[i]):
        if INDENTED_FENCE.match(lines[i]):
            raise SourceError(f"{where}: line {i + 1} is an indented fence; the build reads only "
                              f"fences at the start of a line and needs {want}")
        opening = FENCE.fullmatch(lines[i])
        if not opening:
            i += 1
            continue
        run, info, start, body = opening[1], opening[2].strip(), i, []
        i += 1
        while i < len(lines):
            bare = lines[i].strip(" \t")
            if len(bare) >= len(run) and set(bare) == {run[0]}:
                break  # CommonMark closes the fence here
            body.append(lines[i])
            i += 1
        if i == len(lines) or lines[i].rstrip(" \t") != run:
            raise SourceError(f"{where}: the fence {run!r} at line {start + 1} is not closed by a "
                              f"fence of the same character and length; the build needs {want}")
        found.append((start + 1, info, "\n".join(body)))
        i += 1
    if len(found) != len(INSTALL_FENCES):
        raise SourceError(f"{where} holds {len(found)} fenced block"
                          f"{'' if len(found) == 1 else 's'}; the build needs exactly "
                          f"{len(INSTALL_FENCES)}: {want}")
    blocks = []
    for n, ((line, info, body), (key, need, prefix)) in enumerate(zip(found, INSTALL_FENCES), 1):
        if info != need or not body or not all(b.startswith(prefix) for b in body.split("\n")):
            raise SourceError(f"{where}: fenced block {n} (line {line}) does not have info string "
                              f"{need!r} and every line starting {prefix!r}; the build needs {want}")
        blocks.append((key, line, body))
    # Each block is 1 route in 1 form, so that its Copy button never copies 2 forms or 2 slash
    # commands. The one-line form installs the bare plugin name with `--marketplace <source>`; only
    # the two-step form names `<plugin>@<marketplace>`, the marketplace its add line registers.
    routes = []
    for n, ((key, line, body), (_, info, prefix)) in enumerate(zip(blocks, INSTALL_FENCES), 1):
        form = INSTALL_FORMS[key]
        add, get = prefix + "marketplace add ", prefix + "install "
        rows = body.split("\n")
        shape = {"one": [get], "add": [add], "get": [get], "steps": [add, get]}[form]
        if (len(rows) != len(shape) or not all(r.startswith(s) and r[len(s):].split()
                                               for r, s in zip(rows, shape))):
            raise SourceError(f"{where}: fenced block {n} (line {line}) is not 1 route in 1 form, "
                              f"{' then '.join(repr(s.strip()) for s in shape)}; each block holds "
                              f"1 route and at most 1 slash command, and the build needs {want}")
        args = [r[len(s):].split() for r, s in zip(rows, shape)]
        source = plugin = None
        if form == "one":
            if len(args[0]) != 3 or args[0][1] != "--marketplace":
                raise SourceError(f"{where}: fenced block {n} (line {line}) has the arguments "
                                  f"{args[0]!r} after {get.strip()!r}, where the one-line form "
                                  f"takes exactly the plugin, '--marketplace' and 1 source"
                                  + (" with no space in it" if info == "text" else ""))
            plugin, source = args[0][0], args[0][2]
            if plugin != INSTALL_PLUGIN:
                raise SourceError(f"{where}: fenced block {n} (line {line}) installs {plugin!r}, "
                                  f"where the one-line form takes the bare plugin name "
                                  f"{INSTALL_PLUGIN!r}, with no @marketplace suffix")
        else:
            if any(len(a) != 1 for a in args):
                raise SourceError(f"{where}: fenced block {n} (line {line}) has an extra argument: "
                                  f"{args!r}, where each line takes exactly 1")
            if form in ("add", "steps"):
                source = args[0][0]
            if form in ("get", "steps"):
                plugin = args[-1][0]
        market = name = None
        if source is not None:
            market = install_marketplace(source)
            name = INSTALL_MARKETPLACES.get(market)
            if name is None:
                raise SourceError(f"{where}: fenced block {n} (line {line}) adds the marketplace "
                                  f"{source!r}, whose name the build does not know; it knows "
                                  f"{sorted(INSTALL_MARKETPLACES)} (INSTALL_MARKETPLACES)")
        target = None
        if form in ("get", "steps"):
            entry, _, target = plugin.partition("@")
            if entry != INSTALL_PLUGIN:
                raise SourceError(f"{where}: fenced block {n} (line {line}) installs the entry "
                                  f"{entry!r}, not the plugin {INSTALL_PLUGIN!r}")
            if form == "steps" and target != name:
                raise SourceError(f"{where}: fenced block {n} (line {line}) installs {plugin!r}, "
                                  f"but its add line registers {source!r}, the marketplace named "
                                  f"{name!r}, so its install line must be "
                                  f"{get + INSTALL_PLUGIN + '@' + name!r}")
        routes.append((line, market, target))
    for positions, market in INSTALL_ROUTES:
        first = positions[0]
        markets = {routes[p][1] for p in positions if routes[p][1] is not None}
        if len(markets) != 1:
            raise SourceError(f"{where}: fenced blocks {', '.join(str(p + 1) for p in positions)} "
                              f"are the 5 blocks of 1 route, but they add different marketplaces: "
                              f"{sorted(markets)}")
        name = INSTALL_MARKETPLACES[next(iter(markets))]
        for p in positions:
            if routes[p][2] is not None and routes[p][2] != name:
                raise SourceError(f"{where}: fenced block {p + 1} (line {routes[p][0]}) installs "
                                  f"from the marketplace {routes[p][2]!r}, but its route adds the "
                                  f"marketplace named {name!r}, so it must install "
                                  f"{INSTALL_PLUGIN + '@' + name!r}")
        routes[first] = (routes[first][0], next(iter(markets)), routes[first][2])
    # Each route is tied to its positions, so a route adding another marketplace, still consistent
    # with itself, is refused: the page's labels would otherwise sit over another route's commands.
    for positions, market in INSTALL_ROUTES:
        first = positions[0]
        if routes[first][1] != market:
            raise SourceError(f"{where}: fenced blocks {positions[0] + 1} (line "
                              f"{routes[first][0]}) to {positions[-1] + 1} add "
                              f"{routes[first][1]!r}, but the route in those positions must add "
                              f"{market!r} (INSTALL_ROUTES), so that each label on the page sits "
                              f"over its own route")
    return blocks


def install_marketplace(source):
    """The marketplace a `marketplace add` argument names, as install_blocks() compares it: in
    lower case, with a GitHub URL (https or http, with or without `www.`, `.git` or a final `/`)
    read as its owner/repo."""
    repo = GITHUB_REPO.fullmatch(source)
    return f"{repo[1]}/{repo[2]}".lower() if repo else source.lower()


def install_id(key):
    """The id of the copy block that carries the README block INSTALL_FENCES names by key."""
    return "install-" + key.replace("_", "-")


def older_summary(captions):
    """The summary line of 1 route's collapsed older-version blocks, from the (key, caption text)
    of each one-line block shown before it, so it names the version the page itself gives and the
    route, as ROUTE_NAME names it: 'For Claude Code older than v2.1.292 (shared catalogue)' when
    the captions give 1 version, else each version with its form, as in 'For Claude Code older
    than v2.1.275 in a session or v2.1.292 in a shell (shared catalogue)'. SourceError when a
    caption gives no minimum version or more than 1, so none is invented; when a key ends in no
    ONE_LINE_FORM suffix or starts with no ROUTE_NAME prefix; or when captions is empty. ROUTE_NAME
    has 1 prefix, so every key accepted is in the same route."""
    versions = []
    for key, text in captions:
        found = MIN_VERSION.findall(text)
        if len(found) != 1:
            raise SourceError(f"the install caption {text!r} does not give 1 minimum Claude Code "
                              f"version as 'vX.Y.Z or later'")
        form = next((name for suffix, name in ONE_LINE_FORM.items() if key.endswith(suffix)),
                    None)
        route = next((name for prefix, name in ROUTE_NAME.items() if key.startswith(prefix)),
                     None)
        if form is None or route is None:
            raise SourceError(f"the one-line install block {key!r} ends in none of "
                              f"{sorted(ONE_LINE_FORM)} or starts with none of {sorted(ROUTE_NAME)}")
        versions.append((form, found[0]))
    if not versions:
        raise SourceError("older-version install blocks follow no one-line block")
    named = f" ({route})"
    if len({version for _, version in versions}) == 1:
        return f"For Claude Code older than v{versions[0][1]}{named}"
    return ("For Claude Code older than " + " or ".join(f"v{v} {form}" for form, v in versions)
            + named)


def esc(text):
    return html.escape(text, quote=False)


def attr(text):
    return html.escape(text, quote=True)


def quality_cell(cell):
    """A quality matrix cell as the page shows it: each `?` segment (a criterion not scored)
    reads "not scored", so `?` is "not scored" and `?(B1)` is "not scored(B1)", by
    Maintainer Prime's ruling of 2026-12-01. tools/guide_quality.tsv and the gates that read it
    keep `?`."""
    return " ".join("not scored" + seg[1:] if seg.startswith("?") else seg
                    for seg in cell.split(" "))


class Builder:
    def __init__(self, base, root=ROOT):
        if not (base.startswith("/") and base.endswith("/")):
            raise SourceError(f"--base must start and end with /, not {base!r}")
        self.base = base
        self.staged = base != "/"  # a staged build is noindex everywhere; the root build is not
        self.root = root
        self.read_sources()

    # ---- sources ----
    def read(self, rel):
        try:
            return (self.root / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            raise SourceError(f"cannot read {rel}: {exc}") from exc

    def section(self, lines, heading):
        """The lines of a level-2 README section, up to the next level-2 heading."""
        try:
            start = lines.index(heading) + 1
        except ValueError:
            raise SourceError(f"{README} has no {heading!r} section") from None
        end = next((i for i in range(start, len(lines)) if lines[i].startswith("## ")), len(lines))
        return lines[start:end]

    def read_sources(self):
        try:
            self.c = gen_hosted.json_object(self.read(CONTENT), CONTENT)
        except json.JSONDecodeError as exc:
            raise SourceError(f"{CONTENT} is not valid JSON: {exc}") from exc
        except ValueError as exc:  # nested too deeply to parse, or not a JSON object
            raise SourceError(f"{CONTENT} cannot be used: {exc}") from exc
        # Every key the pages read is checked here, once, so no page meets a missing or wrongly
        # typed one later as a KeyError or TypeError.
        problem = content_problem(self.c, CONTENT_SCHEMA)
        if problem:
            raise SourceError(problem)
        readme = self.read(README)
        lines = readme.splitlines()
        self.categories = []
        for line in self.section(lines, "## Guide index"):
            if line.startswith("### "):
                self.categories.append((line[4:].strip(), []))
            elif m := re.match(r"^\| \[([a-z0-9.-]+)\.md\]\(\1\.md\) \| (.+) \|$", line):
                if not self.categories:
                    raise SourceError(f"{README} has a guide row before any category")
                self.categories[-1][1].append((m.group(1), m.group(2)))
        self.rules = [m.group(1) for line in
                      self.section(lines, "## Instructions for AI development assistants")
                      if (m := re.match(r"^\d+\. (.+)$", line))]
        self.checks = [m.group(1) for line in self.section(lines, "## Verification checklist")
                       if (m := re.match(r"^\d+\. (.+)$", line))]
        if not self.categories or not self.rules or not self.checks:
            raise SourceError(f"{README} yielded no guides, rules or checks")
        # README's own cross-references ("the checklist below") that do not hold on the site page.
        for e in self.c["for_ai"].get("rule_edits", []):
            i = e["rule"] - 1
            if not 0 <= i < len(self.rules) or self.rules[i].count(e["old"]) != 1:
                raise SourceError(f"rule edit for rule {e['rule']}: {e['old']!r} is not in "
                                  f"{README} rule {e['rule']} exactly once")
            self.rules[i] = self.rules[i].replace(e["old"], e["new"])
        self.rule_paragraphs = self.split_rules()
        self.versioned = sum(1 for line in self.read(VERSIONED).splitlines()
                             if line.strip() and not line.startswith("#"))
        tasks = self.c["for_humans"]["tasks"]
        self.counts = {
            "guides": sum(len(g) for _, g in self.categories),
            "categories": len(self.categories),
            "rules": len(self.rules),
            "checks": len(self.checks),
            "tasks": len(tasks),
            "versioned": self.versioned,
            "checklist_tasks": sum("verification checklist" in t["prompt"].lower() for t in tasks),
            "approval_tasks": sum("wait for my approval" in t["prompt"].lower() for t in tasks),
        }
        rows = self.c["checklist"]["rows"]
        if len(rows) != len(self.checks):
            raise SourceError(f"{CONTENT} has {len(rows)} checklist rows and {README} has "
                              f"{len(self.checks)} checklist items")
        for i, (row, item) in enumerate(zip(rows, self.checks), 1):
            if row["quote"] not in item:
                raise SourceError(f"checklist row {i}: its quote {row['quote']!r} is not in "
                                  f"{README} checklist item {i}")
        self.install = {key: body for key, _, body in install_blocks(readme)}
        download = self.c["install"]["download"]
        if not SKILL_ZIP.fullmatch(download["file"]):
            raise SourceError(f"{CONTENT}: install.download.file {download['file']!r} is not a "
                              f"skill zip name, secureconfig-<X.Y.Z>.zip")
        if not SHA256_HEX.fullmatch(download["sha256"]):
            raise SourceError(f"{CONTENT}: install.download.sha256 is not 64 lowercase "
                              f"hexadecimal characters")

    def split_rules(self):
        """Split the edited README rules at the indicated sentence starts."""
        config = self.c["for_ai"]
        if "rule_names" in config and len(config["rule_names"]) != len(self.rules):
            raise SourceError(f"{CONTENT}: for_ai.rule_names must name each {README} rule")
        paragraphs = [[rule] for rule in self.rules]
        seen = set()
        for entry in config.get("rule_points", []):
            number = entry["rule"]
            if not 1 <= number <= len(self.rules) or number in seen:
                raise SourceError(f"{CONTENT}: invalid or repeated for_ai.rule_points rule {number}")
            seen.add(number)
            text = self.rules[number - 1]
            cuts = [0]
            for start in entry["starts"]:
                marker = ". " + start
                if not start or text.count(marker) != 1 or text.index(marker) + 2 <= cuts[-1]:
                    raise SourceError(f"{CONTENT}: invalid or out-of-order paragraph start "
                                      f"{start!r} in rule {number}")
                cuts.append(text.index(marker) + 2)
            cuts.append(len(text))
            paragraphs[number - 1] = [text[a:b].rstrip() for a, b in zip(cuts, cuts[1:])]
        return paragraphs

    def inputs(self):
        return [p.as_posix() for p in (CONTENT, README, VERSIONED, QUALITY_TSV)]

    # ---- inline text ----
    def n(self, text):
        for key, value in self.counts.items():
            text = text.replace("{" + key + "}", str(value))
        return text

    def url(self, target):
        """(href, external) for a link target in the inline syntax."""
        if target.startswith(("https://", "http://")):
            return target, True
        if target.startswith("#"):
            return target, False
        if target in FIXED_ROOT_FILES:
            # fixed root files that never move are linked root-relative without the base, so a
            # staged page links the published /llms.txt and no copy is made under the draft
            return target, False
        if target.startswith("/"):
            return self.base + target[1:], False
        return BLOB + target, True

    def link(self, label_html, target):
        href, external = self.url(target)
        if external:
            return (f'<a href="{attr(href)}" target="_blank" rel="noopener noreferrer">'
                    f'{label_html}{NEWTAB}</a>')
        return f'<a href="{attr(href)}">{label_html}</a>'

    def inline(self, text, autolink=False):
        text = self.n(text)
        out, pos = [], 0
        for m in INLINE.finditer(text):
            code, label, target, em, bare = m.groups()
            if bare is not None and not autolink:
                continue
            out.append(esc(text[pos:m.start()]))
            if code is not None:
                out.append(f"<code>{esc(code)}</code>")
            elif label is not None:
                inner = (f"<code>{esc(label[1:-1])}</code>"
                         if label.startswith("`") and label.endswith("`") else esc(label))
                out.append(self.link(inner, target))
            elif em is not None:
                out.append(f"<em>{esc(em)}</em>")
            else:
                out.append(self.link(esc(bare), bare))
            pos = m.end()
        out.append(esc(text[pos:]))
        return "".join(out)

    def plain(self, text):
        """The inline syntax as plain text, for the advisory's plain-text copy: code without its
        backticks, emphasis without its asterisks, and a link as its label followed by its URL in
        parentheses, a root-relative one made absolute on this site's origin. Nothing is
        HTML-escaped."""
        text = self.n(text)
        out, pos = [], 0
        for m in INLINE.finditer(text):
            code, label, target, em, bare = m.groups()
            if bare is not None:
                continue
            out.append(text[pos:m.start()])
            if code is not None:
                out.append(code)
            elif label is not None:
                href = ORIGIN + target if target.startswith("/") else self.url(target)[0]
                out.append(f"{label.strip('`')} ({href})")
            else:
                out.append(em)
            pos = m.end()
        out.append(text[pos:])
        return "".join(out)

    # ---- page parts ----
    def indexable(self, key, path):
        """The head of an indexable page: at the root, its description, canonical URL and link
        previews; a staged build is noindex everywhere and carries none of them."""
        if self.staged:
            return {"noindex": True}
        return {"noindex": False, "description": self.n(self.c[key]["description"]["text"]),
                "canonical": f"{ORIGIN}/{path}", "preview": True}

    def head(self, title, scripts=(), noindex=True, description=None, canonical=None, preview=False):
        b = self.base
        parts = ["<!doctype html>", '<html lang="en" class="site-secureconfig">', "<head>",
                 '<meta charset="utf-8">',
                 '<meta name="viewport" content="width=device-width, initial-scale=1">']
        if noindex:
            parts.append('<meta name="robots" content="noindex, nofollow">')
        parts.append(f"<title>{esc(title)} | SecureConfig.ai</title>")
        if description is not None:
            parts.append(f'<meta name="description" content="{attr(description)}">')
        if preview:
            # The link-preview tags auditthis.ai carries on each indexable page, after the
            # description; og:site_name follows og:type, as auditthis.ai orders it.
            full = f"{title} | SecureConfig.ai"
            og = (("og:type", "website"), ("og:site_name", "SecureConfig.ai"), ("og:url", canonical),
                  ("og:title", full),
                  ("og:description", description), ("og:image", CARD), ("og:image:type", "image/png"),
                  ("og:image:width", "1200"), ("og:image:height", "630"), ("og:image:alt", CARD_ALT))
            tw = (("twitter:card", "summary_large_image"), ("twitter:title", full),
                  ("twitter:description", description), ("twitter:image", CARD),
                  ("twitter:image:alt", CARD_ALT))
            parts += [f'<meta property="{k}" content="{attr(v)}">' for k, v in og]
            parts += [f'<meta name="{k}" content="{attr(v)}">' for k, v in tw]
        parts += [f'<link rel="icon" href="{b}assets/baseline/logos/secureconfig-favicon.svg" '
                  f'type="image/svg+xml">',
                  f'<link rel="apple-touch-icon" href="{b}assets/baseline/logos/secureconfig-touch.png">',
                  # SPECIFICATION 7.33: before the stylesheets and without defer, so a stored scheme
                  # applies before the first paint; data-cfasync before src, for Rocket Loader.
                  f'<script data-cfasync="false" src="{b}assets/baseline/scheme.js"></script>',
                  f'<link rel="stylesheet" href="{b}assets/baseline/fonts.css">',
                  f'<link rel="stylesheet" href="{b}assets/baseline/palettes.css">',
                  f'<link rel="stylesheet" href="{b}assets/baseline/baseline.css">']
        if canonical is not None:
            parts.append(f'<link rel="canonical" href="{attr(canonical)}">')
        parts += [f'<script src="{b}assets/baseline/{s}" defer></script>' for s in scripts]
        parts += ["</head>", "<body>", '<a class="skip" href="#main-content">Skip to content</a>']
        return "\n".join(parts)

    def mast(self, current):
        b = self.base
        items = []
        slot = SLOT.get(current, current)
        for label, path in NAV:
            cur = ' aria-current="page"' if path == slot else ""
            items.append(f'<a href="{b}{path}"{cur}>{esc(label)}</a>')
        items.append(f'<a href="{REPO}" target="_blank" rel="noopener noreferrer">GitHub{NEWTAB}</a>')
        return (f'<header class="mast"><a class="brand" href="{b}"><span class="name">SecureConfig'
                f'<span class="tld">.ai</span></span><span class="rule" aria-hidden="true"></span>'
                f'</a><nav class="nav" aria-label="Site">{"".join(items)}</nav>{SWITCH}</header>')

    def footer(self):
        b = self.base
        cards = []
        for i, (slug, name, href) in enumerate(FAMILY, 1):
            img = f'<img src="{b}assets/baseline/logos/{slug}.svg" alt="">'
            cname = f'<span class="cname">{name}<span class="tld">.ai</span></span>'
            if href is None:
                cards.append(f'<li class="slice slice-{i}"><a class="card" href="{b}" '
                             f'aria-current="page">{img}{cname}<span class="vh"> (this site)</span>'
                             f'</a></li>')
            else:
                cards.append(f'<li class="slice slice-{i}"><a class="card" href="{href}" '
                             f'target="_blank" rel="noopener noreferrer">{img}{cname}{NEWTAB}</a></li>')
        # Baseline 1.11.0 (SPECIFICATION 7.19): vendorreplies.ai's card is always the last project
        # card, after the 6 rainbow cards, with its PNG logo.
        cards.append(f'<li class="slice slice-vr"><a class="card" href="https://vendorreplies.ai/" '
                     f'target="_blank" rel="noopener noreferrer">'
                     f'<img src="{b}assets/baseline/logos/vendorreplies.png" alt="">'
                     f'<span class="cname">VendorReplies<span class="tld">.ai</span></span>{NEWTAB}'
                     f'</a></li>')
        m = f"{b}assets/baseline/marks/"
        ext = 'target="_blank" rel="noopener noreferrer"'
        tail = (f'<li class="tile tile-1"><a class="card" href="https://github.com/jposluns" {ext}>'
                f'<img class="only-light" src="{m}github-invertocat-black.svg" alt="">'
                f'<img class="only-dark" src="{m}github-invertocat-white.svg" alt="">'
                f'<span class="cname vh">GitHub</span>{NEWTAB}</a></li>'
                f'<li class="tile tile-2"><a class="card" href="https://www.linkedin.com/in/jposluns/" '
                f'{ext}><img src="{m}linkedin-in-bug.png" alt=""><span class="cname vh">LinkedIn</span>'
                f'{NEWTAB}</a></li>'
                f'<li class="tile tile-3"><a class="card" href="https://orcid.org/0009-0000-7775-2233" '
                f'{ext}><img src="{m}orcid-id.svg" alt=""><span class="cname vh">ORCID</span>'
                f'{NEWTAB}</a></li>')
        sig = (f'<div class="tile sigtile"><a class="sig" href="https://posluns.ca/" {ext} '
               f'aria-label="A Jeff at Posluns dot ca project: posluns.ca (opens in a new tab)">'
               f'<span class="pre">A </span>jeff<span class="gold">@</span>posluns'
               f'<span class="gold">.ca</span><span class="post"> Project</span></a></div>')
        return (f'<footer class="family wrap"><div class="bar"><ul class="cards rainbow" '
                f'aria-label="The 7 project sites">{"".join(cards)}</ul><ul class="tail" '
                f'aria-label="Jeff Posluns elsewhere">{tail}</ul>{sig}</div></footer>\n'
                f'<p class="vh" id="copy-status" role="status" aria-live="polite"></p>\n'
                f"</body>\n</html>\n")

    def page(self, title, current, main, scripts=(), noindex=True, description=None, canonical=None,
             preview=False):
        return (self.head(title, scripts, noindex, description, canonical, preview) + "\n" + self.mast(current)
                + "\n" + '<main id="main-content">\n' + main + "\n</main>\n" + self.footer())

    def logo(self):
        return f'<img class="rail-logo" src="{self.base}assets/baseline/logos/secureconfig.svg" alt="{LOGO_ALT}">'

    def rail(self, sections=None):
        if not sections:
            return f'<div class="rail">{self.logo()}</div>'
        items = "".join(f'<li><a href="#{i}">{esc(t)}</a></li>' for i, t in sections)
        return (f'<nav class="rail" aria-label="On this page">{self.logo()}'
                f'<p class="lbl">On this page</p><ol>{items}</ol></nav>')

    def next_block(self, nxt):
        line = f'<p>{self.inline(nxt["line"])}</p>' if nxt.get("line") else ""
        href, _ = self.url(nxt["href"])
        return (f'<div class="next"><p class="lbl">Next</p>{line}<a class="start" href="{attr(href)}">'
                f'{esc(nxt["text"])} <span class="arrow" aria-hidden="true">&rarr;</span></a></div>')

    def doc(self, label, h1, rail, body, full_measure=False):
        classes = "doc measure-full" if full_measure else "doc"
        label_html = "" if label is None else f'<p class="lbl first">{esc(label)}</p>\n'
        return (f'<div class="wrap"><div class="{classes}">{label_html}'
                f"<h1>{esc(h1)}</h1>\n{rail}\n" + "\n".join(body) + "\n</div></div>")

    @staticmethod
    def figures(items):
        figs = "".join(f'<div class="fig"><span class="num">{n}</span><span class="cap">{esc(c)}</span></div>'
                       for n, c in items)
        return f'<div class="wide"><div class="figures">{figs}</div></div>'

    def copyblock(self, pid, text, name=None):
        # name, where given, tells several Copy buttons apart by their accessible names: the
        # button's own text (Copy, or Copied while copy.js shows that) and then the caption the
        # caller puts before the block with the id {pid}-label, so the name follows the text.
        # Every copy block is the specification's plain code block (baseline 1.18.0 SPECIFICATION
        # section 7.11): `pre.hascopy` on --code-bg, wrapping (pre-wrap, overflow-wrap: anywhere),
        # so a long line wraps inside the block and the page never scrolls sideways. A block
        # carries no .tablewrap: from 1.18.0 that class draws its edge shadows with a background
        # shorthand that would replace the code background, and it belongs on a table's wrapper.
        label = f' id="{pid}-button" aria-labelledby="{pid}-button {pid}-label"' if name else ""
        return (f'<pre id="{pid}" class="hascopy"><button class="copy" type="button" '
                f'data-copy="{pid}"{label} hidden>Copy</button>{esc(text)}</pre>')

    def collapsed(self, summary, parts):
        # A native disclosure, collapsed by default: the <details> start tag carries no open
        # attribute, so the reader opens it from the summary line, and it needs no script.
        # baseline.css styles details and summary itself (D-097), so no site rule is added.
        return (f"<details><summary>{self.inline(summary)}</summary>\n" + "\n".join(parts)
                + "\n</details>")

    def install_steps(self, captions, keys, note=()):
        # The caption and copy block of each install key in keys (1 route), in order: the one-line
        # block(s) in view, then the older-version blocks (OLDER_STEPS) and any paragraph in note
        # in 1 details element collapsed by default under older_summary() (Maintainer Prime's
        # request of 2026-12-10). Each block keeps its id, its caption's id and its aria-labelledby.
        shown, older = [], []
        for key in keys:
            (older if key in OLDER_STEPS else shown).extend(
                [f'<p class="lbl blk" id="{install_id(key)}-label">'
                 f'{self.inline(captions[key]["text"])}</p>',
                 self.copyblock(install_id(key), self.install[key], INSTALL_LABELS[key])])
        if older:
            summary = older_summary([(key, captions[key]["text"]) for key in keys
                                     if key not in OLDER_STEPS])
            shown.append(self.collapsed(summary, older + list(note)))
        return shown

    # ---- pages ----
    def home(self):
        h = self.c["home"]
        tiles = "".join(
            f'<li><a href="{attr(self.url(t["href"])[0])}"><span class="t">{esc(t["title"])}</span>'
            f'<span class="n">{esc(self.n(t["meta"]))}</span><span class="d">{self.inline(t["desc"])}'
            f"</span></a></li>" for t in h["tiles"])
        start, _ = self.url(h["start"]["href"])
        # SPECIFICATION 7.24: the links separated by hidden-from-reading middle dots, with 1 ordinary
        # space after each dot span and none before it (from 1.7.0), so the line breaks after a dot.
        about = '<span class="dot" aria-hidden="true">&middot;</span> '.join(
            self.inline(link) for link in h["about"]["links"])
        main = (f'<div class="wrap"><section class="hero" aria-label="Introduction"><div class="hero-text">'
                f'<p class="lbl gold">{self.inline(h["kicker"]["text"])}</p>'
                f'<h1 class="statement">{self.inline(h["statement"]["text"])}</h1>'
                f'<p class="intro">{self.inline(h["intro"]["text"])}</p>'
                f'<a class="start" href="{attr(start)}">{esc(h["start"]["text"])} '
                f'<span class="arrow" aria-hidden="true">&rarr;</span></a></div>'
                f'<div class="hero-art"><img src="{self.base}assets/baseline/logos/secureconfig.svg" '
                f'alt="{LOGO_ALT}"></div></section>'
                f'<div class="region"><p class="lbl">Start here</p><div><ol class="entries">{tiles}'
                f'</ol></div></div><div class="region"><p class="lbl">What it gives you</p><div>'
                f'<p class="value">{self.inline(h["value"]["text"])}</p></div></div>'
                f'<div class="region"><p class="lbl">About this project</p><div>'
                f'<p class="about">{about}</p></div></div></div>')
        return self.page("Home", "", main, **self.indexable("home", ""))

    def about(self):
        # The About page at /about/ (D-535): a new written page describing the project, how the
        # guides work and how the skill and plugin work, 1 headed section per topic, in slot 1.
        a = self.c["about"]
        body = [f'<p class="meta">{self.inline(a["meta"]["text"])}</p>']
        for s in a["sections"]:
            body += [f'<h2 id="{attr(s["id"])}">{esc(s["title"])}</h2>',
                     f'<p>{self.inline(s["text"])}</p>']
        body.append(self.next_block(a["next"]))
        rail = self.rail([(s["id"], s["title"]) for s in a["sections"]])
        return self.page("About", "about/", self.doc("About", a["h1"]["text"], rail, body),
                         scripts=("rail.js",), **self.indexable("about", "about/"))

    def guides(self):
        # The Details page at /details/ (D-535: Details holds the Guides, moved from /guides/).
        g = self.c["guides"]
        k = self.counts
        jump = "\n".join(f'<li><a href="#cat-{i}">{esc(name)}</a><span class="n">{len(rows)}</span></li>'
                         for i, (name, rows) in enumerate(self.categories, 1))
        body = [f'<p class="meta">{self.inline(g["meta"]["text"])}</p>',
                '<p class="lbl blk">Scope</p>', f'<p>{self.inline(g["scope"]["text"])}</p>',
                '<p class="lbl blk">At a glance</p>',
                self.figures(((k["guides"], "guides"), (k["categories"], "categories"),
                              (k["checks"], "verification checks"))),
                '<p class="lbl blk">Categories</p>',
                f'<div class="wide"><ul class="plan three">\n{jump}\n</ul></div>']
        for i, (name, rows) in enumerate(self.categories, 1):
            items = "\n".join(
                f'<li><a href="{BLOB}{slug}.md" target="_blank" rel="noopener noreferrer">{slug}'
                f"{NEWTAB}</a><small>{self.inline(covers)}</small></li>" for slug, covers in rows)
            body += [f'<p class="lbl sec">{len(rows)} guide{"" if len(rows) == 1 else "s"}</p>',
                     f'<h2 id="cat-{i}">{esc(name)}</h2>',
                     f'<div class="wide"><ul class="plan described">\n{items}\n</ul></div>']
        refs = "\n".join(f'<li>{self.inline(r["text"])}<span class="n">{esc(self.n(r["n"]))}</span></li>'
                         for r in g["reference"])
        body += ['<p class="lbl sec">Reference</p>', '<h2 id="reference">Reference files</h2>',
                 f'<div class="wide"><ul class="plan">\n{refs}\n</ul></div>', self.next_block(g["next"])]
        title = f'{k["guides"]} guides in {k["categories"]} categories'
        return self.page("Details", "details/", self.doc("Details", title, self.rail(), body),
                         **self.indexable("guides", "details/"))

    def for_ai(self):
        a = self.c["for_ai"]
        names = a.get("rule_names")
        rules = []
        for i, points in enumerate(self.rule_paragraphs):
            first, *rest = (self.inline(point, autolink=True) for point in points)
            if names is None and not rest:
                rules.append(f"<li><span>{first}</span></li>")
                continue
            label = f"<strong>{esc(names[i])}.</strong> " if names is not None else ""
            tail = "".join(f"<p>{point}</p>" for point in rest)
            rules.append(f"<li><div><p>{label}{first}</p>{tail}</div></li>")
        body = [f'<p class="meta">{self.inline(a["meta"]["text"])}</p>']
        if "jump" in a:
            body.append(f'<p>{self.inline(a["jump"]["text"])}</p>')
        body += ['<p class="lbl accent blk">Note</p>',
                 f'<div class="callout"><p>{self.inline(a["note"]["text"])}</p></div>',
                 f'<h2 id="rules">The {self.counts["rules"]} rules</h2>',
                 f'<div class="wide"><ol class="steps">{"".join(rules)}</ol></div>',
                 '<p class="lbl sec">Fetch</p>', '<h2 id="fetch">Fetch the guides</h2>',
                 f'<p>{self.inline(a["fetch"]["text"])}</p>',
                 '<p class="lbl blk" id="raw-pattern-label">guide URL pattern</p>',
                 self.copyblock("raw-pattern", a["pattern"], "guide URL pattern"),
                 f'<p>{self.inline(a["files"]["text"])}</p>']
        if "attach" in a:
            body.append(f'<p>{self.inline(a["attach"]["text"])}</p>')
        inst = a["install"]
        body += ['<p class="lbl sec">Install</p>',
                 f'<h2 id="install">{esc(inst["h2"]["text"])}</h2>',
                 f'<p>{self.inline(inst["lead"]["text"])}</p>']
        # Show only the shared catalogue's route (PUBLISHED_ROUTE; Maintainer Prime's direction of
        # 2026-12-12), with 1 copy block per command format: the one-line blocks stay in view and
        # the older-version blocks sit in 1 collapsed details element (install_steps();
        # Maintainer Prime's request of 2026-12-10). The note that tooling for other AI assistants
        # is coming soon (Maintainer Prime's request of 2026-12-05) follows the route, once.
        default = [key for key in self.install if key in PUBLISHED_ROUTE]
        body += [*self.install_steps(inst, default),
                 f'<p>{self.inline(inst["soon"]["text"])}</p>',
                 f'<p>{self.inline(inst["copy"]["text"])}</p>',
                 f'<p>{self.inline(inst["always"]["text"])}</p>', self.next_block(a["next"])]
        return self.page("For AI assistants", "for-ai/",
                         self.doc("For AI assistants", a["h1"]["text"], self.rail(), body,
                                  full_measure=True),
                         scripts=("copy.js",), **self.indexable("for_ai", "for-ai/"))

    def for_humans(self):
        f = self.c["for_humans"]
        k = self.counts
        tasks = f["tasks"]
        body = [f'<p class="meta">{self.inline(f["meta"]["text"])}</p>',
                '<p class="lbl blk">At a glance</p>',
                self.figures(((k["tasks"], "tasks"), (k["checklist_tasks"], "run the checklist"),
                              (k["approval_tasks"], "wait for your approval")))]
        for i, t in enumerate(tasks, 1):
            body += [f'<p class="lbl sec">Task {i}</p>', f'<h2 id="task-{i}">{esc(t["title"])}</h2>',
                     '<p class="lbl blk">Prompt</p>', self.copyblock(t["id"], t["prompt"])]
        body.append(self.next_block(f["next"]))
        rail = self.rail([(f"task-{i}", t["title"]) for i, t in enumerate(tasks, 1)])
        # The Use it page at /use/ (D-535: Use it is For humans, moved from /for-humans/); it ends
        # with its Next link to the checklist (D-536).
        return self.page("Use it", "use/",
                         self.doc("Use it", "Ready-made tasks for your assistant", rail, body),
                         scripts=("copy.js", "rail.js"), **self.indexable("for_humans", "use/"))

    def download_block(self, download):
        # The primary download (SPECIFICATION 7.11, from 1.18.0) and the hash check directly
        # under it, closed by default (SPECIFICATION 7.41), as the baseline's install-one.html
        # writes them for a one-page install section. The zip is served only at the root, so its
        # link takes no base, as FIXED_ROOT_FILES do; no code.sum sits in the open.
        name = download["file"]
        version = SKILL_ZIP.fullmatch(name)[1]
        commands = "\n".join(f"<li>{esc(os_name)}: <code>{esc(cmd.format(file=name))}</code></li>"
                             for os_name, cmd in HASHCHECK_COMMANDS)
        return ['<div class="download primary">',
                f'<p class="file"><a href="/{DOWNLOADS}{attr(name)}">{esc(download["text"])}</a></p>',
                f'<p class="lbl size">zip, version {esc(version)}</p>',
                f"<p>{esc(ZIP_LINE)}</p>",
                "</div>",
                f'<details class="hashcheck"><summary>{esc(HASHCHECK_SUMMARY)}</summary>',
                f'<p class="lbl">SHA-256 of {esc(name)}</p>',
                f'<code class="sum">{esc(download["sha256"])}</code>',
                f"<ul>\n{commands}\n</ul>",
                "</details>"]

    def install_page(self):
        # The human install page at /install/ (D-455: a page for a person, with the machine-facing
        # detail left on the For AI assistants page and in README.md). It carries the same 5
        # README blocks as the For AI assistants page (PUBLISHED_ROUTE), 1 copy block each, in
        # this page's order: the shared catalogue in a session, then in a shell; in each, the
        # one-line command first and then the two-step form for older versions. The one-line
        # command stays in view and the older-version blocks sit in 1 collapsed details element
        # (install_steps(); Maintainer Prime's request of 2026-12-10).
        p = self.c["install"]
        # Only the shared catalogue is shown (PUBLISHED_ROUTE; Maintainer Prime's direction of
        # 2026-12-12).
        session = ("shared_session", "shared_session_add", "shared_session_get")
        shell = ("shared_shell", "shared_shell_steps")

        def blocks(keys, steps=(), note=()):
            # `steps` is any paragraph to show inside the route's collapsed older-version element,
            # directly after its blocks: the session form carries the fleet wording for the
            # older-version two-step commands (session_steps). `note` is any paragraph to show
            # after the route: the coming-soon note (Maintainer Prime's request of 2026-12-05).
            # Each is a paragraph of its own, shown once.
            return self.install_steps(p, list(keys), steps) + list(note)

        # Maintainer Prime's shared install-page sentence (ruling of 2026-12-05) is the first
        # paragraph of the page body, above the intro and the install steps. The primary download
        # of the skill zip and its collapsed hash check (download_block()) follow the intro and
        # come before the Claude Code plugin route, which stays (maintainer ruling of 2026-12-13,
        # 17:20 EST). The intro opens with the lead that names both routes, the zip first, as the
        # baseline's reference/install-one.html does in its lead; the zip's upload in Claude, in
        # the template's Claude steps (install.claude), follows the hash check, before the route.
        body = [f'<p>{self.inline(p["lifecycle"]["text"])}</p>',
                f'<p class="meta">{self.inline(p["lead"]["text"])} '
                f'{self.inline(p["meta"]["text"])}</p>',
                *self.download_block(p["download"]),
                '<p class="lbl sec">In Claude</p>', '<h2 id="claude">Upload the zip in Claude</h2>',
                f'<p>{self.inline(p["claude"]["text"])}</p>',
                '<p class="lbl sec">In a session</p>', '<h2 id="session">In a Claude Code session</h2>',
                f'<p>{self.inline(p["routes"]["text"])}</p>',
                *blocks(session, [f'<p>{self.inline(p["session_steps"]["text"])}</p>'],
                        [f'<p>{self.inline(p["soon"]["text"])}</p>']),
                '<p class="lbl sec">In a shell</p>', '<h2 id="shell">From a shell</h2>',
                f'<p>{self.inline(p["shell"]["text"])}</p>', *blocks(shell),
                '<p class="lbl sec">No marketplace</p>', '<h2 id="copy">Without a marketplace</h2>',
                f'<p>{self.inline(p["copy"]["text"])}</p>', self.next_block(p["next"])]
        return self.page("Install", "install/", self.doc("Install", p["h1"]["text"], self.rail(), body),
                         scripts=("copy.js",), **self.indexable("install", "install/"))

    def checklist(self):
        c = self.c["checklist"]
        rows = []
        for i, r in enumerate(c["rows"], 1):
            pid = f"check-{i}"
            check = self.inline(r["check"])
            if "code" in r:
                caption = f'<td id="{pid}-label">{check}</td>'
                how = self.copyblock(pid, r["code"], check)
            else:
                caption = f"<td>{check}</td>"
                how = self.inline(r["method"])
            rows.append(f'<tr><td class="num">{i}</td>{caption}<td>{how}</td></tr>')
        table = (f'<div class="wide"><div class="tablewrap" tabindex="0"><table><caption class="vh">'
                 f"Verification checklist</caption><thead><tr><th>No.</th><th>Check</th>"
                 f"<th>Command or method</th></tr></thead><tbody>{''.join(rows)}</tbody></table>"
                 f"</div></div>")
        n = self.counts["checks"]
        body = [f'<p class="meta">{self.inline(c["meta"]["text"])}</p>']
        if "record" in c:
            body.append(f'<p>{self.inline(c["record"]["text"])}</p>')
        body += ['<p class="lbl blk">Scope</p>', f'<p>{self.inline(c["scope"]["text"])}</p>',
                 '<p class="lbl accent blk">Rule</p>',
                 f'<div class="callout rule"><p>{self.inline(c["rule"]["text"])}</p></div>',
                 f'<p class="lbl blk">Checklist, {n} items</p>', table,
                 f'<p>{self.inline(c["sources"]["text"])}</p>', self.next_block(c["next"])]
        return self.page("Checklist", "checklist/",
                         self.doc("Verification checklist", f"{n} checks before reporting completion",
                                  self.rail(), body, full_measure=True),
                         scripts=("copy.js",), **self.indexable("checklist", "checklist/"))

    def disclosure(self):
        d = self.c["disclosure"]
        body = [f'<p class="meta">{self.inline(d["meta"]["text"])}</p>']
        for i, e in enumerate(d["entries"], 1):
            ev = " ".join(self.link(esc(label), target) for label, target in e["evidence"])
            body += [f'<p class="lbl sec">Entry {i}</p>', f'<h2 id="{e["id"]}">{esc(e["title"])}</h2>',
                     f'<p><strong>Claim:</strong> {self.inline(e["claim"])}</p>']
            if "limitation" in e:
                body.append(f'<p><strong>Limitation:</strong> {self.inline(e["limitation"])}</p>')
            body.append(f"<p><strong>Evidence:</strong> {ev}</p>")
        # SPECIFICATION 7.20 from 1.6.0: "Your browser" (what the light and dark switch stores)
        # comes before the Security paragraph.
        body += ['<p class="lbl blk">Your browser</p>', f'<p>{self.inline(d["browser"]["text"])}</p>',
                 '<p class="lbl blk">Security</p>', f'<p>{self.inline(d["security"]["text"])}</p>',
                 self.next_block(d["next"])]
        rail = self.rail([(e["id"], e["title"]) for e in d["entries"]])
        return self.page("Disclosure", "disclosure/", self.doc("Disclosure", "Disclosure", rail, body),
                         scripts=("rail.js",), **self.indexable("disclosure", "disclosure/"))

    def license(self):
        lic = self.c["license"]
        parts = "".join(f"<li>{self.inline(p['text'])}</li>" for p in lic["parts"])
        # Maintainer Prime's ruling of 17:34 on 2026-12-09, for the draft (it supersedes the
        # 2026-12-06 direction): the page opens with the approved fleet callout, word for word, as
        # its only callout, then the site's own licence as before, the licence line first as plain
        # text.
        body = [f'<div class="callout"><p>{esc(lic["note"]["text"])}</p></div>',
                f'<p>{esc(lic["terms"]["text"])}</p>',
                f'<p>{esc(lic["governs"]["text"])}</p>',
                "<h2>Apache License 2.0</h2>",
                f'<p>{self.inline(lic["scope"]["text"])}</p>',
                "<h3>Parts with their own notices</h3>", f"<ul>{parts}</ul>",
                "<h2>SIL Open Font License 1.1</h2>",
                f'<p>{esc(lic["font_pointer"]["text"])}</p>',
                f'<p>{self.inline(lic["fonts"]["text"])}</p>',
                self.next_block(lic["next"])]
        return self.page("Licence", "license/", self.doc(None, "Licences and terms", self.rail(), body),
                         **self.indexable("license", "license/"))

    def notfound(self):
        nf = self.c["notfound"]
        body = [f'<p class="lead">{self.inline(nf["lead"]["text"])}</p>', self.next_block(nf["next"])]
        return self.page("Page not found", "", self.doc("404", "That page is not here.", self.rail(), body))

    def advisory(self):
        # The unlisted n8n security advisory (Maintainer Prime's instruction). Like the 404 page it
        # is noindex, carries no canonical and no link previews (self.page defaults), and no page
        # links it; tools/check_draft.py admits ADVISORY_PAGE as a noindex page by that exact path,
        # and site/_headers sends X-Robots-Tag: noindex for /advisories/*.
        a = self.c["advisory_n8n"]

        def items(key, ordered=False):
            tag = "ol" if ordered else "ul"
            lis = "\n".join(f"<li>{self.inline(x['text'])}</li>" for x in a[key])
            return f"<{tag}>\n{lis}\n</{tag}>"

        body = [f'<p class="lead">{self.inline(a["status"]["text"])}</p>',
                f'<p>{self.inline(a["intro"]["text"])}</p>',
                '<p class="lbl sec">Title</p>', '<h2 id="title">Title</h2>',
                f'<p><strong>Summary:</strong> {self.inline(a["report_summary"]["text"])}</p>',
                f'<p>{self.inline(a["report_title"]["text"])}</p>',
                '<p class="lbl sec">Affected versions</p>', '<h2 id="affected">Affected versions</h2>',
                items("affected"),
                '<p class="lbl sec">Description</p>', '<h2 id="description">Description</h2>',
                '<p class="lbl blk">Vulnerable code locations, observed in source</p>',
                items("locations"),
                '<p class="lbl blk">Read path, observed in source</p>', items("observed"),
                '<p class="lbl blk">Read path, inference</p>', items("inferred"),
                '<p class="lbl blk">Steps a reviewer would take</p>', items("steps", ordered=True),
                '<p class="lbl blk">Proof of concept</p>', f'<p>{self.inline(a["poc"]["text"])}</p>',
                '<p class="lbl blk">Impact</p>', f'<p>{self.inline(a["impact"]["text"])}</p>',
                '<p class="lbl sec">Reporter</p>', '<h2 id="reporter">Reporter</h2>',
                f'<p>{self.inline(a["reporter_note"]["text"])}</p>', items("reporter"),
                '<p class="lbl sec">CVSS 4.0, provisional</p>',
                '<h2 id="cvss">CVSS 4.0, provisional</h2>',
                f'<p>{self.inline(a["cvss_vector"]["text"])}</p>',
                f'<p>{self.inline(a["cvss_derivation"]["text"])}</p>',
                '<p class="lbl sec">Mitigations</p>', '<h2 id="mitigations">Mitigations</h2>',
                items("mitigations")]
        return self.page("Security advisory: n8n", "",
                         self.doc(a["label"]["text"], a["h1"]["text"], self.rail(), body))

    def advisory_text(self):
        # The advisory's plain-text copy, for attaching to a report (Maintainer Prime's instruction
        # of 2026-11-07): the same content.json entries as advisory(), in the same order and under
        # the same labels, with no HTML and no Markdown. Each paragraph or list item is 1 line.
        a = self.c["advisory_n8n"]

        def items(key, ordered=False):
            return [f"{f'{i}.' if ordered else '-'} {self.plain(x['text'])}"
                    for i, x in enumerate(a[key], 1)]

        def section(title, *blocks):
            return [title.upper(), *blocks]

        def sub(label, *lines):
            return [f"{label}:", *lines]

        parts = [
            [f"{a['label']['text']}: n8n"], [self.plain(a["h1"]["text"])],
            [self.plain(a["status"]["text"])], [self.plain(a["intro"]["text"])],
            section("Summary", self.plain(a["report_summary"]["text"])),
            section("Title", self.plain(a["report_title"]["text"])),
            section("Affected versions", *items("affected")),
            section("Description"),
            sub("Vulnerable code locations, observed in source", *items("locations")),
            sub("Read path, observed in source", *items("observed")),
            sub("Read path, inference", *items("inferred")),
            sub("Steps a reviewer would take", *items("steps", ordered=True)),
            sub("Proof of concept", self.plain(a["poc"]["text"])),
            sub("Impact", self.plain(a["impact"]["text"])),
            section("Reporter", self.plain(a["reporter_note"]["text"]), *items("reporter")),
            section("CVSS 4.0, provisional", self.plain(a["cvss_vector"]["text"]),
                    self.plain(a["cvss_derivation"]["text"])),
            section("Mitigations", *items("mitigations")),
        ]
        return "\n\n".join("\n".join(p) for p in parts) + "\n"

    def quality(self):
        # The published view of the GQS 1.0 compliance matrix (QUALITY.md 3.5). It is noindex (the
        # self.page default), carries no canonical or link previews, and is in no menu or sitemap;
        # the standard, the matrix and the ledger are read on GitHub. The matrix is read from
        # tools/guide_quality.tsv with the standard library, so the page is a fresh build of the
        # TSV and a stale page fails --check, as the guide and rule counts already do. The wide
        # matrix sits in the baseline's scrollable table wrapper so the page itself never scrolls
        # sideways at the overflow check's widths.
        q = self.c["quality"]
        rows = []
        verdicts = []
        for line in self.read(QUALITY_TSV).splitlines():
            if line.startswith("#") or not line.strip():
                continue
            f = line.split("\t")
            rows.append((f[0], f[1], f[2:12], f[12]))
            verdicts.append(f[12])
        ladder = ("EXEMPLARY", "SOLID+", "SOLID", "MINOR-GAPS", "NEEDS-WORK")
        counts = {v: verdicts.count(v) for v in ladder}
        groups = ("M", "A", "B", "C", "D", "E", "F", "G", "H", "I")
        head = ("<th>Guide</th><th>Type</th>"
                + "".join(f"<th>{g}</th>" for g in groups) + "<th>Verdict</th>")
        trs = []
        # Each guide name stays on 1 line at every viewport: the baseline's td.nowrap rule
        # (white-space: nowrap on the cell and its code), so the wider matrix scrolls inside its
        # .tablewrap and the page itself never scrolls sideways. The other columns are unchanged.
        for guide, gtype, cells, verdict in rows:
            tds = (f'<td class="nowrap"><code>{esc(guide)}</code></td><td>{esc(gtype)}</td>'
                   + "".join(f"<td>{esc(quality_cell(c))}</td>" for c in cells)
                   + f"<td>{esc(verdict)}</td>")
            trs.append(f"<tr>{tds}</tr>")
        table = (f'<div class="wide"><div class="tablewrap" tabindex="0"><table><caption class="vh">'
                 f"GQS 1.0 compliance matrix</caption><thead><tr>{head}</tr></thead><tbody>"
                 f"{''.join(trs)}</tbody></table></div></div>")
        dist = "".join(f'<li>{esc(v)}<span class="n">{counts[v]}</span></li>' for v in ladder)
        body = [f'<p class="meta">{self.inline(q["meta"]["text"])}</p>',
                '<p class="lbl blk">Scope</p>', f'<p>{self.inline(q["scope"]["text"])}</p>',
                '<p class="lbl blk">At a glance</p>',
                self.figures(((len(rows), "guides scored"), (counts["EXEMPLARY"], "EXEMPLARY"),
                              (counts["SOLID"], "SOLID"), (counts["MINOR-GAPS"], "MINOR-GAPS"))),
                '<p class="lbl blk">Verdict distribution</p>',
                f'<div class="wide"><ul class="plan">\n{dist}\n</ul></div>',
                f'<p class="lbl sec">Matrix</p>', f'<h2 id="matrix">{len(rows)} guides scored</h2>',
                table, f'<p>{self.inline(q["note"]["text"])}</p>']
        return self.page("Quality", "quality/", self.doc("Guide quality", "The Guide Quality Standard",
                                                 self.rail(), body))

    def build(self):
        # No draft/index.html: the live site carries no /draft/ page (SPECIFICATION 4.1 item 0);
        # the `draft` branch stages the whole site under /draft/ with --base /draft/.
        # ADVISORY_PAGE is the one unlisted noindex page beside the 404 (Maintainer Prime's
        # instruction): noindex, no canonical, linked from nowhere, and in no index or menu.
        # Site template 1.1 page map (D-535): /about/ is new, /for-humans/ moves to /use/ and
        # /guides/ to /details/; the 301s for the old paths are generated with the hosted files.
        pages = {"index.html": self.home(), "about/index.html": self.about(),
                 "install/index.html": self.install_page(), "use/index.html": self.for_humans(),
                 "details/index.html": self.guides(), "for-ai/index.html": self.for_ai(),
                 "checklist/index.html": self.checklist(), "disclosure/index.html": self.disclosure(),
                 "license/index.html": self.license(), "404.html": self.notfound(),
                 "quality/index.html": self.quality(), ADVISORY_PAGE: self.advisory()}
        for name, text in pages.items():
            refuse(name, text)
        return pages

    def texts(self):
        """The plain-text files the build writes beside the pages, by path, each refused as
        refuse_text() says; build() returns the pages only."""
        texts = {ADVISORY_TEXT: self.advisory_text()}
        for name, text in texts.items():
            refuse_text(name, text)
        return texts


def blank_values(text, start):
    """The tag that opens at `start`, to its `>` (or the end of the text), with the inside of each
    closed quoted attribute value replaced by "x". The tag is read as HTML's tokenizer reads one in
    the data state: a name runs to whitespace, `/`, `>` or `=`, a quote opens a value only after
    `=`, and a `>` inside a quoted value does not end the tag. An unclosed quote is read as the
    start of an unquoted value, so nothing after it is blanked."""
    n = len(text)
    i = start + 1
    while i < n and text[i] not in HTML_SPACE + "/>":
        i += 1  # the tag name
    out = [text[start:i]]
    while i < n and text[i] != ">":
        if text[i] in HTML_SPACE + "/":
            out.append(text[i])
            i += 1
            continue
        k = i + 1  # an attribute name, whose first character may be "="
        while k < n and text[k] not in HTML_SPACE + "/>=":
            k += 1
        while k < n and text[k] in HTML_SPACE:
            k += 1
        if k < n and text[k] == "=":
            k += 1
            while k < n and text[k] in HTML_SPACE:
                k += 1
            close = text.find(text[k], k + 1) if k < n and text[k] in "\"'" else -1
            if close != -1:
                out += [text[i:k + 1], "x" * (close - k - 1), text[close]]
                i = close + 1
                continue
            while k < n and text[k] not in HTML_SPACE + ">":
                k += 1  # an unquoted value
        out.append(text[i:k])
        i = k
    return "".join(out) + text[i:i + 1]


def refuse(name, text):
    """Raise Refused when a page carries what SPECIFICATION section 12 forbids."""
    why = []
    if any(d in text for d in DASHES):
        why.append("a dash character (U+2010 to U+2015 or U+2212)")
    if re.search(r"<style\b", text, re.I) or STYLE_ATTR.search(text):
        why.append("an inline style or style= attribute")
    for m in SCRIPT_TAG.finditer(text):
        if "src=" not in m.group(1) or m.group(2).strip():
            why.append("an inline script")
    if len(re.findall(r"<script\b", text, re.I)) != len(SCRIPT_TAG.findall(text)):
        why.append("an unclosed or unparsed <script>")
    if VALUED_HANDLER.search(text) or any(ON_ATTR.match(blank_values(text, m.start()))
                                          for m in TAG_START.finditer(text)):
        why.append("an on* attribute")
    if FRAMING.search(re.sub(r"<[^>]+>", " ", text)):
        why.append('"what this is" framing')
    # SPECIFICATION 1.3 section 7.6: a rail that lists sections loads rail.js, and no rail link
    # carries aria-current in the markup (the script marks the reader's section).
    rail = re.search(r'<nav class="rail".*?</nav>', text, re.S)
    if rail and "aria-current" in rail.group(0):
        why.append("a static aria-current on a rail link")
    if rail and 'assets/baseline/rail.js" defer></script>' not in text:
        why.append("a section rail without rail.js")
    if why:
        raise Refused(f"{name} would contain " + ", ".join(why))


# A tag of the markup the pages use, and a character reference: neither belongs in a plain-text
# copy. A placeholder such as `<wf>` in a key layout is text, not a tag, so it is not matched.
TEXT_TAG = re.compile(r"</?(?:a|br|code|div|em|h[1-6]|li|ol|p|pre|span|strong|ul)\b[^>]*>", re.I)
CHAR_REF = re.compile(r"&(?:[a-z][a-z0-9]*|#[0-9]+|#x[0-9a-f]+);", re.I)


def refuse_text(name, text):
    """Raise Refused when a plain-text copy carries a dash character, "what this is" framing, a
    backtick, a Markdown link, a character reference or a tag of the pages' markup."""
    why = []
    if any(d in text for d in DASHES):
        why.append("a dash character (U+2010 to U+2015 or U+2212)")
    if FRAMING.search(text):
        why.append('"what this is" framing')
    if "`" in text:
        why.append("a backtick")
    if "](" in text:
        why.append("a Markdown link")
    if CHAR_REF.search(text):
        why.append("a character reference")
    if TEXT_TAG.search(text):
        why.append("an HTML tag")
    if why:
        raise Refused(f"{name} would contain " + ", ".join(why))


# The archive bytes are not checked here, only each entry's name, type and size. A later pull
# request is planned to check each hosted archive against its release record.
def download_problems(out, max_file=DOWNLOAD_MAX, max_total=DOWNLOADS_TOTAL_MAX):
    """The root --check problems for out/downloads/, each a pair: its path relative to out, and
    the text that follows that path. A name read from the folder is untrusted text, so main()
    prints each path whole, the output folder included, with ascii(): no character in one can end
    the FAIL line, forge another, or reach the terminal as a raw control character or byte. Only the
    top level is read, with os.scandir: every entry there must be a regular file whose
    name DOWNLOAD_NAME matches in full, at most max_file bytes, so any folder, empty or not, is
    refused and never read. Every regular file with a valid name, an oversized one included,
    counts towards the total, which must be at most max_total bytes. Each entry is read with
    lstat, so a symbolic link is refused and never followed. No downloads/ gives no problems, and
    a downloads/ that is not a folder is left to main()'s stray-file rule. OSError on a read
    error, including a downloads/ folder that cannot be listed."""
    folder = out / DOWNLOADS
    try:
        mode = folder.lstat().st_mode
    except FileNotFoundError:
        return []
    if stat.S_ISLNK(mode):
        return [(DOWNLOADS, " is a symbolic link; release archives are regular files in a folder")]
    if not stat.S_ISDIR(mode):
        return []
    with os.scandir(folder) as entries:  # OSError when the folder cannot be listed
        names = sorted(entry.name for entry in entries)
    problems, total = [], 0
    for name in names:
        rel = DOWNLOADS + name
        info = (folder / name).lstat()
        mode = info.st_mode
        if stat.S_ISDIR(mode):
            problems.append((rel, f" is a folder; download_problems() reads only the top level "
                                  f"of {DOWNLOADS}, so only top-level regular files can be "
                                  f"admitted there"))
        elif name.endswith("-latest.zip"):
            problems.append((rel, " is a latest name; /downloads/secureconfig-latest.zip, "
                                  "/downloads/secureconfig-flat-latest.zip and "
                                  "/downloads/secureconfig-plugin-latest.zip are planned as 302 "
                                  "redirects with no bytes of their own, so no file carries one"))
        elif not DOWNLOAD_NAME.fullmatch(name):
            problems.append((rel, f" is not a release archive name; {DOWNLOADS} holds only "
                                  f"secureconfig-<version>.zip, secureconfig-flat-<version>.zip "
                                  f"and secureconfig-plugin-<version>.zip, <version> as in VERSION "
                                  f"(X.Y.Z, or a legacy 1.0.<N>)"))
        elif not stat.S_ISREG(mode):
            problems.append((rel, " is not a regular file; a release archive is the released "
                                  "zip's bytes, copied"))
        else:
            size = info.st_size
            total += size  # an oversized file counts too: its bytes are in the folder
            if size > max_file:
                problems.append((rel, f" is {size} bytes, over the {max_file}-byte cap on 1 "
                                      f"release archive"))
    if total > max_total:
        problems.append((DOWNLOADS, f" holds {total} bytes of release archives, over the "
                                    f"{max_total}-byte cap on all of them together"))
    return problems


def hosted_problems(out):
    """The root --check problems for the 2 generated hosted files (HOSTED): each may sit in out
    only when tools/gen_hosted.py would write it from the release record and the gated allowlist,
    both read beside out (out's parent folder holds releases/ and tools/), and then only equal to
    that output byte for byte, the rule tools/check_hosted.py holds the committed copies to. A
    record, allowlist or plugin/plugin.json that cannot be used refuses the check whole, so
    nothing unchecked ships. This build writes neither file. Each problem is a pair, as
    download_problems() gives one. OSError or UnicodeError on a read error, and ValueError on a
    plugin/plugin.json that cannot be parsed as JSON."""
    root = out.parent
    try:
        records = gen_hosted.read_records(root)
        expected = {"_redirects": gen_hosted.redirects_text(root, records),
                    "marketplace.json": (gen_hosted.marketplace_text(root, records)
                                         if records else None)}
    except gen_hosted.HostedError as exc:
        return [("_redirects", f" and marketplace.json cannot be checked, because the release "
                               f"record, the allowlist or plugin/plugin.json beside the output "
                               f"folder cannot be used: {exc}")]
    problems = []
    for name in HOSTED:
        path = out / name
        found = path.read_bytes() if path.is_file() else None
        want = expected[name].encode("utf-8") if expected[name] is not None else None
        if want is None and found is not None:
            problems.append((name, " exists, but the release record and the allowlist beside "
                                   "the output folder give tools/gen_hosted.py nothing to write; "
                                   "the file is generated, never written by hand"))
        elif want is not None and found is None:
            problems.append((name, " is missing; run python3 -I -B tools/gen_hosted.py and "
                                   "commit what it writes"))
        elif want is not None and want != found:
            problems.append((name, " does not equal what tools/gen_hosted.py writes from the "
                                   "release record and the allowlist; the file is generated and "
                                   "never hand-edited, so rerun that generator"))
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", default="/")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--list-inputs", action="store_true")
    args = ap.parse_args(argv)
    try:
        b = Builder(args.base)
        if args.list_inputs:
            print("\n".join(b.inputs()))
            return 0
        pages = b.build()
        texts = b.texts()
    except SourceError as exc:
        print(f"  FAIL  {exc}")
        return 2
    except Refused as exc:
        print(f"  FAIL  refused: {exc}")
        return 1
    out = args.out or Path("site") / args.base.lstrip("/")
    out = out if out.is_absolute() else ROOT / out
    written = {**pages, **texts}  # every file this build writes, pages and plain-text copies
    if args.check:
        problems = []
        for name, text in written.items():
            path = out / name
            try:
                if path.read_bytes() != text.encode("utf-8"):
                    problems.append((name, " differs from a fresh build"))
            except FileNotFoundError:
                problems.append((name, " is missing"))
            except OSError as exc:
                print(f"  FAIL  cannot read {str(path)!a}: {exc}")
                return 2
        # Every file under the output folder is a page or plain-text copy this build writes, a
        # copied template file under assets/baseline/ (scripts/copy-baseline.py, pinned by
        # tools/check_baseline_pin.py), or the optional assets/site.css that the baseline README
        # allows for the 2 per-site
        # constants (its grammar is held by tools/check_draft.py). A page is .html or .htm in any
        # case, read as the CSP gate reads one (name_suffix). At the root after promotion the folder
        # also holds the published files, named one by one in PUBLISHED. At the root it may also
        # hold the release archives that download_problems() admits in downloads/, and the 2
        # generated hosted files (HOSTED) that hosted_problems() holds to tools/gen_hosted.py's
        # output. A stray file's name is untrusted text, so each finding is a pair of a path
        # relative to the output folder and the text after it, as download_problems() gives one,
        # and the path is printed below whole, the output folder included, with ascii(): no
        # character in it can end the FAIL line, forge another, or reach the terminal as a raw
        # control character or byte, and no quote opens partway through it.
        if out.is_dir():
            for path in sorted(p for p in out.rglob("*") if not p.is_dir()):
                rel = path.relative_to(out).as_posix()
                if rel in written or rel.startswith(COPIED) or rel == SITE_CSS:
                    continue
                if name_suffix(path.name) in (".html", ".htm"):
                    problems.append((rel, " is not a page this build writes"))
                elif args.base != "/":
                    problems.append((rel, f" is neither a page this build writes nor a copied "
                                          f"template file under {COPIED}"))
                elif rel.startswith(DOWNLOADS):
                    continue  # held by download_problems() below
                elif rel in HOSTED:
                    continue  # held by hosted_problems() below
                elif rel not in PUBLISHED:
                    problems.append((rel, f" is neither a page this build writes, a copied "
                                          f"template file under {COPIED}, nor a published file "
                                          f"in PUBLISHED"))
            if args.base == "/":
                try:
                    problems += download_problems(out)
                except OSError as exc:
                    print(f"  FAIL  cannot read {str(out / DOWNLOADS)!a}: {exc}")
                    return 2
                try:
                    problems += hosted_problems(out)
                except (OSError, UnicodeError, ValueError) as exc:
                    print(f"  FAIL  cannot read the release record, the allowlist, the plugin "
                          f"manifest or the generated hosted files: {exc}")
                    return 2
        shown = out.relative_to(ROOT) if out.is_relative_to(ROOT) else out
        if problems:
            for rel, p in problems:
                print(f"  FAIL  {ascii(f'{shown}/{rel}')}{p}; "
                      f"rerun python3 -I -B scripts/build-site.py")
            return 1
        print(f"  ok    the {len(pages)} pages and {len(texts)} plain-text copy under "
              f"{str(shown)!a} match a fresh build (base {args.base})")
        return 0
    for name, text in written.items():
        path = out / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
    print(f"  ok    wrote {len(pages)} pages and {len(texts)} plain-text copy under {out} "
          f"(base {args.base})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
