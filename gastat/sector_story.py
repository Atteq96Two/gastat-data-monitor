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
from gastat import seriesio, sectors as S, sector_rules as R    # noqa: E402
from gastat.insights import ordinal                          # noqa: E402
from gastat.grid import norm                                 # noqa: E402

WEB = OUT / "web" / "data" / "sectors"
BOOKS = OUT / "catalog" / "sector_workbooks"      # the Excel files live beside the other catalog exports (the website keeps to its size budget) and are linked from the page
RAW = "https://raw.githubusercontent.com/Atteq96Two/gastat-data-monitor/main/catalog/sector_workbooks/"
SERIES = OUT / "catalog" / "series"
SECTION_ORDER = ["what", "size", "production", "prices", "trade", "employment", "where", "confidence"]
DATA_SECTIONS = 7                                   # the sections that carry data (all but «ما هو النشاط»): the coverage indicator counts these
SECTION_TITLE = dict(what="ما هو النشاط", size="الحجم", production="الإنتاج", prices="الأسعار", trade="التجارة", employment="التوظيف", where="أين", confidence="الثقة")
TRANSITION = dict(size="", production="وعلى صعيد الإنتاج،", prices="وفي الأسعار،", trade="وفي التجارة الخارجية،", employment="وعلى صعيد التوظيف،", where="ومن حيث التوزيع الجغرافي،", confidence="وفي ثقة الأعمال،")
MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
QN = ["الأول", "الثاني", "الثالث", "الرابع"]
ORD = ["الأول", "الثاني", "الثالث", "الرابع", "الخامس", "السادس", "السابع", "الثامن", "التاسع", "العاشر", "الحادي عشر", "الثاني عشر", "الثالث عشر", "الرابع عشر", "الخامس عشر",
       "السادس عشر", "السابع عشر", "الثامن عشر", "التاسع عشر", "العشرون", "الحادي والعشرون", "الثاني والعشرون", "الثالث والعشرون", "الرابع والعشرون", "الخامس والعشرون"]
RANK = {"exact": 0, "sub_activity": 1, "part_of_broader_group": 2}
MATCH_AR = {"exact": "مطابق", "sub_activity": "جزء من النشاط", "part_of_broader_group": "ضمن مجموعة أوسع"}
REGION_NOTE = "المنطقة الإدارية كما تنشرها الهيئة في الجدول."
NA_TEXT = R.NOT_PUBLISHED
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


def pkey(p):
    """Chronological sort key of a period label (an annual point sorts before the months and quarters of its year)."""
    m = re.fullmatch(r"(\d{4})(?:-(Q)?(\d+))?", p)
    if not m:
        return (0, 0, 0)
    return (int(m[1]), 0, 0) if not m[3] else (int(m[1]), 1 if m[2] else 2, int(m[3]))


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
    """A number for a sentence. A non-zero value is never printed as zero: «أقل من 0.1» instead of «0.0»."""
    if v != 0 and round(abs(v), d) == 0:
        return "أقل من " + (f"{10 ** -d:g}" if d else "1")
    return f"{v:,.{d}f}"


def mn(v):
    """An amount in million riyals; below one million it is said in thousands, never as «0 مليون ريال»."""
    if v == 0:
        return "صفر ريال"
    if abs(v) >= 1:
        return f"{num(v)} مليون ريال"
    k = v * 1000
    return f"{num(k)} ألف ريال" if abs(k) >= 1 else "أقل من ألف ريال"


def verb(v, eps=0.05):
    return "ارتفع" if v > eps else "انخفض" if v < -eps else "استقر"


def verbf(v, eps=0.05):
    return "ارتفعت" if v > eps else "انخفضت" if v < -eps else "استقرت"


def mverb(v, eps=0.05):
    return "ارتفاعاً" if v > eps else "انخفاضاً" if v < -eps else "دون تغيّر يذكر"


_MON_RE = re.compile(r"\s*/\s*(?:%s)\b.*$" % "|".join(MONTHS))


def colnorm(c, measure):
    """The part of a column label that identifies the series across tables (month names and cell references dropped; every kind of index column is one)."""
    c = _MON_RE.sub("", re.sub(r"\s*\([^)]*\)\s*", " ", c)).strip()
    if measure == "index" and (not c or re.search(r"الرقم القياسي|الأرقام القياسية|المؤشر", c)):
        return "idx"
    return c


