# Data access: reading the GASTAT Data Monitor from your own program

Read-only, no key, no account. Everything is a static file in this repository; the same files are what the website and the News Tracker read. The News Tracker contract (verdicts, claim fields, decision order) is in [INTEGRATION.md](../INTEGRATION.md); this page is the general guide to the data itself.

Base URL (always the latest committed version): `https://raw.githubusercontent.com/Atteq96Two/gastat-data-monitor/main/`
(the website `https://gastat-data-monitor-web.vercel.app` serves only the compact chart files under `/data/`).

## 1. List the indicators
`catalog/catalog.json` has one entry per stored table (`datasets[]`). Useful fields: `dataset_id` (the stable key), `title_ar`, `title_en`, `family`, `domain`, `frequency`, `first_period`, `last_period`, `periods`, `series`, `units`, `measure_types`, `release_date`, `publication_id`, `parquet_url`, `classifications` (which tag systems of section 6 occur in the table), `freshness`. Read `generated_at` first. `catalog/search_index.json` lists every item name per table (`labels[dataset_id]`) for keyword search.

## 2. Load a series
`catalog/series/<dataset_id>.parquet`, long format, one row per series and period. Columns:

| column | meaning |
|---|---|
| `s` | series number inside the table (0, 1, 2...), the same number the classification file uses |
| `label`, `label_en` | GASTAT's row and column names joined with ` / ` or ` \| `; a cell reference such as `(R15C4)` may close the label |
| `measure` | `index`, `level`, `rate`, `share`, `weight`, `distribution`... |
| `unit`, `unit_text`, `unit_ok` | machine unit, the unit as shown (نقطة، %، مليون ريال...), and whether the unit is settled |
| `base` | comparison period of a published rate (for example `2025-10`), empty otherwise |
| `total` | the row is a total |
| `period`, `value` | the period and GASTAT's number |
| `cellref`, `cell`, `sheet`, `title_ar` | where the number sits in GASTAT's workbook, and the table's title |

The full tidy table (every column, including the workbook URL `source_file_url`, `release_date`, `scale`) is `data/<domain>/<dataset_id>.parquet`.

## 3. Stable paths and ids
- `dataset_id` and the file paths above are stable: a dataset keeps its id and path from one edition to the next (the newest edition replaces the old rows; history GASTAT publishes is inside the table).
- If a change of path or id ever becomes unavoidable, the old path is kept as it was, the new one is added next to it, and the change is announced here and in INTEGRATION.md with the date. Nothing is renamed silently.
- `s` is stable while GASTAT's table layout is stable. If a layout changes, the collector quarantines the new layout and keeps the old data, so `s` does not move under you; when a reviewed recipe adds a new layout, match on `label` and `measure` rather than on `s` alone.

## 4. Units, scale and periods
- **Units:** `unit_text` is the unit of `value` exactly as GASTAT states it. Amounts are stored in the unit shown (`مليون ريال` means millions of riyals: the file holds 25,000 for 25 billion). There is no hidden scale factor. A claim written at another scale (4,094,293 pilgrims against 4.09 million on a card) is converted by the verdict engine, not in the files.
- **Period formats:** month `YYYY-MM` (`2026-10`), quarter `YYYY-Qn` (`2026-Q3`), year `YYYY` (`2025`). They sort as text within one table.
- **No value** means no row: a period GASTAT left empty is absent, never zero.

## 5. Last update and source of every series
- Per table: `release_date` and `publication_id` in `catalog.json`; `freshness.json` adds the status (current, scheduled, overdue) and the next release date from GASTAT's statistical calendar.
- Per value: `cellref` plus `sheet` is the cell in GASTAT's Excel file, and `source_file_url` in the full table in `data/` is that file. `registry/revisions.parquet` lists every value GASTAT later changed (the stored number is always the newest).
- Per edition: `catalog/latest.json` lists the newest releases.

## 6. Classification tags
`catalog/classification.json` tags series with the dimension GASTAT's own text states, so you can filter by activity, spending division, region or nationality instead of parsing labels. Format:

```json
{ "systems": { "isic4": {"C": {...}}, "coicop2018": {"01": {...}}, "region": {"01": {"name_ar": "الرياض"}}, "nationality": {...} },
  "series": { "<dataset_id>": { "<s>": { "isic4": "C", "isic4_sub": "2" } } } }
```

| tag | meaning | read from |
|---|---|---|
| `isic4` (+ `isic4_sub`) | ISIC Rev. 4 section A to S (and GASTAT's sub-activity number: `ج ـ 2` is section C, sub 2) | the Arabic letter GASTAT prints before an activity in the national accounts and producer price tables, accepted only when the activity's name fits the section |
| `coicop2018` | COICOP 2018 division `01` to `13` | GASTAT's own CPI row code, on a parent-less row carrying the division's name |
| `region` | administrative region `01` Riyadh, `02` Makkah, `03` Madinah, `04` Qassim, `05` Eastern, `06` Asir, `07` Tabuk, `08` Hail, `09` Northern Borders, `10` Jazan, `11` Najran, `12` Bahah, `13` Jawf | a label part that is exactly the region's name |
| `nationality` | `saudi` or `non_saudi` | a label part that is exactly «السعوديين / السعوديون / سعودي» or «غير السعوديين / غير سعودي» |

A series with no entry does not state that dimension exactly (an airport, a city or a group of regions is not a region). Tags are labels on series; they never carry or change a number. They are rebuilt with every build (`gastat/classify.py`, test `tests/test_classify.py`).

## 7. GASTAT figures versus derived values
Everything in `catalog/` and `data/` is a number GASTAT published, as published. These are **not** GASTAT figures and must never be quoted as such: the rebased lines drawn when the website compares two or more series (they exist only on screen and in the downloadable Excel sheet «معاد الأساس»), shares and changes the website computes (marked `computed` on its cards), the website's headline arrows computed from two periods, and the IPI monthly and annual changes (printed in GASTAT's bulletin, not published as a series; computed from the index). The home page's «نظرة سريعة» and «قراءة سريعة» are GASTAT's own sentences, quoted from its bulletins after a number check against the cards.

