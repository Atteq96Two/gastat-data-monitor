"""Report schema 2 (round 2): one chart at level 1, up to three at level 2, tabs at level 3, a "why this chart" caption on every chart,
sourced explanations, and weights next to items.

A spec with `schema: 2` is built here. Chart kinds:
  line         series: [selectors]                       fixed lines
               pick:   {dataset, name/names, ...}        many lines the reader picks from (at most 6 shown at once), optional weights
  bars         items:  {selector}                        latest value per item, optional weights
  bars_filter  a dropdown (e.g. a spending division) that changes which bars (e.g. regions) are shown
  cpi_tree     one tab per division with its groups and items (weight, index, annual and monthly change)
  avg_updown / avg_trend / avg_tables   Average Prices: how many items rose and fell, trend by division, items of each division
Every number comes from a stored table; a selector that does not resolve stops the build. Nothing is computed except where a chart says so
in its `why`/`note` (median change of a division's items; counts of items that rose or fell).
"""
import re, statistics
import pandas as pd
import yaml
from gastat import reportdata as R
from gastat.grid import norm

GLOSS = yaml.safe_load((R.SPECS / "_glossary.yaml").read_text(encoding="utf-8"))


def gloss(ids):
    return [dict(id=i, **GLOSS[i]) for i in ids or []]


def _key(s):
    return norm(R.clean_label(str(s)))


def label_of(name, c):
    for pat, lab in c.get("label_map") or []:
        if re.search(pat, name):
            return lab
    if c.get("label_re"):
        m = re.search(c["label_re"], name)
        if m:
            return m.group(1).strip()
    return R.clean_label(name)


def weight_map(w):
    """{normalised label: weight in percent} from a weights table; the newest release wins."""
    df = R.select(dict(w, measure="weight"))
    out = {}
    for (_, name), g in df.groupby(["block", "_name"], sort=False):
        m = re.search(w.get("key_re", r"^(.*?)\s*\|"), name)
        k = _key(m.group(1) if m else name)
        g = g.sort_values(["_ord", "release_date"])
        out[k] = float(g["value"].iloc[-1])
    for a, b in (w.get("alias") or {}).items():
        if _key(b) in out:
            out[_key(a)] = out[_key(b)]
    return out


def common(c, extra=None):
    d = dict(title=c["title_ar"], kind=c["kind"], unit=c.get("unit_ar", ""), why=c["why_ar"], explain=gloss(c.get("explain")), note=c.get("note_ar", ""))
    if c.get("tab"):
        d["tab"] = c["tab"]
    if c.get("events"):
        d["events"] = c["events"]
    if c.get("base") is not None:
        d["base"] = c["base"]
    for k in ("rebase", "rebase_from", "breaks", "picker", "compare", "emphasis", "export", "default_range", "neutral", "compare_levels", "dots", "fold_notes", "ranges", "labels", "label_dec", "window", "line_series", "xorder", "int", "keep_order", "amount_unit", "picker_label", "stack", "ymin", "corner", "transpose", "dec", "ref_line"):
        if c.get(k) is not None:
            d[k] = c[k]
    d.update(extra or {})
    return d


def line_chart(c):
    if "pick" in c:
        p = c["pick"]
        assert "period_type" in p, f"{c['title_ar']}: a pick needs a period_type (monthly lines never carry annual rows)"
        sel = {k: p[k] for k in ("dataset", "block", "measure", "period_type", "name", "exclude") if k in p}
        df = R.select(sel)
        if p.get("names"):
            df = df[df["_name"].isin(p["names"])]
        wm = weight_map(p["weights"]) if p.get("weights") else {}
        series = []
        for (_, name), g in df.groupby(["block", "_name"], sort=False):
            if g["period"].nunique() < p.get("min_points", 8):
                continue
            lab = label_of(name, p)
            s = R.to_series(g, lab)
            k = _key(lab)
            if p.get("mul") or p.get("div"):
                f = p.get("mul", 1) / p.get("div", 1)
                s["points"] = [[q, R.sig(v * f)] for q, v in s["points"]]
            if k in wm:
                s["weight"] = round(wm[k], 2)
            series.append(s)
        if not series:
            raise ValueError(f"{c['title_ar']}: the pick resolved to no series")
        if wm:
            series.sort(key=lambda s: -(s.get("weight") or 0))
        labels = [s["label"] for s in series]
        default = p.get("default") or labels[:3]
        for d_ in default:
            assert d_ in labels, f"{c['title_ar']}: default '{d_}' is not among {labels}"
        ds = p["dataset"]
        return common(c, dict(kind="line", series=series, selectable=True, default=default, period=series[0]["points"][-1][0], scale=1,
                              source=R.source_of(series[0], ds)))
    series = [R.ser(x) for x in c["series"]]
    for x, s in zip(c["series"], series):
        if x.get("weight_of"):
            s["weight"] = round(weight_map(x["weight_of"]).get(_key(x["weight_of"]["label"])), 2)
    extra = dict(selectable=True, default=c.get("default") or [series[0]["label"]]) if c.get("selectable") else {}
    return common(c, dict(kind="line", series=series, period=series[0]["points"][-1][0], scale=1, source=R.source_of(series[0], c["series"][0]["dataset"]), **extra))


def bars_chart(c):
    it = c["items"]
    wm = weight_map(c["weights"]) if c.get("weights") else {}
    pairs = R.many(it, it.get("min_points", 1))
    bars, lastp = [], max(g["_ord"].max() for _, g in pairs)
    for name, g in pairs:
        g = g.sort_values(["_ord", "release_date"]).drop_duplicates("period", keep="last")
        r = g.iloc[-1]
        if r["_ord"] != lastp:
            continue
        lab = label_of(name, it)
        b = dict(label=lab, value=R.sig(r["value"] * it.get("mul", 1) / it.get("div", 1)), cell=r["source_cell"])
        latest_row = r
        if _key(lab) in wm:
            b["weight"] = round(wm[_key(lab)], 2)
        bars.append(b)
    if it.get("order"):    # fixed order given in the spec (labels not listed go last)
        pos = {l: i for i, l in enumerate(it["order"])}
        bars.sort(key=lambda b: pos.get(b["label"], len(pos)))
    else:
        bars.sort(key=lambda b: -b["value"])
    lp = latest_row            # a row of the latest period (the last group iterated may end in an earlier one)
    hist = {}
    for name, gg in pairs:
        gg = gg.sort_values(["_ord", "release_date"]).drop_duplicates("period", keep="last")
        hist[label_of(name, it)] = list(zip(gg["period"], gg["value"]))
    hist = _hist({b["label"]: hist[b["label"]] for b in bars}, it.get("mul", 1) / it.get("div", 1))
    return common(c, dict(kind="bars", bars=bars, history=hist, period=lp["period"], scale=1,
                          source=dict(file=lp["source_file_url"], sheet=str(R.load(it["dataset"])["sheet"].iloc[0]), release=str(lp["release_date"]))))


def _regions_history(c, spec):
    """Month-on-month change of the general index of each region, every month (sheet 4.3): the history behind the 'general index' view of the region-by-division table.
    GASTAT publishes the division detail for the latest month only, so the other views have no history to export."""
    cols = _month_cols(c["history"]["dataset"])
    periods = sorted({p for s_ in cols.values() for p in s_})
    series = {lab: [round(s_[p], 4) if p in s_ else None for p in periods] for (lab, _), s_ in cols.items()}
    name = f"{spec['id']}.regionshistory.json"
    R.webdata.jdump(R.WEB / "reports" / name, dict(periods=periods, series=series, filter=c["history"]["filter"]))
    return f"data/reports/{name}", series, periods