class Store:
    """The stored GASTAT tables and the label map."""
    def __init__(self):
        self.tables = {}
        self._fs = {}
        self.conflicts = []
        self._codes = {}
        m = json.loads((ROOT / "catalog" / "sector_map.json").read_text(encoding="utf-8"))
        self.idx = {}
        for e in m["labels"]:
            for x in e.get("matches", []):
                self.idx.setdefault((e["family"], self._k(e["label"])), {})[x["sector"]] = (x["match_type"], x["basis"])
        cat = json.loads((OUT / "catalog" / "catalog.json").read_text(encoding="utf-8"))
        self.meta = {d["dataset_id"]: d for d in cat["datasets"]}
        self.sectors = json.loads((ROOT / "catalog" / "sectors.json").read_text(encoding="utf-8"))["sectors"]
        self.by_id = {s["id"]: s for s in self.sectors}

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

    def code(self, ds, row):
        """The classification code the GASTAT table prints for a row label (the code column of the stored table); None when the table has none."""
        if ds not in self._codes:
            import pandas as pd
            p = ROOT / "data" / "economic" / f"{ds}.parquet"
            m = {}
            if p.exists():
                t = pd.read_parquet(p, columns=["row_label_ar", "col_label_ar", "col_code", "row_code"])
                for lab, cc in list(zip(t["col_label_ar"], t["col_code"])) + list(zip(t["row_label_ar"], t["row_code"])):
                    if lab and cc and re.fullmatch(r"\d+(\.\d+)*", str(cc)):
                        m.setdefault(clean_label(lab), str(cc))
            self._codes[ds] = m
        return self._codes[ds].get(row)

    def match(self, ds, row, sid):
        """(match_type, basis) when the row label of a table belongs to the sector."""
        return self.idx.get((self.fam(ds), self._k(row)), {}).get(sid)

    def _item(self, ds, t, i, s, row, c, mt=None):
        pts = [(p, v, cell) for p, v, cell in zip(t["periods"], s["values"], s["cells"]) if v is not None]
        return dict(ds=ds, i=i, fam=self.fam(ds), row=clean_label(row), col=clean_label(c), unit=s["unit"], measure=s["measure"], base=s["base"],
                    mt=mt[0] if mt else None, basis=mt[1] if mt else None, pts=pts, psrc={}, sheet=t["sheet"], raw=s["label"])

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
            it = self._item(ds, t, i, s, row, c, mt)
            if it["pts"]:
                out.append(it)
        return out

    def row_series(self, ds, row_clean, col=None, measure=None):
        """A series of a table by its exact (cleaned) row label (the one with most points), extended to its longest history."""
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
            it = self._item(ds, t, i, s, row_clean, c)
            if it["pts"] and (best is None or len(it["pts"]) > len(best["pts"])):
                best = it
        return self.long(best) if best else None

    # ---- the longest history of a series (round 11, C)
    ROW_ALIAS = {("industrial-production-index-1", "التعدين واستغلال المحاجر"): "استخراج النفط الخام والغاز الطبيعي"}      # the same series under two names (checked: equal in every shared month)

    def _fam_series(self, fam):
        if fam not in self._fs:
            idx = collections.defaultdict(list)
            for p in sorted(SERIES.glob("*.parquet")):
                ds = p.stem
                if self.fam(ds) != fam:
                    continue
                t = self.table(ds)
                for i, s in enumerate(t["series"] if t else []):
                    parts = [x.strip() for x in s["label"].split(" | ")]
                    row, c = clean_label(parts[0]), (clean_label(parts[1]) if len(parts) > 1 else "")
                    idx[(self.ROW_ALIAS.get((fam, row), row), colnorm(c, s["measure"]), s["measure"], "" if s["measure"] == "index" else s["unit"])].append((ds, i))
            self._fs[fam] = idx
        return self._fs[fam]

    def long(self, item):
        """The same series with every point GASTAT published for it in any table of the same family: the fragments of one table (a new series per month) and the same series in another table.
        A table joins only when it shares periods with this series and every shared period carries exactly the same value; each added point keeps its own table and cell."""
        if item is None or item["measure"] == "weight":
            return item
        pts = {p: (v, c) for p, v, c in item["pts"]}
        psrc = dict(item.get("psrc", {}))
        if item["measure"] == "rate" and not all(item["base"] == prev_year(p) for p, _, _ in item["pts"]):
            return item
        key = (self.ROW_ALIAS.get((item["fam"], item["row"]), item["row"]), colnorm(item["col"], item["measure"]), item["measure"], "" if item["measure"] == "index" else item["unit"])
        by_ds = collections.defaultdict(list)
        for ds, i in self._fam_series(item["fam"]).get(key, []):
            by_ds[ds].append(i)
        for ds, idxs in by_ds.items():
            t = self.table(ds)
            pool, bad = {}, set()
            for i in idxs:
                s = t["series"][i]
                if (ds, i) == (item["ds"], item["i"]) or (item["measure"] == "rate" and not all(s["base"] == prev_year(p) for p, v, _ in zip(t["periods"], s["values"], s["cells"]) if v is not None)):
                    continue
                for p, v, c in zip(t["periods"], s["values"], s["cells"]):
                    if v is None:
                        continue
                    if p in pool and abs(pool[p][0] - v) > 1e-6 * max(1.0, abs(v)):
                        bad.add(p)
                    pool.setdefault(p, (v, c))
            for p in bad:
                pool.pop(p, None)
            shared = [p for p in pool if p in pts]
            if ds != item["ds"] and not shared:
                continue
            if any(abs(pts[p][0] - pool[p][0]) > 1e-6 * max(1.0, abs(pool[p][0])) for p in shared):
                self.conflicts.append((item["ds"], ds, item["row"]))
                continue
            for p, (v, c) in pool.items():
                if p not in pts:
                    pts[p] = (v, c)
                    psrc[p] = (ds, t["sheet"])
        return dict(item, pts=[(p, pts[p][0], pts[p][1]) for p in sorted(pts, key=pkey)], psrc=psrc)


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
    """A source cell of a sentence's number: [dataset id, sheet, cell (R<row>C<col> of that sheet), period, value, role]. A point added from another table keeps that table."""
    ds, sheet = item.get("psrc", {}).get(p, (item["ds"], item["sheet"]))
    return [ds, sheet, cell, p, v, role]


def span_of(periods):
    ps = sorted(set(periods), key=pkey)
    return (plabel(ps[0]) if len(ps) == 1 else f"{plabel(ps[0])} إلى {plabel(ps[-1])}") if ps else ""


def chart_bases(items, labels, store):
    """The base year of every index series of a chart, read from the title of its own source table (never written in a template). A table whose title states none gives none."""
    out = []
    for k, it in enumerate(items):
        if it.get("measure") != "index":
            continue
        m = store.meta.get(it["ds"], {})
        b = R.base_year_of(m)
        if b:
            out.append(dict(label=(labels[k] if labels else it["row"]), year=b["year"], dataset=it["ds"], sheet=m.get("sheet"), field=b["field"], title=b["title"]))
    return out


def chart_line(title, unit, items, ds_for_source, store, n=None, why="", period=None, labels=None):
    bases = chart_bases(items, labels, store)
    if bases and len(bases) == len(items) and len({b["year"] for b in bases}) == 1:
        why = (why + f" سنة الأساس {bases[0]['year']} كما في عنوان جدول الهيئة.").strip()
    elif bases:
        why = (why + " " + "؛ ".join(f"{b['label']}: {b['year']} = 100" for b in bases) + " كما في عناوين جداول الهيئة.").strip()
    series = []
    for k, it in enumerate(items):
        pts = [[p, v] for p, v, c in it["pts"] if kind_of(p) in ("month", "quarter")]
        if not pts:
            pts = [[p, v] for p, v, c in it["pts"]]
        series.append(dict(label=(labels[k] if labels else it["row"]), points=pts[-n:] if n else pts))
    allp = sorted({p for s in series for p, _ in s["points"]}, key=pkey)
    src = store.meta.get(ds_for_source, {})
    os_ = [ordinal(p)[0] for p in allp if ordinal(p)]
    span = span_of(allp)
    if len(series) == 1 and len(os_) >= 2 and os_[-1] - os_[0] + 1 != len(os_) and len(os_) <= 10:      # the table holds scattered periods: bars, never a line across the gap
        return dict(kind="bars", title=title, unit=unit, period=allp[-1], span=span, int=False, bars=[dict(label=plabel(p), value=v) for p, v in series[0]["points"]], why=why or "",
                    note="الجدول المنشور يضم هذه الفترات فقط.", bases=bases, source=dict(file=None, sheet=items[0]["sheet"], release=src.get("release_date"), dataset=ds_for_source))
    return dict(kind="line", title=title, unit=unit, series=series, period=allp[-1] if allp else None, span=span, why=why or "", bases=bases,
                source=dict(file=None, sheet=items[0]["sheet"] if items else None, release=src.get("release_date"), dataset=ds_for_source), default_range=2)


def broader_tag(item):
    return item["row"] if item["mt"] == "part_of_broader_group" else None


def scope_of(x, short):
    """(how the sentence names the figure's scope, the classification note). A wider group and a figure from a non-ISIC classification say so inside the sentence."""
    sysm = R.system_of(x["fam"])
    tail = f" ({sysm})" if sysm else ""
    if x["mt"] == "part_of_broader_group":
        return f"ضمن مجموعة «{x['row']}» التي تشمل هذا النشاط وغيره", tail
    if x["mt"] == "exact" and not sysm:
        return f"ل{an(short)}", tail
    if x["mt"] == "exact" and x["fam"].startswith("consumer-price-index"):
        return f"لقسم «{x['row']}»", tail                  # a COICOP division, never «نشاط»
    return f"لبند «{x['row']}»", tail


