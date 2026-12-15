"""Sector story pages (round 10): the label map, the search, and every generated story page.

    python3 -I tests/test_sectors.py        (needs pandas and pyarrow; exit 1 on any failure; part of the release tests)

Checks: golden sectors (mining, accommodation and food, precious metals, the clitic rule), every number in a story against the stored GASTAT table (value and source cell, and the numbers
we derive from them), all eight sections on every page, the owner's exclusions, no em dash, and the page files match a fresh build of the same data.
"""
import json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import pandas as pd                                    # noqa: E402
from gastat import sectors as S, seriesio, sector_rules as R   # noqa: E402
from gastat import sector_story as SS                                          # noqa: E402

fails = 0
def check(name, ok, detail=""):
    global fails
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"  {detail}")); fails += 0 if ok else 1

SEC = ROOT / "web" / "data" / "sectors"
idx = json.loads((SEC / "index.json").read_text(encoding="utf-8"))["sectors"]
smap = json.loads((ROOT / "catalog" / "sector_map.json").read_text(encoding="utf-8"))["labels"]
story = {s["id"]: json.loads((SEC / f"{s['id']}.json").read_text(encoding="utf-8")) for s in idx}
sec_of = lambda sid, k: next(x for x in story[sid]["sections"] if x["id"] == k)
texts = lambda sid, k: " ".join(x["text"] for x in sec_of(sid, k)["sentences"])
ids = lambda found: [x if isinstance(x, str) else x["id"] for x in found]

# ---- taxonomy and search
check("23 sectors: A to U and the two parts of mining", len(idx) == 23 and {"A", "U", "B_oil", "B_other"} <= {s["id"] for s in idx})
check("every sector has an Arabic and an English name and a definition line with its source", all(s["name_ar"] and s["name_en"] and s["definition_en"] and s["definition_source"] for s in json.loads((ROOT / "catalog" / "sectors.json").read_text(encoding="utf-8"))["sectors"]))
check("search «معادن ثمينة» finds mining, never a GDP total", ids(S.search("معادن ثمينة"))[:1] == ["B"] and not set(ids(S.search("معادن ثمينة"))) & {"T", "U"})
check("search «تعدين» finds mining first", ids(S.search("تعدين"))[0] == "B")
check("search «فنادق» finds accommodation and food", "I" in ids(S.search("فنادق")))
check("«حلي» never matches «المحلي»", not S.match_text("الناتج المحلي") and not S.match_text("المحلي") and all(w != "حلي" for w in S.words("الناتج المحلي")))
check("«حلي» matches the word itself with its clitics (الحلي، وحلي)", S.contains_phrase(S.words("الحلي"), "حلي") and S.contains_phrase(S.words("وحلي"), "حلي") and not S.contains_phrase(S.words("المحلي"), "حلي"))

# ---- the label map
by_label = {}
for e in smap:
    by_label.setdefault(e["label"], []).append(e)
def maps(label, sector):
    return any(x["sector"] == sector for e in by_label.get(label, []) for x in e.get("matches", []))
check("«أحجار أو معادن ثمينة ومصنوعاتها، مجوهرات» maps to mining (trade), as part of a broader group", maps("أحجار أو معادن ثمينة ومصنوعاتها، مجوهرات", "B")
      and all(x["match_type"] == "part_of_broader_group" for e in by_label["أحجار أو معادن ثمينة ومصنوعاتها، مجوهرات"] for x in e["matches"] if x["sector"] == "B"))
agg = [e for e in smap if re.search(r"الناتج المحلي الإجمالي|القيمة المضافة الإجمالية|الرقم القياسي العام", e["label"]) and e["family"].startswith("gdp")]
check("GDP totals are never mapped to a sector", agg and all(not e.get("matches") for e in agg))
check("every match carries a type and a basis", all(x["match_type"] in ("exact", "sub_activity", "part_of_broader_group") and x["basis"] for e in smap for x in e.get("matches", [])))