def bars_filter(c, spec=None):
    p = c["filter_bars"]
    df = R.select({k: p[k] for k in ("dataset", "block", "measure", "period_type", "name", "exclude") if k in p})
    groups, order = {}, []
    for (_, name), g in df.groupby(["block", "_name"], sort=False):
        fm, lm = re.search(p["filter_re"], name), re.search(p["label_re"], name)
        if not (fm and lm):
            continue
        f = R.clean_label(fm.group(1).strip())
        for pat_, lab_ in p.get("filter_map") or []:       # canonical filter names (the sheets spell male and female in different ways)
            if re.search(pat_, f):
                f = lab_; break
        if p.get("filters") and f not in p["filters"]:
            continue
        g = g.sort_values(["_ord", "release_date"])
        r = g.iloc[-1]
        if f not in groups:
            groups[f] = []; order.append(f)
        lab = lm.group(1).strip()
        for pat_, lab_ in p.get("label_map") or []:
            if re.search(pat_, lab):
                lab = lab_; break
        groups[f].append(dict(label=lab, value=(float(round(r["value"])) if p.get("exact") else R.sig(r["value"] / p.get("div", 1))), cell=r["source_cell"]))
    for f in groups:
        if not p.get("keep_order"):
            groups[f].sort(key=lambda b: -b["value"])
    if p.get("filters"):
        order = [x for x in p["filters"] if x in groups]
    default = p.get("default") if p.get("default") in groups else order[0]
    r = g.iloc[-1]
    extra = {}
    if c.get("history") and spec:
        src, hs, hp = _regions_history(c, spec)
        gen = c["history"]["filter"]
        for b in groups[gen]:
            reg = b["label"].split(" / ")[-1].strip()
            assert reg in hs and abs(hs[reg][-1] - b["value"]) < 0.005 and hp[-1] == r["period"], f"{c['title_ar']}: region history for {reg} does not end at the table's value"
        extra = dict(hist_src=src, hist_filter=gen)
    return common(c, dict(kind="bars_filter", filters=order, groups=groups, default=default, period=r["period"], scale=1, **extra,
                          source=dict(file=r["source_file_url"], sheet=str(R.load(p["dataset"])["sheet"].iloc[0]), release=str(r["release_date"]))))


# ---------------------------------------------------------------- CPI: division -> groups -> items
def cpi_tree(c):
    """One tab per division: the division, then its groups and items in the order of GASTAT's table, with weight, index and changes."""
    ds = c["dataset"]
    df = R.load(ds)
    latest = df.loc[df["_ord"] == df["_ord"].max()]
    rn = lambda cell: int(re.search(r"R(\d+)C", cell).group(1))     # noqa: E731
    nodes = {}
    for r in latest.itertuples():
        k = rn(r.source_cell)
        n = nodes.setdefault(k, dict(label=R.clean_label(r.row_label_ar), level=int(r.row_level or 0), weight=None, index=None, yoy=None, mom=None, cell=None))
        if r.measure_type == "weight":
            n["weight"] = R.sig(r.value)
        elif r.measure_type == "index":
            n["index"] = R.sig(r.value); n["cell"] = r.source_cell
    # itertuples hides underscore columns: read the offsets explicitly
    for k, off, mt, v in zip(latest["source_cell"].map(rn), latest["_off"], latest["measure_type"], latest["value"]):
        if mt == "rate" and off == 12:
            nodes[k]["yoy"] = R.sig(v)
        elif mt == "rate" and off == 1:
            nodes[k]["mom"] = R.sig(v)
    period = latest["period"].iloc[0]
    tabs, cur, divisions = [], None, []
    for k in sorted(nodes):
        n = nodes[k]
        if n["level"] == 0:
            continue
        if n["level"] == 1:
            cur = dict(division=n, rows=[])
            divisions.append(cur)
        if cur is not None:
            cur["rows"].append(n)
    ref = latest.iloc[0]
    for d in divisions:
        div = d["division"]
        rows = [dict(label=n["label"], level=n["level"], weight=n["weight"], value=n["index"], change=n["yoy"], change2=n["mom"]) for n in d["rows"]]
        tabs.append(common(c, dict(kind="table", tab=div["label"], title=div["label"], period=period, scale=1,
                                    columns=dict(weight="الوزن %", value="الرقم القياسي", change="التغير السنوي %", change2="التغير الشهري %"),
                                    rows=rows, source=dict(file=ref["source_file_url"], sheet=str(ref["sheet"]), release=str(ref["release_date"])))))
    return tabs


# ---------------------------------------------------------------- Average Prices
def _avg_frame(c):
    d = R.load(c["dataset"])
    rules = [(re.compile(m["groups"]), m["division"]) for m in c["division_map"]]
    def division(g):
        for rx, dv in rules:
            if rx.search(g):
                return dv
        raise ValueError(f"average prices: the group '{g[:60]}' has no division in the spec (division_map)")
    d = d.copy()
    d["_div"] = d["row_group"].map(division)
    return d


def _avg_changes(d, period):
    """Published annual change of every item in `period` (the column compares with the same month a year earlier)."""
    r = d[(d["measure_type"] == "rate") & (d["period"] == period) & (d["_off"] == 12)]
    return r.sort_values("release_date").drop_duplicates("row_label_ar", keep="last")


def avg_updown(c, d):
    last = d[d["measure_type"] == "level"]["period"].max()
    r = _avg_changes(d, last)
    rows = []
    for dv, g in sorted(r.groupby("_div"), key=lambda kv: -len(kv[1])):
        v = g["value"]
        rows.append(dict(label=dv, up=int((v > 0.005).sum()), down=int((v < -0.005).sum()), flat=int((v.abs() <= 0.005).sum()), total=int(len(v))))
    tot = dict(label="كل البنود", up=sum(x["up"] for x in rows), down=sum(x["down"] for x in rows), flat=sum(x["flat"] for x in rows), total=sum(x["total"] for x in rows))
    ref = r.iloc[0]
    return common(c, dict(kind="updown", rows=[tot] + rows, period=last, scale=1, source=dict(file=ref["source_file_url"], sheet=str(ref["sheet"]), release=str(ref["release_date"]))))


def avg_trend(c, d):
    per = sorted(d[d["measure_type"] == "level"]["period"].unique())
    per26 = [p for p in per if p.startswith("2026")]
    series = []
    for dv in sorted(d["_div"].unique()):
        pts = []
        for p in per26:
            g = _avg_changes(d, p)
            v = g[g["_div"] == dv]["value"].tolist()
            if v:
                pts.append([p, R.sig(statistics.median(v))])
        if len(pts) >= 3:
            series.append(dict(label=dv, points=pts, unit="%", cell=None, release=None, file=None))
    ref = d[d["measure_type"] == "rate"].sort_values("release_date").iloc[-1]
    cnt = d[(d["measure_type"] == "level") & (d["period"] == per[-1])].groupby("_div").size()
    default = sorted((s["label"] for s in series), key=lambda x: -cnt.get(x, 0))[:3]      # the divisions with the most items
    return common(c, dict(kind="line", series=series, selectable=True, default=default, period=per26[-1], scale=1, computed=True,
                          source=dict(file=ref["source_file_url"], sheet=str(ref["sheet"]), release=str(ref["release_date"]))))


def avg_tables(c, d):
    lv = d[d["measure_type"] == "level"]
    last = lv["period"].max()
    yoy = _avg_changes(d, last).set_index("row_label_ar")["value"].to_dict()
    mm = d[(d["measure_type"] == "rate") & (d["period"] == last) & (d["_off"] == 1)].sort_values("release_date").drop_duplicates("row_label_ar", keep="last").set_index("row_label_ar")["value"].to_dict()
    tabs = []
    ref = lv.sort_values("release_date").iloc[-1]
    for dv, g in lv.groupby("_div"):
        rows = []
        for item, gi in g.groupby("row_label_ar"):
            gi = gi.sort_values(["_ord", "release_date"]).drop_duplicates("period", keep="last")
            if gi["period"].iloc[-1] != last:
                continue
            rows.append(dict(label=R.clean_label(item), level=2, value=R.sig(gi["value"].iloc[-1]), pack=str(gi["row_unit"].iloc[-1] or ""), change=yoy.get(item), change2=mm.get(item),
                             spark=[[p, R.sig(x)] for p, x in zip(gi["period"], gi["value"])], cell=gi["source_cell"].iloc[-1]))
        rows.sort(key=lambda x: -(x["change"] if x["change"] is not None else -999))
        if rows:
            tabs.append(common(c, dict(kind="table", tab=dv, title=dv, period=last, scale=1,
                                        columns=dict(value="السعر (ريال)", change="التغير السنوي %", change2="التغير الشهري %"),
                                        rows=rows, source=dict(file=ref["source_file_url"], sheet=str(ref["sheet"]), release=str(ref["release_date"])))))
    order = {}
    for i, m in enumerate(c["division_map"]):
        order.setdefault(m["division"], i)
    tabs.sort(key=lambda t: order.get(t["tab"], 99))
    return tabs


