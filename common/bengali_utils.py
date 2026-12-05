# -*- coding: utf-8 -*-
"""
Bengali common utilities for Wikipedia translation

Two digit converters live here:

* :func:`to_bengali_digits` — blind conversion of every ASCII digit.
* :func:`to_bengali_digits_safe` — converts only *visible* digits and keeps
  technical spans (URLs, file names, template parameter keys, coordinates,
  ISBN/DOI, CSS) untouched.  Use this one for wikitext.
"""
import re

BN_DIGITS = str.maketrans('0123456789', '০১২৩৪৫৬৭৮৯')
BN_TO_ASCII_DIGITS = str.maketrans('০১২৩৪৫৬৭৮৯', '0123456789')

# Private-use range used for placeholder tokens.  These characters cannot
# collide with real wikitext and contain no ASCII digits.
_TOKEN_START = 0xE000
_TOKEN_END = 0xF8FF
_TOKEN_RE = re.compile('\x00[\uE000-\uF8FF]\x00')


def to_bengali_digits(text):
    """Convert English/Arabic digits to Bengali digits.

    This converts *everything*, including digits inside URLs and file names.
    For wikitext use :func:`to_bengali_digits_safe` instead.
    """
    if not text:
        return text
    return text.translate(BN_DIGITS)


def to_ascii_digits(text):
    """Convert Bengali digits back to ASCII digits (0-9)."""
    if not text:
        return text
    return text.translate(BN_TO_ASCII_DIGITS)


def normalize_nukta_chars(text):
    """Normalize pre-composed nukta chars. Ensure usage of য়, ড়, ঢ়."""
    # Convert decomposed forms to precomposed
    text = text.replace('\u09AF\u09BC', '\u09DF')  # য + ় -> য়
    text = text.replace('\u09A1\u09BC', '\u09DC')  # ড + ় -> ড়
    text = text.replace('\u09A2\u09BC', '\u09DD')  # ঢ + ় -> ঢ়
    return text


def has_invalid_nukta(text):
    """Check if text has decomposed nukta forms."""
    return ('\u09AF\u09BC' in text or
            '\u09A1\u09BC' in text or
            '\u09A2\u09BC' in text)


def fix_en_dash_years(text):
    """Use en dash for year ranges."""
    return text.replace(' - ', ' – ')


def replace_short_desc(text):
    """Remove {{Short description}} tags."""
    patterns = [
        r'\{\{Short description\|.*?\}\}',
        r'\{\{Short description\|none\}\}',
        r'\{\{short description\|.*?\}\}',
    ]
    for p in patterns:
        text = re.sub(p, '', text, flags=re.IGNORECASE | re.DOTALL)
    return text


def fix_r_reigned(text):
    """Convert 'r. YYYY' or 'r. YYYY–YYYY' to 'শাসনকাল: YYYY'."""
    # Match patterns like r. 1202–1203, r. 1143
    # Replace digits in the captured group with Bengali digits
    def repl(match):
        captured = match.group(1)
        return 'শাসনকাল: ' + to_bengali_digits(captured)
    text = re.sub(r'\br\.\s*(\d{1,4}(?:\s*[–-]\s*\d{1,4})?)\b',
                  repl, text)
    return text


def remove_maintenance_templates(text):
    """Remove English maintenance and dialect templates (Rule 13)."""
    patterns = [
        r'\{\{Use (?:British|Indian|American|Australian|Canadian|New Zealand|Irish|Scottish) English\}\}\n?',
        r'\{\{Use (?:dmy|mdy) dates\}\}\n?',
        r'\{\{Use dmy\}\}\n?',
        r'\{\{Use mdy\}\}\n?',
        r'\{\{force cite load\}\}\n?',
    ]
    for p in patterns:
        text = re.sub(p, '', text, flags=re.IGNORECASE)
    return text


# ---------------------------------------------------------------------------
# Ordinals
# ---------------------------------------------------------------------------

_ORDINAL_SUFFIX = {
    1: 'ম', 2: 'য়', 3: 'য়', 4: 'র্থ', 5: 'ম',
    6: 'ষ্ঠ', 7: 'ম', 8: 'ম', 9: 'ম', 10: 'ম',
}


