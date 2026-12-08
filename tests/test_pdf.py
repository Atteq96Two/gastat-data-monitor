"""Release test: every figure the price cards show at the top of the page must appear in GASTAT's own PDF bulletin of the same edition.
Run after a release:  python3 -I tests/test_pdf.py        (needs `pdftotext`, from poppler; downloads the bulletin once into cache/pdf/)

What is checked, per card (the charts that follow the bulletin, not their details):
  CPI, PPI, REI  the headline and its arrow; the last value of every plotted line; every bar; the five contribution groups of the CPI.
  Average Prices every item's price in the latest month, the month before and the same month a year earlier (the three price columns of the bulletin).
A figure is found when its absolute value, rounded to the bulletin's decimals, is one of the numbers printed in the PDF (signs are drawn
in many ways in the Arabic PDF text, so the sign is not compared). A missing PDF or `pdftotext` skips the card with a warning; it never passes silently as ok.
"""
import json, pathlib, re, subprocess, sys, urllib.request
from decimal import Decimal, ROUND_HALF_UP

ROOT = pathlib.Path(__file__).resolve().parent.parent
W = ROOT / "web" / "data"
CACHE = ROOT / "cache" / "pdf"
fails, skips = [], []
LAST_TXT = ""
FAMILY = {"cpi": r"^Consumer Price Index", "ppi": r"^Producer Price Index", "rei": r"^Real Estate Price Index", "avgprices": r"^Average (Prices|service prices)",
          "gdp_flash": r"^GDP - Flash", "gdp_na": r"^GDP and National Accounts", "ipi": r"^Industrial Production Index", "tis": r"^International Trade in Services", "trade": r"^International Trade in Goods", "fdi": r"^Foreign Direct Investment", "wrt": r"^Wholesale and Retail Trade", "umrah": r"^Umrah Statistics", "tisa": r"^International Trade in Services, 20\d\d$", "labor": r"^Labou?r Market Statistics", "bci": r"^Business Confidence Index", "cci": r"^Consumer Confidence Index", "tourism": r"^Tourism Establishments Statistics"}
GROWTH = ("gdp_flash", "gdp_na", "ipi")
ARROW = {"ipi": 15.6, "gdp_flash": 1.3, "gdp_na": -4.8}     # the measure of each growth bulletin: month on month of the index; seasonally adjusted quarter on quarter


def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)


