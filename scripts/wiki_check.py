# -*- coding: utf-8 -*-
"""বাংলা উইকিপিডিয়ার Live API দিয়ে উইকিটেক্সট যাচাই।

কী যাচাই হয়
------------
* ব্যবহৃত ``{{টেমপ্লেট}}`` বাংলা উইকিতে আছে কি না (রিডাইরেক্টসহ)
* ``[[বিষয়শ্রেণী:...]]`` / ``[[Category:...]]`` বিদ্যমান কি না
* অভ্যন্তরীণ ``[[লিংক]]`` বিদ্যমান, রিডাইরেক্ট, নাকি লাল লিংক

ব্যবহার::

    from scripts.wiki_check import verify_page
    report = verify_page(wikitext)          # bn.wikipedia.org
    report = verify_page(wikitext, lang='en')

নেটওয়ার্ক ছাড়া পরীক্ষার জন্য ``_api`` monkeypatch করা যায়।
"""
import json
import re
import urllib.parse
import urllib.request

API_URL = 'https://{lang}.wikipedia.org/w/api.php'
USER_AGENT = 'WikipediaTranslationToolkit/1.4.2 (bnwiki translation checker)'

#: যে নামস্থানগুলোর লিংক নিবন্ধের লাল লিংক হিসেবে গণ্য হয় না।
SKIP_NAMESPACES = {
    'file', 'image', 'media', 'category', 'template', 'wikipedia', 'help',
    'portal', 'module', 'special', 'mediawiki', 'draft', 'talk', 'user',
    'চিত্র', 'ফাইল', 'মিডিয়া', 'বিষয়শ্রেণী', 'বিষয়শ্রেণী', 'টেমপ্লেট',
    'উইকিপিডিয়া', 'উইকিপিডিয়া', 'সাহায্য', 'প্রবেশদ্বার', 'মডিউল',
    'বিশেষ', 'মিডিয়াউইকি', 'খসড়া', 'আলাপ', 'ব্যবহারকারী',
}

_TEMPLATE_RE = re.compile(r'\{\{\s*([^|}{]+?)\s*(?:\||\}\})')
_LINK_RE = re.compile(r'\[\[\s*([^\]|#]+?)\s*(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]')
_CATEGORY_RE = re.compile(
    r'\[\[\s*(?:Category|বিষয়শ্রেণী|বিষয়শ্রেণী)\s*:\s*([^\]|]+)',
    re.IGNORECASE,
)


def _api(lang: str, params: dict, timeout: float = 20.0) -> dict:
    """MediaWiki API-তে একটি GET অনুরোধ করে JSON ফেরত দেয়।"""
    query = urllib.parse.urlencode({'format': 'json', **params})
    request = urllib.request.Request(
        f'{API_URL.format(lang=lang)}?{query}',
        headers={'User-Agent': USER_AGENT},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode('utf-8'))


def extract_templates(text: str):
    """উইকিটেক্সট থেকে টেমপ্লেটের নামগুলো বের করে (ক্রম অনুসারে)।"""
    names = []
    for raw in _TEMPLATE_RE.findall(text or ''):
        name = raw.strip()
        if not name or name.startswith('{') or name.startswith('#'):
            continue
        if not re.search(r'[\w\u0980-\u09FF]', name):
            continue
        if name.lower().startswith(('subst:', 'safesubst:')):
            name = name.split(':', 1)[1].strip()
        if ':' in name:  # DEFAULTSORT:, magic words, parser functions
            continue
        if name and name not in names:
            names.append(name)
    return names


def extract_categories(text: str):
    """উইকিটেক্সট থেকে বিষয়শ্রেণীর নামগুলো বের করে।"""
    names = []
    for raw in _CATEGORY_RE.findall(text or ''):
        name = raw.strip()
        if name and name not in names:
            names.append(name)
    return names


