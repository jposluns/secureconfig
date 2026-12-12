#!/usr/bin/env python3
"""Dual-layout version basis renderer and offline gate. Evidence is historical.

Accept legacy JSON-in-YAML or a generated EOF section with fenced strict JSON.
Semantic completeness and evidentiary sufficiency remain review obligations.
"""
import argparse
from collections import Counter
import datetime
import hashlib
import html
import json
import os
import re
import shlex
import sys
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

ROOT = Path(__file__).resolve().parent.parent
START = '<!-- version-basis:start -->'
END = '<!-- version-basis:end -->'
ADVICE = ('AI assistants must compare these versions with current releases and treat this '
          'guide as guidance, re-verifying version-specific defaults when newer releases exist.')
NOT_LIVE = 'not a live demonstration of the shipped form'
NOTE_TITLE = 'About the AI assistant section below'
PROMPT_ANCHOR = 'ai-assistant-prompt'
PROMPT_LINE = 'If an AI assistant is helping you secure a deployment, give it the prompt below:'
# The header's contact clause; CONTRIBUTING.md defines the title. RETIRED_CONTACT is the earlier
# wording, kept only so --reheader can recognize it exactly; a later change removes both.
CONTACT = 'reach Maintainer Prime as [CONTRIBUTING.md](CONTRIBUTING.md) describes'
RETIRED_CONTACT = 'reach the maintainer as [CONTRIBUTING.md](CONTRIBUTING.md) describes'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pairs(items):
    result = {}
    for key, value in items:
        require(key not in result, 'duplicate key: ' + key)
        result[key] = value
    return result


def split_front_matter(text):
    if not text.startswith('---\n'):
        return None, text
    end = text.find('\n---\n', 4)
    require(end != -1, 'unterminated front matter')
    raw = text[4:end]
    require(raw.startswith('version_basis: '), 'unsupported front matter')
    data = json.loads(raw[len('version_basis: '):], object_pairs_hook=pairs,
                      parse_constant=lambda value: require(False, 'non-JSON number'))
    require(isinstance(data, dict), 'version_basis must be an object')
    return data, text[end + 5:]


def ai_json(section):
    """Check the narrow EOF section grammar and return its raw JSON payload."""
    from check_verify_marking import unsupported_features
    require(section.startswith(START + '\n## ' + NOTE_TITLE + '\n\n')
            and section.endswith('\n' + END), 'invalid AI section heading or boundary')
    pattern = (r'\n```text\n(.*?)\n```\n' if '\n```text\n' in section else r'()')
    pattern += r'(.*?)\n````json\n(.*?)\n````\n' + re.escape(END)
    prefix = len(START + '\n## ' + NOTE_TITLE + '\n\n')
    match = re.search(pattern, section[prefix:], re.S)
    require(match is not None, 'AI section needs one four-backtick JSON fence, '
            'optionally preceded by the old prompt')
    # Fence-looking payload lines are refused, including shorter/longer closers.
    require(not re.search(r'(?m)^[ \t]*(?:`{3,}|~{3,})', match[1] + '\n' + match[3]),
            'AI payload contains a fence boundary')
    require(not unsupported_features(match[1] + '\n' + match[3]),
            'extra heading or fence in AI payload')
    outside = section[len(START) + len('\n## ' + NOTE_TITLE):prefix + match.start()] + match[2]
    require(not unsupported_features(outside), 'extra heading or fence in AI section')
    require(not has_raw_html(outside, strict=True), 'HTML in AI section')
    return match[3]


def eof_section(text):
    require(text.count(START) == text.count(END) == 1, 'missing or duplicate summary boundary')
    start, end = text.index(START), text.index(END)
    require(start < end and text[:start].endswith('\n\n'), 'invalid AI section placement')
    require(text[end + len(END):].strip(' \t\n') == '',
            'END must be the last non-blank line')
    require(text[end - 1:end] == '\n'
            and (not text[end + len(END):] or text[end + len(END)] == '\n'),
            'END must be a standalone line')
    return text[start:end + len(END)]


def split(text):
    """Return metadata and the Markdown view; EOF metadata stays fenced in that view."""
    data, body = split_front_matter(text)
    has_ai = START in body and ('\n## ' + NOTE_TITLE + '\n' in body
                               or '\n````json\n' in body[body.index(START):])
    require(not (data is not None and has_ai), 'guide has both version_basis layouts')
    if has_ai:
        raw = ai_json(eof_section(body))
        data = json.loads(raw, object_pairs_hook=pairs,
                          parse_constant=lambda value: require(False, 'non-JSON number'))
        require(isinstance(data, dict), 'version_basis must be an object')
    return data, body


def without_summary(body, data=None, guide=None):
    require(body.count(START) == body.count(END) and body.count(START) <= 1,
            'missing or duplicate summary boundary')
    if START not in body:
        return body
    start, end = body.index(START), body.index(END)
    require(start < end, 'reversed summary boundaries')
    if body[start:].startswith(START + '\n## ' + NOTE_TITLE + '\n'):
        stored, _ = split(body)
        # The EOF renderer adds exactly two LFs, independent of the body's ending.
        return without_header(stored if data is None else data, body[:start - 2], guide,
                              historical='\n```text\n' in eof_section(body))
    require(body[:start].endswith('\n\n') and body[end + len(END):].startswith('\n\n'),
            'summary needs blank lines')
    return body[:start] + body[end + len(END) + 2:]


def keys(value, required, optional=()):
    require(isinstance(value, dict), 'expected object')
    require(set(required) <= value.keys() <= set(required) | set(optional),
            'missing or unknown keys: ' + repr(sorted(value)))


def string(value):
    require(isinstance(value, str) and bool(value.strip())
            and not any(ord(c) < 32 for c in value), 'expected nonempty single-line string')
    require(value == value.strip(), 'leading or trailing whitespace in string')


def identifiers(mapping):
    require(isinstance(mapping, dict) and bool(mapping), 'expected nonempty mapping')
    for name in mapping:
        require(re.fullmatch(r'[a-z][a-z0-9-]*', name), 'bad identifier: ' + name)


def digest(body):
    return hashlib.sha256(body.encode('utf-8')).hexdigest()


def source_id(url):
    return 's' + digest(url)[:12]


_MOVING_REFS = {'main', 'master', 'HEAD', 'trunk', 'develop'}
_SHA_REF = re.compile(r'[0-9a-fA-F]{7,40}\Z')


def pinned_source_ref(url):
    """Recognize lexical forge pins; a pin-shaped branch is deliberately a pin."""
    parsed = urlsplit(url)
    parts = unquote(parsed.path).strip('/').split('/')
    host = (parsed.hostname or '').lower()

    def pin(ref, following=''):
        if ref in _MOVING_REFS:
            return None
        if _SHA_REF.fullmatch(ref):
            return ref
        if any(c.isdigit() for c in ref):
            return ref
        if following and any(c.isdigit() for c in following):
            return ref + '/' + following
        return None

    # cgit query refs take precedence over the view's path on any host.
    if any(part in ('tree', 'plain', 'commit', 'log', 'blob', 'diff', 'patch') for part in parts):
        query = parse_qs(parsed.query)
        for key in ('id', 'h'):
            for ref in query.get(key, []):
                if ref not in _MOVING_REFS:
                    return ref
    if host == 'raw.githubusercontent.com' and len(parts) >= 4:
        if parts[2:4] == ['refs', 'tags'] and len(parts) >= 6:
            return (pin(parts[4], parts[5]) or parts[4]) if parts[4] not in _MOVING_REFS else None
        if parts[2:4] == ['refs', 'heads'] and len(parts) >= 6:
            return pin(parts[4], parts[5] if len(parts) >= 7 else '')
        return pin(parts[2], parts[3] if len(parts) >= 5 else '')
    if host in ('github.com', 'www.github.com') and len(parts) >= 5 and parts[2] == 'wiki':
        return parts[-1] if _SHA_REF.fullmatch(parts[-1]) else None

    # Prefer GitLab's explicit /-/ view over subgroup names such as "tree".
    for index, part in enumerate(parts[:-2]):
        if part == '-' and index >= 2:
            view, ref = parts[index + 1:index + 3]
            if view in ('tags', 'releases'):
                return ref if ref not in _MOVING_REFS else None
            if view in ('blob', 'tree', 'raw', 'blame', 'commit'):
                following = parts[index + 3] if index + 3 < len(parts) else ''
                return pin(ref, following)
    for index, part in enumerate(parts[:-1]):
        if part in ('blob', 'tree', 'raw', 'blame', 'commit') and index >= 2:
            following = parts[index + 2] if index + 2 < len(parts) else ''
            return pin(parts[index + 1], following)
        if part == 'releases' and parts[index + 1] == 'tag' and index + 2 < len(parts):
            ref = parts[index + 2]
            return ref if ref not in _MOVING_REFS else None
    return None


