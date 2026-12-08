"""Excel export test: download from the charts of every card (top-level charts, the first chart inside each "تفاصيل", every table, and the whole-card workbook), open each .xlsx and
compare its values with the data behind the chart.   Run: <python with openpyxl> -I tests/test_export.py     (needs Google Chrome; skips with a warning when it is not installed)

The page is driven in headless Chrome by a temporary harness page (web/_xl_harness.html, removed afterwards) that clicks every "تنزيل Excel" button, captures the downloaded blob and hands it
back as base64. A file is compared by the kind of chart it came from: every series, every period (all of them, not only the visible ones), the user's default selections, the rebased sheet and the info block.
"""
import base64, html, http.server, io, json, os, pathlib, re, subprocess, sys, threading
try:
    import openpyxl
except ImportError:
    print("SKIP: openpyxl is not installed"); sys.exit(0)

ROOT = pathlib.Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
IDS = ["cpi", "ppi", "rei", "avgprices", "gdp_flash", "gdp_na", "ipi", "trade", "fdi", "labor", "tourism", "bci", "cci", "tis", "wrt", "rbl", "umrah", "tisa"]
fails = []


def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)


if not os.path.exists(CHROME):
    print("SKIP: Chrome not found"); sys.exit(0)

LIVE = os.environ.get("GASTAT_URL", "").rstrip("/")      # e.g. GASTAT_URL=https://gastat-data-monitor-web.vercel.app : the live files are served through a local proxy, so the harness runs on them
HARNESS = WEB / "_xl_harness.html"
import urllib.request
src = urllib.request.urlopen(urllib.request.Request(LIVE + "/", headers={"User-Agent": "gastat-export-test"})).read().decode("utf-8") if LIVE else (WEB / "index.html").read_text(encoding="utf-8")
script = r"""<script>
(async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms)), out = [];
  const pre = document.createElement('pre'); pre.id = 'xlout'; document.body.append(pre);
  const flush = extra => { pre.textContent = JSON.stringify(out) + (extra ? '\n' + extra : ''); };
  addEventListener('error', e => flush('ERROR ' + e.message)); addEventListener('unhandledrejection', e => flush('REJECTED ' + (e.reason && e.reason.message)));
  let blob = null, resolveDl = null;
  const oc = URL.createObjectURL; URL.createObjectURL = b => { blob = b; return oc.call(URL, b); };
  new MutationObserver(m => m.forEach(x => x.addedNodes.forEach(n => { if (n.tagName === 'A' && n.download && resolveDl) { const r = resolveDl; resolveDl = null; r(n.download); } }))).observe(document.body, { childList: true });
  const b64 = bl => new Promise(r => { const f = new FileReader(); f.onload = () => r(f.result.split(',')[1]); f.readAsDataURL(bl); });
  const until = async (f, n = 200) => { for (let k = 0; k < n; k++) { const v = f(); if (v) return v; await sleep(50); } return null; };
  await sleep(500);
  for (const id of %IDS%) {
    location.hash = ''; await sleep(100); location.hash = '#' + id;
    await until(() => document.querySelectorAll('#overlay .xbtn').length > 1);
    await sleep(1200);                                   // lazy tables and pickers fetch their data
    const openMore = () => document.querySelectorAll('#overlay .dmore > button, #overlay .more > button').forEach(b => { if (b.getAttribute('aria-expanded') !== 'true') b.click(); });
    openMore(); await sleep(400);
    const done = new Set(); let i = 0;
    const sweep = async () => {
      for (const b of [...document.querySelectorAll('#overlay .xbtn')]) {
        if (done.has(b) || !b.isConnected) continue; done.add(b);
        blob = null; const dl = new Promise(r => { resolveDl = r; });
        b.click();
        const name = await Promise.race([dl, sleep(30000).then(() => null)]);
        if (name && blob) out.push({ card: id, i: i, label: b.textContent, file: name, b64: await b64(blob) });
        else out.push({ card: id, i: i, label: b.textContent, file: '', b64: '', error: 'no download' });
        i++; flush();
      }
    };
    await sweep();
    for (let round = 0; round < 3; round++) {
      for (const t of [...document.querySelectorAll('#overlay .tab')]) { t.click(); await sleep(500); openMore(); await sleep(300); await sweep(); }
    }
  }
  // scenario: GDP expenditure, real values: government consumption added to private consumption -> rebased sheet follows
  location.hash = ''; await sleep(100); location.hash = '#gdp_na'; await until(() => document.querySelectorAll('#overlay .xbtn').length > 1); await sleep(1200);
  document.querySelectorAll('#overlay .dmore > button').forEach(b => { if (b.getAttribute('aria-expanded') !== 'true') b.click(); }); await sleep(400);
  const tabs = [...document.querySelectorAll('#overlay .tab')].filter(t => t.textContent.includes('الإنفاق التفصيلي، حقيقي'));
  if (tabs.length) {
    tabs[0].click(); await sleep(600);
    const chips = [...document.querySelectorAll('#overlay .chip')];
    const gov = chips.find(ch => ch.textContent.includes('الإنفاق الاستهلاكي النهائي الحكومي')), priv = chips.find(ch => ch.textContent.includes('الإنفاق الاستهلاكي النهائي الخاص'));
    const chart = gov.closest('.chart'); const before = chart.querySelector('.cmphint') ? chart.querySelector('.cmphint').textContent : '';
    gov.click(); await sleep(400);
    const lab = chart.querySelector('.cmplabel') ? chart.querySelector('.cmplabel').textContent : '';
    blob = null; const dl = new Promise(r => { resolveDl = r; }); chart.querySelector('.xbtn').click();
    const name = await Promise.race([dl, sleep(30000).then(() => null)]);
    out.push({ card: 'gdp_na', i: 999, scenario: 'two', before: before, label: lab, file: name || '', b64: name && blob ? await b64(blob) : '' }); flush();
  }
  flush('DONE');
})();
</script></body>""".replace("%IDS%", json.dumps(IDS))
HARNESS.write_text(src.replace("</body>", script), encoding="utf-8")
try:
    class Q(http.server.SimpleHTTPRequestHandler):
        def __init__(s, *a, **k): super().__init__(*a, directory=str(WEB), **k)
        def log_message(s, *a): pass
        def do_GET(s):
            if LIVE and not s.path.startswith("/_xl_harness"):
                try:
                    r = urllib.request.urlopen(urllib.request.Request(LIVE + s.path, headers={"User-Agent": "gastat-export-test", "Cache-Control": "no-cache"}), timeout=60)
                    body = r.read(); s.send_response(200); s.send_header("Content-Type", r.headers.get("Content-Type", "application/octet-stream")); s.send_header("Content-Length", str(len(body))); s.end_headers(); s.wfile.write(body)
                except Exception:
                    s.send_error(404)
                return
            super().do_GET()
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 8767), Q)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    dom = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--dump-dom", "--virtual-time-budget=1500000", "--window-size=1100,900", "http://127.0.0.1:8767/_xl_harness.html?details=1"],
                         capture_output=True, text=True, timeout=900).stdout
    srv.shutdown()
