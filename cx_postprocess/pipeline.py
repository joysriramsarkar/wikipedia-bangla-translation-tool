# -*- coding: utf-8 -*-
"""
CX পোস্ট-প্রসেসর পাইপলাইন: এক জায়গায় সব ফিক্স।

ক্রমটা ইচ্ছাকৃত:
1. template_fix (শিরোনাম/টেমপ্লেট নাম + templatestyles সাফাই)
2. translate_infobox (প্যারাম/লেবেল + ভেতরে সংখ্যা)
3. fix_tables (টেবিল গঠন; অ্যাট্রিবিউট সুরক্ষিত)
4. fix_currency (মুদ্রা নাম — চিহ্ন রাখা হয়)
5. fix_units_dates (billion/million, একক, মাস — শব্দ স্তর)
6. to_bengali_digits_safe (শেষে সব দৃশ্যমান অঙ্ক → ০-৯)

`fix_text()` সার্ভার + টেস্ট — দুটোই এটা ব্যবহার করে।
"""
from .bn_digits_safe import to_bengali_digits_safe
from .infobox_map import translate_infobox
from .table_fix import fix_tables
from .currency_fix import fix_currency
from .units_dates import fix_units_dates
from .template_fix import fix_templates
import re

from common.bengali_utils import fix_r_reigned, normalize_spacing


from .ref_healer import audit_citations, heal_named_references


NUKTA_MAP = {
    '\u09af\u09bc': '\u09df',  # য+় -> য়
    '\u09a1\u09bc': '\u09dc',  # ড+় -> ড়
    '\u09a2\u09bc': '\u09dd',  # ঢ+় -> ঢ়
}


def normalize_nukta(text: str) -> str:
    for decomp, precomp in NUKTA_MAP.items():
        text = text.replace(decomp, precomp)
    return text


_BN_DIGITS_TRANS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_CITE_START_RE = re.compile(r"\{\{\s*(?:cite(?=[\s_}|])|citation\b)", re.IGNORECASE)
_CITE_ASCII_PROSE_PARAM_RE = re.compile(
    r"(\|\s*(?:title|chapter|work|website|magazine|publisher|newspaper|journal)\s*=)([^|{}\n]+)",
    re.IGNORECASE,
)
_MACHINE_BN_DIGIT_PARAM_RE = re.compile(
    r"(\|\s*(?:LineColor\d*|perrow|total_width|width\d*|height\d*|upright|"
    r"gender\d*|color_body\d*|color_head\d*|color_legs\d*|"
    r"pattern_body\d*|pattern_head\d*|pattern_legs\d*|cover_size|imagesize\d*|image_size\d*|"
    r"season|number|series|episode|issue|volume|page|pages|id|quote-page|"
    r"link\d+[A-Za-z]*|start\d+[A-Za-z]*|end\d+[A-Za-z]*|"
    r"color\d+[A-Za-z]*|season\d+[A-Za-z]*|series\d+[A-Za-z]*)\s*=)([^|{}\]\n]+)",
    re.IGNORECASE,
)
_UPRIGHT_OR_SPAN_BN_RE = re.compile(
    r"(\b(?:upright|rowspan|colspan)\s*=\s*[\"']?)([০-৯]+(?:\.[০-৯]+)?)([\"']?)",
    re.IGNORECASE,
)


def repair_machine_digits_and_citations(text: str) -> str:
    """যন্ত্রপাঠ্য অ্যাট্রিবিউট ও সূত্রের ইংরেজি শিরোনামে ঢুকে পড়া বাংলা সংখ্যা ASCII-তে ফেরায়।"""
    s = _UPRIGHT_OR_SPAN_BN_RE.sub(
        lambda m: m.group(1) + m.group(2).translate(_BN_DIGITS_TRANS) + m.group(3),
        text,
    )
    s = _MACHINE_BN_DIGIT_PARAM_RE.sub(
        lambda m: m.group(1) + m.group(2).translate(_BN_DIGITS_TRANS),
        s,
    )

    out: list[str] = []
    i = 0
    n = len(s)
    while True:
        m = _CITE_START_RE.search(s, i)
        if not m:
            out.append(s[i:])
            break
        out.append(s[i:m.start()])
        depth = 0
        j = m.start()
        end = -1
        while j < n - 1:
            if s[j:j + 2] == "{{":
                depth += 1
                j += 2
            elif s[j:j + 2] == "}}":
                depth -= 1
                j += 2
                if depth == 0:
                    end = j
                    break
            else:
                j += 1
        if end == -1:
            out.append(s[m.start():])
            break
        block = s[m.start():end]

        def _fix_ascii_cite_field(fm: re.Match) -> str:
            val = fm.group(2)
            # কেবল ইংরেজি লাতিন শিরোনাম/উৎস (বাংলা বর্ণহীন) হলে অঙ্ক ASCII রাখা
            if re.search(r"[A-Za-z]{2,}", val) and not re.search(r"[\u0980-\u09E3\u09F0-\u09FF]", val):
                return fm.group(1) + val.translate(_BN_DIGITS_TRANS)
            return fm.group(0)

        out.append(_CITE_ASCII_PROSE_PARAM_RE.sub(_fix_ascii_cite_field, block))
        i = end
    return "".join(out)


