"""Round 10, step 2: the sector story pages. One JSON file per sector (web/data/sectors/<id>.json), an index for the search box (index.json) and one Excel workbook per sector.

Everything is read from catalog/series/*.parquet (the stored GASTAT tables) through catalog/sector_map.json (which label belongs to which sector, step 1).
Sentences are templates filled with numbers only: no model, no opinion. Every number in a sentence carries a `refs` entry (dataset id, sheet, series label, period, source cell),
so tests/test_sectors.py can recompute it from the stored table. A figure we compute (a share, a change between two published values) is marked `computed`.

    python3 -I gastat/sector_story.py            builds web/data/sectors/*
"""
import collections, datetime as dt, json, os, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path(os.environ.get("GASTAT_OUT") or ROOT)           # same switch as webdata.py: the release test regenerates into a temp folder
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from gastat import seriesio, sectors as S                    # noqa: E402
from gastat.insights import ordinal                          # noqa: E402
from gastat.grid import norm                                 # noqa: E402

WEB = OUT / "web" / "data" / "sectors"
BOOKS = OUT / "catalog" / "sector_workbooks"      # the Excel files live beside the other catalog exports (the website keeps to its size budget) and are linked from the page
RAW = "https://raw.githubusercontent.com/Atteq96Two/gastat-data-monitor/main/catalog/sector_workbooks/"
SERIES = OUT / "catalog" / "series"
SECTION_ORDER = ["what", "size", "production", "prices", "trade", "employment", "where", "confidence"]
SECTION_TITLE = dict(what="ما هو القطاع", size="الحجم", production="الإنتاج", prices="الأسعار", trade="التجارة", employment="التوظيف", where="أين", confidence="الثقة")
MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
QN = ["الأول", "الثاني", "الثالث", "الرابع"]
RANK = {"exact": 0, "sub_activity": 1, "part_of_broader_group": 2}
MATCH_AR = {"exact": "مطابق", "sub_activity": "جزء من القطاع", "part_of_broader_group": "ضمن مجموعة أوسع"}
REGION_NOTE = "المنطقة الإدارية كما تنشرها الهيئة؛ لا تذكر الهيئة في منهجيتها هل المقصود موقع تسجيل المنشأة أم موقع العمل."
NA_TEXT = "لا تنشره الهيئة لهذا القطاع"
GDP = dict(level="gdp-national-accounts_1-9", cur_growth="gdp-national-accounts_1-10", real_growth="gdp-national-accounts_2-23", real_level="gdp-national-accounts_2-22")


# ------------------------------------------------------------------ small helpers
def clean_label(s):
    s = re.sub(r"\s*\(R\d+C\d+\)\s*$", "", str(s or "")).replace("ـ", "").replace("‏", "").replace("‎", "")
    return re.sub(r"\s+", " ", s).strip()


def plabel(p):
    m = re.fullmatch(r"(\d{4})-(\d{2})", p)
    if m:
        return f"{MONTHS[int(m[2]) - 1]} {m[1]}"
    m = re.fullmatch(r"(\d{4})-Q(\d)", p)
    if m:
        return f"الربع {QN[int(m[2]) - 1]} {m[1]}"
    return p


def prev_year(p):
    m = re.fullmatch(r"(\d{4})(.*)", p)
    return f"{int(m[1]) - 1}{m[2]}" if m else None


def prev_period(p):
    o = ordinal(p)
    if not o:
        return None
    n, _, kind = o
    if kind == "month":
        n -= 1
        return f"{n // 12}-{n % 12 + 1:02d}"
    if kind == "quarter":
        n -= 1
        return f"{n // 4}-Q{n % 4 + 1}"
    return str(n - 1)


def kind_of(p):
    o = ordinal(p)
    return o[2] if o else None


def num(v, d=0):
    return f"{v:,.{d}f}"


def verb(v, eps=0.05):
    return "ارتفع" if v > eps else "انخفض" if v < -eps else "استقر"


def mverb(v, eps=0.05):
    return "ارتفاعاً" if v > eps else "انخفاضاً" if v < -eps else "دون تغيّر يذكر"


