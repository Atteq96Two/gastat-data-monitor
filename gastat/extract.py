"""Apply a (draft or reviewed) recipe to a detected block and emit tidy long rows: one row per single number."""
import re, datetime as dt
from .grid import kind, clean, norm, script, to_num, MONTHS_AR, MONTHS_EN
from .detect import TOTAL

ENGLISH_MONTHS = {"january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december", "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec"}

DIST = re.compile(r"التوزيع النسبي|التوزيع النسبى|relative distribution|percentage distribution|distribution")
RATE = re.compile(r"معدل|نسبه التغير|نسبه النمو|التغير|التغيير|change|rate|growth|نمو")
PCT = re.compile(r"النسبه المئويه|percentage|percent|%|نسبه")
INDEX = re.compile(r"الرقم القياسي|الارقام القياسيه|index|indices|مؤشر")
WEIGHT = re.compile(r"الاوزان|الوزن النسبي|الوزن \(|^الوزن$|weight")
LEVEL = re.compile(r"كيلومتر|km|كميه|كمية|عدد|number|count|الف |thousand|مليون|million|مليار|billion|ريال|sar|الكميه|quantity|اسعار|price|سعر|متوسطات|متوسط (سعر|اسعار|الاسعار)|average (price|prices)")
SCALES = [(r"بالمليار|billion", 1e9), (r"بالمليون|million", 1e6), (r"بالالف|thousand|\(الف\)|الاف", 1e3)]
M_AR = {m: i + 1 for i, m in enumerate("يناير فبراير مارس ابريل مايو يونيو يوليو اغسطس سبتمبر اكتوبر نوفمبر ديسمبر".split())}
M_EN = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
Q_AR = {"الاول": 1, "الثاني": 2, "الثالث": 3, "الرابع": 4}


def header_month(texts):
    """Month number (1-12) named in a column header, or 0."""
    for t0 in texts:
        for t in re.split(r"\s*/\s*", clean(t0)):       # "يناير/Jan": Arabic and English month names in one cell
            n_ = norm(t)
            if n_ in MONTHS_AR:
                return MONTHS_AR.index(n_) + 1
            e_ = n_.lower()
            if len(e_) >= 3 and re.fullmatch(r"[a-z]+", e_) and (e_ in ENGLISH_MONTHS or e_ in MONTHS_EN) and e_[:3] in MONTHS_EN:
                return MONTHS_EN.index(e_[:3]) + 1
    return 0


def period_from_text(t):
    n = norm(t)
    m = re.search(r"ربع (\S+)\D*(20\d\d)", n)
    if m and m.group(1) in Q_AR:
        return f"{m.group(2)}-Q{Q_AR[m.group(1)]}", "quarter"
    m = re.search(r"q([1-4])\D{0,3}(20\d\d)", n)
    if m:
        return f"{m.group(2)}-Q{m.group(1)}", "quarter"
    # "change in September 2026 compared with August 2026": the period is the month named before "compared with", the base comes after it
    n = re.split(r"مقارنه ?(?:مع|ب)|compared (?:with|to)|versus|\bvs\b", n)[0] if re.search(r"مقارنه ?(?:مع|ب)|compared (?:with|to)|versus|\bvs\b", n) and re.search(r"(20\d\d)", re.split(r"مقارنه ?(?:مع|ب)|compared (?:with|to)|versus|\bvs\b", n)[0]) else n
    best = None
    for table, tail in ((M_AR, r"\D{0,3}(20\d\d)"), (M_EN, r"[a-z]*[\s,\-/]*(20\d\d)")):
        for name, i in table.items():
            m = re.search(name + tail, n)
            if m and (best is None or m.start() < best[0]):
                best = (m.start(), f"{m.group(1)}-{i:02d}")
    if best:
        return best[1], "month"
    return None, None


def measure_type(col_text, title_text):
    for t in (norm(col_text), norm(title_text)):
        if not t:
            continue
        if WEIGHT.search(t):
            return "weight"
        if DIST.search(t):
            return "distribution"
        if RATE.search(t):
            return "rate"
        if INDEX.search(t):
            return "index"
        if LEVEL.search(t):
            return "level"
        if PCT.search(t):
            return "percentage"
    return "unknown"