def broad_clause(x):
    """The clause every sentence about a wider group carries."""
    return f"ضمن مجموعة «{x['row']}» التي تشمل هذا النشاط وغيره"


def code_of(item_or_basis):
    """(classification, code) of an item: its stored COICOP code (consumer prices, read from the table's own code column) or the code in its mapping basis («CPC 33», «SITC Rev.4 3»)."""
    if isinstance(item_or_basis, dict):
        if item_or_basis.get("code"):
            return ("COICOP", ".".join(str(int(t)) if t.isdigit() else t for t in item_or_basis["code"].split(".")))
        item_or_basis = item_or_basis.get("basis")
    m = re.search(r"\b(CPC|SITC Rev\.4)\s+([0-9A-Z.]+)$", item_or_basis or "")
    return (m[1], m[2]) if m else None


def is_ancestor(system, d, c):
    """Is code d a proper ancestor of code c? COICOP codes nest by dot; CPC and SITC codes nest by leading digits."""
    return c.startswith(d + ".") if (system == "COICOP" or "." in c) else (len(d) < len(c) and c.startswith(d))


def parent_in(item, pool):
    """The item of `pool` that contains `item` by code (same table, same classification, an ancestor code); the closest one, else None."""
    c = code_of(item)
    best = None
    for q in pool:
        d = code_of(q)
        if q is item or not c or not d or q["ds"] != item["ds"] or d[0] != c[0]:
            continue
        if is_ancestor(c[0], d[1], c[1]) and (best is None or len(code_of(best)[1]) < len(d[1])):
            best = q
    return best


def an(name):
    """«نشاط X», except for a name that already says «أنشطة»."""
    return name if name.startswith("أنشطة") else f"نشاط {name}"


# ------------------------------------------------------------------ sections
def sec_what(st, sec):
    d = [x for x in st.sectors if x["id"] == sec["id"]][0]
    name, par = d["name_ar"], d.get("parent")
    kids = [x for x in st.sectors if x.get("parent") == sec["id"]]
    if par:
        pd_ = st.by_id[par]
        txt = f"«{name}» جزء من النشاط {d['isic']} ({pd_['name_ar']})، ويقابل {S.DIVISIONS_AR[sec['id']]} في التصنيف الدولي الموحد للأنشطة الاقتصادية (ISIC4) الذي يستند إليه تصنيف الهيئة."
    else:
        txt = f"«{name}» هو النشاط {d['isic']} في التصنيف الدولي الموحد للأنشطة الاقتصادية (ISIC4) الذي يستند إليه تصنيف الهيئة."
    sents = [dict(text=txt, refs=[], kind="definition")]
    if kids:
        sents.append(dict(text="ويضم هذا النشاط: " + " و".join(f"«{k['name_ar']}» ({S.DIVISIONS_AR[k['id']]})" for k in kids) + ".", refs=[], kind="definition"))
    return dict(id="what", title=SECTION_TITLE["what"], status="ok", sentences=sents,
                definition=dict(text_en=d["definition_en"], text_ar=d["definition_ar"], source=d["definition_source"], note=d["definition_note"]),
                names=dict(ar=name, short=d["short_ar"], en=d["name_en"], isic=d["isic"], letter_ar=d["letter_ar"]),
                children=[dict(id=k["id"], name=k["name_ar"], short=k["short_ar"], divisions=S.DIVISIONS_AR[k["id"]]) for k in kids], chart=None, items=[])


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


def gdp_peers(st, p):
    """Every top-level activity with its own exact row in the GDP table at period p (a mixed group is never an exact match, so it never enters the ranking)."""
    out = []
    for s in st.sectors:
        if s.get("parent"):
            continue
        r = st.rows(GDP["level"], s["id"], types=("exact",))
        if r:
            v, c = at(r[0], p)
            if v is not None:
                out.append((s["id"], v, c, r[0]))
    return out


def sec_size(st, sec):
    sid, name = sec["id"], sec["short_ar"]
    r = gdp_rows(st, sid)
    lvl, rg = r["level"][:1], r["real_growth"][:1]
    if not (lvl or rg):
        return na("size", R.REASONS["size"])
    sents, items, tag, heads = [], [], None, []
    if lvl:
        it = st.long(lvl[0])
        p, v, c = last(it, "quarter")
        tot = st.row_series(GDP["level"], "الناتج المحلي الإجمالي")
        tv, tc = at(tot, p) if tot else (None, None)
        refs = [ref(it, p, v, c, "value")]
        txt = f"بلغ الناتج المحلي ل{an(name)} {mn(v)} بالأسعار الجارية في {plabel(p)}"
        head = f"ناتج محلي بقيمة {mn(v)} في {plabel(p)}"
        if tv:
            share = v / tv * 100
            txt += f"، أي {num(share, 1)}% من الناتج المحلي الإجمالي"
            head = f"ناتج محلي بقيمة {mn(v)} ({num(share, 1)}% من الناتج المحلي الإجمالي) في {plabel(p)}"
            refs.append(ref(tot, p, tv, tc, "gdp_total", True))
        sents.append(dict(text=txt + ".", refs=refs, computed=bool(tv)))
        heads.append(dict(key="size", text=head, refs=refs, computed=bool(tv)))
        items.append(it)
        tag = broader_tag(it)
        peers = gdp_peers(st, p) if not sec.get("parent") else []
        if len(peers) >= 5 and any(x[0] == sid for x in peers):
            peers.sort(key=lambda x: -x[1])
            pos = [x[0] for x in peers].index(sid)
            sents.append(dict(text=f"وبين {len(peers)} نشاطاً منشورة بياناتها في الجدول نفسه، جاء {an(name)} في المركز {ORD[pos]} من حيث الناتج المحلي في {plabel(p)}.",
                              refs=[ref(x[3], p, x[1], x[2], "rank_peer") for x in peers], computed=True, kind="rank"))
    if rg:
        it = st.long(rg[0])
        p, v, c = last(it, "quarter")
        tot = st.row_series(GDP["real_growth"], "الناتج المحلي الإجمالي")
        refs = [ref(it, p, v, c, "real_growth")]
        sents.append(dict(text=f"{verb(v)} الناتج المحلي الحقيقي ل{an(name)} بنسبة {num(abs(v), 1)}% على أساس سنوي في {plabel(p)}.", refs=refs))
        heads.append(dict(key="growth", text=f"نمو حقيقي {'بنسبة' if v >= 0 else 'سالب بنسبة'} {num(abs(v), 1)}% على أساس سنوي في {plabel(p)}", refs=refs))
        items.append(it)
        tv, tc = at(tot, p) if tot else (None, None)
        if tv is not None:
            sents.append(dict(text=f"مقارنة بالاقتصاد كله، {verb(tv)} الناتج المحلي الإجمالي الحقيقي بنسبة {num(abs(tv), 1)}% في الفترة نفسها.", refs=[ref(tot, p, tv, tc, "gdp_real_growth")], kind="compare"))
    chart = None
    if rg:
        tot = st.row_series(GDP["real_growth"], "الناتج المحلي الإجمالي")
        its = [st.long(rg[0])] + ([tot] if tot else [])
        chart = chart_line(f"النمو السنوي الحقيقي: {name} والناتج المحلي الإجمالي", "%", its, GDP["real_growth"], st, None,
                           why="كيف ينمو النشاط مقارنة بالاقتصاد كله؟ معدل النمو السنوي بالأسعار الثابتة لكل ربع.", labels=[name, "الناتج المحلي الإجمالي"])
    return dict(id="size", title=SECTION_TITLE["size"], status="broader" if tag else "ok", broader=[tag] if tag else None, sentences=sents, chart=chart, items=items, heads=heads)