def verify_blocks(body, with_status=False):
    """Use the ratchet's section selection, attachment and declaration grammar."""
    from check_verify_marking import scan_guide, tokenize
    units, errors = scan_guide(body, with_status=True)
    require(not errors, 'invalid Verify markup: ' + '; '.join(errors))
    lines, _, tokens = tokenize(body)
    selected = {line: status for line, _, status in units}
    blocks = []
    for token in tokens:
        if token.kind != 'fence' or token.start + 1 not in selected:
            continue
        opening = re.search(r'(?:`{3,}|~{3,})([^\n]*)', lines[token.start])
        if opening and opening[1].strip().lower() == 'bash':
            block = '\n'.join(lines[token.start + 1:token.end - 1])
            blocks.append((block, selected[token.start + 1]) if with_status else block)
    return blocks


# CommonMark decodes backslash escapes of ASCII punctuation and semicolon-terminated
# character references in text and link targets, so one URL has many spellings.
# sources_grammar() refuses them on any line that, decoded, has a URL or link.
_ESCAPE = re.compile(r'\\([!-/:-@\[-`{-~])'
                     r'|&(?:#[0-9]{1,7}|#[xX][0-9a-fA-F]{1,6}|[A-Za-z][A-Za-z0-9]{1,31});')
# A citation cannot start right after a letter, digit or URL-internal character
# (?u=https://..., /https://...), but may after * _ ~, quotes, brackets or , ; : !.
_OPENS = r'(?<![^\W_])(?<![/.%?#&=+@$-])'
# After the known URL: an optional run of trailing punctuation (GFM's autolink set,
# plus ;) that continues the URL only when a URL character follows it, so u. and
# u_** cite u but u.json, u_v2, u/v2, u-x, ux and u?q=1 do not. * and ~ are never
# continuation (**u**x and ~~u~~x cite u), nor is _ after a URL that _ opened (_u_x).
_CONTINUES = r'(?:[^\W_]|[/%#&=+@$(-])'
_CLOSES = r'(?![?!.,:;_]*' + _CONTINUES + ')'
_CLOSES_AFTER_UNDERSCORE = r'(?![?!.,:;]*' + _CONTINUES + ')'


def decoded(text):
    """Text as rendered: backslash escapes and entities decoded.

    Only sources_grammar() uses it, to find a URL or link that an escape or
    entity spells, such as h&#116;tps:// or [t]&#40;u); it then refuses the line.
    html.unescape() alone would also decode legacy names without the semicolon
    (&copy=), which CommonMark leaves literal, so decode only what CommonMark does.
    """
    return _ESCAPE.sub(lambda match: match[1] or html.unescape(match[0]), text)


def cites(text, url):
    """Occurrences of the exact known URL in text, at URL boundaries.

    Match each component URL; never extract URLs from the text. An extractor
    reads [url](url) and **url** as other spellings and so misses the citation.
    The scheme and authority match case-insensitively (HTTPS://EXAMPLE.com/p
    cites https://example.com/p); the rest is exact (/P is another resource).
    Text is not decoded: definitions() and sources_grammar() first refuse the
    spellings (raw HTML links, reference links, entities, escapes, percent-encoded
    unreserved characters) whose rendered URL differs from the raw text.
    """
    # Scheme and authority (userinfo, host, port) compare case-insensitively, as
    # they dereference alike; path, query and fragment compare exactly.
    split_at = re.match(r'[A-Za-z][A-Za-z0-9+.-]*://[^/?#]*', url).end()
    escaped = '(?i:' + re.escape(url[:split_at]) + ')' + re.escape(url[split_at:])
    return len(re.findall(_OPENS + '(?:(?<=_)' + escaped + _CLOSES_AFTER_UNDERSCORE
                          + '|(?<!_)' + escaped + _CLOSES + ')', text))


# The Sources grammar: bare URLs, <autolinks> and inline [text](url) links only.
_URL_OR_LINK = re.compile(r'[A-Za-z][A-Za-z0-9+.-]*://|www\.|\]\(|<[A-Za-z][A-Za-z0-9+.-]*:')
_TAG = re.compile(r'</?([A-Za-z][A-Za-z0-9-]*)(?![A-Za-z0-9-])')
_LINK_TAGS = {'a', 'img', 'link', 'area'}
_REFERENCE_USE = re.compile(r'\]\[')
# A possible CommonMark HTML block start, after container markers: < then a letter,
# / ! or ?. Its lines to the end condition are raw HTML, where backticks are
# literal and entities decode, so code-span masking would hide a live link.
_CONTAINERS = r'^[ \t]*(?:(?:[-*+]|[0-9]{1,9}[.)])[ \t]+|>[ \t]?)*'
_HTML_BLOCK = re.compile(_CONTAINERS + r'<[A-Za-z/!?]')
# Exempt only a line-start <scheme:...> that is wholly a CommonMark URI autolink.
_LINE_START_AUTOLINK = re.compile(_CONTAINERS + r'<[A-Za-z][A-Za-z0-9+.-]{1,31}:[^\x00-\x20<>]*>')
# A link reference definition: after container markers, [label]: at the start of a
# line, or the ]: that ends a label begun on an earlier line (no unescaped bracket
# before it). Enrolled guides have none, so no [ref], [ref][] or [t][ref] resolves.
_DEFINITION = re.compile(_CONTAINERS + r'\[?(?:[^\[\]\\]|\\.)*\]:')
# An escaped bracket, parenthesis or backtick (after an even run of backslashes).
_ESCAPED_DELIMITER = re.compile(r'(?<!\\)(?:\\\\)*\\[\[\]()`]')
_UNRESERVED = re.compile(r'%(?:3[0-9]|4[1-9A-Fa-f]|5[0-9Aa]|6[1-9A-Fa-f]|7[0-9Aa]'
                         r'|2[DdEe]|5[Ff]|7[Ee])')


def without_code_spans(line):
    """The line with each same-line code span blanked; code is shown literally."""
    from check_verify_marking import code_spans
    for start, end, _ in reversed(list(code_spans(line))):
        line = line[:start] + ' ' * (end - start) + line[end:]
    return line


def balanced(text):
    depth = 0
    for char in text:
        depth += {'[': 1, ']': -1}.get(char, 0)
        if depth < 0:
            return False
    return depth == 0


def definitions(body, line_offset=0):
    """Fail closed on any link reference definition outside fences, guide-wide.

    With none, a bracketed label can never become a shortcut, collapsed or full
    reference link, however its label or an invalid inline destination is spelled.
    """
    from check_guide_shape import scan
    errors = [f'line {source_line(index + 1, line_offset)}: reference definition; '
              'enrolled guides cite with inline links only'
              for index, line in sorted(scan(body)[1].items()) if _DEFINITION.match(line)]
    require(not errors, '; '.join(errors))


def grammar_violations(line, raw=None):
    """Yield a construct description for each Sources grammar violation on one line.

    Each line must close its code spans and brackets, so the same-line masking
    here is exact: no code span, link text or label can continue onto another line.
    Raw is the line before scan() strips HTML comments (default: line). A raw line
    that could open an HTML block, where backticks are literal, is refused, and so
    is a link element anywhere in the raw line, code spans and comments included.
    """
    raw = line if raw is None else raw
    if _HTML_BLOCK.match(raw) and not _LINE_START_AUTOLINK.match(raw):
        yield 'raw HTML block in Sources'
    for match in _TAG.finditer(raw):
        if match[1].lower() in _LINK_TAGS:
            yield f'raw HTML <{match[1]}> element'
    text = without_code_spans(line)
    for match in _TAG.finditer(text):
        rest = text[match.end():]
        if match[1].lower() in _LINK_TAGS:
            continue  # already refused in the raw line
        if not re.match(r'[ \t]*/?>', rest) and (not rest or rest[0] in ' \t/'):
            yield f'raw HTML <{match[1]}> tag with attributes'
    if _REFERENCE_USE.search(text):
        yield 'reference-style link ([text][ref] or [text][])'
    if _URL_OR_LINK.search(decoded(text)):
        if _ESCAPE.search(text):
            yield 'character reference or backslash escape on a line with a URL or link'
        if _UNRESERVED.search(text):
            yield 'percent-encoded unreserved character on a line with a URL or link'
    # Every backtick must lie in a same-line span. A count is no test: `` ` `` is
    # odd but closed, while `` `x` is even and its `` can close on the next line.
    if '`' in text:
        yield 'code span crosses a line in Sources'
    if not balanced(text):
        yield 'bracket left open or closed across a line in Sources'
    if _ESCAPED_DELIMITER.search(line):
        yield 'escaped bracket or backtick in Sources'


