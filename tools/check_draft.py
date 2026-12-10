#!/usr/bin/env python3
"""Check that the site is self-contained, only the 404 page, the unlisted advisory and the quality
matrix page are noindex, and no /draft/ exists.

WHY: since promotion (baseline SPECIFICATION section 4.1 item 5) the generated pages are served
from the site root. A root-relative link that names no file ships a broken page; an absolute URL
on this site's own host bypasses that check and can pin a scheme or an alias this gate cannot
read; a stray robots meta on an indexable page, or a lost one on the 404 page, silently changes
what search engines index. From baseline 1.11.0 (SPECIFICATION section 4.1 items 0 and 3) a
draft for review is built on the `draft` branch and reviewed at
https://draft.secureconfig.pages.dev/draft/; the production branch (`main`) carries no /draft/
page, and no live page or published index refers to one (item 2). Nothing else in the suite
checks any of that. On the `draft` branch BASE below is "/draft/" (STAGED), and this gate covers
the staged tree under site/draft/ under the template's rules, as item 3 requires: PART 1 admits
exactly the real lower-case folder site/draft and the 301 lines of tools/draft_redirects.txt, and
PART 2 holds each staged page to the staged rules (STAGED PAGES below). At promotion BASE goes
back to "/" and every staged rule switches off. The sitemap gates import BASE and DRAFT below,
and BASE = "/" switches their staged-draft rules off; tools/check_sitemap.py refuses a /draft/
`loc` by its first segment at any base.

STAGED PAGES (only while STAGED): a page under site/draft/ carries exactly 1 robots meta element
whose content holds noindex, no canonical and no http-equiv; each of its URLs passes the live URL
rules, and a root-relative one also resolves to a file inside site/draft/ under BASE or is one of
STAGED_LIVE_FILES. A stylesheet under site/draft/ keeps its url() values inside
site/draft/assets/. Live pages still link no /draft/ page, and PART 3 is unchanged.

A PAGE is any file under site/ named .html or .htm in any case, read by the CSP gate's own suffix
rule (check_csp_hashes.name_suffix), so a page the CSP gate checks is a page this gate checks too.

PART 1, INDEXABILITY AND NO DRAFT TREE:
  - site/404.html and site/advisories/n8n-2026-11-07-jposluns.html (NOINDEX_PAGES) each carry
    exactly 1 robots meta element, read by html.parser (so a commented-out one does not count,
    attribute case and quoting do not matter, and of duplicate attributes the first counts, as in a
    browser), whose content is `noindex, nofollow` (case and spacing aside).
    advisories/n8n-2026-11-07-jposluns.html (ADVISORY) is the one unlisted advisory the maintainer
    keeps out of search, reachable only by its URL and linked from no page; it is admitted by that
    exact path, and any OTHER noindex page, the old advisories/n8n.html included, is still refused.
    Its plain-text copy, advisories/n8n-2026-11-07-jposluns.txt, is not a page, so this gate does
    not read it; quality/index.html (QUALITY) is the GQS 1.0 compliance matrix, kept out of search
    by the GQS-ADOPT decision and admitted by that exact path like the advisory;
  - every other page carries NO robots meta element at all: the generated pages are indexable and
    carry none, so one appearing is an edit this gate refuses rather than guesses about;
  - site/ holds no entry named `draft` in any case (a folder, with any file in it, or a file): the
    live site carries no /draft/ tree (SPECIFICATION section 4.1 items 0 and 3). Any case is
    refused, as a case-insensitive file system or server could serve `Draft/` at /draft/. While
    STAGED, the one exception is a real (not linked) lower-case folder site/draft, the staged
    tree; `Draft`, `DRAFT` and a file named `draft` are still refused;
  - site/_redirects, when present, holds only the fixed generator header (its first line), the
    entries of tools/redirects_allowlist.txt and, written only once a release record exists, the
    two latest links as the last 2 lines. Those are /downloads/secureconfig-latest.zip then
    /downloads/secureconfig-plugin-latest.zip, each `SOURCE TARGET 302` with single spaces and
    both targets one version's zips staged in site/downloads/. Every other line is refused, so a
    missing path still returns the 404 page with status 404. An allowlist entry is
    `SOURCE TARGET 302<TAB>REASON` with a reason that reason_present() in tools/_reason.py
    accepts and no whitespace at either end, and its raw source and target hold
    only printable ASCII (`!` to `~`). Every root-relative source and target is read in a normal
    form first: it is percent-decoded until it stops changing (at most DECODE_ROUNDS rounds). A
    field is refused when the decoding does not settle, when its decoded form carries any
    character outside printable ASCII (a space, control, invisible or non-ASCII character) or a
    backslash, when it carries a `.`, `..` or empty segment, when it carries a `*`, `:`, `?` or
    `#` (FIELD_MARKS), or when it starts `//` (scheme-relative). A host can read `*` as a splat
    and `:` as a placeholder, each matching more than one path, and `?` and `#` as a query or
    fragment the rules below would not read; a browser reads a backslash as a slash, and how a
    browser or a host reads any other refused character is not verified here, so a gated field
    is one exact literal path, spelled in printable ASCII. A source with a trailing slash is
    refused too: whether a host folds `/x/` and `/x` onto one request is not verified here, so a
    gated source has no second spelling. A source that an earlier entry already names, in any
    case once decoded, is refused as well: a host applies the first rule whose source matches,
    so a repeated source would make one entry shadow the other. A target is such a normal
    root-relative path naming a page, or a published file in PUBLISHED_TARGETS
    (scripts/build-site.py's PUBLISHED without _headers), under site/ that lies outside
    /downloads/, has no `.zip` name in any case, and whose bytes carry none of the archive
    signatures this gate reads (ARCHIVE_MAGICS at the start, or a tar magic at
    TAR_MAGIC_OFFSET), or an aged-out versioned zip's own GitHub release asset URL reached from
    /downloads/<zip>; any other absolute URL is refused. A target naming any other file under
    site/, the host's own _headers or _redirects and the advisory's plain-text copy among them,
    is refused, because a gated redirect leads only to a page or a file in PUBLISHED_TARGETS.
    An entry's source never names a file under site/ by its exact path, an `.html`, `.htm`,
    `/index.html` or `/index.htm` completion, or another case, staged archives included: whether
    the server would answer with the redirect or the file is not verified here, so a source that
    reads as a staged file in any of those spellings is refused. A target under /downloads/ is
    refused because a staged archive is reached by its own URL or the generated latest links,
    never through a gated redirect. A `.zip`-named or archive-signed target elsewhere under site/
    is refused because the release record vouches for no archive outside /downloads/.
    tools/check_hosted.py also holds each release-asset entry to the release record (a recorded
    zip that is no longer staged) and refuses any file under site/downloads/ that no record
    names. The literal 302 is required everywhere: a latest link answers 302, never 301, and so
    does every gated redirect. No source or target in the file or the allowlist names /draft/ in
    any case, percent-encoding or dot-segment spelling. An allowlist source whose first segment
    merely starts with `draft`, case folded and percent-decoded, such as /draft.html or /drafts,
    is refused too, so no gated source even resembles the draft tree. No file under site/ has a
    `-latest.zip` name, since a latest link is a 302 redirect with no bytes of its own.
    At any BASE the file also admits each 301 line of tools/moved_redirects.txt that
    moved_redirect_lines() accepts: a canonical root source naming no file under site/ and a
    target that is one of the INDEXABLE pages, neither opening with `draft`, so a moved root page
    such as /guides/ answers 301 to its new page. While STAGED, a tools/draft_redirects.txt line
    is admitted only when both fields are exactly /draft/<path> in canonical form.
    tools/check_hosted.py holds the file to the generator's output; tools/check_csp_hashes.py
    holds site/_headers, X-Robots-Tag included.

PART 2, SELF-CONTAINED:
  - every URL a page carries, in any attribute whose name ends in `href` or `src` (so `xlink:href`
    too) and in `srcset`, `imagesrcset`, `formaction`, `action`, `ping`, `poster` and `background`,
    is an in-page `#` anchor, a root-relative path that names a file under site/ (a folder path
    names its index.html), or an absolute http(s) URL with a non-empty authority written as
    `scheme://host`, on a host other than this site's. A root-relative path that decodes to a
    NUL or another character no file path can hold (unpathable() below) names no file, and is
    reported as a finding, never left to end the gate in a traceback;
  - refused, because a browser normalizes them onto a host or file the check above does not see:
    any whitespace, control character or backslash in a URL; `https:///host` and other spellings
    without a host right after `//`; this site's host in any case, with a trailing dot or
    percent-encoded (a same-site link is written root-relative, so the file check reads it); a
    host that is not plain ASCII after percent-decoding (fullwidth letters, U+3002 and the other
    forms IDNA maps onto ASCII); a `pages.dev` host (the Pages project's own aliases); a
    scheme-relative URL; and a relative path, since the pages use root-relative paths;
  - a `<link rel="canonical">` href, which is required to be absolute, has its own rule instead:
    each of the 9 indexable pages (INDEXABLE below) carries exactly 1, equal byte for byte to
    `https://secureconfig.ai` plus that page's own root path (`/`, `/details/`, ...,
    `/license/`); the 404 page and the unlisted site/advisories/n8n-2026-11-07-jposluns.html
    (NO_CANONICAL_PAGES, by exact path) carry none, not even their own; any other page carries at
    most its own;
  - any `http-equiv` attribute is refused (a refresh would navigate away without a link);
  - every link that opens a new tab carries the visually hidden "(opens in a new tab)";
  - only the landing page, the Disclosure page and the Licence page link the Disclosure and Licence
    pages (the owner's template note of 2026-11-03: they left the top bar), and no page links
    /draft/ (SPECIFICATION section 4.1 item 2). Both rules compare the FILE a root-relative URL
    resolves to, read as resolves() reads it (query and fragment cut, percent-decoded, dot
    segments resolved, a folder naming its index.html), with site/disclosure/index.html,
    site/license/index.html and anything under site/draft/ (first segment in any case), so
    `/draft/?x`, `/draft//`, `/guides/../draft/`, `/%64raft/` and `/draft/index.html#a` are each a
    link to /draft/. With no draft tree such a link names no file, which the rule above refuses;
    with a tree present, this rule names the link beside PART 1's draft-tree finding;
  - no stylesheet under site/ carries `@import` in any spelling (CSS escapes decoded), every
    `url(` in one is relative, decodes to no NUL or other character a file path cannot hold
    (each such `url(` is a finding too), and resolves to a file inside site/assets/, and a
    site/assets/site.css, where one exists (scripts/build-site.py --check allows that 1 file
    beside the pages and the copied files), matches the whole permitted grammar: rules (at the
    top level or inside `@media (prefers-color-scheme: dark|light)`) whose only declarations set
    `--sw` or `--logo-inset` to a number (baseline README, "Per-site constants").

PART 3, THE PUBLISHED INDEXES (site/llms.txt, site/llms-full.txt,
site/secureconfig-instructions.md, site/robots.txt and site/.well-known/security.txt): none of
them refers to /draft/. The rule is fail-closed: every reading below runs, and a line any of
them refuses is refused (reported once, naming the first form found on it):
  - each line (split at `\\n` only) is normalized twice, each round repeating until the line stops
    changing, at most 8 rounds (a line still changing in a 9th round is refused as undecodable),
    then Unicode NFKC, case folding and every `\\` read as `/`. The KEPT text's round is
    { percent-decode; `html.unescape` }; the DELETED text's round is { delete every C0 control
    but LF; percent-decode; `html.unescape` }, so a tab, CR or other control that splits a
    percent escape or a character reference, or that a decoding produces, is deleted before the
    next decoding reads it (`/dr%6<TAB>1ft/` reads as `/draft/`). Lines keep their numbers;
  - site/llms.txt, site/robots.txt and site/.well-known/security.txt are hand-written indexes that
    never need the word, so any literal `draft` in their deleted text is refused (form `word`),
    so a word split by a control character is refused too, and their markup is read by the
    `attribute`, `unparsed` and `carrier` forms, so a URL split by a line end is refused (a line
    end joins no prose, so "called" ending a line and "Raft" opening the next are accepted);
  - site/llms-full.txt, the generated guide corpus, uses "draft" in prose and in `draft-ietf-...`
    names, and site/secureconfig-instructions.md, the generated chat fallback file, is built from
    sources that may, so each of them is read structurally, each form on the kept and on the
    deleted text:
      `path`: a slash beside the word in prose, `/draft(?![a-z0-9_-])` or
         `(?<![a-z0-9_-])draft/`, which covers a path or URL written as text
         (`secureconfig.ai/draft/`, `%2Fdraft%2F`, `\\draft\\`, `/draft.html`);
      `destination`: every Markdown inline link `](` and reference definition `]:`, its
         destination read as CommonMark delimits one (after any whitespace, line ends and
         blockquote `>` markers, so a label spanning lines, a blockquote or list item and a
         destination on the next line are read; `<...>` on one line, or a run without
         whitespace whose parentheses balance; a `<` that never closes yields the rest of its
         line), and every CommonMark autolink `<scheme:...>`;
      `attribute`: html.parser (as the site's other HTML gates read pages) reads the raw text
         and the kept text; every value of an attribute that can navigate (a name ending in
         `href`, `src`, `action` or `srcset`, and `ping`, `poster`, `background`, `data`, `cite`,
         `codebase`, `longdesc`, `manifest`, `url`, `archive`, `usemap`, `itemid`, `profile`),
         whole and split at whitespace and commas, and every `content` value, whole and as a
         meta refresh URL parsed by the HTML standard's declarative refresh steps (`0;url=x`,
         `0, x`, `0 x`) on any element whatever its http-equiv. No element switches the parser
         into raw text (a `<script>` or `<title>` in prose cannot hide what follows), and a
         comment is read again as markup;
      `unparsed`: a tag start html.parser handed back as text, or left unfinished at the end of
         the file, that carries the word once its deleted form is read; and a URL urllib cannot
         split;
      `carrier` (in every published index): what holds script, CSS or a document, which this
         gate does not parse and which can build a URL from pieces or escapes, is refused
         whatever it holds: a `<script>` or `<style>` element (on the kept and deleted text), an
         `on...` handler, a `style` or `srcdoc` value, and a javascript:, vbscript: or data: URL
         in any attribute value, destination or autolink; an SVG animation value (`to`, `from`,
         `values`, `by`), a <param> `value`, and a URL with another scheme than http or https,
         are refused when they carry the word.
    A destination or attribute value is read as a browser reads a URL: tab, LF and CR deleted
    anywhere, every C0 control and space stripped from both ends, percent escapes and character
    references decoded until stable (at most 8 rounds, else `undecodable`), NFKC, case folded,
    `\\` read as `/`, then resolved against https://secureconfig.ai/llms-full.txt, dot segments
    removed on any host (a `?` or `#` decoded from `%3F` or `%23` is read both as ending the path
    and inside it); it is refused when the first segment of the resolved path is `draft` or
    `draft` followed by a character outside `[a-z0-9_-]` (`draft.html`, `draft#top`); a relative
    value opening with `draft` and such a character is refused before urlsplit reads it, as decoding
    can turn `draft%3Ax` into what urlsplit reads as a scheme.
    So `/draft/`, `./draft/`, `[x](draft)`, `[x](<draft>)`, `[x](draft#top)`, `[x]: draft`,
    `> [x]: draft`, `- [x]: draft`, `href="draft"`, `href="<U+0001>draft"`,
    `content="0 draft"`, `href="htt<LF>ps:draft"`, `href="dr%6<TAB>1ft"`, `srcset="x 1x, draft 2x"`,
    `secureconfig.ai/draft/`, `%2Fdraft%2F`, `/&#100;raft/`, `/dr&#9;aft/`, `/dr&#13;aft/`, a raw
    CR inside `/draft/`, a tab alone between `/draft` and "for", between "see" and `draft/`, and
    between `<a` and `href="draft"`, `\\draft\\` and `/draft.html` are refused, while "drafting",
    "drafted", "a draft.", "the draft's", "draft / final", "and Raft", "draft-ietf-oauth-v2-1",
    `content="This is a draft."` and `https://datatracker.ietf.org/doc/draft-ietf-oauth-v2-1/`
    are accepted.
  Each finding names the file, the line and the form, counting `\\n` only (a U+2028 or a `\\r`
  ends no line), and the file is read without newline translation.

Exit 0 ok, 1 on a finding, 2 on a read error.
Usage: python3 -I -B tools/check_draft.py [--root <repository root>]
"""
import argparse
import html
import os
import re
import sys
import unicodedata
from bisect import bisect_right
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_csp_hashes import name_suffix  # noqa: E402  (the CSP gate's page-name rule)
from _reason import reason_present  # noqa: E402  (the one rule for a present reason)