def sec_production(st, sec):
    sid, name = sec["id"], sec["short_ar"]
    cands = []
    for ds in ("industrial-production-index-1_2", "industrial-production-index-1_1"):
        idx = st.rows(ds, sid, col=lambda c: c == "المؤشر", types=("exact",))
        if idx:
            cands = [(ds, idx[0])]
            break
    if not cands:
        return na("production", R.REASONS["production"])
    ds, ix = cands[0]
    rate = st.row_series(ds, ix["row"], col=lambda c: c == "معدل التغير / سنوي")
    ix = st.long(ix)
    p, v, c = last(ix, "month") or last(ix)
    sents = [dict(text=f"سجل الرقم القياسي للإنتاج الصناعي ل{an(name)} {num(v, 1)} نقطة في {plabel(p)}.", refs=[ref(ix, p, v, c, "index")])]
    items, heads = [ix], []
    if rate:
        rv, rc = at(rate, p)
        if rv is not None:
            sents.append(dict(text=f"{verb(rv)} الرقم القياسي بنسبة {num(abs(rv), 1)}% مقارنة بالشهر نفسه من العام السابق ({plabel(prev_year(p))}).", refs=[ref(rate, p, rv, rc, "annual_change")]))
            items.append(rate)
            heads.append(dict(key="production", text=f"رقم قياسي للإنتاج الصناعي {num(v, 1)} نقطة في {plabel(p)} ({verb(rv)} {num(abs(rv), 1)}% عن الشهر نفسه من العام السابق)",
                              refs=[ref(ix, p, v, c, "index"), ref(rate, p, rv, rc, "annual_change")]))
            gen = st.row_series(ds, "الرقم القياسي العام", col=lambda c_: c_ == "المؤشر")
            grate = st.row_series(ds, "الرقم القياسي العام", col=lambda c_: c_ == "معدل التغير / سنوي")
            gv, gc = at(grate, p) if grate else (None, None)
            if gv is not None and sid != "x":
                sents.append(dict(text=f"{R.COMPARE_PREFIX}{verb(gv)} الرقم القياسي العام للإنتاج الصناعي بنسبة {num(abs(gv), 1)}% في الفترة نفسها.", refs=[ref(grate, p, gv, gc, "general_annual_change")], kind="compare"))
                items.append(grate)
    note = None
    if sid in ("B", "B_oil"):
        note = "صف التعدين في جدول الرقم القياسي للإنتاج الصناعي هو صف «استخراج النفط الخام والغاز الطبيعي» نفسه (الجدول لا ينشر صفاً آخر للتعدين)."
    chart = chart_line(f"الرقم القياسي للإنتاج الصناعي: {name}", "نقطة", [ix], ix["ds"], st, None, why="هل يرتفع الإنتاج أم ينخفض؟ الرقم القياسي الشهري.", labels=[name])
    return dict(id="production", title=SECTION_TITLE["production"], status="ok", sentences=sents, chart=chart, items=items, note=note, heads=heads, owner=("B_oil" if sid == "B" else None))


def monthly(item):
    return [(p, v, c) for p, v, c in item["pts"] if kind_of(p) == "month"]


PRICE_PAIRS = [("producer-price-index-for_2-2", "producer-price-index-for_2-3", "الرقم القياسي لأسعار المنتجين"),
               ("producer-price-index-for_3-2", "producer-price-index-for_3-3", "الرقم القياسي لأسعار المنتجين"),
               ("consumer-price-index_5-1", "consumer-price-index_5-2", "الرقم القياسي لأسعار المستهلكين")]
WDS = "wholesale-price-index_1-1"


def price_rows(st, sid, ds, col=None):
    """One series per row label (the one with the latest month), extended to its longest history, current to the table's last month with at least 13 months."""
    t = st.table(ds)
    tmax = max((q for q in (t["periods"] if t else []) if kind_of(q) == "month"), default=None, key=pkey)
    byrow = {}
    for x in st.rows(ds, sid, col=col, measure="index"):
        m = monthly(x)
        if m and (x["row"] not in byrow or (pkey(m[-1][0]), len(m)) > byrow[x["row"]][0]):
            byrow[x["row"]] = ((pkey(m[-1][0]), len(m)), x)
    out = []
    for _, x in byrow.values():
        x = st.long(x)
        m = monthly(x)
        if len(m) >= 13 and m[-1][0] == tmax:
            out.append(x)
    return out


def sec_prices(st, sec):
    sid, name = sec["id"], sec["short_ar"]
    got = []
    for idx_ds, rate_ds, title in PRICE_PAIRS:
        rows = price_rows(st, sid, idx_ds)
        best = [x for x in rows if x["mt"] != "part_of_broader_group"] or best_types(rows)      # the activity's own items; a broader group only when nothing else exists
        best.sort(key=lambda x: RANK[x["mt"]])
        for x in best[:4]:
            got.append((idx_ds, rate_ds, title, x, st.row_series(rate_ds, x["row"], measure="rate")))
    for x in best_types(price_rows(st, sid, WDS, col=lambda c: c.startswith("الأرقام القياسية")))[:4]:
        pl = monthly(x)[-1][0]
        rts = [r for r in st.rows(WDS, sid, col=lambda c: "مقارنة مع" in c, measure="rate") if r["row"] == x["row"] and r["base"] == prev_year(pl)]
        got.append((WDS, WDS, "الرقم القياسي لأسعار الجملة", x, st.long(rts[0]) if rts else None))
    if not got:
        return na("prices", R.REASONS["prices"])
    sents, items, tags = [], [], []
    order = ["producer-price-index-for_2-2", "producer-price-index-for_3-2", "wholesale-price-index_1-1", "consumer-price-index_5-1"]
    ranked = sorted(got, key=lambda g: (RANK[g[3]["mt"]], order.index(g[0])))[:4]
    # a total is never printed beside its own component as if they were separate: per table, the exact row first, its sub-items right after it as «منها»
    groups = collections.OrderedDict()
    for g in ranked:
        groups.setdefault(g[0], []).append(g)
    for g in ranked:
        if g[0].startswith("consumer-price-index"):
            g[3]["code"] = st.code(g[0], g[3]["row"])
    ordered = []
    for ds_g in groups.values():
        grp = sorted(ds_g, key=lambda g: RANK[g[3]["mt"]])
        pool = [g[3] for g in grp]
        tops = [g for g in grp if parent_in(g[3], pool) is None]
        for g in tops:
            ordered.append(g)
            ordered += [h for h in grp if parent_in(h[3], pool) is g[3]]
        ordered += [h for h in grp if h not in ordered]
    ranked = ordered
    totals = {g[0] for g in ranked if g[3]["mt"] == "exact"}
    pool_all = [g[3] for g in ranked]
    for idx_ds, rate_ds, title, x, rt in ranked:
        p, v, c = monthly(x)[-1]
        scope, tail = scope_of(x, name)
        comp_line = (x["mt"] == "sub_activity" and idx_ds in totals) or parent_in(x, pool_all) is not None
        t = f"{title} {scope}{tail} هو {num(v, 1)} نقطة في {plabel(p)}"
        if comp_line:
            t = f"منها {title} {scope}{tail} هو {num(v, 1)} نقطة في {plabel(p)}"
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
        sents.append(dict(text=t + ".", refs=refs, computed=comp, broader=broader_tag(x), **(dict(component=True) if comp_line else {})))
        items.append(x)
        if broader_tag(x):
            tags.append(x["row"])
    long = [g for g in ranked if len(monthly(g[3])) >= 13][:3]
    chart = None
    if long:
        chart = chart_line("الأرقام القياسية للأسعار المرتبطة بالنشاط", "نقطة", [g[3] for g in long], long[0][0], st, None,
                           labels=[f"{g[2].replace('الرقم القياسي لأسعار ', '')}: {g[3]['row']}" for g in long], why="كيف تتغير الأسعار المرتبطة بهذا النشاط؟ الأرقام القياسية الشهرية.")
    status = "ok" if ranked[0][3]["mt"] != "part_of_broader_group" else "broader"
    return dict(id="prices", title=SECTION_TITLE["prices"], status=status, broader=sorted(set(tags)) or None, sentences=sents, chart=chart, items=items)


