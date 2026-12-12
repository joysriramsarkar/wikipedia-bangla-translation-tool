# -*- coding: utf-8 -*-
"""
Wikitext formatting and table utilities for Bengali Wikipedia
"""
import re

from .bengali_utils import to_bengali_digits


def fix_toc_limits(text):
    """Fix TOC limit syntax."""
    text = text.replace('{{TOC limit|3}}', '{{সূচিপত্র সীমিত|৩}}')
    return text


def clean_double_newlines(text):
    """Clean excessive newlines."""
    return re.sub(r'\n{3,}', '\n\n', text)


def add_defaultsort(bangla_title):
    """Generate DEFAULTSORT for Bengali title."""
    # Basic implementation
    return f'{{{{DEFAULTSORT:{bangla_title}}}}}'


def fix_table_pipes(text):
    """Fix table pipe formatting issues."""
    return text


def _split_cells(line, separator):
    """Split a table line on ``separator`` outside ``[[...]]`` and ``{{...}}``.

    ``[[The Godfather|দ্য গডফাদার]] || 1972`` must yield two cells, not three.
    """
    parts = []
    buffer = []
    link_depth = 0
    template_depth = 0
    i = 0
    length = len(line)

    while i < length:
        pair = line[i:i + 2]
        if pair == '[[':
            link_depth += 1
            buffer.append('[[')
            i += 2
            continue
        if pair == ']]':
            link_depth = max(0, link_depth - 1)
            buffer.append(']]')
            i += 2
            continue
        if pair == '{{':
            template_depth += 1
            buffer.append('{{')
            i += 2
            continue
        if pair == '}}':
            template_depth = max(0, template_depth - 1)
            buffer.append('}}')
            i += 2
            continue
        if link_depth == 0 and template_depth == 0 and line.startswith(separator, i):
            parts.append(''.join(buffer))
            buffer = []
            i += len(separator)
            continue
        buffer.append(line[i])
        i += 1

    parts.append(''.join(buffer))
    return parts


def _cell_span(cell: str) -> tuple[int, int]:
    """একটি ঘরের (colspan, rowspan) বের করে; ডিফল্ট (১, ১)।"""
    colspan = re.search(r'colspan\s*=\s*["\']?(\d+)', cell, re.IGNORECASE)
    rowspan = re.search(r'rowspan\s*=\s*["\']?(\d+)', cell, re.IGNORECASE)
    return (
        int(colspan.group(1)) if colspan else 1,
        int(rowspan.group(1)) if rowspan else 1,
    )


def analyze_wikitable(text):
    """Check wikitable structure (Rule 6: equal columns, no empty cells).

    Returns a dict::

        {
          'tables': 1,
          'rows': 2,
          'header_cols': 4,
          'issues': [
            {'type': 'column_count', 'line': 5, 'count': 3,
             'expected': 4, 'message': '...'},
            {'type': 'empty_cell', 'line': 7, 'column': 4, 'message': '...'},
          ],
        }

    ``rowspan``/``colspan`` মেনে কলাম গোনা হয়: আগের সারির rowspan যে ঘরগুলো
    দখল করে আছে সেগুলো এই সারির বৈধ ঘর হিসেবে ধরা হয়। ফলে রেপার্টরি
    টেবিলের মতো (যেখানে পরের সারিতে ইচ্ছাকৃতভাবে কম ঘর থাকে) সারণি আর
    ভুলভাবে “কলাম অসামঞ্জস্য” দেখায় না।
    """
    report = {'tables': 0, 'rows': 0, 'header_cols': None, 'issues': []}
    lines = text.splitlines()

    in_table = False
    header_cols = None
    seen_data_row = False
    current_row = None
    row_index = 0
    occupied: dict[int, int] = {}  # column -> শেষ যে row_index পর্যন্ত দখল

    def finish_row(row):
        nonlocal row_index, header_cols, seen_data_row
        if row is None:
            return
        if not row['has_data'] and not seen_data_row:
            # শীর্ষ কলাম-হেডার সারি (যেমন `! ক !! খ !! গ`); ডেটা সারি হিসেবে গোনা হয় না।
            width = sum(_cell_span(c)[0] for c in row['cells_data'])
            header_cols = max(header_cols or 0, width)
            report['header_cols'] = header_cols
            return

        seen_data_row = True
        report['rows'] += 1
        row_index += 1

        # আগের সারির rowspan এখনো যে কলামগুলো দখল করে আছে
        covered = {col for col, expiry in occupied.items() if expiry >= row_index}
        for col in [c for c, expiry in occupied.items() if expiry < row_index]:
            del occupied[col]

        column = 0
        for cell in row['cells_data']:
            while column in covered:
                column += 1
            colspan, rowspan = _cell_span(cell)
            for offset in range(colspan):
                covered.add(column + offset)
                if rowspan > 1:
                    occupied[column + offset] = row_index + rowspan - 1
            column += colspan

        if header_cols is None:
            # রো-হেডার বা হেডারবিহীন সারণির প্রথম সারি থেকেই মোট কলাম সংখ্যা ধরা হয়।
            header_cols = len(covered)
            report['header_cols'] = header_cols
        elif len(covered) != header_cols:
            report['issues'].append({
                'type': 'column_count',
                'line': row['line'],
                'count': len(covered),
                'expected': header_cols,
                'message': (f"সারিতে {to_bengali_digits(str(len(covered)))}টি ঘর, "
                            f"হেডারে {to_bengali_digits(str(header_cols))}টি "
                            f"— কলাম অসামঞ্জস্য"),
            })
        for column_number in row['empty']:
            report['issues'].append({
                'type': 'empty_cell',
                'line': row['line'],
                'column': column_number,
                'message': f"{to_bengali_digits(str(column_number))} নম্বর ঘরটি খালি — &nbsp; ব্যবহার করুন",
            })

    for number, raw in enumerate(lines, 1):
        line = raw.rstrip()

        if not in_table:
            if line.startswith('{|'):
                in_table = True
                report['tables'] += 1
                header_cols = None
                seen_data_row = False
                current_row = None
                row_index = 0
                occupied = {}
            continue

        if line.startswith('|}'):
            finish_row(current_row)
            current_row = None
            in_table = False
            continue

        if line.startswith('|-'):
            finish_row(current_row)
            current_row = None
            continue

        if line.startswith('|+'):
            continue  # table caption

        if line.startswith('!'):
            cells = _split_cells(line[1:], '!!')
            if current_row is None:
                current_row = {'line': number, 'cells_data': [], 'empty': [], 'has_data': False}
            current_row['cells_data'].extend(cells)
            continue

        if line.startswith('|'):
            cells = _split_cells(line[1:], '||')
            if current_row is None:
                current_row = {'line': number, 'cells_data': [], 'empty': [], 'has_data': True}
            else:
                current_row['has_data'] = True
            for cell in cells:
                if not cell.strip():
                    current_row['empty'].append(len(current_row['cells_data']) + 1)
                current_row['cells_data'].append(cell)
            continue

        # Continuation text of the previous cell: nothing to count.

    if in_table:  # unclosed table
        finish_row(current_row)
        report['issues'].append({
            'type': 'unclosed_table',
            'line': len(lines),
            'message': 'সারণি |} দিয়ে বন্ধ করা হয়নি',
        })

    return report