class Store:
    """The stored GASTAT tables and the label map."""
    def __init__(self):
        self.tables = {}
        m = json.loads((ROOT / "catalog" / "sector_map.json").read_text(encoding="utf-8"))
        self.idx = {}
        for e in m["labels"]:
            for x in e.get("matches", []):
                self.idx.setdefault((e["family"], self._k(e["label"])), {})[x["sector"]] = (x["match_type"], x["basis"])
        cat = json.loads((OUT / "catalog" / "catalog.json").read_text(encoding="utf-8"))
        self.meta = {d["dataset_id"]: d for d in cat["datasets"]}
        self.sectors = json.loads((ROOT / "catalog" / "sectors.json").read_text(encoding="utf-8"))["sectors"]

    @staticmethod
    def _k(l):
        return clean_label(l)

    def table(self, ds):
        if ds not in self.tables:
            p = SERIES / f"{ds}.parquet"
            self.tables[ds] = seriesio.read(p) if p.exists() else None
        return self.tables[ds]

    def fam(self, ds):
        return re.sub(r"_[\d\-A-Za-z]+$", "", ds)

    def match(self, ds, row, sid):
        """(match_type, basis) when the row label of a table belongs to the sector."""
        return self.idx.get((self.fam(ds), self._k(row)), {}).get(sid)

    def rows(self, ds, sid, col=None, measure=None, types=("exact", "sub_activity", "part_of_broader_group")):
        """Series of a table whose row label belongs to the sector. col: predicate on the column part of the label."""
        t = self.table(ds)
        out = []
        if not t:
            return out
        for i, s in enumerate(t["series"]):
            parts = [p.strip() for p in s["label"].split(" | ")]
            row, c = parts[0], (parts[1] if len(parts) > 1 else "")
            if measure and s["measure"] != measure:
                continue
            if col and not col(clean_label(c)):
                continue
            mt = self.match(ds, row, sid)
            if not mt or mt[0] not in types:
                continue
            pts = [(p, v, cell) for p, v, cell in zip(t["periods"], s["values"], s["cells"]) if v is not None]
            if not pts:
                continue
            out.append(dict(ds=ds, i=i, row=clean_label(row), col=clean_label(c), unit=s["unit"], measure=s["measure"], base=s["base"], mt=mt[0], basis=mt[1], pts=pts, sheet=t["sheet"], raw=s["label"]))
        return out

    def row_series(self, ds, row_clean, col=None, measure=None):
        """A series of a table by its exact (cleaned) row label."""
        t = self.table(ds)
        if not t:
            return None
        best = None
        for i, s in enumerate(t["series"]):
            parts = [p.strip() for p in s["label"].split(" | ")]
            if clean_label(parts[0]) != row_clean:
                continue
            c = clean_label(parts[1]) if len(parts) > 1 else ""
            if measure and s["measure"] != measure:
                continue
            if col and not col(c):
                continue
            pts = [(p, v, cell) for p, v, cell in zip(t["periods"], s["values"], s["cells"]) if v is not None]
            if pts and (best is None or len(pts) > len(best["pts"])):
                best = dict(ds=ds, i=i, row=row_clean, col=c, unit=s["unit"], measure=s["measure"], base=s["base"], pts=pts, sheet=t["sheet"], raw=s["label"])
        return best


def best_types(items):
    """Keep the best match class present (exact, else sub_activity, else part_of_broader_group)."""
    if not items:
        return []
    b = min(RANK[x["mt"]] for x in items)
    return [x for x in items if RANK[x["mt"]] == b]


def at(item, p):
    for q, v, c in item["pts"]:
        if q == p:
            return v, c
    return None, None


def last(item, kind=None):
    pts = [x for x in item["pts"] if (kind is None or kind_of(x[0]) == kind)]
    return pts[-1] if pts else None


def ref(item, p, v, cell, role="", computed=False):
    """A source cell of a sentence's number: [dataset id, sheet, cell (R<row>C<col> of that sheet), period, value, role]."""
    return [item["ds"], item["sheet"], cell, p, v, role]


def chart_line(title, unit, items, ds_for_source, store, n=24, why="", period=None, labels=None):
    series = []
    for k, it in enumerate(items):
        pts = [[p, v] for p, v, c in it["pts"] if kind_of(p) in ("month", "quarter")]
        if not pts:
            pts = [[p, v] for p, v, c in it["pts"]]
        series.append(dict(label=(labels[k] if labels else it["row"]), points=pts[-n:]))
    allp = sorted({p for s in series for p, _ in s["points"]}, key=lambda p: ordinal(p)[0] if ordinal(p) else 0)
    src = store.meta.get(ds_for_source, {})
    os_ = [ordinal(p)[0] for p in allp if ordinal(p)]
    if len(series) == 1 and len(os_) >= 2 and os_[-1] - os_[0] + 1 != len(os_) and len(os_) <= 10:      # the table holds scattered periods: bars, never a line across the gap
        return dict(kind="bars", title=title, unit=unit, period=allp[-1], int=False, bars=[dict(label=plabel(p), value=v) for p, v in series[0]["points"]], why=why or "",
                    note="الجدول المنشور يضم هذه الفترات فقط.", source=dict(file=None, sheet=items[0]["sheet"], release=src.get("release_date"), dataset=ds_for_source))
    return dict(kind="line", title=title, unit=unit, series=series, period=allp[-1] if allp else None, why=why or "",
                source=dict(file=None, sheet=items[0]["sheet"] if items else None, release=src.get("release_date"), dataset=ds_for_source), default_range=2)