def build_avg_headline(spec, rep):
    d = R.load(spec["dataset"])
    items = spec["items"]
    h = spec["headline"]
    it = next(x for x in items if x["key"] == h["item"])
    g = d[(d["measure_type"] == "level") & d["row_label_ar"].str.contains(it["row"], regex=True)]
    s = R.to_series(g, it["label_ar"], merge=True)
    ch = d[(d["measure_type"] == "rate") & (d["_off"] == 1) & d["row_label_ar"].str.contains(it["row"], regex=True)]
    ch = ch.sort_values(["_ord", "release_date"]).drop_duplicates("period", keep="last").iloc[-1]
    assert ch["period"] == s["points"][-1][0], "published monthly change is for another period"
    cv = R.published_vs_computed("avgprices", s["points"], R.sig(ch["value"]), 1)
    rep["headline"] = dict(label=h["label_ar"], value=s["points"][-1][1], unit=it["unit_ar"], period=s["points"][-1][0],
                           change=dict(value=cv, unit="%", kind="pct", ref=s["points"][-2][0], basis="عن الشهر السابق"), direction=R.direction(cv), press_release_value=None)
    rep["period"] = s["points"][-1][0]; rep["release_date"] = s["release"]
    rep["source"] = R.source_of(s, spec["dataset"])
    return s


def _unit_key(u):
    return re.sub(r"\s", "", str(u or "")).lower().replace("m²", "m2").replace("m³", "m3")


def avg_picker(c, spec, rep):
    """Average Prices: every item's price in riyals, month by month from `since`, grouped as GASTAT's sheet groups them (division, then group).
    Each month's price comes from the newest edition that carries it. A change of unit between two months breaks the line: old and new units are never joined."""
    a = spec["avg"]
    d = _avg_frame(a)
    d = d[(d["measure_type"] == "level") & (d["period"] >= c["since"])]
    d = d.sort_values(["_ord", "release_date"]).drop_duplicates(["row_label_ar", "period"], keep="last")
    periods = sorted(d["period"].unique(), key=lambda p: R.I.ordinal(p)[0])
    pidx = {p: i for i, p in enumerate(periods)}
    order = []
    for m in a["division_map"]:
        if m["division"] not in order:
            order.append(m["division"])
    divs = {}
    for item, g in d.groupby("row_label_ar", sort=False):
        div, grp = g["_div"].iloc[0], R.clean_label(g["row_group"].iloc[0])
        prices, units, breaks = [None] * len(periods), [None] * len(periods), []
        for per, v, u in zip(g["period"], g["value"], g["row_unit"]):
            prices[pidx[per]] = R.sig(v); units[pidx[per]] = _unit_key(u)
        last_u = None
        for i, u in enumerate(units):
            if u is None:
                continue
            if last_u is not None and u != last_u:
                breaks.append(i)
            last_u = u
        unit_now = str(g.sort_values("_ord")["row_unit"].iloc[-1] or "").strip()
        divs.setdefault(div, {}).setdefault(grp, []).append(dict(label=R.clean_label(item), unit=unit_now, prices=prices, breaks=breaks))
    out = []
    for dv in order:
        if dv in divs:
            out.append(dict(label=dv, groups=[dict(label=gl, items=its) for gl, its in divs[dv].items()]))
    last = periods[-1]
    n_items = int(d[d["period"] == last]["row_label_ar"].nunique())
    ref = d[d["period"] == last].iloc[0]
    src = dict(file=ref["source_file_url"], sheet=str(ref["sheet"]), release=str(ref["release_date"]))
    name = f"{spec['id']}.picker.json"
    labels = [it["label"] for dv in out for g in dv["groups"] for it in g["items"]]
    default = []
    for rx in c.get("default_re", []):
        m = next((l for l in labels if re.search(rx, l)), None)
        assert m, f"avg picker: default '{rx}' matches no item"
        default.append(m)
    R.webdata.jdump(R.WEB / "reports" / name, dict(periods=periods, divisions=out, unit="ريال", count=n_items, default=default))
    rep["period"] = last
    rep["release_date"] = src["release"]
    rep["source"] = src
    rep["card_face"] = dict(period=last, count=n_items)
    return common(c, dict(kind="avg_picker", src=f"data/reports/{name}", period=last, scale=1, count=n_items, source=src))


# ---------------------------------------------------------------- Trade: exports, imports and net by item and period
MONTH_RX = re.compile(r"^\d{4}-\d{2}$")


def _trade_frame(ds, c, flows=True):
    df = R.load(ds)
    df = df[df["measure_type"] == "level"]
    if c.get("exclude"):
        df = df[~df["row_label_ar"].str.contains(c["exclude"], regex=True)]
    return df.sort_values(["_ord", "release_date"])


def _src(df):
    r = df.iloc[-1]
    return dict(file=r["source_file_url"], sheet=str(r["sheet"]), release=str(r["release_date"]))


def trade_rows(c):
    """Exports, imports (SAR million) of every item of a trade table, aligned to its periods (months, quarters, years)."""
    df = _trade_frame(c["dataset"], c)
    xr, mr = re.compile(c.get("exports_re", "^صادرات")), re.compile(c.get("imports_re", "^واردات"))
    df = df.assign(_flow=df["col_label_ar"].map(lambda t: "x" if xr.search(t) else ("m" if mr.search(t) else None))).dropna(subset=["_flow"])
    df = df.drop_duplicates(["block", "row_label_ar", "_flow", "period"], keep="last")
    periods = sorted(df["period"].unique(), key=lambda p: R.I.ordinal(p)[0])
    pidx = {p: i for i, p in enumerate(periods)}
    groups = c.get("groups") or {}
    rows = {}
    for blk, lab, fl, per, val in zip(df["block"], df["row_label_ar"], df["_flow"], df["period"], df["value"]):
        rows.setdefault((blk, lab), dict(x=[None] * len(periods), m=[None] * len(periods)))[fl][pidx[per]] = round(float(val), 1)
    out, glabels = [], []
    total_rx = re.compile(c.get("total_re", r"^(الإجمالي|المجموع)( العام)?$"))
    for (blk, lab), v in rows.items():
        label = R.clean_label(lab).strip(" :")
        g = groups.get(str(blk))
        if c.get("group_re"):
            m = re.match(c["group_re"], lab)
            if m:
                g, label = m.group(1).strip(), m.group(2).strip()
        if g is not None and g not in glabels:
            glabels.append(g)
        out.append(dict(label=label, g=glabels.index(g) if g is not None else None, total=bool(total_rx.search(label)), x=v["x"], m=v["m"]))
    return dict(periods=periods, groups=glabels, rows=out), df


def _default_month(periods):
    return next(p for p in reversed(periods) if MONTH_RX.match(p))


def trade_matrix(c, spec):
    data, df = trade_rows(c)
    name = f"{spec['id']}.{c['key']}.json"
    R.webdata.jdump(R.WEB / "reports" / name, dict(data, default=_default_month(data["periods"]), unit="مليون ريال"))
    return [common(c, dict(kind="trade_matrix", src=f"data/reports/{name}", period=_default_month(data["periods"]), scale=1, source=_src(df)))]


def net_bars(c, spec):
    data, df = trade_rows(c)
    per = _default_month(data["periods"]); i = data["periods"].index(per)
    items = [r for r in data["rows"] if not r["total"] and r["x"][i] is not None and r["m"][i] is not None]
    top = sorted(items, key=lambda r: -(r["x"][i] + r["m"][i]))[: c.get("top", 10)]
    bars = [dict(label=r["label"], value=R.sig((r["x"][i] - r["m"][i]) / 1000), weight=None) for r in top]
    bars.sort(key=lambda b: -b["value"])
    hist = _hist({r["label"]: [(p, (r["x"][j] - r["m"][j]) / 1000) for j, p in enumerate(data["periods"]) if r["x"][j] is not None and r["m"][j] is not None] for r in top})
    return [common(c, dict(kind="bars", bars=bars, history=hist, period=per, scale=1, computed=True, source=_src(df)))]


