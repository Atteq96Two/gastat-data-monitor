"""Release test for the Register-based Labour card (no PDF bulletin exists for this family): every figure of its summary tables must equal GASTAT's own
workbook cell. Run: python3 -I tests/test_rbl.py   (needs cache/files/<id>/source.xlsx of the latest edition, downloaded by the collector or by hand)

Checked: the headline and its arrow (3-1), the latest quarter of the 3-1 series for the nine nationality/gender columns, every cell of the 2-2 and 2-3 charts
(three and four rows, nine columns each), and a sample cell of every breakdown table in the details."""
import json, pathlib, re, sys
import openpyxl

ROOT = pathlib.Path(__file__).resolve().parent.parent
fails, n_checks = [], [0]


def check(c, m):
    n_checks[0] += 1
    if not c:
        fails.append(m); print("FAIL", m)


rep = json.loads((ROOT / "web" / "data" / "reports" / "rbl.json").read_text(encoding="utf-8"))
reg = json.loads((ROOT / "registry" / "publications.json").read_text(encoding="utf-8"))["publications"]
pub = max((p for p in reg if p["title_en"].startswith("Register-based") and p.get("status", "").startswith("processed")), key=lambda p: p["release_date"])
xl = ROOT / "cache" / "files" / str(pub["publication_id"]) / "source.xlsx"
if not xl.exists():
    print("SKIP rbl - workbook not cached"); sys.exit(0)
wb = openpyxl.load_workbook(xl, data_only=True)
sheet = lambda n: next(wb[s] for s in wb.sheetnames if s.strip() == n)      # noqa: E731
NAT = [("الجميع", 0), ("الجميع، ذكور", 1), ("الجميع، إناث", 2)]
# nine columns of the workbook in sheet order: Saudi (male, female, total), non-Saudi (male, female, total), total (male, female, total)
COL = {"السعوديون، ذكور": 0, "السعوديون، إناث": 1, "السعوديون": 2, "غير السعوديين، ذكور": 3, "غير السعوديين، إناث": 4, "غير السعوديين": 5, "الجميع، ذكور": 6, "الجميع، إناث": 7, "الجميع": 8}


def cells(ws, label_re):
    out = {}
    for r in ws.iter_rows(values_only=True):
        if r and r[0] and re.search(label_re, str(r[0]).strip()):
            nums = [x for x in r[1:] if isinstance(x, (int, float))]
            if len(nums) >= 9:
                out[str(r[0]).strip()] = nums[:9]
    return out


# headline and arrow from table 3-1
ws = sheet("3-1")
rows = [r for r in ws.iter_rows(values_only=True) if r and r[0] and str(r[0]).strip().startswith("الربع")]
tot = [r[9] for r in rows if isinstance(r[9], (int, float))]
check(abs(rep["headline"]["value"] - tot[-1] / 1e6) < 1e-5, f"headline {rep['headline']['value']} equals the workbook's latest total {tot[-1]}")
check(abs(rep["headline"]["change"]["value"] - (tot[-1] / tot[-2] - 1) * 100) < 0.01, "headline arrow equals the change on the previous quarter")
line = rep["charts"][0]
names = {s["label"]: s for s in line["series"]}
for lab, j in COL.items():
    lab_ = "إجمالي المشتركين" if lab == "الجميع" else lab
    s = names[lab_]
    check(abs(s["points"][-1][1] * 1e6 - rows[-1][1 + j]) <= 10, f"3-1 latest {lab}: chart {s['points'][-1][1] * 1e6:.0f} vs workbook {rows[-1][1 + j]}")
    check(len(s["points"]) == len(rows), f"3-1 {lab}: every quarter of the workbook ({len(rows)}) is in the series")

# 2-2 and 2-3 against their cells (the charts hold the latest quarter; exact integers)
for ch, tab in ((rep["charts"][1], "2-2"), (rep["charts"][2], "2-3")):
    ws = sheet(tab)
    data = [r for r in ws.iter_rows(values_only=True) if r and r[0] and len([x for x in r[1:] if isinstance(x, (int, float))]) >= 9]
    for flt, j in COL.items():
        bars = ch["groups"][flt]
        check(len(bars) == len(data), f"{tab}/{flt}: {len(bars)} bars for {len(data)} rows")
        got = sorted(b["value"] for b in bars); want = sorted(float([x for x in r[1:] if isinstance(x, (int, float))][j]) for r in data)
        check(got == want, f"{tab}/{flt}: bars {got} equal the workbook cells {want}")

# every breakdown table of the details: the total of the default view equals the sheet's total row for the same column
TABLES = {"نوع القطاع": "3-2", "الفئات العمرية": "3-3", "المناطق": "3-4", "المهن": "3-5", "الأنشطة الاقتصادية": "3-8", "الخدمة المدنية، الأعمار": "4-2", "الخدمة المدنية، التعليم": "4-3",
          "الخدمة المدنية، المناطق": "4-4", "المشتركون الجدد، الأعمار": "5-2", "المشتركون الجدد، المهن": "5-3", "المشتركون الجدد، المناطق": "5-4"}
for ch in rep["charts"]:
    for d in ch.get("details", []):
        tab = TABLES.get(d.get("tab"))
        if not tab or d["kind"] != "bars_filter":
            continue
        ws = sheet(tab)
        data = [r for r in ws.iter_rows(values_only=True) if r and r[0] and len([x for x in r[1:] if isinstance(x, (int, float))]) >= 9]
        tot_row = next(r for r in data if str(r[0]).strip().startswith("الإجمالي"))
        for flt, j in COL.items():
            want_total = [x for x in tot_row[1:] if isinstance(x, (int, float))][j]
            got = sum(b["value"] for b in d["groups"][flt])
            check(abs(got - want_total) < 0.5, f"{tab}/{flt}: the bars add to {got:.0f}, the sheet's total row says {want_total}")
print("rbl checks:", n_checks[0], "made,", "ok" if not fails else f"{len(fails)} failures")
sys.exit(1 if fails else 0)