TRADE_DS = ["international-trade-in-goods_2", "international-trade-in-goods_7-3"]
SERV_DS = [("international-trade-in-services_export", "international-trade-in-services_import")]


def sec_trade(st, sec):
    sid, name = sec["id"], sec["short_ar"]
    cand = []
    for ds in TRADE_DS:
        for e in st.rows(ds, sid, col=lambda c: c.startswith("صادرات"), measure="level"):
            im = st.row_series(ds, e["row"], col=lambda c: c.startswith("واردات"), measure="level")
            cand.append((ds, st.long(e), im))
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
            serv.append((exd, st.long(e), st.row_series(imd, e["row"], measure="level")))
    sb = min((RANK[c[1]["mt"]] for c in serv), default=None)
    serv = [c for c in serv if RANK[c[1]["mt"]] == sb]
    serv.sort(key=lambda c: -(last(c[1]) or (0, 0, 0))[1])
    serv = serv[:1] if sb == 2 else serv[:2]
    if not picks and not serv:
        return na("trade", R.REASONS["trade"])
    sents, items, tags, heads = [], [], [], []
    pool = [c[1] for c in picks]
    child_of = {id(c[1]): parent_in(c[1], pool) for c in picks}
    tops = [c for c in picks if child_of[id(c[1])] is None][:3]
    ordered = []
    for c in tops:
        ordered.append((c, False))
        kid = [d for d in picks if child_of[id(d[1])] is c[1]]
        ordered += [(d, True) for d in kid[:1]]            # a total is followed by its own largest component, indented «منها»
    picks = [c for c, _ in ordered]
    for (ds, e, im), is_comp in ordered:
        k = "month" if last(e, "month") else None
        p, v, c = last(e, k)
        scope, tail = scope_of(e, name)
        t = f"بلغت صادرات السعودية من «{e['row']}»{tail} {mn(v)} في {plabel(p)}"
        if e["mt"] == "part_of_broader_group":
            t = f"بلغت صادرات السعودية {scope} {mn(v)} في {plabel(p)}{tail}"
        if is_comp:
            t = f"منها «{e['row']}»{tail}: بلغت صادراتها {mn(v)} في {plabel(p)}"
        refs = [ref(e, p, v, c, "exports")]
        if im and at(im, p)[0] is not None:
            iv, ic = at(im, p)
            t += f"، بينما بلغت الواردات {mn(iv)}"
            refs.append(ref(im, p, iv, ic, "imports")); items.append(im)
        q = prev_year(p)
        pv, pc = at(e, q)
        if pv:
            ch = (v / pv - 1) * 100
            t += f"؛ وفي {plabel(q)} بلغت الصادرات {mn(pv)}، أي أنها {verbf(ch)} بنسبة {num(abs(ch), 1)}% (محسوبة من الرقمين المنشورين)"
            refs.append(ref(e, q, pv, pc, "exports_year_ago"))
        sents.append(dict(text=t + ".", refs=refs, computed=bool(pv), broader=broader_tag(e), **(dict(component=True) if is_comp else {})))
        if not heads:
            heads.append(dict(key="trade", text=f"صادرات بقيمة {mn(v)} في {plabel(p)}", refs=[ref(e, p, v, c, "exports")]))
        items.append(e)
        if broader_tag(e):
            tags.append(e["row"])
    for exd, e, im in serv:
        p, v, c = last(e)
        scope, tail = scope_of(e, name)
        t = f"بلغت صادرات الخدمات «{e['row']}»{tail} {mn(v)} في {plabel(p)}"
        if e["mt"] == "part_of_broader_group":
            t = f"بلغت صادرات الخدمات {broad_clause(e)}{tail} {mn(v)} في {plabel(p)}"
        refs = [ref(e, p, v, c, "service_exports")]
        if im and at(im, p)[0] is not None:
            iv, ic = at(im, p)
            t += f"، والواردات {mn(iv)}"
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
        chart = chart_line(f"الصادرات والواردات: {e['row']}", "مليون ريال", its, ds, st, None, labels=["الصادرات", "الواردات"][:len(its)],
                           why="كم تصدّر السعودية وتستورد من هذه المجموعة؟ القيم الشهرية بالمليون ريال.")
    top_mt = (picks[0][1]["mt"] if picks else serv[0][1]["mt"])
    return dict(id="trade", title=SECTION_TITLE["trade"], status="ok" if top_mt != "part_of_broader_group" else "broader", broader=sorted(set(tags)) or None, sentences=sents, chart=chart, items=items, heads=heads)


RBL_NAT, RBL_REG = "register-labour-market_3-8", "register-labour-market_3-9"


def rbl_rows(st, sid, ds, col):
    return best_types(st.rows(ds, sid, col=col, measure="level"))