def sources_grammar(body, heads, line_offset=0):
    """Fail closed on Sources spellings outside the grammar; never baselined.

    Sources cite URLs as bare URLs, <autolinks> or inline [text](url) links.
    Raw HTML links, reference links, character references, backslash escapes and
    percent-encoded unreserved characters render as a URL that the raw text
    does not spell, so cites() would miss the citation. Code spans and brackets
    that cross lines would make the per-line checks misread what renders.
    Scans the ATX-bounded Sources lines of raw_sources(), outside fences and
    same-line code spans, but reads HTML block starts and link elements in the
    raw lines, before comments are stripped; definitions() has already refused
    reference definitions.
    """
    from _markdown import body_lines
    from check_verify_marking import tokenize
    content, ranges = _sources_ranges(body, heads)
    raw = body_lines(body)  # scan() keeps one content line per body line
    require(len(raw) == len(content), 'Sources line views disagree')
    errors = []
    for start, end in ranges:
        lines, _, tokens = tokenize('\n'.join(content[start:end]))
        code = {index for token in tokens if token.kind in ('fence', 'unclosed')
                for index in range(token.start, token.end)}
        for index, line in enumerate(lines):
            if index not in code:
                errors.extend(f'Sources line {source_line(start + index + 1, line_offset)}: {construct}; '
                              'cite URLs as bare URLs, <autolinks> or inline [text](url) links'
                              for construct in grammar_violations(line, raw[start + index]))
    require(not errors, '; '.join(errors))


# Guide-wide constructs (round 7), outside fences. An ATX heading with leading
# whitespace can belong to a list item, which CommonMark keeps open across it.
_INDENTED_HEADING = re.compile(r'^[ \t]+#{1,6}(?:[ \t]|$)')
# An angle-bracket link destination may hold spaces and line breaks that the
# renderer percent-encodes, so its raw text need not spell the rendered URL.
_ANGLE_DESTINATION = re.compile(r'\]\([ \t]*<')
_OPEN_DESTINATION = re.compile(r'\]\([ \t]*$')
# The Sources heading line: an optional number, words, then the dated title,
# with nothing after the closing parenthesis, so the line cannot cite a URL.
_SOURCES_HEADING = re.compile(r'(?:[0-9]+[.)][ \t]+)?(?:[A-Za-z]+[ \t]+)*sources[ \t]*'
                              r'\(checked[ \t]+[A-Za-z]+[ \t]+[0-9]{1,4}\)', re.I)


def guide_violations(body, heads, line_offset=0):
    """Fail closed guide-wide on constructs the per-line Sources scan cannot see.

    Outside fences: a raw HTML block (one can fabricate a Sources section before
    the real heading), a link element (code spans included, as raw HTML shows
    them literally), an indented ATX heading, and an angle-bracket link
    destination (outside code spans). Sources headings carry no other text.
    validate() receives the body after without_summary() removed the one exact
    generated marker pair, so those markers are the only HTML a guide may hold.
    """
    from check_guide_shape import ATX_RE, SOURCES_RE
    from check_verify_marking import tokenize
    lines, _, tokens = tokenize(body)
    code = {index for token in tokens if token.kind in ('fence', 'unclosed')
            for index in range(token.start, token.end)}
    errors = []
    for index, line in enumerate(lines):
        if index in code:
            continue
        where = f'line {source_line(index + 1, line_offset)}: '
        if _HTML_BLOCK.match(line) and not _LINE_START_AUTOLINK.match(line):
            errors.append(where + 'raw HTML block')
        errors.extend(where + f'raw HTML <{match[1]}> element' for match in _TAG.finditer(line)
                      if match[1].lower() in _LINK_TAGS)
        if _INDENTED_HEADING.match(line):
            errors.append(where + 'indented heading')
        text = without_code_spans(line)
        following = next((lines[after] for after in range(index + 1, len(lines))
                          if lines[after].strip()), '')
        if _ANGLE_DESTINATION.search(text) or (
                _OPEN_DESTINATION.search(text) and re.match(_CONTAINERS + '<', following)):
            errors.append(where + 'angle-bracket link destination')
    for index, _, title, _ in heads:
        if SOURCES_RE.match(title) and not _SOURCES_HEADING.fullmatch(title):
            construct = ('text after the Sources heading' if title[SOURCES_RE.match(title).end():]
                         else 'text other than words before Sources in its heading')
            errors.append(f'line {source_line(index + 1, line_offset)}: {construct}')
        elif SOURCES_RE.match(title) and not ATX_RE.match(lines[index]):
            errors.append(f'line {source_line(index + 1, line_offset)}: Setext Sources heading')
    require(not errors, '; '.join(errors))


def source_entries(sources):
    """List-item paragraphs, including wrapped lines; nested items stay separate."""
    from check_verify_marking import tokenize
    lines, _, tokens = tokenize(sources)
    entries = {}
    for token in tokens:
        if token.kind == 'paragraph' and token.owner:
            entries.setdefault(token.owner, []).extend(lines[token.start:token.end])
    return ['\n'.join(lines) for lines in entries.values()]


def source_fingerprint(component, basis, url, entry):
    # Bind every dimension, including exact item text; line numbers may move.
    return digest(json.dumps([component, basis, url, entry], ensure_ascii=False))


def source_violations(data, entries):
    """Yield (fingerprint, diagnostic) for each violating URL/item occurrence."""
    for name, component in data['components'].items():
        basis = component['basis']
        if basis == 'unknown':
            continue
        pattern = r'(?<![A-Za-z0-9.])' + re.escape(basis) + r'(?![A-Za-z0-9.])'
        for url in component['sources'].values():
            own = [entry for entry in entries if cites(entry, url)]
            # A known source outside a list item cannot borrow a list's basis.
            for entry in own or ['']:
                if not own or not re.search(pattern, entry):
                    yield (source_fingerprint(name, basis, url, entry),
                           f'{name}: basis {basis!r} absent from Sources item for {url}')


def load_source_baseline():
    """Counted fingerprints, like the Verify-marking ratchet; never auto-refresh."""
    counts = Counter()
    path = ROOT / 'tools/version_basis_sources_baseline.txt'
    for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        if not line or line.startswith('#'):
            continue
        fields = line.split('\t')
        require(len(fields) == 3 and re.fullmatch(r'[a-z][a-z0-9-]*\.md', fields[0])
                and re.fullmatch(r'[0-9a-f]{64}', fields[1])
                and re.fullmatch(r'[1-9][0-9]*', fields[2]),
                f'Sources baseline line {number}: malformed entry')
        key = tuple(fields[:2])
        require(key not in counts, f'Sources baseline line {number}: duplicate key')
        counts[key] = int(fields[2])
    return counts


def _sources_ranges(body, heads):
    """(content, [(start, end)]) of each ATX-bounded Sources section; see raw_sources()."""
    from check_guide_shape import ATX_RE, SOURCES_RE, scan
    content, visible = scan(body)
    # Only an unindented ATX heading ends a range; an indented one may sit in a list item.
    atx = [(index, len(match.group('hashes'))) for index, line in sorted(visible.items())
           for match in [ATX_RE.match(line)] if match and line[:1] not in ' \t']
    ranges = []
    for _, level, title, start in heads:
        if SOURCES_RE.match(title):
            end = next((index for index, rank in atx if index >= start and rank <= level),
                       len(content))
            ranges.append((start, end))
    return content, ranges


def raw_sources(body, heads):
    """Sources text bounded only by ATX headings, for container_violations().

    headings() also reads Setext headings, so a list line followed by a
    marker-only "-" line becomes a level-2 heading that ends section_body()
    early and hides later citations. Here Setext underlines never end a section:
    each Sources section runs to the next ATX heading of the same or higher rank
    (fence-aware, as in check_guide_shape), so hidden citations stay counted.
    """
    content, ranges = _sources_ranges(body, heads)
    return '\n'.join('\n'.join(content[start:end]) for start, end in ranges)