def _ordinal_suffix(number: int) -> str:
    """Return the Bengali ordinal suffix (১ম, ২য়, ৪র্থ … ১১তম, ২১তম)."""
    # ১–১০ have irregular suffixes; from ১১ onward “তম” is used throughout.
    return _ORDINAL_SUFFIX.get(number, 'তম')


def convert_ordinals(text):
    """Convert English ordinals: 21st -> ২১তম, 4th -> ৪র্থ, 6th -> ৬ষ্ঠ."""
    if not text:
        return text

    def _repl(match):
        number = int(match.group(1))
        return match.group(1).translate(BN_DIGITS) + _ordinal_suffix(number)

    # Only one/two/three digit ordinals so that years (2007) are not touched.
    return re.sub(r'\b(\d{1,3})(st|nd|rd|th)\b', _repl, text, flags=re.IGNORECASE)



def fix_template_parameter_digits(text):
    """Keep template parameter names/variables in ASCII digits.

    MediaWiki and Lua modules (Module:Navbox, Module:Infobox, ...) do not
    recognise ``group১``, ``list১০`` or ``{{{১|...}}}``; converting those
    breaks the template box.  Only the *keys* are repaired, values stay as-is.
    """
    if not text:
        return text

    def _repl_key(match):
        return match.group(0).translate(BN_TO_ASCII_DIGITS)

    # |group১ =, |list১০ =, |১ =
    text = re.sub(
        r"\|\s*[a-zA-Z0-9_\-\u0980-\u09FF]*[০-৯]+[a-zA-Z0-9_\-\u0980-\u09FF]*\s*=",
        _repl_key,
        text,
    )

    # {{{১|..., {{{২}}}
    text = re.sub(
        r"\{\{\{\s*[a-zA-Z0-9_\u0980-\u09FF]*[০-৯]+[a-zA-Z0-9_\u0980-\u09FF]*\s*(?:\||\}\}\})",
        _repl_key,
        text,
    )
    return text


# ---------------------------------------------------------------------------
# Safe digit conversion
# ---------------------------------------------------------------------------