finally:
    HARNESS.unlink(missing_ok=True)
m = re.search(r'<pre id="xlout">(.*?)</pre>', dom, re.S)
check(m is not None, "the harness page produced no output")
raw = html.unescape(m.group(1)) if m else "[]"
check(raw.rstrip().endswith("DONE"), "the harness did not finish: " + raw[raw.find("\n") + 1:][:200] if "\n" in raw else "the harness did not finish")
out = json.loads(raw.split("\n")[0])

REPS = {i: json.loads((WEB / "data" / "reports" / f"{i}.json").read_text(encoding="utf-8")) for i in IDS}


def charts_of(rep):
    top = rep["charts"] if rep.get("schema") == 3 else ([rep["level1"]] if rep.get("level1") else []) + rep.get("level2", []) + rep.get("level3", [])
    def walk(cs):
        for c in cs:
            yield c
            yield from walk(c.get("details") or [])
    return list(walk(top))


def grid(ws):
    return [[c for c in row] for row in ws.iter_rows(values_only=True)]


def table(rows):
    """header + data rows up to the first blank row (the info block follows it)."""
    head = rows[0]; data = []
    for r in rows[1:]:
        if all(v is None for v in r):
            break
        data.append(r)
    return head, data


def same(a, b):
    return a is None and b is None or (a is not None and b is not None and abs(float(a) - float(b)) < 1e-4)


def info_ok(rows, c, label):
    flat = {str(r[0]): r[1] for r in rows if r and r[0] is not None and len(r) > 1}
    check(flat.get("العنوان") == c["title"], f"{label}: info block carries the chart title")
    check("الهيئة العامة للإحصاء" in str(flat.get("المصدر", "")), f"{label}: info block names the source")
    check(flat.get("تاريخ الإصدار"), f"{label}: info block has the release date")
    check(flat.get("الوحدة") is not None, f"{label}: info block has the unit")