def pdf_numbers(rid, release):
    reg = json.loads((ROOT / "registry" / "publications.json").read_text(encoding="utf-8"))["publications"]
    pub = next((p for p in reg if p["release_date"] == release and re.search(FAMILY[rid], p.get("title_en", ""))), None)
    if not pub:
        return None, "no registered edition for the release date"
    f = next((x for x in pub["files"] if x["type"] == "pdf"), None)
    if not f:
        return None, "the edition has no PDF"
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"{pub['publication_id']}.pdf"
    if not path.exists():
        try:
            req = urllib.request.Request(f["url"], headers={"User-Agent": "gastat-data-monitor"})
            path.write_bytes(urllib.request.urlopen(req, timeout=60).read())
        except Exception as e:                      # noqa: BLE001
            return None, f"download failed: {e}"
    try:
        txt = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True, check=True).stdout
    except Exception as e:                          # noqa: BLE001
        return None, f"pdftotext failed: {e}"
    txt = re.sub("[‎‏‪-‮]", "", txt)
    global LAST_TXT
    LAST_TXT = txt
    nums = set(re.findall(r"\d+(?:\.\d+)?", txt)) | {x.replace(",", "") for x in re.findall(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?", txt)}      # 1,069.1 is one number
    return nums, pub["title_en"]


def shown(v, d):
    q = Decimal(str(abs(v))).quantize(Decimal(1).scaleb(-d), rounding=ROUND_HALF_UP)
    return f"{q:.{d}f}"


def has(nums, v, d=1):
    # the bulletins print small values with two decimals (0.03, 0.13), so both forms count. The stored values carry two decimals, so a value on a
    # rounding edge (1.45) may print either way (1.4 or 1.5). d = -1: an index chart whose printed labels differ slightly from GASTAT's own sheet.
    if d == 0:                # whole-number labels (the trade charts): the value rounds to a printed integer
        return v is None or any(shown(x, 0) in nums for x in (v - 0.005, v, v + 0.005))
    if d in (-1, -2, -3):     # -1: within 0.3; -2: within 0.6 (a workbook updated after its bulletin); -3: within 0.7 (a remainder slice the bulletin prints as a whole number)
        return v is None or any(abs(float(n) - abs(v)) <= {-1: 0.3, -2: 0.6, -3: 0.7}[d] for n in nums if n.replace(".", "").isdigit())
    return v is None or shown(v - 0.005, 1) in nums or shown(v + 0.005, 1) in nums or shown(v, d) in nums or shown(v, 2) in nums or (d == 1 and shown(v, 0) in nums and float(shown(v, 1)) == int(float(shown(v, 0))))


def figures(r):
    """(label, value, decimals) for everything shown at the top of a bulletin-style card."""
    out = []
    h = r["headline"]
    if h:
        out += [("headline", h["value"], 0 if r["id"] == "trade" else 1), ("headline arrow", h["change"]["value"], 1)] if r["id"] not in ("umrah", "cci", "tourism") else [("headline", h["value"], 1)]    # the trade bulletin prints the monthly exports as a chart label (115) and the change in the text (14.2)
    for c in r["charts"]:
        t = c["title"]
        if r["id"] == "umrah" and "الشكل 4" in t:
            continue                        # the bulletin's Figure 4 prints values that contradict its own text and table; checked apart (umrah_text below)
        if c["kind"] == "line" and not c.get("selectable"):
            if c["unit"].startswith("الرقم القياسي ("):
                continue        # index levels: the bulletin prints changes, not levels (the REI level chart is the owner's addition); they are checked against the Excel by gastat/verify.py
            for s in c["series"]:
                out.append((f"{t} / {s['label']}", s["points"][-1][1], 1))
        elif c["kind"] == "bars":
            out += [(f"{t} / {b['label']}", b["value"], -2 if r["id"] == "tis" and b["label"] == "خدمات أخرى" else 1) for b in c["bars"]]    # the bulletin prints the remainder slice as a whole number (35%)
        elif c["kind"] == "gbars" and r["id"] == "wrt" and not c.get("labels"):
            continue                        # Figure 4 (automobile sales) is drawn without values; its changes are in the text and checked by the headline-style assertions of the spec
        elif c["kind"] == "gbars":          # every bar of the quarters the bulletin draws (its figures show the last 6 to 7 periods)
            n = 1 if r["id"] == "umrah" else c.get("window") or (12 if c["unit"].startswith("الرقم القياسي (") else 6)      # the Umrah bulletin shows one quarter
            for s in c["series"]:
                # the IPI bulletin's non-oil labels differ slightly from its own sheet; the Trade in Services workbook was updated after the bulletin (2025 quarters, see its footnote)
                out += [(f"{t} / {s['label']} / {p}", v, (0 if c.get('label_dec') == 0 else -1 if (n == 12 and s["label"] == "الأنشطة غير النفطية") else -2 if (r["id"] == "tis" and p.startswith("2025")) else 1)) for p, v in s["points"][-n:]]
            if c.get("stack"):               # the total printed above each stacked column
                per = {}
                for s in c["series"]:
                    for p, v in s["points"][-n:]:
                        per[p] = per.get(p, 0) + v
                out += [(f"{t} / total / {p}", v, 1 if c.get("label_dec") else 0) for p, v in per.items()]
        elif c["kind"] == "donuts":         # the slices of the latest period, as printed in the bulletin's donut charts
            for g in c["groups"]:
                for sl in g["periods"][c["default"]]["slices"]:
                    out.append((f"{t} / {g['title']} / {sl['label']}", sl["value"], -3 if (r["id"] == "tis" and sl.get("rest") and g["title"] == "الواردات") else (c.get("label_dec") if c.get("label_dec") is not None else 0)))
        elif c["kind"] == "bars_pair":
            for b in c["bars"]:
                out += [(f"{t} / {b['label']} / {c['labels'][0]}", b["value"], 1), (f"{t} / {b['label']} / {c['labels'][1]}", b["value2"], 1)]
        elif c["kind"] == "table_series":
            for r_ in c["rows"]:
                out += [(f"{t} / {r_['group']} {r_['label']} / {p}", v, 0 if (r_.get("dec") == 0 or (c.get("dec") == 0 and r_.get("dec") is None)) else 1) for p, v in zip(c["periods"], r_["vals"])]
        elif c["kind"] == "table_months":
            for b in c["rows"]:
                out += [(f"{t} / {b['label']} / {p}", v, 1) for p, v in zip(c["periods"], b["vals"])]
                out += [(f"{t} / {b['label']} / yoy", b["yoy"], 1), (f"{t} / {b['label']} / mom", b["mom"], 1)]
        elif c["kind"] == "waterfall":
            out.append((f"{t} / total", c["totals"][c["default"]], 1))
    for c in r["charts"]:                  # the partners and customs ports the bulletin names in its text (shown in the details of the Trade in Goods card)
        for x in c.get("details", []):
            if x["kind"] == "bars" and x.get("computed") and r["id"] == "trade" and x["bars"][0].get("amount") is not None:
                n = 3 if "شركاء" in x["title"] else len(x["bars"])        # the text prints the share of the first three partners, then the combined share of the ten
                out += [(f"{x['title']} / {b['label']}", b["value"], 1) for b in x["bars"][:n]]
    return out


def cpi_groups(r):
    wf = next(c for c in r["charts"] if c["kind"] == "waterfall" and not c.get("picker"))
    v = dict(wf["data"][wf["default"]])
    pick = {"food": "الأغذية والمشروبات", "housing": "السكن والمياه والكهرباء والغاز وأنواع الوقود الأخرى", "transport": "النقل", "personal care": "العناية الشخصية والحماية الاجتماعية والسلع والخدمات الأخرى"}
    out = [(f"contribution of {k}", v[n], 1) for k, n in pick.items()]
    out.append(("contribution of the other divisions", sum(v.values()) - sum(v[n] for n in pick.values()), 1))
    return out


for rid in ("cpi", "ppi", "rei", "avgprices") + GROWTH + ("tis", "trade", "fdi", "wrt", "umrah", "tisa", "labor", "bci", "cci", "tourism"):
    r = json.loads((W / "reports" / f"{rid}.json").read_text(encoding="utf-8"))
    nums, why = pdf_numbers(rid, r["release_date"])
    if nums is None:
        skips.append(rid); print("SKIP", rid, "-", why); continue
    if rid in ARROW:
        check(abs(r["headline"]["change"]["value"] - ARROW[rid]) < 0.051 and "معدّل موسمياً" in r["headline"]["change"]["basis"] + ("معدّل موسمياً" if rid == "ipi" else ""), f"{rid}: the arrow is GASTAT's measure ({ARROW[rid]}), not a change of the yearly rate")
    items = figures(r) if rid != "avgprices" else []
    if rid == "cpi":
        items += cpi_groups(r)
    if rid == "avgprices":
        pk = json.loads((W / "reports" / "avgprices.picker.json").read_text(encoding="utf-8"))
        P = pk["periods"]; last = P.index(r["period"])
        cols = [last, last - 1, P.index(f"{int(r['period'][:4]) - 1}-{r['period'][5:]}")]
        for dv in pk["divisions"]:
            for g in dv["groups"]:
                for it in g["items"]:
                    for i in cols:
                        # a price changes hands between editions only by revision; a changed unit is not compared
                        items.append((f"{it['label']} / {P[i]}", it["prices"][i], 1))   # the bulletin prints prices with one decimal
        check(pk["count"] == len({it["label"] for dv in pk["divisions"] for g in dv["groups"] for it in g["items"] if it["prices"][last] is not None}), "avgprices: card count equals the items priced in the latest month")
    # one label of the trade bulletin's Figure 2 (re-exports, Sep 2025: 13) is drawn as vertical text that pdftotext does not return; it was read from the rendered page
    VISUAL = {("trade", "إعادة التصدير / 2025-09"): 13}
    # the annual Trade in Services bulletin's Figure 1 donut labels are drawn as paths, not text; read from the rendered page (one decimal)
    VISUAL1 = {("tisa", "الصادرات / السفر"): 63.5, ("tisa", "الصادرات / الخدمات الأخرى"): 18.7, ("tisa", "الواردات / النقل"): 27.4, ("tisa", "الواردات / السفر"): 22.6,
               ("tisa", "الواردات / الأعمال الأخرى"): 14.1, ("tisa", "الواردات / الخدمات الأخرى"): 35.9}
    bad = [(lab, v) for lab, v, d in items if not has(nums, v, d) and not any(rid == k[0] and lab.endswith(k[1]) and round(v) == n_ for k, n_ in VISUAL.items()) and not any(rid == k[0] and lab.endswith(k[1]) and round(v + 1e-9, 1) == n_ for k, n_ in VISUAL1.items())]
    for lab, v in bad:
        check(False, f"{rid}: {lab} = {v} is not printed in the PDF bulletin ({why})")
    if rid == "umrah":
        txt = LAST_TXT
        def has_count(v):
            return f"{int(round(v)):,}" in txt
        # the counts the bulletin prints in its text (Q2 2026), against the card's own values
        d1 = next(c for c in r["charts"] if c["kind"] == "donuts")["groups"][0]["periods"][r["period"]]["slices"]
        g3 = {s_["label"]: s_["points"][-1][1] * 1e6 for s_ in next(c for c in r["charts"] if "الشكل 3" in c["title"])["series"]}
        f4 = {s_["label"]: s_["points"][-1][1] * 1e6 for s_ in next(c for c in r["charts"] if "الشكل 4" in c["title"])["series"]}
        for lab, v in [("foreign males", d1[0]["amount"]), ("foreign females", d1[1]["amount"]), ("internal Saudi", g3["سعوديون ذكور"] + g3["سعوديون إناث"]), ("internal non-Saudi", g3["غير سعوديين ذكور"] + g3["غير سعوديين إناث"]),
                       ("internal males", g3["سعوديون ذكور"] + g3["غير سعوديين ذكور"]), ("internal females", g3["سعوديون إناث"] + g3["غير سعوديين إناث"]),
                       ("Madinah internal visitors", f4["زوار الداخل ذكور"] + f4["زوار الداخل إناث"]), ("Madinah foreign visitors", f4["زوار الخارج ذكور"] + f4["زوار الخارج إناث"]),
                       ("headline total", r["headline"]["value"] * 1e6)]:
            check(has_count(v), f"umrah: {lab} = {int(round(v)):,} is printed in the bulletin text")
        check(has_count(next(x for x in r["charts"] if x["kind"] == "donuts")["groups"][0]["periods"][r["period"]]["slices"][0]["amount"] + d1[1]["amount"]), "umrah: foreign pilgrims total is printed")
        for s_ in ("1.3", "0.7"):     # Figure 4's stale labels (see the card's note): still in the bulletin, so the note stays accurate
            check(s_ in nums, f"umrah: the bulletin's Figure 4 still prints {s_} (card note)")
        check(abs(f4["زوار الداخل ذكور"] / (f4["زوار الداخل ذكور"] + f4["زوار الداخل إناث"]) * 100 - 61.4) < 0.05, "umrah: internal Madinah visitors' male share is 61.4% as printed in the bulletin text")
        check(abs(f4["زوار الخارج ذكور"] / (f4["زوار الخارج ذكور"] + f4["زوار الخارج إناث"]) * 100 - 52.8) < 0.05, "umrah: foreign Madinah visitors' male share is 52.8% as printed in the bulletin text")
    print("ok  " if not bad else "BAD ", rid, f"{len(items) - len(bad)}/{len(items)} figures found in:", why)
print("failures:", len(fails), "| skipped:", skips)
sys.exit(1 if fails else 0)