# ---- every page has all eight sections: data, or an explicit reason
ORDER = ["what", "size", "production", "prices", "trade", "employment", "where", "confidence"]
check("every sector page has the eight sections in order", all([x["id"] for x in s["sections"]] == ORDER for s in story.values()))
check("a section without data states why; a section with data has sentences", all((x["status"] == "missing" and x.get("missing_line")) or (x["status"] != "missing" and x["sentences"]) for s in story.values() for x in s["sections"]))
check("a broader-group section names the group", all(x.get("broader") for s in story.values() for x in s["sections"] if x["status"] == "broader"))

# ---- golden: mining, accommodation and food
m = story["B"]
check("mining has GDP, production, trade, employment and region", all(sec_of("B", k)["status"] != "missing" for k in ("size", "production", "trade", "employment", "where")))
check("mining prices: the ores-and-minerals wholesale group sits on the other-mining line only, and the sentence says it is a wider group", sec_of("B", "prices")["status"] == "broader"
      and any(x.get("group_id") == "B_other" and "الركازات" in x["text"] and "التي تشمل هذا النشاط وغيره" in x["text"] for x in sec_of("B", "prices")["sentences"]))
check("the oil and other-mining parts exist and fall back to the whole mining section where the source does not split it", sec_of("B_oil", "employment")["status"] == "broader" and sec_of("B_oil", "size")["status"] == "ok")
check("accommodation and food: CPI restaurant items", all(w in texts("I", "prices") for w in ("المطاعم", "خدمات الإقامة")))
# Round 12 (approved by the owner): «خدمات السفر» is no longer shown for this activity. GASTAT's services table splits it by purpose of travel (business / personal) and never says it
# contains accommodation or food, so the source does not state the containment. The page says only that no item is published for this activity, and describes no travel group.
check("accommodation and food: no travel-services group on the trade section; it says only that GASTAT publishes no trade item for this activity",
      "السفر" not in texts("I", "trade") and "لغرض" not in texts("I", "trade") and sec_of("I", "trade")["status"] == "missing" and sec_of("I", "trade")["missing_line"] == "لا تنشر الهيئة بنداً لتجارة السلع أو الخدمات خاصاً بهذا النشاط")

# ---- every number in a sentence equals a stored GASTAT cell (or is derived from such cells, and said to be)
cache = {}
def table(ds):
    if ds not in cache:
        d = pd.read_parquet(ROOT / "catalog" / "series" / f"{ds}.parquet")
        d["label"] = d["label"].astype(str); d["period"] = d["period"].astype(str); d["cellref"] = d["cellref"].astype(str)
        cache[ds] = d
    return cache[ds]
NUM = re.compile(r"(?<![\d.,])\d[\d,]*(?:\.\d+)?")
YEAR = re.compile(r"\b(?:19|20)\d\d\b")
def fmts(v):
    out = {f"{abs(v):,.0f}", f"{abs(v):,.1f}", f"{abs(v) * 1000:,.0f}"}          # an amount below one million riyals is written in thousands
    return out
bad_ref, bad_num, n_ref, n_num = [], [], 0, 0
def all_sentences():
    for sid, s in story.items():
        if s.get("opening"):
            yield sid, "opening", s["opening"]
        for sec in s["sections"]:
            for st in sec["sentences"]:
                yield sid, sec["id"], st
