# উইকিপিডিয়া অনুবাদ টুলকিট - ব্যবহারের নির্দেশনা

## ভূমিকা

এই টুলকিটে ৫টি ভাষার (চীনা, জাপানি, রুশ, জার্মান, ইংরেজি) উইকিপিডিয়া বিষয়বস্তু বাংলা উইকিপিডিয়ার নিয়ম অনুযায়ী অনুবাদ করার জন্য প্রয়োজনীয় টুলস রয়েছে।

## কাঠামোর ব্যাখ্যা

```
উইকিপিডিয়া অনুবাদ/
├── common/                    # সকল মডিউলের জন্য সাধারণ ইউটিলিটি
│   ├── bengali_utils.py      # বাংলা সংখ্যা, 'r.' → 'শাসনকাল:', ইউনিকোড নরমালাইজেশন
│   ├── citation_utils.py     # সূত্রের তারিখ CS1-নিরাপদ রূপে রূপান্তর ও যাচাই
│   ├── wikitext_utils.py     # উইকিটেক্সট ফরম্যাটিং
│   └── __init__.py
├── চীনা-বাংলা অনুবাদ/        # চীনা → বাংলা অনুবাদ টুলস
├── জাপানি-বাংলা অনুবাদ/      # জাপানি → বাংলা অনুবাদ টুলস
├── রুশ-বাংলা অনুবাদ/          # রুশ → বাংলা অনুবাদ টুলস
├── জার্মান-বাংলা অনুবাদ/      # জার্মান → বাংলা অনুবাদ টুলস
├── ইংরেজি-বাংলা অনুবাদ/      # ইংরেজি → বাংলা অনুবাদ টুলস
├── .agents/                   # AI agent rules ও skills
├── tests/                    # টেস্ট ফাইল
├── cli.py                    # CLI ইন্টারফেস
└── README.md                 # মূল README
```

## common/ এর ফাংশনসমূহ

### bengali_utils.py
- `to_bengali_digits(text)` - ইংরেজি সংখ্যা → বাংলা সংখ্যা (০-৯), সর্বত্র
- `to_bengali_digits_safe(text)` - শুধু দৃশ্যমান অঙ্ক বাংলা; URL, ফাইলনাম, টেমপ্লেট প্যারামিটার, coord, ISBN অক্ষত
- `strip_technical_spans(text)` - যাচাইয়ের আগে টেকনিক্যাল অংশ আড়াল করা
- `fix_r_reigned(text)` - `r. 1202` → `শাসনকাল: ১২০২`
- `normalize_nukta_chars(text)` - `য+়` → `য়`, `ড+়` → `ড়`, `ঢ+়` → `ঢ়`
- `replace_short_desc(text)` - `{{Short description}}` মুছে ফেলা
- `fix_en_dash_years(text)` - হাইফেন ঠিক করা
- `to_bengali_text(text)` - সকল নিয়ম একসাথে প্রয়োগ

### citation_utils.py
- `normalize_citation_dates(text)` - সূত্র টেমপ্লেটের তারিখ CS1-নিরাপদ রূপে (`2012-02-14`, `May 2019`) রূপান্তর
- `normalize_date_value(value)` - একক তারিখের মান স্বাভাবিককরণ (বাংলা/ইংরেজি মাসের নামসহ)
- `find_citation_date_issues(text)` - CS1-এ ভাঙা তারিখ শনাক্ত করে প্রস্তাবিত মান ফেরত দেয়
- `mask_citation_dates(text)` / `restore_citation_dates(text, spans)` - সংখ্যা রূপান্তরের সময় তারিখ অক্ষত রাখার হেল্পার

### scripts/wiki_check.py
- `verify_page(text, lang='bn')` - ব্যবহৃত টেমপ্লেট, বিষয়শ্রেণী ও লিংক লাইভ API দিয়ে যাচাই
- `extract_templates(text)`, `extract_categories(text)`, `extract_links(text)` - উইকিটেক্সট থেকে নাম বের করা
- `_query_status(lang, titles, prefix='')` - একাধিক শিরোনামের অস্তিত্ব/রিডাইরেক্ট অবস্থা

