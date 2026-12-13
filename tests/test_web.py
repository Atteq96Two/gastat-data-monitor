"""Checks the website data: every card and report obeys the redesign rules. Run: python3 -I tests/test_web.py"""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
W = ROOT / "web" / "data"
fails = []
HEADLINE_EXEMPT = {'ipi', 'rei'}   # headline = the annual change GASTAT leads with, while the first chart plots index levels
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)
home = json.loads((W / "home.json").read_text(encoding="utf-8"))
ids = [c["id"] for g in home["groups"] for c in g["cards"]]
check(len(ids) == len(set(ids)) and ids, "cards are unique")
size = sum(p.stat().st_size for p in (ROOT / "web").rglob("*") if p.is_file())
print("web bundle:", round(size / 1e6, 2), "MB")
check(size < 3_900_000, "web folder under 3.9 MB (it includes the data files the Excel buttons fetch on demand and the 23 sector story pages, about 0.5 MB with their full histories; the budget was 3.5 MB before round 10, 3.7 MB in round 10)")
first = sum((ROOT / "web" / f).stat().st_size for f in ("index.html", "app.js", "style.css")) + (W / "home.json").stat().st_size
print("first load (html + js + css + home.json):", round(first / 1e3), "KB")
check(first < 150_000, "first load under 150 KB (the Excel code and the history data load on demand)")
for rid in ids:
    r = json.loads((W / "reports" / f"{rid}.json").read_text(encoding="utf-8"))
    check(1 <= r["levels"] <= 3, f"{rid}: at most 3 levels")
    check(len(r["description_ar"].split()) <= 10, f"{rid}: description of 10 words or fewer")
    v3 = r.get("schema") == 3
    v2 = r.get("schema") in (2, 3)
    if v3:
        # price cards: charts in the order of GASTAT's bulletin, each may hold details (tabs) under it; the page never says "level"
        blocks = list(r["charts"]) + [x for c in r["charts"] for x in c.get("details", [])]
        check(all(x.get("tab") for c in r["charts"] for x in c.get("details", [])), f"{rid}: every detail is a tab")
        check(all(not x.get("details") for c in r["charts"] for x in c.get("details", [])), f"{rid}: details do not nest")
        first = r["charts"][0]
    else:
        l2 = r.get("level2") or []
        l2 = l2 if isinstance(l2, list) else [l2]
        blocks = [r["level1"]] + l2 + r.get("level3", [])
        first = r["level1"]
    if v2 and not v3:
        check(len(l2) <= 3, f"{rid}: level 2 has at most 3 charts")
        check(all(b.get("tab") for b in r.get("level3", [])), f"{rid}: every level-3 chart is a tab")
    for b in blocks:
        check(b.get("source", {}).get("file", "").startswith("http"), f"{rid}: '{b['title']}' has a source link")
        check((bool(b.get("unit")) or b["kind"] in ("table", "table_filter")) and b.get("period"), f"{rid}: '{b['title']}' shows unit and period")
        if v2:
            check(bool(b.get("why")), f"{rid}: '{b['title']}' has its why-this-chart caption")
            check(all(x.get("url", "").startswith("http") and (x.get("quote") or x.get("quotes") or x.get("undefined")) for x in b.get("explain", [])), f"{rid}: '{b['title']}' explanations quote and link GASTAT")
        if b["kind"] == "line" and "مليار" in b.get("unit", ""):
            check(max(abs(v) for s_ in b["series"] for _, v in s_["points"] if v is not None) >= 0.5, f"{rid}: '{b['title']}' values are in billions, not scaled down twice")
        if b.get("rebase") or b.get("compare_levels"):
            check(isinstance(b.get("breaks"), list), f"{rid}: '{b['title']}' is rebased, so it declares its methodology breaks (an empty list when GASTAT documents none)")
            check(any("معاد الأساس" in (x.get("term_ar", "")) for x in b.get("explain", [])), f"{rid}: '{b['title']}' explains the rebasing")
        if b["kind"] == "avg_picker":
            check((ROOT / "web" / b["src"]).exists(), f"{rid}: '{b['title']}' has its data file")
        if b["kind"] in ("bars_period", "waterfall"):
            check(b["default"] in (b.get("periods") or []), f"{rid}: '{b['title']}' default period exists")
        if b["kind"] in ("line", "small_multiples"):
            shown = len(b.get("default") or b["series"]) if b.get("selectable") else len(b["series"])
            check(shown <= 6, f"{rid}: '{b['title']}' shows at most 6 series")
            for s in b["series"]:
                check(len(s["points"]) >= 8 or b["kind"] == "small_multiples" or (v2 and len(s["points"]) >= 3), f"{rid}: '{s['label']}' has enough periods")
                kinds = {("Q" if "Q" in p else "M" if len(p) == 7 else "Y") for p, _ in s["points"]}
                check(len(kinds) == 1, f"{rid}: '{s['label']}' does not mix annual and monthly periods")
                check("=100" not in s["label"] and "=" not in s["label"][:6], f"{rid}: '{s['label']}' has no base-year text in its name")
        if b["kind"] in ("trade_matrix", "trade_cs"):
            check((ROOT / "web" / b["src"]).exists(), f"{rid}: '{b['title']}' has its data file")
        if b["kind"] == "bars":
            check(all("=100" not in x["label"] for x in b["bars"]), f"{rid}: no base-year text in bar labels")
        if b["kind"] == "bars_filter":
            check(all("=100" not in x["label"] for g in b["groups"].values() for x in g), f"{rid}: no base-year text in bar labels")
    # the card headline is the latest value of the level-1 chart (exceptions: cards whose headline is the standard YoY reading of an index, or whose level 1 is not a series)
    if r["headline"] is None:
        check(rid == "avgprices" and r.get("card_face"), f"{rid}: only Average Prices has no headline number (GASTAT publishes no overall index)")
    if r["headline"] is not None and rid not in HEADLINE_EXEMPT and first["kind"] == "line":
        last = [s_["points"][-1][1] for s_ in first["series"] if s_["points"]]
        check(any(abs(r["headline"]["value"] - v) < 1e-6 * max(1, abs(v)) + 1e-9 for v in last), f"{rid}: headline equals the latest value of the level 1 chart")
    if r["headline"] is None:
        print("ok  ", rid, "levels", r["levels"], "face", r["card_face"]); continue
    pr = r["headline"].get("press_release_value")
    if pr is not None:
        check(abs(round(r["headline"]["value"], 1) - pr) <= 0.051, f"{rid}: headline equals the GASTAT press release")
    print("ok  ", rid, "levels", r["levels"], "headline", round(r["headline"]["value"], 2), r["headline"]["unit"])