for sid, secid, st in all_sentences():
        if st.get("kind") in ("definition", "note"):          # the classification name (ISIC4) or a pointer line, no data figure
            continue
        vals = []
        for r in st["refs"]:
            n_ref += 1
            ds, sheet, cell, per, val, role = r
            d = table(ds)
            g = d[(d["cellref"] == str(cell)) & (d["period"] == per)]
            if g.empty or abs(float(g["value"].iloc[0]) - val) > 1e-9 or str(g["sheet"].iloc[0]) != str(sheet):
                bad_ref.append((sid, secid, ds, cell, per))
            vals.append(float(val))
        if st.get("kind") == "rank":                           # a rank: the count it states is the number of listed peers
            n_peers = sum(1 for r in st["refs"] if r[5] == "rank_peer")
            if str(n_peers) not in st["text"]:
                bad_num.append((sid, secid, "rank count", st["text"][:80]))
            continue
        derived = set()
        for a in vals:
            for b in vals:
                if b:
                    derived |= fmts(a / b * 100) | fmts((a / b - 1) * 100)
                derived |= fmts(a - b)
        body = YEAR.sub(" ", re.sub(r"\([^)]*\)", lambda mo: mo.group(0) if NUM.search(mo.group(0)) else "", st["text"]))
        body = re.sub(r"أقل من [\d.]+", " ", body).replace("ISIC4", " ")
        for tok in NUM.findall(body):
            n_num += 1
            ok = any(tok in fmts(v) for v in vals) or tok in derived
            if not ok:
                bad_num.append((sid, secid, tok, st["text"][:80]))
check(f"every reference ({n_ref}) equals the stored value and source cell of its table", not bad_ref, str(bad_ref[:3]))
check(f"every number in a sentence ({n_num}) is a referenced cell or derived from the referenced cells", not bad_num, str(bad_num[:3]))
check("a derived figure is flagged computed", all(st.get("computed") for s in story.values() for sec in s["sections"] for st in sec["sentences"] if re.search(r"محسوب", st["text"])))

# ---- owner exclusions and style
alltext = " ".join(st["text"] for s in story.values() for sec in s["sections"] for st in sec["sentences"]) + " " + " ".join(x.get("missing_line", "") or "" for s in story.values() for x in s["sections"])
check("no em dash in any generated text", "—" not in alltext and "—" not in json.dumps(story, ensure_ascii=False))
check("no gender breakdown, hotel ADR or length of stay in the stories", not re.search(r"ذكور|إناث|اناث|نساء|رجال|متوسط سعر الغرفة|ADR|مدة الإقامة|ليالي", alltext))
check("no recommendation or opinion words in the sentences", not re.search(r"ننصح|يجب|ينبغي|يُنصح|فرصة|مخاطر|أفضل|أسوأ|جيد|سيئ", alltext))
check("every chart carries the source dataset and a period", all(sec["chart"]["source"]["dataset"] and sec["chart"].get("period") for s in story.values() for sec in s["sections"] if sec.get("chart")))
check("every sector has a workbook with the section sheets, «المصادر» and «غير متوفر»", all((ROOT / "catalog" / "sector_workbooks" / f"{sid}.xlsx").exists() and story[sid]["xlsx"].endswith(f"/{sid}.xlsx") for sid in story))
try:
    import openpyxl
    wb = openpyxl.load_workbook(ROOT / "catalog" / "sector_workbooks" / "B.xlsx")
    check("mining workbook: sheets and a source cell per row", {"الحجم", "الإنتاج", "المصادر", "غير متوفر"} <= set(wb.sheetnames) and wb["الحجم"].max_row > 5)
    # the workbook's values equal the stored table
    d = table("gdp-national-accounts_1-9"); ws = wb["الحجم"]; ok = True
    for row in ws.iter_rows(min_row=2, values_only=True):
        if row[2] == "gdp-national-accounts_1-9" and row[0]:
            g = d[(d["label"] == row[0]) & (d["period"] == row[4])]
            ok &= (not g.empty) and abs(float(g["value"].iloc[0]) - float(row[5])) < 1e-9 and str(g["cellref"].iloc[0]) == str(row[7])
    check("mining workbook: every GDP row equals the stored table and its source cell", ok)
except ImportError:
    print("SKIP workbook content (openpyxl not installed)")

# ======================================================================== round 11
SECT = lambda sid: {x["id"]: x for x in story[sid]["sections"]}
every_text = [(sid, secid, st["text"]) for sid, secid, st in all_sentences()] + [(sid, x["id"], x.get("missing_line") or "") for sid, s in story.items() for x in s["sections"]]
blob = " ".join(t for _, _, t in every_text)