## ব্যবহার

### ১) সরাসরি ইম্পোর্ট করে ব্যবহার
```python
# জার্মান থেকে বাংলা - নাম প্রতিবর্ণীকরণ
import sys
sys.path.insert(0, r'জার্মান-বাংলা অনুবাদ')
from german_transliteration import transliterate_person_name

print(transliterate_person_name("Zimmermann"))  # সিমারমান
```

### ২) common ইউটিলিটি ব্যবহার
```python
from common import bengali_utils

text = "From 2010-2019, r. 1202"
print(bengali_utils.to_bengali_text(text))
# From ২০১০–২০১৯, শাসনকাল: ১২০২
```

### ৩) CLI ব্যবহার
```bash
# সিস্টেম তথ্য ও মডিউল স্থিতি
python cli.py info

# ভাষা মডিউল ব্যবহার করে অনুবাদ (নির্দিষ্ট সারণি/নিবন্ধের জন্য)
python cli.py german --input input.txt --output output.txt --table-only

# সাধারণ এমটি ইঞ্জিন (Machine Translation) ব্যবহার করে যেকোনো নিবন্ধ অনুবাদ
python cli.py english -i input.txt -o output.txt --engine mt

# Gemini AI অনুচ্ছেদ অনুবাদসহ অনুবাদ
python cli.py english -i input.txt -o output.txt --engine mt --ai

# অনূদিত খসড়া ফাইলের উইকিপিডিয়া নীতিমালা যাচাই
python cli.py check -i draft.txt

# টেমপ্লেট, বিষয়শ্রেণী ও লিংক লাইভ বাংলা উইকিপিডিয়ায় আছে কি না যাচাই
python cli.py verify -i draft.txt
python cli.py verify -i draft.txt --json
```

### ৪) ইউনিফাইড API
```python
from wikipedia_translation_toolkit import WikipediaTranslator

wt = WikipediaTranslator()

# ভাষা-নির্দিষ্ট ফাইল অনুবাদ পদ্ধতি
wt.translate_german('input.txt', 'output.txt')
wt.translate_chinese('input.txt', 'output.txt')
wt.translate_japanese('input.txt', 'output.txt')
wt.translate_russian('input.txt', 'output.txt')
wt.translate_english('input.txt', 'output.txt')

# সাধারণ এমটি ইঞ্জিন (engine='mt')
bn_text = wt.translate_text(wikitext, source_lang='russian', engine='mt')

# বাংলা উইকিপিডিয়ার ১৩টি নীতিমালা যাচাই
report = wt.validate_rules(bn_text)
print("নীতিমালা মেনেছে?", report['valid'])
```

## টেস্ট চালানো
```bash
python run_all_tests.py
# pytest না থাকলেও চলবে:
python run_all_tests.py --no-pytest
# অথবা (pytest ইনস্টল থাকলে)
python -m pytest tests/ -v
```

## মূল নীতিমালা (সংক্ষিপ্ত)

১. `{{Short description}}` মুছে ফেলতে হবে
২. সকল সংখ্যা বাংলা (`০-৯`) করতে হবে  
৩. বাংলা বর্ণানুক্রমে সাজাতে হবে (`অ-হ`)
৪. শব্দের শুরুতে 'ৎ' নিষিদ্ধ (ts/z → স)
৫. `r. YYYY` → `শাসনকাল: YYYY`
৬. সারণির কলাম সমতা রাখতে হবে
৭. প্রি-কম্পোজড ইউনিকোড বর্ণ ব্যবহার (`য়`, `ড়`, `ঢ়`)

বিস্তারিত জানতে দেখুন: `বাংলা_উইকিপিডিয়া_সম্পাদনা_নির্দেশিকা.md`
