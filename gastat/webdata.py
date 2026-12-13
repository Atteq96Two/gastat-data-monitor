"""Export everything the web page and the News Tracker need as plain JSON (no database, no server).

  catalog/catalog.json        every stored dataset with freshness, keywords, units and where to download it
  catalog/search_index.json   all distinct labels per dataset (for keyword search)
  web/data/*                  the same plus per-dataset series, the release feed, freshness board and data quality

Run after every ingest (collect.py does it) or by hand: python3 -I gastat/webdata.py
"""
import collections, datetime as dt, json, math, pathlib, re, shutil, sys
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
import os
OUT = pathlib.Path(os.environ.get("GASTAT_OUT") or ROOT)           # where the generated files are written (the release test regenerates into a temp folder)
ASOF = os.environ.get("GASTAT_ASOF")                                 # ISO time to build "as of" (the release test uses the committed catalog's generated_at)
sys.path.insert(0, str(ROOT))
from gastat import insights as I, seriesio          # noqa: E402
from gastat import classify                            # noqa: E402
from gastat.grid import norm                          # noqa: E402
from gastat.run import family                         # noqa: E402

WEB = OUT / "catalog"      # series, catalog and registry exports for programs (News Tracker); the website only loads web/data/reports (see reportdata.py)
RAW = "https://raw.githubusercontent.com/Atteq96Two/gastat-data-monitor/main/"
INTERVAL = {"monthly": 31, "quarterly": 92, "annual": 366, "biennial": 731}
GRACE = 10
RIYADH = dt.timezone(dt.timedelta(hours=3))
from gastat.grid import MONTHS_AR                      # noqa: E402
STOP = {"لعام", "لشهر", "في", "من", "حسب", "و", "the", "of", "for", "and", "by", "in", "الرقم", "القياسي", "احصاءات", "نشره", "الربع", "الاول", "الثاني", "الثالث", "الرابع", "لعام", "للربع"} | set(MONTHS_AR)
SERIES_OUT = set()          # series files this build produced (any other file in catalog/series is stale and removed)
FREQ_AR = {"monthly": "شهري", "quarterly": "ربع سنوي", "annual": "سنوي", "biennial": "كل سنتين"}


LATIN_RUN = re.compile(r"\s*[A-Za-z][A-Za-z0-9 .,'&()%/-]*[A-Za-z0-9)]|\s*[A-Za-z]")


def ar_only(s):
    """Arabic label without the English half of a bilingual header (the English half lives in label_en)."""
    if not re.search("[\u0600-\u06FF]", s or ""):
        return s
    t = re.sub(r"\s+", " ", LATIN_RUN.sub(" ", s)).strip(" |/-")
    t = re.sub(r"(\s*\|\s*)+", " | ", t).strip(" |")
    return t or s


def same_json(a, b):
    """Two generated JSON documents are the same when everything but the top-level `generated_at` stamp is equal."""
    strip = lambda o: {k: v for k, v in o.items() if k != "generated_at"} if isinstance(o, dict) else o
    return strip(a) == strip(b)


