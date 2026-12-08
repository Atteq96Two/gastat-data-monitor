# Generated files (2026-12-08)

`python3 -I gastat/webdata.py` builds every generated file from `data/`, `registry/` and `report_specs/`:
`catalog/{catalog,freshness,latest,quality,search_index}.json`, `catalog/series/*.parquet`, `web/data/home.json`, `web/data/reports/*.json`.
(The per-release `catalog/insights/*.json` files are written by the collector at ingest, `registry/verification.json` by `gastat/verify.py`.)

## Rules
- **Commit what the build changes. Never revert generated files before pushing.** The build writes a file only when its content changed: JSON files compare apart from the top-level `generated_at` stamp, Parquet series compare as tables (the bytes differ between pandas/pyarrow versions, which used to make every series file look modified). A second run therefore changes nothing; if `git status` shows a generated file after a build, it changed for a reason and belongs in the commit.
- `generated_at` in `catalog.json`, `latest.json`, `freshness.json`, `search_index.json` and `home.json` is the time of the last build that changed that file, not of the last run.
- Series files of datasets that no longer exist are deleted by the build.

## Release test
`python3 -I tests/test_generated.py` (about three minutes) regenerates everything into a temporary folder (`GASTAT_OUT`), built as of the time stamped in the committed `catalog.json` (`GASTAT_ASOF`, so the time-dependent fields such as "new release" reproduce exactly), and compares it with the repository: 268 files, none missing, none extra, none stale. It fails with the list of stale files when someone ingested a release or edited a spec without rebuilding. The result does not depend on `PYTHONHASHSEED` (checked with two seeds).

## Audit 2026-12-08
- Before this change: 50 `catalog/series` files were stale at the start of Round 8 (mostly labour, after the Q1 2026 ingestion; earlier rounds reverted tracked series files before each push); Round 8 committed them.
- After this change: 0 stale files of 268; `catalog.json`, `search_index.json`, `freshness.json`, `latest.json`, `quality.json`, `home.json`, all 233 series files and all 29 report files equal a fresh build.
- One processed edition had no insights file (the 2025 Consumer Confidence annual workbook, ingested with `reingest.py`, which does not write insights); it was written. `reingest.py` should write insights too (not changed here).