SITE = Path("site")
# The published base path and the draft tree the `draft` branch stages, imported by
# tools/check_sitemap.py and tools/check_sitemap_lastmod.py. At "/" their staged-draft rules
# switch off. This gate refuses any site/ entry named DRAFT_NAME, in any case (PART 1).
BASE = "/draft/"
DRAFT = Path("site") / "draft"
DRAFT_NAME = "draft"
# The staged-draft rules of this gate, on only while BASE is not "/" (the `draft` branch). At
# promotion BASE goes back to "/" and every staged rule below switches off with it.
STAGED = BASE != "/"
# The draft-only 301 lines tools/gen_hosted.py emits on the `draft` branch.
DRAFT_REDIRECTS = Path("tools") / "draft_redirects.txt"
# The one canonical form of a draft redirect field: /draft/ then lower-case letter, digit and
# hyphen segments and an optional trailing slash, as tools/gen_hosted.py DRAFT_ENTRY writes one.
DRAFT_REDIRECT_PATH = re.compile(r"/draft/(?:[a-z0-9-]+(?:/[a-z0-9-]+)*/?)?")
# The root 301s of moved root pages (/for-humans/ to /use/, /guides/ to /details/), written into
# site/_redirects by tools/gen_hosted.py at any BASE, so they outlive the draft branch.
MOVED_REDIRECTS = Path("tools") / "moved_redirects.txt"
MOVED_SOURCE = re.compile(r"/[a-z0-9-]+(?:/[a-z0-9-]+)*/?")
MOVED_TARGET = re.compile(r"/(?:[a-z0-9-]+/)+")
# The fixed root files a staged page may link without the base; they never move.
STAGED_LIVE_FILES = ("/llms.txt", "/llms-full.txt", "/secureconfig-instructions.md")
SITE_HOST = "secureconfig.ai"
# site/_redirects (PART 1): the generator's header, the gated allowlist and the two latest links.
# tools/gen_hosted.py writes the file whole; tools/test_hosted.py holds REDIRECTS_HEADER to the
# generator's own copy of the line, so the two spellings cannot drift apart.
REDIRECTS = Path("site") / "_redirects"
REDIRECTS_ALLOWLIST = Path("tools") / "redirects_allowlist.txt"
REDIRECTS_HEADER = ("# Generated by tools/gen_hosted.py from releases/ and "
                    "tools/redirects_allowlist.txt; do not edit by hand.")