def sec_employment(st, sec):
    sid, name = sec["id"], sec["short_ar"]
    tot = rbl_rows(st, sid, RBL_NAT, lambda c: c == "الجنسية / الإجمالي")
    if not tot:
        return na("employment", R.REASONS["employment"])
    t = st.long(tot[0])
    sau = st.row_series(RBL_NAT, t["row"], col=lambda c: c == "الجنسية / السعوديون / الإجمالي", measure="level")
    p, v, c = last(t)
    where_ = broad_clause(t) if t["mt"] == "part_of_broader_group" else f"في «{t['row']}»"
    sents = [dict(text=f"بلغ عدد المشتركين على رأس العمل {where_} {num(v)} مشتركاً في {plabel(p)}.", refs=[ref(t, p, v, c, "total")], broader=broader_tag(t))]
    heads = [dict(key="employment", text=f"{num(v)} مشتركاً على رأس العمل في {plabel(p)}", refs=[ref(t, p, v, c, "total")])]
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
    tag = broader_tag(t)
    its = [t] + ([sau] if sau else [])
    chart = chart_line(f"المشتركون على رأس العمل: {t['row']}", "مشترك", its, RBL_NAT, st, None, labels=["الإجمالي", "السعوديون"][:len(its)], why="كم عدد العاملين في هذا النشاط، وكم منهم سعوديون؟ أرقام الإحصاءات السجلية لكل ربع.")
    return dict(id="employment", title=SECTION_TITLE["employment"], status="broader" if tag else "ok", broader=[tag] if tag else None, sentences=sents, chart=chart, items=items, heads=heads)


def sec_where(st, sec):
    sid, name = sec["id"], sec["short_ar"]
    tot = rbl_rows(st, sid, RBL_REG, lambda c: c == "المنطقة الإدارية / الإجمالي")
    if not tot:
        return na("where", R.REASONS["where"])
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
    where_ = broad_clause(t) if t["mt"] == "part_of_broader_group" else f"في «{t['row']}»"
    sents = [dict(text=f"في {plabel(p)} تركّز العدد الأكبر من المشتركين {where_} في {parts[0]}" + ("، ثم " + "، ثم ".join(parts[1:]) if len(parts) > 1 else "") + ".",
                  refs=[ref(r[3], p, r[1], r[2], "region") for r in top] + [ref(t, p, v, c, "total")], computed=True, broader=broader_tag(t))]
    chart = dict(kind="bars", title=f"المشتركون حسب المنطقة الإدارية: {t['row']}", unit="مشترك", period=p, span=plabel(p), int=True, bars=[dict(label=r[0], value=r[1]) for r in regs],
                 why="أين يعمل المشتركون في هذا النشاط؟", note=REGION_NOTE, source=dict(file=None, sheet=t["sheet"], release=st.meta.get(RBL_REG, {}).get("release_date"), dataset=RBL_REG))
    tag = broader_tag(t)
    return dict(id="where", title=SECTION_TITLE["where"], status="broader" if tag else "ok", broader=[tag] if tag else None, sentences=sents, chart=chart, items=[t] + [r[3] for r in regs], note=REGION_NOTE)


def sec_confidence(st, sec):
    sid, name = sec["id"], sec["short_ar"]
    bci = "business-confidence-index-for_2"
    r = st.rows(bci, sid, types=("exact",))
    if not r:
        return na("confidence", R.REASONS["confidence"])
    x = st.long(r[0])
    p, v, c = last(x)
    q = prev_period(p)
    pv, pc = at(x, q)
    t = f"سجل مؤشر ثقة الأعمال ل{an(name)} {num(v, 1)} نقطة في {plabel(p)}"
    refs = [ref(x, p, v, c, "bci")]
    comp = False
    if pv is not None:
        d = v - pv
        t += f"، {mverb(d)} بمقدار {num(abs(d), 1)} نقطة عن {plabel(q)} (محسوبة من الرقمين المنشورين)"
        refs.append(ref(x, q, pv, pc, "bci_prev")); comp = True
    gen = st.row_series(bci, "مؤشر ثقة الأعمال العام")
    gv, gc = at(gen, p) if gen else (None, None)
    sents = [dict(text=t + ".", refs=refs, computed=comp)]
    if gv is not None:
        sents.append(dict(text=f"{R.COMPARE_PREFIX}سجل المؤشر العام لثقة الأعمال {num(gv, 1)} نقطة في الفترة نفسها.", refs=[ref(gen, p, gv, gc, "bci_general")], kind="compare"))
    its = [x] + ([gen] if gen else [])
    chart = chart_line(f"مؤشر ثقة الأعمال: {name}", "نقطة", its, bci, st, None, labels=[name, "المؤشر العام"][:len(its)], why="هل ترتفع ثقة الشركات أم تتراجع؟ القيمة الشهرية للمؤشر.")
    return dict(id="confidence", title=SECTION_TITLE["confidence"], status="ok", sentences=sents, chart=chart, items=its)


BUILDERS = dict(what=sec_what, size=sec_size, production=sec_production, prices=sec_prices, trade=sec_trade, employment=sec_employment, where=sec_where, confidence=sec_confidence)


# ------------------------------------------------------------------ one sector
def _sig(s):
    """What a sentence's first figure is: its period and value (two rows of one table with the same number are the same figure)."""
    return tuple((r[3], round(float(r[4]), 6)) for r in s["refs"][:1])