def trade_cs(c, spec):
    """Non-oil exports and imports by country and main section (sheets 6.1 and 6.2), one month per edition: the 30 biggest partners of each section and month."""
    dx, dm = _trade_frame(c["exports_dataset"], c), _trade_frame(c["imports_dataset"], c)
    dx, dm = [d[d["period"].map(lambda p: bool(MONTH_RX.match(p)))].drop_duplicates(["row_label_ar", "col_label_ar", "period"], keep="last") for d in (dx, dm)]
    colno = lambda cell: int(re.search(r"C(\d+)$", cell).group(1))     # noqa: E731
    sections = [s for s, _ in sorted(((s, colno(cc)) for s, cc in zip(dx["col_label_ar"], dx["source_cell"])), key=lambda t: t[1])]
    sections = list(dict.fromkeys(sections))
    periods = sorted(set(dx["period"]) | set(dm["period"]), key=lambda p: R.I.ordinal(p)[0])
    x = {(a, b, p): v for a, b, p, v in zip(dx["col_label_ar"], dx["row_label_ar"], dx["period"], dx["value"])}
    m = {(a, b, p): v for a, b, p, v in zip(dm["col_label_ar"], dm["row_label_ar"], dm["period"], dm["value"])}
    countries = sorted({k[1] for k in x} | {k[1] for k in m})
    data = {}
    for si, sec in enumerate(sections):
        for pi, per in enumerate(periods):
            lst = [(ct, x.get((sec, ct, per)) or 0.0, m.get((sec, ct, per)) or 0.0) for ct in countries]
            lst = [t for t in lst if t[1] or t[2]]
            lst.sort(key=lambda t: -(t[1] + t[2]))
            if lst:
                data[f"{si}|{pi}"] = [[R.clean_label(ct), round(a, 1), round(b, 1)] for ct, a, b in lst[:30]]
    name = f"{spec['id']}.{c['key']}.json"
    R.webdata.jdump(R.WEB / "reports" / name, dict(periods=periods, sections=[R.clean_label(s) for s in sections], data=data, default=periods[-1], unit="مليون ريال"))
    return [common(c, dict(kind="trade_cs", src=f"data/reports/{name}", period=periods[-1], scale=1, source=_src(dx)))]


# ---------------------------------------------------------------- round 3A: price cards
def _months_back(p, n):
    y, m = int(p[:4]), int(p[5:7]) - n
    while m < 1:
        y, m = y - 1, m + 12
    return f"{y}-{m:02d}"


def bars_period(c):
    """The same bars for every period of a table, with a period picker (e.g. annual change of each spending division in any month)."""
    it = c["items"]
    wm = weight_map(c["weights"]) if c.get("weights") else {}
    pairs = R.many(it, it.get("min_points", 1))
    periods = sorted({p for _, g in pairs for p in g["period"]}, key=lambda p: R.I.ordinal(p)[0])
    f = it.get("mul", 1) / it.get("div", 1)
    items = []
    for name, g in pairs:
        g = g.sort_values(["_ord", "release_date"]).drop_duplicates("period", keep="last")
        v = dict(zip(g["period"], g["value"]))
        lab = label_of(name, it)
        d = dict(label=lab, values=[R.sig(v[p] * f) if p in v else None for p in periods])
        if _key(lab) in wm:
            d["weight"] = round(wm[_key(lab)], 2)
        items.append(d)
    last = g.iloc[-1]
    return common(c, dict(kind="bars_period", periods=periods, items=items, default=periods[-1], period=periods[-1], scale=1,
                          source=dict(file=last["source_file_url"], sheet=str(R.load(it["dataset"])["sheet"].iloc[0]), release=str(last["release_date"]))))


def cpi_contrib(c):
    """Contribution of each spending division to annual inflation, in percentage points, for months whose year-ago month lies inside the current methodology.
    Derived, not published: each division's weighted price rise since the year-ago month, taken relative to the link month (start of the current methodology),
    as a share of the whole basket, scaled so that the parts add up to the published annual inflation."""
    link = c["link"]
    wm = weight_map(c["weights"])
    def series(sel, name):
        return dict(R.to_series(R.select(dict(sel, name="^" + re.escape(name) + "$")), name)["points"])
    S = {n: series(c["index"], n) for n in c["divisions"]}
    ann = series(c["annual"], c["annual"]["name_exact"])
    W = {n: wm[_key(n)] for n in c["divisions"]}
    periods = [p for p in sorted(ann) if p in S[c["divisions"][0]] and _months_back(p, 12) >= link and all(_months_back(p, 12) in S[n] and p in S[n] for n in c["divisions"])]
    data, totals, parts = {}, {}, {}
    for t in periods:
        t0 = _months_back(t, 12)
        den = sum(W[n] * S[n][t0] / S[n][link] for n in W)
        f = {n: W[n] * (S[n][t] - S[n][t0]) / S[n][link] / den * 100 for n in W}
        sf = sum(f.values())
        assert abs(sf - ann[t]) < 0.25, f"cpi contributions: shares add to {sf:.3f} but published annual inflation is {ann[t]:.3f} in {t}"
        k = ann[t] / sf
        data[t] = sorted(([n, round(f[n] * k, 3)] for n in W), key=lambda x: -x[1])
        totals[t] = round(ann[t], 3)
    d = c["index"]
    ref = R.to_series(R.select(dict(c["annual"], name="^" + re.escape(c["annual"]["name_exact"]) + "$")))
    return common(c, dict(kind="waterfall", periods=periods, data=data, totals=totals, default=periods[-1], period=periods[-1], scale=1,
                          source=R.source_of(ref, c["annual"]["dataset"])))


def _month_cols(ds):
    """{(column label, column number): {month: value}} of a sheet laid out as one column per series (the time-series sheets 4.x and 5.x)."""
    d = R.load(ds)
    d = d[d["period"].str.match(r"^\d{4}-\d{2}$")].copy()
    d["_c"] = d["source_cell"].str.extract(r"C(\d+)$")[0].astype(int)
    out = {}
    for (lab, col), g in d.groupby(["col_label_ar", "_c"], sort=False):
        g = g.sort_values("release_date").drop_duplicates("period", keep="last")
        out[(R.clean_label(lab).split(" / ")[-1].strip(), col)] = dict(zip(g["period"], g["value"]))
    return out


def _tree_history(c, secs, spec):
    """The full monthly history behind the CPI tree tables: index level and the published year-on-year and month-on-month rates of every group and item (sheets 5.1 to 5.3).
    Written to a file the Excel button fetches on demand. A row is matched to its column by name, and by the latest index when a name repeats; the match must reproduce the table's own figures."""
    h = c["history"]
    idx, yoy, mom = _month_cols(h["index"]), _month_cols(h["yoy"]), _month_cols(h["mom"])
    last = max(p for s_ in idx.values() for p in s_)
    periods = sorted({p for s_ in idx.values() for p in s_})
    series, miss = {}, 0
    for si, sec in enumerate(secs):
        for ri, row in enumerate(sec["rows"]):
            cands = [k for k in idx if k[0] == row["label"]]
            k = next((k for k in cands if row.get("value") is not None and abs(idx[k].get(last, -1) - row["value"]) < 0.002), None)
            ch = (yoy if c["measure"] == "yoy" else mom).get(k, {}).get(last)
            if k is None or (row.get("change") is not None and (ch is None or abs(ch - row["change"]) > 0.01)):
                miss += 1; continue          # deeper items the history sheets do not list, or a repeated name that is another row
            row["hk"] = f"{si}.{ri}"
            series[row["hk"]] = dict(index=[round(idx[k][p], 3) if p in idx[k] else None for p in periods],
                                     yoy=[round(yoy[k][p], 4) if k in yoy and p in yoy[k] else None for p in periods],
                                     mom=[round(mom[k][p], 4) if k in mom and p in mom[k] else None for p in periods])
    assert len(series) >= 200, f"{c['title_ar']}: only {len(series)} table rows matched a column of the history sheets (the rest are deeper items GASTAT lists in the latest month only)"
    name = f"{spec['id']}.treehistory.json"
    R.webdata.jdump(R.WEB / "reports" / name, dict(periods=periods, series=series))
    return f"data/reports/{name}"


