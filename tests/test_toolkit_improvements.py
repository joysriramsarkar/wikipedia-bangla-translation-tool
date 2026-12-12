# -*- coding: utf-8 -*-
"""ভার্জিন রিভার ও ব্রিজারটন অনুবাদ থেকে চিহ্নিত সমস্ত উন্নতির ইউনিট টেস্ট।"""

import io
import json
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from cx_postprocess.mt_translate import AI_SYSTEM_PROMPT, translate_wikitext_full
from cx_postprocess.pipeline import fix_text, translate_categories
from cx_postprocess.table_fix import fix_tables
from cx_postprocess.template_fix import (
    fix_english_possessives,
    fix_series_overview,
    fix_templates,
)
from wikipedia_translation_toolkit import WikipediaTranslator


def test_series_overview_released_params_converted_with_allreleased():
    src = (
        "{{ধারাবাহিকের সংক্ষিপ্ত বিবরণ\n"
        "| season1 = 1\n"
        "| link1 = ভার্জিন রিভার মৌসুম ১\n"
        "| episodes1 = ১০\n"
        "| released1 = {{Start date|2019|12|6}}\n"
        "| released5A = {{Start date|2023|9|7}}\n"
        "}}"
    )
    out = fix_series_overview(src)
    assert "| allreleased = y" in out
    assert "| released = y" in out
    assert "| start1 = {{Start date|2019|12|6}}" in out
    assert "| start5A = {{Start date|2023|9|7}}" in out
    assert "released1 =" not in out
    assert "released5A =" not in out


def test_series_overview_mixed_end_date_keeps_table_without_allreleased():
    src = (
        "{{Series overview\n"
        "| start1 = {{Start date|2020|1|1}}\n"
        "| end1 = {{End date|2020|3|1}}\n"
        "| released2 = {{Start date|2021|5|1}}\n"
        "}}"
    )
    out = fix_series_overview(src)
    assert "| start2 = {{Start date|2021|5|1}}" in out
    assert "| allreleased = y" not in out


def test_series_overview_repairs_bengali_digits_in_machine_params():
    src = (
        "{{ধারাবাহিকের সংক্ষিপ্ত বিবরণ\n"
        "| start১ = {{Start date|২০২০|১২|২৫}}\n"
        "| link৫A = #মৌসুম ৫\n"
        "| episodes৫A = ১০\n"
        "}}"
    )
    out = fix_series_overview(src)
    assert "| start1 = {{Start date|2020|12|25}}" in out
    assert "| link5A = #মৌসুম 5" in out
    assert "| episodes5A = ১০" in out


def test_citation_machine_fields_and_english_titles_stay_ascii():
    src = (
        "<ref>{{cite web |url=https://deadline.com/2026/03/story "
        "|title='Virgin River' EP Gives Prequel Update; Season 7 "
        "|work=Deadline Hollywood |date=2026-03-12}}</ref>\n"
        "<ref>{{cite episode |title=Diamond in the Rough |season=1 |number=1 |airdate=2020-12-25}}</ref>\n"
        "<ref>{{cite tweet |user=bridgerton |number=1482049708294037505 |title=Bridgerton Season 3}}</ref>\n"
        "<ref>{{cite web |title=ভার্জিন রিভার মৌসুম 7 |website=প্রথম আলো |date=2026-03-12}}</ref>"
    )
    out = fix_text(src)["fixed"]
    assert "Season 7" in out
    assert "|season=1 |number=1" in out
    assert "|number=1482049708294037505" in out
    assert "ভার্জিন রিভার মৌসুম ৭" in out


def test_multiple_image_episode_list_and_upright_digits_repaired():
    src = (
        "{{multiple image\n"
        "| perrow = ১/২/১\n"
        "| total_width = ৫০০\n"
        "| image1 = Bridgerton 2020.jpg\n"
        "| width1 = ৩০০\n"
        "}}\n"
        "{{Episode list |LineColor = ৪B০০৮২ |Season = ২}}\n"
        "[[File:Castle 2020.jpg|thumb|upright=১.১|ছবি 2020]]"
    )
    out = fix_text(src)["fixed"]
    assert "| perrow = 1/2/1" in out
    assert "| total_width = 500" in out
    assert "| image1 = Bridgerton 2020.jpg" in out
    assert "| width1 = 300" in out
    assert "|LineColor = 4B0082" in out
    assert "|upright=1.1|" in out
    assert "ছবি ২০২০" in out


