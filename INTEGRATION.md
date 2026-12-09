# Using the GASTAT Data Monitor from the News Tracker

_Last updated 2026-12-08 (17 report cards, schema 3 report layout)._

الخلاصة بالعربية: يقرأ News Tracker ملفات JSON عامة من هذا المستودع ليحكم على ادعاء ضيف في البرنامج بأحد أربعة أحكام: **يؤيده، يناقضه، بيانات غير كافية، بيانات قديمة**. لا يُعدَّل News Tracker من هنا، ولا حاجة لمفاتيح أو حساب. كل حكم يُرفق بالخلية الأصلية في ملف الهيئة العامة للإحصاء وتاريخ نشر البيانات.

For general use of the data (listing indicators, loading a series, units, period formats, classification tags, Python and JavaScript examples) see [docs/DATA_ACCESS.md](docs/DATA_ACCESS.md); the file `catalog/classification.json` it describes is additive and changes none of the files below.

This repository does **not** change the News Tracker. It only publishes files the News Tracker can read. Everything below is read-only and needs no key or login.

## 1. What to read

Base URL (always the latest committed version): `https://raw.githubusercontent.com/Atteq96Two/gastat-data-monitor/main/`
The same files are served by the Vercel site (`https://gastat-data-monitor-web.vercel.app`) only serves the compact chart files of the website (`/data/home.json`, `/data/reports/<id>.json`). Series and catalog are read from the raw GitHub URL above.