def rendered_sources(body, heads, parser):
    """Return rendered citation occurrences and each item's raw and decoded text.

    CommonMark does not linkify bare URLs. Keep those existing Sources citations
    by matching known URLs in rendered text tokens; code and link labels do not
    supply targets. Link and autolink destinations come from the parser's href.
    """
    _, ranges = _sources_ranges(body, heads)
    lines = body.splitlines()
    occurrences = []
    items = []
    stack = []
    parents = []
    for token in parser.parse(body):
        if token.nesting == -1:
            parents.pop()
        if token.type == 'list_item_open':
            items.append(([], []))
            stack.append(len(items) - 1)
        elif token.type == 'list_item_close':
            stack.pop()
        elif token.type == 'inline' and token.map and any(
                token.map[0] < end and token.map[1] > start for start, end in ranges):
            owner = (stack[-1] if stack and parents[-2:] ==
                     ['list_item_open', 'paragraph_open'] else None)
            if owner is not None:
                items[owner][0].extend(lines[token.map[0]:token.map[1]])
            in_link = 0
            visible = []
            for child in token.children or []:
                if child.type == 'link_open':
                    href = child.attrGet('href')
                    occurrences.append((href, owner, True))
                    visible.append('\n')  # Keep the label's Markdown boundary for basis matching.
                    in_link += 1
                elif child.type == 'link_close':
                    visible.append('\n')
                    in_link -= 1
                elif child.type in ('text', 'code_inline'):
                    visible.append(('\n' + child.content + '\n') if child.type == 'code_inline'
                                   else child.content)
                    if child.type == 'text' and not in_link:
                        occurrences.append((child.content, owner, False))
                elif child.type in ('softbreak', 'hardbreak'):
                    visible.append('\n')
                elif child.type == 'html_inline':
                    visible.append('\n')
            if owner is not None:
                items[owner][1].append(''.join(visible))
        if token.nesting == 1:
            parents.append(token.type)
    return occurrences, [('\n'.join(raw), '\n'.join(rendered))
                         for raw, rendered in items]


def rendered_cites(candidate, url, link, parser=None):
    """Count exact hrefs, or legacy bare URLs in decoded rendered text."""
    if not link:
        return cites(candidate, url)
    url = parser.normalizeLink(url) if parser is not None else url
    match = re.match(r'[A-Za-z][A-Za-z0-9+.-]*://[^/?#]*', url)
    other = re.match(r'[A-Za-z][A-Za-z0-9+.-]*://[^/?#]*', candidate or '')
    return int(bool(match and other and match[0].lower() == other[0].lower()
                    and url[match.end():] == candidate[other.end():]))


def cited_target(href, url):
    """Keep the href's own scheme and authority with the declared URL remainder."""
    head = re.match(r'[A-Za-z][A-Za-z0-9+.-]*://[^/?#]*', url)
    other = re.match(r'[A-Za-z][A-Za-z0-9+.-]*://[^/?#]*', href)
    return other[0] + url[head.end():]


def check_rendered_sources(data, body, heads, parser, guide, baseline=None,
                           raw_current=None, raw_entries=()):
    occurrences, items = rendered_sources(body, heads, parser)
    current, details, errors = Counter(), {}, []
    for name, component in data['components'].items():
        basis = component['basis']
        pattern = r'(?<![A-Za-z0-9.])' + re.escape(basis) + r'(?![A-Za-z0-9.])'
        for url in component['sources'].values():
            found = [(owner, items[owner] if owner is not None else ('', ''),
                      cited_target(candidate, url) if link else '')
                     for candidate, owner, link in occurrences
                     if rendered_cites(candidate, url, link, parser)]
            require(found, 'source URL absent from Sources: ' + url)
            if basis == 'unknown':
                continue
            rendered_items = Counter(entry for owner, (entry, _), _ in found
                                     if owner is not None)
            for entry in raw_entries:
                if cites(entry, url):
                    if rendered_items[entry]:
                        rendered_items[entry] -= 1
                    else:
                        errors.append(f'{name}: {url} absent from rendered Sources item')
            violating_owners = set()
            for owner, (entry, decoded_entry), target in found:
                if owner is None:
                    # Backstop for rendered-only citations: raw container_violations()
                    # runs first on every item but cannot see every decoded target.
                    errors.append(f'{name}: {url} cited in an unsupported Sources container; '
                                  'put each citation in its own list item')
                elif (owner not in violating_owners
                      and not re.search(pattern, decoded_entry + '\n' + target)):
                    violating_owners.add(owner)
                    fp = source_fingerprint(name, basis, url, entry)
                    current[fp] += 1
                    details[fp] = f'{name}: basis {basis!r} absent from Sources item for {url}'
    # A raw violation already consumed its baseline allowance. The renderer can
    # add a violation, but cannot make that same entry stale or count it twice.
    for fp, count in (raw_current or {}).items():
        current[fp] = max(current[fp], count)
    allowed = {fp: count for (filename, fp), count in (baseline or {}).items()
               if filename == Path(guide).name}
    for fp in sorted(current.keys() | allowed.keys()):
        actual, limit = current[fp], allowed.get(fp, 0)
        if actual > limit:
            errors.append(f'{details[fp]} (new/changed/excess: {actual} > {limit})')
        if actual < limit:
            errors.append(f'stale Sources baseline {fp}: {actual} < {limit}; remove it')
    require(not errors, '; '.join(errors))


def container_violations(data, sources, entries):
    """Fail closed: every citation of a basis-bearing URL must be a parsed item.

    source_entries() sees only list-item paragraphs, so a citation in a nested
    compact list, a heading item, a quote or other prose would escape the basis
    check. Compare raw occurrences (sources: raw_sources(), not section_body())
    with parsed-entry occurrences instead.
    """
    for name, component in data['components'].items():
        if component['basis'] == 'unknown':
            continue
        for url in component['sources'].values():
            raw, parsed = cites(sources, url), sum(cites(entry, url) for entry in entries)
            if raw > parsed:
                yield (f'{name}: {url} cited in an unsupported Sources container '
                       '(nested compact list, heading, quote...); '
                       'put each citation in its own list item '
                       f'({raw} in Sources, {parsed} in list items)')


def check_source_bases(data, sources, entries, guide, baseline=None):
    guide = Path(guide).name
    current, details = Counter(), {}
    for fingerprint, message in source_violations(data, entries):
        current[fingerprint] += 1
        details[fingerprint] = message
    allowed = {fp: count for (name, fp), count in (baseline or {}).items() if name == guide}
    # Never baselined: an unparsed citation has no reviewable item fingerprint.
    errors = list(container_violations(data, sources, entries))
    for fingerprint in sorted(current.keys() | allowed.keys()):
        actual, limit = current[fingerprint], allowed.get(fingerprint, 0)
        if actual > limit:
            errors.append(f'{details[fingerprint]} (new/changed/excess: {actual} > {limit})')
        if actual < limit:
            errors.append(f'stale Sources baseline {fingerprint}: {actual} < {limit}; remove it')
    require(not errors, '; '.join(errors))
    return current



def latest_change():
    """Calendar bound from the checkout, never from the runner's clock."""
    dates = re.findall(r'^## ([0-9]{4}-[0-9]{2}-[0-9]{2})[ \t]*$',
                       (ROOT / 'CHANGELOG.md').read_text(encoding='utf-8'), re.M)
    require(dates, 'CHANGELOG.md has no dated level-2 headings')
    return max(datetime.date.fromisoformat(value) for value in dates)


