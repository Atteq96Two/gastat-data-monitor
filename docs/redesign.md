# Redesign: report specs and one-page front end (Phase A)

## What changed
- **Scope:** an explicit allow-list of core reports (13 at the redesign, 17 since Phase C) in `gastat/scope.py` (wholesale prices and non-oil trade are details, never cards). Annual and biennial reports are `out_of_scope`; the four planned for phase 2 are `phase2`.
- **Report specs:** `report_specs/<report>.yaml` names every series a report shows (headline, level 1, 2, 3, description, press release value). The engine never decides the presentation. A selector that does not resolve to exactly one series stops the build.
- **Headline check against the press release:** the build fails if a headline differs from the value printed in GASTAT's own press release for that edition (`press_release_value`).
- **Front end:** one page, six theme groups, cards with three elements, report opened in place. No top navigation, no insight sentences, no red or green. Data files load lazily when a report opens (`web/data/home.json`, `web/data/reports/<id>.json`).
- **Bundle:** `web/` is 0.1 MB (it was 39 MB). Series files for programs live in `catalog/series/` as compressed Parquet (not served by the site).

## Fixes found while checking the numbers
- Fingerprints now treat `أكتوبر2026م` and `يناير 2026` as the same layout, so a monthly report no longer looks like a new layout every month (recipes migrated).
- Dataset ids are stable per report (`scope.py` prefix); sheet names carrying a quarter or year (for example `Q3_2026`) no longer change the id.
- Average Prices: month columns now carry their month (2025-01 to 2026-10), price columns are SAR (they were labelled percent), change columns record the base month.
- Industrial Production summary tables: change columns hold fractions; they were shown as 0.1 instead of 10.9%.
- Wholesale Price Index summary tables: year-over-year columns had no base period.

## Open items
- PPI headline: the press release says 6.6% (index without the oil-inclusive total). The oil-inclusive total (21.5%) is shown in level 2.
- November 2025 is missing from the Average Prices series (no edition in the register); the chart line skips it.
- `catalog/series/*.json` (about 43 MB) duplicates the Parquet data for the News Tracker. Decision needed: read Parquet instead and stop committing the JSON.

## Phase B (2026-11-19): the remaining seven core reports

All core reports have a card (17 since Phase C). Headlines are checked against the GASTAT press release at build time (a mismatch stops the build).

| Report | Headline | Value | Change shown |
|---|---|---|---|
| GDP and National Accounts (Q2 2026) | real GDP growth, year on year | -4.7% | points vs previous quarter |
| Foreign direct investment (Q2 2026) | net flows | 19.1 bn SAR | -19.5% on the same quarter last year (press release) |
| International trade in goods (Aug 2026) | goods exports | 87.2 bn SAR | -11.5% year on year (published) |
| Labor market statistics (Q2 2026) | unemployment, total population | 3.0% | points vs previous quarter (Saudis 6.5% in level 2) |
| Real estate price index (Q3 2026) | general index (2023=100) | 105.1 | +1.2% year on year (published) |
| Consumer confidence (Q2 2026) | general index | 110.0 | -3.1% vs previous month (derived) |
| Tourism establishments (Q2 2026) | hotel room occupancy | 51.0% | -2.2 points vs Q2 2025 (as in the press release) |

Extractor additions (all recipe-driven, so existing recipes and fingerprints are unchanged):
`col_overrides` (explicit column definitions), `col_label_overrides` (retype columns by header text), `header_fill_right`,
`extra_header_rows`, `month_in_text`, `row_period_labels` ("الربع الأول 2021" as a row label), quarter rows inside a year (Q1..Q4),
provisional years (`*2026`, `2026*`), recipe status `held` (a table the owner chose to leave out: no alert, not published).
Non-oil trade now has its own dataset prefix (`non-oil-trade_*`) so its sheet numbers cannot collide with the main release.