LATEST_SUFFIX = "-latest.zip"
# Each latest link's source and the target shape of its kind, with the version captured.
LATEST_RULES = (
    ("/downloads/secureconfig-latest.zip",
     re.compile(r"/downloads/secureconfig-(1\.0\.[1-9][0-9]*)\.zip")),
    ("/downloads/secureconfig-plugin-latest.zip",
     re.compile(r"/downloads/secureconfig-plugin-(1\.0\.[1-9][0-9]*)\.zip")),
)
LATEST_SOURCES = tuple(source for source, _ in LATEST_RULES)
DOWNLOADS_NAME = "downloads"
# The files beside the pages a gated redirect may target: scripts/build-site.py's PUBLISHED
# without _headers, which, like _redirects, is the host's own configuration, not a page or a
# published file. tools/test_draft.py holds this list to PUBLISHED.
PUBLISHED_TARGETS = (".well-known/security.txt", "apple-touch-icon.png", "favicon.ico",
                     "favicon.svg", "images/secureconfig-card.png", "llms-full.txt", "llms.txt",
                     "robots.txt", "secureconfig-instructions.md", "sitemap.xml")
# The rule shape: each raw field is printable ASCII (`!` to `~`), so no control or invisible
# character, a raw U+FEFF included, can hide in a field or act as a second separator for a
# parser that splits a rule on more than a plain space.
ALLOW_ENTRY = re.compile(r"(/[!-~]+) ([!-~]+) 302")
# An aged-out zip's redirect target: that release's own GitHub asset, same version and name.
ASSET_TARGET = re.compile(r"https://github\.com/jposluns/secureconfig/releases/download/"
                          r"v(1\.0\.[1-9][0-9]*)/(secureconfig(?:-plugin)?-\1\.zip)")
NEWTAB = "(opens in a new tab)"
URL_FN = re.compile(r"url\(\s*(['\"]?)([^'\")]*)\1\s*\)", re.I)
# The pages that may link /disclosure/ and /license/ (the owner's template note of 2026-11-03).
ABOUT_PAGES = {"index.html", "disclosure/index.html", "license/index.html"}
# The files those 2 rules protect, compared after resolution (see resolved()).
ABOUT_TARGETS = ("disclosure/index.html", "license/index.html")
# The 9 indexable pages, each carrying exactly 1 canonical: the origin plus its own root path.
INDEXABLE = ("index.html", "details/index.html", "for-ai/index.html", "use/index.html",
             "install/index.html", "checklist/index.html", "about/index.html",
             "disclosure/index.html", "license/index.html")
NOTFOUND = "404.html"
# The one unlisted advisory page (the maintainer's instruction of 2026-11-07 gave it this dated
# name), as scripts/build-site.py ADVISORY_PAGE writes it.
ADVISORY = "advisories/n8n-2026-11-07-jposluns.html"
# The GQS 1.0 compliance matrix page, noindex by the GQS-ADOPT decision, as scripts/build-site.py
# writes it; kept out of search, in no menu or sitemap, and reachable by its URL.
QUALITY = "quality/index.html"
# The pages that carry NO canonical, not even their own URL, by exact path, with the name a finding
# gives each: the 404 page, the unlisted advisory and the quality matrix page, each kept out of
# search and not naming its URL as one to index. Any other page carries at most its own canonical.
NO_CANONICAL_PAGES = {NOTFOUND: "the 404 page",
                      ADVISORY: "the unlisted advisory page",
                      QUALITY: "the quality matrix page"}
# The published indexes (PART 3): the hand-written ones refuse the word, and the generated guide
# corpus and the generated chat fallback file refuse each form of the draft path, all read after
# normalized().
STRICT_INDEXES = ("llms.txt", "robots.txt", ".well-known/security.txt")
CORPUS_INDEXES = ("llms-full.txt", "secureconfig-instructions.md")
DRAFT_WORD = re.compile(r"draft")
# The PATH form: a slash on either side of the word, as a path or URL in prose carries it.
DRAFT_PATH = re.compile(r"/draft(?![a-z0-9_-])|(?<![a-z0-9_-])draft/")
# A path segment that names the draft tree: `draft` itself or `draft` followed by a mark that
# no longer reads as one name (`draft.html`, `draft#top`, `draft?x`).
DRAFT_SEGMENT = re.compile(r"draft(?![a-z0-9_-])")
# A relative URL in a published index resolves against the corpus file's own URL.
INDEX_BASE = f"https://{SITE_HOST}/llms-full.txt"
# What a browser strips from both ends of a URL (every C0 control and the space), and what it
# deletes anywhere inside one (tab, LF and CR).
URL_STRIP = "".join(map(chr, range(0x21)))
URL_DELETE = dict.fromkeys(map(ord, "\t\n\r"))
# Every C0 control but LF, deleted from the DELETED text (LF stays, so lines keep their numbers).
C0_DELETE = dict.fromkeys(c for c in range(0x20) if c != 0x0A)
HTML_SPACE = " \t\n\f\r"
# The attribute names whose value can navigate: any name ending in href, src, action or srcset
# (so xlink:href, formaction, data-src and imagesrcset too) and these whole names. `content` is
# read as itself and as a meta refresh URL, on any element and whatever its http-equiv.
NAV_SUFFIX = re.compile(r"(?:href|src|action|srcset)\Z")
NAV_NAMES = {"ping", "poster", "background", "data", "cite", "codebase", "longdesc", "manifest",
             "url", "content", "archive", "usemap", "itemid", "profile"}
# A tag start html.parser handed back as text, which it therefore did not parse.
TAG_START = re.compile(r"<[a-z/!?]", re.I)
# A CommonMark autolink, `<scheme:...>`, whose URL is read as a destination.
AUTOLINK = re.compile(r"<([a-z][a-z0-9+.-]{1,31}:[^\s<>]*)>", re.I)
# Values that hold script, CSS or a document, which this gate does not parse and which can
# build a URL from pieces or escapes, so any of them is refused (form `carrier`): an `on...`
# handler, a `style` or `srcdoc` value, a javascript:, vbscript: or data: URL, and a <script> or
# <style> element (matched on the decoded text). SVG animation values and a <param> value hold
# a literal URL, so they are refused when they carry the word.
SCRIPT_URL = re.compile(r"(?:java|vb)script:|data:", re.I)
SCRIPT_SCHEMES = ("javascript", "vbscript", "data")
CARRIER_NAMES = {"style", "srcdoc"}
WORD_CARRIER_NAMES = {"to", "from", "values", "by", "value"}
CARRIER_ELEMENT = re.compile(r"<(?:script|style)(?![a-z0-9-])")
DECODE_ROUNDS = 8
# A redirect field is one exact literal path, so each of these marks is refused in a decoded
# root-relative field: a host can read `*` as a splat and `:` as a placeholder, each matching
# more than one path, and `?` and `#` as a query or fragment the redirect rules would not read.
FIELD_MARKS = "*:?#"
# The archive signatures the target rule reads by content: the zip local-file, empty and
# spanned headers, gzip, bzip2, xz, zstd, 7z and rar at offset 0, and the two ustar magics of a
# tar header at offset TAR_MAGIC_OFFSET.
ARCHIVE_MAGICS = (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08", b"\x1f\x8b", b"BZh",
                  b"\xfd7zXZ\x00", b"\x28\xb5\x2f\xfd", b"7z\xbc\xaf\x27\x1c", b"Rar!\x1a\x07")
TAR_MAGIC_OFFSET = 257
TAR_MAGICS = (b"ustar\x00", b"ustar ")
# The pages that carry a robots meta, each exactly 'noindex, nofollow', and what every other page
# must not carry at all. The 404 page is the not-found page; ADVISORY is the one unlisted
# advisory the maintainer keeps out of search (reachable only by its URL, linked from no page, and
# absent from every index); QUALITY is the compliance matrix page, noindex by the GQS-ADOPT
# decision. Any OTHER noindex page is still refused, by exact path.
NOINDEX_PAGES = {NOTFOUND, ADVISORY, QUALITY}
URL_LISTS = {"srcset", "imagesrcset"}
URL_NAMES = {"formaction", "action", "ping", "poster", "background"}
BAD_URL_CHARS = re.compile(r"[\x00-\x20\x7f\\]")
AUTHORITY = re.compile(r"(?i)^https?://[^/?#\\\s]")
# site.css: the whole permitted grammar (comments removed first).
DECL = r"\s*--(?:sw|logo-inset)\s*:\s*\d+(?:\.\d+)?\s*"
RULE = rf"\s*[^{{}};@\\]+\{{{DECL}(?:;{DECL})*;?\s*\}}"
MEDIA = rf"\s*@media\s*\(\s*prefers-color-scheme\s*:\s*(?:dark|light)\s*\)\s*\{{(?:{RULE})+\s*\}}"
SITE_CSS = re.compile(rf"(?:{RULE}|{MEDIA})+\s*")
CSS_COMMENT = re.compile(r"/\*.*?\*/", re.S)
CSS_ESCAPE = re.compile(r"\\([0-9a-fA-F]{1,6})[ \t\n\r\f]?|\\(.)", re.S)
AT_KEYWORD = re.compile(r"@((?:[A-Za-z0-9_-]|\\[0-9a-fA-F]{1,6}[ \t\n\r\f]?|\\[^\n\r\f0-9a-fA-F])+)")