def broader_tag(item):
    return item["row"] if item["mt"] == "part_of_broader_group" else None


# ------------------------------------------------------------------ sections
def sec_what(st, sec):
    d = [x for x in st.sectors if x["id"] == sec["id"]][0]
    sents = [dict(text=f"{d['name_ar']} هو النشاط {d['isic']} في التصنيف الدولي الموحد للأنشطة الاقتصادية (ISIC4) الذي يستند إليه تصنيف الهيئة.", refs=[], kind="definition")]
    out = dict(id="what", title=SECTION_TITLE["what"], status="ok", sentences=sents,
               definition=dict(text_en=d["definition_en"], text_ar=d["definition_ar"], source=d["definition_source"], note=d["definition_note"]),
               names=dict(ar=d["name_ar"], en=d["name_en"], isic=d["isic"], letter_ar=d["letter_ar"]), chart=None, items=[])
    return out


def na(sec_id, text=NA_TEXT, **kw):
    return dict(id=sec_id, title=SECTION_TITLE[sec_id], status="missing", sentences=[], missing_line=text, chart=None, items=[], **kw)


def gdp_rows(st, sid):
    out = {}
    for key, ds in GDP.items():
        out[key] = st.rows(ds, sid, types=("exact",))
    if not out["level"]:
        for key, ds in GDP.items():
            out[key] = st.rows(ds, sid, types=("sub_activity",))
    return out


def sec_size(st, sec):
    sid, name = sec["id"], sec["name_ar"]
    r = gdp_rows(st, sid)
    lvl, rg, cg = (r["level"][:1], r["real_growth"][:1], r["cur_growth"][:1])
    if not (lvl or rg):
        return na("size")
    sents, items, tag = [], [], None
    if lvl:
        it = lvl[0]
        p, v, c = last(it, "quarter")
        tot = st.row_series(GDP["level"], "الناتج المحلي الإجمالي")
        tv, tc = at(tot, p) if tot else (None, None)
        refs = [ref(it, p, v, c, "value")]
        txt = f"بلغ الناتج المحلي لقطاع {name} {num(v)} مليون ريال بالأسعار الجارية في {plabel(p)}"
        if tv:
            share = v / tv * 100
            txt += f"، أي {num(share, 1)}% من الناتج المحلي الإجمالي"
            refs.append(ref(tot, p, tv, tc, "gdp_total", True))
        sents.append(dict(text=txt + ".", refs=refs, computed=bool(tv)))
        items.append(it)
        tag = broader_tag(it)
    if rg:
        it = rg[0]
        p, v, c = last(it, "quarter")
        sents.append(dict(text=f"{verb(v)} الناتج المحلي الحقيقي لقطاع {name} بنسبة {num(abs(v), 1)}% على أساس سنوي في {plabel(p)}.", refs=[ref(it, p, v, c, "real_growth")]))
        items.append(it)
    chart = None
    if rg:
        tot = st.row_series(GDP["real_growth"], "الناتج المحلي الإجمالي")
        its = [rg[0]] + ([tot] if tot else [])
        chart = chart_line(f"النمو السنوي الحقيقي: {name} والناتج المحلي الإجمالي", "%", its, GDP["real_growth"], st, 20,
                           why="كيف ينمو النشاط مقارنة بالاقتصاد كله؟ معدل النمو السنوي بالأسعار الثابتة لكل ربع.", labels=[name, "الناتج المحلي الإجمالي"])
    return dict(id="size", title=SECTION_TITLE["size"], status="broader" if tag else "ok", broader=tag, sentences=sents, chart=chart, items=items)