Left out on purpose (status `held`, reasons in each recipe's notes): trade sheets 9, 10, 11, 12.x, 13.x, Sheet1; tourism daily-price
tables (no unit written) and employee-change tables (count read as a rate); labour summary table 1 and 2-10; the GDP menu sheet.
Tourism and labour quarterly tables that share a layout with a held table are also held (a recipe is per layout).

## Round 2, batch 1 (2026-11-26): global rules, bug fixes, Prices and Inflation

- **Parquet series.** `catalog/series/*.json` (48 MB) replaced by one compressed Parquet file per table (4.8 MB, `gastat/seriesio.py`). `catalog/` 51 MB -> 7.6 MB. The site never loaded these files (it serves only `web/data`, 0.57 MB now).
- **Fixes.** Base-year headers (`2023=100`) no longer leak into column names (extractor strips them from column labels; CPI, PPI and WPI re-ingested; 0 leaks left in any table). Lines never mix annual and monthly periods (pick requires a period type; a test checks every series).
- **Schema 2 reports** (`schema: 2` in the spec; `gastat/reportv2.py`): level 1 is one chart, level 2 at most three, level 3 tabs opened on demand; every chart has a "why this chart" caption; explanations are quoted from GASTAT methodology with a link (`report_specs/_glossary.yaml`); weights are shown next to items; selectable lines (at most six shown at once); full history, no truncation.
- **Cards rebuilt:** CPI, PPI, Real Estate Price Index, Average Prices, each with the sourced section "how this report differs from the other three" (`report_specs/_differs.yaml`).
- **Average Prices coverage.** GASTAT's basket is 170 items in ten divisions (no rent, electricity or fuels); the card shows all 168 items the file carries for October 2026 under the CPI spending divisions. The placement of GASTAT's groups under those divisions is ours and is labelled as such.

## Round 2, batch 3 (2026-11-30): Trade and Foreign Investment

- **FDI.** One chart with inflows, outflows and net flows (net = inflows minus outflows, GASTAT's own definition). The earlier outflows chart was wrong because the extractor took the inflows row for a header; fixed (recipe `header_fill_right` instead of `extra_header_rows`).
- **Trade.** Level 1 exports, imports and balance (sheet 1.1). Level 2: oil / non-oil national exports and re-exports (1.2), net trade with the ten largest partners (sheet 4, computed as exports minus imports), non-oil exports to imports ratio (8). Level 3 tabs: HS sections (2), country groups (3), countries (4), transport mode and ports (5), countries by section (6.1/6.2), SITC (7.1), nature and end use (7.4), high technology (7.5), food (7.8), quantities in thousand tonnes (10), export quantity and price indices (12.2, 12.1). Skipped as asked: 9, 11, 7.3, 7.6, 7.7, and the 13.x import indices (ingested, not shown).
- **Backfill.** Sheet 6.1/6.2 now has 11 monthly periods (Nov 2025 to Sep 2026): the 9 earlier editions released in 2026 contribute only these two sheets (`only_sheets` on the publication); ingestion now runs oldest edition first so the newest numbers win.
- **Extractor.** `matrix` reader for month-by-item sheets (12.x, 13.x), `unknown_as`, quantities in thousand tonnes via `col_overrides`.
- **Sources.** `_glossary.yaml` gained FDI and trade entries quoted from GASTAT's methodology; the price and quantity indices are not defined by GASTAT and the page says so.
- **Revisions log.** Backfilling editions produced real edition-to-edition revisions of past months: 29,170 rows (9.0 MB) after removing duplicates. Moved to Parquet on 2026-11-30 (`registry/revisions.parquet`, 0.36 MB, identical rows).

## Round 2, batch 4 (2026-11-30): Labour, Confidence, Tourism

- **Labour.** Level 1 Saudi unemployment (quarterly from 2021). Level 2: Saudi vs non-Saudi, Saudi unemployment by region, and by age category with GASTAT's own labels (youth 15-24, prime working age 25-54, working age 15+). Level 3 tabs: unemployment duration (total only, sheet 2.8: 18 quarters from 2022), education level and field of study (2.3), employment-to-population ratio and participation. No gender breakdowns. The "no educational certificate" bar was left out, as the brief says no certificates.
- **Extractor fix.** A stray number in another label column hid the quarter of one row of sheet 2.8 (Q4 2024); fixed in the `row_period_labels` reader.
- **Business and consumer confidence.** General index and sectors; the consumer card is now "مؤشر ثقة المستهلك" everywhere. Explanations are quoted from GASTAT's business confidence methodology and from the consumer confidence release (GASTAT has no separate methodology report for it).
- **Tourism.** Level 1 licensed facilities (hotels, serviced apartments, total), level 2 occupancy and total employees. No level 3: the region tables hold a single quarter, so there is no series to draw (see docs/riyadh_hotels_feasibility.md).
- **Not defined by GASTAT (said on the page):** the age category ranges, the unemployment duration categories, how the business confidence index is computed (formula).

## Round 3A: the four price cards mirror GASTAT's bulletins (2026-12-03)
Brief: docs/round3a_prices.md. CPI, PPI, REI and Average Prices are `schema: 3` specs: the charts follow the PDF bulletin in order, each chart may hold `details` (tabs on demand, button "تفاصيل", never labelled "level") with what the Excel adds.
- Headline arrows are GASTAT's measure: CPI and PPI show the annual rate with the monthly change as the arrow (`change.mode: rate_series`); REI shows the annual change with the quarterly change as the arrow. Each is asserted against the bulletin text in the spec.
- Rebased comparison charts (CPI regions, REI regions): rebased to 100 at a start period the reader picks, labelled as not GASTAT's figure, tooltip shows official and rebased value, warning when the visible period crosses a methodology break (CPI Aug 2025, REI Q3 2024; both stated in the bulletins' methodology section).
- CPI contributions to annual inflation are derived (GASTAT publishes the chart, not the method): weight times price rise since the year-ago month, relative to the link month (Aug 2025), scaled so the parts add to the published annual rate; only months whose year-ago month is inside the current methodology (from Aug 2026). The five PDF groups (housing 0.7, transport 0.3, food 0.2, personal care 0.1, others 0.4, total 1.7) all agree.
- Average Prices: no headline; picker by division, then items (up to 6 lines, SAR, from Jan 2025). The December 2025 edition was ingested (sheet 1 only) to fill November 2025. A change of unit between two months breaks the line (one case so far: liquid dish soap, 800 ml to 1 L in July 2026; "m3" vs "m³" spellings are the same unit). Card face: latest month and the number of items (169; the owner's example said 675, the file has 169 items in sheet 1).
- Found while checking against the PDF: a name can head two columns of one sheet (division "المعلومات والاتصالات" and the group below it); the later column was silently plotted. `reportdata.select` now takes the first (parent) column. No other report changed.
- `tests/test_pdf.py` (release test): every figure at the top of the four cards must be printed in the same edition's PDF (CPI 36, PPI 25, REI 23, Average Prices 507 figures). Needs pdftotext; skips loudly without it.

## Round 3B: finish Prices and Inflation (2026-12-03)
Brief: docs/round3b_prices.md.
- Every time-series chart has period buttons (1 year, 2 years, 5 years, All; quarterly 4, 8, 20 quarters). Charts of month-on-month or quarter-on-quarter change open on 2 years, the rest on 5. Rebased charts take their first visible period from the buttons and say "مقارنة: 100 = <period>", warn when the view crosses a methodology break, and list what rose and fell over the view.
- All line charts use monotone cubic curves (Fritsch-Carlson), so a curve never overshoots a data point; tooltips keep exact values.
- Average Prices: one product = SAR line; two or more = rebased to 100 at the first visible month (tooltip shows both); "تنزيل Excel" writes a real .xlsx in the browser (no library): the prices on screen and, for two or more products, a second sheet with the rebased values; right-to-left, Arabic headers, units included.
- CPI: the division/groups/items view is a set of collapsible sections by division (year on year under the annual section; month on month under the monthly one, which also gets the month picker and region by division as month-on-month). Contributions: a comparison tab. GASTAT's methodology starts in Aug 2025, so a contribution needs a year-ago month inside it: the same month last year is therefore available only from Aug 2027; until then the tab compares the latest month with the first computable month (Aug 2026) and says so.
- PPI: the manufacturing-activities-over-time chart moved into the details of the manufacturing activities chart. The visible charts still differ from the PDF in one way: the annual change by main section is shown (the PDF shows their index levels, figure 2); say if that chart should be replaced by the PDF's.
- REI: the general index is strong, its three sectors muted; the details of the first chart open on rebased views of sectors, property types and regions (with the Q3 2024 break warning), followed by the official levels.

## Round 4: growth and output (2026-12-04)
- GDP Flash, GDP and National Accounts, Industrial Production rebuilt to mirror the PDF bulletins (brief: docs/round4_growth.md). New chart kinds: `gbars` (grouped bars per period, GDP in the strong neutral colour), `contrib_bars` (components muted, GDP total last, build fails if they do not add to the total within 0.15 pp), `bars_pair`, `panels` (index above, year-on-year bars below, one time axis), `table_months`, and `ipi` (computed IPI views).
- IPI needed no edition backfill: the time-series sheet already holds every month since January 2023. ISIC4 manufacturing (which includes refining) is the fixed-weight average of the sheet's refining and rest-of-manufacturing rows; it reproduces the published ISIC4 index to 4 decimals (tests/test_round4.py).
- Known GASTAT inconsistency: some non-oil labels in the September IPI bulletin's Figure 4 differ by up to 0.3 from the same edition's sheet; the page shows the sheet and says so.
- Tests: tests/test_pdf.py now covers the three cards (figures against the bulletin text), tests/test_round4.py covers sums, IPI derivation vs published, the deflator identity and glossary quotes against the bulletins.

## Excel export on every chart and table (2026-12-04)
- A "تنزيل Excel" button under every chart and table (also inside "تفاصيل") and "تنزيل البطاقة كاملة" in each card's head. The .xlsx writer and the data model of every chart kind live in `web/export.js`, fetched on the first click only (app.js shrank by 6.5 KB; export.js is 18 KB, 6 KB gzipped).
- Each file holds ALL periods the data has, only the user's current selections (chosen lines, month, section, product, real or current prices tab), a second sheet with rebased values and the stated base period when the view is rebased, and an info block (title, unit, scale, GASTAT publication and sheet, file link, release date, notes). Snapshot charts (bars, pair bars, IPI tables) carry their history in the report JSON (`history`); the CPI region-by-division table and the sections tree fetch their history on demand (`cpi.treehistory.json`, `cpi.regionshistory.json`): index and published change for the 236 group and division rows (sheets 5.1 to 5.3), and the general index by region (4.3). GASTAT lists the division detail by region and the deeper items for the latest month only, and the sheets say so.
- Names: `<report>-<chart>-<latest period>.xlsx` in ASCII; the chart slug is built in `reportv2.assign_slugs`.
- tests/test_export.py drives headless Chrome through every card (all rendered charts, tabs and tables, plus the card workbook), opens each download with openpyxl and compares it with the chart data. `GASTAT_URL=https://... python tests/test_export.py` runs it against the live site.

## Industrial Production main chart and the validation re-run (2026-12-04)
- IPI Figure 1 card: opens on the latest 13 months (Sep 2025 to Sep 2026); buttons سنة (13), سنتان (24), الكل. The shared axis starts at the first month with a year-on-year value (January 2024 in "الكل"). Straight segments with a dot per month; value labels on the latest, lowest and highest point; neutral bars with a value on every bar in the 13-month view and the latest bar darker. The notes, method line and the August marker live in a collapsible "ملاحظات".
- Site-wide: a period button whose window is the whole history is hidden (same as "الكل"). Volatile monthly series (all IPI line charts, all trade lines) are never smoothed (`straight: true`); CPI, confidence and real estate keep the monotone curve.
- Validation re-run on all 43 processed publications (710 tables): passing 279 before the dotted-codes totals rule, 288 after. The only changes are the nine Trade in Services tables (three editions x three sheets), review to pass. No table went from pass to anything else.