def cpi_tree_sections(c, spec=None):
    """One collapsible section per spending division (its groups and items), with one change column only: year on year (`measure: yoy`) or month on month (`mom`)."""
    tabs = cpi_tree(c)
    keep, drop = ("change", "change2") if c["measure"] == "yoy" else ("change2", "change")
    secs = []
    for t in tabs:
        cols = {k: v for k, v in t["columns"].items() if k != drop}
        if keep == "change2":
            cols = {("change" if k == "change2" else k): v for k, v in cols.items()}
        rows = [{k: v for k, v in r.items() if k != drop and not (keep == "change2" and k == "change")} for r in t["rows"]]
        if keep == "change2":
            rows = [dict({k: v for k, v in r.items() if k != "change2"}, change=r.get("change2")) for r in rows]
        secs.append(dict(label=t["tab"], columns=cols, rows=rows))
    extra = dict(hist_src=_tree_history(c, secs, spec), hist_measure=c["measure"]) if c.get("history") and spec else {}
    return [common(c, dict(kind="table_sections", sections=secs, period=tabs[0]["period"], scale=1, source=tabs[0]["source"], **extra))]


def cpi_tree_filter(c):
    tabs = cpi_tree(c)
    return [common(c, dict(kind="table_filter", filters=[t["tab"] for t in tabs], default=tabs[0]["tab"],
                           tables={t["tab"]: dict(columns=t["columns"], rows=t["rows"]) for t in tabs}, period=tabs[0]["period"], scale=1, source=tabs[0]["source"]))]


# ---------------------------------------------------------------- assembly
# ---------------------------------------------------------------- Round 4: growth and output
def gbars(c):
    """Grouped bars per period (the PDF's growth figures). Built like a line chart; `emphasis` names the series drawn in the strong neutral colour."""
    d = line_chart(dict(c, kind="line"))
    d["kind"] = "gbars"
    d["neutral"] = c.get("neutral", True)
    if c.get("default_n") is not None:
        d["default_n"] = c["default_n"]
    return d


def contrib_bars(c):
    """Contributions of the components to GDP growth for the latest period, then the GDP total as the last bar. The components must add up to the
    total within `tol` points (rounding of the published one-decimal figures), or the build stops: the chart would contradict GASTAT's own total."""
    comps = [R.ser(x) for x in c["items"]]
    tot = R.ser(c["total"])
    last = tot["points"][-1][0]
    assert all(s["points"][-1][0] == last for s in comps), f"{c['title_ar']}: components and total end in different periods"
    bars = [dict(label=s["label"], value=s["points"][-1][1], cell=s["cell"]) for s in comps]
    ssum, t = sum(b["value"] for b in bars), tot["points"][-1][1]
    assert abs(ssum - t) <= c.get("tol", 0.15), f"{c['title_ar']}: components add to {ssum:.2f}, GDP total is {t}"
    bars.append(dict(label=tot["label"], value=t, total=True, cell=tot["cell"]))
    hist = _hist({x["label"]: x["points"] for x in comps + [tot]})
    return common(c, dict(kind="bars", bars=bars, history=hist, period=last, scale=1, sumcheck=dict(sum=round(ssum, 2), total=t),
                          source=R.source_of(tot, c["total"]["dataset"])))


def bars_pair(c):
    """Two bars per category (year on year and quarter on quarter), sorted by the first measure, as in the bulletin's activity and spending figures."""
    A, B, rows, ser_a, ser_b = c["a"], c["b"], [], {}, {}
    tot = {k: dict(R.ser(dict(X, name=c["share_of"]))["points"]) for k, X in (("a", A), ("b", B))} if c.get("share_of") else None   # shares: each value over the table's total row
    for pat, lab in c["names"]:
        sa, sb = R.ser(dict(A, name=pat), lab), R.ser(dict(B, name=pat), lab)
        if tot:
            sa = dict(sa, points=[[p, R.sig(v / tot["a"][p] * 100)] for p, v in sa["points"] if p in tot["a"]])
            sb = dict(sb, points=[[p, R.sig(v / tot["b"][p] * 100)] for p, v in sb["points"] if p in tot["b"]])
        ser_a[lab], ser_b[lab] = sa["points"], sb["points"]
        pa, pb = sa["points"][-1], sb["points"][-1]
        assert pa[0] == pb[0], f"{c['title_ar']}: {lab} ends in different periods"
        rows.append(dict(label=lab, value=pa[1], value2=pb[1]))
    rows.sort(key=lambda r: -r["value"])
    return common(c, dict(kind="bars_pair", bars=rows, history=dict(a=_hist(ser_a), b=_hist(ser_b)), labels=[A["label_ar"], B["label_ar"]], period=pa[0], scale=1,
                          source=R.source_of(sa, A["dataset"])))


IPI_NOTE = "التغيرات الشهرية والسنوية محسوبة من الرقم القياسي الشهري المنشور في جدول الهيئة، وتطابق ما تنشره الهيئة لآخر شهر (يتحقق منه اختبار الإصدار). الصناعة التحويلية بحسب ISIC4 هي المتوسط الموزون للتكرير وبقية الصناعة بأوزان الهيئة."
IPI_DS = "industrial-production-index-1_3"
IPI_SEC = [("التعدين واستغلال المحاجر", "استخراج النفط الخام والغاز الطبيعي"), ("الصناعة التحويلية", "__manuf"),
           ("إمدادات الكهرباء والغاز والبخار وتكييف الهواء", "إمدادات الكهرباء والغاز والبخار وتكييف الهواء"),
           ("إمدادات المياه وأنشطة الصرف الصحي وإدارة النفايات", "إمدادات المياه وأنشطة الصرف الصحي وإدارة النفايات ومعالجتها")]
IPI_REF, IPI_MAN = "صنع فحم الكوك والمنتجات النفطية المكررة", "الصناعة التحويلية"


def _ipi_frame():
    """Monthly index per activity from the time-series sheet, the weights, and the ISIC4 sections. ISIC4 manufacturing includes oil refining, which the sheet lists
    apart: it is the fixed-weight average of refining and the rest of manufacturing (weights 13.53 and 21.51). That average reproduces GASTAT's published ISIC4
    manufacturing index to 4 decimals for every month the bulletins print (checked in tests/test_round4.py), so it is not an estimate."""
    df = R.select(dict(dataset=IPI_DS, block=0, measure="index", period_type="month"))
    idx, meta = {}, {}
    for (_, name), g in df.groupby(["block", "_name"], sort=False):
        key = re.match(r"^(.*?)\s*\|", name).group(1).strip()
        sr = R.to_series(g, key)
        idx[key] = {p: v for p, v in sr["points"]}
        meta[key] = sr
    wm = weight_map(dict(dataset=IPI_DS))
    w = {k: wm[_key(k)] for k in idx if _key(k) in wm}
    wr, wmn = w[IPI_REF], w[IPI_MAN]
    both = sorted(set(idx[IPI_REF]) & set(idx[IPI_MAN]))
    idx["__manuf"] = {p: (wr * idx[IPI_REF][p] + wmn * idx[IPI_MAN][p]) / (wr + wmn) for p in both}
    w["__manuf"] = wr + wmn
    meta["__manuf"] = dict(meta[IPI_MAN], label="الصناعة التحويلية")
    return idx, w, meta


def _yoy(s, p):
    b = _months_back(p, 12)
    return (s[p] / s[b] - 1) * 100 if p in s and b in s else None


def _mom(s, p):
    b = _months_back(p, 1)
    return (s[p] / s[b] - 1) * 100 if p in s and b in s else None


def _pts(s, lo=None, f=lambda v: v):
    return [[p, R.sig(f(v))] for p, v in sorted(s.items()) if (lo is None or p >= lo) and v is not None]