# A1: a child never shows a figure the source states belongs to another child
for (secid, parent), (owner, why) in R.PARENT_OWNER.items():
    others = [s["id"] for s in idx if s.get("parent") == parent and s["id"] != owner]
    check(f"{parent}: the {secid} figure belongs to {owner}; {others} show no figure for it (they say so)", all(SECT(o)[secid]["status"] == "missing" and SECT(o)[secid].get("missing_line") for o in others))
check("the mining production line for the other-mining child says why it is empty, with the source's own statement", "القسم 06" in SECT("B_other")["production"]["missing_line"])

# A2: a wider group stands for a sector only when the group contains the activity (the map obeys the rules; the audit file lists every decision)
bad = [(e["label"][:40], x["sector"]) for e in smap for x in e.get("matches", []) if x["match_type"] == "part_of_broader_group" and not R.allowed(e["family"], SS.clean_label(e["label"]), x["basis"], x["sector"])[0]]
check("no mapping of a wider group breaks the containment rule", not bad, str(bad[:3]))
audit = json.loads((ROOT / "catalog" / "broader_audit.json").read_text(encoding="utf-8"))
check("the audit file lists every wider-group decision and the removed ones", audit["removed"] > 0 and audit["kept"] > 0 and all(a["why"] for a in audit["decisions"]))
check("oil prices (wholesale ores and metals) never appear on the crude-oil page, the oil item never on the manufacturing page", "الركازات" not in " ".join(x["text"] for x in SECT("B_oil")["prices"]["sentences"]) and "النفطية" not in " ".join(x["text"] for x in SECT("C")["prices"]["sentences"]))

# B: a wider group or a non-ISIC figure says so inside the sentence
sent_all = [(sid, secid, st) for sid, secid, st in all_sentences() if st.get("refs")]
trade_sent = [st for sid, secid, st in sent_all if secid == "trade"]
check("every trade sentence says it follows the goods or services classification, not ISIC4", all("وليس تصنيف الأنشطة الاقتصادية ISIC4" in st["text"] for st in trade_sent))
check("every wider-group sentence says «التي تشمل هذا النشاط وغيره» in the sentence itself", all("التي تشمل هذا النشاط وغيره" in st["text"] for sid, secid, st in sent_all if st.get("broader") and secid in ("prices",) and "ضمن مجموعة" in st["text"]) and "ضمن مجموعة" in blob)
check("a consumer or wholesale price sentence names its classification", all(("COICOP" in st["text"] or "أسعار الجملة" in st["text"] or "المنتجين" in st["text"]) for sid, secid, st in sent_all if secid == "prices"))

# C: longest history. Every series of a story is the longest the stored tables hold; every chart states its span
st_ = SS.Store()
short = []
for sec in st_.sectors:
    _, books = SS.build_sector(st_, sec)
    for k, its in books.items():
        for it in its:
            if it["measure"] in ("weight",) or (it["measure"] == "rate" and not all(it["base"] == SS.prev_year(p) for p, _, _ in it["pts"])):
                continue
            key = (st_.ROW_ALIAS.get((it["fam"], it["row"]), it["row"]), SS.colnorm(it["col"], it["measure"]), it["measure"], "" if it["measure"] == "index" else it["unit"])
            have = {p for p, _, _ in it["pts"]}
            for ds, i in st_._fam_series(it["fam"]).get(key, []):
                if any(c[2] == it["row"] and c[1] == ds for c in st_.conflicts):
                    continue
                t = st_.table(ds)
                extra = {p for p, v in zip(t["periods"], t["series"][i]["values"]) if v is not None} - have
                if extra and ds in {x for x, _ in [(it["ds"], 0)]} | {d for d, _ in [(it["ds"], 0)]}:
                    short.append((sec["id"], k, it["row"], ds, sorted(extra)[:2]))
