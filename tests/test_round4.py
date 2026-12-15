"""Round 4 checks (growth and output cards). Run: python3 -I tests/test_round4.py   (uses the Parquet in data/ and the cached bulletins in cache/pdf/ when present)

1. Contributions add up to the GDP total within rounding (the build already refuses otherwise; this reads the published JSON).
2. IPI: the ISIC4 sections computed from the time-series sheet reproduce the sheet GASTAT prints in the bulletin (index, year-on-year, month-on-month).
3. GDP: the implicit deflator table equals current prices divided by real values times 100 (the relation the page states).
4. Glossary quotes taken from a bulletin really are in that bulletin's text (hamza and spacing normalised).
"""
import json, pathlib, re, subprocess, sys
import pyarrow.parquet as pq

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
W = ROOT / "web" / "data" / "reports"
fails = []


def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)


# 1
for rid in ("gdp_flash", "gdp_na"):
    r = json.loads((W / f"{rid}.json").read_text(encoding="utf-8"))
    cs = [c for c in r["charts"] if c["kind"] == "bars" and c.get("sumcheck")]
    check(len(cs) == 2, f"{rid}: both contribution charts (year on year, quarter on quarter) carry a sum check")
    for c in cs:
        sc = c["sumcheck"]
        check(abs(sc["sum"] - sc["total"]) <= 0.15, f"{rid}: '{c['title']}' components {sc['sum']} vs GDP {sc['total']}")
        check(c["bars"][-1].get("total") and all(not b.get("total") for b in c["bars"][:-1]), f"{rid}: the GDP total is the last bar and the only strong one")

# 2
ipi = json.loads((W / "ipi.json").read_text(encoding="utf-8"))
t2 = pq.read_table(ROOT / "data/economic/industrial-production-index-1_2.parquet").to_pandas()
tab = next(c for c in ipi["charts"] if c["kind"] == "table_months" and c["rows"][0]["label"].startswith("التعدين"))
import pandas as pd
revs = pd.read_parquet(ROOT / "registry" / "revisions.parquet")
revs = revs[revs["dataset_id"] == "industrial-production-index-1_3"]
alias = {"التعدين واستغلال المحاجر": "التعدين واستغلال المحاجر", "الصناعة التحويلية": "الصناعة التحويلية", "إمدادات الكهرباء والغاز والبخار وتكييف الهواء": "إمدادات الكهرباء والغاز والبخار وتكييف الهواء", "إمدادات المياه وأنشطة الصرف الصحي وإدارة النفايات": "إمدادات المياه وأنشطة الصرف الصحي وإدارة النفايات ومعالجتها"}
# the latest published value of a month: the newest edition of the time-series sheet (sheet 3) that prints it. Manufacturing (ISIC4) is the weighted average of refining and the rest of
# manufacturing with GASTAT's own weights (the card's rule, stated in reportv2._ipi_frame), so it is recomputed here from the same latest published values.
t3 = pd.read_parquet(ROOT / "data/economic/industrial-production-index-1_3.parquet")
def latest3(name, p, what="index"):
    g = t3[(t3["row_label_ar"] == name) & (t3["period"] == p) & (t3["measure_type"] == what)].sort_values("release_date")
    return float(g["value"].iloc[-1]) if len(g) else None
REF, MAN = "صنع فحم الكوك والمنتجات النفطية المكررة", "الصناعة التحويلية"
wr, wm_ = latest3(REF, "2026-09", "weight"), latest3(MAN, "2026-09", "weight")
parts = {"التعدين واستغلال المحاجر": ["استخراج النفط الخام والغاز الطبيعي"], "الصناعة التحويلية": [REF, MAN], "إمدادات الكهرباء والغاز والبخار وتكييف الهواء": ["إمدادات الكهرباء والغاز والبخار وتكييف الهواء"],
         "إمدادات المياه وأنشطة الصرف الصحي وإدارة النفايات": ["إمدادات المياه وأنشطة الصرف الصحي وإدارة النفايات ومعالجتها"]}
def latest_published(label, p):
    if label == "الصناعة التحويلية":
        a, b = latest3(REF, p), latest3(MAN, p)
        return None if a is None or b is None else (wr * a + wm_ * b) / (wr + wm_)
    return latest3(parts[label][0], p)