def sec_production(st, sec):
    sid, name = sec["id"], sec["name_ar"]
    ds2, ds3 = "industrial-production-index-1_2", "industrial-production-index-1_1"
    cands = []
    for ds in (ds2, ds3):
        idx = st.rows(ds, sid, col=lambda c: c == "المؤشر", types=("exact",))
        if idx:
            cands = [(ds, idx[0])]
            break
    if not cands:
        return na("production", "لا تنشره الهيئة لهذا القطاع: الرقم القياسي للإنتاج الصناعي يغطي التعدين والصناعة التحويلية والكهرباء والمياه فقط")
    ds, ix = cands[0]
    rate = st.row_series(ds, ix["row"], col=lambda c: c == "معدل التغير / سنوي")
    p, v, c = last(ix)
    sents = [dict(text=f"سجل الرقم القياسي للإنتاج الصناعي لنشاط {name} {num(v, 1)} نقطة في {plabel(p)}.", refs=[ref(ix, p, v, c, "index")])]
    items = [ix]
    if rate:
        rv, rc = at(rate, p)
        if rv is not None:
            sents.append(dict(text=f"{verb(rv)} الرقم القياسي بنسبة {num(abs(rv), 1)}% مقارنة بالشهر نفسه من العام السابق ({plabel(prev_year(p))}).", refs=[ref(rate, p, rv, rc, "annual_change")]))
            items.append(rate)
    long = None
    for dsl in ("industrial-production-index-1_3", ds):
        t = st.rows(dsl, sid, col=lambda c: c in ("الرقم القياسي", "المؤشر"), types=("exact",))
        if t:
            long = t[0]
            break
    note = None
    if sid == "B":
        note = "رقم التعدين في الرقم القياسي للإنتاج الصناعي يخص استخراج النفط الخام والغاز الطبيعي وحده (القسم 06 هو القسم الفرعي الوحيد الذي تنشره الهيئة ضمن التعدين)."
    chart = chart_line(f"الرقم القياسي للإنتاج الصناعي: {name}", "نقطة", [long or ix], (long or ix)["ds"], st, 36,
                       why="هل يرتفع الإنتاج أم ينخفض؟ الرقم القياسي الشهري (سنة الأساس 2023).", labels=[name])
    return dict(id="production", title=SECTION_TITLE["production"], status="ok", sentences=sents, chart=chart, items=items, note=note)


def monthly(item):
    return [(p, v, c) for p, v, c in item["pts"] if kind_of(p) == "month"]


PRICE_PAIRS = [("producer-price-index-for_2-2", "producer-price-index-for_2-3", "الرقم القياسي لأسعار المنتجين", "المنتجين"),
               ("consumer-price-index_5-1", "consumer-price-index_5-2", "الرقم القياسي لأسعار المستهلكين", "المستهلكين")]


def sec_prices(st, sec):
    sid, name = sec["id"], sec["name_ar"]
    got = []
    for idx_ds, rate_ds, title, short in PRICE_PAIRS:
        t = st.table(idx_ds)
        tmax = max((q for q in (t["periods"] if t else []) if kind_of(q) == "month"), default=None, key=lambda q: ordinal(q)[0])
        rows = [x for x in st.rows(idx_ds, sid, measure="index") if len(monthly(x)) >= 13 and monthly(x)[-1][0] == tmax]
        best = [x for x in rows if x["mt"] != "part_of_broader_group"] or best_types(rows)      # the sector's own items (exact and sub-activities); a broader group only when nothing else exists
        best.sort(key=lambda x: RANK[x["mt"]])
        by = {}
        for x in best:                     # one series per label: the one with most months
            if x["row"] not in by or len(monthly(x)) > len(monthly(by[x["row"]])):
                by[x["row"]] = x
        for x in list(by.values())[:4]:
            rt = st.row_series(rate_ds, x["row"], measure="rate")
            got.append((idx_ds, rate_ds, title, x, rt))
    wds = "wholesale-price-index_1-1"
    wt = st.table(wds)
    if wt:
        byrow = {}
        for x in best_types(st.rows(wds, sid, col=lambda c: c.startswith("الأرقام القياسية"), measure="index")):
            lp = max(ordinal(q)[0] for q, _, _ in x["pts"])
            if x["row"] not in byrow or lp > byrow[x["row"]][0]:
                byrow[x["row"]] = (lp, x)
        for _, x in byrow.values():
            pts = x["pts"]
            pl = max((q for q, _, _ in pts), key=lambda q: ordinal(q)[0])
            cur = [pt for pt in pts if pt[0] == pl]
            rts = [r for r in st.rows(wds, sid, col=lambda c: "مقارنة مع" in c, measure="rate") if r["row"] == x["row"] and r["base"] == prev_year(pl)]
            x = dict(x, pts=cur, col="الرقم القياسي")
            got.append((wds, wds, "الرقم القياسي لأسعار الجملة", x, rts[0] if rts else None))
    if not got:
        return na("prices", "لا تنشره الهيئة لهذا القطاع: مؤشرات الأسعار تغطي الصناعة والكهرباء والمياه (المنتجين)، وأبواب الجملة، وبنود الخدمات في أسعار المستهلكين")
    sents, items, tags = [], [], []
    ranked = sorted(got, key=lambda g: (RANK[g[3]["mt"]], ["producer-price-index-for_2-2", "wholesale-price-index_1-1", "consumer-price-index_5-1"].index(g[0])))[:4]
    for idx_ds, rate_ds, title, x, rt in ranked:
        m = [pt for pt in x["pts"] if kind_of(pt[0]) == "month"]
        p, v, c = m[-1]
        what = f"{title} ({x['row']})" if x["mt"] != "exact" or title != "الرقم القياسي لأسعار المنتجين" else f"{title} لقطاع {name}"
        t = f"سجل {what} {num(v, 1)} نقطة في {plabel(p)}"
        refs = [ref(x, p, v, c, "index")]
        comp = False
        if rt and at(rt, p)[0] is not None:
            rv, rc = at(rt, p)
            t += f"، و{verb(rv)} عن الشهر نفسه من العام السابق بنسبة {num(abs(rv), 1)}%" if abs(rv) >= 0.05 else "، ولم يتغير عن الشهر نفسه من العام السابق"
            refs.append(ref(rt, p, rv, rc, "annual_change"))
            items.append(rt)
        else:
            q = prev_year(p)
            pv, pc = at(x, q)
            if pv:
                rv = (v / pv - 1) * 100
                t += f"، و{verb(rv)} عن {plabel(q)} بنسبة {num(abs(rv), 1)}% (محسوبة من الرقمين المنشورين)"
                refs.append(ref(x, q, pv, pc, "index_year_ago"))
                comp = True
        sents.append(dict(text=t + ".", refs=refs, computed=comp, broader=broader_tag(x)))
        items.append(x)
        if broader_tag(x):
            tags.append(x["row"])
    long = [g for g in ranked if len(g[3]["pts"]) >= 13][:3]
    chart = None
    if long:
        chart = chart_line("الأرقام القياسية للأسعار المرتبطة بالنشاط", "نقطة", [g[3] for g in long], long[0][0], st, 24,
                           labels=[f"{g[2].replace('الرقم القياسي لأسعار ', '')}: {g[3]['row']}" for g in long], why="كيف تتغير الأسعار المرتبطة بهذا النشاط؟ الأرقام القياسية الشهرية (سنة الأساس 2023).")
    status = "ok" if ranked[0][3]["mt"] != "part_of_broader_group" else "broader"
    return dict(id="prices", title=SECTION_TITLE["prices"], status=status, broader=sorted(set(tags)) or None, sentences=sents, chart=chart, items=items)