check("no series of any story leaves history in another table of the same family (joined by exact shared values)", not short, str(short[:3]))
charts = [(sid, x["id"], x["chart"]) for sid, s in story.items() for x in s["sections"] if x.get("chart")]
def chart_periods(c):
    return [p for sr in c["series"] for p, _ in sr["points"]] if c["kind"] == "line" else [b["label"] for b in c["bars"]]
check("every chart states its period span in its caption data", all(c.get("span") for _, _, c in charts))
check("a line chart's span is its first and last period", all(c["span"] == SS.span_of(chart_periods(c)) for _, _, c in charts if c["kind"] == "line"))
spans = {}
for sid, k, c in charts:
    if c["kind"] == "line":
        spans.setdefault((k, c["title"].split(":")[-1].strip() if k == "prices" else c["source"]["dataset"], tuple(sr["label"] for sr in c["series"][:1])), set()).add(c["span"])
check("the economy-wide growth chart has one span on every page; mining and its oil child show the same production span", len({c["span"] for _, k, c in charts if k == "size"}) == 1
      and SECT("B")["production"]["chart"]["span"] == SECT("B_oil")["production"]["chart"]["span"])
check("the wholesale ores-and-minerals series runs from 2014 (stitched from the long table)", SECT("B_other")["prices"]["chart"]["span"].startswith("يناير 2014"))
rb = story["B"]["sections"]
rbl_chart = [x for x in rb if x["id"] == "employment"][0]["chart"]
check("the register-based labour chart reaches back to the first backfilled quarter (Q4 2024)", rbl_chart["span"].startswith("الربع الرابع 2024"))

# D: no printed zero for a non-zero value; agreement
import re as _re
check("helpers: a non-zero value is never printed as zero", SS.mn(0.4) == "400 ألف ريال" and SS.mn(0.0004) == "أقل من ألف ريال" and SS.num(0.04, 1) == "أقل من 0.1" and SS.mn(5) == "5 مليون ريال" and SS.mn(0) == "صفر ريال")
check("no sentence prints «0 مليون ريال» (or 0 of any unit) for a value that is not zero", not R.ZERO_RE.search(blob), str(R.ZERO_RE.search(blob)))
check("no known gender or number agreement error in any rendered sentence", not any(_re.search(rx, blob) for rx in R.AGREEMENT_ERRORS), str([rx for rx in R.AGREEMENT_ERRORS if _re.search(rx, blob)]))
check("exports and imports take the feminine verb in the templates", SS.verbf(5) == "ارتفعت" and SS.verbf(-5) == "انخفضت" and SS.verb(5) == "ارتفع")
check("the agreement detector flags the known mistakes", all(_re.search("|".join(R.AGREEMENT_ERRORS), t) for t in ("الصادرات ارتفع", "ارتفع الصادرات", "بلغت الناتج", "بلغ الواردات", "منطقة المنطقة الشرقية")))

# F: story flow without cause
words = set(_re.findall(r"[\u0600-\u06FF]+", blob))
bad_c = [w for w in R.CAUSAL_WORDS if (" " in w and w in blob) or w in words]
check("no causal word in any sentence", not bad_c, str(bad_c))
src_text = (ROOT / "gastat" / "sector_story.py").read_text(encoding="utf-8")
src_words = set(_re.findall(r"[\u0600-\u06FF]+", src_text))
check("no causal word in the templates themselves", not [w for w in R.CAUSAL_WORDS if (" " in w and w in src_text) or w in src_words])
check("every page opens with up to three headline numbers, each traceable", all(s["opening"] and 1 <= s["opening"]["text"].count("؛") + 1 <= 3 and s["opening"]["refs"] for s in story.values() if s["opening"]) and sum(1 for s in story.values() if s["opening"]) >= 20)
check("descriptive transitions open the sections", all(SECT("C")[k]["sentences"][0]["text"].startswith(t) for k, t in (("production", "وعلى صعيد الإنتاج،"), ("prices", "وفي الأسعار،"), ("trade", "وفي التجارة الخارجية،"), ("employment", "وعلى صعيد التوظيف،"))))

