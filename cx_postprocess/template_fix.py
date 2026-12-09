# -*- coding: utf-8 -*-
"""
টেমপ্লেট / শিরোনাম ফিক্স (প্রোটোটাইপ ধাপ-২ + ধাপ-৩)।

- `{{Reflist}}` → `{{সূত্র তালিকা}}`
- `== References ==` → `== তথ্যসূত্র ==`
- `== See also ==` → `== আরও দেখুন ==`
- `== External links ==` → `== বহিঃসংযোগ ==`
- `{{Short description|...}}` মুছে ফেলা
- `{{DEFAULTSORT:English 123}}` → মানের অঙ্ক বাংলা (নাম একই থাকে)
- CX-এর ভাঙা `templatestyles` অবশেষ সাফাই: বৈধ
  `<templatestyles src="…"/>` রাখা হয়, খালি `</> templatestyles`
  ধরনের ভাঙা লাইন মুছে ফেলা হয়।
"""
import re
from .bn_digits_safe import to_bengali_digits_safe

HEADING_MAP = {
    "References": "তথ্যসূত্র",
    "See also": "আরও দেখুন",
    "External links": "বহিঃসংযোগ",
    "Further reading": "আরও পড়ুন",
    "Track listing": "ট্র্যাক তালিকা",
    "Track Listing": "ট্র্যাক তালিকা",
    "Personnel": "কর্মী",
    "Charts": "চার্ট",
    "Certifications": "প্রত্যয়ন",
    "Release history": "মুক্তির ইতিহাস",
    "Reception": "প্রতিক্রিয়া",
    "Critical reception": "সমালোচনামূলক প্রতিক্রিয়া",
    "Background": "পটভূমি",
    "Composition": "সুরসংযোজন",
    "Accolades": "স্বীকৃতি",
    "Legacy": "উত্তরাধিকার",
}

#: মেশিন/এআই অনুবাদে ঘন ঘন দেখা যাওয়া ভুল শিরোনাম।
HEADING_ALIASES = {
    "ঢাক তালিকা": "ট্র্যাক তালিকা",
    "ট্রাক তালিকা": "ট্র্যাক তালিকা",
    "ট্র্যাকলিস্ট": "ট্র্যাক তালিকা",
}

#: ইংরেজি উইকিপিডিয়ার অসম্পূর্ণ (stub) টেমপ্লেট → বাংলা উইকিপিডিয়ার সমতুল্য।
#: সমতুল্য না থাকলে ইংরেজি stub টেমপ্লেটটি বাদ দেওয়া হয়, কারণ বাংলা
#: উইকিপিডিয়ায় সেটি ইংরেজি লেখা/লাল টেমপ্লেট হিসেবে দেখায়।
STUB_MAP = {
    "childrens-album-stub": "সঙ্গীত-অসম্পূর্ণ",
    "disney-stub": "ডিজনি-অসম্পূর্ণ",
}

ENGLISH_STUB_RE = re.compile(
    r"\{\{\s*(?:(?:Template|টেমপ্লেট)\s*:\s*)?"
    r"([A-Za-z][A-Za-z0-9 _-]*-stub)\s*\}\}\s*\n?",
    re.IGNORECASE,
)

SHORT_DESC = re.compile(
    r"\{\{\s*(?:(?:Template|টেমপ্লেট)\s*:\s*)?[Ss]hort description\s*(?:\|[^}]*)?\}\}\s*\n?",
    re.IGNORECASE,
)

# ইংরেজি উপভাষা ও রক্ষণাবেক্ষণ টেমপ্লেট বর্জন (যেমন Use British/Indian English, Use dmy dates, Update source ইত্যাদি)
ENGLISH_MAINT_TEMPLATES = re.compile(
    r"\{\{\s*(?:(?:Template|টেমপ্লেট)\s*:\s*)?"
    r"(?:Use\s+[^|}]*?(?:English|spelling|dates)|Engvar[A-Za-z]*"
    r"|Update\s+source|Use\s+(?:dmy|mdy)|force\s+cite\s+load"
    r"|[^|}]*?(?:ব্রিটিশ|আমেরিকান|ভারতীয়|অস্ট্রেলীয়)\s+ইংরেজি\s*(?:ব্যবহার)?)\s*"
    r"(?:\|[^}]*)?\}\}\s*\n?",
    re.IGNORECASE,
)