def ipi_chart(c, spec):
    c = dict(c, dots=True)          # volatile monthly series: smooth curve with a dot at every reading
    idx, w, meta = _ipi_frame()
    what = c["what"]
    gen = idx["الرقم القياسي العام"]
    last = max(gen)
    src_ser = meta["الرقم القياسي العام"]
    src = R.source_of(src_ser, IPI_DS)
    base = dict(period=last, scale=1, source=src)
    if what == "panels":
        yoy = {p: _yoy(gen, p) for p in gen}
        return common(c, dict(base, kind="panels", series=[dict(label="الرقم القياسي العام", points=_pts(gen))],
                              series2=[dict(label="التغير السنوي", points=_pts(yoy))], unit2="% على أساس سنوي", computed=IPI_NOTE))
    if what in ("sections_table", "manuf_table"):
        if what == "sections_table":
            ps = [_months_back(last, 2), _months_back(last, 1), last]
            rows = [dict(label=lab, weight=round(w[k], 2), vals=[R.sig(idx[k][p]) for p in ps], yoy=R.sig(_yoy(idx[k], last)), mom=R.sig(_mom(idx[k], last)))
                    for lab, k in IPI_SEC]
        else:
            ps = [last, _months_back(last, 1), _months_back(last, 12)]
            keys = [k for k in idx if k.startswith(("صنع", "صُنع")) or k == "الأنشطة الاقتصادية الأخرى"]
            keys = [k for k in keys if k not in ("__manuf",) and k != IPI_MAN]
            keys.sort(key=lambda k: (k == "الأنشطة الاقتصادية الأخرى", -w[k]))     # as in the bulletin, the catch-all row comes last
            rows = [dict(label=k, weight=round(w[k], 2), vals=[R.sig(idx[k][p]) for p in ps], yoy=R.sig(_yoy(idx[k], last)), mom=R.sig(_mom(idx[k], last))) for k in keys]
        hist = _hist({r["label"]: sorted(idx[next(k for lab, k in IPI_SEC if lab == r["label"])].items()) for r in rows} if what == "sections_table" else {r["label"]: sorted(idx[r["label"]].items()) for r in rows})
        return common(c, dict(base, kind="table_months", periods=ps, rows=rows, history=hist, computed=IPI_NOTE))
    if what == "sections_yoy":
        bars = [dict(label=lab, value=R.sig(_yoy(idx[k], last)), weight=round(w[k], 2)) for lab, k in IPI_SEC]
        bars.sort(key=lambda b: -b["value"])
        hist = _hist({lab: [(p, _yoy(idx[k], p)) for p in sorted(idx[k]) if _yoy(idx[k], p) is not None] for lab, k in IPI_SEC})
        return common(c, dict(base, kind="bars", bars=bars, history=hist, computed=IPI_NOTE))
    if what in ("oil_bars", "oil_lines"):
        o, n = idx["الأنشطة النفطية"], idx["الأنشطة غير النفطية"]
        ser = [dict(label="الأنشطة النفطية", points=_pts(o), weight=round(w["الأنشطة النفطية"], 2)), dict(label="الأنشطة غير النفطية", points=_pts(n), weight=round(w["الأنشطة غير النفطية"], 2))]
        d = dict(base, series=ser, kind="gbars" if what == "oil_bars" else "line", neutral=False)
        if what == "oil_lines" and c.get("compare_levels"):
            d.update(selectable=True, default=[ser[0]["label"]])
        if what == "oil_bars":
            d["default_n"] = c.get("default_n", 13)
        else:
            ann = R.select(dict(dataset=IPI_DS, block=0, measure="index", period_type="year"))
            d["annual"] = [dict(period=p, values=[R.sig(float(ann[(ann["_name"].str.startswith(nm + " ")) & (ann["period"] == p)]["value"].iloc[-1])) for nm in ("الأنشطة النفطية", "الأنشطة غير النفطية")])
                           for p in sorted(set(ann["period"])) if p < min(idx["الأنشطة النفطية"])[:4]]
            d["annual_labels"] = ["الأنشطة النفطية", "الأنشطة غير النفطية"]
        return common(c, d)
    if what == "sections_lines":
        ser = [dict(label=lab, points=_pts(idx[k]), weight=round(w[k], 2)) for lab, k in IPI_SEC]
        return common(c, dict(base, kind="line", series=ser, selectable=True, default=[s["label"] for s in ser], computed=IPI_NOTE))
    raise ValueError(f"unknown ipi chart {what}")



# ---------------------------------------------------------------- Excel export support: English file-name slugs, and the full history behind snapshot charts
REPORT_SLUG = {"cpi": "consumer-price-index", "ppi": "producer-price-index", "rei": "real-estate-price-index", "avgprices": "average-prices", "gdp_flash": "gdp-flash-estimates",
               "gdp_na": "gdp-national-accounts", "ipi": "industrial-production-index", "trade": "international-trade", "fdi": "foreign-direct-investment", "labor": "labour-market",
               "tourism": "tourism-accommodation", "tis": "international-trade-in-services", "wrt": "wholesale-and-retail-trade", "rbl": "register-based-labour-market", "umrah": "umrah-statistics", "tisa": "international-trade-in-services-annual", "bci": "business-confidence", "cci": "consumer-confidence"}
SLUG_WORDS = [("التوزيع النسبي|الحصص|أهم", "shares"), ("فئات الخدمات|فئة الخدمات", "service-categories"), ("معاد الأساس", "rebased"), ("مقارنة|قارن", "comparison"), ("المساهم|مساهمة", "contribution"), ("المكمش|الضمني|الضمنية", "deflator"),
              ("الجارية|جارية|جاري", "current-prices"), ("الحقيقي|الحقيقية|حقيقي", "real"), ("موسمياً|الموسمية", "seasonally-adjusted"), ("نمو|النمو", "growth"),
              ("على أساس سنوي|السنوي|سنوي", "yoy"), ("على أساس ربعي|الربعي|ربعي", "qoq"), ("على أساس شهري|التغير الشهري|الشهري", "mom"),
              ("الرقم القياسي|الأرقام القياسية|بالرقم القياسي|مؤشر", "index"), ("الإنفاق", "expenditure"), ("الصادرات", "exports"), ("الواردات", "imports"),
              ("الميزان", "trade-balance"), ("الدول|الشركاء|الدولة", "countries"), ("المنافذ|المنفذ", "ports"), ("وسيلة", "transport-mode"), ("الاستخدام|طبيعة", "use"),
              ("البطالة|المتعطلين|التعطل", "unemployment"), ("المشتغلين|العاملة|المشاركة", "employment"), ("العمرية|الفئة|فئات", "age-groups"), ("الفنادق|الإيواء|الغرف|إشغال|الضيافة|مرافق", "accommodation"),
              ("ثقة", "confidence"), ("الاستثمار|التدفقات|الداخلة|الخارجة", "investment"), ("العقار|العقارات|السكنية", "real-estate"), ("القطاعات|القطاع", "sectors"),
              ("المناطق|المنطقة", "regions"), ("الأقسام|القسم|قسم", "divisions"), ("الأبواب", "sections"), ("الأنشطة|النشاط|أنشطة", "activities"), ("التحويلية", "manufacturing"),
              ("الصناعة|الصناعي", "industry"), ("الجملة", "wholesale"), ("النفطية", "oil"), ("التضخم", "inflation"), ("متوسط", "average"), ("السلع|السلعي|المنتجات|السلعية", "goods"),
              ("الكميات|كمية", "quantity"), ("التجارة", "trade"), ("سعر|الأسعار|أسعار", "prices"), ("الأربعة", "four-sections")]


def _slug(c, idx):
    text = " ".join(str(c.get(k) or "") for k in ("tab", "title", "unit"))
    toks = []
    for pat, tok in SLUG_WORDS:
        if re.search(pat, text) and tok not in toks:
            toks.append(tok)
    return "-".join(toks[:4]) or f"chart-{idx}"


def assign_slugs(rep, rid):
    """A readable English slug on every chart and table (also inside the details) for the Excel file names; unique within the report."""
    rep["slug"] = REPORT_SLUG[rid]
    seen = {}

    def one(c, idx):
        base = _slug(c, idx)
        n = seen.get(base, 0) + 1
        seen[base] = n
        c["slug"] = base if n == 1 else f"{base}-{n}"
        for j, d in enumerate(c.get("details") or [], 1):
            one(d, f"{idx}-{j}")
    top = rep["charts"] if rep.get("schema") == 3 else ([rep["level1"]] if rep.get("level1") else []) + rep.get("level2", []) + rep.get("level3", [])
    for i, c in enumerate(top, 1):
        one(c, i)