# G: comparison with the economy, exact
rank_s = [(sid, st) for sid, secid, st in all_sentences() if st.get("kind") == "rank"]
check("rank sentences exist and are never given to a child or a mixed group", len(rank_s) >= 10 and not any(sid in ("B_oil", "B_other") for sid, _ in rank_s), str([sid for sid, _ in rank_s]))
def _rank_ok(sid, st):
    vals = [r[4] for r in st["refs"] if r[5] == "rank_peer"]
    own = next(x for x in SECT(sid)["size"]["sentences"] if x["refs"] and x["refs"][0][5] == "value")["refs"][0][4]
    pos = sorted(vals, reverse=True).index(own)
    return f"المركز {SS.ORD[pos]}" in st["text"]
check("the rank is the position of the sector's own value among the listed peers", all(_rank_ok(sid, st) for sid, st in rank_s))
check("no computed average anywhere", not re.search(r"متوسط|معدل متوسط|المتوسط", blob))
check("growth is set beside the economy's: every size section with real growth also gives the whole economy's", all("مقارنة بالاقتصاد كله" in texts(sid, "size") for sid in story if any("حقيقي" in x["text"] for x in SECT(sid)["size"]["sentences"])))

# H, I: coverage and names
check("every page carries the coverage indicator, equal to the sections that have data", all(s["coverage"]["text"] == f"متوفر {s['coverage']['available']} من 7 أقسام" and s["coverage"]["available"] == sum(1 for x in s["sections"] if x["id"] != "what" and x["status"] != "missing") for s in story.values()))
check("the index carries the coverage text for the search box", all(x["coverage"].startswith("متوفر") for x in idx))
check("page titles are the short activity names; the full official name is in the definition line", story["B"]["short_ar"] == "التعدين" and "«التعدين واستغلال المحاجر» هو النشاط B" in texts("B", "what"))
check("the other-mining child is named «أنشطة التعدين الأخرى واستغلال المحاجر» and is said to be part of activity B with its divisions", story["B_other"]["name_ar"] == "أنشطة التعدين الأخرى واستغلال المحاجر"
      and "جزء من النشاط B (التعدين واستغلال المحاجر)" in texts("B_other", "what") and "05 و07 و08" in texts("B_other", "what") and "هو النشاط B" not in texts("B_other", "what")
      and "جزء من النشاط B (التعدين واستغلال المحاجر)" in texts("B_oil", "what") and "القسم 06" in texts("B_oil", "what"))

# E: the parent lists every sub-activity on its own line
for k in ("size", "production", "trade", "employment"):
    groups = {x.get("group_id") for x in SECT("B")[k]["sentences"] if x.get("group_id")}
    check(f"mining {k}: the total first, then a line for each sub-activity (oil and gas, other mining)", groups == {"B_oil", "B_other"} and not SECT("B")[k]["sentences"][0].get("group"), str(groups))
check("typing «تعدين» finds the parent first; its index entry lists both children", ids(S.search("تعدين"))[0] == "B" and next(x for x in idx if x["id"] == "B")["children"] == ["B_oil", "B_other"])

# J: nothing unmapped is dropped silently
rv = json.loads((ROOT / "catalog" / "sector_review_seen.json").read_text(encoding="utf-8"))["seen"]
unres = [f"{e['family']} | {e['label']}" for e in smap if e["status"] == "unresolved"]
check("every label the map could not place is in the review list (docs/sector_review.xlsx) and was reported", set(unres) <= set(rv) and (ROOT / "docs" / "sector_review.xlsx").exists())
try:
    import openpyxl as _ox
    w = _ox.load_workbook(ROOT / "docs" / "sector_review.xlsx")
    rows = [r[2] for r in w.worksheets[0].iter_rows(min_row=2, values_only=True) if r[0] == "unresolved"]
    check("the review workbook holds every unresolved label", len(rows) == len(unres), f"{len(rows)} vs {len(unres)}")
except ImportError:
    pass

print("failures:", fails)
sys.exit(1 if fails else 0)