def test_table_repairs_bengali_rowspan_colspan_and_broken_multiline_cells():
    src = (
        "{| class=\"wikitable\"\n"
        "! নাম !! ভূমিকা !! মৌসুম\n"
        "|-\n"
        "| ড্যাফনি ব্রিজেস\n"
        "প্রথম মৌসুমের প্রধান চরিত্র\n"
        "|| rowspan=\"২\" | মূল || ১\n"
        "|-\n"
        "| অ্যান্থনি || ২\n"
        "|}"
    )
    out = fix_tables(src)
    assert "ড্যাফনি ব্রিজেস প্রথম মৌসুমের প্রধান চরিত্র" in out
    assert 'rowspan="2"' in out
    assert 'rowspan="২"' not in out
    # rowspan="2" থাকার কারণে দ্বিতীয় সারিতে মাত্র ২টি সেল থাকলেও অযথা &nbsp; যোগ হবে না
    assert "&nbsp;" not in out


def test_table_keeps_templates_and_lists_intact_inside_cells():
    src = (
        "{| class=\"wikitable\"\n"
        "! মৌসুম !! তালিকা\n"
        "|-\n"
        "| ১ || {{plainlist|\n* ক\n* খ\n}}\n"
        "|}"
    )
    out = fix_tables(src)
    assert "* ক\n* খ" in out


def test_maintenance_templates_and_possessives_fixed():
    src = (
        "{{Use mdy dates|date=June 2024}}\n"
        "{{Update source|date=May 2024}}\n"
        "''ব্রিজারটন''{{'s}} জনপ্রিয়তা এবং [[ভার্জিন রিভার]]{{'}}s সাফল্য এবং Bridgerton{{'s}} বই।"
    )
    out = fix_text(src)["fixed"]
    assert "Use mdy dates" not in out
    assert "Update source" not in out
    assert "''ব্রিজারটন''-এর" in out
    assert "[[ভার্জিন রিভার]]-এর" in out
    assert "Bridgerton{{'s}}" in out


def test_translate_categories_offline_and_mocked_live(monkeypatch):
    src = "[[Category:American drama series]] [[বিষয়শ্রেণী:2020s television series]]"
    # offline dictionary
    out = translate_categories(src, category_map={"American drama series": "মার্কিন নাট্য ধারাবাহিক"})
    assert "[[বিষয়শ্রেণী:মার্কিন নাট্য ধারাবাহিক]]" in out

    # mocked MediaWiki langlinks API
    payload = {
        "query": {
            "pages": {
                "1": {
                    "title": "Category:2020s television series",
                    "langlinks": [{"lang": "bn", "*": "বিষয়শ্রেণী:২০২০-এর দশকের টেলিভিশন ধারাবাহিক"}],
                }
            }
        }
    }

    class _FakeResp:
        def __enter__(self):
            return io.BytesIO(json.dumps(payload).encode("utf-8"))

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(urllib.request, "urlopen", lambda req, timeout=15.0: _FakeResp())
    live_out = translate_categories(src, fetch_live=True)
    assert "[[বিষয়শ্রেণী:২০২০-এর দশকের টেলিভিশন ধারাবাহিক]]" in live_out


def test_mt_translate_preserves_extended_series_and_image_params():
    src = (
        "{{Series overview\n"
        "| released5A = {{Start date|2023|9|7}}\n"
        "| link5A = #Season 5\n"
        "| episodes5A = 10\n"
        "}}\n"
        "{{multiple image\n"
        "| perrow = 1/2/1\n"
        "| total_width = 500\n"
        "| image1 = Test.jpg\n"
        "}}"
    )
    out = translate_wikitext_full(src)
    assert "| allreleased = y" in out
    assert "| released = y" in out
    assert "| start5A = {{Start date|2023|9|7}}" in out
    assert "| link5A = #Season 5" in out
    assert "| episodes5A = ১০" in out
    assert "| perrow = 1/2/1" in out
    assert "| total_width = 500" in out
    assert "| image1 = Test.jpg" in out
    assert "মৌসুম" in AI_SYSTEM_PROMPT
    assert "দেবনাগরী" in AI_SYSTEM_PROMPT


def test_validate_rules_catches_english_categories_maint_params_and_devanagari():
    vt = WikipediaTranslator()

    r_cat = vt.validate_rules("[[বিষয়শ্রেণী:2020s American television series]]")
    assert not r_cat["valid"]
    assert not r_cat["rules"]["৮"]["ok"]

    r_maint = vt.validate_rules("{{Use mdy dates|date=June 2024}}\n{{Update source|date=May 2024}}")
    assert not r_maint["valid"]
    assert not r_maint["rules"]["১৩"]["ok"]

    r_deva = vt.validate_rules("এই চরিত্রের নাম আरामিন্টা।")
    assert not r_deva["valid"]
    assert not r_deva["devanagari_clean"]

    # বাংলা দাঁড়ি '।' কোনো দেবনাগরী ত্রুটি হিসেবে ধরা পড়বে না
    r_ok = vt.validate_rules("এটি সম্পূর্ণ প্রমিত বাংলা বাক্য।\n[[বিষয়শ্রেণী:টেলিভিশন ধারাবাহিক]]")
    assert r_ok["devanagari_clean"]
    assert r_ok["rules"]["৮"]["ok"]
    assert r_ok["rules"]["১৩"]["ok"]