def _hist(pairs_by_label, f=1.0):
    """{periods, rows:[{label, values}]}: every period a set of series shares (what a snapshot bars chart is the last column of)."""
    periods = sorted({p for sr in pairs_by_label.values() for p, _ in sr}, key=lambda p: R.I.ordinal(p)[0])
    rows = [dict(label=lab, values=[(R.sig(dict(sr).get(p) * f) if dict(sr).get(p) is not None else None) for p in periods]) for lab, sr in pairs_by_label.items()]
    return dict(periods=periods, rows=rows)



def table_series(c):
    """A bulletin table: each row a series (GASTAT's own rows), each column a period. `last: N` takes the N latest periods the rows share, `offsets` the latest period
    and the periods a given number of quarters before it. `newest_first` reverses the periods; `transpose` draws the periods as rows."""
    rows, full, last_all = [], {}, []
    for it in c["rows"]:
        s = R.ser(dict(it["sel"], label_ar=it["label_ar"]))
        rows.append((it, dict(s["points"]), s))
        last_all.append(max(dict(s["points"]), key=lambda p: R.I.ordinal(p)[0]))
    last = min(last_all, key=lambda p: R.I.ordinal(p)[0])
    assert all(x == last for x in last_all), f"{c['title_ar']}: rows end in different periods {set(last_all)}"
    allp = sorted({p for _, d, _ in rows for p in d}, key=lambda p: R.I.ordinal(p)[0])
    if c.get("offsets"):
        periods = [_shift_q(last, k) for k in c["offsets"]]
    else:
        periods = [p for p in allp if R.I.ordinal(p)[0] <= R.I.ordinal(last)[0]][-c.get("last", 3):]
    if c.get("newest_first"):
        periods = periods[::-1]
    out = []
    for it, d, s in rows:
        out.append(dict(label=it["label_ar"], group=it.get("group", ""), vals=[R.sig(d[p]) if p in d else None for p in periods], dec=it.get("dec"), suffix=it.get("suffix", "")))
        full[(it.get("group", "") + " / " if it.get("group") else "") + it["label_ar"]] = [(p, v) for p, v in sorted(d.items(), key=lambda kv: R.I.ordinal(kv[0])[0])]
    first = rows[0][2]
    return common(c, dict(kind="table_series", periods=periods, rows=out, history=_hist(full), period=last, scale=1, source=R.source_of(first, c["rows"][0]["sel"]["dataset"])))


def gcat_q(c):
    """Grouped columns with the categories on the x axis and one series per quarter, each category from any quarterly series (e.g. the labour indicators of one age group in the two latest quarters)."""
    sers = [(it["label_ar"], R.ser(dict(it["sel"], label_ar=it["label_ar"]))) for it in c["items"]]
    last = min((max(dict(s["points"]), key=lambda p: R.I.ordinal(p)[0]) for _, s in sers), key=lambda p: R.I.ordinal(p)[0])
    series = []
    for k in c.get("offsets", [-1, 0]):
        p = _shift_q(last, k)
        pts = []
        for lab, s in sers:
            d = dict(s["points"])
            assert p in d, f"{c['title_ar']}: {lab} has no value in {p}"
            pts.append([lab, d[p]])
        series.append(dict(label=_plabel_ar(p), points=pts))
    return common(c, dict(kind="gbars", series=series, xorder=[lab for lab, _ in sers], neutral=False, period=last, scale=1, source=R.source_of(sers[0][1], c["items"][0]["sel"]["dataset"])))


def share_bars(c):
    """Shares of a total (the PDF's donut charts): the named rows over the table's total row, and the rest of the total as the last bar. Computed from GASTAT's own figures."""
    X = c["data"]
    tot = dict(R.ser(dict(X, name=c["share_of"]))["points"])
    rows = {lab: dict(R.ser(dict(X, name=pat), lab)["points"]) for pat, lab in c["names"]}
    periods = sorted(p for p in tot if all(p in r for r in rows.values()))
    last = periods[-1]
    def shares(p):
        v = {lab: r[p] / tot[p] * 100 for lab, r in rows.items()}
        v[c["rest_label"]] = 100 - sum(v.values())
        return v
    sl = shares(last)
    bars = [dict(label=k, value=R.sig(v)) for k, v in sl.items()]
    hist = dict(periods=periods, rows=[dict(label=k, values=[R.sig(shares(p)[k]) for p in periods]) for k in sl])
    src = R.ser(dict(X, name=c["share_of"]))
    return common(c, dict(kind="bars", bars=bars, history=hist, period=last, scale=1, computed=True, source=R.source_of(src, X["dataset"])))



MONTHS_AR = "يناير فبراير مارس أبريل مايو يونيو يوليو أغسطس سبتمبر أكتوبر نوفمبر ديسمبر".split()
QUARTERS_AR = "الأول الثاني الثالث الرابع".split()


def _plabel_ar(p):
    if re.fullmatch(r"\d{4}", p):
        return p
    m = re.fullmatch(r"(\d{4})-Q([1-4])", p)
    if m:
        return f"الربع {QUARTERS_AR[int(m.group(2)) - 1]} {m.group(1)}"
    m = re.fullmatch(r"(\d{4})-(\d{2})", p)
    return f"{MONTHS_AR[int(m.group(2)) - 1]} {m.group(1)}"


def donuts_chart(c):
    """The PDF's donut charts: for every period the shares of the named items in a total, and the rest of the total as the last slice.
    Items and total are GASTAT's own rows (shares are computed from them); the rest is the total minus the named items. One group per donut."""
    groups, allper, src = [], set(), None
    for g in c["groups"]:
        ptypes = c.get("period_types", ["quarter"])

        def get(sel):
            pts = {}
            for pt in ptypes:
                try:
                    s = R.ser(dict(sel, period_type=pt))
                except ValueError:
                    continue
                pts.update({p: v for p, v in s["points"]})
            return pts
        tot = get(g["total"])
        items = [(it["label_ar"], get(it["sel"]), it.get("div", 1)) for it in g["items"]]
        per = sorted((p for p in tot if all(p in d for _, d, _ in items)), key=lambda p: R.I.ordinal(p)[0])
        periods = {}
        for p in per:
            dv = g.get("div", 1)
            sl = [dict(label=lab, value=round(d[p] / tot[p] * 100, 4), amount=round(d[p] / dv, 3)) for lab, d, _ in items]
            rest = 100 - sum(x["value"] for x in sl)
            assert -0.5 < rest < 100, f"{c['title_ar']}: the named items add to {100 - rest:.1f}% of the total in {p}"
            if g.get("rest_label"):       # no rest slice when the named items are the whole total (e.g. male and female)
                sl.append(dict(label=g["rest_label"], value=round(rest, 4), amount=round(tot[p] / dv - sum(x["amount"] for x in sl), 3), rest=True))
            periods[p] = dict(label=_plabel_ar(p), slices=sl)
        groups.append(dict(title=g.get("title_ar", ""), periods=periods))
        allper |= set(periods)
        src = src or R.ser(dict(g["total"], period_type=ptypes[-1]))
    fine = [p for p in allper if re.fullmatch(r"\d{4}-\d{2}", p)] or [p for p in allper if "Q" in p] or list(allper)
    default = max(fine, key=lambda p: R.I.ordinal(p)[0])
    order = {"year": 0, "quarter": 1, "month": 2}
    kind_of = lambda p: "year" if re.fullmatch(r"\d{4}", p) else ("quarter" if "Q" in p else "month")
    opts = sorted(allper, key=lambda p: (order[kind_of(p)], -R.I.ordinal(p)[0]))
    options = [dict(key=p, label=_plabel_ar(p)) for p in opts]
    if not c.get("picker", True):
        options = [o for o in options if o["key"] == default]
    return common(c, dict(kind="donuts", groups=groups, options=options, default=default, period=default, scale=1, computed=True,
                          source=R.source_of(src, c["groups"][0]["total"]["dataset"])))