def page_files(base):
    """Every .html or .htm file under base, in any case, as the CSP gate names a page."""
    if not base.is_dir():
        return []
    return sorted(p for p in base.rglob("*") if p.is_file() and name_suffix(p.name) in (".html", ".htm"))


def in_draft(rel):
    """True when a path relative to site/ lies in the draft tree: its first segment, in any case,
    is DRAFT_NAME."""
    return bool(rel.parts) and rel.parts[0].casefold() == DRAFT_NAME


def staged_tree(root, rel):
    """True when the staged rules hold a path relative to site/: STAGED is on, its first segment
    is exactly DRAFT_NAME (lower case), and site/draft is a real folder, not a link."""
    tree = root / DRAFT
    return (STAGED and bool(rel.parts) and rel.parts[0] == DRAFT_NAME
            and tree.is_dir() and not tree.is_symlink())


def staged_url(root, value):
    """None when a root-relative URL on a staged page is allowed, else the reason: it resolves
    to a file inside the staged tree under BASE, or it is one of STAGED_LIVE_FILES."""
    if value in STAGED_LIVE_FILES:
        return None if resolves(root, value) else "names no file under site/"
    if not value.startswith(BASE):
        return (f"leaves the staged tree; a staged page links inside {BASE} or to one of "
                f"{', '.join(STAGED_LIVE_FILES)}")
    target = resolved(root, value)
    if target is None or not resolves(root, value):
        return "names no file under site/"
    try:
        target.relative_to((root / DRAFT).resolve())
    except ValueError:
        return f"resolves outside the staged tree {DRAFT}"
    return None


def draft_redirect_lines(root):
    """The lines of tools/draft_redirects.txt that site/_redirects admits while STAGED is on:
    each exactly `source target 301` with single spaces, both fields in the canonical form
    /draft/<path> (DRAFT_REDIRECT_PATH: lower-case letter, digit and hyphen segments, an optional
    trailing slash, so no `//`, dot, percent, upper-case or empty segment), a source other
    than its target, the source naming no file under site/ in any spelling source_forms() reads,
    and the target resolving to a file inside the staged tree site/draft/ (staged_url()). Any
    other line is not admitted, so site/_redirects carrying it is refused."""
    return {line for line, why in draft_redirect_verdicts(root).items() if why is None}


def draft_redirect_verdicts(root):
    """Each line of tools/draft_redirects.txt, while STAGED is on, mapped to None when
    draft_redirect_lines() admits it, or else to the draft check it fails, so a refusal of a
    listed line names its cause."""
    path = root / DRAFT_REDIRECTS
    if not STAGED or not path.is_file():
        return {}
    staged = set()
    if (root / SITE).is_dir():
        staged = {p.relative_to(root / SITE).as_posix().casefold()
                  for p in (root / SITE).rglob("*") if p.is_file()}
    verdicts = {}
    for line in path.read_text(encoding="utf-8").split("\n"):
        if not line or line.startswith("#"):
            continue
        parts = line.split(" ")
        if not (len(parts) == 3 and parts[2] == "301" and parts[0] != parts[1]
                and all(DRAFT_REDIRECT_PATH.fullmatch(p) for p in parts[:2])):
            why = ("is not `SOURCE TARGET 301` with single spaces, a source other than its "
                   "target and both fields in the canonical form /draft/<path>")
        elif any(form in staged for form in source_forms(parts[0])):
            why = "has a source that names a staged file under site/, which the 301 would shadow"
        elif not staged_tree(root, Path(DRAFT_NAME)) or staged_url(root, parts[1]) is not None:
            why = f"has a target that names no staged file inside {DRAFT}"
        else:
            why = None
        verdicts[line] = why
    return verdicts


def moved_redirect_lines(root):
    """The lines of tools/moved_redirects.txt that site/_redirects admits at any BASE: the root
    301s of moved root pages, each exactly `source target 301` with single spaces, both fields
    canonical root paths (MOVED_SOURCE, MOVED_TARGET), neither field's first segment starting
    with DRAFT_NAME, the source naming no file under site/ in any spelling source_forms() reads,
    and the target one of the INDEXABLE pages. Any other line is not admitted."""
    path = root / MOVED_REDIRECTS
    if not path.is_file():
        return set()
    staged = set()
    if (root / SITE).is_dir():
        staged = {p.relative_to(root / SITE).as_posix().casefold()
                  for p in (root / SITE).rglob("*") if p.is_file()}
    site = (root / SITE).resolve()
    lines = set()
    for line in path.read_text(encoding="utf-8").split("\n"):
        if not line or line.startswith("#"):
            continue
        parts = line.split(" ")
        if not (len(parts) == 3 and parts[2] == "301" and MOVED_SOURCE.fullmatch(parts[0])
                and MOVED_TARGET.fullmatch(parts[1])):
            continue
        source, target = parts[0], parts[1]
        if draft_source(source) or draft_source(target):
            continue
        if any(form in staged for form in source_forms(source)):
            continue
        file = resolved(root, target)
        if file is None or not file.is_file() or file.relative_to(site).as_posix() not in INDEXABLE:
            continue
        lines.add(line)
    return lines


def site_host(host):
    """True for this site's host or a Pages alias, after the normalizations a browser applies."""
    host = unquote(host or "").lower().rstrip(".")
    return (host == SITE_HOST or host.endswith("." + SITE_HOST) or host == "pages.dev"
            or host.endswith(".pages.dev"))


class Page(HTMLParser):
    """URLs, robots meta elements, http-equiv attributes and new-tab links of 1 page."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.urls = []          # (line, attribute, value)
        self.canonicals = []    # (line, value) of each <link rel="canonical"> href
        self.robots = []        # (line, content)
        self.http_equiv = []    # line
        self.newtab = []        # (line, text)
        self._open = []

    def handle_starttag(self, tag, attrs):
        line = self.getpos()[0]
        names = {k for k, _ in attrs}
        # A <link rel="canonical"> href is required to be absolute, so it has its own rule
        # (check() below) instead of the same-site refusal; the first rel counts, as in a browser.
        rels = [v for k, v in attrs if k == "rel"]
        canonical = tag == "link" and bool(rels) and (rels[0] or "").strip().lower() == "canonical"
        for k, v in attrs:
            if v is None:
                continue
            if canonical and k == "href":
                self.canonicals.append((line, v))
                continue
            if k in URL_LISTS:
                for part in v.split(","):
                    if part.strip():
                        self.urls.append((line, k, part.strip().split()[0]))
            elif k == "ping":
                for part in v.split():
                    self.urls.append((line, k, part))
            elif k.endswith("href") or k.endswith("src") or k in URL_NAMES:
                self.urls.append((line, k, v))
        # A browser keeps the first of duplicate attributes, so this reads them the same way.
        a = {}
        for k, v in attrs:
            a.setdefault(k, v or "")
        if "http-equiv" in names:
            self.http_equiv.append(line)
        if tag == "meta" and a.get("name", "").strip().lower() == "robots":
            self.robots.append((line, a.get("content", "")))
        if tag == "a":
            # An aria-label replaces the link text as its accessible name, so it may carry the hint.
            self._open.append([line, a.get("aria-label", ""), a.get("target") == "_blank"])

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_data(self, data):
        for a in self._open:
            a[1] += data

    def handle_endtag(self, tag):
        if tag == "a" and self._open:
            line, text, blank = self._open.pop()
            if blank:
                self.newtab.append((line, text))


def parse(text):
    p = Page()
    p.feed(text)
    p.close()
    return p


def unpathable(text):
    """None when every character of text can be part of a file path, else what cannot: a NUL,
    at which the operating system would end the name (Path.resolve() raises ValueError on
    one), or a character the file system encoding cannot encode, which no file name holds. A
    link or a stylesheet url() that decodes to one names no file, and is reported as a
    finding."""
    if "\x00" in text:
        return "a NUL character"
    try:
        os.fsencode(text)
    except UnicodeError:
        return "a character the file system encoding cannot encode"
    return None


def link_path(path):
    """A root-relative path's part under site/: its query and fragment cut, percent-decoded."""
    return unquote(path.lstrip("/").split("#", 1)[0].split("?", 1)[0])


def resolved(root, path):
    """The resolved file a root-relative path names under site/ (query and fragment cut,
    percent-decoded, dot segments resolved, a folder naming its index.html), or None when it
    leaves site/ or decodes to a character no file path can hold (unpathable())."""
    rel = link_path(path)
    if unpathable(rel):
        return None
    target = (root / SITE / rel)
    if rel == "" or rel.endswith("/"):
        target = target / "index.html"
    target = target.resolve()
    try:
        target.relative_to((root / SITE).resolve())
    except ValueError:
        return None
    return target


def resolves(root, path):
    """True when a root-relative path names a file under site/."""
    target = resolved(root, path)
    return target is not None and target.is_file()


def normalized(text, delete=None):
    """Published-index text (PART 3) put through { delete; percent-decode; html.unescape } until
    stable, then NFKC, case folded and with `\\` read as `/`, or None when it still changes in
    round DECODE_ROUNDS + 1. delete is a str.translate table of characters deleted in every
    round (None deletes nothing: the KEPT text; C0_DELETE gives the DELETED text), so a control
    that splits a percent escape or a character reference, or that a decoding produces, is
    deleted before the next decoding reads it."""
    for _ in range(DECODE_ROUNDS + 1):
        decoded = text.translate(delete) if delete else text
        decoded = html.unescape(unquote(decoded))
        if decoded == text:
            return unicodedata.normalize("NFKC", text).casefold().replace("\\", "/")
        text = decoded
    return None