def test_score_poem_style_and_duration_preserved():
    from common.wikitext_utils import analyze_wikitable  # noqa: F401

    src = (
        '<poem style="margin-left: 2em;">১৭৮৪ সালে প্রকাশিত</poem>\n'
        '<score sound="1">\n'
        '\\relative c\' { \\time 6/8 \\tempo 4. = 75 e4 g8 d4 f8 }\n'
        '</score>\n'
        '{{স্থিতিকাল|m=02|s=20}} এবং {{শুরুর তারিখ ও বয়স|1922}} এবং {{রঙের বাক্স|#000080}}।'
    )
    out = fix_text(src)["fixed"]
    assert '<poem style="margin-left: 2em;">' in out
    assert '\\time 6/8 \\tempo 4. = 75 e4 g8 d4 f8' in out
    assert '{{স্থিতিকাল|m=02|s=20}}' in out
    assert '{{শুরুর তারিখ ও বয়স|1922}}' in out
    assert '{{রঙের বাক্স|#000080}}' in out

    mt_out = translate_wikitext_full(
        '<score sound="1">\n\\time 3/4 e2. | d2 f4\n</score>\n১৮৩৮ সালের গান।'
    )
    assert '\\time 3/4 e2. | d2 f4' in mt_out


def test_worldscouting_colors_and_patterns_preserved_and_repaired():
    src = (
        "{{তথ্যছক বিশ্ব স্কাউটিং\n"
        "| gender1 = male\n"
        "| color_body1 = ৭A৭D৫০\n"
        "| pattern_body1 = shirt short sleeves\n"
        "| color_legs1 = 4E5643\n"
        "}}"
    )
    out = fix_text(src)["fixed"]
    assert "| color_body1 = 7A7D50" in out
    assert "| color_legs1 = 4E5643" in out

    mt_out = translate_wikitext_full(
        "{{Infobox WorldScouting\n"
        "| gender1 = male\n"
        "| color_body1 = 7A7D50\n"
        "| pattern_body1 = shirt short sleeves\n"
        "}}"
    )
    assert "| gender1 = male" in mt_out
    assert "| color_body1 = 7A7D50" in mt_out
    assert "| pattern_body1 = shirt short sleeves" in mt_out


def test_row_header_wikitable_passes_validator_and_table_fixer():
    from common.wikitext_utils import analyze_wikitable

    table = (
        '{| class="wikitable"\n'
        '|- style="text-align:center;"\n'
        '! প্রতীক\n'
        '| [[চিত্র:KMT.svg|50px]]\n'
        '| [[চিত্র:1KD.svg|50px]]\n'
        '|- style="text-align:center;"\n'
        '! ওলন্দাজ\n'
        '| ক\n'
        '| খ\n'
        '|}'
    )
    report = analyze_wikitable(table)
    assert report["issues"] == []
    assert report["header_cols"] == 3
    assert report["rows"] == 2

    fixed = fix_tables(table)
    assert "&nbsp;" not in fixed
    assert "50px" in fixed

    # সত্যিই একটি কোষ কম থাকলে সেটি ঠিকমতো &nbsp; দিয়ে পূরণ হবে
    short_row_table = (
        '{| class="wikitable"\n'
        '|-\n'
        '! প্রতীক\n'
        '| ক\n'
        '| খ\n'
        '|-\n'
        '! ওলন্দাজ\n'
        '| গ\n'
        '|}'
    )
    padded = fix_tables(short_row_table)
    assert "| &nbsp;" in padded
    assert analyze_wikitable(padded)["issues"] == []


def test_validate_rules_ignores_safe_score_duration_and_row_headers():
    vt = WikipediaTranslator()
    wikitext = (
        '{{তথ্যছক বিশ্ব স্কাউটিং\n'
        '| start_date = {{শুরুর তারিখ ও বয়স|1922}}\n'
        '| color_body1 = 7A7D50\n'
        '| length = {{স্থিতিকাল|m=02|s=20}}\n'
        '}}\n'
        '<poem style="margin-left: 2em;">১৭৪৪ সালে প্রকাশিত।</poem>\n'
        '<score sound="1">\n\\time 6/8 \\tempo 4. = 63 fis8 g a\n</score>\n'
        '{| class="wikitable"\n'
        '! প্রতীক\n| ১\n| ২\n'
        '|-\n'
        '! ওলন্দাজ\n| ক\n| খ\n'
        '|}\n'
        '<ref>{{cite tweet|user=test|number=1482049708294037505}}</ref>\n'
        '[[বিষয়শ্রেণী:স্কাউটিং]]'
    )
    report = vt.validate_rules(wikitext)
    assert report["valid"], f"অপ্রত্যাশিত ত্রুটি: {report['issues']}"
    assert report["rules"]["২"]["ok"]
    assert report["rules"]["৬"]["ok"]