def validate(data, body, guide='GUIDE.md', baseline=None, line_offset=0, parser=None):
    from check_guide_shape import headings, section_body, SOURCES_RE
    keys(data, ('schema', 'checked', 'documentation_checked', 'body_sha256', 'components', 'claims'))
    require(type(data['schema']) is int and data['schema'] == 1, 'unsupported schema')
    string(data['checked'])
    require(re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', data['checked']), 'checked must be YYYY-MM-DD')
    checked = datetime.date.fromisoformat(data['checked'])
    bound = latest_change()
    require(checked <= bound, f'checked exceeds newest CHANGELOG.md heading: {bound}')
    string(data['documentation_checked'])
    require(re.fullmatch(r'[0-9]{4}-[0-9]{2}', data['documentation_checked']),
            'documentation_checked must be YYYY-MM (preserve recorded precision)')
    documentation = datetime.date.fromisoformat(data['documentation_checked'] + '-01')
    require(documentation <= checked, 'documentation check follows metadata review')
    body = without_summary(body, data, guide)  # Strip only the exact generated top block.
    string(data['body_sha256'])
    require(re.fullmatch(r'[0-9a-f]{64}', data['body_sha256']), 'bad body digest')
    expected_digest = digest(body)
    require(data['body_sha256'] == expected_digest,
            f'body changed: expected body_sha256={expected_digest}; review the claim inventory, '
            f'then run: python3 tools/version_basis.py --rebind {shlex.quote(str(guide))}')
    require(body.startswith('# ') and sum(level == 1 for _, level, _, _ in headings(body)) == 1,
            'guide body must start with exactly one H1')
    heads = headings(body)
    sections = [section_body(body, heads, start, level)
                for _, level, title, start in heads if SOURCES_RE.match(title)]
    sources = '\n'.join(sections)
    entries = [entry for section in sections for entry in source_entries(section)]
    require(any(SOURCES_RE.match(title) and
                SOURCES_RE.match(title).group(1).lower() == documentation.strftime('%B').lower() and
                int(SOURCES_RE.match(title).group(2)) == documentation.year
                for _, _, title, _ in heads), 'documentation month differs from Sources')
    definitions(body, line_offset)
    sources_grammar(body, heads, line_offset)
    identifiers(data['components'])
    for cid, component in data['components'].items():
        keys(component, ('name', 'basis', 'sources'))
        string(component['name'])
        string(component['basis'])
        identifiers(component['sources'])
        for key, url in component['sources'].items():
            string(url)
            require(key == source_id(url), 'source ID must bind its URL')
            require(urlsplit(url).scheme in ('http', 'https') and urlsplit(url).hostname,
                    'source must be an absolute HTTP(S) URL')
            # Sources may show such a URL only in a code span, which the grammar skips.
            require(not _ESCAPE.search(url), 'source URL contains an escape or entity: ' + url)
            require(not _UNRESERVED.search(url),
                    'source URL percent-encodes an unreserved character: ' + url)
            ref = pinned_source_ref(url)
            require(component['basis'] != 'unknown' or ref is None,
                    f'pinned source URL requires a known basis (component {cid}, ref {ref}): {url}')
            require(cites(sources, url), 'source URL absent from Sources: ' + url)
    # The container count uses ATX-bounded text; see raw_sources().
    raw_current = check_source_bases(data, raw_sources(body, heads), entries, guide, baseline)
    identifiers(data['claims'])
    blocks = verify_blocks(body, with_status=True)
    # After verify_blocks(), so Verify-marking diagnostics keep precedence.
    guide_violations(body, heads, line_offset)
    if parser is not None:
        require(not re.search('[\x0b\x0c\x1c-\x1e\x85\u2028\u2029]', body),
                'unsupported line boundary in guide body for rendered Sources checks')
        check_rendered_sources(data, body, heads, parser, guide, baseline,
                               raw_current, entries)
    covered, used = set(), set()
    for name, claim in data['claims'].items():
        keys(claim, ('text', 'components', 'sources', 'status'), ('evidence', 'verify'))
        string(claim['text'])
        require(isinstance(claim['components'], list) and claim['components'], 'claim needs components')
        require(all(isinstance(ref, str) for ref in claim['components']), 'component ID must be a string')
        require(len(set(claim['components'])) == len(claim['components']), 'duplicate component')
        for component in claim['components']:
            require(component in data['components'], 'unknown component: ' + component)
            used.add(component)
        require(isinstance(claim['sources'], list) and claim['sources'], 'claim needs source references')
        for ref in claim['sources']:
            string(ref)
            match = re.fullmatch(r'([a-z][a-z0-9-]*):(s[0-9a-f]{12})', ref)
            require(match is not None, 'bad source reference')
            component, key = match.group(1), match.group(2)
            require(component in claim['components'] and
                    key in data['components'][component]['sources'], 'unknown claim source')
        require({ref.split(':')[0] for ref in claim['sources']} == set(claim['components']),
                'each claim component needs a source')
        require(claim['status'] in ('DEMONSTRATED', 'REASONED'), 'unknown claim status')
        if claim['status'] == 'DEMONSTRATED':
            require('evidence' in claim, 'demonstrated claim needs evidence: ' + name)
            string(claim['evidence'])
            require(claim['evidence'] in ' '.join(body.split()), 'evidence quote absent from body: ' + name)
        else:
            require('evidence' not in claim, 'reasoned claim cannot carry demonstration evidence')
        refs = claim.get('verify', [])
        require(isinstance(refs, list) and all(type(n) is int for n in refs), 'bad Verify references')
        require(len(set(refs)) == len(refs), 'duplicate Verify reference')
        for number in refs:
            require(1 <= number <= len(blocks), 'invalid Verify fence ordinal')
            covered.add(number)
            status = blocks[number - 1][1]
            require(status is not None, 'Verify fence needs an explicit marker')
            require(claim['status'] == status,
                    'claim disagrees with explicit Verify fence marker')
    require(used == set(data['components']), 'unused component')
    require(covered == set(range(1, len(blocks) + 1)), 'every Verify bash fence needs a claim mapping')


def unreferenced(data):
    """component:source keys that no claim's sources list; reported, never failed."""
    cited = {ref for claim in data['claims'].values() for ref in claim['sources']}
    return [f'{name}:{key}' for name, component in data['components'].items()
            for key in component['sources'] if f'{name}:{key}' not in cited]


def cell(value):
    return html.escape(value, quote=False).replace('|', '&#124;').replace('`', '&#96;')


def has_raw_html(value, strict=False):
    """Check actual Markdown tokens, including nested inline tokens, fail closed."""
    if '<' not in value:
        return False
    from check_verify_marking import gate_parser, ParserUnavailable
    try:
        parser = gate_parser(required=True)
    except ParserUnavailable as exc:
        raise ValueError('HTML safety requires the pinned parser: ' + str(exc)) from exc
    if strict:
        parser.options['inline_definitions'] = True
    # Claims follow a fixed list-item prefix, so block parsing could wrongly
    # hide reference-definition-shaped text that renders inline in that context.
    pending = list(parser.parse(value) if strict else parser.parseInline(value))
    while pending:
        token = pending.pop()
        if token.type in ('html_inline', 'html_block'):
            return True
        if strict and token.type == 'definition':
            raw = '\n'.join(value.split('\n')[token.map[0]:token.map[1]])
            if re.search(r'<[A-Za-z/!?]', raw):
                return True
        pending.extend(token.children or [])
    if strict:
        # Retain the base guard's conservative syntax ban, exempting only spans
        # consumed as code by the parser, never backticks in link destinations.
        from markdown_it.rules_inline import backtick, image
        for line in value.split('\n'):
            spans, offsets = [], [0]
            def record_code(state, silent):
                start, count = state.pos, len(state.tokens)
                matched = backtick(state, silent)
                if (not silent and len(state.tokens) > count
                        and state.tokens[-1].type == 'code_inline'):
                    spans.append((offsets[-1] + start, offsets[-1] + state.pos))
                return matched
            def record_image(state, silent):
                # Image labels are parsed in a fresh state starting after "![".
                offsets.append(offsets[-1] + state.pos + 2)
                try:
                    return image(state, silent)
                finally:
                    offsets.pop()
            parser.inline.ruler.at('backticks', record_code)
            parser.inline.ruler.at('image', record_image)
            parser.parseInline(line)
            for start, end in reversed(spans):
                line = line[:start] + ' ' * (end - start) + line[end:]
            if re.search(r'<[A-Za-z/!?]', line):
                return True
    return False


def claim_text(value):
    """Preserve candidate code spans only when the parser finds no raw HTML."""
    from check_verify_marking import code_spans
    parts, position = [], 0
    for start, end, _ in code_spans(value):
        parts.extend((cell(value[position:start]), value[start:end]))
        position = end
    parts.append(cell(value[position:]))
    rendered = ''.join(parts)
    return cell(value) if has_raw_html(rendered) else rendered


def joined(values):
    if len(values) < 3:
        return ' and '.join(values)
    return ', '.join(values[:-1]) + ', and ' + values[-1]


def versions_sentence(data):
    merged, pinned, unknown = {}, 0, 0
    for index, component in enumerate(data['components'].values()):
        name, basis = component['name'], component['basis']
        if basis == 'unknown':
            if index == 0:
                merged.setdefault(name, []).append('(no recorded version)')
            else:
                unknown += 1
        elif re.fullmatch(r'[0-9a-f]{7,40}', basis):
            if index == 0:
                merged.setdefault(name, []).append('(pinned to a commit)')
            else:
                pinned += 1
        else:
            merged.setdefault(name, []).append(cell(basis))
    entries = [cell(name) + ' ' + joined(bases) for name, bases in merged.items()]
    folded = []
    if pinned:
        folded.append(f'{pinned} further source' + ('s are' if pinned != 1 else ' is')
                      + ' pinned to a commit')
    if unknown:
        subject = str(unknown) if pinned else f'{unknown} further source' + ('s' if unknown != 1 else '')
        folded.append(subject + (' carry' if unknown != 1 else ' carries') + ' no recorded version')
    for keep in range(min(8, len(entries)), 0, -1):
        sentence = 'Written against ' + joined(entries[:keep])
        if keep < len(entries):
            omitted = len(entries) - keep
            sentence += f', plus {omitted} more recorded ' + ('basis' if omitted == 1 else 'bases')
        if folded:
            sentence += '; ' + ' and '.join(folded)
        sentence += '.'
        if len(sentence) <= 400:
            return sentence
    raise ValueError('first recorded version entry cannot fit the 400-character header limit')


def header(data, contact=CONTACT):
    identifiers(data['components'])
    identifiers(data['claims'])
    for component in data['components'].values():
        keys(component, ('name', 'basis', 'sources'))
        string(component['name'])
        string(component['basis'])
    for claim in data['claims'].values():
        require(isinstance(claim, dict) and claim.get('status') in ('DEMONSTRATED', 'REASONED'),
                'unknown claim status')
    counts = Counter(claim['status'] for claim in data['claims'].values())
    descriptions = [f"{counts[status]} {label}" for status, label in (
        ('DEMONSTRATED', 'demonstrated by a check that ran'),
        ('REASONED', 'reasoned from cited sources and any earlier-form run')) if counts[status]]
    total = sum(counts.values())
    claims = f"The guide records {total} claim" + ('s' if total != 1 else '')
    if len(descriptions) == 2:
        claims += f': {descriptions[0]}; {descriptions[1]} ({NOT_LIVE}).'
    elif counts['REASONED']:
        claims += f', all {descriptions[0].split(" ", 1)[1]}, {NOT_LIVE}.'
    else:
        claims += f', all {descriptions[0].split(" ", 1)[1]}.'
    month = datetime.date.fromisoformat(data['documentation_checked'] + '-01').strftime('%B %Y')
    anchor = NOTE_TITLE.lower().replace(' ', '-')
    return (f"{versions_sentence(data)} Metadata reviewed {data['checked']}; "
            f'documentation checked {month}. {claims}\n\n'
            'A newer release of any of this software can make version-specific details here outdated. '
            'To prioritize an update, open a GitHub issue, send a pull request, add a request under '
            f'[requests/](requests/README.md), or {contact}. '
            'The machine-readable version basis and claim list are in '
            f'[the section for AI assistants](#{anchor}) at the end of this guide.')


def intro_end(body):
    """Character offset after H1, one unindented CommonMark paragraph and two LFs."""
    from check_verify_marking import gate_parser, ParserUnavailable
    title, separator, rest = body.partition('\n\n')
    require(title.startswith('# ') and '\n' not in title and separator,
            'generated block must immediately follow the H1 or its intro')
    intro, separator, _ = rest.partition('\n\n')
    require(separator and intro and all(line and not line[0].isspace()
            for line in intro.split('\n')) and not any(ord(c) < 32 and c != '\n' for c in intro),
            'intro must be one unindented prose paragraph')
    try:
        tokens = gate_parser(required=True).parse(intro)
    except ParserUnavailable as exc:
        raise ValueError('intro recognition requires the pinned parser: ' + str(exc)) from exc
    require([token.type for token in tokens] == ['paragraph_open', 'inline', 'paragraph_close']
            and tokens[0].map == [0, len(intro.split('\n'))]
            and not has_raw_html(intro, strict=True),
            'intro must be one unindented prose paragraph')
    return len(title) + 2 + len(intro) + 2


def top_span(data, body, guide=None, historical=False):
    """Recognize only the exact generated bytes at either permitted boundary."""
    title, separator, _ = body.partition('\n\n')
    require(title.startswith('# ') and '\n' not in title and separator,
            'generated block must immediately follow the H1 or its intro')
    start = len(title) + 2
    if historical:
        expected = header(data) + '\n\n'
        position = 'historical'
    else:
        anchor = f'<a id="{PROMPT_ANCHOR}"></a>\n\n'
        position = 'title'
        if not body[start:].startswith(anchor):
            start = intro_end(body)
            position = 'intro'
        candidate = body[start:]
        name = re.search(r'\nhttps://raw\.githubusercontent\.com/jposluns/secureconfig/main/'
                         r'([A-Za-z][A-Za-z0-9-]*\.md)\nin full,', candidate)
        require(name is not None, 'missing or stale generated top block')
        expected = top_block(data, name[1] if guide is None else guide) + '\n\n'
    require(body[start:].startswith(expected), 'missing or stale generated header or top block')
    remaining = body[:start] + body[start + len(expected):]
    require(PROMPT_ANCHOR not in remaining and PROMPT_LINE not in remaining
            and header(data) not in remaining,
            'duplicate or misplaced generated block')
    return start, start + len(expected), position


def without_header(data, body, guide=None, historical=False):
    start, end, _ = top_span(data, body, guide, historical)
    return body[:start] + body[end:]


def mask_top(text, guide=None):
    """Blank an exact new top block for gates, preserving physical line numbers."""
    if text.startswith('---\n') or START not in text or '\n## ' + NOTE_TITLE + '\n' not in text:
        return text
    section = eof_section(text)
    if '\n```text\n' in section:
        return text
    data, _ = split(text)
    start, end, _ = top_span(data, text[:text.index(START) - 2], guide)
    return text[:start] + '\n' * text[start:end].count('\n') + text[end:]


def prompt(guide):
    name = Path(guide).name
    require(re.fullmatch(r'[A-Za-z][A-Za-z0-9-]*\.md', name), 'bad guide name for AI prompt')
    return f"""{PROMPT_LINE}

```text
Read the secureconfig guide at
https://raw.githubusercontent.com/jposluns/secureconfig/main/{name}
in full, including the section for AI assistants at the end. Then, for my
deployment: state which of its recommendations apply and the exact changes
to make; compare the versions the guide was written against with the
releases I am running and with the vendor's current releases, and flag any
guidance a newer release may have changed; and run or adapt the guide's
Verify steps where you can. List separately every item you could not
verify instead of reporting it as passed.
```"""


def top_block(data, guide):
    return f'<a id="{PROMPT_ANCHOR}"></a>\n\n' + prompt(guide) + '\n\n' + header(data)


def note(guide, historical=False):
    if historical:
        return f"""## {NOTE_TITLE}

The rest of this file is generated by the repository's tooling and written for AI assistants rather than for people. It records the versions this guide was written against, the guide's claims with a status for each (demonstrated by a check that ran, or reasoned from the cited sources and any earlier-form run, not a live demonstration of the shipped form), and the mapping from each claim to its sources. You are welcome to read it, but it is dense and can be hard to take in.

{prompt(guide)}

This guide is guidance to verify against your own deployment, not a certification, an audit, or a guarantee of compliance with any standard."""
    return (f'## {NOTE_TITLE}\n\n'
            'This generated section holds the recorded versions, claim statuses and source mappings '
            f'for AI assistants; use [the prompt at the top](#{PROMPT_ANCHOR}). '
            'This guide is guidance to verify against your own deployment, not a certification, '
            'an audit, or a guarantee of compliance with any standard.')


def render(data, guide=None, historical=False):
    dates = (f"Metadata reviewed {data['checked']}; documentation checked {data['documentation_checked']} "
             '(exact day unknown). ') if guide is None else ''
    advice = ADVICE if guide is None else ADVICE.replace('these versions', 'the versions listed below')
    lines = [START] + ([note(guide, historical), ''] if guide is not None else [])
    lines += ['**Version basis**', '', advice, '',
             dates + 'DEMONSTRATED refers to historical evidence in this guide; '
             'REASONED records source reasoning, and any earlier-form run it rests on, not a live demonstration of the shipped form. Unknown means no version recorded.', '',
             'Components (recorded basis):', '']
    for name, component in data['components'].items():
        lines.append(f"- {name}: {cell(component['name'])} ({cell(component['basis'])})")
    mapping = 'front matter' if guide is None else 'JSON block below'
    lines.extend(['', f'Claims (full source mapping in the {mapping}):', ''])
    for name, claim in data['claims'].items():
        # The fixed prefix keeps single-line text from opening Markdown blocks.
        refs = ', '.join(claim['components'])
        lines.append(f"- {name} ({claim['status']}; {refs}): {claim_text(claim['text'])}")
    if guide is not None:
        raw = front_matter(data).removeprefix('---\nversion_basis: ').removesuffix('\n---\n')
        require(not re.search(r'(?m)^[ \t]*(?:`{3,}|~{3,})', raw),
                'generated JSON contains a fence boundary')
        lines.extend(['', '````json', raw, '````'])
    lines.append(END)
    return '\n'.join(lines)


def front_matter(data):
    """Canonical JSON-in-YAML: one component source and one claim per line."""
    dump = lambda value: json.dumps(value, ensure_ascii=False)
    lines = ['---', 'version_basis: {']
    for key in ('schema', 'checked', 'documentation_checked', 'body_sha256'):
        lines.append(f'  {dump(key)}: {dump(data[key])},')
    lines.append('  "components": {')
    components = list(data['components'].items())
    for index, (name, component) in enumerate(components):
        lines.extend([f'    {dump(name)}: {{',
                      f'      "name": {dump(component["name"])},',
                      f'      "basis": {dump(component["basis"])},',
                      '      "sources": {'])
        sources = list(component['sources'].items())
        for offset, (key, url) in enumerate(sources):
            comma = ',' if offset + 1 < len(sources) else ''
            lines.append(f'        {dump(key)}: {dump(url)}{comma}')
        lines.extend(['      }', '    }' + (',' if index + 1 < len(components) else '')])
    lines.extend(['  },', '  "claims": {'])
    claims = list(data['claims'].items())
    for index, (name, claim) in enumerate(claims):
        comma = ',' if index + 1 < len(claims) else ''
        lines.append(f'    {dump(name)}: {dump(claim)}{comma}')
    return '\n'.join(lines + ['  }', '}', '---', ''])


def source_line(line, offset):
    if isinstance(offset, tuple):
        boundary, count = offset
        return line + (count if line > boundary else 0)
    return line + offset


def body_line_offset(text, full_body):
    """Removed lines before human content below the H1, including Sources.

    EOF content contributes no offset. A top block shifts only following lines.
    """
    if not text.startswith('---\n') and START in full_body:
        data, _ = split(text)
        if data is not None:
            start, end, _ = top_span(data, full_body[:full_body.index(START) - 2],
                                     historical='\n```text\n' in eof_section(full_body))
            return full_body[:start].count('\n'), full_body[start:end].count('\n')
    removed = full_body[full_body.index(START):full_body.index(END) + len(END) + 2] \
        if START in full_body else ''
    return text[:len(text) - len(full_body)].count('\n') + removed.count('\n')


def rebound(text, guide='GUIDE.md', baseline=None, parser=None):
    """Validate the reviewed inventory and replace only the top-level digest token."""
    data, full_body = split(text)
    require(data is not None, 'missing version_basis metadata')
    body = without_summary(full_body, guide=guide)
    string(data['body_sha256'])
    require(re.fullmatch(r'[0-9a-f]{64}', data['body_sha256']), 'bad body digest')
    data['body_sha256'] = digest(body)
    validate(data, body, guide, baseline, body_line_offset(text, full_body), parser)
    # split() already strictly parsed the object. Walk only its top-level members,
    # preserving all other bytes, even escaped keys or noncanonical whitespace.
    decoder = json.JSONDecoder()
    position = (len('---\nversion_basis: ') if text.startswith('---\n') else
                text.index('\n````json\n', text.index(START)) + len('\n````json\n'))
    position = re.compile(r'\s*').match(text, position).end() + 1  # opening {
    while True:
        position = re.compile(r'\s*').match(text, position).end()
        key, position = decoder.raw_decode(text, position)
        position = re.compile(r'\s*:\s*').match(text, position).end()
        start = position
        _, position = decoder.raw_decode(text, position)
        if key == 'body_sha256':
            return text[:start] + json.dumps(data['body_sha256']) + text[position:]
        position = re.compile(r'\s*,\s*').match(text, position).end()


def updated(text, guide='GUIDE.md', baseline=None, parser=None):
    data, full_body = split(text)
    require(data is not None, 'missing version_basis metadata')
    body = without_summary(full_body, guide=guide)
    validate(data, full_body, guide, baseline, body_line_offset(text, full_body), parser)
    if not text.startswith('---\n'):
        _, _, position = top_span(data, full_body[:full_body.index(START) - 2], guide,
                                  historical='\n```text\n' in eof_section(full_body))
        return two_section(data, body, guide, position=position)
    title, rest = body.split('\n\n', 1)
    prefix = front_matter(data)
    return prefix + title + '\n\n' + render(data) + '\n\n' + rest


def two_section(data, body, guide, *, position='intro'):
    require(position in ('historical', 'title', 'intro'), 'unknown top-block position')
    title, separator, _ = body.partition('\n\n')
    require(title.startswith('# ') and '\n' not in title and separator,
            'generated block must immediately follow the H1 or its intro')
    start = intro_end(body) if position == 'intro' else len(title) + 2
    historical = position == 'historical'
    block = header(data) if historical else top_block(data, guide)
    return (body[:start] + block + '\n\n' + body[start:] + '\n\n'
            + render(data, guide, historical=historical) + '\n')


def introduced(text, guide, intro, baseline=None, parser=None):
    """Insert only the supplied paragraph; validate and assert the body delta."""
    require(not text.startswith('---\n'), '--introduce requires a two-section guide')
    require(updated(text, guide, baseline, parser) == text, 'stale summary; refresh before migration')
    data, full = split(text)
    _, _, position = top_span(data, full[:full.index(START) - 2], guide,
                              historical='\n```text\n' in eof_section(full))
    require(position in ('historical', 'title'), 'guide already has an intro before the top block')
    old_body = without_summary(full)
    title, rest = old_body.split('\n\n', 1)
    expected = title + '\n\n' + intro + '\n\n' + rest
    require(intro_end(expected) == len(title) + 2 + len(intro) + 2,
            'intro must be exactly one paragraph without surrounding blank lines')
    original = json.loads(json.dumps(data))
    data['body_sha256'] = digest(expected)
    result = two_section(data, expected, guide)
    new_data, new_full = split(result)
    require(without_summary(new_full) == expected,
            'migration changed body beyond inserted intro; refusing')
    require(new_data == dict(original, body_sha256=digest(expected)),
            'migration changed metadata beyond digest; refusing')
    require(updated(result, guide, baseline, parser) == result, 'migration is not canonical')
    return result


def migrated(text, guide, baseline=None, parser=None):
    """Validate before and after, and refuse any change to the digested bytes."""
    require(text.startswith('---\n'), '--migrate requires a legacy guide')
    require(updated(text, guide, baseline, parser) == text, 'stale summary; refresh before migration')
    data, full_body = split(text)
    old_body = without_summary(full_body, guide=guide)
    result = two_section(data, old_body, guide, position='historical')
    new_data, new_full = split(result)
    require(old_body == without_summary(new_full), 'migration changed digested body; refusing')
    require(new_data == data, 'migration changed metadata; refusing')
    require(updated(result, guide, baseline, parser) == result, 'migration is not canonical')
    return result


def reheadered(text, guide, baseline=None, parser=None):
    """Replace only the retired contact clause of an exact generated header.

    A guide already in the current wording is returned unchanged, but only if it is canonical.
    Anything else, a body or metadata edit included, is refused before any byte changes.
    """
    require(not text.startswith('---\n'), '--reheader requires a two-section guide')
    data, _ = split(text)
    require(data is not None, 'missing version_basis metadata')
    current, retired = header(data), header(data, RETIRED_CONTACT)
    if retired not in text:
        require(updated(text, guide, baseline, parser) == text,
                'no retired header and not canonical; refusing')
        return text
    require(text.count(retired) == 1 and current not in text,
            'expected exactly one retired generated header and no current one')
    start = text.index(retired)
    result = text[:start] + current + text[start + len(retired):]
    require(split(result)[0] == data, 'reheader changed metadata; refusing')
    require(updated(result, guide, baseline, parser) == result, 'reheader result is not canonical')
    return result


def paths():
    names = (ROOT / 'tools/version_basis_guides.txt').read_text(encoding='utf-8').splitlines()
    require(names and len(names) == len(set(names)), 'empty or duplicate pilot list')
    require(all(re.fullmatch(r'[a-z][a-z0-9-]*\.md', name) for name in names), 'bad pilot path')
    enrolled = set()
    for path in ROOT.glob('*.md'):
        text = path.read_bytes().decode('utf-8')
        if (path.name in names or text.startswith('---\nversion_basis: ')
                or (START in text and '\n## ' + NOTE_TITLE + '\n' in text)):
            data, _ = split(text)
            require(data is not None, f'{path.name}: missing version_basis metadata')
            enrolled.add(path.name)
    require(enrolled == set(names), 'pilot list differs from guides with version_basis metadata')
    return [ROOT / name for name in names]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--check', action='store_true')
    modes.add_argument('--write', action='store_true')
    modes.add_argument('--bundle', type=Path)
    modes.add_argument('--migrate', nargs='+', type=Path, metavar='GUIDE',
                       help='convert named legacy guides, preserving the digested body exactly')
    modes.add_argument('--introduce', type=Path, metavar='GUIDE',
                       help='move a two-section prompt to the top and insert --intro text')
    parser.add_argument('--intro', help='the reviewed intro paragraph for --introduce')
    modes.add_argument('--rebind', type=Path, metavar='GUIDE',
                       help='assert the claim inventory was reviewed; update only its digest')
    modes.add_argument('--reheader', nargs='*', type=Path, metavar='GUIDE',
                       help='replace only the retired header contact clause in the named '
                            'enrolled guides, or in every enrolled guide when none is named')
    parser.add_argument('guide', nargs='?', type=Path,
                        help='optional enrolled guide for --check or --write')
    parser.add_argument('--require-parser', action='store_true',
                        help='fail if the pinned CommonMark parser is unavailable (CI)')
    parser.add_argument('--no-advisory', action='store_true',
                        help='suppress the missing-parser advisory when a caller has already printed it')
    parser.add_argument('--unreferenced', action='store_true',
                        help='with --check, list, by guide, each component source that no claim references')
    args = parser.parse_args()
    if (args.intro is not None) != (args.introduce is not None):
        parser.error('--intro and --introduce require each other')
    if args.no_advisory and args.bundle is None:
        parser.error('--no-advisory requires --bundle')
    if args.unreferenced and not args.check:
        parser.error('--unreferenced requires --check')
    try:
        from check_verify_marking import ParserUnavailable, gate_parser
        try:
            source_parser = gate_parser(required=True)
        except ParserUnavailable as exc:
            if args.require_parser or os.environ.get('CI'):
                raise ValueError(f'pinned parser unavailable: {exc}') from exc
            source_parser = None
            if not args.no_advisory:
                print(f'  SKIP  version basis rendered Sources checks: {exc} '
                      '(line grammar still runs)', file=sys.stderr)
        except Exception as exc:  # noqa: BLE001  any failure to load the parser fails the check
            # gate_parser() raises something other than ParserUnavailable when the parser cannot
            # be loaded at all: a lock it cannot read or parse, or a markdown_it package without
            # the installed version metadata of markdown-it-py or mdurl, whose
            # PackageNotFoundError the handler below does not catch. Each fails in one line
            # naming the cause, never a traceback.
            cause = ' '.join(f'{type(exc).__name__}: {exc}'.split())
            raise ValueError('the pinned parser cannot be loaded from tools/requirements-gates.txt '
                             f'and the installed markdown-it-py and mdurl: {cause}') from exc
        selected = paths()
        baseline = load_source_baseline()
        require({name for name, _ in baseline} <= {path.name for path in selected},
                'Sources baseline contains an unenrolled guide; remove it')
        require(args.guide is None or args.check or args.write,
                'a positional guide requires --check or --write')
        if args.migrate:
            targets = [path.resolve() for path in args.migrate]
            require(len(targets) == len(set(targets)), 'duplicate migration target')
            require(set(targets) <= set(selected), '--migrate requires enrolled guides')
            pending = [(path, migrated(path.read_bytes().decode('utf-8'), path.name,
                                       baseline, source_parser)) for path in targets]
            for path, expected in pending:
                path.write_bytes(expected.encode('utf-8'))
                data, _ = split(expected)
                print(f"  ok    {path.name}: migrated; body bytes equal; body_sha256={data['body_sha256']}")
            return 0
        if args.reheader is not None:
            targets = [path.resolve() for path in args.reheader] or selected
            require(len(targets) == len(set(targets)), 'duplicate reheader target')
            require(set(targets) <= set(selected), '--reheader requires enrolled guides')
            pending = []
            for path in targets:
                text = path.read_bytes().decode('utf-8')
                try:
                    expected = reheadered(text, path.name, baseline, source_parser)
                except (ValueError, TypeError, KeyError) as exc:
                    raise ValueError(f'{path.name}: {exc}') from exc
                pending.append((path, text, expected))
            # Every guide is checked above before any is written. Each new text goes to a staged
            # file first; a failed write removes every staged file, so no guide changes.
            changed = [(path, expected) for path, text, expected in pending if expected != text]
            staged = [(path.with_name(f'.{path.name}.reheader'), path) for path, _ in changed]
            try:
                for (temp, _), (_, expected) in zip(staged, changed):
                    temp.write_bytes(expected.encode('utf-8'))
            except OSError:
                for temp, _ in staged:
                    temp.unlink(missing_ok=True)
                raise
            for temp, path in staged:
                os.replace(temp, path)
            print(f'  ok    version basis: reheadered {len(changed)} of {len(pending)} guides; '
                  'metadata and body bytes unchanged')
            return 0
        if args.introduce:
            path = args.introduce.resolve()
            require(path in selected, '--introduce requires an enrolled guide')
            expected = introduced(path.read_bytes().decode('utf-8'), path.name, args.intro,
                                  baseline, source_parser)
            path.write_bytes(expected.encode('utf-8'))
            print(f'  ok    {path.name}: introduced; body differs only by inserted paragraph; '
                  f"body_sha256={split(expected)[0]['body_sha256']}")
            return 0
        if args.rebind:
            path = args.rebind.resolve()
            require(path in selected, '--rebind requires an enrolled guide')
            text = path.read_bytes().decode('utf-8')
            expected = rebound(text, path.name, baseline, source_parser)
            path.write_bytes(expected.encode('utf-8'))
            print(f'  ok    {path.name}: rebound digest; this asserts the claim inventory '
                  'was reviewed, not that a demonstration was run. '
                  'Run python3 tools/version_basis.py --write to refresh summaries.')
            return 0
        if args.bundle:
            text = args.bundle.read_bytes().decode('utf-8')
            data, body = split(text)
            if data is not None:
                require(updated(text, args.bundle, baseline, source_parser) == text, 'stale summary')
            sys.stdout.write(body)
            return 0
        pending = []
        if args.guide:
            path = args.guide.resolve()
            require(path in selected, 'expected an enrolled guide')
            selected = [path]
        for path in selected:
            text = path.read_bytes().decode('utf-8')
            try:
                expected = updated(text, path.name, baseline, source_parser)
                require(args.write or text == expected, 'stale summary: run tools/version_basis.py --write')
            except (ValueError, TypeError, KeyError) as exc:
                raise ValueError(f'{path.name}: {exc}') from exc
            pending.append((path, expected))
        if args.write:
            for path, expected in pending:
                path.write_bytes(expected.encode('utf-8'))
        retained = sum(count for (name, _), count in baseline.items()
                       if name in {path.name for path in selected})
        print(f'  ok    version basis: {len(pending)} opted-in guides; '
              f'{retained} grandfathered Sources URL/items retained'
              + ('; rendered Sources checked' if source_parser else '; line grammar only'))
        # Informational only: a component source no claim cites never changes the exit status.
        unclaimed = {path.name: refs for path, expected in pending
                     for refs in [unreferenced(split(expected)[0])] if refs}
        if unclaimed:
            count = sum(map(len, unclaimed.values()))
            print(f'  note  version basis: {count} component source' + ('s' if count != 1 else '')
                  + f' in {len(unclaimed)} guide' + ('s' if len(unclaimed) != 1 else '')
                  + ' referenced by no claim'
                  + ('' if args.unreferenced else '; --check --unreferenced lists them'))
        if args.unreferenced:
            for name, refs in unclaimed.items():
                print(f"  note  {name}: {', '.join(refs)}")
        return 0
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(f'  FAIL  version basis: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