TRADE_DS = ["international-trade-in-goods_2", "international-trade-in-goods_7-3"]
SERV_DS = [("international-trade-in-services_export", "international-trade-in-services_import")]


def sec_trade(st, sec):
    sid, name = sec["id"], sec["name_ar"]
    cand = []
    for ds in TRADE_DS:
        ex = st.rows(ds, sid, col=lambda c: c.startswith("صادرات"), measure="level")
        for e in ex:
            im = st.row_series(ds, e["row"], col=lambda c: c.startswith("واردات"), measure="level")
            cand.append((ds, e, im))
    best = min((RANK[c[1]["mt"]] for c in cand), default=None)
    cand = [c for c in cand if RANK[c[1]["mt"]] == best]
    cand.sort(key=lambda c: -(last(c[1], "month") or last(c[1]) or (0, 0, 0))[1])
    seen, picks = set(), []
    for c in cand:
        if c[1]["row"] in seen:
            continue
        seen.add(c[1]["row"]); picks.append(c)
    serv = []
    for exd, imd in SERV_DS:
        for e in st.rows(exd, sid, measure="level"):
            im = st.row_series(imd, e["row"], measure="level")
            serv.append((exd, e, im))
    sb = min((RANK[c[1]["mt"]] for c in serv), default=None)
    serv = [c for c in serv if RANK[c[1]["mt"]] == sb]
    serv.sort(key=lambda c: -(last(c[1]) or (0, 0, 0))[1])
    serv = serv[:1] if sb == 2 else serv[:2]
    if not picks and not serv:
        return na("trade", "لا تنشره الهيئة لهذا القطاع: لا يوجد في جداول التجارة الدولية بند يطابق نشاطه")
    sents, items, tags = [], [], []
    for ds, e, im in picks[:3]:
        k = "month" if last(e, "month") else None
        p, v, c = last(e, k)
        t = f"بلغت صادرات السعودية من «{e['row']}» {num(v)} مليون ريال في {plabel(p)}"
        refs = [ref(e, p, v, c, "exports")]
        if im and at(im, p)[0] is not None:
            iv, ic = at(im, p)
            t += f"، بينما بلغت الواردات {num(iv)} مليون ريال"
            refs.append(ref(im, p, iv, ic, "imports")); items.append(im)
        q = prev_year(p)
        pv, pc = at(e, q)
        if pv:
            ch = (v / pv - 1) * 100
            t += f"؛ وكانت الصادرات {num(pv)} مليون ريال في {plabel(q)} ({verb(ch)} بنسبة {num(abs(ch), 1)}%، محسوبة من الرقمين المنشورين)"
            refs.append(ref(e, q, pv, pc, "exports_year_ago"))
        sents.append(dict(text=t + ".", refs=refs, computed=bool(pv), broader=broader_tag(e)))
        items.append(e)
        if broader_tag(e):
            tags.append(e["row"])
    for exd, e, im in serv:
        p, v, c = last(e)
        t = f"بلغت صادرات الخدمات «{e['row']}» {num(v)} مليون ريال في {plabel(p)}"
        refs = [ref(e, p, v, c, "service_exports")]
        if im and at(im, p)[0] is not None:
            iv, ic = at(im, p)
            t += f"، والواردات {num(iv)} مليون ريال"
            refs.append(ref(im, p, iv, ic, "service_imports")); items.append(im)
        sents.append(dict(text=t + ".", refs=refs, broader=broader_tag(e)))
        items.append(e)
        if broader_tag(e):
            tags.append(e["row"])
    chart = None
    if picks:
        ds, e, im = picks[0]
        its = [e] + ([im] if im else [])
        its = [dict(x, pts=[(p, v, c) for p, v, c in x["pts"] if kind_of(p) == "month"]) for x in its]
        chart = chart_line(f"الصادرات والواردات: {e['row']}", "مليون ريال", its, ds, st, 24, labels=["الصادرات", "الواردات"][:len(its)],
                           why="كم تصدّر السعودية وتستورد من هذه المجموعة؟ القيم الشهرية بالمليون ريال.")
    top_mt = (picks[0][1]["mt"] if picks else serv[0][1]["mt"])
    return dict(id="trade", title=SECTION_TITLE["trade"], status="ok" if top_mt != "part_of_broader_group" else "broader", broader=sorted(set(tags)) or None, sentences=sents, chart=chart, items=items)