def refresh_url(content):
    """The URL of a meta refresh content value, parsed as the HTML standard's shared declarative
    refresh steps parse it (`0;url=x`, `0, 'x'`, `0 x`), or None when it is no refresh."""
    rest = content.lstrip(HTML_SPACE)
    digits = re.match(r"[0-9]*(?:\.[0-9.]*)?", rest).end()
    if not digits:
        return None
    rest = rest[digits:]
    if rest and rest[0] not in ";," + HTML_SPACE:
        return None
    rest = rest.lstrip(HTML_SPACE)
    if rest[:1] in (";", ","):
        rest = rest[1:].lstrip(HTML_SPACE)
    if rest[:3].lower() == "url":
        after = rest[3:].lstrip(HTML_SPACE)
        if after[:1] == "=":
            rest = after[1:].lstrip(HTML_SPACE)
    if rest[:1] in ("'", '"'):
        rest = rest[1:].split(rest[0], 1)[0]
    return rest or None


def draft_url(value, schemes=True):
    """'draft' when value, read as a browser reads a URL (tab, LF and CR deleted anywhere, C0
    controls and spaces stripped at both ends, percent escapes and character references decoded
    until stable, NFKC, case folded, `\\` read as `/`) and resolved against INDEX_BASE, has a
    first path segment naming the draft tree (DRAFT_SEGMENT), on any host; a relative value
    opening with `draft` and a non-name character is refused before urlsplit reads it;
    'carrier' when schemes is true and the value has a scheme other than http or https and
    carries the word; 'undecodable' when the decoding does not settle in DECODE_ROUNDS rounds;
    'unparsed' when urllib cannot read it; else None. schemes is false only for a whole
    `content` value, which is prose unless it is a refresh, and for a piece of an attribute value
    split at whitespace and commas, whose whole value is read with schemes true."""
    for _ in range(DECODE_ROUNDS + 1):
        decoded = html.unescape(unquote(value.translate(URL_DELETE).strip(URL_STRIP)))
        if decoded == value:
            break
        value = decoded
    else:
        return "undecodable"
    value = unicodedata.normalize("NFKC", value).translate(URL_DELETE).strip(URL_STRIP)
    value = value.casefold().replace("\\", "/")
    # A relative value that opens with the word: decoding can turn `draft%3ax` into `draft:x`,
    # which urlsplit reads as a scheme though a browser resolves the encoded form to /draft%3ax.
    if DRAFT_SEGMENT.match(re.sub(r"\A(?:\./)+", "", value)):
        return "draft"
    try:
        scheme = urlsplit(value).scheme
        path = urlsplit(urljoin(INDEX_BASE, value)).path
        # urljoin keeps the dot segments of a value with its own host (`//host/x/../draft`),
        # which a browser removes, so the path is resolved once more as a root-relative one.
        path = urlsplit(urljoin(INDEX_BASE, "/." + path)).path
    except ValueError:
        return "unparsed"
    # Decoding turns `%3F` and `%23` into `?` and `#`, which end the path, though a browser
    # keeps them encoded inside it (`x%3F/../draft` is /draft), so the path is also read with
    # both kept in it. Kept in, a `?` or `#` before the host's end moves what follows it into
    # the authority (`https://host?a[0]=1`, or `https://a%3F[@host/draft`, a user name a browser
    # reads before the host), where a bracket makes urlsplit raise, so `[` and `]` are kept
    # encoded in this reading too; neither starts or ends a path segment.
    try:
        whole = value.replace("?", "%3f").replace("#", "%23").replace("[", "%5b")
        whole = urlsplit(urljoin(INDEX_BASE, whole.replace("]", "%5d"))).path
        whole = urlsplit(urljoin(INDEX_BASE, "/." + whole)).path
    except ValueError:
        return "unparsed"
    # A javascript:, vbscript: or data: URL is not parsed, so any is refused; another scheme
    # than http or https is not resolved as a path, so carrying the word refuses it.
    if schemes and (scheme in SCRIPT_SCHEMES
                    or scheme not in ("", "http", "https") and DRAFT_WORD.search(value)):
        return "carrier"
    firsts = (p.lstrip("/").split("/", 1)[0] for p in (path, whole))
    return "draft" if any(DRAFT_SEGMENT.match(first) for first in firsts) else None


class IndexMarkup(HTMLParser):
    """Every navigating attribute value in a published index (html.parser, as the site's other
    HTML gates read pages), the meta refresh URL of every `content` value, and each tag start it
    handed back as text. No element switches it into raw text, so a `<script>`, `<title>` or
    `<textarea>` named in prose cannot hide the rest of the file; a comment is read again as
    markup, so a tag inside one is read too."""
    CDATA_CONTENT_ELEMENTS = ()
    RCDATA_CONTENT_ELEMENTS = ()

    def __init__(self, line_offset=0):
        super().__init__(convert_charrefs=True)
        self.line_base = line_offset
        self.urls = []          # (line, attribute, value, schemes)
        self.unparsed = []      # (line, text)
        self.carriers = []      # (line, text)

    def handle_starttag(self, tag, attrs):
        line = self.getpos()[0] + self.line_base
        for k, v in attrs:
            if not v:
                continue
            # Script, CSS and inner documents are not parsed, and script or CSS can build a URL
            # from pieces or escapes, so an `on...` handler, a `style` or `srcdoc` value and any
            # value that is a javascript:, vbscript: or data: URL is refused whatever it holds;
            # an SVG animation value or a <param> value carrying the word is refused too (form
            # `carrier`). A value that does not settle is read as carrying the word.
            decoded = normalized(v, C0_DELETE) or "draft"
            if (k.startswith("on") or k in CARRIER_NAMES
                    or SCRIPT_URL.match(decoded.lstrip(URL_STRIP))):
                self.carriers.append((line, f"{k}={v}"))
                continue
            # The value is read with its line ends deleted, as a browser deletes them from the URL.
            if k in WORD_CARRIER_NAMES and DRAFT_WORD.search(decoded.translate(URL_DELETE)):
                self.carriers.append((line, f"{k}={v}"))
            if k == "content":
                values = [(v, False), (refresh_url(v), True)]
            elif NAV_SUFFIX.search(k) or k in NAV_NAMES:
                # A piece split at whitespace or a comma (a srcset or ping candidate) is read for
                # its path only: splitting `htt<LF>ps:x` makes a scheme the whole value lacks.
                values = [(v, True), *((p, False) for p in re.split(r"[\s,]+", v))]
            else:
                continue
            self.urls.extend((line, k, value, s) for value, s in values if value)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_comment(self, data):
        inner = IndexMarkup(self.getpos()[0] + self.line_base - 1)
        inner.feed(data)
        inner.close()
        self.urls.extend(inner.urls)
        self.unparsed.extend(inner.unparsed)
        self.carriers.extend(inner.carriers)

    def handle_data(self, data):
        line = self.getpos()[0] + self.line_base
        for m in TAG_START.finditer(data):
            end = data.find(">", m.end())
            piece = data[m.start():] if end < 0 else data[m.start():end + 1]
            if DRAFT_WORD.search(normalized(piece, C0_DELETE) or "draft"):
                self.unparsed.append((line + data.count("\n", 0, m.start()), piece))


def markup_refs(text):
    """(line, form, value) for each navigating attribute value or refresh URL in text that names
    the draft tree or cannot be read, and for each tag start html.parser did not parse that
    carries the word."""
    parser = IndexMarkup()
    parser.feed(text)
    # What feed() left unread is markup it could not finish (a tag still open at the end of the
    # file, which close() would drop), so it is refused when it carries the word.
    left = parser.rawdata
    parser.close()
    refs = [(line, "unparsed", piece) for line, piece in parser.unparsed]
    for m in TAG_START.finditer(left):
        piece = left[m.start():]
        if DRAFT_WORD.search(normalized(piece, C0_DELETE) or "draft"):
            line = text.count("\n", 0, len(text) - len(left) + m.start()) + 1
            refs.append((line, "unparsed", piece[:60]))
            break
    if parser.rawdata:
        refs.append((text.count("\n") + 1, "unparsed", parser.rawdata[:60]))
    refs.extend((line, "carrier", piece) for line, piece in parser.carriers)
    for line, name, value, schemes in parser.urls:
        verdict = draft_url(value, schemes)
        if verdict:
            form = "attribute" if verdict == "draft" else verdict
            refs.append((line, form, f"{name}={value}"))
    return refs


def destinations(joined):
    """(offset, destination) for each Markdown inline link `](` and reference definition `]:`
    in joined, read as CommonMark reads a destination: after any whitespace, line ends and
    blockquote `>` markers, either `<...>` on one line or a run without whitespace whose
    parentheses balance. A `<` with no closing `>` on its line yields the rest of that line, so
    a destination this reader cannot delimit is still read whole."""
    for m in re.finditer(r"\]\(|\]:", joined):
        i = m.end()
        while i < len(joined) and joined[i] in " \t\r\n\f\v>":
            i += 1
        if joined[i:i + 1] == "<":
            line_end = joined.find("\n", i)
            line_end = len(joined) if line_end < 0 else line_end
            close = joined.find(">", i + 1, line_end)
            yield m.start(), joined[i + 1:line_end if close < 0 else close]
            continue
        j, depth = i, 0
        while j < len(joined) and not joined[j].isspace():
            if joined[j] == "(":
                depth += 1
            elif joined[j] == ")":
                if depth == 0 and m.group() == "](":
                    break
                depth -= 1
            j += 1
        yield m.start(), joined[i:j]


