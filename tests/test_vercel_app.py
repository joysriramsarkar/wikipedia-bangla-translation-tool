# -*- coding: utf-8 -*-
"""Vercel/WSGI এন্ট্রিপয়েন্টের টেস্ট (Flask test client, নেটওয়ার্ক ছাড়া)।"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app import app  # noqa: E402


def test_health():
    client = app.test_client()
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json()["ok"] is True


def test_validate_route():
    client = app.test_client()
    response = client.post("/validate", json={"text": "সাল 2020"})
    assert response.status_code == 200
    report = response.get_json()["report"]
    assert report["valid"] is False
    assert report["rules"]["২"]["ok"] is False


def test_fix_route_without_mt():
    client = app.test_client()
    response = client.post("/fix", json={"text": "[[Category:Films]]", "translate": False})
    assert response.status_code == 200
    assert response.get_json()["fixed"] == "[[বিষ" + "\u09df" + "শ্রেণী:Films]]"


def test_dashboard_served():
    client = app.test_client()
    response = client.get("/dashboard")
    assert response.status_code == 200
    assert b"<!DOCTYPE html>" in response.data


def test_preview_empty_is_ok():
    client = app.test_client()
    response = client.post("/preview", json={"text": ""})
    assert response.status_code == 200
    assert response.get_json()["ok"] is True


def test_translate_ai_requires_text_and_key():
    client = app.test_client()
    res1 = client.post("/translate_ai", json={"text": ""})
    assert res1.status_code == 400
    res2 = client.post("/translate_ai", json={"text": "Hello world", "api_key": ""})
    assert res2.status_code == 400


def test_translate_ai_success(monkeypatch):
    import app as app_module
    monkeypatch.setattr(app_module, "translate_paragraph_gemini", lambda *args, **kwargs: "ওহে বিশ্ব")
    client = app.test_client()
    res = client.post("/translate_ai", json={"text": "Hello world", "api_key": "dummy_key"})
    assert res.status_code == 200
    assert res.get_json()["ok"] is True
    assert res.get_json()["translated"] == "ওহে বিশ্ব"


def test_fix_tables_route_pads_short_rows():
    client = app.test_client()
    src = (
        '{| class="wikitable"\n'
        '! ক !! খ !! গ\n'
        '|-\n'
        '| ১\n'
        '| ২\n'
        '|}'
    )
    response = client.post("/fix_tables", json={"text": src})
    assert response.status_code == 200
    fixed = response.get_json()["fixed"]
    assert "| &nbsp;" in fixed


def test_autofix_route_fixes_table_and_dates():
    client = app.test_client()
    src = ('{| class="wikitable"\n! ক !! খ\n|-\n| ১\n|}\n'
           '<ref>{{cite web|date=October 21, ২০১৪}}</ref>')
    response = client.post("/autofix", json={"text": src})
    assert response.status_code == 200
    fixed = response.get_json()["fixed"]
    assert "| &nbsp;" in fixed
    assert "date=2014-10-21" in fixed


def test_verify_route(monkeypatch):
    import scripts.wiki_check as wiki_check

    monkeypatch.setattr(
        wiki_check, "verify_page",
        lambda text, lang="bn": {
            "ok": True, "lang": lang, "templates": [], "categories": [], "links": [],
            "missing": {"templates": [], "categories": [], "links": []},
            "summary": {
                "templates": {"total": 0, "existing": 0, "missing": 0},
                "categories": {"total": 0, "existing": 0, "missing": 0},
                "links": {"total": 0, "existing": 0, "missing": 0},
            },
        },
    )
    client = app.test_client()
    response = client.post("/verify", json={"text": "[[ঢাকা]]", "lang": "bn"})
    assert response.status_code == 200
    assert response.get_json()["report"]["ok"] is True