RBL_NAT, RBL_REG = "register-labour-market_3-8", "register-labour-market_3-9"


def rbl_rows(st, sid, ds, col):
    r = st.rows(ds, sid, col=col, measure="level")
    return best_types(r)


def sec_employment(st, sec):
    sid, name = sec["id"], sec["name_ar"]
    tot = rbl_rows(st, sid, RBL_NAT, lambda c: c == "الجنسية / الإجمالي")
    if not tot:
        return na("employment", "لا تنشره الهيئة لهذا القطاع: جداول سوق العمل لا تذكر هذا النشاط باسمه")
    t = tot[0]
    sau = st.row_series(RBL_NAT, t["row"], col=lambda c: c == "الجنسية / السعوديون / الإجمالي", measure="level")
    non = st.row_series(RBL_NAT, t["row"], col=lambda c: c == "الجنسية / غير السعوديين / الإجمالي", measure="level")
    p, v, c = last(t)
    sents = [dict(text=f"بلغ عدد المشتركين على رأس العمل في «{t['row']}» {num(v)} مشتركاً في {plabel(p)}.", refs=[ref(t, p, v, c, "total")], broader=broader_tag(t))]
    q = prev_period(p)
    pv, pc = at(t, q)
    if pv:
        ch = (v / pv - 1) * 100
        sents.append(dict(text=f"{verb(ch)} العدد بنسبة {num(abs(ch), 1)}% عن {plabel(q)} ({num(pv)} مشتركاً)، وهي نسبة محسوبة من الرقمين المنشورين.", refs=[ref(t, p, v, c, "total"), ref(t, q, pv, pc, "total_prev")], computed=True))
    items = [t]
    if sau:
        sv, sc = at(sau, p)
        if sv is not None:
            sents.append(dict(text=f"منهم {num(sv)} سعودياً، أي {num(sv / v * 100, 1)}% من المشتركين في {plabel(p)} (النسبة محسوبة من العددين المنشورين).", refs=[ref(sau, p, sv, sc, "saudi"), ref(t, p, v, c, "total")], computed=True))
            items.append(sau)
            if non:
                nv, nc = at(non, p)
                if nv is not None:
                    items.append(non)
    tag = broader_tag(t)
    chart = None
    its = [t] + ([sau] if sau else [])
    chart = chart_line(f"المشتركون على رأس العمل: {t['row']}", "مشترك", its, RBL_NAT, st, 8, labels=["الإجمالي", "السعوديون"][:len(its)], why="كم عدد العاملين في هذا النشاط، وكم منهم سعوديون؟ أرقام الإحصاءات السجلية لكل ربع.")
    return dict(id="employment", title=SECTION_TITLE["employment"], status="broader" if tag else "ok", broader=[tag] if tag else None, sentences=sents, chart=chart, items=items)