def index_refs(name, text):
    """(line, form, excerpt) for each PART 3 refusal in 1 published index, lines counted by `\\n`
    only. Forms: `undecodable` (a line or URL still changing after DECODE_ROUNDS rounds), `word`
    (a hand-written index carrying the literal word), `path` (DRAFT_PATH in prose),
    `destination` (a Markdown destination naming the draft tree), `attribute` (a navigating
    attribute or refresh URL naming it), `unparsed` (markup the parser did not read that
    carries the word, or a URL urllib cannot read) and `carrier` (script, CSS, an inner
    document or a non-http URL, which the gate does not parse)."""
    refs = []
    kept, cut = [], []
    for n, line in enumerate(text.split("\n"), 1):
        k, c = normalized(line), normalized(line, C0_DELETE)
        if k is None or c is None:
            refs.append((n, "undecodable", line[:60]))
        kept.append(k or "")
        cut.append(c or "")

    def matches(lines, pattern, form, join="\n"):
        starts, at = [], 0
        for line in lines:
            starts.append(at)
            at += len(line) + len(join)
        joined = join.join(lines)
        for m in pattern.finditer(joined):
            refs.append((bisect_right(starts, m.start()),
                         form, joined[max(0, m.start() - 20):m.end() + 20]))
        return joined, starts

    if name in STRICT_INDEXES:
        # The literal word on the deleted text; a URL split by a line end is read by the
        # attribute form below (a browser deletes a line end inside a URL, but joins no prose).
        joined, starts = matches(cut, DRAFT_WORD, "word")
        for m in CARRIER_ELEMENT.finditer(joined):
            refs.append((bisect_right(starts, m.start()), "carrier",
                         joined[m.start():m.end() + 40]))
        # A javascript:, vbscript: or data: URL as a Markdown destination or autolink is a
        # carrier here too (`<javascript:location='/dr'+'aft/'>` holds no literal word).
        for at, value in destinations(joined):
            if draft_url(value) == "carrier":
                refs.append((bisect_right(starts, at), "carrier", joined[at:at + len(value) + 22]))
        for m in AUTOLINK.finditer(joined):
            if draft_url(m.group(1)) == "carrier":
                refs.append((bisect_right(starts, m.start()), "carrier", m.group()))
        refs.extend(markup_refs(text))
        return refs
    for lines in (kept, cut):
        joined, starts = matches(lines, DRAFT_PATH, "path")
        for at, value in destinations(joined):
            verdict = draft_url(value)
            if verdict:
                form = "destination" if verdict == "draft" else verdict
                refs.append((bisect_right(starts, at), form, joined[at:at + len(value) + 22]))
        for m in AUTOLINK.finditer(joined):
            verdict = draft_url(m.group(1))
            if verdict:
                form = "destination" if verdict == "draft" else verdict
                refs.append((bisect_right(starts, m.start()), form, m.group()))
        # A <script> or <style> element is not parsed, so any is refused.
        for m in CARRIER_ELEMENT.finditer(joined):
            refs.append((bisect_right(starts, m.start()), "carrier",
                         joined[m.start():m.end() + 40]))
    refs.extend(markup_refs(text))
    refs.extend(markup_refs("\n".join(kept)))
    return refs


def index_findings(name, text):
    """The PART 3 findings for 1 published index under site/, each naming the file and line, one
    per line (the first form found on it named)."""
    first = {}
    for n, form, excerpt in index_refs(name, text):
        first.setdefault(n, (form, excerpt))
    findings = []
    for n, (form, excerpt) in sorted(first.items()):
        if form == "undecodable":
            why = (f"a line still changing after {DECODE_ROUNDS} rounds of percent-decoding and "
                   f"character-reference decoding")
            findings.append(f"{SITE}/{name}:{n}: the published-index rule refuses {why} "
                            f"({excerpt!r}); no published index refers to /draft/")
            continue
        why = {"word": "this hand-written index never carries the word draft",
               "path": "a path naming the draft tree",
               "destination": "a Markdown link destination resolving to /draft/",
               "attribute": "an attribute or meta refresh URL resolving to /draft/",
               "unparsed": "markup or a URL the parser could not read, so it is refused",
               "carrier": "script, CSS or an inner document, refused whatever it holds, or a "
                          "URL with another scheme than http or https carrying the word, which "
                          "the gate does not parse"}[form]
        findings.append(f"{SITE}/{name}:{n}: the published-index rule refuses {excerpt!r} "
                        f"({form}: {why}); no published index refers to /draft/")
    return findings


def own_url(page_rel):
    """A page's own canonical URL: the origin plus its root path (a folder's index.html is the
    folder)."""
    if page_rel == "index.html" or page_rel.endswith("/index.html"):
        page_rel = page_rel[:-len("index.html")]
    return f"https://{SITE_HOST}/{page_rel}"


def check_url(root, value):
    """None when the value is allowed on a page, else the reason it is not."""
    if BAD_URL_CHARS.search(value):
        return ("carries whitespace, a control character or a backslash, which a browser strips "
                "or reads as a slash")
    if value.startswith("#"):
        return None
    parts = urlsplit(value)
    if parts.scheme:
        if parts.scheme.lower() not in ("http", "https"):
            return f"uses the {parts.scheme}: scheme"
        if not AUTHORITY.match(value):
            return ("has no host right after //, a form a browser normalizes onto another host "
                    "(`https:///secureconfig.ai/` opens secureconfig.ai)")
        host = unquote(parts.hostname or "")
        if not host.isascii():
            return ("has a host that is not plain ASCII, which a browser maps onto another host "
                    "(`secureconfig。ai` and fullwidth letters open secureconfig.ai)")
        if site_host(host):
            return ("is an absolute URL on this site's own host; a same-site link is written "
                    "root-relative, so what is checked is the file that is served")
        return None
    if value.startswith("//"):
        return "is a scheme-relative URL"
    if not value.startswith("/"):
        return "is a relative path; the pages use root-relative paths"
    unusable = unpathable(link_path(value))
    if unusable:
        return f"decodes to {unusable}, which no file path can hold, so it names no file"
    if not resolves(root, value):
        return "names no file under site/"
    return None


def css_unescape(text):
    return CSS_ESCAPE.sub(lambda m: chr(int(m.group(1), 16)) if m.group(1) else m.group(2), text)


def clean_field(value):
    """(the normal form of a root-relative redirect field, None), or (None, why it is refused).
    The field is percent-decoded until it stops changing (at most DECODE_ROUNDS rounds). It is
    refused when the decoding does not settle, when its decoded form carries any character
    outside printable ASCII (`!` to `~`) or a backslash, when it carries a `.`, `..` or empty
    segment, when it carries one of FIELD_MARKS (`*`, `:`, `?` or `#`), or when it is
    scheme-relative. A browser or a host reads each of those as more, or as other, than one
    exact literal path, or reads it in a way this gate does not verify. Every rule then reads
    the normal form, the one path the entry is about."""
    if value.startswith("//"):
        return None, "is scheme-relative, which a browser reads as a URL on another host"
    for _ in range(DECODE_ROUNDS + 1):
        decoded = unquote(value)
        if decoded == value:
            break
        value = decoded
    else:
        return None, f"still changes after {DECODE_ROUNDS} rounds of percent-decoding"
    if not value.isascii() or not value.isprintable() or " " in value or "\\" in value:
        return None, ("decodes to a character outside printable ASCII `!` to `~` (a space, "
                      "control, invisible or non-ASCII character), or to a backslash; how a "
                      "browser or a host reads such a character in a rule is not verified "
                      "here, so a gated field carries none of them")
    segments = value.split("/")[1:]
    if "." in segments or ".." in segments:
        return None, ("carries a `.` or `..` segment, which a browser folds onto another path "
                      "before requesting it")
    if "" in segments[:-1]:
        return None, "carries an empty segment, which can be read as another path"
    for mark in FIELD_MARKS:
        if mark in value:
            return None, (f"carries `{mark}`; a gated field is one exact literal path, and a "
                          f"host can read `*` as a splat, `:` as a placeholder, and `?` or `#` "
                          f"as a query or fragment, each matching or meaning more than that "
                          f"one path")
    return value, None


def source_forms(value):
    """The staged files a redirect source could be served as, relative to site/ and case folded:
    the path itself and its .html, .htm, /index.html and /index.htm completions, and, for the
    empty or trailing-slash folder form, that folder's index.html and index.htm."""
    rel = value.lstrip("/").casefold()
    if rel == "" or rel.endswith("/"):
        return (rel + "index.html", rel + "index.htm")
    return (rel, rel + ".html", rel + ".htm", rel + "/index.html", rel + "/index.htm")


def looks_like_archive(path):
    """True when the file's bytes open with one of ARCHIVE_MAGICS or carry a ustar magic at
    TAR_MAGIC_OFFSET: the archive forms this gate identifies by content, not by name."""
    with path.open("rb") as handle:
        head = handle.read(TAR_MAGIC_OFFSET + 6)
    return (head.startswith(ARCHIVE_MAGICS)
            or head[TAR_MAGIC_OFFSET:TAR_MAGIC_OFFSET + 6] in TAR_MAGICS)


def draft_path(value):
    """True when a redirect field names /draft/: a root-relative path whose first segment, in any
    case and percent-decoded, is DRAFT_NAME."""
    if not value.startswith("/"):
        return False
    return in_draft(Path(unquote(value.lstrip("/"))))


def draft_source(value):
    """True when a redirect source's first segment, in any case and percent-decoded, starts with
    DRAFT_NAME: /draft itself, and a name that merely opens with it, such as /draft.html or
    /drafts."""
    if not value.startswith("/"):
        return False
    parts = Path(unquote(value.lstrip("/"))).parts
    return bool(parts) and parts[0].casefold().startswith(DRAFT_NAME)