#: Spans whose digits are machine-readable and must never become Bengali.
_PROTECTED_PATTERNS = (
    # HTML entities: &nbsp; &#160; &#x00A0;
    r'&(?:#\d+|#x[0-9a-fA-F]+|[a-zA-Z][a-zA-Z0-9]*);',
    # URLs and bare domains (``|`` ends a URL inside a template)
    r'https?://[^\s<>\]\}\|]+',
    r'\bwww\.[^\s<>\]\}\|]+',
    # File/Image link target (caption after the pipe is still converted).
    # Case-insensitive: ``[[file:...]]`` is just as valid as ``[[File:...]]``.
    r'(?i)\[\[\s*(?:File|Image|চিত্র|ফাইল)\s*:[^\]\|\n]*',
    # Bare file name in infobox parameters (| image = File:Photo 2020.jpg)
    r'(?i)\b(?:File|Image|চিত্র|ফাইল)\s*:\s*[^\|\]\}\n]+',
    # Standalone media filenames with extensions (Photo 2020.jpg, Map 1945.svg).
    # ``(?i)`` matters: ``The Best of Disney Volume 2.JPG`` must keep its 2,
    # otherwise the infobox image silently disappears.
    r'(?i)\b[A-Za-z0-9_\-\. %()]+\.(?:png|jpe?g|gif|svg|webp|tiff?|ogg|oga|ogv|pdf|djvu|mp3|mp4|webm)\b',
    # Technical namespace link targets
    r'\[\[\s*(?:Module|মডিউল|Special|বিশেষ|Wikipedia|উইকিপিডিয়া|Help|সাহায্য|'
    r'Template|টেমপ্লেট|Category|বিষয়শ্রেণী|বিষয়শ্রেণী|Portal|প্রবেশদ্বার|'
    r'MediaWiki|মিডিয়াউইকি)\s*:[^\]\|\n]*',
    # <gallery> file lines
    r'(?im)^[ \t]*(?:File|Image|চিত্র|ফাইল)\s*:[^\|\n]*',
    # Coordinate / timezone templates are parsed by machines
    r'\{\{\s*(?:coord|Coord|COORD|ইউটিসি|UTC)\s*\|[^{}]*\}\}',
    # Date templates are parsed by MediaWiki; their numeric args must stay ASCII
    r'\{\{\s*(?:Start date|End date|start date|end date)\s*\|[^{}]*\}\}',
    # Specific parameter line for series links
    r'\|\s*link\d+\s*=[^\n]*',
    # Section/anchor fragments (#Season 17) must keep ASCII digits (not wikitext ordered list items starting with #)
    r'(?<![\n#|\]\}])#[A-Za-z][^\|\]\}\n]*',
    # Identifiers (English and Bengali; standalone and parameters)
    r'(?i)\bISBN[\s:=]*(?:97[89][\d\- ]{10,}|[\dXx][\dXx\- ]{8,})',
    r'আইএসবিএন[\s:=]*(?:97[89][\d\- ]{10,}|[\dXx][\dXx\- ]{8,})',
    r'(?i)\b(?:DOI|PMID|PMC|ISSN|OCLC|BIBCODE|ARXIV)[\s:=]*[^\s<>\]\}|]+',
    r'(?:ডিওআই|পিএমআইডি|পিএমসি|আইএসএসএন|ওসিএলসি|বিবকোড)[\s:=]*[^\s<>\]\}|]+',
    # Citation template parameters with machine-readable identifiers or ISO dates
    r'\|\s*(?i:isbn|issn|doi|pmid|pmc|oclc|bibcode|arxiv)\s*=\s*[^|}\n]+',
    r'\|\s*(?:আইএসবিএন|আইএসএসএন|ডিওআই|পিএমআইডি|পিএমসি|ওসিএলসি|বিবকোড)\s*=\s*[^|}\n]+',
    r'\|\s*(?i:date|access-?date|archive-?date|publication-?date|lay-?date)\s*=\s*\d{4}[–\-]\d{1,2}(?:[–\-]\d{1,2})?',
    r'\|\s*(?:তারিখ|সংগ্রহের-?তারিখ|সংগ্রহেরতারিখ|আর্কাইভের-?তারিখ|আর্কাইভেরতারিখ)\s*=\s*\d{4}[–\-]\d{1,2}(?:[–\-]\d{1,2})?',
    # Magic words, signatures and internal translation placeholders
    r'__[A-Za-z0-9_]+__',
    r'\bZWPHL\d+Z\b',
    r'~{3,}',
    # Template parameter keys (|group1 =, |list10 =, |editor-last2 =)
    r'\|\s*[A-Za-z0-9_\-\u0980-\u09FF]*\d+[A-Za-z0-9_\-\u0980-\u09FF]*\s*=',
    # Positional template variables ({{{1|...}}})
    r'\{\{\{\s*[A-Za-z0-9_\u0980-\u09FF]*\d+[A-Za-z0-9_\u0980-\u09FF]*\s*(?:\||\}\}\})',
    # Numeric attributes of tables/images
    r'(?:rowspan|colspan|width|height|upright)\s*=\s*["\']?[\d.%]+[a-z%]*["\']?',
    r'\|\s*\d+(?:x\d+)?\s*px\b',
    r'\b\d+(?:x\d+)?px\b',
    r'style\s*=\s*"[^"]*"',
    r"style\s*=\s*'[^']*'",
    # Colours
    r'#[0-9a-fA-F]{3,8}\b',
    r'\b(?:rgb|rgba|hsl|hsla)\([^)]*\)',
)

_HTML_TAG_SPLIT = re.compile(r'(<[^>]*>)')


def _token_for(index: int) -> str:
    return '\x00' + chr(_TOKEN_START + index) + '\x00'


def _protect_spans(text: str):
    """Replace technical spans with opaque tokens; return (text, tokens)."""
    placeholders = []

    def _save(match):
        if len(placeholders) > (_TOKEN_END - _TOKEN_START):
            return match.group(0)
        token = _token_for(len(placeholders))
        placeholders.append((token, match.group(0)))
        return token

    protected = text
    for pattern in _PROTECTED_PATTERNS:
        protected = re.sub(pattern, _save, protected)
    return protected, placeholders


def _restore_spans(text: str, placeholders) -> str:
    for token, original in reversed(placeholders):
        text = text.replace(token, original)
    return text


def _convert_text_node(node: str) -> str:
    protected, placeholders = _protect_spans(node)
    protected = convert_ordinals(protected)
    protected = protected.translate(BN_DIGITS)
    return _restore_spans(protected, placeholders)


# ---------------------------------------------------------------------------
# Template arguments that MediaWiki/Lua evaluates as numbers
# ---------------------------------------------------------------------------