def translate_categories(
    text: str,
    category_map: dict[str, str] | None = None,
    fetch_live: bool = False,
) -> str:
    """ইংরেজি বিষয়শ্রেণীর নাম প্রদত্ত অভিধান বা enwiki→bnwiki আন্তঃভাষা লিংক দিয়ে অনুবাদ করে।"""
    resolved_map: dict[str, str] = {}
    if category_map:
        for k, v in category_map.items():
            resolved_map[k.strip().replace("_", " ").lower()] = v.strip()

    cat_re = re.compile(r"\[\[\s*(?:Category|বিষয়শ্রেণী|বিষয়শ্রেণী)\s*:\s*([^\]|]+)((?:\|[^\]]*)?)\]\]", re.IGNORECASE)

    if fetch_live:
        import json
        import urllib.parse
        import urllib.request

        unknown = []
        for m in cat_re.finditer(text):
            name = m.group(1).strip().replace("_", " ")
            if re.search(r"[A-Za-z]", name) and name.lower() not in resolved_map:
                if name not in unknown:
                    unknown.append(name)

        for start in range(0, len(unknown), 50):
            batch = unknown[start:start + 50]
            params = urllib.parse.urlencode({
                "format": "json",
                "action": "query",
                "prop": "langlinks",
                "lllang": "bn",
                "redirects": "1",
                "titles": "|".join(f"Category:{name}" for name in batch),
            })
            req = urllib.request.Request(
                f"https://en.wikipedia.org/w/api.php?{params}",
                headers={"User-Agent": "WikipediaTranslationToolkit/1.4.2"},
            )
            try:
                with urllib.request.urlopen(req, timeout=15.0) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                pages = data.get("query", {}).get("pages", {}).values()
                for page in pages:
                    title = page.get("title", "")
                    ll = page.get("langlinks", [])
                    if title.startswith("Category:") and ll:
                        en_name = title[len("Category:"):].strip().replace("_", " ").lower()
                        bn_title = ll[0].get("*", "")
                        if ":" in bn_title:
                            bn_title = bn_title.split(":", 1)[1].strip()
                        if bn_title:
                            resolved_map[en_name] = bn_title
            except Exception:
                pass

    def _replace_cat(m: re.Match) -> str:
        raw_name = m.group(1).strip()
        suffix = m.group(2) or ""
        bn = resolved_map.get(raw_name.replace("_", " ").lower())
        if bn:
            return normalize_nukta(f"[[বিষয়শ্রেণী:{bn}{suffix}]]")
        if m.group(0).lower().startswith("[[category"):
            return normalize_nukta(f"[[বিষয়শ্রেণী:{raw_name}{suffix}]]")
        return normalize_nukta(m.group(0))

    return cat_re.sub(_replace_cat, text)


def fix_text(text: str, source_text: str = "") -> dict:
    from .template_fix import fix_english_possessives, fix_series_overview

    s = fix_templates(text)
    s = fix_series_overview(s)
    s = fix_english_possessives(s)
    s = re.sub(r'\[\[\s*Category\s*:', '[[বিষয়শ্রেণী:', s, flags=re.IGNORECASE)
    s, unknown = translate_infobox(s)
    s = fix_tables(s)
    s = fix_currency(s)
    s = fix_units_dates(s)
    # নিয়ম ৫: `r. 1995–2005` → `শাসনকাল: ১৯৯৫–২০০৫` (আগে পাইপলাইনে বাদ পড়েছিল)
    s = fix_r_reigned(s)
    s = to_bengali_digits_safe(s)
    s = repair_machine_digits_and_citations(s)
    s = normalize_spacing(s)
    s = normalize_nukta(s)

    healed_refs = []
    broken_refs = []
    if source_text:
        s, healed_refs, broken_refs = heal_named_references(s, source_text)

    citations = audit_citations(s, source_text)

    return {
        "fixed": s,
        "unknown_params": unknown,
        "healed_refs": healed_refs,
        "broken_refs": broken_refs,
        "citations": citations,
    }