## 8. Examples
Python (tested against this repository):

```python
import pandas as pd, requests
BASE = "https://raw.githubusercontent.com/Atteq96Two/gastat-data-monitor/main/"
cat = requests.get(BASE + "catalog/catalog.json").json()
tags = requests.get(BASE + "catalog/classification.json").json()

# 1. list indicators
for d in cat["datasets"]:
    if d["family"] == "consumer-price-index":
        print(d["dataset_id"], d["title_ar"], d["first_period"], "->", d["last_period"], d["units"])

# 2. load series by classification: every series of the CPI division 01 (food and beverages) in this table: index, weight and changes
ds = "consumer-price-index_1-1"
s_ids = [int(s) for s, t in tags["series"][ds].items() if t.get("coicop2018") == "01"]
df = pd.read_parquet(BASE + f"catalog/series/{ds}.parquet")          # pandas reads the URL (needs pyarrow)
food = df[df["s"].isin(s_ids)]
print(food[["label", "period", "value", "unit_text", "cellref"]].tail())
```

JavaScript (browser or Node 18+; JSON files only, which need no parquet reader):

```js
const BASE = "https://raw.githubusercontent.com/Atteq96Two/gastat-data-monitor/main/";
const [cat, tags] = await Promise.all(["catalog/catalog.json", "catalog/classification.json"].map(f => fetch(BASE + f).then(r => r.json())));

// 1. list the tables that carry a region dimension
const withRegion = cat.datasets.filter(d => d.classifications.includes("region")).map(d => `${d.dataset_id}  ${d.title_ar}`);
console.log(withRegion);

// 2. the headline of a card (the website's compact file), with its period and unit
const cpi = await fetch("https://gastat-data-monitor-web.vercel.app/data/reports/cpi.json").then(r => r.json());
console.log(cpi.headline.label, cpi.headline.value, cpi.headline.unit, cpi.headline.period);
```

The series files are Parquet (zstd). In JavaScript read them with a Parquet library that supports zstd (for example `hyparquet` with `hyparquet-compressors`); this project does not test that route, so for numbers in JavaScript the card files above are the supported one.

## Sectors (round 10)

- `catalog/sectors.json`: the 23 sectors (ISIC Rev. 4 sections A to U, and mining split into crude oil and gas `B_oil` and other mining `B_other`), Arabic and English names, Arabic synonyms, one definition line with its source (UN ISIC Rev. 4 section note; the Arabic line is pending GASTAT's own guide text).
- `catalog/sector_map.json`: every row or column label of the stored tables, mapped to zero or more sectors with `match_type` (`exact`, `sub_activity`, `part_of_broader_group`) and the `basis` rule; labels that are not a sector dimension, are aggregates or could not be resolved say so in `status`.
- `web/data/sectors/<id>.json` and `index.json`: the story page of each sector (eight sections; each sentence lists its source cells as `[dataset id, sheet, cell, period, value, role]`), built by `gastat/sector_story.py` inside `webdata.py`.
- `catalog/sector_workbooks/<id>.xlsx`: one workbook per sector (a sheet per section, «المصادر», «غير متوفر»).
- `docs/sector_coverage.xlsx` and `docs/sector_review.xlsx`: coverage per sector and section, and the labels not resolved with confidence (written by `gastat/sector_build.py`).

## Economic activities, round 11 (accuracy and readability)

- **Pages.** `web/data/sectors/<id>.json` (23 pages, the home control is «الأنشطة الاقتصادية»): `short_ar` is the page title, `name_ar` the official name used in the definition line, `coverage` the indicator «متوفر N من 7 أقسام», `opening` the three headline numbers, and every sentence of a parent page that comes from a sub-activity carries `group` / `group_id`. Every chart carries `span` (first to last period).
- **Rules, in `gastat/sector_rules.py` and tested in `tests/test_sectors.py`.** (1) A label wider than an activity stands for it only when the group contains the activity; every decision is in `catalog/broader_audit.json` (kept or removed, with the reason). (2) A parent figure that the source states belongs to one child (the industrial production index of mining is division 06) is never shown on the other child. (3) A wider group or a figure from a non-ISIC classification says so inside its sentence. (4) Every series is the longest the stored tables hold: fragments of one table and the same series in another table are joined only when the periods they share carry exactly the same values; each point keeps its own table and cell. (5) A non-zero value is never printed as zero. (6) No causal word in a template. (7) Rank, share and growth are exact (GASTAT's own total; mixed groups are not ranked; no averages).
- **Unmapped labels.** Every real run rebuilds `catalog/sector_map.json`; labels it cannot place go to `docs/sector_review.xlsx` and, when new, to `catalog/sector_run_report.json` (the collector adds them to its run report).
- **Register-based labour backfill.** `src/backfill_rbl.py` (run once, `--apply`) added the editions Q4 2024 to Q3 2025 to sheets 3-8, 3-9, 3-10 (the Q1 to Q3 2024 editions have no Excel file on GASTAT's site).
