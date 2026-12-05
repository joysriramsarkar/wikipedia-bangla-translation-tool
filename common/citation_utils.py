# -*- coding: utf-8 -*-
"""Citation (CS1) date normalisation for Bengali Wikipedia.

Why this module exists
----------------------
Bengali Wikipedia uses the same Module:Citation/CS1 as English Wikipedia.
CS1 only understands machine-readable dates::

    |date=2012-02-14        → renders “১৪ ফেব্রুয়ারি ২০১২”
    |date=May 2019          → renders “মে ২০১৯”
    |date=2009              → renders “২০০৯”

If the translation pipeline converts digits blindly, an English source date
becomes ``|date=১৪ February ২০১২`` and a Bengali date written directly stays
``|date=১৪ ফেব্রুয়ারি ২০১২`` — neither can be parsed by CS1, which then shows
a red “তারিখ পরীক্ষা করুন” error.  The pipeline therefore normalises every
date parameter inside a citation template to the canonical machine form
*before* the general Bengali digit conversion.  CS1 then localises the date
itself, so the reader still sees a fully Bengali date while no error is
emitted.
"""
import datetime
import re

try:  # package import (normal) / top-level import (toolkit fallback)
    from .bengali_utils import BN_TO_ASCII_DIGITS, normalize_nukta_chars
except ImportError:
    from bengali_utils import BN_TO_ASCII_DIGITS, normalize_nukta_chars

#: English month name → month number.
EN_MONTHS = {
    'january': 1, 'february': 2, 'march': 3, 'april': 4, 'may': 5,
    'june': 6, 'july': 7, 'august': 8, 'september': 9, 'october': 10,
    'november': 11, 'december': 12,
    'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'jun': 6, 'jul': 7,
    'aug': 8, 'sep': 9, 'sept': 9, 'oct': 10, 'nov': 11, 'dec': 12,
}

#: Bengali month name → month number.  Both the common spellings and the
#: ``ী``-ending variants are accepted.
BN_MONTHS = {
    'জানুয়ারি': 1, 'জানুয়ারি': 1, 'জানুয়ারী': 1, 'জানুয়ারী': 1,
    'ফেব্রুয়ারি': 2, 'ফেব্রুয়ারি': 2, 'ফেব্রুয়ারী': 2, 'ফেব্রুয়ারী': 2,
    'মার্চ': 3,
    'এপ্রিল': 4,
    'মে': 5,
    'জুন': 6,
    'জুলাই': 7,
    'আগস্ট': 8, 'আগষ্ট': 8,
    'সেপ্টেম্বর': 9, 'সেপ্টেম্বার': 9,
    'অক্টোবর': 10,
    'নভেম্বর': 11,
    'ডিসেম্বর': 12,
}

#: Month names used when a month-year value has to be rewritten.
EN_MONTH_NAMES = {
    1: 'January', 2: 'February', 3: 'March', 4: 'April', 5: 'May', 6: 'June',
    7: 'July', 8: 'August', 9: 'September', 10: 'October', 11: 'November',
    12: 'December',
}

#: Templates whose date parameters are parsed by Module:Citation/CS1.
CITATION_TEMPLATES = frozenset({
    'cite', 'citation', 'cite web', 'cite news', 'cite book', 'cite journal',
    'cite magazine', 'cite av media', 'cite video', 'cite episode',
    'cite report', 'cite thesis', 'cite encyclopedia', 'cite dictionary',
    'cite press release', 'cite conference', 'cite podcast', 'cite interview',
    'cite sign', 'cite speech', 'cite map', 'cite av media notes',
    # Bengali localisations used on bnwiki
    'উদ্ধৃতি', 'সাইটেশন', 'ওয়েব উদ্ধৃতি', 'ওয়েব উদ্ধৃতি', 'সংবাদ উদ্ধৃতি',
    'বই উদ্ধৃতি', 'সাময়িকী উদ্ধৃতি', 'সাময়িকী উদ্ধৃতি', 'জার্নাল উদ্ধৃতি',
    'ম্যাগাজিন উদ্ধৃতি', 'ভিডিও উদ্ধৃতি',
})

