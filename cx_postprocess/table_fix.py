# -*- coding: utf-8 -*-
"""
উইকিটেবিল ফিক্স (ধাপ-৩)।

সমস্যা:
- `rowspan="2"`, `colspan="3"`, `width="25em"`-এর সংখ্যা বাংলায় বদলে গেলে
  টেবিল ভাঙে। এগুলো ল্যাটিন থাকতে হবে।
- CX থেকে আসা টেবিলে `|-` একই লাইনে আটকে থাকে (`| cell|-`),
  খালি ঘর থাকে (ডানে ভাঙা বাক্স হয়)।

কাজ:
1. টেবিল-অ্যাট্রিবিউট সুরক্ষা: rowspan/colspan/width/style/class-এর মান
   placeholder-এ সরিয়ে রাখা, শেষে ফেরত দেওয়া।
2. গঠন: `|-` পৃথক লাইনে আনা; সম্পূর্ণ খালি `||` ঘরে `&nbsp;` বসানো।
3. ঘরের দৃশ্যমান লেখায় সংখ্যা বাংলা করা (bn_digits_safe দিয়ে)।
"""
import re
from .bn_digits_safe import to_bengali_digits_safe

try:
    from common.wikitext_utils import _split_cells
except ImportError:  # pragma: no cover - package fallback
    from wikitext_utils import _split_cells

_BN_TO_EN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")

_TABLE_BN_ATTR_RE = re.compile(
    r'(\b(?:rowspan|colspan|width|height)\s*=\s*["\']?)([০-৯]+[^"\'\s|>]*)(["\']?)',
    re.IGNORECASE,
)


def _repair_table_attr_digits(text: str) -> str:
    """সারণির rowspan/colspan/width অ্যাট্রিবিউটে ঢুকে পড়া বাংলা অঙ্ক ASCII-তে ফেরায়।"""
    return _TABLE_BN_ATTR_RE.sub(
        lambda m: m.group(1) + m.group(2).translate(_BN_TO_EN_DIGITS) + m.group(3),
        text,
    )


def _join_broken_table_cells(block: str) -> str:
    """উইকিটেবিলের কোষের মাঝখানে অনাকাঙ্ক্ষিতভাবে ভেঙে যাওয়া একক লাইন জোড়া দেয়।"""
    lines = block.splitlines()
    out: list[str] = []
    template_depth = 0

    for line in lines:
        stripped = line.strip()
        prev = out[-1] if out else ""
        prev_s = prev.strip()

        can_join = (
            template_depth == 0
            and bool(out)
            and bool(stripped)
            and not stripped.startswith(("|", "!", "{", "}", "*", "#", ":", ";", "<", "=="))
            and prev_s.startswith(("|", "!"))
            and not prev_s.startswith(("{|", "|-", "|+", "|}"))
        )
        if can_join:
            out[-1] = prev.rstrip() + " " + stripped
        else:
            out.append(line)

        template_depth += line.count("{{") - line.count("}}")
        if template_depth < 0:
            template_depth = 0

    return "\n".join(out)


_ATTR_PATS = [
    r'rowspan\s*=\s*["\']?\d+["\']?',
    r'colspan\s*=\s*["\']?\d+["\']?',
    r'width\s*=\s*["\']?[\d%empx\.]+["\']?',
    r'style\s*=\s*"[^"]*"',
    r'class\s*=\s*"[^"]*"',
]


def _protect_attrs(block: str) -> tuple[str, list[str]]:
    saved: list[str] = []

    def _save(m: re.Match) -> str:
        saved.append(m.group(0))
        return f"__TBLATTR{len(saved) - 1}__"

    s = block
    for pat in _ATTR_PATS:
        s = re.sub(pat, _save, s)
    return s, saved


def _restore_attrs(block: str, saved: list[str]) -> str:
    from .bn_digits_safe import BN_DIGITS

    s = block
    for i in reversed(range(len(saved))):
        tag = f"__TBLATTR{i}__"
        # placeholder-এর অঙ্ক বাংলায় বদলে গিয়ে থাকলে দুটো রূপই ফেরাও
        s = s.replace(tag.translate(BN_DIGITS), saved[i]).replace(tag, saved[i])
    return s


def _cell_span(cell: str) -> tuple[int, int]:
    """একটি ঘরের (colspan, rowspan); ডিফল্ট (১, ১)।"""
    colspan = re.search(r'colspan\s*=\s*["\']?(\d+)', cell, re.IGNORECASE)
    rowspan = re.search(r'rowspan\s*=\s*["\']?(\d+)', cell, re.IGNORECASE)
    return (
        int(colspan.group(1)) if colspan else 1,
        int(rowspan.group(1)) if rowspan else 1,
    )