#: Templates whose arguments are read by ``#expr``/Lua (or by a module that
#: performs arithmetic).  Bengali digits in these arguments make the template
#: render “এক্সপ্রেশন ত্রুটি: অপরিচিত বিরামচিহ্ন অক্ষর …” instead of a value.
#: ``{{Rating|4|5}}`` is the classic case seen on album articles.
_MACHINE_TEMPLATES = frozenset({
    "rating", "মূল্যায়ন",
    "convert", "cvt", "রূপান্তর",
    "birth date", "birth date and age", "death date", "death date and age",
    "start date", "end date",
    "math", "math2", "score", "fraction", "frac", "percentage",
    "nts", "ntsh", "formatnum",
    "#expr", "#ifexpr", "#time", "#timel",
})

#: Named template parameters that contain machine-readable numbers/IDs.
_MACHINE_PARAM_VALUE_RE = re.compile(
    r'(\|\s*(?:id|score|rating|rev\d+score|rev\d+_score|'
    r'zoom|frame-[a-z-]+|marker-size|marksize|'
    r'latd|latm|lats|lat_deg|lat_min|lat_sec|'
    r'longd|longm|longs|lon_deg|lon_min|lon_sec|lat|lon)\s*=\s*)'
    r'([^|}\n]*)',
    re.IGNORECASE,
)

#: Positional, purely numeric template arguments: ``{{Rating|4|5}}``,
#: ``{{birth date|1945|3|4}}``, ``{{convert|5|km}}``.
_NUMERIC_POSITIONAL_ARG_RE = re.compile(
    r'(?<=\|)[ \t]*([0-9\u09E6-\u09EF]+(?:\.[0-9\u09E6-\u09EF]+)?)[ \t]*(?=\||\}\})'
)


def _template_spans(text: str):
    """Return ``(start, end, name)`` for every balanced ``{{...}}`` block.

    End is exclusive.  Nested templates produce nested spans; the caller
    only needs the name and the slice.
    """
    spans = []
    stack = []
    i = 0
    length = len(text)
    while i < length - 1:
        if text.startswith('{{', i):
            stack.append(i)
            i += 2
        elif text.startswith('}}', i) and stack:
            start = stack.pop()
            spans.append((start, i + 2))
            i += 2
        else:
            i += 1

    named = []
    for start, end in spans:
        inner = text[start + 2:end - 2].lstrip()
        # Template names may contain spaces (``birth date and age``); stop only
        # at the parameter pipe, the closing brace or the parser-function colon.
        match = re.match(r'[^\n|}{:]+', inner)
        named.append((start, end, (match.group(0).strip() if match else '').lower()))
    return named


def repair_template_machine_digits(text: str) -> str:
    """Convert Bengali digits back to ASCII inside machine-read template args.

    Why this is needed: after the general ``০-৯`` conversion, a template such
    as ``{{Rating|4|5}}`` becomes ``{{Rating|৪|৫}}``.  MediaWiki's ``#ifexpr``
    then aborts with “এক্সপ্রেশন ত্রুটি” and album ratings, dates and similar
    boxes render as error text.  This pass is deliberately conservative: it
    only touches template arguments that are evaluated numerically.
    """
    if not text or ('{{' not in text and '{{{' not in text):
        return text

    def _ascii(value: str) -> str:
        return value.translate(BN_TO_ASCII_DIGITS)

    # All replacements preserve length, so a character buffer avoids O(n²)
    # rebuilding on articles with hundreds of templates.
    chars = list(text)
    for start, end, name in _template_spans(text):
        span = ''.join(chars[start:end])
        if name in _MACHINE_TEMPLATES:
            new_span = _ascii(span)
        else:
            new_span = _MACHINE_PARAM_VALUE_RE.sub(
                lambda m: m.group(1) + _ascii(m.group(2)), span
            )
            new_span = _NUMERIC_POSITIONAL_ARG_RE.sub(
                lambda m: _ascii(m.group(1)), new_span
            )
        if new_span != span:
            chars[start:end] = new_span
    return ''.join(chars)


_QUOTE_TRIM_RE = re.compile(r'"([^"\n]{1,400})"')
_CURLY_QUOTE_TRIM_RE = re.compile(r'“([^”\n]{1,400})”')