for row in tab["rows"]:
    g = t2[t2["row_label_ar"] == alias[row["label"]]]
    for p, v in zip(tab["periods"], row["vals"]):
        # item 10: whatever GASTAT revised, the card shows the latest published value, exactly (to the four decimals GASTAT prints), never a value within a tolerance of it
        exp = latest_published(row["label"], p)
        check(exp is not None and abs(round(exp, 4) - v) < 1e-9, f"ipi: {row['label']} {p} card {v} vs latest published {exp}")
        pg = g[(g["period"] == p) & (g["col_label_ar"] == "المؤشر")]
        if len(pg):
            # Sheet 2 prints only the latest months; a month the newest edition no longer prints keeps the earlier edition's value. Where that value differs from the card, GASTAT must have
            # revised the underlying series after that edition (logged in registry/revisions.parquet); the card then carries the revised value (checked exactly above).
            pub, rel = float(pg["value"].iloc[-1]), str(pg["release_date"].iloc[-1])
            if abs(pub - v) < 0.001:
                continue
            rv = revs[(revs["period"] == p) & (revs["new_release"] > rel) & (revs["row"].isin(parts[row["label"]]))]
            check(len(rv) > 0, f"ipi: {row['label']} {p} computed {v} vs published {pub} (edition of {rel}) and no later revision logged for that month")
    last = tab["periods"][-1]
    for col, key in (("معدل التغير / سنوي", "yoy"), ("معدل التغير / شهري", "mom")):
        pub = g[(g["period"] == last) & (g["col_label_ar"] == col)]["value"].iloc[-1] * 100
        check(abs(pub - row[key]) < 0.01, f"ipi: {row['label']} {key} computed {row[key]:.3f} vs published {pub:.3f}")
# the headline equals the year-on-year of the general index printed by the sheet
pub = t2[(t2["row_label_ar"] == "الرقم القياسي العام") & (t2["period"] == ipi["period"]) & (t2["col_label_ar"] == "معدل التغير / سنوي")]["value"].iloc[-1] * 100
check(abs(pub - ipi["headline"]["value"]) < 0.01, f"ipi: headline {ipi['headline']['value']} vs sheet {pub}")

# 3
def piv(ds):
    t = pq.read_table(ROOT / f"data/economic/gdp-national-accounts_{ds}.parquet").to_pandas()
    return t.pivot_table(index="row_label_ar", columns="period", values="value", aggfunc="last")
cur, real, defl = piv("1-3"), piv("2-7"), piv("2-10")
for key in ("الزيت الخام", "الصناعات التحويلية", "الأنشطة الحكومية"):
    dk, ck, rk = [next(x for x in df.index if key in x and "ما عدا" not in x and "تكرير" not in x or (key == "الصناعات التحويلية" and x.startswith("3- / الصناعات"))) for df in (defl, cur, real)]
    for p in sorted(defl.columns)[-4:]:
        d, ratio = defl.loc[dk, p], cur.loc[ck, p] / real.loc[rk, p] * 100
        check(abs(d - ratio) <= 0.2, f"gdp_na: deflator {key} {p}: published {d} vs current/real {ratio:.2f}")

# 4
def norm(s):
    s = re.sub("[\u200e\u200f\u202a-\u202e\u064b-\u0652\u0640]", "", s)
    s = re.sub("[اأإآٱ]", "", s).replace("ى", "ي").replace("ة", "ه")      # pdftotext splits hamza letters ("األنشطة"): alef letters are dropped on both sides
    return re.sub(r"[\s\u200b]+|[،,.:()«»\"']", "", s)
import yaml
G = yaml.safe_load((ROOT / "report_specs" / "_glossary.yaml").read_text(encoding="utf-8"))
for gid, g in G.items():
    if g.get("xlsx"):          # a definition quoted from the introduction sheet of GASTAT's own workbook (a family with no PDF bulletin)
        import openpyxl
        xl = ROOT / "cache" / "files" / str(g["xlsx"]) / "source.xlsx"
        if not xl.exists():
            print("SKIP glossary", gid, "- workbook not cached"); continue
        wbk = openpyxl.load_workbook(xl, data_only=True)
        txt = norm(" ".join(re.sub(r"\s+", " ", str(c)) for ws_ in wbk for row_ in ws_.iter_rows(values_only=True) for c in row_ if c))
        for q in g.get("quotes") or []:
            check(norm(re.sub(r"\s+", " ", q)) in txt, f"glossary {gid}: quote not found in workbook {g['xlsx']}: {q[:50]}")
        continue
    if not g.get("pdf"):
        continue
    pdf = ROOT / "cache" / "pdf" / f"{g['pdf']}.pdf"
    if not pdf.exists():
        print("SKIP glossary", gid, "- bulletin not cached"); continue
    txt = norm(subprocess.run(["pdftotext", str(pdf), "-"], capture_output=True, text=True).stdout)
    for q in g.get("quotes") or []:
        check(norm(q) in txt, f"glossary {gid}: quote not found in bulletin {g['pdf']}: {q[:50]}")
print("failures:", len(fails))
sys.exit(1 if fails else 0)
