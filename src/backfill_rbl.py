"""Round 11, C: backfill the older editions of Register-based Labour Market Statistics (sheets 3-8, 3-9, 3-10: by activity, by region, by age) once.

    python3 -I src/backfill_rbl.py            dry run: register the editions, download, extract, compare, write nothing to data/
    python3 -I src/backfill_rbl.py --apply    also merge the quarters not yet held (newer editions are never overwritten) and register the editions as seeds

Each older edition is extracted by the same engine as the current ones. Where a quarter is already held (from a newer edition) the two values are compared exactly: every difference is reported
(GASTAT revises past quarters) and the stored value stays the newer one. Only quarters not yet held are added. Layouts the engine does not know are quarantined, never guessed.
"""
import argparse, datetime as dt, hashlib, json, pathlib, re, sys
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
import fetch_list as F, build_register as BR                         # noqa: E402
from gastat import collect                                           # noqa: E402
from gastat.run import process                                       # noqa: E402
from gastat.scope import domain_of                                   # noqa: E402
from gastat.store import merge_dataset, KEY, _frame                       # noqa: E402

ONLY = ["3-8", "3-9", "3-10"]
IDS = [490194, 530613, 2221338, 2713521, 3313052, 3821180, 10269573]          # Q1 2024 .. Q3 2025, found with the publication API (title "Register-based Labour Market Statistics")


def records():
    out = {}
    for s, e in F.month_windows(2024, 1, 2025, 12):
        ar, en = F.get("ar-SA", s, e, 1), {i["id"]: i for i in F.get("en-US", s, e, 1)["items"]}
        for it in ar["items"]:
            if it["id"] in IDS:
                out[it["id"]] = BR.make_record(it, en.get(it["id"], {}))
    return [out[i] for i in IDS if i in out]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--apply", action="store_true"); a = ap.parse_args()
    reg = json.loads((ROOT / "registry" / "publications.json").read_text(encoding="utf-8"))
    have = {p["publication_id"] for p in reg["publications"]}
    report = []
    ts = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    for rec in records():
        pid = rec["publication_id"]
        xl = next((f for f in rec["files"] if f["type"] == "xlsx"), None)
        if not xl:
            report.append((rec["title_en"], "no Excel file")); continue
        data = collect.http_get(xl["url"].replace(" ", "%20"), binary=True)
        xl["sha256"] = hashlib.sha256(data).hexdigest(); xl["size_bytes"] = len(data)
        tmp = ROOT / "cache" / "incoming" / str(pid); tmp.mkdir(parents=True, exist_ok=True); (tmp / "source.xlsx").write_bytes(data)
        m = re.search(r"Q([1-4])\s*[,/]\s*(20\d\d)", rec["title_en"]) or re.search(r"Q([1-4])/(20\d\d)", rec["title_en"])
        rec = dict(rec, only_sheets=ONLY, seed=True, reference_period=f"{m[2]}-Q{m[1]}", period_type="quarter")      # the older recipes take the period from the edition
        tables, rows = process(rec, tmp / "source.xlsx", strict=True)
        status = {t["sheet"]: t["status"] for t in tables if t["sheet"] in ONLY}
        rows = [r for r in rows if r["table_status"] == "pass"]
        by = {}
        for r in rows:
            if r.get("row_label_ar") == "الجملة":
                r["row_label_ar"] = "الإجمالي"
            for k in ("row_label_ar", "col_label_ar", "col_sub", "row_group"):      # the 2024-25 files head the total column «جملة», later files «الإجمالي»
                if isinstance(r.get(k), str):
                    r[k] = re.sub(r"(?<![\u0600-\u06FF])جملة(?![\u0600-\u06FF])", "الإجمالي", r[k]).replace("الاجمالي", "الإجمالي").replace("الإجمالي / الإجمالي", "الإجمالي")
            r.update(publication_id=pid, release_date=rec["release_date"], domain=domain_of(rec), source_file_url=xl["url"], ingested_at=ts, unit=r["unit"] or "",
                     source_cell=f"{r['sheet']}!R{r['source_row']}C{r['source_col']}")
            by.setdefault((domain_of(rec), r["dataset_id"]), []).append(r)
        line = dict(edition=rec["title_en"], release=rec["release_date"], tables=status, added={}, overlap_checked=0, mismatches=[])
        for (dom, ds), rs in by.items():
            new = _frame(rs).drop_duplicates(KEY, keep="last")
            path = ROOT / "data" / dom / f"{ds}.parquet"
            if path.exists():
                old = pd.read_parquet(path)
                m = new.merge(old[KEY + ["value"]], on=KEY, how="inner", suffixes=("", "_old"))
                line["overlap_checked"] += len(m)
                for _, r in m[(m["value"] - m["value_old"]).abs() > 1e-9].iterrows():
                    line["mismatches"].append((ds, r["period"], r["row_label_ar"], r["col_label_ar"], float(r["value"]), float(r["value_old"])))
                known = set(zip(old["row_label_ar"], old["col_label_ar"]))
                line.setdefault("unmatched_labels", []).extend(sorted({(a, b) for a, b in zip(new["row_label_ar"], new["col_label_ar"]) if (a, b) not in known})[:5])
                fresh = new.merge(old[KEY], on=KEY, how="left", indicator=True)
                fresh = fresh[fresh["_merge"] == "left_only"].drop(columns="_merge")
            else:
                fresh = new
            line["added"][ds] = len(fresh)
            line.setdefault("periods", {})[ds] = sorted(set(new["period"]))
            if len(old_labels := set(zip(old["row_label_ar"], old["col_label_ar"]))) and len(set(zip(new["row_label_ar"], new["col_label_ar"]))) != len(old_labels) // old["period"].nunique():
                line.setdefault("series_count_differs", []).append((ds, len(set(zip(new["row_label_ar"], new["col_label_ar"]))), len(old_labels)))
            if a.apply and len(fresh):
                merge_dataset(dom, ds, fresh.to_dict("records"), ts)
        report.append(line)
        if a.apply and pid not in have:
            rec.update(status="processed", processed_at=ts, tables={}, values_added=sum(line["added"].values()), values_revised=0)
            reg["publications"].append(rec)
    if a.apply:
        reg["count"] = len(reg["publications"])
        (ROOT / "registry" / "publications.json").write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf-8")
    for l in report:
        if isinstance(l, dict):
            l["unmatched_labels"] = len(l.get("unmatched_labels", [])) and l["unmatched_labels"]
        print(json.dumps(l, ensure_ascii=False, default=str)[:1500])
    for ds in ("register-labour-market_3-8", "register-labour-market_3-9", "register-labour-market_3-10"):
        d = pd.read_parquet(ROOT / "data" / "social" / f"{ds}.parquet")
        print(ds, "earliest", min(d["period"]), "latest", max(d["period"]), "periods", d["period"].nunique())


if __name__ == "__main__":
    main()