def normalize_spacing(text: str) -> str:
    """Clean whitespace artifacts produced by machine translation.

    Real examples from the dashboard::

        " When You Wish Upon a Star " ( Mary Poppins )
        <small> Cliff Edwards </small>

    The spaces just inside quotes/brackets/tags are not part of the source and
    make the rendered article look broken.  HTML tags themselves are skipped so
    attributes are never rewritten.
    """
    if not text:
        return text

    def _clean_node(node: str) -> str:
        node = _QUOTE_TRIM_RE.sub(
            lambda m: '"' + m.group(1).strip(' \t') + '"', node
        )
        node = _CURLY_QUOTE_TRIM_RE.sub(
            lambda m: '“' + m.group(1).strip(' \t') + '”', node
        )
        node = re.sub(
            r'\([ \t]+([^()\n]{1,400}?)[ \t]+\)',
            lambda m: '(' + m.group(1).strip(' \t') + ')',
            node,
        )
        # ``'' [[Link]] ''`` → ``''[[Link]]''``.  Trim only the *inside* of the
        # italic/bold span, never the space in ``[[Link]] ''italic''``.
        node = re.sub(
            r"('{2,5})([^'\n]+?)('{2,5})",
            lambda m: m.group(1) + m.group(2).strip(' \t') + m.group(3),
            node,
        )
        return node

    parts = _HTML_TAG_SPLIT.split(text)
    out = []
    for part in parts:
        if not part:
            continue
        if part.startswith('<') and part.endswith('>'):
            out.append(part)
        else:
            out.append(_clean_node(part))
    result = ''.join(out)
    # Tags are split off above, so their inner padding has to be handled on
    # the reconstructed text.  Attributes are untouched.
    result = re.sub(
        r'(?i)(<(?:small|span|b|i|em|strong|sup|sub)(?:\s[^>]*)?>)[ \t]+',
        r'\1', result,
    )
    result = re.sub(
        r'(?i)[ \t]+(</(?:small|span|b|i|em|strong|sup|sub)>)',
        r'\1', result,
    )
    return result


def repair_machine_identifiers(text: str) -> str:
    """Keep machine identifiers and ISO dates in ASCII digits.

    In MediaWiki / Bengali Wikipedia, Module:Citation/CS1 evaluates checksums
    and lengths for ISBN, ISSN, DOI, PMID, PMC, OCLC, etc., requiring ASCII
    digits. If Bengali digits (০-৯) leak into these parameters, CS1 displays
    fatal validation errors (e.g. '|আইএসবিএন= মান: অবৈধ অক্ষর পরীক্ষা করুন').
    """
    if not text:
        return text

    # 1. Template parameters: |isbn=..., |আইএসবিএন=..., |doi=..., |pmid=..., etc.
    def _repl_param(m):
        return m.group(1) + m.group(2).translate(BN_TO_ASCII_DIGITS)

    text = re.sub(
        r'(\|\s*(?:isbn|issn|doi|pmid|pmc|oclc|bibcode|arxiv|'
        r'আইএসবিএন|আইএসএসএন|ডিওআই|পিএমআইডি|পিএমসি|ওসিএলসি|বিবকোড)\s*=\s*)'
        r'([^|}\n]+)',
        _repl_param,
        text,
        flags=re.IGNORECASE,
    )

    # 2. Standalone ISBN / আইএসবিএন in wikitext (e.g. "আইএসবিএন ৯৭৮-১-৪০৩৩-১০৩৯-৫")
    def _repl_isbn(m):
        return m.group(1) + m.group(2).translate(BN_TO_ASCII_DIGITS)

    text = re.sub(
        r'(\b(?:ISBN|আইএসবিএন)[\s:=-]+)([০-৯0-9Xx\-\s]{9,})',
        _repl_isbn,
        text,
        flags=re.IGNORECASE,
    )

    # 3. ISO citation dates (YYYY-MM-DD or YYYY-MM) inside citation parameters
    def _repl_date(m):
        return m.group(1) + m.group(2).translate(BN_TO_ASCII_DIGITS)

    text = re.sub(
        r'(\|\s*(?:date|access-?date|archive-?date|publication-?date|lay-?date|'
        r'তারিখ|সংগ্রহের-?তারিখ|সংগ্রহেরতারিখ|আর্কাইভের-?তারিখ|আর্কাইভেরতারিখ)\s*=\s*)'
        r'([০-৯0-9]{4}[–\-][০-৯0-9]{1,2}(?:[–\-][০-৯0-9]{1,2})?)',
        _repl_date,
        text,
        flags=re.IGNORECASE,
    )

    # 4. Template arguments evaluated by #expr/Lua ({{Rating|4|5}}, {{convert}})
    text = repair_template_machine_digits(text)

    return text


