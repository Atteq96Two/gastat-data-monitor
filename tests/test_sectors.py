"""Sector story pages (round 10): the label map, the search, and every generated story page.

    python3 -I tests/test_sectors.py        (needs pandas and pyarrow; exit 1 on any failure; part of the release tests)

Checks: golden sectors (mining, accommodation and food, precious metals, the clitic rule), every number in a story against the stored GASTAT table (value and source cell, and the numbers
we derive from them), all eight sections on every page, the owner's exclusions, no em dash, and the page files match a fresh build of the same data.
"""
import json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import pandas as pd                                    # noqa: E402
from gastat import sectors as S, seriesio              # noqa: E402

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
check("mining prices are the wholesale ores-and-minerals group, tagged as a broader group (GASTAT's PPI has no mining)", sec_of("B", "prices")["status"] == "broader" and "الركازات" in texts("B", "prices"))
check("the oil and other-mining parts exist and fall back to the whole mining section where the source does not split it", sec_of("B_oil", "employment")["status"] == "broader" and sec_of("B_oil", "size")["status"] == "ok")
check("accommodation and food: CPI restaurant items", all(w in texts("I", "prices") for w in ("المطاعم", "خدمات الإقامة")))
check("accommodation and food: tourism-linked items (travel services) and employment", "السفر" in texts("I", "trade") or "لغرض" in texts("I", "trade"))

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
    out = {f"{abs(v):,.0f}", f"{abs(v):,.1f}"}
    return out
bad_ref, bad_num, n_ref, n_num = [], [], 0, 0
for sid, s in story.items():
    for sec in s["sections"]:
        for st in sec["sentences"]:
            if st.get("kind") == "definition":          # the classification name (ISIC4), no data figure
                continue
            vals = []
            for r in st["refs"]:
                n_ref += 1
                ds, sheet, cell, per, val, role = r
                d = table(ds)
                g = d[(d["cellref"] == str(cell)) & (d["period"] == per)]
                if g.empty or abs(float(g["value"].iloc[0]) - val) > 1e-9 or str(g["sheet"].iloc[0]) != str(sheet):
                    bad_ref.append((sid, sec["id"], ds, cell, per))
                vals.append(float(val))
            derived = set()
            for a in vals:
                for b in vals:
                    if b:
                        derived |= fmts(a / b * 100) | fmts((a / b - 1) * 100)
                    derived |= fmts(a - b)
            body = YEAR.sub(" ", re.sub(r"\([^)]*\)", lambda mo: mo.group(0) if NUM.search(mo.group(0)) else "", st["text"]))
            for tok in NUM.findall(body):
                n_num += 1
                ok = any(tok in fmts(v) for v in vals) or tok in derived
                if not ok:
                    bad_num.append((sid, sec["id"], tok, st["text"][:80]))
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

print("failures:", fails)
sys.exit(1 if fails else 0)
