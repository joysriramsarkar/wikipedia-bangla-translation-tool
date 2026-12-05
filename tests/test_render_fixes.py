# -*- coding: utf-8 -*-
"""স্ক্রিনশটে ধরা পড়া রেন্ডারিং ত্রুটির রিগ্রেশন টেস্ট।

মূল ঘটনা: অ্যালবামের তথ্যছকে ``{{Rating|4|5}}``-এর অঙ্ক বাংলা হয়ে গেলে
বাংলা উইকিপিডিয়ার ``#ifexpr`` “এক্সপ্রেশন ত্রুটি: অপরিচিত বিরামচিহ্ন অক্ষর
‘৪’” দেখায়। একইভাবে বড় হাতের এক্সটেনশনের ফাইলনাম (``…Volume 2.JPG``) এবং
``{{Allmusic|id=r120161}}``-এর মতো যন্ত্রপাঠ্য মানও নষ্ট হচ্ছিল।
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from common.bengali_utils import (  # noqa: E402
    normalize_spacing,
    repair_template_machine_digits,
    to_bengali_digits_safe,
)
from cx_postprocess.mt_translate import cleanup_bold_italics  # noqa: E402
from cx_postprocess.pipeline import fix_text  # noqa: E402


# ---------------------------------------------------------------------------
# Machine-read template arguments
# ---------------------------------------------------------------------------

def test_rating_template_keeps_ascii_digits():
    out = to_bengali_digits_safe("{{Rating|4|5}}")
    assert out == "{{Rating|4|5}}"


def test_rating_template_repairs_bengali_digits():
    assert repair_template_machine_digits("{{Rating|৪|৫}}") == "{{Rating|4|5}}"
    assert repair_template_machine_digits("{{মূল্যায়ন|৪|৫}}") == "{{মূল্যায়ন|4|5}}"


def test_birth_date_and_convert_args_keep_ascii():
    out = to_bengali_digits_safe(
        "{{birth date and age|1945|3|4}} {{convert|5|km}}"
    )
    assert "{{birth date and age|1945|3|4}}" in out
    assert "{{convert|5|km}}" in out


def test_machine_id_parameter_keeps_ascii():
    out = to_bengali_digits_safe("{{Allmusic|class=album|id=r120161}}")
    assert "id=r120161" in out


def test_visible_table_digits_still_become_bengali():
    out = to_bengali_digits_safe("| 4 || 5 ||")
    assert "| ৪ || ৫ ||" in out


def test_rating_inside_album_ratings_is_fixed():
    src = (
        "{{Album ratings\n"
        "| rev1 = [[Allmusic]]\n"
        "| rev1Score = {{Rating|4|5}}<ref>{{Allmusic|id=r120161}}</ref>\n"
        "}}\n"
    )
    out = fix_text(src)["fixed"]
    assert "{{Rating|4|5}}" in out
    assert "id=r120161" in out
    assert "{{Rating|৪|৫}}" not in out


# ---------------------------------------------------------------------------
# File names / infobox
# ---------------------------------------------------------------------------

def test_uppercase_media_extension_preserves_digits():
    out = to_bengali_digits_safe("| cover = The Best of Disney Volume 2.JPG")
    assert "Volume 2.JPG" in out
    assert "২.JPG" not in out


def test_empty_infobox_params_do_not_swallow_next_line():
    out = fix_text(
        "{{Infobox album\n"
        "| name = Album\n"
        "| alt =\n"
        "| released = 1978\n"
        "| recorded =\n"
        "| venue =\n"
        "}}\n"
    )["fixed"]
    assert "| alt = | released" not in out
    assert "| recorded = | venue" not in out
    assert out.count("\n") >= 5


# ---------------------------------------------------------------------------
# Spacing / headings / bold-italic
# ---------------------------------------------------------------------------

def test_mt_spacing_inside_quotes_brackets_and_tags_is_cleaned():
    src = (
        '#" [[When You Wish Upon a Star]] " '
        "('' [[Pinocchio]] '') – <small> [[Cliff Edwards]] </small>"
    )
    out = normalize_spacing(src)
    assert out.startswith('#"[[When You Wish Upon a Star]]"')
    assert "(''[[Pinocchio]]'')" in out
    assert "<small>[[Cliff Edwards]]</small>" in out


def test_track_listing_heading_normalized():
    out = fix_text("==Track listing==")["fixed"]
    assert "== ট্র্যাক তালিকা ==" in out
    out_alias = fix_text("==ঢাক তালিকা==")["fixed"]
    assert "== ট্র্যাক তালিকা ==" in out_alias


def test_six_apostrophe_bold_italic_is_balanced():
    out = cleanup_bold_italics("''''''The Best of Disney''' is an album")
    assert out.startswith("'''''The Best of Disney'''''")


# ---------------------------------------------------------------------------
# Dashboard preview / draft-save UI
# ---------------------------------------------------------------------------

def test_preview_uses_bengali_list_markers_and_red_links():
    html = open(
        os.path.join(ROOT, "public", "dashboard.html"), encoding="utf-8"
    ).read()
    assert "@counter-style bengali-num" in html
    assert ".wiki-preview-box ol" in html
    assert ".wiki-preview-box a.new" in html


def test_draft_save_has_visible_status_and_checks_api_response():
    html = open(
        os.path.join(ROOT, "public", "dashboard.html"), encoding="utf-8"
    ).read()
    assert "draft-save-status" in html
    assert "btn-save-draft" in html
    assert "res.ok && data.ok" in html
    assert "cacheLocalDraft" in html


def test_english_stub_templates_are_mapped_or_removed():
    out = fix_text(
        "{{childrens-album-stub}}\n{{disney-stub}}\n{{foo-stub}}\n"
    )["fixed"]
    assert "{{সঙ্গীত-অসম্পূর্ণ}}" in out
    assert "{{ডিজনি-অসম্পূর্ণ}}" in out
    assert "-stub" not in out


def test_google_translation_has_no_gemini_confirmation_warning():
    html = open(
        os.path.join(ROOT, "public", "dashboard.html"), encoding="utf-8"
    ).read()
    assert "confirm(" not in html
    assert "if (engine === 'google')" in html
    assert "engine = 'google';" in html
    assert "গুগল অনুবাদ" in html