checked, detail_files, table_files = {}, 0, 0
for o in [x for x in out if x.get("scenario") == "two"]:
    wb = openpyxl.load_workbook(io.BytesIO(base64.b64decode(o["b64"]))) if o["b64"] else None
    check(wb is not None, "scenario: the two-line export was downloaded")
    if wb:
        check("مقارنة: 100 =" in o["label"] and "ليست أرقام الهيئة" in o["label"], f"scenario: the comparison label and note are on the chart ({o['label'][:60]})")
        check("الأرقام الرسمية" in o["before"], "scenario: with one line selected the chart says it shows official values")
        check(len(wb.sheetnames) == 2, "scenario: two lines export an official sheet and a rebased sheet")
        h1, d1 = table(grid(wb[wb.sheetnames[0]])); h2, d2 = table(grid(wb[wb.sheetnames[1]]))
        check(len(h1) == 3 and len(h2) == 3, "scenario: both selected lines are columns")
        check(all(same(v, 100) for v in d2[0][1:]), "scenario: both rebased lines start at 100")
        check(len(d1) > len(d2) > 8, f"scenario: the official sheet holds every period ({len(d1)}), the rebased one from the first visible period ({len(d2)})")
        check(10 < d1[-1][1] < 5000, f"scenario: official values are SAR billions ({d1[-1][1]})")
