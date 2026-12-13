"""Release test: every generated file in the repository equals what the data produces.

Regenerates catalog/ and web/data/ from data/, registry/ and report_specs/ into a temporary folder (gastat/webdata.py with GASTAT_OUT, built "as of"
the time stamped in the committed catalog, so time-dependent fields such as "new" or "days since release" are reproduced exactly) and compares it with the
files in the repository: JSON files must be equal apart from the top-level generated_at stamp, Parquet series files must hold the same table (the bytes
differ between pandas/pyarrow versions), and no file may be missing, extra or stale.

Run: python3 -I tests/test_generated.py        (about three minutes; exit 1 and a list of the stale files when something differs)
A stale file means someone ran an ingest or edited a spec without rebuilding: run `python3 -I gastat/webdata.py` and commit what it changes
(it only writes files whose content changed, so there is nothing to revert).
"""
import json, os, pathlib, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import pandas as pd                                    # noqa: E402
from gastat import seriesio                            # noqa: E402
from gastat.webdata import same_json                   # noqa: E402

JSON_FILES = ["catalog/catalog.json", "catalog/classification.json", "catalog/freshness.json", "catalog/latest.json", "catalog/quality.json", "catalog/search_index.json", "catalog/summaries/_status.json", "web/data/home.json", "web/data/news.json"]


def generated(root):
    files = {f: root / f for f in JSON_FILES}
    for p in sorted((root / "catalog" / "series").glob("*.parquet")):
        files[f"catalog/series/{p.name}"] = p
    for p in sorted((root / "web" / "data" / "reports").glob("*.json")):
        files[f"web/data/reports/{p.name}"] = p
    for p in sorted((root / "web" / "data" / "sectors").glob("*.json")):         # the sector stories (their .xlsx workbooks are built from the same JSON and are not compared byte by byte)
        files[f"web/data/sectors/{p.name}"] = p
    return files


def main():
    asof = json.loads((ROOT / "catalog" / "catalog.json").read_text(encoding="utf-8"))["generated_at"]
    stale, checked = [], 0
    with tempfile.TemporaryDirectory(prefix="gastat_gen_") as tmp:
        env = dict(os.environ, GASTAT_OUT=tmp, GASTAT_ASOF=asof)
        r = subprocess.run([sys.executable, "-I", str(ROOT / "gastat" / "webdata.py")], env=env, capture_output=True, text=True, cwd=str(ROOT))
        if r.returncode:
            print("FAIL the regeneration itself failed:\n", r.stderr[-1500:]); return 1
        fresh, repo = generated(pathlib.Path(tmp)), generated(ROOT)
        for f in sorted(set(fresh) | set(repo)):
            checked += 1
            if f not in repo:
                stale.append((f, "missing in the repository (the data produces it)")); continue
            if f not in fresh:
                stale.append((f, "extra in the repository (the data no longer produces it)")); continue
            if f.endswith(".json"):
                a, b = json.loads(repo[f].read_text(encoding="utf-8")), json.loads(fresh[f].read_text(encoding="utf-8"))
                if not same_json(a, b):
                    stale.append((f, "content differs from a fresh build"))
            else:
                if not seriesio._same(pd.read_parquet(repo[f]), pd.read_parquet(fresh[f])):
                    stale.append((f, "series differ from a fresh build"))
    for f, why in stale:
        print("STALE", f, "-", why)
    print(("ok   " if not stale else "FAIL ") + f"generated files equal a fresh build from data/ ({checked} files checked, {len(stale)} stale; built as of {asof})")
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