def unit_scale(*texts):
    t = norm(" ".join(x for x in texts if x))
    scale = 1
    for pat, f in SCALES:
        if re.search(pat, t):
            scale = f
            break
    unit = None
    m = re.search(r"(20\d\d)\s*=\s*100", t)
    if m:
        unit = f"index_base_{m.group(1)}"
    elif re.search(r"كيلومتر|\bkm\b", t):
        unit = "km"
    elif re.search(r"ريال|sar|riyal", t):
        unit = "SAR"
    elif re.search(r"%|نسبه مئويه|percent", t):
        unit = "percent"
    return unit, scale


def parse_unit_text(text):
    """'ألف خلية' -> ('خلية', 1000); 'مليون' -> ('count', 1e6); 'عدد' -> ('count', 1); 'طن' -> ('طن', 1)."""
    t = clean(text); nb = norm(t); scale = 1
    for pat, f in ((r"^(ب)?(مليار|billion)", 1e9), (r"^(ب)?(مليون|million)", 1e6), (r"^(ب)?(الف|thousand)", 1e3)):
        if re.search(pat, nb):
            scale = f; break
    rest = re.sub(r"^(ب)?(الف|مليون|مليار|thousand|million|billion)\s*", "", nb).strip()
    if scale != 1 and not rest:
        return "count", scale
    if nb in ("عدد", "count", "number"):
        return "count", 1
    if scale != 1:
        return t.split(None, 1)[-1], scale
    return t, 1


def infer_percent_types(rows, title=""):
    """Classify percentage-like tables from the data: distribution (components sum to 100), multi_response (sum above 100), else share."""
    for r in rows:   # flattened "a_b" headers whose measure words are absent: percent-style table (rule c)
        if r["measure_type"] == "unknown" and r["col_sub"] and 0 <= r["value"] <= 100.5:
            r["measure_type"] = "percentage"
    cand = [r for r in rows if r["measure_type"] in ("percentage", "distribution") and 0 <= r["value"] <= 100.5]
    if not cand or any(r["measure_type"] not in ("percentage", "distribution", "rate") for r in rows if r["measure_type"] != "level" and False):
        return
    import collections
    def groups(by_sub):
        gp = collections.defaultdict(list)
        for r in cand:
            if r["is_total_row"]:
                continue
            key = ((r["row_label_ar"], r["row_group"], r["col_sub"], r["period"]) if by_sub else (r["col_label_ar"], r["col_sub"], r["period"], r["block"]))
            gp[key].append(r["value"])
        return [sum(v) for v in gp.values() if len(v) >= 2]
    flat = any(r["col_sub"] for r in cand)
    sums = groups(True) if flat else groups(False)
    multi = bool(sums) and any(x > 101.5 for x in sums)
    title_dist = bool(re.search(r"التوزيع النسبي|relative distribution", norm(title)))
    # rule agreed with the user's reference: flattened "a_b" headers (rule c) or an explicit "relative distribution" title => distribution; other percent tables => share
    t = "distribution" if (flat or title_dist) else "share"
    for r in cand:
        r["multi_response"] = multi and not flat
    for r in cand:
        if r["measure_type"] == "percentage":
            r["measure_type"] = t; r["measure_inferred"] = True