out = [x for x in out if x.get("scenario") != "two"]
for o in out:
    rep = REPS[o["card"]]; label = f"{o['card']}#{o['i']} {o['file']}"
    if o.get("error") or not o["b64"]:
        check(False, f"{label}: no download happened"); continue
    check(o["file"].endswith(".xlsx") and re.fullmatch(r"[A-Za-z0-9._-]+", o["file"]) is not None, f"{label}: ASCII .xlsx file name")
    wb = openpyxl.load_workbook(io.BytesIO(base64.b64decode(o["b64"])))
    check(all(len(n) <= 31 for n in wb.sheetnames), f"{label}: sheet names fit Excel's 31 characters")
    if o["label"].startswith("تنزيل البطاقة"):
        cs = charts_of(rep)
        check(o["file"] == f"{rep['slug']}-card-{rep['period']}.xlsx", f"{label}: card file name")
        check(len(wb.sheetnames) >= len(cs) // 2 + 1, f"{label}: one sheet per chart ({len(wb.sheetnames)} sheets for {len(cs)} charts)")
        check(wb.sheetnames[0] == "عن البطاقة", f"{label}: first sheet describes the card")
        checked.setdefault(o["card"], set()).add("card")
        continue
    stem = o["file"][len(rep["slug"]) + 1:-5]
    c = next((c for c in charts_of(rep) if stem.startswith(c["slug"] + "-") and stem[len(c["slug"]) + 1:] == (c.get("period") or rep["period"])), None)
    check(c is not None, f"{label}: file name is report-chart-latestperiod and matches a chart slug")
    if c is None:
        continue
    rows = grid(wb[wb.sheetnames[0]]); head, data = table(rows)
    info_ok(rows, c, label)
    k = c["kind"]; checked.setdefault(o["card"], set()).add(k)
    detail_files += bool(c.get("tab")); table_files += k in ("table_months", "table_sections", "trade_matrix", "trade_cs", "bars_filter", "table_series")
    if k in ("line", "gbars") and not c.get("selectable"):
        for j, s in enumerate(c["series"], 1):
            col = {r[0]: r[j] for r in data}
            check(len(s["points"]) == sum(1 for v in col.values() if v is not None), f"{label}: series '{s['label']}' exports all {len(s['points'])} periods")
            check(all(same(col.get(p), v) for p, v in s["points"]), f"{label}: series '{s['label']}' values equal the chart")
    elif k == "line":
        dflt = c["default"][:1] if c.get("compare_levels") else c["default"]       # a levels-comparison chart opens on its main series only
        want = [s for s in c["series"] if s["label"] in dflt]
        for s in want:
            j = next((i for i, h in enumerate(head) if h and str(h).startswith(s["label"])), None)
            check(j is not None, f"{label}: selected line '{s['label']}' is a column")
            if j is not None:
                col = {r[0]: r[j] for r in data}
                check(all(same(col.get(p), v) for p, v in s["points"]), f"{label}: '{s['label']}' values equal the chart, every period")
        check(len(head) == len(want) + 1, f"{label}: only the selected lines are exported")
        if c.get("compare_levels"):
            check(len(wb.sheetnames) == 1 and len(want) == 1, f"{label}: one selected line exports official values only (no rebased sheet)")
        if c.get("rebase"):
            check(len(wb.sheetnames) == 2, f"{label}: a second sheet holds the rebased values")
            rb = grid(wb[wb.sheetnames[1]]); h2, d2 = table(rb)
            check(all(same(v, 100) for v in d2[0][1:] if v is not None), f"{label}: rebased values start at 100")
            check(any("100 =" in str(r[1]) for r in rb if r and r[0] == "الأساس"), f"{label}: the base period is stated")
            check(any("ليست أرقام الهيئة" in str(r[1]) for r in rb if r and len(r) > 1 and r[1]), f"{label}: the rebased note is there")
    elif k == "panels":
        for j, s in enumerate([c["series"][0], c["series2"][0]], 1):
            col = {r[0]: r[j] for r in data}
            check(all(same(col.get(p), v) for p, v in s["points"]), f"{label}: panel series {j} equals the chart")
    elif k == "donuts":
        per_group = 2 if any(sl.get("amount") is not None for sl in c["groups"][0]["periods"][c["default"]]["slices"]) else 1
        for gi, g in enumerate(c["groups"]):
            gw = grid(wb[wb.sheetnames[gi * per_group]]); gh, gd = table(gw)
            for j, lab in enumerate(gh[1:], 1):
                col = {r[0]: r[j] for r in gd}
                for pk, P in g["periods"].items():
                    f = next((x for x in P["slices"] if x["label"] == lab), None)
                    check(f is not None and same(col.get(pk), f["value"]), f"{label}: donut {gi + 1} '{lab}' share in {pk} equals the chart")
            check(len(gd) == len(g["periods"]), f"{label}: donut {gi + 1}: every period exported")
    elif k == "bars" and c.get("history"):
        h = c["history"]
        for j, r_ in enumerate(h["rows"], 1):
            col = {r[0]: r[j] for r in data}
            check(all(same(col.get(p), v) for p, v in zip(h["periods"], r_["values"]) if v is not None), f"{label}: '{r_['label']}' history equals the chart")
        last = {r[0]: r for r in data}[c["period"]]
        check(all(any(same(last[j], b["value"]) for j in range(1, len(last))) for b in c["bars"]), f"{label}: the bars of the latest period are in the sheet")
    elif k == "bars_pair":
        check(len(head) == 1 + 2 * len(c["bars"]), f"{label}: two columns per category")
        last = {r[0]: r for r in data}[c["period"]]
        check(all(any(same(last[j], b["value"]) for j in range(1, len(last))) and any(same(last[j], b["value2"]) for j in range(1, len(last))) for b in c["bars"]), f"{label}: both measures of the latest period equal the chart")
    elif k == "table_months":
        h = c["history"]; col = {r[0]: r for r in data}
        check(len(data) == len(h["periods"]), f"{label}: every month exported ({len(data)} rows)")
        t = grid(wb[wb.sheetnames[1]]); th, td = table(t)
        check(len(td) == len(c["rows"]) and all(same(td[i][-2], r["yoy"]) and same(td[i][-1], r["mom"]) for i, r in enumerate(c["rows"])), f"{label}: the displayed table (year on year and month on month) equals the chart")
    elif k == "table_series":
        h = c["history"]; col = {r[0]: r for r in data}
        check(len(data) == len(h["periods"]), f"{label}: every period of the full history exported ({len(data)} rows)")
        check(all(same(col[p][j], v) for j, r_ in enumerate(h["rows"], 1) for p, v in zip(h["periods"], r_["values"]) if v is not None), f"{label}: full history equals the chart")
        t = grid(wb[wb.sheetnames[1]]); th, td = table(t)
        check(len(td) == len(c["rows"]) and all(same(td[i][j + 1], v) for i, r in enumerate(c["rows"]) for j, v in enumerate(r["vals"]) if v is not None), f"{label}: the displayed table equals the chart")
    elif k == "bars_period":
        col = {r[0]: r for r in data}
        check(len(data) == len(c["periods"]), f"{label}: every period exported")
        check(all(same(col[p][j + 1], it["values"][i]) for j, it in enumerate(c["items"]) for i, p in enumerate(c["periods"]) if it["values"][i] is not None), f"{label}: values equal the chart")
    elif k == "waterfall":
        check(len(data) == len(c["periods"]), f"{label}: every period exported")
        p = c["default"]; row = {r[0]: r for r in data}[p]
        check(same(row[-1], c["totals"][p]), f"{label}: total of {p} equals the chart")
    elif k == "table_sections":
        n = sum(len(s["rows"]) for s in c["sections"]); check(len(data) == n, f"{label}: every row of every section ({len(data)} vs {n})")
        h = json.loads((WEB / c["hist_src"]).read_text(encoding="utf-8"))
        check(len(wb.sheetnames) == 3, f"{label}: index and change history sheets follow the table")
        hs, hd = table(grid(wb[wb.sheetnames[2]]))
        keyed = [(f"{s['label']} › {r['label']}", r) for s in c["sections"] for r in s["rows"] if r.get("hk")]
        check(len(hs) == len(keyed) + 1 and len(hd) == len(h["periods"]), f"{label}: {len(keyed)} items x {len(h['periods'])} months of {c['hist_measure']} history")
        for j, (nm, r) in enumerate(keyed[:60], 1):
            col = [x[j] for x in hd]
            check(all(same(v, w) for v, w in zip(col, h["series"][r["hk"]][c["hist_measure"]])), f"{label}: history of {nm} equals the published series")
            check(same(col[-1], r["change"]), f"{label}: the last month of {nm} equals the table's own figure ({col[-1]} vs {r['change']})")
    elif k == "bars_filter":
        g = c["groups"][c["default"]]; check(len(data) == len(g) and all(same(data[i][1], b["value"]) for i, b in enumerate(g)), f"{label}: the selected section equals the chart")
        if not c.get("hist_src"):          # a snapshot table (the register-based labour breakdowns): the second sheet holds every choice side by side
            check(len(wb.sheetnames) == 2, f"{label}: a second sheet holds every choice")
            ah, ad = table(grid(wb[wb.sheetnames[1]]))
            check(ah[1:] == c["filters"], f"{label}: the second sheet has one column per choice")
            for j, flt in enumerate(c["filters"], 1):
                want = {b["label"]: b["value"] for b in c["groups"][flt]}
                check(all(same(r[j], want[r[0]]) for r in ad if r[0] in want and r[j] is not None) and sum(1 for r in ad if r[0] in want) == len(want), f"{label}: choice '{flt}' equals the chart")
        else:
            check(len(wb.sheetnames) == 3, f"{label}: a second sheet holds every section and a third the history of the general index")
            h = json.loads((WEB / c["hist_src"]).read_text(encoding="utf-8")); hh, hd = table(grid(wb[wb.sheetnames[2]]))
            check(len(hd) == len(h["periods"]) and len(hh) == len(h["series"]) + 1, f"{label}: {len(h['series'])} regions x {len(h['periods'])} months")
            gen = {b["label"].split(" / ")[-1].strip(): b["value"] for b in c["groups"][c["hist_filter"]]}
            check(all(same(hd[-1][i + 1], gen[n]) for i, n in enumerate(hh[1:]) if n in gen), f"{label}: the last month of every region equals the table")
    elif k == "avg_picker":
        pk = json.loads((WEB / "data" / "reports" / "avgprices.picker.json").read_text(encoding="utf-8"))
        items = {it["label"]: it for dv in pk["divisions"] for g in dv["groups"] for it in g["items"]}
        sel = [items[l] for l in pk["default"] if l in items]
        check(len(data) == len(pk["periods"]) and len(head) == len(sel) + 1, f"{label}: all {len(pk['periods'])} months and the selected products only")
        for j, it in enumerate(sel, 1):
            check(all(same(r[j], it["prices"][i]) for i, r in enumerate(data)), f"{label}: prices of '{it['label']}' equal the picker data, every month")
    elif k in ("trade_matrix", "trade_cs"):
        check(len(data) > 3 and len(head) >= 3, f"{label}: {k} sheet has data ({len(data)} rows)")
    elif k == "bars":
        check(len(data) == len(c["bars"]), f"{label}: snapshot rows equal the chart")
    else:
        check(False, f"{label}: no comparison written for kind {k}")

for cid in IDS:
    got = checked.get(cid, set())
    check("card" in got, f"{cid}: the whole-card workbook downloaded")
    check(len(got - {"card"}) >= 1, f"{cid}: at least one chart was downloaded and compared ({sorted(got)})")
check(detail_files >= 5, f"charts inside the details were downloaded and compared ({detail_files})")
check(table_files >= 3, f"tables were downloaded and compared ({table_files})")
print("files checked:", len(out), "| inside details:", detail_files, "| tables:", table_files, "| failures:", len(fails))
sys.exit(1 if fails else 0)