#: Date parameter names (English + Bengali) understood by CS1.
_DATE_PARAM = (
    r'date|access-?date|accessdate|archive-?date|archivedate|'
    r'publication-?date|publicationdate|lay-?date|laydate|'
    r'air-?date|airdate|orig-?date|origdate|'
    r'তারিখ|সংগ্রহের[- ]?তারিখ|সংগ্রহেরতারিখ|'
    r'আর্কাইভের[- ]?তারিখ|আর্কাইভেরতারিখ|'
    r'প্রকাশের[- ]?তারিখ|প্রকাশনার[- ]?তারিখ|মূল[- ]?তারিখ'
)

_DATE_PARAM_RE = re.compile(
    r'(\|\s*(?:' + _DATE_PARAM + r')\s*=\s*)([^|}\n]*)',
    re.IGNORECASE,
)

_ISO_FULL = re.compile(r'^(\d{4})-(\d{1,2})-(\d{1,2})$')
_ISO_MONTH = re.compile(r'^(\d{4})-(\d{1,2})$')
_D_M_Y = re.compile(r'^(\d{1,2})\s+([^\s\d]+?)\.?,?\s+(\d{4})$')
_M_D_Y = re.compile(r'^([^\s\d]+?)\.?\s+(\d{1,2}),?\s+(\d{4})$')
_M_Y = re.compile(r'^([^\s\d]+?)\.?\s+(\d{4})$')
_YEAR = re.compile(r'^\d{4}$')


def _month_number(name: str):
    """Return the month number for an English or Bengali month name."""
    cleaned = normalize_nukta_chars(name).strip().rstrip('.').lower()
    if cleaned in EN_MONTHS:
        return EN_MONTHS[cleaned]
    return BN_MONTHS.get(normalize_nukta_chars(name).strip())


def _iso_or_none(year: int, month: int, day: int):
    try:
        datetime.date(year, month, day)
    except ValueError:
        return None
    return f'{year:04d}-{month:02d}-{day:02d}'


def normalize_date_value(value: str):
    """Return a CS1-safe form of *value* (or the original if unrecognised).

    Canonical outputs:

    * full date → ``YYYY-MM-DD``
    * month + year → ``Month YYYY`` (CS1 localises the month name)
    * year only → unchanged
    """
    raw = (value or '').strip()
    if not raw or any(ch in raw for ch in '{}<>'):
        return raw

    # Bengali month names must be normalised before the lookup, while the
    # digits have to become ASCII for the numeric patterns below.
    normalised = normalize_nukta_chars(raw).translate(BN_TO_ASCII_DIGITS)

    match = _ISO_FULL.match(normalised)
    if match:
        year, month, day = (int(part) for part in match.groups())
        return _iso_or_none(year, month, day) or raw

    match = _D_M_Y.match(normalised)
    if match:
        day, month_name, year = match.groups()
        month = _month_number(month_name)
        if month:
            return _iso_or_none(int(year), month, int(day)) or raw

    match = _M_D_Y.match(normalised)
    if match:
        month_name, day, year = match.groups()
        month = _month_number(month_name)
        if month:
            return _iso_or_none(int(year), month, int(day)) or raw

    match = _M_Y.match(normalised)
    if match:
        month_name, year = match.groups()
        month = _month_number(month_name)
        if month:
            return f'{EN_MONTH_NAMES[month]} {year}'

    # ``2019-05`` is rejected by CS1 (“তারিখ পরীক্ষা করুন”); convert it to
    # the month-year form that CS1 does understand.
    match = _ISO_MONTH.match(normalised)
    if match:
        year, month = (int(part) for part in match.groups())
        if 1 <= month <= 12:
            return f'{EN_MONTH_NAMES[month]} {year:04d}'

    if _YEAR.match(normalised):
        return normalised

    return raw