def matrix_rows(g, pub, sheet, block_idx, recipe):
    """A month-by-item matrix whose header the generic reader cannot take (a weights row above the header, index series 2023=100 ...).
    The recipe's `matrix` names the rows and columns (0-based): label_ar_row, label_en_row, first_row, year_col, month_col, first_col; every
    column from first_col whose Arabic label cell is filled is one series; the row's year and month name give the period."""
    mx = recipe["matrix"]
    title_txt = " ".join(clean(g.cells[r][c]) for r in range(0, mx["label_ar_row"]) for c in range(g.ncols) if g.anchor[r][c] and kind(g.cells[r][c]) == "text")
    cols = [c for c in range(mx["first_col"], g.ncols) if kind(g.cells[mx["label_ar_row"]][c]) == "text"]
    rows = []
    for r in range(mx["first_row"], g.nrows):
        y = clean(g.cells[r][mx["year_col"]]) if kind(g.cells[r][mx["year_col"]]) != "empty" else ""
        y = re.sub(r"\s*\*+$", "", y)
        m = norm(clean(g.cells[r][mx["month_col"]])) if kind(g.cells[r][mx["month_col"]]) != "empty" else ""
        if not (re.fullmatch(r"(19|20)\d\d", y) and m in MONTHS_AR):
            continue
        per = f"{y}-{MONTHS_AR.index(m) + 1:02d}"
        for c in cols:
            if g.k(r, c) not in ("num", "numtext"):
                continue
            rows.append(dict(sheet=sheet, block=block_idx, source_row=r + 1, source_col=c + 1, row_code="", row_level="",
                             row_label_ar=clean(g.cells[mx["label_ar_row"]][c]), row_label_en=clean(g.cells[mx["label_en_row"]][c]) if mx.get("label_en_row") is not None else "",
                             row_unit="", row_group="", row_parent="", is_total_row=False, col_label_ar="", col_label_en="", col_sub="",
                             period=per, period_type="month", period_source="row", col_code="", base_period=None,
                             measure_type=recipe.get("measure_type", "unknown"), unit=recipe.get("unit"), scale=float(recipe.get("scale", 1.0)),
                             value=to_num(g.cells[r][c]), table_title=re.sub(r"\s+", " ", title_txt).strip()[:240]))
    return rows, dict(title=title_txt[:200], col_info={})


