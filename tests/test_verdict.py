"""The four verdicts on real stored data. Run: python3 -I tests/test_verdict.py (exit 1 on failure)"""
import pathlib, re, sys, warnings
import openpyxl
warnings.filterwarnings("ignore")
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from gastat.verdict import check_claim   # noqa: E402

CPI = dict(query="الرقم القياسي لأسعار المستهلك", dataset_id="consumer-price-index_1-1", series="الرقم القياسي العام", as_of="2026-11-17")
YOY = dict(CPI, column="معدل أكتوبر 2025", period="2026-10")
BCI = dict(query="ثقة الأعمال", dataset_id="business-confidence-index-for_2", series="مؤشر ثقة الأعمال العام", period="2026-10", as_of="2026-11-17")
SVC = dict(dataset_id="international-trade-in-services_export", series="الإجمالي", period="2026-Q2", as_of="2026-12-08")
TRD = dict(dataset_id="international-trade-in-goods_1-1", series="الصادرات السلعية (R6C4)", period="2026-09", as_of="2026-12-08")
FDI = dict(dataset_id="foreign-direct-investment_sheet", series="صافي التدفقات", period="2026-Q2", as_of="2026-12-08")
UMR = dict(dataset_id="umrah-statistics_0-0", series="إجمالي المعتمرين | البيان (R9C3)", period="2026-Q2", as_of="2026-12-08")
cases = [
    ("supports: inflation 1.7%", dict(YOY, claimed=1.7), "supports"),
    ("supports: 1.70 stated with two decimals", dict(YOY, claimed=1.70), "supports"),
    ("contradicts: inflation 3%", dict(YOY, claimed=3.0), "contradicts"),
    ("contradicts: 1.8 stated with one decimal (data 1.70)", dict(YOY, claimed=1.8), "contradicts"),
    ("supports: confidence fell month on month", dict(BCI, metric="change_prev", direction="down"), "supports"),
    ("contradicts: confidence rose month on month", dict(BCI, metric="change_prev", direction="up"), "contradicts"),
    ("supports: confidence fell 1.9% month on month", dict(BCI, metric="change_prev", claimed=-1.9), "supports"),
    ("data_too_old: December 2026 is not published", dict(YOY, period="2026-12", claimed=2.0), "data_too_old"),
    ("data_too_old: 'latest' claimed three months later", dict(CPI, column="معدل أكتوبر 2025", claimed=1.7, as_of="2027-02-20"), "data_too_old"),
    ("insufficient: period before the data starts", dict(YOY, period="2024-01", claimed=2.0), "insufficient_data"),
    ("insufficient: unknown indicator", dict(query="أسعار الذهب", claimed=5), "insufficient_data"),
    ("insufficient: no number and no direction", dict(YOY), "insufficient_data"),
    ("insufficient: two different series match (GDP quarterly vs yearly growth)", dict(query="الناتج المحلي الإجمالي الحقيقي", series="الناتج المحلي الإجمالي الحقيقي", period="2026-Q3", claimed=1.3, as_of="2026-11-17"), "insufficient_data"),
    # the claim's unit is converted to the stored scale (tables stored in millions of riyals)
    ("supports: services exports 59.5 billion SAR (stored 59,531.09 million)", dict(SVC, claimed=59.5, unit="مليار ريال"), "supports"),
    ("supports: services exports '59.5 billion SAR' written as one string", dict(SVC, claimed="59.5 billion SAR"), "supports"),
    ("contradicts: services exports 59.5 million (wrong scale)", dict(SVC, claimed=59.5, unit="million"), "contradicts"),
    ("contradicts: services exports 59.5 with no unit is read in the stored unit (millions)", dict(SVC, claimed=59.5), "contradicts"),
    ("contradicts: services exports 60.5 billion", dict(SVC, claimed=60.5, unit="مليار ريال"), "contradicts"),
    ("supports: goods exports September 2026 115.5 billion (stored in millions)", dict(TRD, claimed=115.5, unit="billion SAR"), "supports"),
    ("contradicts: goods exports September 2026 130 billion", dict(TRD, claimed=130, unit="billion SAR"), "contradicts"),
    ("supports: FDI net inflow Q2 2026 19.1 billion SAR", dict(FDI, claimed=19.1, unit="مليار ريال"), "supports"),
    ("contradicts: FDI net inflow Q2 2026 25 billion SAR", dict(FDI, claimed=25, unit="مليار ريال"), "contradicts"),
    ("supports: Umrah pilgrims Q2 2026 'about 4.1 million' (stored as persons)", dict(UMR, claimed="4.1 million"), "supports"),
    ("supports: percent claims are never rescaled (confidence index 110 with a thousand unit is ignored for rates)", dict(BCI, period="2026-10", metric="change_prev", claimed=-1.9, unit="مليون"), "supports"),
    ("insufficient: change vs a year earlier when there is no year-earlier value", dict(BCI, period="2023-02", metric="change_yoy", direction="up"), "insufficient_data"),
]
fails = 0
for name, claim, want in cases:
    r = check_claim(claim)
    ok = r["verdict"] == want and "الهيئة العامة للإحصاء" in r["source"]
    print(("ok   " if ok else "FAIL ") + name, "->", r["verdict"], "|", r["reason"][:90])
    fails += not ok