| File | Use |
|---|---|
| `catalog/catalog.json` | One entry per stored table (233 today): title (Arabic and English), release it came from, `release_date`, `frequency`, `first_period`, `last_period`, units, `keywords` (first 30 item names), `freshness` (`status`, `last_release`, `expected_next`, `calendar_next`), download links. Read `generated_at` and `coverage` first. |
| `catalog/search_index.json` | Every item name of every table, for keyword matching: `labels[dataset_id] = [names]`. |
| `catalog/series/<dataset_id>.parquet` | The numbers, one compressed Parquet file per table (long format: one row per series and period; 6.7 MB for all 233 tables). Columns: `s` (series number), `label`, `label_en`, `measure` (index, level, rate, share, weight, distribution...), `unit`, `unit_text`, `unit_ok`, `base` (comparison period of a published rate), `total`, `cell` (first cell, with sheet), `period`, `value`, `cellref` (the cell in GASTAT's Excel file for this value, `R9C48`), `sheet`, `title_ar`. Read it with `pandas.read_parquet`, or with `gastat.seriesio.read(path)` which returns the old shape (`periods` sorted, `series[]` with `values`/`cells` aligned to `periods`, `None` = no value). Replaces the former JSON files (48 MB). |
| `data/<domain>/<dataset_id>.parquet` | The full tidy table, if you need every column (period, unit, scale, source cell, release date). Parquet is the only stored format; the former CSV mirrors were removed on 2026-11-30 (nothing downstream read them; `table_url_csv` is gone from verdict output, use `table_url_parquet`). Export a CSV on demand with `pandas.read_parquet(path).to_csv(...)`. |
| `catalog/insights/<publication_id>.json` | Computed headline numbers of a release (useful for "what is new" stories, not needed for verdicts). |
| `registry/revisions.parquet` | Every value GASTAT changed after publishing it (old value, new value). Parquet, one row per change (columns: dataset_id, period, row, col, old_value, new_value, old_release, new_release, recorded_at); it replaced `revisions.jsonl` on 2026-11-30. Check it when a verdict is old. |

**Coverage today (2026-12-08):** 17 report cards (the 13 original families plus Trade in Services, Wholesale and Retail Trade, Register-based Labour Market and Umrah), plus three detail families that only feed card details (non-oil trade, the Wholesale Price Index and the annual Trade in Services workbook, whose travel and transport detail sits inside the quarterly Trade in Services card). `gastat/scope.py` is the list. Annual reports and everything else are registered only (owner's decision; the annual services workbook is the one exception, kept for that detail). The 2026 backfills are done where one workbook holds one period only; where a workbook is cumulative the latest edition already holds the whole history:

| Card | Periods in the stored tables | Editions ingested |
|---|---|---|
| Consumer Price Index (cpi) | 2013 to October 2026 | latest (cumulative workbook) |
| Producer Price Index (ppi) | 2023 to September 2026 | latest |
| Average Prices (avgprices) | December 2024 to October 2026 | 11 editions, January to November 2026 (backfilled) |
| Real Estate Price Index (rei) | 2021 to Q3 2026 | latest |
| GDP flash (gdp_flash) | Q1 2024 to Q3 2026 | latest |
| GDP and National Accounts (gdp_na) | Q1 2010 to Q2 2026 | latest |
| Industrial Production (ipi) | 2021 to September 2026 | latest |
| Trade in Goods (trade) | 2017 to September 2026 | 11 editions, January to November 2026 (backfilled) |
| Foreign Direct Investment (fdi) | Q1 2023 to Q2 2026 | latest |
| Labour Market (labor) | 2021 to Q2 2026 | Q1 and Q2 2026 (Q1 added 2026-12-08 because the age tables hold one quarter per edition) |
| Business Confidence (bci) | January 2023 to October 2026 | latest |
| Consumer Confidence (cci) | January 2023 to June 2026 | latest + the 2025 annual workbook (its time-series sheet only, for January 2023 to December 2024; the 2025 months agree with the 2026 workbook to the last digit) |
| Trade in Services (tis) | Q1 2023 to Q2 2026 (annual detail: 2023 to 2025) | 3 quarterly editions + the 2025 annual workbook |
| Wholesale and Retail Trade (wrt) | Q1 2023 to Q3 2026 | 4 editions (Q4 2025 to Q3 2026) |
| Register-based Labour Market (rbl) | 2017 to Q2 2026 | 3 editions (Q4 2025 to Q2 2026) |
| Umrah (umrah) | Q3 2025 to Q2 2026 (one quarter per edition) | 4 editions |
| Tourism Establishments (tourism) | 2022 to Q2 2026 | 5 editions (Q2 2025 to Q2 2026) |

The intermediate monthly and quarterly editions of the other families (for example the CPI editions of January to September 2026) are registered as titles only; their values are inside the latest cumulative workbook, so a claim about a past period is answered from the newest figures (revisions are in `registry/revisions.parquet`). What the stored data does not hold is what an earlier edition *published at the time* when it was later revised: the file keeps the latest number. A claim about a period before the table starts gets `insufficient_data`, never a guess.

## 2. The four verdicts

| Verdict | Meaning | Typical reason |
|---|---|---|
| `supports` | GASTAT's published number agrees with the claim within rounding (or has the stated direction). | "inflation was 1.7%" and the file says 1.700148. |
| `contradicts` | GASTAT's number is there and differs from the claim beyond rounding (or has the opposite direction). | "inflation was 3%" or "confidence rose" when the index fell 1.92%. |
| `insufficient_data` | The data cannot decide. Never use this as a soft "false". | No matching indicator, several different series match, the period is not in the data, no comparison period for a change, the unit is not settled, or the claim has no number or direction. |
| `data_too_old` | The claim is about a period GASTAT has not published yet, or the newest data is more than one full cycle (month, quarter, year, plus 10 days) before the date of the claim. | "December inflation was 2%" when the newest data is October, or a "latest" claim made three months after the last release. |

Decision order (the reference code follows exactly this):
1. Resolve the indicator to one series (section 3). Nothing found: `insufficient_data`. Several series that give different answers: `insufficient_data` with the candidates listed.
2. Take the claim's period (default: the newest period the series has).
3. Period after the newest period, or no period given and the newest release is more than one cycle + 10 days older than the claim date: `data_too_old`.
4. Period not in the series, or the comparison period for a change is missing: `insufficient_data`.
5. Compute the metric (value, change on the previous period, change on the same period a year earlier).
6. Compare with the claim: `supports` or `contradicts`.

## 3. Matching an indicator without guessing

Reference implementation: `gastat/verdict.py` (`check_claim(claim)`), with 14 test cases in `tests/test_verdict.py` (the first run of section 8 shows them on real data). Claim fields:

```json
{
  "query": "الرقم القياسي لأسعار المستهلك",
  "dataset_id": "consumer-price-index_1-1",
  "series": "الرقم القياسي العام",
  "column": "معدل أكتوبر 2025",
  "period": "2026-10",
  "metric": "value",
  "claimed": 1.7,
  "as_of": "2026-11-17"
}
```

- `query` words must all appear in the table title, its release title or an item name (Arabic text is normalized: hamza, tashkeel, ta marbuta). `dataset_id` skips the search.
- `series` is the item name inside the table. An exact item-name match wins over partial matches. `column` narrows to the column of that item.
- If several series still match, the checker evaluates all of them. If they give the **same** answer (the headline index appears in a summary table and in a detail table) it is one answer (`agreeing_series` says how many). If they differ it returns `insufficient_data` with the candidates, so the News Tracker can ask for a narrower claim instead of picking one.
- Rates already published by GASTAT (for example the yearly change of the price index) are separate series with a `base` period. Prefer them over recomputing: they are GASTAT's own number.

## 4. Numbers, rounding and units

- A claim stated with `d` decimals matches within half of its last digit: 1.7 matches 1.65 to 1.75, 1.70 matches 1.695 to 1.705. Pass `tolerance` to override.
- `change_prev` / `change_yoy`: for indices and quantities the change is in **percent** of the earlier value; for rates, shares and weights it is the difference in **percentage points**.
- `direction`: `up` and `down` require a change larger than the tolerance; `flat` requires it to be within the tolerance.
- Units are shown in `unit_text` (`%`, `نقطة`, `ريال`...). Series with `unit_ok: false` have a unit that the source does not settle; numeric claims on them return `insufficient_data` (direction claims still work).
- Values in the series files keep 7 significant digits. The exact value is in the Parquet table (`data/<domain>/<dataset_id>.parquet`) and in the Excel cell named by `cellref`.
- Mind the stored unit. Several tables are stored in millions of riyals or in persons, not in the unit of a headline: Trade in Services exports of Q2 2026 are `59531.09` (million SAR, GASTAT's bulletin says 59.5 billion) and the FDI net flow is `19095.93` (million SAR, bulletin: 19.1 billion). The checker converts for you: state the claim's unit in the `unit` field ("مليار ريال", "billion SAR", "million", "ألف") or inside `claimed` ("59.5 billion SAR"), and a thousand, million, billion or trillion scale word is converted to the stored scale before comparing (the tolerance converts too): 59.5 billion against 59,531.09 million is `supports`. Without a `unit` the claim is read in the stored unit, so a bare 59.5 is `contradicts`. Percentages, shares and rates are never rescaled. Units that were missing in the source (tourism occupancy rates, the BCI and tourism shares, Umrah counts, tonnes, hours, two index tables whose header gave a wrong unit) are now settled, so numeric claims on them get a real verdict.
- Some tables hold fractions of 1 (for example the Business Confidence monthly rates). The series files already show them in percent; the stored table keeps the original with `unit = fraction`.

## 5. What to keep with each verdict

Store these so any verdict can be re-checked and shown to the audience:

```json
{
  "verdict": "supports",
  "reason": "October 2026 value: data says 1.7001, claim says 1.7",
  "computed": 1.700148,
  "tolerance": 0.05,
  "period": "2026-10",
  "data_as_of": "2026-11-15",
  "dataset_id": "consumer-price-index_1-1",
  "series": "الرقم القياسي العام | معدل التغيّر (مقارنة مع أكتوبر 2025)",
  "evidence": [{"period": "2026-10", "value": 1.700148, "cell": "1.1 !R15C7"}],
  "source": "الهيئة العامة للإحصاء / General Authority for Statistics (stats.gov.sa)"
}
```

Always show the source line. `data_as_of` is the release date, so a verdict can say "according to GASTAT data published on 15 November 2026".

## 6. Timing and change

- GASTAT publishes in the morning (Riyadh). The monitor checks every 15 minutes from 08:45 to 12:00 on release days and hourly otherwise, and rebuilds the catalog and series files after each new release. Check `generated_at` in `catalog/catalog.json` (the time of the last build that changed the catalog; a rebuild that changes nothing leaves it as it was).
- GASTAT sometimes republishes a file with changed values. Such changes are never silent: they are appended to `registry/revisions.parquet` (old and new value). When a stored verdict is older than the newest `generated_at`, re-check it.
- `freshness.status` of a table: `current` (inside its cycle), `scheduled` (next release is on GASTAT's calendar), `overdue` (a full cycle plus 10 days passed without a release in the registry).
- Known open issues (a source inconsistency, unit text, naming) are listed in `registry/known_issues.json` and on the quality page.

## 7. Rules for the News Tracker

1. Do not turn `insufficient_data` or `data_too_old` into "false". They mean the claim could not be settled with this data.
2. Do not average or merge different series to reach an answer. If they differ, ask for a narrower claim.
3. Do not edit these files. Re-run the checker when new data arrives.
4. Credit GASTAT wherever a verdict is shown.
5. Never quote a comparison, rebased or computed value as a GASTAT figure (section 9).

## 8. Trying it

All commands run from the repository root (they were re-run on 2026-12-08 against the current data; every output below is real).

**Example 1, a direction claim.**

```bash
python3 -I gastat/verdict.py '{"query":"ثقة الأعمال","dataset_id":"business-confidence-index-for_2","series":"مؤشر ثقة الأعمال العام","period":"2026-10","metric":"change_prev","direction":"up","as_of":"2026-11-17"}'
```

returns `contradicts` (the index fell 1.92% from September to October 2026; cells `2!R9C48` and `2!R9C47`).

**Example 2, a number on a quarterly table.** Tables can hold two blocks with the same item names (here the quarterly and the yearly rows of table 2-1), so a bare name matches several series and the checker refuses to pick. Name the block with the `(R..C..)` suffix of the series, which the candidates list shows:

```bash
python3 -I gastat/verdict.py '{"dataset_id":"labor-market-statistics_2-1","series":"الجنسية / السعوديين / الإجمالي (R8C4)","period":"2026-Q2","claimed":6.5,"as_of":"2026-12-08"}'
```

returns `supports` (6.4841 against a claim of 6.5). Without the suffix the answer is `insufficient_data` with the four candidates, which is the correct behaviour.

**Example 3, a count.**

```bash
python3 -I gastat/verdict.py '{"dataset_id":"tourism-establishments_1-1","series":"إجمالي المرافق المرخصة","period":"2026-Q2","claimed":6278,"as_of":"2026-12-08"}'
```

returns `supports` (6278 licensed hospitality facilities).

**Example 4, a scaled claim.** Services exports are stored in millions of riyals; the claim is in billions:

```bash
python3 -I gastat/verdict.py '{"dataset_id":"international-trade-in-services_export","series":"الإجمالي","period":"2026-Q2","claimed":"59.5 billion SAR","as_of":"2026-12-08"}'
```

returns `supports` (59,531.09 million against 59.5 billion, read as 59,500 million within half of the last stated digit).

**Example 5, an index.**

```bash
python3 -I gastat/verdict.py '{"dataset_id":"consumer-confidence-index_time-serise","series":"المؤشر العام لثقة المستهلك","period":"2026-06","claimed":110,"as_of":"2026-12-08"}'
```

returns `supports` (109.9525 against 110; cell `Time serise!R6C19`).

**Known limits seen while testing (not bugs of the checker):** (a) a table whose layout changes between editions can appear as two series told apart only by the cell in the name (Umrah table 0-0 holds the total pilgrims in `R9C2` for the Q1 2026 edition and `R9C3` for Q2); the checker then lists the candidates and decides nothing; (b) in Umrah table 1-0 the item `الإجمالي` also appears with `ذكور` and `إناث`, so a total needs the column words; (c) none of the tables stored in millions is a problem any more (section 4: use `unit`).

Run `python3 -I tests/test_verdict.py` to see all four verdicts on real data (17 checks), and to confirm that every evidence cell equals the cell in GASTAT's Excel file.

## 9. The report files and what in them is computed

The website reads `web/data/home.json` and one `web/data/reports/<id>.json` per card (served at `/data/...`). They are built from the same Parquet tables and are **not** the contract of this document (they change with the design), but a reader should know their layout:

- Schema 3: `{id, name_ar, group, frequency, headline, period, release_date, source, charts[], freshness, slug}`. `charts` follow the order of GASTAT's own bulletin (levels 1 and 2); each chart has `kind` (`line`, `bars`, `gbars`, `donuts`, `table_series`, `table_months`, `waterfall`, `bars_filter`, `trade_matrix`, `panels`...), `title`, `unit`, `why`, `source` (`file`, `sheet`, `release`) and an optional `details[]` list of further charts under it (level 3: longest history, breakdowns). The earlier `level1/level2/level3` layout is gone.
- Official values: every number carries its source (`source.file` is GASTAT's Excel file, `sheet`, `release`). Series files in `catalog/series` and tables in `data/` are the official values and the only ones to cite.
- **Computed or comparison values that must never be quoted as GASTAT figures:** (1) charts marked `computed` (donut shares of a total, shares of a table, headline arrows computed from two periods, Umrah and Trade shares, the services trade balance check); (2) `compare_levels` charts, where choosing two or more lines rebases them to 100 at the first visible period: these rebased values exist only on screen and in the downloadable Excel sheet named "معاد الأساس", never in the JSON files, and they are comparison aids, not GASTAT numbers; (3) the IPI monthly and annual changes, which GASTAT's bulletin prints but the workbook does not publish as a series (computed from the index and checked against the bulletin by `tests/test_pdf.py`). Everything else on a card is GASTAT's own figure, rounded for display.
- A card's headline arrow states its basis in words (`change.basis`: "عن الشهر السابق", "عن الربع السابق", "عن العام السابق"). When the bulletin prints no such change (consumer confidence, tourism, Umrah) the arrow is computed from two periods of the stored series and is not a GASTAT-published figure.