def extract_block(g, infos, c0, b, d, pub, sheet, block_idx, recipe):
    rows, notes = [], []
    title_txt = " ".join(clean(g.cells[r][c]) for r in b["title"] for c in range(g.ncols)
                         if g.anchor[r][c] and kind(g.cells[r][c]) == "text")
    # header rows carrying only a few anchored texts are really table titles (e.g. "annual rate of change series")
    for hr in b["header"]:
        anc_cols = [c for c in range(g.ncols) if g.anchor[hr][c] and kind(g.cells[hr][c]) == "text"]
        anc = [clean(g.cells[hr][c]) for c in anc_cols]
        # texts sitting over single value columns are column headers (e.g. "Funding | Percentage distribution of funding"), not titles
        is_colhdr = bool(anc_cols) and all(c in d["val_cols"] and not any(m[0] <= hr <= m[1] and m[2] <= c <= m[3] and m[3] > m[2] for m in g.merges) for c in anc_cols)
        if 0 < len(anc) <= 3 and not is_colhdr:
            title_txt += " " + " ".join(anc)
    spilled_titles = set()
    for hr in b["header"]:
        anc = [clean(g.cells[hr][c]) for c in range(g.ncols) if g.anchor[hr][c] and kind(g.cells[hr][c]) == "text"]
        if len(anc) == 1 and len(anc[0]) > 40:
            spilled_titles.add(anc[0])   # table title merged across value columns: not a column label
    if (recipe or {}).get("header_fill_right") or (recipe or {}).get("extra_header_rows"):
        # extra_header_rows: the first n rows the detector took for data (month / quarter names under a year) are header rows.
        # header_fill_right: labels written once over a run of columns (year, export/import) also apply to the empty cells on their right.
        from gastat.detect import build_col_tokens
        n_ = int((recipe or {}).get("extra_header_rows") or 0)
        b = dict(b, header=list(b["header"]) + list(range(b["start"], b["start"] + n_)), start=b["start"] + n_)
        d = dict(d, col_tokens=build_col_tokens(g, b["header"], d["val_cols"], fill_right=bool((recipe or {}).get("header_fill_right")), stars=True))
    ref_p, ref_pt = period_from_text(title_txt)
    foot_txt = " ".join(clean(g.cells[r][c]) for r in range(b["end"] + 1, min(g.nrows, b["end"] + 7)) for c in range(g.ncols)
                        if g.anchor[r][c] and kind(g.cells[r][c]) == "text")
    labs = (recipe or {}).get("label_roles") or [x["role"] for x in d["label_cols"]]
    # sparse leading label columns are group headers: forward fill
    fill = {}
    for x in d["label_cols"][:-1]:
        c = x["col"]
        vals = [g.cells[r][c] for r in range(b["start"], b["end"] + 1)]
        ne = sum(kind(v) != "empty" for v in vals)
        fill[c] = ne < 0.7 * len(vals) and x["role"] not in ("code", "unit", "level")
    last = {}
    group = ""
    col_info = {}
    # a header row made only of the word "الوحدة" (unit) marks the next header row as the per-column units
    unit_row = None
    for i, hr in enumerate(b["header"][:-1]):
        cells = [clean(g.cells[hr][c]) for c in d["val_cols"] if kind(g.cells[hr][c]) == "text"]
        if cells and all(norm(t) in ("الوحده", "unit", "units") for t in cells):
            unit_row = b["header"][i + 1]
            break
    # a rate whose header carries one date per column over many columns is a time axis (each date is the period): columns that share the same
    # text but differ by date. A date on a rate column of a small table names the comparison base instead ("change compared with <date>").
    same_text = {}
    for c in d["val_cols"]:
        tk = d["col_tokens"][c]
        same_text.setdefault(tuple(t for k, t in tk if k == "text"), set()).update(t for k, t in tk if k == "date")
    for c in d["val_cols"]:
        toks = d["col_tokens"][c]
        texts = [t for k, t in toks if k == "text"]
        texts_raw = list(texts)
        dates = [t for k, t in toks if k == "date"]
        years = [t for k, t in toks if k == "year"]
        if not years:       # a year typed as text ('2024' beside a numeric 2025 in the same header row) is still the column's year
            years = [t.strip() for k, t in toks if k == "text" and re.fullmatch(r"(19|20)\d\d", t.strip())]
            texts_drop = set(years)
        else:
            texts_drop = set()
        quarters = [t for k, t in toks if k == "quarter"]
        months_tok = [t for k, t in toks if k == "month"]
        texts = [t for t in texts if t not in spilled_titles and t.strip() not in texts_drop]
        codes = [t for t in texts if script(t) == "none" and re.fullmatch(r"[\d.\-]+", t)]
        texts = [t for t in texts if t not in codes]
        base_toks = [t for t in texts if re.fullmatch(r"\s*(\d{4}\s*=\s*100|100\s*=\s*\d{4})\s*", t)]
        texts = [t for t in texts if t not in base_toks]        # the index base year ("2023=100") is a unit note, never part of a column's name
        row_unit_txt = ""
        if unit_row is not None:
            row_unit_txt = clean(g.cells[unit_row][c]) if kind(g.cells[unit_row][c]) == "text" else ""
            texts = [t for t in texts if t != row_unit_txt and norm(t) not in ("الوحده", "unit", "units")]
        sub = ""
        if len(texts) == 1 and re.fullmatch(r"[^_]+_[^_]+", texts[0]):
            texts[0], sub = [x.strip() for x in texts[0].split("_", 1)]   # two dimensions flattened into one header
        bracket = " ".join(re.findall(r"[(（]([^()（）]{1,30})[)）]", " ".join(texts)))
        col_ar = " / ".join(t for t in texts if script(t) in ("ar", "none"))
        col_en = " / ".join(t for t in texts if script(t) == "en")
        is_ts = any(x["role"] in ("year", "month") for x in d["label_cols"])  # time series: columns are items, the title names the measure
        ov = next((o for o in (recipe or {}).get("measure_overrides", []) if o.get("sheet") == sheet and o.get("publication_id") in (None, pub["publication_id"])), {})
        mt = ov.get("measure_type") or (recipe or {}).get("measure_type") or (measure_type("", title_txt) if is_ts else measure_type(" ".join(texts), title_txt))
        p = pt = base = None
        if dates and (mt != "rate" or len(same_text.get(tuple(texts_raw), ())) >= 3):
            dd = dates[-1]; p, pt = f"{dd.year}-{dd.month:02d}", "month"
        elif dates:
            dd = dates[0]; base = f"{dd.year}-{dd.month:02d}"
        if years and quarters:
            qn = re.search(r"[1-4]|الاول|الثاني|الثالث|الرابع", norm(quarters[0]))
            q = int(qn.group()) if qn and qn.group().isdigit() else Q_AR.get(qn.group() if qn else "", None)
            if q:
                p, pt = f"{years[0]}-Q{q}", "quarter"
        elif quarters:
            qn = re.search(r"[1-4]|الاول|الثاني|الثالث|الرابع", norm(quarters[0]))
            q = int(qn.group()) if qn and qn.group().isdigit() else Q_AR.get(qn.group() if qn else "", None)
            yr = (ref_p or pub["reference_period"] or "")[:4]
            if q and yr:
                p, pt = f"{yr}-Q{q}", "quarter"
        elif years:
            p, pt = str(years[0]), "year"
            mi = months_tok[0] if months_tok else header_month(texts_raw)
            if not mi and (recipe or {}).get("month_in_text"):      # "قيمة المؤشر في شهر مايو 2026": the month is a word inside a sentence
                mi = next((MONTHS_AR.index(norm(w)) + 1 for t_ in texts_raw for w in re.split(r"\s+", clean(t_)) if norm(w) in MONTHS_AR), 0)
            if mi:                                    # a month name over the year: the column is that month, not the whole year
                if mt == "rate":                      # "% change from <month year> to": the column belongs to the edition, the named month is the base
                    base = f"{years[0]}-{mi:02d}"
                    p, pt = (ref_p, ref_pt) if ref_p else (pub["reference_period"], pub["period_type"])
                else:
                    p, pt = f"{years[0]}-{mi:02d}", "month"
        psrc = "header"
        if (recipe or {}).get("period_publication"):       # a snapshot table whose sheet title carries the year apart from the quarter (and may be stale): the period is the edition's own
            p, pt, psrc = pub["reference_period"], pub["period_type"], "publication"
            mq = re.search(r"\bQ([1-4])\W+(20\d\d)|(20\d\d)\W+Q([1-4])\b", pub.get("title_en", ""))
            if mq and re.fullmatch(r"\d{4}", str(p)):      # the registry holds only the year for this family; the quarter is in the English title ("Q2, 2026")
                p, pt = (f"{mq.group(2)}-Q{mq.group(1)}" if mq.group(1) else f"{mq.group(3)}-Q{mq.group(4)}"), "quarter"
        if p is None:
            tp, tpt = period_from_text(" ".join(texts))
            if tp:
                p, pt = tp, tpt
            elif ref_p:
                p, pt, psrc = ref_p, ref_pt, "sheet_title"
            else:
                p, pt, psrc = pub["reference_period"], pub["period_type"], "publication"
        u, sc = unit_scale(title_txt, " ".join(texts + base_toks))
        if row_unit_txt:
            u2, sc2 = parse_unit_text(row_unit_txt)
            u, sc = u2, (sc2 if sc2 != 1 else sc)
            if mt in ("unknown", "level") or True:
                mt = "level" if mt in ("unknown", "level") else mt
        elif bracket:
            bu, bsc = unit_scale(bracket)
            nb = norm(bracket)
            for pat, f in ((r"^(ب)?(مليار|billion)", 1e9), (r"^(ب)?(مليون|million)", 1e6), (r"^(ب)?(الف|thousand)", 1e3)):
                if re.search(pat, nb):
                    bsc = f; break
            if bsc != 1: sc = bsc
            rest = re.sub(r"^(ب)?(الف|مليون|مليار|thousand|million|billion)\s*", "", nb).strip()
            u = bu or (rest and bracket.split(None, 1)[-1] if rest and " " in bracket.strip() else None) or ("count" if bsc != 1 else bracket)
        if u is None and mt in ("unknown", "level"):
            fu, fsc = unit_scale(foot_txt)
            u = fu; sc = fsc if sc == 1 else sc
        if ov.get("unit") or (recipe or {}).get("unit"): u = ov.get("unit") or recipe["unit"]
        if (recipe or {}).get("scale"): sc = recipe["scale"]
        ubm = (recipe or {}).get("unit_by_measure") or {}   # a sheet that mixes a level (SAR) and a "% change" column: the title word "percent" must not decide the level unit
        if mt in ubm: u = ubm[mt]
        if mt in ("unknown", "level") and bracket:
            mt = "ratio" if re.search(r"/|لكل|per", bracket) else "level"   # bracketed unit: a quantity, or a ratio (not additive)
        if mt == "rate" and not u: u = "percent_or_fraction"
        if mt == "index" and not u: u = "index"
        col_info[c] = dict(col_sub=sub, col_code="|".join(codes), col_ar=col_ar, col_en=col_en, measure_type=mt, period=p, period_type=pt, period_source=psrc,
                           base_period=base, unit=u, scale=sc, col_text=" | ".join(texts))
    # a reviewed recipe may define columns outright when the header's merged cells cannot be read (one entry per 0-based sheet column)
    for o in (recipe or {}).get("col_overrides", []) or []:
        if (not o.get("sheet") or o["sheet"] == sheet) and o.get("publication_id") in (None, pub["publication_id"]) and o["col"] in col_info:
            ci_ = col_info[o["col"]]
            for k_, k2_ in (("col_ar", "col_ar"), ("col_en", "col_en"), ("sub", "col_sub"), ("measure_type", "measure_type"), ("unit", "unit"), ("scale", "scale"), ("base_period", "base_period")):
                if k_ in o:
                    ci_[k2_] = o[k_]
    # a reviewed recipe may retype columns by header text (e.g. an index column the detector took for a rate)
    for o in (recipe or {}).get("col_label_overrides", []) or []:
        pat_ = re.compile(o["match"])
        for ci_ in col_info.values():
            if (not o.get("sheet") or o["sheet"] == sheet) and pat_.search(ci_["col_text"]):
                for k_ in ("measure_type", "unit", "scale", "base_period"):
                    if k_ in o:
                        ci_[k_] = o[k_]
    # flattened headers where a repeated triple lost its "_gender" suffix: assign male/female/total by position
    # (the same reading used in the user's reference CSV; recorded as an inferred value)
    cols = list(col_info)
    gender_vals = {"ذكر", "انثى", "أنثى", "اجمالي", "إجمالي", "الاجمالي", "الإجمالي"}
    if any(col_info[c]["col_sub"] and norm(col_info[c]["col_sub"]) in {norm(x) for x in gender_vals} for c in cols):
        i = 0
        while i + 2 < len(cols):
            a, bb, cc = (col_info[cols[i]], col_info[cols[i + 1]], col_info[cols[i + 2]])
            if not a["col_sub"] and not bb["col_sub"] and not cc["col_sub"] and a["col_ar"] and a["col_ar"] == bb["col_ar"] == cc["col_ar"]:
                a["col_sub"], bb["col_sub"], cc["col_sub"] = "ذكر", "انثى", "اجمالي"
                a["sub_inferred"] = bb["sub_inferred"] = cc["sub_inferred"] = True
                i += 3
            else:
                i += 1
    for r in range(b["start"], b["end"] + 1):
        inf = infos[r]
        is_dat = any(c in col_info for c in inf["nums"]) and not inf["yearish"]
        if not is_dat:
            lab = " ".join(clean(g.cells[r][x["col"]]) for x in d["label_cols"] if kind(g.cells[r][x["col"]]) == "text")
            if lab:
                group = lab
            continue
        parent = " / ".join(clean(last[x["col"]]) for x in d["label_cols"] if fill.get(x["col"]) and last.get(x["col"]) is not None)
        lv = {"code": [], "level": "", "label_ar": [], "label_en": [], "unit": "", "year": "", "month": ""}
        for x in d["label_cols"]:
            c = x["col"]; v = g.cells[r][c]
            if kind(v) == "empty" and fill.get(c):
                v = last.get(c)
            elif kind(v) != "empty":
                last[c] = v
                for cc in [y["col"] for y in d["label_cols"] if y["col"] > c and fill.get(y["col"])]:
                    last.pop(cc, None)
            if kind(v) == "empty":
                continue
            s = clean(v)
            if x["role"] == "code": lv["code"].append(s)
            elif x["role"] == "level": lv["level"] = s
            elif x["role"] in ("year", "month"): lv[x["role"]] = re.sub(r"\s*[*\u00b9\u00b2\u00b3م]+$", "", s) if x["role"] == "year" else s   # "2026*" (provisional year) is the year 2026
            elif x["role"] == "unit": lv["unit"] = s
            elif x["role"] == "label_en": lv["label_en"].append(s)
            else: lv["label_ar"].append(s)
        if not parent and len(lv["label_ar"]) >= 2:
            parent = lv["label_ar"][0]
        lab_ar, lab_en = " / ".join(lv["label_ar"]), " / ".join(lv["label_en"])
        if lv["year"] and not lv["month"]:     # year column + a month name (as label or inside the code columns): the row is a month of that year
            def month_idx(t):
                n_, e_ = norm(t), t.strip().lower()
                return MONTHS_AR.index(n_) + 1 if n_ in MONTHS_AR else (MONTHS_EN.index(e_[:3]) + 1 if len(e_) >= 3 and e_[:3] in MONTHS_EN and re.fullmatch(r"[a-z]+", e_) and e_ in ENGLISH_MONTHS else 0)
            cands = list(lv["code"]) + [lab_ar, lab_en]
            found = {month_idx(t) for t in cands if t and month_idx(t)}
            if len(found) == 1:
                mi = found.pop()
                lv["month"] = str(mi)
                lv["code"] = [x for x in lv["code"] if not month_idx(x) and not (re.fullmatch(r"\d+(\.0+)?", x.strip()) and int(float(x)) == mi)]
                lab_ar = "" if month_idx(lab_ar) else lab_ar
                lab_en = "" if month_idx(lab_en) else lab_en
        lv["quarter"] = ""
        if (recipe or {}).get("row_period_labels") and not lv["year"]:     # a row label such as "الربع الأول 2021": the row is that quarter
            QN0 = {"الاول": 1, "الثاني": 2, "الثالث": 3, "الرابع": 4}
            first_ = norm(lv["label_ar"][0]).strip().replace("االث", "الث") if lv["label_ar"] else ""     # a stray value in another label column must not hide the quarter
            m_ = re.fullmatch(r"(?:الربع|البرع)\s*(الاول|الثاني|الثالث|الرابع)\s*((?:19|20)\d\d)\s*\**", first_)       # a trailing footnote star ("الربع الاول 2023**") is not part of the label
            if m_:
                lv["year"], lv["quarter"], lab_ar = m_.group(2), str(QN0[m_.group(1)]), ""
        if lv["year"] and not lv["month"] and not lv["quarter"]:     # a quarter row inside a year (Q1 .. Q4, الربع الأول ..): its own period, never the year's
            QN = {"الاول": 1, "الثاني": 2, "الثالث": 3, "الرابع": 4}
            for t in list(lv["code"]) + [lab_ar, lab_en]:
                m_q = re.fullmatch(r"q\s*([1-4])", (t or "").strip().lower())
                nq = int(m_q.group(1)) if m_q else next((v_ for k_, v_ in QN.items() if re.fullmatch(r"الربع\s*" + k_, norm(t or ""))), 0)
                if nq:
                    lv["quarter"] = str(nq)
                    lv["code"] = [x for x in lv["code"] if x != t]
                    lab_ar = "" if lab_ar == t else lab_ar
                    lab_en = "" if lab_en == t else lab_en
                    break
        if (recipe or {}).get("region_city_level") and len(lv["label_ar"]) >= 2:
            lv["level"] = "region" if norm(lv["label_ar"][0]) == norm(lv["label_ar"][1]) else "city"
        is_total = bool(TOTAL.search(norm(lab_ar))) or bool(TOTAL.search(norm(lab_en)))
        for c in d["val_cols"]:
            k = g.k(r, c)
            if k not in ("num", "numtext"):
                continue
            ci = col_info[c]
            per, pty, psrc = ci["period"], ci["period_type"], ci["period_source"]
            if lv["year"] and lv["month"]:
                per, pty, psrc = f"{lv['year']}-{int(lv['month']):02d}", "month", "row"
            elif lv["year"] and lv["quarter"]:
                per, pty, psrc = f"{lv['year']}-Q{lv['quarter']}", "quarter", "row"
            elif lv["year"]:
                per, pty, psrc = lv["year"], "year", "row"
            rows.append(dict(sheet=sheet, block=block_idx, source_row=r + 1, source_col=c + 1, row_code="|".join(lv["code"]), row_level=lv["level"],
                             row_label_ar=lab_ar, row_label_en=lab_en, row_unit=lv["unit"], row_group=group, row_parent=parent,
                             is_total_row=is_total, col_label_ar=ci["col_ar"], col_label_en=ci["col_en"], col_sub=ci["col_sub"],
                             period=per, period_type=pty, period_source=psrc, col_code=ci["col_code"],
                             base_period=ci["base_period"], measure_type=ci["measure_type"], unit=ci["unit"],
                             scale=ci["scale"], value=to_num(g.cells[r][c]), table_title=re.sub(r"\s+", " ", title_txt).strip()[:240]))
    # a filled unit column (tonnes, count, head ...) means the numbers are quantities
    for r in rows:
        if r["measure_type"] == "unknown" and r["row_unit"]:
            r["measure_type"] = "level"; r["unit"] = r["unit"] or r["row_unit"]; r["measure_inferred"] = True
    # no unit/measure words anywhere: whole-number values are counts (flagged as inferred, to be confirmed by the user)
    unk = [r for r in rows if r["measure_type"] == "unknown"]
    if unk and all(float(r["value"]).is_integer() and r["value"] >= 0 for r in unk):
        for r in unk:
            r["measure_type"] = "level"; r["measure_inferred"] = True
    for r in rows:
        if not r["unit"] and r["row_unit"]:
            r["unit"] = r["row_unit"]
    # whole-number quantities with no stated unit are counts (flagged as inferred); fractional ones stay unresolved and are asked about
    nu = [r for r in rows if r["measure_type"] == "level" and not r["unit"]]
    if nu and all(float(r["value"]).is_integer() for r in nu):
        for r in nu:
            r["unit"] = "count"; r["unit_inferred"] = True
    infer_percent_types(rows, title_txt)
    # a distribution or share is a number of parts of a whole; a currency or count unit taken from the table title belongs to the amount columns
    for r in rows:
        if r["measure_type"] in ("distribution", "share") and r["unit"] not in ("percent", "percent_or_fraction", "fraction", None, ""):
            r["unit"] = "percent_or_fraction"
    # distributions whose parts add up to 1 (not 100) are fractions, whatever the header word says
    import collections
    gp = collections.defaultdict(list)
    for r in rows:
        if r["measure_type"] == "distribution":
            gp[(r["block"], r["col_label_ar"], r["col_label_en"], r["period"], (r["row_label_ar"] + "|" + r["row_group"]) if r["col_sub"] else "", r["col_sub"])].append(r)
    for rs in gp.values():
        comp = [r for r in rs if not r["is_total_row"]]
        if len(comp) >= 2 and all(0 <= r["value"] <= 1 for r in comp) and abs(sum(r["value"] for r in comp) - 1) <= 0.015:
            for r in rs:
                r["unit"] = "fraction"
    # a reviewed recipe may fix the unit of single items whose header carries none (e.g. a female share printed as 0.13 inside a table of counts)
    for o in (recipe or {}).get("row_unit_overrides", []) or []:
        pat_ = re.compile(o["match"])
        for r in rows:
            if (not o.get("sheet") or o["sheet"] == sheet) and pat_.search(r["row_label_ar"] + " " + r["col_label_ar"]):
                r["unit"] = o["unit"]
    # a reviewed recipe may say what the columns without any measure word are (e.g. a second table under the same title holds amounts)
    ua = (recipe or {}).get("unknown_as")
    if ua:
        for r in rows:
            if r["measure_type"] == "unknown":
                for k in ("measure_type", "unit", "scale"):
                    if k in ua:
                        r[k] = ua[k]
                r["measure_inferred"] = False; r["unit_inferred"] = False
    # reviewed recipes may fix single rows of a mixed-unit table (e.g. a summary table: amount, headcount, ratio in one column)
    for o in (recipe or {}).get("row_overrides", []) or []:
        pat = re.compile(o["match"])
        for r in rows:
            if (not o.get("sheet") or o["sheet"] == sheet) and pat.search(f"{r['row_label_ar']} {r['row_label_en']}"):
                for k in ("measure_type", "unit", "scale", "is_total_row"):
                    if k in o:
                        r[k] = o[k]
                r["measure_inferred"] = False; r["unit_inferred"] = False
    return rows, dict(title=title_txt[:200], col_info={str(k): v for k, v in col_info.items()})