# the evidence of a verdict must be the real cells of GASTAT's files (both periods of a change)
PUB = {"consumer-price-index_1-1": "27800375", "business-confidence-index-for_2": "27714198"}
for claim in (dict(YOY, claimed=1.7), dict(BCI, metric="change_prev", direction="down")):
    r = check_claim(claim)
    wb = openpyxl.load_workbook(ROOT / "cache" / "files" / PUB[r["dataset_id"]] / "source.xlsx", data_only=True)
    for e in r["evidence"]:
        sheet, rc = e["cell"].rsplit("!", 1)
        row, col = map(int, re.fullmatch(r"R(\d+)C(\d+)", rc).groups())
        v = float(wb[sheet].cell(row=row, column=col).value)
        good = abs(v - e["value"]) <= 1e-6 * abs(v)     # web files keep 7 significant digits
        print(("ok   " if good else "FAIL ") + "evidence", e["period"], e["cell"], "equals the Excel cell" if good else f"differs: {v} vs {e['value']}")
        fails += not good

# every series of every table has a settled unit, and a stored scale (thousand, million) is named in its unit text, so claims can be converted
import glob, json
import pandas as pd
cat = json.loads((ROOT / "catalog" / "catalog.json").read_text(encoding="utf-8"))["datasets"]
unsettled, noscale = [], []
for d in cat:
    s = pd.read_parquet(ROOT / "catalog" / "series" / f"{d['dataset_id']}.parquet", columns=["label", "unit", "unit_ok", "unit_text", "measure"])
    unsettled += [(d["dataset_id"], l) for l in s[~s["unit_ok"].astype(bool)]["label"].unique()]
    t = pd.read_parquet(next(glob.iglob(str(ROOT / "data" / "*" / f"{d['dataset_id']}.parquet"))), columns=["scale", "unit", "measure_type", "row_label_ar", "col_label_ar"])
    big = t[(t["scale"] > 1) & ~t["unit"].isin(["percent", "percent_or_fraction", "fraction"]) & ~t["measure_type"].isin(["rate", "share", "weight", "distribution", "percentage"])]
    if len(big) and not s[s["measure"].isin(["level", "index"])]["unit_text"].str.contains("ألف|مليون|مليار").any():
        noscale.append(d["dataset_id"])
print(("ok   " if not unsettled else "FAIL ") + f"every series has a settled unit ({len(unsettled)} without)", unsettled[:3])
print(("ok   " if not noscale else "FAIL ") + f"every scaled table names its scale in the unit text ({len(noscale)} without)", noscale[:3])
fails += bool(unsettled) + bool(noscale)
print("failures:", fails)
sys.exit(1 if fails else 0)
