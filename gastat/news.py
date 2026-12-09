"""GASTAT news (https://www.stats.gov.sa/ar/news): scraped daily, tagged against the platform's cards, kept in catalog/news.json.

The list is plain HTML (title, date, the lead text and the link of each item); the site shows the newest items only, so the store grows by one scrape a day and
keeps everything it has seen. An item is IN SCOPE when its title names one of the platform's cards (keywords below, Arabic text normalised); an item whose title
does not but whose lead does is logged as UNCERTAIN (`uncertain` in the store) and is not shown as in scope. Nothing here writes a word of its own: the lead is
GASTAT's own first sentence(s), verbatim, 40 to 60 words.

  python3 -I gastat/news.py            refresh the store (first run reads every page)
"""
import datetime as dt, html, json, pathlib, re, sys, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
STORE = ROOT / "catalog" / "news.json"
BASE = "https://www.stats.gov.sa/ar/news"
LEAD_MIN, LEAD_MAX = 40, 60

# card id -> phrases that name it (matched on normalised Arabic: hamza, ta marbuta and tashkeel folded)
CARD_KEYWORDS = {
    "cpi": ["الرقم القياسي لأسعار المستهلك", "أسعار المستهلك", "التضخم"],
    "ppi": ["الرقم القياسي لأسعار المنتجين", "أسعار المنتجين", "الرقم القياسي لأسعار الجملة", "أسعار الجملة"],
    "avgprices": ["متوسطات أسعار السلع", "متوسطات أسعار", "متوسط أسعار السلع"],
    "rei": ["الرقم القياسي لأسعار العقارات", "أسعار العقارات"],
    "gdp_flash": ["التقديرات السريعة للناتج", "التقدير السريع للناتج"],
    "gdp_na": ["الناتج المحلي الإجمالي", "الحسابات القومية", "الأنشطة الاقتصادية للناتج"],
    "ipi": ["الرقم القياسي للإنتاج الصناعي", "الإنتاج الصناعي"],
    "trade": ["التجارة الدولية في السلع", "الصادرات السلعية", "الميزان التجاري السلعي", "الصادرات غير البترولية", "الصادرات البترولية"],
    "fdi": ["الاستثمار الأجنبي المباشر"],
    "tis": ["التجارة الدولية في الخدمات", "صادرات الخدمات"],
    "wrt": ["تجارة الجملة والتجزئة"],
    "labor": ["سوق العمل", "معدل البطالة", "القوى العاملة"],
    "rbl": ["السجلات الإدارية لسوق العمل", "سوق العمل من السجلات"],
    "bci": ["ثقة الأعمال"],
    "cci": ["ثقة المستهلك"],
    "umrah": ["العمرة", "معتمر", "المعتمرين"],
    "tourism": ["منشآت السياحة", "المنشآت السياحية", "الإيواء السياحي", "إشغال الغرف", "مرافق الضيافة"],
}


def _norm(t):
    from gastat.grid import norm
    return norm(t)


def get(url, tries=4):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "gastat-data-monitor", "Accept-Language": "ar"})
            return urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "ignore")
        except Exception as e:  # noqa: BLE001
            last = e; time.sleep(2 ** i)
    raise RuntimeError(f"news page failed: {last}")


CARD = re.compile(r'<p class="card-title[^"]*">\s*(?P<title>.*?)\s*</p>\s*<p class="card-date[^"]*">\s*(?P<date>[\d٠-٩]{2}-[\d٠-٩]{2}-[\d٠-٩]{4})\s*</p>\s*'
                  r'<div class="card-text[^"]*">(?P<text>.*?)</div>.*?href="https://www\.stats\.gov\.sa/ar/w/news/(?P<id>\d+)"', re.S)


def _plain(h):
    h = re.sub(r"<br\s*/?>|</p>", " ", h)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def _digits(s):
    return re.sub(r"[٠-٩]", lambda m: str(ord(m.group()) - 0x660), s)