def downloads_path(value):
    """True when a redirect field lies under /downloads/: a root-relative path whose first
    segment, in any case and percent-decoded, is DOWNLOADS_NAME."""
    if not value.startswith("/"):
        return False
    parts = Path(unquote(value.lstrip("/"))).parts
    return bool(parts) and parts[0].casefold() == DOWNLOADS_NAME


def allowlist_entries(root):
    """(the valid rules of tools/redirects_allowlist.txt, the findings for the others). A missing
    file is an empty list, so site/_redirects then admits only the header and the latest links."""
    path = root / REDIRECTS_ALLOWLIST
    rules, findings = [], []
    if not path.is_file():
        return rules, findings
    # Every file under site/, case folded, for the source shadow rule below; the original
    # spelling is kept for the finding.
    staged = {}
    if (root / SITE).is_dir():
        for entry in sorted(p for p in (root / SITE).rglob("*") if p.is_file()):
            rel = entry.relative_to(root / SITE).as_posix()
            staged.setdefault(rel.casefold(), rel)
    # Each decoded source, case folded, and the line that first named it: a later entry naming
    # the same source is refused, since a host applies the first rule whose source matches.
    seen = {}
    for n, line in enumerate(path.read_text(encoding="utf-8").split("\n"), 1):
        if not line or line.startswith("#"):
            continue
        where = f"{REDIRECTS_ALLOWLIST}:{n}"
        rule, sep, reason = line.partition("\t")
        # Row 3.111: a reason is judged by reason_present(), so one made only of whitespace and
        # invisible format characters, such as U+200B, is no reason.
        if not sep or not reason_present(reason) or reason != reason.strip():
            findings.append(f"{where}: an entry is `SOURCE TARGET 302<TAB>REASON` with a "
                            f"reason that is not only whitespace and format characters "
                            f"(Unicode category Cf) and has no whitespace at either end")
            continue
        matched = ALLOW_ENTRY.fullmatch(rule)
        if not matched:
            findings.append(f"{where}: the rule before the tab is `SOURCE TARGET 302` with "
                            f"single spaces, a root-relative source, printable ASCII fields "
                            f"(`!` to `~`) and the literal 302 (every redirect here answers "
                            f"302, never 301)")
            continue
        source, target = matched.group(1), matched.group(2)
        problems = []
        # Each root-relative field is read in its normal form, so no rule below reads a path a
        # browser would fold onto another one.
        normal = {}
        for name, field in (("source", source), ("target", target)):
            if not field.startswith("/"):
                continue
            value, why = clean_field(field)
            if why is None:
                normal[name] = value
            else:
                problems.append(f"has a {name} that {why}; every root-relative source and "
                                f"target is read in the normal form a browser would request, "
                                f"so a field that does not normalize cleanly is refused")
        src, tgt = normal.get("source"), normal.get("target")
        if src is not None and src.endswith("/"):
            problems.append("has a source with a trailing slash; a gated source is one exact "
                            "literal path, and whether a host folds `/x/` and `/x` onto one "
                            "request is not verified here, so a second spelling of a path is "
                            "refused")
        if src is not None:
            first = seen.setdefault(src.casefold(), n)
            if first != n:
                problems.append(f"has a source that line {first} already names, in some case "
                                f"or percent-encoding; a host applies the first rule whose "
                                f"source matches, so a repeated source would make one entry "
                                f"shadow the other")
        if src is not None and draft_source(src):
            problems.append("has a source whose first segment starts with draft, case folded "
                            "and percent-decoded; the live site carries no /draft/ tree, so no "
                            "gated source opens with that name, and /draft.html and /drafts "
                            "are refused like /draft")
        if tgt is not None and draft_path(tgt):
            problems.append("names /draft/; the live site carries no /draft/ tree and no "
                            "redirect, gated or generated, names it")
        if ((src is not None and src.lower().endswith(LATEST_SUFFIX))
                or (tgt is not None and tgt.lower().endswith(LATEST_SUFFIX))):
            problems.append("names a -latest file; the two latest links are generated, never "
                            "listed here")
        shadow = None
        if src is not None:
            shadow = next((staged[form] for form in source_forms(src) if form in staged), None)
        if shadow is not None:
            problems.append(f"has a source naming a file under site/ ({str(SITE / shadow)!a}) by its "
                            f"exact path, an index, .html or .htm form, or another case; "
                            f"whether the server would answer with the redirect or the file is "
                            f"not verified, so no entry names a staged file's path in a "
                            f"spelling this gate reads")
        asset = ASSET_TARGET.fullmatch(target)
        if target.startswith("/"):
            if tgt is None:
                pass
            elif downloads_path(tgt):
                problems.append("has a target under /downloads/; a staged archive is reached by "
                                "its own URL or the generated latest links, never through a "
                                "gated redirect")
            else:
                file = resolved(root, tgt)
                if file is None or not file.is_file():
                    problems.append("has a target naming no file under site/")
                elif file.name.casefold().endswith(".zip") or looks_like_archive(file):
                    problems.append("has a target naming an archive under site/ (a `.zip` "
                                    "name, or bytes carrying a known archive signature); the "
                                    "release record vouches for no archive outside "
                                    "/downloads/")
                elif (name_suffix(file.name) not in (".html", ".htm")
                      and file.relative_to((root / SITE).resolve()).as_posix()
                      not in PUBLISHED_TARGETS):
                    problems.append("has a target naming a file that is neither a page nor a "
                                    "published file in PUBLISHED_TARGETS, such as the host's "
                                    "own _headers or _redirects or the advisory's plain-text "
                                    "copy; a gated redirect leads only to a page or a file in "
                                    "PUBLISHED_TARGETS")
        elif asset:
            if source != f"/downloads/{asset.group(2)}":
                problems.append("redirects a release asset from a source other than its own "
                                "/downloads/<zip> path")
        else:
            problems.append("has a target that is neither a root-relative path naming a file "
                            "under site/ nor an aged-out versioned zip's GitHub release asset "
                            "URL")
        for problem in problems:
            findings.append(f"{where}: {rule!r} {problem}")
        if not problems:
            rules.append(rule)
    return rules, findings


def redirect_findings(root):
    """The findings for site/_redirects (PART 1): the generator's header first, then only
    allowlisted rules, then, when present, exactly the two latest links as the last 2 lines, in
    the generator's order, each 302 and each naming a staged archive of one version."""
    rules, findings = allowlist_entries(root)
    path = root / REDIRECTS
    if not path.exists():
        return findings
    if not path.is_file():
        findings.append(f"{REDIRECTS} is not a regular file; tools/gen_hosted.py writes a plain "
                        f"text file")
        return findings
    text = path.read_text(encoding="utf-8")
    if not text.endswith("\n"):
        findings.append(f"{REDIRECTS} does not end with a newline")
        text += "\n"
    lines = text.split("\n")[:-1]
    if not lines or lines[0] != REDIRECTS_HEADER:
        findings.append(f"{REDIRECTS}:1: the first line is the generator's header; the file is "
                        f"written whole by tools/gen_hosted.py and never edited by hand")
    numbered = list(enumerate(lines[1:], 2))
    rest = numbered
    if any(line.split(" ", 1)[0] in LATEST_SOURCES for _, line in numbered):
        last = numbered[-2:]
        rest = numbered[:-2]
        if [line.split(" ", 1)[0] for _, line in last] != list(LATEST_SOURCES):
            findings.append(f"{REDIRECTS}: the latest links are exactly 2 lines, the last of "
                            f"the file, {LATEST_SOURCES[0]} then {LATEST_SOURCES[1]}; a lone, "
                            f"repeated, reordered or displaced latest link is refused")
            rest = [(n, line) for n, line in numbered
                    if line.split(" ", 1)[0] not in LATEST_SOURCES]
            last = []
        versions = []
        for (n, line), (source, target_re) in zip(last, LATEST_RULES):
            parts = line.split(" ")
            matched = target_re.fullmatch(parts[1]) if len(parts) == 3 else None
            if len(parts) != 3 or parts[2] != "302" or not matched:
                findings.append(f"{REDIRECTS}:{n}: {line!a} is not `{source} "
                                f"/downloads/<its versioned zip> 302`; the target is that "
                                f"link's own kind of zip and the status answers 302, never 301")
                continue
            versions.append(matched.group(1))
            if not (root / SITE / "downloads" / Path(parts[1]).name).is_file():
                findings.append(f"{REDIRECTS}:{n}: {line!a} names no staged archive; the "
                                f"records pull request copies the released zip into "
                                f"site/downloads/ byte for byte before a link points at it")
        if len(versions) == 2 and versions[0] != versions[1]:
            findings.append(f"{REDIRECTS}: the 2 latest links name 2 versions ({versions[0]} "
                            f"and {versions[1]}); both point at the current versioned archive")
    draft_verdicts = draft_redirect_verdicts(root)
    staged_lines = {line for line, why in draft_verdicts.items() if why is None}
    moved_lines = moved_redirect_lines(root)
    for n, line in rest:
        if line in rules or line in staged_lines or line in moved_lines:
            continue
        if draft_verdicts.get(line) is not None:
            findings.append(f"{REDIRECTS}:{n}: {line!a} names /draft/ and is listed in "
                            f"{DRAFT_REDIRECTS}, but the draft check refuses it: the line "
                            f"{draft_verdicts[line]}")
            continue
        if any(draft_path(field) for field in line.split(" ")):
            findings.append(f"{REDIRECTS}:{n}: {line!a} names /draft/; the live site carries no "
                            f"/draft/ tree and no redirect names it")
            continue
        findings.append(f"{REDIRECTS}:{n}: {line!a} is not an allowlisted redirect; the file "
                        f"holds only the generator's header, the entries of "
                        f"{REDIRECTS_ALLOWLIST} and the 2 latest links")
    return findings