_BN_TO_ASCII_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_SERIES_OVERVIEW_HEADER_RE = re.compile(
    r"\{\{\s*(?:Series[_ ]overview|ধারাবাহিকের[_ ]সংক্ষিপ্ত[_ ]বিবরণ)(?=[\s|}])",
    re.IGNORECASE,
)
_ENGLISH_POSSESSIVE_RE = re.compile(
    r"([\u0980-\u09FF]['\"\])\}]{0,4})\s*\{\{\s*(?:'|&#39;|’)\s*(?:s\s*\}\}|\}\}\s*s)"
)


def fix_english_possessives(text: str) -> str:
    """বাংলা শব্দ/লিংকের পর ইংরেজি ``{{'s}}`` বা ``{{'}}s``-কে ``-এর`` করে।"""
    return _ENGLISH_POSSESSIVE_RE.sub(r"\1-এর", text)


def _find_matching_template_end(text: str, start: int) -> int:
    """``{{`` থেকে শুরু করে নেস্টেড ``{{...}}`` সহ সমাপনী ``}}``-এর পরের ইনডেক্স দেয়।"""
    depth = 0
    i = start
    n = len(text)
    while i < n - 1:
        two = text[i:i + 2]
        if two == "{{":
            depth += 1
            i += 2
            continue
        if two == "}}":
            depth -= 1
            i += 2
            if depth == 0:
                return i
            continue
        i += 1
    return -1


def fix_series_overview(text: str) -> str:
    """``Series overview`` / ``ধারাবাহিকের সংক্ষিপ্ত বিবরণ`` টেমপ্লেটের ফাঁকা সারি ত্রুটি সারায়।

    * ``releasedN`` / ``released5A`` → ``startN`` (যদি ``startN`` আগে থেকে না থাকে)
    * কেবল এক-দিনের মুক্তি (কোনো ``endN`` নেই) হলে ``allreleased = y`` ও ``released = y`` নিশ্চিত করে
    * ``linkN``/``startN``/``endN``/``colorN``/``seasonN``/``seriesN``-এর অঙ্ক ASCII রাখে
    """
    out: list[str] = []
    i = 0
    while True:
        m = _SERIES_OVERVIEW_HEADER_RE.search(text, i)
        if not m:
            out.append(text[i:])
            break
        out.append(text[i:m.start()])
        end = _find_matching_template_end(text, m.start())
        if end == -1:
            out.append(text[m.start():])
            break

        block = text[m.start():end]

        def _repair_suffix(match: re.Match) -> str:
            return match.group(1) + match.group(2).translate(_BN_TO_ASCII_DIGITS) + match.group(3)

        # প্যারামিটার নামের বাংলা সংখ্যা ঠিক করা (যেমন start১ → start1, released৫A → released5A)
        block = re.sub(
            r"(\|\s*(?:link|episodes|start|end|color|season|series|released))([০-৯]+[A-Za-z]*)(\s*=)",
            _repair_suffix,
            block,
        )

        # যন্ত্র-পাঠ্য প্যারামিটার মানের বাংলা সংখ্যা ASCII করা (episodes ছাড়া)
        def _repair_machine_val(match: re.Match) -> str:
            return match.group(1) + match.group(2).translate(_BN_TO_ASCII_DIGITS)

        block = re.sub(
            r"(\|\s*(?:link|start|end|color|season|series)\d+[A-Za-z]*\s*=)((?:[^\n{}|]|\{\{[^}]*\}\})+)",
            _repair_machine_val,
            block,
        )

        released_nums = re.findall(r"\|\s*released(\d+[A-Za-z]*)\s*=", block)
        if released_nums:
            existing_starts = set(re.findall(r"\|\s*start(\d+[A-Za-z]*)\s*=", block))
            has_end = bool(re.search(r"\|\s*end\d+[A-Za-z]*\s*=", block))

            def _rename_released(match: re.Match) -> str:
                suffix = match.group(2)
                if suffix in existing_starts:
                    return match.group(0)
                return f"{match.group(1)}start{suffix}{match.group(3)}"

            block = re.sub(r"(\|\s*)released(\d+[A-Za-z]*)(\s*=)", _rename_released, block)

            if not has_end:
                additions: list[str] = []
                if not re.search(r"\|\s*allreleased\s*=", block):
                    additions.append("| allreleased = y")
                if not re.search(r"\|\s*released\s*=", block):
                    additions.append("| released = y")
                if additions:
                    first_pipe = block.find("|")
                    if first_pipe != -1:
                        sep = "\n" if "\n" in block[:first_pipe + 2] or "\n" in block else " "
                        inject = sep.join(additions) + sep
                        block = block[:first_pipe] + inject + block[first_pipe:]

        out.append(block)
        i = end
    return "".join(out)