def balance_table_columns(block: str) -> str:
    """হেডারের তুলনায় কম ঘর থাকলে সারির শেষে ``&nbsp;`` ঘর যোগ করে।

    ``rowspan``/``colspan`` হিসাব করা হয় এবং শীর্ষ কলাম-হেডার ও বাম-পাশের
    রো-হেডার (``! হেডার`` + ``| ডেটা`` একই সারিতে) উভয় ধরনের সারণি সামলায়।
    """
    if not block:
        return block

    lines = block.split('\n')

    out: list[str] = []
    row_cells: list[str] = []
    row_has_data = False
    header_cols = 0
    seen_data = False
    occupied: dict[int, int] = {}
    row_index = 0

    def flush_row() -> None:
        nonlocal row_cells, row_has_data, header_cols, seen_data, row_index
        if not row_cells:
            row_has_data = False
            return
        if not row_has_data and not seen_data:
            w = sum(_cell_span(cell)[0] for cell in row_cells)
            header_cols = max(header_cols, w)
            row_cells = []
            row_has_data = False
            return

        seen_data = True
        row_index += 1
        covered = {col for col, expiry in occupied.items() if expiry >= row_index}
        for col in [c for c, expiry in occupied.items() if expiry < row_index]:
            del occupied[col]

        column = 0
        for cell in row_cells:
            while column in covered:
                column += 1
            colspan, rowspan = _cell_span(cell)
            for offset in range(colspan):
                covered.add(column + offset)
                if rowspan > 1:
                    occupied[column + offset] = row_index + rowspan - 1
            column += colspan

        if header_cols == 0:
            header_cols = len(covered)
        else:
            missing = header_cols - len(covered)
            if missing > 0:
                out.extend(['| &nbsp;'] * missing)
        row_cells = []
        row_has_data = False

    for line in lines:
        stripped = line.strip()
        if stripped.startswith('{|'):
            pass
        elif stripped.startswith('|-') or stripped.startswith('|}'):
            flush_row()
        elif stripped.startswith('|+'):
            pass
        elif stripped.startswith('!'):
            row_cells.extend(_split_cells(stripped[1:], '!!'))
        elif stripped.startswith('|'):
            row_has_data = True
            row_cells.extend(_split_cells(stripped[1:], '||'))
        out.append(line)

    flush_row()
    return '\n'.join(out)


def fix_table_block(block: str) -> str:
    """একটা `{| … |}` ব্লকের গঠন + সংখ্যা ঠিক করা।"""
    # 0. rowspan="২"/colspan="৩" আগে ASCII করা, এবং কোষের মাঝের ভাঙা লাইন জোড়া দেওয়া
    s = _repair_table_attr_digits(block)
    s = _join_broken_table_cells(s)
    # 1. `|-` পৃথক লাইনে (`| cell|-` → `| cell\n|-`), নাহলে সারি গোনা যায় না
    s = re.sub(r"[ \t]*\|-[ \t]*\n?", "|-\n", s)
    s = re.sub(r"(?<!\n)\|-\n", "\n|-\n", s)
    s = re.sub(r"(\|-)\n{2,}", r"\1\n", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    # 2. সারির ঘরসংখ্যা হেডারের সমান করা (colspan/rowspan থাকলে নয়)
    s = balance_table_columns(s)
    s, saved = _protect_attrs(s)
    # 3. সম্পূর্ণ খালি ঘর: `||` / `||\n` → `|| &nbsp;`
    s = re.sub(r"\|\|[ \t]*(\n|\|\-|$)", r"|| &nbsp; \1", s)
    s = re.sub(r"^\|[ \t]*$", "| &nbsp;", s, flags=re.MULTILINE)
    # 4. ঘরের দৃশ্যমান সংখ্যা বাংলা (অ্যাট্রিবিউট সুরক্ষিত আছে)
    s = to_bengali_digits_safe(s)
    s = _restore_attrs(s, saved)
    return s


_TABLE_RE = re.compile(r"\{\|.*?\|\}", re.DOTALL)


def fix_tables(text: str) -> str:
    """টেক্সটের সব `{| … |}` ব্লকে fix_table_block প্রয়োগ।"""
    return _TABLE_RE.sub(lambda m: fix_table_block(m.group(0)), text)