def _iter_citation_date_params(text: str):
    """Yield ``(start, end, param, value)`` for dates inside citation templates."""
    # Local import prevents a circular import at module load time.
    try:
        from .bengali_utils import _template_spans
    except ImportError:
        from bengali_utils import _template_spans

    for start, end, name in _template_spans(text):
        if (name not in CITATION_TEMPLATES
                and not name.startswith('cite ')
                and 'উদ্ধৃত' not in name):
            continue
        segment = text[start:end]
        for match in _DATE_PARAM_RE.finditer(segment):
            yield (start + match.start(2), start + match.end(2),
                   match.group(1).strip(), match.group(2))


def normalize_citation_dates(text: str) -> str:
    """Normalise every citation date parameter to a CS1-safe form."""
    if not text or '{{' not in text:
        return text

    replacements = []
    for start, end, _param, value in _iter_citation_date_params(text):
        new_value = normalize_date_value(value)
        if new_value != value:
            replacements.append((start, end, new_value))

    # Nested templates make the outer scan see the inner date as well; drop
    # duplicate ranges so a value is never replaced twice with stale offsets.
    replacements = list(dict.fromkeys(replacements))

    # Apply from the end so earlier offsets stay valid.
    for start, end, new_value in sorted(replacements, reverse=True):
        text = text[:start] + new_value + text[end:]
    return text


def _letter_token(index: int) -> str:
    """Return a digit-free placeholder token for the *index*-th date value."""
    letters = ''
    index += 1
    while index:
        index, remainder = divmod(index - 1, 26)
        letters = chr(ord('A') + remainder) + letters
    return f'\x00BNCIT{letters}\x00'


def mask_citation_dates(text: str):
    """Replace citation date values with opaque tokens.

    The general Bengali digit conversion must not touch ``|date=May 2019`` or
    ``|date=2009`` (CS1 needs ASCII); masking gives that protection without
    affecting ``|date=`` parameters of infoboxes, which are visible prose and
    do need Bengali digits.

    Returns ``(masked_text, [(token, original_value), ...])``.
    """
    if not text or '{{' not in text:
        return text, []

    replacements = []
    for start, end, _param, value in _iter_citation_date_params(text):
        if not value.strip():
            continue
        replacements.append((start, end, value))

    replacements = list(dict.fromkeys(replacements))

    placeholders = []
    for index, (start, end, value) in enumerate(sorted(replacements, reverse=True)):
        token = _letter_token(index)
        placeholders.append((token, value))
        text = text[:start] + token + text[end:]
    return text, placeholders


def restore_citation_dates(text: str, placeholders) -> str:
    """Undo :func:`mask_citation_dates`."""
    for token, original in placeholders:
        text = text.replace(token, original)
    return text


def find_citation_date_issues(text: str):
    """Return citation dates that CS1 cannot parse.

    A plain English long date (``14 February 2012``) is valid for CS1 and is
    not reported; only genuinely broken values (Bengali digits, mixed digits,
    ``YYYY-MM``) are returned.  Each item has ``param``, ``value`` and
    ``suggestion`` keys.
    """
    issues = []
    seen = set()
    for _start, _end, param, value in _iter_citation_date_params(text):
        raw = value.strip()
        if not raw:
            continue
        key = (param, raw)
        if key in seen:
            continue
        seen.add(key)
        suggestion = normalize_date_value(raw)
        has_bengali_digit = any('\u09E6' <= ch <= '\u09EF' for ch in raw)
        month_only_iso = bool(_ISO_MONTH.match(raw.strip()))
        unsupported_numeric = bool(re.match(r'^\d{1,2}[/.]\d{1,2}[/.]\d{2,4}$', raw))
        if has_bengali_digit or month_only_iso or unsupported_numeric:
            issues.append({
                'param': param,
                'value': raw,
                'suggestion': suggestion,
            })
    return issues