def fix_templates(text: str) -> str:
    s = text
    s = SHORT_DESC.sub("", s)
    s = ENGLISH_MAINT_TEMPLATES.sub("", s)

    def _stub(m: re.Match) -> str:
        name = m.group(1).strip().lower()
        bn_name = STUB_MAP.get(name)
        return f"{{{{{bn_name}}}}}\n" if bn_name else ""

    s = ENGLISH_STUB_RE.sub(_stub, s)
    s = re.sub(r"\{\{\s*(?:(?:Template|টেমপ্লেট)\s*:\s*)?[Rr]eflist\s*\}\}", "{{সূত্র তালিকা}}", s)

    # তথ্যবক্ত, তথ্যবক্স, তথ্যবাক্স, ইনফোবক্স পরিহার করে প্রমিত 'তথ্যছক'-এ রূপান্তর
    s = re.sub(r"\{\{\s*(?:[Ii]nfobox|তথ্যছক)\s+building\b", "{{তথ্যছক ভবন", s, flags=re.IGNORECASE)
    s = re.sub(r"\{\{\s*তথ্যবক্ত\s+ভবন\b", "{{তথ্যছক ভবন", s)
    s = re.sub(r"\{\{\s*(?:তথ্যবক্ত|তথ্যবক্স|তথ্যবাক্স|ইনফোবক্স)\b", "{{তথ্যছক", s)

    def _heading(m: re.Match) -> str:
        inner = m.group(1).strip()
        bn = (
            HEADING_MAP.get(inner)
            or HEADING_MAP.get(inner.title())
            or HEADING_ALIASES.get(inner)
            or HEADING_ALIASES.get(inner.title())
        )
        if bn is None:
            return m.group(0)
        return f"== {bn} =="

    s = re.sub(r"^==\s*(.+?)\s*==\s*$", _heading, s, flags=re.MULTILINE)

    def _defaultsort(m: re.Match) -> str:
        val = to_bengali_digits_safe(m.group(1))
        return "{{DEFAULTSORT:" + val + "}}"

    s = re.sub(r"\{\{\s*DEFAULTSORT\s*:\s*([^}]+)\}\}", _defaultsort, s)
    s = clean_templatestyles_remnants(s)
    return s


def clean_templatestyles_remnants(text: str) -> str:
    """CX-এর ভাঙা templatestyles অবশেষ সাফ করা।

    রাখা হয়: বৈধ `<templatestyles src="…"/>` ট্যাগ (স্টাইলিংয়ের জন্য দরকারি)।
    মোছা হয়: `</> templatestyles` ধরনের ভাঙা মার্কার, খালি
    `templatestyles` লাইন — এগুলো CX ভিজ্যুয়াল ভিউতে খালি ব্লক হিসেবে
    দেখা যায় (আপনার স্ক্রিনশটের নিচের দুটো খালি ব্লক)।
    """
    s = text
    # ভাঙা মার্কার: `</> templatestyles`, `<>templatestyles`, একা `templatestyles` লাইন
    # (লাইনসহ পরের newline-ও খাওয়া হয়, যাতে খালি `\n` না থাকে)
    s = re.sub(r"^[ \t]*</?>\s*templatestyles[ \t]*\n?", "", s, flags=re.MULTILINE)
    s = re.sub(r"^[ \t]*templatetstyles[ \t]*\n?", "", s, flags=re.MULTILINE)
    s = re.sub(r"^[ \t]*templatestyles[ \t]*\n?", "", s, flags=re.MULTILINE)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s