def sec_where(st, sec):
    sid, name = sec["id"], sec["name_ar"]
    tot = rbl_rows(st, sid, RBL_REG, lambda c: c == "المنطقة الإدارية / الإجمالي")
    if not tot:
        return na("where", "لا تنشره الهيئة لهذا القطاع: جدول التوظيف حسب المنطقة لا يذكر هذا النشاط باسمه")
    t = tot[0]
    p, v, c = last(t)
    regs = []
    for x in st.rows(RBL_REG, sid, col=lambda c: c.startswith("المنطقة الإدارية / ") and not c.endswith("الإجمالي"), measure="level"):
        if x["row"] == t["row"]:
            val, cell = at(x, p)
            if val is not None:
                regs.append((x["col"].split(" / ", 1)[1], val, cell, x))
    if not regs:
        return na("where", NA_TEXT)
    regs.sort(key=lambda r: -r[1])
    top = regs[:3]
    reg = lambda n: n if n.startswith("المنطقة") else "منطقة " + n
    parts = [f"{reg(r[0])} ({num(r[1])} مشتركاً، {num(r[1] / v * 100, 1)}%)" for r in top]
    sents = [dict(text=f"في {plabel(p)} تركّز العدد الأكبر من المشتركين في «{t['row']}» في {parts[0]}" + ("، ثم " + "، ثم ".join(parts[1:]) if len(parts) > 1 else "") + ".",
                  refs=[ref(r[3], p, r[1], r[2], "region") for r in top] + [ref(t, p, v, c, "total")], computed=True, broader=broader_tag(t))]
    chart = dict(kind="bars", title=f"المشتركون حسب المنطقة الإدارية: {t['row']}", unit="مشترك", period=p, int=True, bars=[dict(label=r[0], value=r[1]) for r in regs],
                 why="أين يعمل المشتركون في هذا النشاط؟", note=REGION_NOTE, source=dict(file=None, sheet=t["sheet"], release=st.meta.get(RBL_REG, {}).get("release_date"), dataset=RBL_REG))
    tag = broader_tag(t)
    return dict(id="where", title=SECTION_TITLE["where"], status="broader" if tag else "ok", broader=[tag] if tag else None, sentences=sents, chart=chart, items=[t] + [r[3] for r in regs], note=REGION_NOTE)


def sec_confidence(st, sec):
    sid, name = sec["id"], sec["name_ar"]
    bci = "business-confidence-index-for_2"
    r = st.rows(bci, sid, types=("exact",))
    if not r:
        return na("confidence", "لا تنشره الهيئة لهذا القطاع: مؤشر ثقة الأعمال ينشر قطاعات الصناعة والخدمات والتشييد فقط")
    x = r[0]
    p, v, c = last(x)
    q = prev_period(p)
    pv, pc = at(x, q)
    t = f"سجل مؤشر ثقة الأعمال لقطاع {name} {num(v, 1)} نقطة في {plabel(p)}"
    refs = [ref(x, p, v, c, "bci")]
    comp = False
    if pv is not None:
        d = v - pv
        t += f"، {mverb(d)} بمقدار {num(abs(d), 1)} نقطة عن {plabel(q)} (محسوبة من الرقمين المنشورين)"
        refs.append(ref(x, q, pv, pc, "bci_prev")); comp = True
    gen = st.row_series(bci, "مؤشر ثقة الأعمال العام")
    its = [x] + ([gen] if gen else [])
    chart = chart_line(f"مؤشر ثقة الأعمال: {name}", "نقطة", its, bci, st, 24, labels=[name, "المؤشر العام"][:len(its)], why="هل ترتفع ثقة الشركات أم تتراجع؟ القيمة الشهرية للمؤشر.")
    return dict(id="confidence", title=SECTION_TITLE["confidence"], status="ok", sentences=[dict(text=t + ".", refs=refs, computed=comp)], chart=chart, items=[x] + ([gen] if gen else []))


BUILDERS = dict(what=sec_what, size=sec_size, production=sec_production, prices=sec_prices, trade=sec_trade, employment=sec_employment, where=sec_where, confidence=sec_confidence)


# ------------------------------------------------------------------ one sector
def _compact(sec_out):
    """Items are kept for the Excel workbook only; the JSON carries a short list of what the sentences and chart used."""
    items = sec_out.pop("items", [])
    return items


def build_sector(st, sec, with_parent=True):
    sid = sec["id"]
    sections, books = [], {}
    parent = sec.get("parent")
    for k in SECTION_ORDER:
        out = BUILDERS[k](st, sec)
        if out["status"] == "missing" and parent and k != "what":
            psec = [x for x in st.sectors if x["id"] == parent][0]
            po = BUILDERS[k](st, psec)
            if po["status"] != "missing":
                po["status"] = "broader"
                po["broader"] = [psec["name_ar"]]
                po["fallback_from"] = parent
                po["sentences"] = [dict(s, broader=psec["name_ar"]) for s in po["sentences"]]
                out = po
        books[k] = out.get("items", [])
        out.pop("items", None)
        sections.append(out)
    return dict(id=sid, name_ar=sec["name_ar"], name_en=sec["name_en"], isic=sec["isic"], parent=parent, sections=sections), books