def build_sector(st, sec, with_parent=True):
    sid = sec["id"]
    sections, books, opening_pool = [], {}, {}
    parent = sec.get("parent")
    kids = [x for x in st.sectors if x.get("parent") == sid]
    for k in SECTION_ORDER:
        out = BUILDERS[k](st, sec)
        own_missing = out["status"] == "missing"
        if own_missing and parent and k != "what":
            own_fig = R.PARENT_OWNER.get((k, parent))
            psec = st.by_id[parent]
            po = BUILDERS[k](st, psec)
            if own_fig and own_fig[0] != sid and po["status"] != "missing":
                out = na(k, f"لا تنشره الهيئة لهذا النشاط: {own_fig[1]}، فرقم التعدين العام هو رقم النشاط الفرعي «{st.by_id[own_fig[0]]['name_ar']}» وليس هذا النشاط")
            elif po["status"] != "missing":
                po["status"] = "broader"
                po["broader"] = [psec["name_ar"]]
                po["fallback_from"] = parent
                po["heads"] = []
                lead = f"لا تنشر الهيئة هذا النشاط الفرعي منفصلاً؛ الرقم التالي لنشاط «{psec['name_ar']}» كله: "
                po["sentences"] = [dict(s, broader=psec["name_ar"], text=(lead + s["text"]) if i == 0 else s["text"]) for i, s in enumerate(po["sentences"])]
                out = po
        if kids and k != "what":                # a parent page: the total first, then every sub-activity under its own name, always in the same child order
            kid_status, kid_tags, kid_chart = [], [], None
            notes_at, tail_lines, missing_lines = collections.defaultdict(list), [], []
            parent_has = out["status"] != "missing"
            mine = {}
            for i, x in enumerate(out["sentences"]):
                if x["refs"]:
                    mine.setdefault(_sig(x), i)
            for kd in kids:                      # `kids` keeps the order of the sector list: the child order is fixed on every page
                ko = BUILDERS[k](st, kd)
                kid_status.append(ko["status"])
                nm = kd["short_ar"]
                if ko["status"] == "missing":
                    own_fig = R.PARENT_OWNER.get((k, sid))
                    if parent_has and own_fig and own_fig[0] != kd["id"]:
                        why = R.OWNER_REASON % own_fig[1]
                    elif parent_has:
                        why = R.SUB_UNDER_PARENT % sec["short_ar"]
                    else:
                        why = ko["missing_line"]
                    missing_lines.append(dict(text=f"{nm}: {why}.", refs=[], group=nm, group_id=kd["id"], missing=True, kind="note"))
                    continue
                kid_chart = kid_chart or ko.get("chart")
                if ko.get("broader"):
                    kid_tags += ko["broader"]
                own = [x for x in ko["sentences"] if x["refs"] and x.get("kind") != "compare"]       # the economy-wide comparison line is the parent's, not the child's
                hit = sorted({mine[_sig(x)] for x in own if _sig(x) in mine})
                fresh = [x for x in own if _sig(x) not in mine][:2]
                for i in hit:                    # a parent line that is this child's figure: the note sits directly under that very line
                    notes_at[i].append(dict(text=f"{nm}: هو الرقم نفسه الوارد أعلاه.", refs=[], group=nm, group_id=kd["id"], kind="note"))
                for x in fresh:
                    tail_lines.append(dict(x, text=f"{nm}: {x['text']}", group=nm, group_id=kd["id"]))
            if own_missing and any(x != "missing" for x in kid_status):
                out = dict(out, status="ok", sentences=[dict(text=f"لا تنشر الهيئة رقماً ل{an(sec['short_ar'])} كله في هذا القسم؛ وفي ما يلي أنشطته الفرعية.", refs=[], kind="note")],
                           chart=kid_chart, missing_line=None)
            lines = tail_lines + missing_lines
            if out["status"] != "missing":
                merged = []
                for i, x in enumerate(out["sentences"]):
                    merged.append(x)
                    merged += notes_at.get(i, [])
                out["sentences"] = merged + lines
                if kid_tags:
                    out["status"] = "broader"
                    out["broader"] = sorted(set((out.get("broader") or []) + kid_tags))
            elif lines:
                out["lines_only"] = lines
        books[k] = out.get("items", [])
        for h in out.pop("heads", []):
            opening_pool.setdefault(h["key"], h)
        out.pop("items", None)
        out.pop("owner", None)
        tr = TRANSITION.get(k)
        if tr and out["status"] != "missing" and out["sentences"] and out["sentences"][0]["refs"]:
            s0 = out["sentences"][0]
            out["sentences"][0] = dict(s0, text=f"{tr} {s0['text']}")
        sections.append(out)
    avail = sum(1 for s in sections if s["id"] != "what" and s["status"] != "missing")
    order = [k for k in ("size", "growth", "employment", "production", "trade") if k in opening_pool][:3]
    opening = None
    if order:
        refs = [r for k in order for r in opening_pool[k]["refs"]]
        opening = dict(text=f"أبرز الأرقام ل{an(sec['short_ar'])}: " + "؛ ".join(opening_pool[k]["text"] for k in order) + ".", refs=refs,
                       computed=any(opening_pool[k].get("computed") for k in order))
    return dict(id=sid, name_ar=sec["name_ar"], short_ar=sec["short_ar"], name_en=sec["name_en"], isic=sec["isic"], parent=parent, opening=opening,
                coverage=dict(available=avail, total=DATA_SECTIONS, text=f"متوفر {avail} من {DATA_SECTIONS} أقسام"), sections=sections), books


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
            ws.append(["الاسم المختصر", story["short_ar"]]); ws.append(["الاسم الرسمي بالعربية", story["name_ar"]]); ws.append(["الاسم بالإنجليزية", story["name_en"]]); ws.append(["رمز ISIC4", story["isic"]])
            ws.append(["التعريف (UN ISIC Rev. 4)", s["definition"]["text_en"]]); ws.append(["مصدر التعريف", s["definition"]["source"]])
            continue
        ws = wb.create_sheet(s["title"][:31])
        ws.append(["السلسلة", "نوع المطابقة", "الجدول", "الورقة", "الفترة", "القيمة", "الوحدة", "الخلية في ملف الهيئة"])
        seen = set()
        for it in books.get(k, []):
            key = (it["ds"], it["i"])
            if key in seen:
                continue
            seen.add(key)
            for p, v, c in it["pts"]:
                ds_, sh_ = it.get("psrc", {}).get(p, (it["ds"], it["sheet"]))
                ws.append([it["raw"], MATCH_AR[it["mt"]] if it.get("mt") else "", ds_, sh_, p, v, it["unit"], c])
                meta = st.meta.get(ds_, {})
                sources.append([s["title"], ds_, meta.get("publication_title_ar", ""), meta.get("release_date", ""), sh_])
        for c in ws[1]:
            c.font = Font(bold=True)
        ws.column_dimensions["A"].width = 60
        ws.sheet_view.rightToLeft = True
        if s["status"] == "broader":
            ws.append([]); ws.append(["ملاحظة", "بعض الأرقام هنا ضمن مجموعة أوسع من هذا النشاط: " + "، ".join(s.get("broader") or [])])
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