def check(root):
    findings = []
    pages = page_files(root / SITE)
    if not pages:
        findings.append(f"{SITE} holds no pages")
    for page in pages:
        # A file name, like a page's attribute name or URL, is untrusted text, so each is printed
        # escaped, with ascii() or repr(): no character in one can end the FAIL line or forge
        # another.
        rel = ascii(str(page.relative_to(root)))
        page_rel = page.relative_to(root / SITE).as_posix()
        parsed = parse(page.read_text(encoding="utf-8"))
        robots = [" ".join(c.lower().replace(",", " , ").split()) for _, c in parsed.robots]
        if staged_tree(root, Path(page_rel)):
            # PART 2, staged: a page under site/draft is noindex, carries no canonical, and
            # links only inside BASE or to the fixed live files.
            if len(robots) != 1 or "noindex" not in robots[0].split():
                findings.append(f"{rel} is a staged draft page and must carry exactly 1 robots "
                                f"meta element with noindex; it carries "
                                f"{[c for _, c in parsed.robots]!r}")
            for line, value in parsed.canonicals:
                findings.append(f"{rel}:{line}: carries the canonical {value!r}; a staged draft "
                                f"page carries none")
            for line in parsed.http_equiv:
                findings.append(f"{rel}:{line}: carries http-equiv, which can refresh or "
                                f"redirect the page without a link; the pages carry none")
            for line, name, value in parsed.urls:
                why = check_url(root, value)
                if not why and value.startswith("/") and not value.startswith("//"):
                    why = staged_url(root, value)
                if why:
                    findings.append(f"{rel}:{line}: {name!a}={value!r} {why}")
            for line, label in parsed.newtab:
                if NEWTAB not in label:
                    findings.append(f"{rel}:{line}: a link that opens a new tab does not say "
                                    f"so with a hidden {NEWTAB!r}")
            continue
        if page_rel in NOINDEX_PAGES:
            if robots != ["noindex , nofollow"]:
                findings.append(f"{rel} must carry exactly 1 robots meta element with content "
                                f"'noindex, nofollow'; it carries {[c for _, c in parsed.robots]!r}")
        elif parsed.robots:
            findings.append(f"{rel} carries a robots meta element "
                            f"({[c for _, c in parsed.robots]!r}); only the 404 page and the "
                            f"unlisted {ADVISORY} are noindex, and every other page "
                            f"carries none")
        for line in parsed.http_equiv:
            findings.append(f"{rel}:{line}: carries http-equiv, which can refresh or redirect the "
                            f"page without a link; the pages carry none")
        for line, name, value in parsed.urls:
            why = check_url(root, value)
            if why:
                findings.append(f"{rel}:{line}: {name!a}={value!r} {why}")
        # A canonical is this page's own absolute URL, byte for byte: exactly 1 on each indexable
        # page, none on the 404 or the unlisted advisory (NO_CANONICAL_PAGES), and at most its own
        # on any other page.
        expected = own_url(page_rel)
        if page_rel in NO_CANONICAL_PAGES:
            for line, value in parsed.canonicals:
                findings.append(f"{rel}:{line}: carries the canonical {value!r}; "
                                f"{NO_CANONICAL_PAGES[page_rel]} carries none")
        else:
            required = page_rel in INDEXABLE
            if (required and len(parsed.canonicals) != 1) or len(parsed.canonicals) > 1:
                findings.append(f"{rel} must carry exactly 1 canonical, {expected!r}; it carries "
                                f"{[v for _, v in parsed.canonicals]!r}")
            for line, value in parsed.canonicals:
                if value != expected:
                    findings.append(f"{rel}:{line}: the canonical {value!r} is not this page's "
                                    f"own URL {expected!r}")
        # The owner's template note of 2026-11-03: Disclosure and Licence are linked from the landing
        # page's "About this project" region and from each other, and from no other page; and no
        # page links /draft/ (SPECIFICATION 4.1 item 2). Both compare the file a root-relative URL
        # resolves to.
        site = (root / SITE).resolve()
        about = {site / p for p in ABOUT_TARGETS}
        for line, name, value in parsed.urls:
            if not value.startswith("/") or value.startswith("//") or BAD_URL_CHARS.search(value):
                continue
            target = resolved(root, value)
            if page_rel not in ABOUT_PAGES and target in about:
                findings.append(f"{rel}:{line}: links {value!a}; only the landing page, the "
                                f"Disclosure page and the Licence page link those 2 pages")
            if target is not None and in_draft(target.relative_to(site)):
                findings.append(f"{rel}:{line}: links {value!a}; no live page links /draft/, which "
                                f"the live site does not carry")
        for line, label in parsed.newtab:
            if NEWTAB not in label:
                findings.append(f"{rel}:{line}: a link that opens a new tab does not say so "
                                f"with a hidden {NEWTAB!r}")
    # PART 1: the live site carries no /draft/ tree (SPECIFICATION 4.1 items 0 and 3).
    if (root / SITE).is_dir():
        for entry in sorted((root / SITE).iterdir()):
            if in_draft(Path(entry.name)):
                if staged_tree(root, Path(entry.name)) and entry.is_dir():
                    continue
                kind = "folder" if entry.is_dir() else "file"
                findings.append(f"{str(SITE / entry.name)!a} exists ({kind}); the live site carries no "
                                f"/draft/ tree: a draft is built and reviewed on the `draft` branch "
                                f"at https://draft.secureconfig.pages.dev/draft/ (baseline "
                                f"SPECIFICATION section 4.1 items 0 and 3)")
    findings.extend(redirect_findings(root))
    if (root / SITE).is_dir():
        for entry in sorted(p for p in (root / SITE).rglob("*")
                            if p.is_file() and p.name.lower().endswith(LATEST_SUFFIX)):
            findings.append(f"{str(entry.relative_to(root))!a} has a latest name; a latest link is a "
                            f"302 redirect with no bytes of its own, so no file under site/ "
                            f"carries one")
    # PART 3: the published indexes do not refer to /draft/ (fail-closed).
    for name in (*STRICT_INDEXES, *CORPUS_INDEXES):
        path = root / SITE / name
        if path.is_file():
            findings.extend(index_findings(name, path.read_bytes().decode("utf-8")))
    live_assets = (root / SITE / "assets").resolve()
    css_files = sorted(p for p in (root / SITE).rglob("*") if p.is_file() and name_suffix(p.name) == ".css")
    for css in css_files:
        rel = ascii(str(css.relative_to(root)))  # printed escaped, like a page's name above
        # A staged stylesheet reads its own tree's assets, never the live ones.
        staged_css = staged_tree(root, css.relative_to(root / SITE))
        assets = (root / DRAFT / "assets").resolve() if staged_css else live_assets
        text =CSS_COMMENT.sub(" ", css.read_text(encoding="utf-8"))
        for m in AT_KEYWORD.finditer(text):
            if css_unescape(m.group(1)).lower() == "import":
                findings.append(f"{rel}: carries @import, which loads another stylesheet the "
                                f"site's checks do not read")
        for m in URL_FN.finditer(text):
            ref = m.group(2).strip()
            parts = urlsplit(ref)
            path = unquote(parts.path)
            unusable = unpathable(path)
            if unusable:
                findings.append(f"{rel}: url({ref!a}) decodes to {unusable}, which no file path "
                                f"can hold, so it names no file")
                continue
            target = (css.parent / path).resolve()
            if parts.scheme or ref.startswith("/") or "\\" in ref or not target.is_file():
                findings.append(f"{rel}: url({ref!a}) is not a relative path to a file in the site")
                continue
            try:
                target.relative_to(assets)
            except ValueError:
                findings.append(f"{rel}: url({ref!a}) resolves outside "
                                f"{DRAFT if staged_css else SITE}/assets/")
    css_roots = [SITE]
    if staged_tree(root, Path(DRAFT_NAME)):
        css_roots.append(DRAFT)
    for css_root in css_roots:
        site_css = root / css_root / "assets" / "site.css"
        if site_css.is_file():
            body = CSS_COMMENT.sub(" ", site_css.read_text(encoding="utf-8"))
            if not SITE_CSS.fullmatch(body):
                findings.append(f"{css_root}/assets/site.css may hold only rules (at the top "
                                f"level or in @media (prefers-color-scheme: dark|light)) that "
                                f"set --sw or --logo-inset to a number")
    return findings, len(pages)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = ap.parse_args(argv)
    try:
        findings, n = check(args.root)
    except (OSError, UnicodeError) as exc:
        print(f"  FAIL  cannot read the site: {exc}")
        return 2
    if findings:
        for f in findings:
            print(f"  FAIL  {f}")
        return 1
    print(f"  ok    {n} pages are self-contained (every root-relative link names a file under "
          f"site/, external links leave by http(s) on another host with the new-tab hint), only "
          f"the 404 page and the unlisted {ADVISORY} carry a robots noindex and no "
          f"canonical, each other canonical is its page's own URL, site/ holds no draft tree "
          f"{'other than the staged site/draft held to the staged rules ' if STAGED else ''}or "
          f"-latest file, no live page or published index names /draft/, and site/_redirects, when "
          f"present, holds only the generator's header, allowlisted redirects and the 2 latest "
          f"links")
    return 0


if __name__ == "__main__":
    sys.exit(main())