# ---------------------------------------------------------------------------
# Visible dates
# ---------------------------------------------------------------------------

#: English month → Bengali month, used after digit conversion for prose and
#: infobox dates (citation dates are masked and localised by CS1 itself).
_EN_TO_BN_MONTH = {
    'january': 'জানুয়ারি', 'jan': 'জানুয়ারি',
    'february': 'ফেব্রুয়ারি', 'feb': 'ফেব্রুয়ারি',
    'march': 'মার্চ', 'mar': 'মার্চ',
    'april': 'এপ্রিল', 'apr': 'এপ্রিল',
    'may': 'মে',
    'june': 'জুন', 'jun': 'জুন',
    'july': 'জুলাই', 'jul': 'জুলাই',
    'august': 'আগস্ট', 'aug': 'আগস্ট',
    'september': 'সেপ্টেম্বর', 'sep': 'সেপ্টেম্বর', 'sept': 'সেপ্টেম্বর',
    'october': 'অক্টোবর', 'oct': 'অক্টোবর',
    'november': 'নভেম্বর', 'nov': 'নভেম্বর',
    'december': 'ডিসেম্বর', 'dec': 'ডিসেম্বর',
}

_MONTH_ALT = '|'.join(sorted(_EN_TO_BN_MONTH, key=len, reverse=True))


def localize_month_names(text):
    """Turn English month names next to Bengali digits into Bengali months.

    ``১৪ February ২০১২`` → ``১৪ ফেব্রুয়ারি ২০১২``.  The patterns deliberately
    require Bengali digits, so ASCII dates that must stay machine-readable are
    never touched.
    """
    if not text:
        return text

    def _month(name):
        return _EN_TO_BN_MONTH[name.lower().rstrip('.')]

    bn = r'[০-৯]'
    month_pat = rf'(?<![A-Za-z])({_MONTH_ALT})(?![A-Za-z])'
    # 14 February 2012
    text = re.sub(
        rf'({bn}{{1,2}})\s+{month_pat}\.?,?\s+({bn}{{4}})',
        lambda m: f'{m.group(1)} {_month(m.group(2))} {m.group(3)}',
        text,
        flags=re.IGNORECASE,
    )
    # February 14, 2012
    text = re.sub(
        rf'{month_pat}\.?\s+({bn}{{1,2}}),?\s+({bn}{{4}})',
        lambda m: f'{m.group(2)} {_month(m.group(1))} {m.group(3)}',
        text,
        flags=re.IGNORECASE,
    )
    # February 2012
    text = re.sub(
        rf'{month_pat}\.?\s+({bn}{{4}})(?!\s*{bn})',
        lambda m: f'{_month(m.group(1))} {m.group(2)}',
        text,
        flags=re.IGNORECASE,
    )
    return text


def to_bengali_digits_safe(text):

    """Convert visible digits to Bengali while keeping wikitext working.

    Protected: ``<...>`` tags and attributes, URLs, ``[[File:...]]`` targets,
    template parameter names, coordinates, ISBN/DOI/PMID, ``NNNpx`` sizes,
    CSS colours, HTML entities and citation dates (CS1 parses those itself).

    Everything else — prose, table cells, captions — is converted, including
    ordinals (``2nd`` -> ``২য়``).
    """
    if not text:
        return text

    # Citation dates are normalised to the machine form CS1 understands and
    # then hidden from the digit conversion.  Without this, ``|date=May 2019``
    # becomes ``|date=May ২০১৯`` and CS1 renders a red “তারিখ পরীক্ষা করুন”.
    try:
        from .citation_utils import (
            mask_citation_dates,
            normalize_citation_dates,
            restore_citation_dates,
        )
    except ImportError:  # ``bengali_utils`` loaded as a top-level module
        from citation_utils import (
            mask_citation_dates,
            normalize_citation_dates,
            restore_citation_dates,
        )
    text = normalize_citation_dates(text)
    text, citation_spans = mask_citation_dates(text)

    parts = _HTML_TAG_SPLIT.split(text)
    out = []
    for part in parts:
        if not part:
            continue
        if part.startswith('<') and part.endswith('>'):
            out.append(part)  # tag/attribute: untouched
        else:
            out.append(_convert_text_node(part))
    res = fix_template_parameter_digits(''.join(out))
    res = localize_month_names(res)
    res = restore_citation_dates(res, citation_spans)
    return repair_machine_identifiers(res)



