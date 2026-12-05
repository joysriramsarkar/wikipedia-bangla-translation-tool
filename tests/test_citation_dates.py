# -*- coding: utf-8 -*-
"""সূত্রের তারিখ ও ক্রমবাচক সংখ্যার টেস্ট।"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from common.bengali_utils import convert_ordinals, to_bengali_text  # noqa: E402
from common.citation_utils import (  # noqa: E402
    find_citation_date_issues,
    mask_citation_dates,
    normalize_citation_dates,
    normalize_date_value,
    restore_citation_dates,
)


# ---------------------------------------------------------------------------
# Date normalisation
# ---------------------------------------------------------------------------

def test_english_long_date_becomes_iso():
    assert normalize_date_value('14 February 2012') == '2012-02-14'
    assert normalize_date_value('February 14, 2012') == '2012-02-14'
    assert normalize_date_value('14 Feb 2012') == '2012-02-14'


def test_bengali_long_date_becomes_iso():
    assert normalize_date_value('১৪ ফেব্রুয়ারি ২০১২') == '2012-02-14'


def test_month_year_and_year():
    assert normalize_date_value('May 2019') == 'May 2019'
    assert normalize_date_value('মে ২০১৯') == 'May 2019'
    assert normalize_date_value('2019-05') == 'May 2019'
    assert normalize_date_value('2009') == '2009'


def test_invalid_date_is_left_alone():
    assert normalize_date_value('31 February 2012') == '31 February 2012'
    assert normalize_date_value('14/02/2012') == '14/02/2012'


def test_only_citation_templates_are_normalised():
    text = ('{{তথ্যছক চলচ্চিত্র|date=14 February 2012}} '
            '{{cite web|date=14 February 2012}}')
    out = normalize_citation_dates(text)
    assert '{{তথ্যছক চলচ্চিত্র|date=14 February 2012}}' in out
    assert '{{cite web|date=2012-02-14}}' in out


def test_bengali_citation_template_name_is_recognised():
    text = '{{ওয়েব উদ্ধৃতি|তারিখ=১৪ ফেব্রুয়ারি ২০১২}}'
    assert normalize_citation_dates(text) == '{{ওয়েব উদ্ধৃতি|তারিখ=2012-02-14}}'


def test_mask_and_restore_roundtrip():
    text = '{{cite web|date=May 2019}}'
    masked, spans = mask_citation_dates(text)
    assert 'May 2019' not in masked
    assert restore_citation_dates(masked, spans) == text


# ---------------------------------------------------------------------------
# Pipeline behaviour
# ---------------------------------------------------------------------------

def test_pipeline_keeps_citation_dates_machine_readable():
    text = '{{cite web|date=14 February 2012|access-date=5 December 2026}}'
    assert to_bengali_text(text) == (
        '{{cite web|date=2012-02-14|access-date=2026-12-05}}'
    )


def test_pipeline_keeps_month_year_ascii_inside_citation():
    text = '{{cite web|date=May 2019}}'
    assert to_bengali_text(text) == '{{cite web|date=May 2019}}'


def test_pipeline_localises_month_outside_citation():
    assert to_bengali_text('তিনি 14 February 2012-এ জন্মগ্রহণ করেন।') == (
        'তিনি ১৪ ফেব্রুয়ারি ২০১২-এ জন্মগ্রহণ করেন।'
    )
    assert to_bengali_text('{{তথ্যছক চলচ্চিত্র|date=14 February 2012}}') == (
        '{{তথ্যছক চলচ্চিত্র|date=১৪ ফেব্রুয়ারি ২০১২}}'
    )


# ---------------------------------------------------------------------------
# Issue reporting
# ---------------------------------------------------------------------------

def test_issue_report_flags_bengali_and_month_only_dates():
    text = ('{{cite web|date=১৪ ফেব্রুয়ারি ২০১২}}'
            '{{cite book|date=2019-05}}')
    issues = find_citation_date_issues(text)
    values = {item['value'] for item in issues}
    assert '১৪ ফেব্রুয়ারি ২০১২' in values
    assert '2019-05' in values
    assert all(item['suggestion'] for item in issues)


def test_issue_report_accepts_valid_english_date():
    assert find_citation_date_issues(
        '{{cite web|date=14 February 2012|access-date=2026-12-05}}'
    ) == []


# ---------------------------------------------------------------------------
# Ordinals
# ---------------------------------------------------------------------------

def test_ordinals_above_ten_use_tam():
    assert convert_ordinals('11th 12th 13th') == '১১তম ১২তম ১৩তম'
    assert convert_ordinals('20th 21st 22nd 23rd') == '২০তম ২১তম ২২তম ২৩তম'
    assert convert_ordinals('101st') == '১০১তম'
    assert convert_ordinals('2nd 4th 6th') == '২য় ৪র্থ ৬ষ্ঠ'