# volatile monthly series keep a small dot at each reading under the smooth curve; the IPI main chart opens on 13 months with its notes folded
import json as _j, pathlib as _p
_reps = _p.Path(__file__).resolve().parent.parent / "web" / "data" / "reports"
def _charts(rep):
    def walk(o):
        if isinstance(o, dict):
            if "kind" in o and "title" in o:
                yield o
            for v in o.values():
                yield from walk(v)
        elif isinstance(o, list):
            for v in o:
                yield from walk(v)
    yield from walk(rep)
_ipi = _j.loads((_reps / "ipi.json").read_text())
_ic = [c for c in _charts(_ipi) if c.get("kind") in ("panels", "line")]
check(_ic and all(c.get("dots") for c in _ic), "ipi: every line/panel chart keeps a dot at each reading (smooth curve)")
_pn = [c for c in _ic if c.get("kind") == "panels"]
check(len(_pn) == 1 and _pn[0].get("fold_notes") and [r["n"] for r in _pn[0]["ranges"]] == [13, 24, 0], "ipi: main chart opens on 13 months (13, 24, all) with its notes folded")
_tl = [c for c in _charts(_j.loads((_reps / "trade.json").read_text())) if c.get("kind") == "line"]
check(_tl and all(c.get("dots") for c in _tl), "trade: monthly lines keep a dot at each reading")
# the annual Trade in Services card was merged into the quarterly one (Round 7): no card of its own, two details with GASTAT's own figures
check(not (_reps / "tisa.json").exists(), "tisa: the annual services card is gone (merged into the quarterly card)")
_ts = _j.loads((_reps / "tis.json").read_text())
_td = [d for c in _ts["charts"] for d in c.get("details", [])]
_bal = next((d for d in _td if "الميزان التجاري" in d["title"]), None)
check(_bal is not None and _bal["kind"] == "gbars", "tis: the services trade balance is a detail of the quarterly card")
_ex = next((c for c in _charts(_ts) if c["title"].startswith("قيمة الصادرات والواردات")), None)
if _bal and _ex:        # the published balance is exports minus imports for every quarter shown
    _e, _i = (dict(s["points"]) for s in _ex["series"][:2])
    _b = dict(_bal["series"][0]["points"])
    check(_b and all(abs(_e[p] - _i[p] - v) < 0.002 for p, v in _b.items() if p in _e and p in _i), "tis: balance equals exports minus imports in every quarter")
_an = [d for d in _td if "تفصيل سنوي من التقرير السنوي" in d["title"]]
check(len(_an) == 2 and all(d["period"] == "2025" and "آخر سنة: 2025" in d["title"] for d in _an), "tis: travel and transport details are labelled with the last annual year (2025); a newer annual edition must change the label")
# a release whose listing carries no domain must not land in data/None/ (the November 2026 Business Confidence edition did, and the card never saw it)
check(not (ROOT / "data" / "None").exists(), "no data/None folder: every dataset lives under its domain")
# «نظرة سريعة» and «قراءة سريعة»: numbers written as on the cards (1.7%, never %1.7), a letter never three times in a row (a broken extraction), the home reading 150 to 700 words
import re as _re
for _id in ids:
    _s = _j.loads((_reps / f"{_id}.json").read_text()).get("summary")
    if _s:
        _t = " ".join(_s["sentences"])
        check(not _re.search(r"%\d", _t) and not _re.search(r"([\u0621-\u064A])\1\1", _t) and _s["edition_date"] and _s["pdf_url"].startswith("https://"), f"{_id}: summary reads as on the card, with edition date and PDF link")
_qr = home.get("quick_read")
check(_qr and 150 <= _qr["words"] <= 700 and [g["id"] for g in _qr["groups"]] == [g["id"] for g in home["groups"] if g["id"] in [x["id"] for x in _qr["groups"]]], "home: قراءة سريعة has 150 to 700 words and follows the home order of the theme groups")
# release strip: only the platform's cards, inside the 15-day window, soonest first, each linked to a real card
import datetime as _dt
_rs = home.get("releases", {"items": [], "days": 15})
_gen = _dt.date.fromisoformat(home["generated_at"][:10])
check(all(i["card"] in ids and 0 <= (_dt.date.fromisoformat(i["date"]) - _gen).days <= _rs["days"] for i in _rs["items"]) and [i["date"] for i in _rs["items"]] == sorted(i["date"] for i in _rs["items"]), "home: release strip lists only platform cards due within 15 days, soonest first")
print("failures:", len(fails))
sys.exit(1 if fails else 0)