def strip_technical_spans(text):
    """Blank out technical spans so a digit check only sees visible text.

    Used by rule validators: digits inside a URL or a file name are legal and
    must not be reported as "English digits remain".
    """
    if not text:
        return text

    parts = _HTML_TAG_SPLIT.split(text)
    out = []
    for part in parts:
        if not part:
            continue
        if part.startswith('<') and part.endswith('>'):
            out.append(' ')
        else:
            protected, _ = _protect_spans(part)
            out.append(_TOKEN_RE.sub(' ', protected))
    return ''.join(out)


# ---------------------------------------------------------------------------
# Units and sorting
# ---------------------------------------------------------------------------

def normalize_units(text):
    """
    Avoid raw Latin superscript ² and ³ (Rule 12).
    Convert km² -> বর্গকিমি, m² -> বর্গমি, etc.

    URLs are masked first so ``.../km2`` is not rewritten.
    """
    protected, placeholders = _protect_spans(text)
    replacements = [
        (r'\b(?:km|কিমি)[²2]\b', 'বর্গকিমি'),
        (r'\b(?:sq\s*km|sq\.?\s*km|square\s+kilometers?)\b', 'বর্গকিমি'),
        (r'\b(?:sq\s*mi|sq\.?\s*mi|square\s+miles?)\b', 'বর্গমাইল'),
        (r'\b(?:m|মি)[²2]\b', 'বর্গমি'),
        (r'\b(?:km|কিমি)[³3]\b', 'ঘনকিমি'),
        (r'\b(?:m|মি)[³3]\b', 'ঘনমি'),
        (r'কিমি²', 'বর্গকিমি'),
        (r'মি²', 'বর্গমি'),
        (r'কিমি³', 'ঘনকিমি'),
        (r'মি³', 'ঘনমি'),
    ]
    for pat, rep in replacements:
        protected = re.sub(pat, rep, protected, flags=re.IGNORECASE)
    return _restore_spans(protected, placeholders)


def fix_initial_khandatta(text):
    """
    Bangla words cannot start with ৎ (Rule 4).
    Replace initial ৎ with স/সু.
    """
    text = re.sub(r'(^|[\s\(\[\{])ৎসু', r'\1সু', text)
    text = re.sub(r'(^|[\s\(\[\{])ৎসা', r'\1সা', text)
    text = re.sub(r'(^|[\s\(\[\{])ৎসি', r'\1সি', text)
    text = re.sub(r'(^|[\s\(\[\{])ৎসে', r'\1সে', text)
    text = re.sub(r'(^|[\s\(\[\{])ৎসো', r'\1সো', text)
    text = re.sub(r'(^|[\s\(\[\{])ৎস', r'\1স', text)
    text = re.sub(r'(^|[\s\(\[\{])ৎ', r'\1স', text)
    return text


_BN_ORDER = "অআইঈউঊঋএঐওঔকখগঘঙচছজঝঞটঠডঢণতথদধনপফবভমযরলশষসহড়ঢ়য়ৎংঃঁ"
_BN_CHAR_RANK = {ch: i for i, ch in enumerate(_BN_ORDER)}


def bengali_sort_key(word: str):
    """
    Generate sort key for Bengali alphabetical order (Rule 3).
    অ-হ, ড়, ঢ়, য়, ৎ, ং, ঃ, ঁ
    """
    cleaned = re.sub(r'^[\[\'"]+|[\]\'"]+$', '', word).strip()
    return [_BN_CHAR_RANK.get(c, 1000 + ord(c)) for c in cleaned]


def to_bengali_text(text):
    """Apply common Bengali Wikipedia normalization rules."""
    text = replace_short_desc(text)
    text = remove_maintenance_templates(text)
    text = fix_r_reigned(text)
    text = normalize_nukta_chars(text)
    text = fix_initial_khandatta(text)
    text = normalize_units(text)
    text = to_bengali_digits_safe(text)
    text = fix_en_dash_years(text)
    return repair_machine_identifiers(text)