# ------------------------------------------------------------------ workbook
def write_book(path, story, books, st):
    from openpyxl import Workbook
    from openpyxl.styles import Font
    wb = Workbook()
    wb.remove(wb.active)
    wb.properties.creator = "GASTAT Data Monitor"
    wb.properties.created = dt.datetime(2026, 1, 1)
    wb.properties.modified = dt.datetime(2026, 1, 1)
    unavailable, sources = [], []
    for s in story["sections"]:
        k = s["id"]
        if s["status"] == "missing":
            unavailable.append([s["title"], s.get("missing_line") or NA_TEXT])
            continue
        if k == "what":
            ws = wb.create_sheet(s["title"][:31])
            ws.append(["البند", "القيمة"])
            ws.append(["الاسم بالعربية", story["name_ar"]]); ws.append(["الاسم بالإنجليزية", story["name_en"]]); ws.append(["رمز ISIC4", story["isic"]])
            ws.append(["التعريف (UN ISIC Rev. 4)", s["definition"]["text_en"]]); ws.append(["مصدر التعريف", s["definition"]["source"]])
            continue
        ws = wb.create_sheet(s["title"][:31])
        ws.append(["السلسلة", "نوع المطابقة", "الجدول", "الورقة", "الفترة", "القيمة", "الوحدة", "الخلية في ملف الهيئة"])
        n = 0
        seen = set()
        for it in books.get(k, []):
            key = (it["ds"], it["i"])
            if key in seen:
                continue
            seen.add(key)
            for p, v, c in it["pts"]:
                ws.append([it["raw"], MATCH_AR[it["mt"]] if "mt" in it else "", it["ds"], it["sheet"], p, v, it["unit"], c]); n += 1
            meta = st.meta.get(it["ds"], {})
            sources.append([k and s["title"], it["ds"], meta.get("publication_title_ar", ""), meta.get("release_date", ""), it["sheet"]])
        for c in ws[1]:
            c.font = Font(bold=True)
        ws.column_dimensions["A"].width = 60
        ws.sheet_view.rightToLeft = True
        if s["status"] == "broader":
            ws.append([]); ws.append(["ملاحظة", "بعض الأرقام هنا ضمن مجموعة أوسع من هذا القطاع: " + "، ".join(s.get("broader") or [])])
        if s.get("note"):
            ws.append(["ملاحظة", s["note"]])
    ws = wb.create_sheet("المصادر")
    ws.append(["القسم", "الجدول", "عنوان النشرة", "تاريخ الإصدار", "الورقة"])
    seen = set()
    for r in sources:
        if tuple(r) not in seen:
            seen.add(tuple(r)); ws.append(r)
    ws = wb.create_sheet("غير متوفر")
    ws.append(["القسم", "السبب"])
    for r in unavailable:
        ws.append(r)
    for w in wb.worksheets:
        w.sheet_view.rightToLeft = True
    wb.save(path)


# ------------------------------------------------------------------ the whole build
def main():
    from gastat import webdata
    st = Store()
    WEB.mkdir(parents=True, exist_ok=True)
    index = []
    now = webdata.now_iso()
    changed = 0
    keep = {"index.json"}
    for sec in st.sectors:
        story, books = build_sector(st, sec)
        story["generated_at"] = now
        story["xlsx"] = f"{RAW}{sec['id']}.xlsx"
        story["source"] = "الهيئة العامة للإحصاء / General Authority for Statistics (stats.gov.sa)"
        path = WEB / f"{sec['id']}.json"
        did = webdata.jdump(path, story)
        keep.add(path.name)
        BOOKS.mkdir(parents=True, exist_ok=True)
        xl = BOOKS / f"{sec['id']}.xlsx"
        if did or not xl.exists():
            write_book(xl, story, books, st)
        changed += did
        have = [s["id"] for s in story["sections"] if s["status"] != "missing"]
        index.append(dict(id=sec["id"], name_ar=sec["name_ar"], name_en=sec["name_en"], isic=sec["isic"], parent=sec.get("parent"),
                          children=[x["id"] for x in st.sectors if x.get("parent") == sec["id"]],
                          terms=sorted({norm(t) for t in [sec["name_ar"], sec["name_en"], *sec["synonyms_ar"], *sec["names_in_gastat_tables"]] if t}),
                          sections=have, sections_total=len(SECTION_ORDER)))
    webdata.jdump(WEB / "index.json", dict(generated_at=now, note="Sector index for the search box: `terms` are normalised (gastat.grid.norm) names and synonyms.", sectors=index))
    for stale in WEB.iterdir():
        if stale.name not in keep:
            stale.unlink()
    print("sector stories:", len(index), "sectors,", changed, "changed")


if __name__ == "__main__":
    main()
