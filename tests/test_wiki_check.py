# -*- coding: utf-8 -*-
"""লাইভ উইকি যাচাই টুলের টেস্ট (নেটওয়ার্ক ছাড়া)।"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import scripts.wiki_check as wiki_check  # noqa: E402


def test_extract_templates_skips_magic_and_duplicates():
    text = ('{{Infobox person|name=X}} {{cite web|url=y}} '
            '{{Infobox person|name=Z}} {{DEFAULTSORT:Foo}} {{!}} {{#if:x|y}}')
    assert wiki_check.extract_templates(text) == ['Infobox person', 'cite web']


def test_extract_categories():
    text = '[[বিষয়শ্রেণী:গান]] [[Category:Songs|S]] [[বিষয়শ্রেণী:গান]]'
    assert wiki_check.extract_categories(text) == ['গান', 'Songs']


def test_extract_links_skips_files_and_namespaces():
    text = ('[[ঢাকা]] [[চিত্র:Photo.jpg|thumb]] [[বিষয়শ্রেণী:গান]] '
            '[[en:Delhi]] [[ঢাকা#ইতিহাস|ইতিহাস]] [[:বিষয়শ্রেণী:গান]]')
    assert wiki_check.extract_links(text) == ['ঢাকা']


def test_verify_page_reports_missing_and_redirect(monkeypatch):
    def fake_api(lang, params, timeout=20.0):
        titles = params['titles'].split('|')
        pages = {}
        redirects = []
        for index, title in enumerate(titles):
            if title == 'Template:তথ্যছক গান':
                pages[str(index)] = {'title': 'Template:তথ্যছক গান'}
            elif title == 'Template:অনুপস্থিত':
                pages[str(index)] = {'title': title, 'missing': ''}
            elif title == 'Template:পুরনো নাম':
                redirects.append({'from': title, 'to': 'Template:নতুন নাম'})
                pages[str(index)] = {'title': 'Template:নতুন নাম'}
            elif title.startswith('Category:'):
                pages[str(index)] = {'title': title, 'missing': ''}
            elif title == 'ঢাকা':
                pages[str(index)] = {'title': title}
            else:
                pages[str(index)] = {'title': title, 'missing': ''}
        return {'query': {'pages': pages, 'redirects': redirects}}

    monkeypatch.setattr(wiki_check, '_api', fake_api)

    text = ('{{তথ্যছক গান}} {{অনুপস্থিত}} {{পুরনো নাম}} '
            '[[বিষয়শ্রেণী:গান]] [[ঢাকা]] [[অনুপস্থিত নিবন্ধ]]')
    report = wiki_check.verify_page(text, lang='bn')

    assert report['ok'] is True
    assert report['summary']['templates'] == {
        'total': 3, 'existing': 2, 'missing': 1,
    }
    assert report['missing']['templates'] == ['অনুপস্থিত']
    assert report['missing']['categories'] == ['গান']
    assert report['missing']['links'] == ['অনুপস্থিত নিবন্ধ']
    assert report['templates'][2]['status'] == 'redirect'