def jdump(path, obj):
    """Write a generated JSON file only when its content changed (the `generated_at` stamp alone is not a change), so a rebuild never touches an unchanged file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    obj = I.clean(obj)
    if path.exists():
        try:
            if same_json(json.loads(path.read_text(encoding="utf-8")), json.loads(json.dumps(obj, ensure_ascii=False))):
                return False
        except ValueError:
            pass
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return True


def load(p, default=None):
    p = pathlib.Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def tokens(t, keep_dates=False):
    return {w for w in norm(t).replace("/", " ").split() if (keep_dates or (w not in STOP and not w.isdigit())) and w not in {"لعام", "لشهر", "في", "من", "حسب", "و"} and len(w) > 2}


def now_utc():
    """The build clock: real time, or GASTAT_ASOF when a build has to be reproduced exactly."""
    if ASOF:
        return dt.datetime.fromisoformat(ASOF).astimezone(dt.timezone.utc)
    return dt.datetime.now(dt.timezone.utc)


def now_iso():
    return now_utc().isoformat(timespec="seconds")


def today():
    return now_utc().astimezone(RIYADH).date()


# ------------------------------------------------------------------ datasets and series
def sig(v):
    return float(f"{v:.7g}")


TAGS = {}        # dataset_id -> {series number: tags}, written to catalog/classification.json


def build_datasets(pubs):
    TAGS.clear()
    byid = {str(p["publication_id"]): p for p in pubs}
    cat, search = [], {}
    WEB.joinpath("series").mkdir(parents=True, exist_ok=True)
    for f in sorted((ROOT / "data").glob("*/*.parquet")):
        raw = pd.read_parquet(f)
        if raw.empty:
            continue
        pid = str(raw["publication_id"].iloc[0])
        pub = byid.get(pid)
        if not pub:
            continue
        df = I.prepare(raw)
        if df.empty:
            continue
        ds = f.stem
        periods = sorted(df["period"].unique(), key=lambda p: I.ordinal(p)[0])
        pidx = {p: i for i, p in enumerate(periods)}
        series = []
        for k, g in df.groupby("_key", sort=False):
            r = g.iloc[0].to_dict()
            vals = [None] * len(periods)
            cells = [None] * len(periods)
            for p, v, c in zip(g["period"], g["value"], g["source_cell"]):
                vals[pidx[p]] = sig(v)
                cells[pidx[p]] = c.rsplit("!", 1)[-1]      # "R9C3": the sheet is stored once per dataset
            series.append(dict(label=ar_only(I.label(r)), label_en=I.label(r, "en"), measure=r["measure_type"], unit=r["_unit"], unit_ok=I.unit_ok(r),
                               unit_text=I.unit_text(r, "ar"), base=r["base_period"], total=bool(r["is_total_row"]), cell=r["source_cell"], cells=cells, values=vals))
            tg = classify.tags(series[-1]["label"], r.get("row_code"), r.get("row_label_ar"), r.get("row_parent"))
            if tg:
                TAGS.setdefault(ds, {})[str(len(series) - 1)] = tg
        seen = collections.Counter(x["label"] for x in series)
        for x, (k, g) in zip(series, df.groupby("_key", sort=False)):   # same name in two places of one table (a division and a group): tell them apart
            if seen[x["label"]] > 1:
                lv, base = g.iloc[0]["row_level"], g.iloc[0]["base_period"]
                if base:
                    x["label"] += f" (مقارنة مع {I.period_label(base, 'ar')})"; x["label_en"] += f" (compared with {I.period_label(base, 'en')})"
                elif lv:
                    x["label"] += f" (المستوى {lv})"; x["label_en"] += f" (level {lv})"
                else:
                    x["label"] += f" ({x['cell'].split('!')[-1]})"; x["label_en"] += f" ({x['cell'].split('!')[-1]})"
        for x in series:
            x["label"] = re.sub(r"(?:لشهر )?مقارنة مع \(مقارنة مع ", "(مقارنة مع ", x["label"])
        title = raw["table_title"].iloc[0] or ""
        ttl_ar, ttl_en = I.short_title(title, "ar", 150), I.short_title(title, "en", 150)
        labels = []
        for s in series:
            for x in (s["label"], s["label_en"]):
                if x and x not in labels:
                    labels.append(x)
        mts = sorted({s["measure"] for s in series})
        item = dict(dataset_id=ds, publication_id=int(pid), publication_title_ar=pub["title_ar"], publication_title_en=pub["title_en"], family=family(pub),
                    domain=pub["domain_id"], domain_ar=pub["domain_ar"], frequency=pub["frequency"], frequency_ar=FREQ_AR.get(pub["frequency"], pub["frequency"]),
                    release_date=pub["release_date"], sheet=raw["sheet"].iloc[0], title_ar=ttl_ar or pub["title_ar"], title_en=ttl_en,
                    period_type=sorted(df["period_type"].unique().tolist()), first_period=periods[0], last_period=periods[-1], periods=len(periods),
                    series=len(series), values=int(len(raw)), measure_types=mts, units=sorted({s["unit_text"] for s in series if s["unit_text"]}),
                    keywords=labels[:30], parquet=f"data/{pub['domain_id']}/{ds}.parquet", parquet_url=RAW + f"data/{pub['domain_id']}/{ds}.parquet")
        cat.append(item)
        search[ds] = labels[:400]
        seriesio.write(WEB / "series" / f"{ds}.parquet", ds, item["title_ar"], raw["sheet"].iloc[0], periods, series)
        SERIES_OUT.add(f"{ds}.parquet")
    return cat, search


def upcoming_entries(last_title, entries, t):
    """Calendar entries from `t` on that are the NEXT release of the family whose latest published title is `last_title`, soonest first."""
    want, done = tokens(last_title), tokens(last_title, True)
    out = [e for e in entries if e["release_date"] >= t.isoformat() and want and len(want & tokens(e["title_ar"])) >= 0.8 * max(1, min(len(want), len(tokens(e["title_ar"]))))
           and len(tokens(e["title_ar"], True) & done) < 0.99 * len(tokens(e["title_ar"], True))]   # an entry that is the release already published is not "next"
    return sorted(out, key=lambda e: e["release_date"])


# ------------------------------------------------------------------ freshness
def build_freshness(pubs, cal, processed_families):
    fam = collections.defaultdict(list)
    for p in pubs:
        fam[family(p)].append(p)
    t = today()
    entries = cal.get("entries", [])
    out = []
    for fk, ps in fam.items():
        ps.sort(key=lambda p: (p["release_date"], p["publication_id"]))
        last = ps[-1]
        freq = last["frequency"]
        upcoming = upcoming_entries(last["title_ar"], entries, t)
        last_d = dt.date.fromisoformat(last["release_date"])
        expected = last_d + dt.timedelta(days=INTERVAL.get(freq, 31))
        nxt = upcoming[0]["release_date"] if upcoming else None
        if t > expected + dt.timedelta(days=GRACE):
            status = "overdue"            # more than a full cycle plus 10 days since the last release, even if the next one is already scheduled
        elif nxt:
            status = "scheduled"
        else:
            status = "current"
        out.append(dict(family=fk, title_ar=last["title_ar"], title_en=last["title_en"], domain_ar=last["domain_ar"], frequency=freq, frequency_ar=FREQ_AR.get(freq, freq),
                        last_release=last["release_date"], releases_seen=len(ps), days_since=(t - last_d).days, expected_next=expected.isoformat(), calendar_next=nxt,
                        status=status, has_data=fk in processed_families))
    order = {"overdue": 0, "scheduled": 1, "current": 2}
    out.sort(key=lambda x: (order[x["status"]], not x["has_data"], x["last_release"]))
    return out


# ------------------------------------------------------------------ quality
def build_quality(pubs, cat):
    import yaml
    rec = collections.Counter()
    for f in (ROOT / "recipes").glob("*.yaml"):
        rec[yaml.safe_load(f.read_text(encoding="utf-8")).get("status", "draft")] += 1
    q = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in (ROOT / "quarantine").glob("*.json")}
    from gastat.store import read_revisions
    revs = read_revisions()
    ver = load(ROOT / "registry" / "verification.json", {})
    per = collections.defaultdict(lambda: dict(datasets=0, values=0))
    for d in cat:
        per[d["publication_id"]]["datasets"] += 1
        per[d["publication_id"]]["values"] += d["values"]
    pub_rows = []
    for p in sorted(pubs, key=lambda x: (x["release_date"], x["publication_id"]), reverse=True):
        if p.get("status", "").startswith("processed"):
            v = ver.get("publications", {}).get(str(p["publication_id"]), {})
            pub_rows.append(dict(publication_id=p["publication_id"], title_ar=p["title_ar"], title_en=p["title_en"], release_date=p["release_date"],
                                 datasets=per[p["publication_id"]]["datasets"], values=per[p["publication_id"]]["values"], cells_checked=v.get("checked"), cells_different=v.get("different"),
                                 quarantined=len(q.get(str(p["publication_id"]), {}).get("tables", [])), revisions=sum(1 for r in revs if r.get("new_release") == p["release_date"] and r["dataset_id"].startswith(family(p)[:20]))))
    ins = load(ROOT / "catalog" / "insights_check.json", {})
    return dict(generated_at=now_iso(),
                registered=len(pubs), ingested=sum(1 for p in pubs if p.get("status", "").startswith("processed")),
                datasets=len(cat), values=sum(d["values"] for d in cat), recipes=dict(rec), quarantined_releases=len(q),
                cells_checked=ver.get("total_checked"), cells_different=ver.get("total_different"), verified_at=ver.get("verified_at"),
                insights_check=ins, releases=pub_rows, revisions=revs[-60:], revisions_total=len(revs),
                known_issues=load(ROOT / "registry" / "known_issues.json", []))


# ------------------------------------------------------------------ feed
def build_latest(pubs):
    rows = []
    for p in sorted(pubs, key=lambda x: (x["release_date"], x["publication_id"]), reverse=True)[:60]:
        ins = load(ROOT / "catalog" / "insights" / f"{p['publication_id']}.json")
        heads = []
        if ins and ins["insights"]:
            byid = {i["id"]: i for i in ins["insights"]}
            heads = [dict(text_ar=byid[h]["text_ar"], text_en=byid[h]["text_en"], kind=byid[h]["kind"], dataset_id=byid[h]["dataset_id"]) for h in ins["headline_ids"][:5]]
        files = {f["type"]: f["url"] for f in p["files"]}
        rows.append(dict(publication_id=p["publication_id"], title_ar=p["title_ar"], title_en=p["title_en"], release_date=p["release_date"], domain_ar=p["domain_ar"],
                         frequency_ar=FREQ_AR.get(p["frequency"], p["frequency"]), reference_period=p.get("reference_period"), has_data=p.get("status", "").startswith("processed"),
                         insight_count=ins["insight_count"] if ins else 0, headlines=heads, xlsx=files.get("xlsx"), pdf=files.get("pdf")))
    return rows


def main():
    reg = load(ROOT / "registry" / "publications.json")
    pubs = reg["publications"]
    cal = load(ROOT / "registry" / "calendar.json", {"entries": []})
    WEB.joinpath("series").mkdir(parents=True, exist_ok=True)
    cat, search = build_datasets(pubs)
    for stale in WEB.joinpath("series").glob("*.parquet"):       # a dataset that no longer exists
        if stale.name not in SERIES_OUT:
            stale.unlink()
    fresh_by_ds = {}
    fam_has = {d["family"] for d in cat}
    fresh = build_freshness(pubs, cal, fam_has)
    fmap = {f["family"]: f for f in fresh}
    for d in cat:
        d["classifications"] = sorted({k for t in TAGS.get(d["dataset_id"], {}).values() for k in t if k != "isic4_sub"})
        f = fmap.get(d["family"], {})
        d["freshness"] = dict(status=f.get("status"), last_release=f.get("last_release"), expected_next=f.get("expected_next"), calendar_next=f.get("calendar_next"))
    now = now_iso()
    src = "الهيئة العامة للإحصاء / General Authority for Statistics (stats.gov.sa)"
    catalog = dict(generated_at=now, source=src, coverage="17 report cards (gastat/scope.py): the latest edition of each family, which for cumulative workbooks holds the whole history, plus the 2026 editions of Average Prices, Trade in Goods, Labour, Tourism, Wholesale and Retail Trade, Register-based Labour, Trade in Services and Umrah. Intermediate editions of the other families are registered as titles only; annual reports are out of scope. See INTEGRATION.md section 1.",
                   datasets=cat)
    jdump(WEB / "catalog.json", catalog)
    jdump(WEB / "search_index.json", dict(generated_at=now, labels=search))
    jdump(WEB / "classification.json", dict(generated_at=now, note="Tags read from GASTAT's own labels and codes (gastat/classify.py); a series with no entry has no such dimension stated exactly. Series number = column `s` of catalog/series/<dataset_id>.parquet.",
                                          systems=classify.system_definitions(), series={ds: TAGS[ds] for ds in sorted(TAGS)}))
    jdump(WEB / "freshness.json", dict(generated_at=now, today=today().isoformat(), items=fresh))
    jdump(WEB / "latest.json", dict(generated_at=now, source=src, releases=build_latest(pubs)))
    jdump(WEB / "quality.json", build_quality(pubs, cat))
    print("catalog data:", len(cat), "datasets,", len(fresh), "families,", round(sum(p.stat().st_size for p in (WEB / "series").rglob("*.parquet")) / 1e6, 1), "MB of series")
    from gastat import reportdata       # the website's compact chart files, built from report_specs/*.yaml
    reportdata.main()
    from gastat import sector_story      # one story page per sector (web/data/sectors/), from catalog/series and catalog/sector_map.json
    sector_story.main()


if __name__ == "__main__":
    main()