def top_shares(c):
    """The bulletin's text figures (main partners, main customs ports): each top row's share of the table's total, latest month, from GASTAT's own rows.
    The history holds the same shares for every month the table carries, for the named top rows."""
    X = c["data"]
    df = R.select(dict(dataset=X["dataset"], block=0, measure="level", period_type="month", col=X["col"]))
    df = df.sort_values(["period", "release_date"]).drop_duplicates(["period", "row_label_ar"], keep="last")
    last = df["period"].max()
    d = df[df["period"] == last]
    tot = d[d["row_label_ar"].str.contains(X["total_re"], regex=True)]["value"]
    assert len(tot) == 1, f"{c['title_ar']}: the total row resolves to {len(tot)} rows"
    tot = float(tot.iloc[0])
    pool = d[~d["row_label_ar"].str.contains(X["skip_re"], regex=True)]
    top = pool.sort_values("value", ascending=False).head(c.get("top", 5))
    clean = lambda s: re.sub(r"^.*\s/\s", "", s).strip()
    bars = [dict(label=clean(r["row_label_ar"]), value=R.sig(r["value"] / tot * 100), amount=R.sig(r["value"] / 1000), cell=r["source_cell"]) for _, r in top.iterrows()]
    hist = {}
    for _, r in top.iterrows():
        rows = df[df["row_label_ar"] == r["row_label_ar"]]
        tots = df[df["row_label_ar"].str.contains(X["total_re"], regex=True)].set_index("period")["value"]
        hist[clean(r["row_label_ar"])] = [(p, v / tots[p] * 100) for p, v in zip(rows["period"], rows["value"]) if p in tots.index]
    lp = d.iloc[-1]
    return common(c, dict(kind="bars", bars=bars, history=_hist(hist), period=last, scale=1, computed=True,
                          source=dict(file=lp["source_file_url"], sheet=str(R.load(X["dataset"])["sheet"].iloc[0]), release=str(lp["release_date"]))))


def _shift_q(p, n):
    y, q = int(p[:4]), int(p[-1])
    k = y * 4 + (q - 1) + n
    return f"{k // 4}-Q{k % 4 + 1}"


def gcat(c):
    """Grouped columns with the categories on the x axis and one series per quarter (the bulletin's Figures 1 and 3): the latest quarter, the quarter before it
    and the same quarter a year earlier, each category from GASTAT's own quarterly series."""
    X = dict(dataset=c["dataset"], block=0, measure="index", period_type="quarter")
    sers = [(it["label_ar"], R.ser(dict(X, name=it["name"]))) for it in c["items"]]
    last = min(s["points"][-1][0] for _, s in sers)
    assert all(s["points"][-1][0] == last for _, s in sers), f"{c['title_ar']}: categories end in different quarters"
    periods = [_shift_q(last, -4), _shift_q(last, -1), last]
    series = []
    for p in periods:
        pts = []
        for lab, s in sers:
            d = dict(s["points"])
            assert p in d, f"{c['title_ar']}: {lab} has no value in {p}"
            pts.append([lab, d[p]])
        series.append(dict(label=_plabel_ar(p) + ("*" if p == last and c.get("preliminary") else ""), points=pts))
    d = dict(kind="gbars", series=series, xorder=[lab for lab, _ in sers], neutral=False, period=last, scale=1, source=R.source_of(sers[0][1], c["dataset"]))
    return common(c, d)


def make(c, spec):
    k = c["kind"]
    if k == "line":
        return [line_chart(c)]
    if k == "bars":
        return [bars_chart(c)]
    if k == "bars_filter":
        return [bars_filter(c, spec)]
    if k == "cpi_tree":
        return cpi_tree(c)
    if k == "cpi_tree_filter":
        return cpi_tree_filter(c)
    if k == "tree_sections":
        return cpi_tree_sections(c, spec)
    if k == "bars_period":
        return [bars_period(c)]
    if k == "cpi_contrib":
        return [cpi_contrib(c)]
    if k == "gbars":
        return [gbars(c)]
    if k == "contrib_bars":
        return [contrib_bars(c)]
    if k == "bars_pair":
        return [bars_pair(c)]
    if k == "share_bars":
        return [share_bars(c)]
    if k == "donuts":
        return [donuts_chart(c)]
    if k == "top_shares":
        return [top_shares(c)]
    if k == "gcat":
        return [gcat(c)]
    if k == "gcat_q":
        return [gcat_q(c)]
    if k == "table_series":
        return [table_series(c)]
    if k == "ipi":
        return [ipi_chart(c, spec)]
    if k == "trade_matrix":
        return trade_matrix(c, spec)
    if k == "net_bars":
        return net_bars(c, spec)
    if k == "trade_cs":
        return trade_cs(c, spec)
    d = _avg_frame(spec["avg"]) if k.startswith("avg_") else None
    if k == "avg_updown":
        return [avg_updown(dict(c, **spec["avg"]), d)]
    if k == "avg_trend":
        return [avg_trend(dict(c, **spec["avg"]), d)]
    if k == "avg_tables":
        return avg_tables(dict(c, **spec["avg"]), d)
    raise ValueError(f"unknown chart kind {k}")


def build3(spec, rep, fresh):
    """Round 3A (price cards): the charts follow GASTAT's PDF in order; each chart may carry `details` (what the Excel adds), shown under it on demand."""
    if spec.get("headline"):
        R.fill_headline(spec, rep)
    else:
        rep["headline"] = None
    rep["schema"] = 3
    charts = []
    for c in spec["charts"]:
        made = [avg_picker(c, spec, rep)] if c["kind"] == "avg_picker" else make(c, spec)
        assert len(made) == 1, f"{spec['id']}: '{c['title_ar']}' builds {len(made)} charts"
        ch = made[0]
        if c.get("details"):
            ch["details"] = [x for d in c["details"] for x in make(d, spec)]
            assert all(x.get("tab") for x in ch["details"]), f"{spec['id']}: every detail needs a tab label"
        charts.append(ch)
    rep["charts"] = charts
    rep["levels"] = 3 if any(c.get("details") for c in charts) else 2
    if spec.get("differs"):
        rep["differs"] = _differs(spec)
    rep["freshness"] = fresh
    assign_slugs(rep, spec["id"])
    return rep


def _differs(spec):
    dd = yaml.safe_load((R.SPECS / "_differs.yaml").read_text(encoding="utf-8"))[spec["differs"]]
    return dict(title_ar=dd["title_ar"], items=[
        dict(name_ar=it["name_ar"], self=it["id"] == spec["id"], text_ar=" ".join(GLOSS[g]["text_ar"] for g in it["gloss"]),
             source_ar=GLOSS[it["gloss"][0]]["source_ar"], url=GLOSS[it["gloss"][0]]["url"]) for it in dd["items"]])


def build(spec, rep, fresh):
    if spec["schema"] == 3:
        return build3(spec, rep, fresh)
    if spec["id"] == "avgprices":
        build_avg_headline(dict(spec, dataset=spec["avg"]["dataset"], items=spec["avg"]["items"]), rep)
    else:
        R.fill_headline(spec, rep)
    rep["schema"] = 2
    l1 = make(spec["level1"], spec)
    assert len(l1) == 1, "level 1 is exactly one chart"
    rep["level1"] = l1[0]
    l2 = [x for c in spec.get("level2", []) for x in make(c, spec)]
    assert len(l2) <= 3, f"{spec['id']}: level 2 has {len(l2)} charts (at most 3)"
    rep["level2"] = l2
    rep["level3"] = [x for c in spec.get("level3", []) for x in make(c, spec)]
    rep["levels"] = 3 if rep["level3"] else (2 if l2 else 1)
    if spec.get("differs"):
        dd = yaml.safe_load((R.SPECS / "_differs.yaml").read_text(encoding="utf-8"))[spec["differs"]]
        rep["differs"] = dict(title_ar=dd["title_ar"], items=[
            dict(name_ar=it["name_ar"], self=it["id"] == spec["id"], text_ar=" ".join(GLOSS[g]["text_ar"] for g in it["gloss"]),
                 source_ar=GLOSS[it["gloss"][0]]["source_ar"], url=GLOSS[it["gloss"][0]]["url"]) for it in dd["items"]])
    rep["freshness"] = fresh
    assign_slugs(rep, spec["id"])
    return rep