# ------------------------------------------------------------------ J: labels the sector map cannot place
def review_unmapped():
    """Round 11, J. The label map is rebuilt from the stored tables on every real run (never in the release test, which must not write the repository); a label that maps to no activity goes to
    docs/sector_review.xlsx, and a label not reported before is flagged in catalog/sector_run_report.json (the collector prints it in the run report)."""
    from gastat import sector_build
    live = not os.environ.get("GASTAT_OUT")
    if live:
        sector_build.write_outputs()
    m = json.loads((ROOT / "catalog" / "sector_map.json").read_text(encoding="utf-8"))
    unresolved = sorted(f"{e['family']} | {e['label']}" for e in m["labels"] if e["status"] == "unresolved")
    seen_p = ROOT / "catalog" / "sector_review_seen.json"
    seen = set(json.loads(seen_p.read_text(encoding="utf-8")).get("seen", [])) if seen_p.exists() else set()
    new = [x for x in unresolved if x not in seen]
    if live and (new or not seen_p.exists()):
        seen_p.write_text(json.dumps(dict(note="Labels already reported as not mapped to an economic activity (see docs/sector_review.xlsx).", seen=sorted(seen | set(unresolved))), ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    rep = dict(unmapped=len(unresolved), new_unmapped=new, review_sheet="docs/sector_review.xlsx")
    (OUT / "catalog").mkdir(parents=True, exist_ok=True)
    (OUT / "catalog" / "sector_run_report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if new:
        print(f"FLAG: {len(new)} label(s) not mapped to any economic activity since the last run (docs/sector_review.xlsx):", "; ".join(new[:10]))
    return rep


# ------------------------------------------------------------------ Round 12: the audit file says exactly what the pages publish; the sentence review workbook
def publish_audit(stories):
    """catalog/broader_audit.json with, for every kept wider-group decision, the pages and sections that publish it (`published_on`; empty = kept in the map but shown nowhere)."""
    src = ROOT / "catalog" / "broader_audit.json"
    audit = json.loads(src.read_text(encoding="utf-8"))
    where = collections.defaultdict(set)
    for story in stories:
        for sec in story["sections"]:
            if sec.get("fallback_from"):                # the whole-parent fallback names the parent activity, not a wider-group label
                continue
            for x in sec["sentences"]:
                if x.get("broader"):
                    fam_ = re.sub(r"_[\d\-A-Za-z]+$", "", x["refs"][0][0]) if x.get("refs") else None
                    where[(x.get("group_id") or story["id"], clean_label(x["broader"]), fam_)].add(f"{story['id']}/{sec['id']}")
    for d in audit["decisions"]:
        d.pop("published_on", None)
        if d["kept"]:
            d["published_on"] = sorted(where.get((d["sector"], clean_label(d["label"]), d["family"]), []))
    audit["published"] = sum(1 for d in audit["decisions"] if d.get("published_on"))
    audit["kept_not_published"] = sum(1 for d in audit["decisions"] if d["kept"] and not d.get("published_on"))
    audit["note"] = ("Every mapping of a label that is wider than a sector (part_of_broader_group) with the containment decision of gastat/sector_rules.py: kept=false means the mapping was removed. "
                     "published_on lists the pages (sector/section) whose sentences show a kept decision; an empty list means kept in the map but not shown.")
    (OUT / "catalog").mkdir(parents=True, exist_ok=True)
    out = OUT / "catalog" / "broader_audit.json"
    text = json.dumps(audit, ensure_ascii=False, indent=0) + "\n"
    if not out.exists() or out.read_text(encoding="utf-8") != text:
        out.write_text(text, encoding="utf-8")
    return audit


def sentence_rows(stories):
    """Every sentence of every page as a row: activity, section, kind, sentence, source cells, status."""
    rows, reasons = [], collections.defaultdict(set)
    kind_ar = dict(definition="تعريف", rank="ترتيب", compare="مقارنة", note="ملاحظة")
    status_ar = dict(ok="متوفر", broader="ضمن مجموعة أوسع", missing="غير منشور")
    for st in stories:
        who = f"{st['short_ar']} ({st['id']})"
        if st.get("opening"):
            rows.append([who, "أبرز الأرقام", "ملخص", st["opening"]["text"], refs_text(st["opening"]["refs"]), "متوفر"])
        for sec in st["sections"]:
            stat = status_ar[sec["status"]]
            if sec["status"] == "missing":
                rows.append([who, sec["title"], "سبب عدم النشر", sec["missing_line"], "", stat])
                reasons[sec["missing_line"]].add(who)
            for x in sec["sentences"]:
                kind = "سطر نشاط فرعي: " + x["group"] if x.get("group") else ""
                if x.get("missing"):
                    k, stt = "سبب عدم النشر (نشاط فرعي)", "غير منشور"
                    reasons[x["text"].split(": ", 1)[1].rstrip(".")].add(who)
                elif x.get("component"):
                    k, stt = "منها (مكوّن)", stat
                else:
                    k, stt = kind_ar.get(x.get("kind"), "جملة"), stat
                rows.append([who, sec["title"], k if not kind or x.get("missing") else f"{k} | {kind}", x["text"], refs_text(x.get("refs", [])), stt])
            ch = sec.get("chart")
            if ch and ch.get("why"):
                rows.append([who, sec["title"], "وصف الرسم", ch["why"], "", stat])
            if sec.get("note"):
                rows.append([who, sec["title"], "ملاحظة القسم", sec["note"], "", stat])
    return rows, reasons


def refs_text(refs):
    return " ; ".join(f"{r[0]} / ورقة {r[1]} / {r[2]} / {r[3]} = {r[4]}" for r in refs)


def write_review(stories):
    """docs/sector_sentences_review.xlsx: every sentence of the 23 pages (rewritten only when its content changes), the list of reasons, and the findings of the template scan."""
    from openpyxl import Workbook, load_workbook
    from openpyxl.styles import Font
    rows, reasons = sentence_rows(stories)
    claims = [list(c) for c in R.TEMPLATE_CLAIMS]
    path = ROOT / "docs" / "sector_sentences_review.xlsx"
    head = ["النشاط", "القسم", "النوع", "الجملة", "الخلايا المرجعية (جدول / ورقة / خلية / فترة = قيمة)", "الحالة"]
    reason_rows = [[r, len(w), "، ".join(sorted(w))] for r, w in sorted(reasons.items())]
    if path.exists():
        try:
            wb0 = load_workbook(path, read_only=True)
            same = (list(wb0["الجمل"].iter_rows(min_row=2, values_only=True)) == [tuple(r) for r in rows]
                    and list(wb0["أسباب عدم النشر"].iter_rows(min_row=2, values_only=True)) == [tuple(r) for r in reason_rows]
                    and list(wb0["ادعاءات القوالب"].iter_rows(min_row=2, values_only=True)) == [tuple(r) for r in claims])
            wb0.close()
            if same:
                return len(rows)
        except Exception:
            pass
    wb = Workbook()
    ws = wb.active
    ws.title = "الجمل"
    ws.append(head)
    for r in rows:
        ws.append(r)
    ws2 = wb.create_sheet("أسباب عدم النشر")
    ws2.append(["السبب", "عدد الصفحات", "الصفحات"])
    for r in reason_rows:
        ws2.append(r)
    ws3 = wb.create_sheet("ادعاءات القوالب")
    ws3.append(["الموضع", "الادعاء", "الحالة", "المصدر أو الإجراء"])
    for r in claims:
        ws3.append(r)
    for w in wb.worksheets:
        for c in w[1]:
            c.font = Font(bold=True)
        w.sheet_view.rightToLeft = True
        w.column_dimensions["A"].width = 34
        w.column_dimensions["B"].width = 40
        w.column_dimensions["C"].width = 30
        w.column_dimensions["D"].width = 120
    wb.properties.creator = "GASTAT Data Monitor"
    wb.properties.created = dt.datetime(2026, 1, 1)
    wb.properties.modified = dt.datetime(2026, 1, 1)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return len(rows)


# ------------------------------------------------------------------ the whole build
def main():
    from gastat import webdata
    review_unmapped()
    st = Store()
    WEB.mkdir(parents=True, exist_ok=True)
    index = []
    now = webdata.now_iso()
    changed = 0
    keep = {"index.json"}
    stories = []
    for sec in st.sectors:
        story, books = build_sector(st, sec)
        stories.append(story)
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
        index.append(dict(id=sec["id"], name_ar=sec["name_ar"], short_ar=sec["short_ar"], name_en=sec["name_en"], isic=sec["isic"], parent=sec.get("parent"),
                          children=[x["id"] for x in st.sectors if x.get("parent") == sec["id"]],
                          terms=sorted({norm(t) for t in [sec["name_ar"], sec["short_ar"], sec["name_en"], *sec["synonyms_ar"], *sec["names_in_gastat_tables"]] if t}),
                          sections=have, sections_total=len(SECTION_ORDER), coverage=story["coverage"]["text"]))
    webdata.jdump(WEB / "index.json", dict(generated_at=now, note="Activity index for the search box: `terms` are normalised (gastat.grid.norm) names and synonyms.", sectors=index))
    for stale in WEB.iterdir():
        if stale.name not in keep:
            stale.unlink()
    publish_audit(stories)
    if not os.environ.get("GASTAT_OUT"):
        write_review(stories)
    print("sector stories:", len(index), "activities,", changed, "changed;", len(st.conflicts), "series not joined (values differ in the shared periods)")


if __name__ == "__main__":
    main()