def _is_article_link(title: str) -> bool:
    if not title or title.startswith(':'):
        return False
    if ':' in title:
        namespace = title.split(':', 1)[0].strip().lower()
        if namespace in SKIP_NAMESPACES:
            return False
        # আন্তঃউইকি / আন্তঃভাষা লিংক (en:Foo, wikt:bar) বাদ
        if re.fullmatch(r'[a-z\-]{2,12}', namespace):
            return False
    return True


def extract_links(text: str):
    """নিবন্ধের অভ্যন্তরীণ লিংকের শিরোনামগুলো বের করে।"""
    titles = []
    for raw in _LINK_RE.findall(text or ''):
        title = raw.strip().replace('_', ' ')
        if _is_article_link(title) and title not in titles:
            titles.append(title)
    return titles


def _query_status(lang: str, titles, prefix: str = '') -> dict:
    """একাধিক শিরোনামের অস্তিত্ব/রিডাইরেক্ট অবস্থা ফেরত দেয়।"""
    titles = list(dict.fromkeys(titles))
    result = {title: {'status': 'missing', 'resolved': title} for title in titles}
    if not titles:
        return result

    for start in range(0, len(titles), 50):
        batch = titles[start:start + 50]
        params = {
            'action': 'query',
            'prop': 'info',
            'redirects': '1',
            'titles': '|'.join(prefix + title for title in batch),
        }
        data = _api(lang, params)
        query = data.get('query', {})
        pages = query.get('pages', {})
        redirects = {
            item['from']: item['to'] for item in query.get('redirects', [])
        }
        normalised = {
            item['from']: item['to'] for item in query.get('normalized', [])
        }
        by_title = {page['title']: page for page in pages.values()}

        for original in batch:
            wanted = prefix + original
            resolved = normalised.get(wanted, wanted)
            if resolved in redirects:
                target = redirects[resolved]
                page = by_title.get(target)
                status = 'missing' if page and 'missing' in page else 'redirect'
                result[original] = {
                    'status': status,
                    'resolved': target[len(prefix):] if target.startswith(prefix) else target,
                }
                continue
            page = by_title.get(resolved)
            missing = page is None or 'missing' in page
            result[original] = {
                'status': 'missing' if missing else 'exists',
                'resolved': resolved[len(prefix):] if resolved.startswith(prefix) else resolved,
            }
    return result


def _collect(titles, statuses: dict):
    return [
        {
            'title': title,
            'status': statuses.get(title, {}).get('status', 'missing'),
            'resolved': statuses.get(title, {}).get('resolved', title),
        }
        for title in titles
    ]


def verify_page(text: str, lang: str = 'bn') -> dict:
    """উইকিটেক্সটে ব্যবহৃত টেমপ্লেট, বিষয়শ্রেণী ও লিংক যাচাই করে।

    Returns::

        {
          'ok': True,
          'lang': 'bn',
          'templates': [{'title': ..., 'status': 'exists|redirect|missing', ...}],
          'categories': [...],
          'links': [...],
          'summary': {'templates': {...}, ...},
          'missing': {'templates': [...], 'categories': [...], 'links': [...]},
        }
    """
    templates = extract_templates(text)
    categories = extract_categories(text)
    links = extract_links(text)

    template_status = _query_status(lang, templates, prefix='Template:')
    category_status = _query_status(lang, categories, prefix='Category:')
    link_status = _query_status(lang, links)

    report = {
        'ok': True,
        'lang': lang,
        'templates': _collect(templates, template_status),
        'categories': _collect(categories, category_status),
        'links': _collect(links, link_status),
    }
    report['missing'] = {
        key: [item['title'] for item in report[key] if item['status'] == 'missing']
        for key in ('templates', 'categories', 'links')
    }
    report['summary'] = {
        key: {
            'total': len(report[key]),
            'existing': sum(1 for item in report[key] if item['status'] != 'missing'),
            'missing': len(report['missing'][key]),
        }
        for key in ('templates', 'categories', 'links')
    }
    return report