def parse_page(page):
    """Items of one list page: id, title, ISO date, url, the full lead text. Each item appears twice in the markup (a hidden copy); the first wins."""
    out, seen = [], set()
    for m in CARD.finditer(page):
        i = int(m.group("id"))
        if i in seen:
            continue
        seen.add(i)
        d, mth, y = _digits(m.group("date")).split("-")
        out.append(dict(id=i, title=_plain(m.group("title")), date=f"{y}-{mth}-{d}", url=f"https://www.stats.gov.sa/ar/w/news/{i}", text=_plain(m.group("text"))))
    return out


def lead_of(text):
    """GASTAT's first sentence(s), verbatim: whole sentences while the total stays within LEAD_MAX words and until it reaches LEAD_MIN; a first sentence longer
    than LEAD_MAX is cut at its last comma inside the limit (still GASTAT's own words, marked with an ellipsis)."""
    sents = [s.strip() for s in re.split(r"(?<=[\.؟!])\s+", text) if s.strip()]
    out, n = [], 0
    for s in sents:
        w = len(s.split())
        if not out and w > LEAD_MAX:
            words = s.split()[:LEAD_MAX]
            cut = " ".join(words)
            k = max(cut.rfind("،"), cut.rfind(","))
            return (cut[:k] if k > 20 else cut).rstrip("،, ") + " …"
        if n + w > LEAD_MAX:
            break
        out.append(s); n += w
        if n >= LEAD_MIN:
            break
    return " ".join(out)


def tag(item):
    """(cards named by the title, cards named only by the lead)."""
    t, lead = _norm(item["title"]), _norm(item.get("lead", ""))
    named, weak = [], []
    for cid, kws in CARD_KEYWORDS.items():
        ks = [_norm(k) for k in kws]
        if any(k in t for k in ks):
            named.append(cid)
        elif any(k in lead for k in ks):
            weak.append(cid)
    return named, weak


def refresh(pages=None, per_page=75):
    """Fetch the list (every page on the first run, page one afterwards), merge it into the store and retag everything."""
    store = json.loads(STORE.read_text(encoding="utf-8")) if STORE.exists() else {"items": []}
    items = {i["id"]: i for i in store["items"]}
    first_run = not items
    start = 1
    while True:
        batch = parse_page(get(f"{BASE}?delta={per_page}&start={start}"))
        if not batch:
            break
        for it in batch:
            old = items.get(it["id"])
            items[it["id"]] = dict(id=it["id"], title=it["title"], date=it["date"], url=it["url"], lead=lead_of(it["text"]))
        start += 1
        if not first_run or (pages and start > pages):
            break
        time.sleep(0.5)
    out = []
    for it in sorted(items.values(), key=lambda x: (x["date"], x["id"]), reverse=True):
        named, weak = tag(it)
        it = dict(it, cards=named, uncertain=weak)
        out.append(it)
    new = {"source": BASE, "count": len(out), "items": out}
    old = {k: v for k, v in store.items() if k != "refreshed_at"}
    if old != new:
        STORE.parent.mkdir(parents=True, exist_ok=True)
        STORE.write_text(json.dumps(dict(new, refreshed_at=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")), ensure_ascii=False, indent=1), encoding="utf-8")
    return len(out)


def load():
    return json.loads(STORE.read_text(encoding="utf-8"))["items"] if STORE.exists() else []


if __name__ == "__main__":
    print("news items:", refresh())


def web_data(groups):
    """(home block, news page data): the home block holds the latest three in-scope items; the page holds every stored item, in-scope first."""
    names = {c["id"]: c["name_ar"] for g in groups for c in g["cards"]}
    items = []
    for it in load():
        cards = [dict(id=c, name_ar=names[c]) for c in it.get("cards", []) if c in names]
        items.append(dict(id=it["id"], title=it["title"], date=it["date"], url=it["url"], lead=it["lead"], cards=cards, in_scope=bool(cards)))
    items.sort(key=lambda x: (x["date"], x["id"]), reverse=True)
    home = dict(title="أخبار الهيئة", items=[i for i in items if i["in_scope"]][:3], more="المزيد")
    page = dict(title="أخبار الهيئة العامة للإحصاء", source="https://www.stats.gov.sa/ar/news", count=len(items), in_scope=sum(1 for i in items if i["in_scope"]), items=items)
    return home, page
