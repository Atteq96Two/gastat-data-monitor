# Phase C: four more reports (plan, 2026-12-04)

Approved by the owner on 2026-12-04 ("ابدأ المرحلة C"). The earlier condition was one week of clean automated runs on the new code: the scheduled `collect` runs since the Round 3A push (2026-12-03) are all green (6 runs); the scheduled `health` runs fail as before (known, legitimate). The owner's approval stands; this note records the state.

## The four families (registry `phase2`) and what each Excel holds

| Family | Editions in the registry | Files | Shape |
|---|---|---|---|
| International Trade in Services (quarterly) | Q4 2025, Q1 2026, Q2 2026 (+ the annual 2025 edition, a separate annual series) | xlsx + pdf | 3 sheets (exports, imports, balance by service type), 27 quarters per sheet: the latest edition holds the whole history |
| Wholesale and Retail Trade (quarterly) | Q4 2025, Q1, Q2, Q3 2026 | xlsx + pdf | 8 numbered sheets (revenue index and growth), titles in the index sheet |
| Register-based Labour Market (quarterly) | Q4 2025, Q1, Q2 2026 | xlsx only (no PDF) | ~20 sheets (insured employees, Ministry of Human Resources records, by sector, nationality, age, region), 30 to 34 columns each |
| Umrah (quarterly) | Q3 2025, Q4 2025, Q1, Q2 2026 | xlsx + pdf | ~45 sheets per edition (inside and outside pilgrims, Madinah visitors), one quarter per edition: history needs every edition |

## Batches (one family each; each ends with screenshots and a summary, as in the earlier rounds)

1. **C1: Trade in Services** (simplest: a time-series sheet). Scope entry, ingest, validate against the Excel, spec, card in the Trade group, release test against the PDF, Excel export, live check.
2. **C2: Wholesale and Retail Trade** (8 sheets; PDF bulletin to mirror).
3. **C3: Register-based Labour** (largest by sheets; no PDF, so levels 1 and 2 mirror the Excel's own summary sheet).
4. **C4: Umrah** (all four editions must be read; most sheets).

## Risks to watch
- Each scope entry makes the scheduled collector pick the family up on the next hourly run, including layouts it has never seen (they go to quarantine, never to the site). Every batch is built and checked locally before it is pushed.
- Cards go from 13 to 17: the home page layout, the card counts in tests and the "13 core reports" wording in the docs change together.
- The release test needs a PDF per card; Register-based Labour has none, so its check is against the Excel summary sheet.

## C2: Wholesale and Retail Trade (built locally 2026-12-06, not pushed)
- Scope: `wrt` added to CORE (group trade, quarterly, ingest latest; dataset prefix `wholesale-retail-trade`); the Phase 2 regex for it is gone.
- Workbook: 8 sheets per edition. Sheets 1 to 4 are snapshots (three quarters of index values, the annual and quarterly rate of change as fractions, the weights) for operating revenues, employee compensation, e-commerce sales and automobile sales; sheets 5 to 8 are the same indices as quarterly series from 2023-Q1. The footnote says 2025 data were revised: the newest edition's figures win (6 values revised on ingest).
- Recipes: 24 layout fingerprints (the row count changes with every edition) reviewed: `header_fill_right` (year row over quarter columns), index columns typed as index, rates as fractions. All four editions ingest with 8 of 8 tables passing; `gastat/verify.py`: 349,060 values checked, 0 different.
- Card (levels 1 and 2 mirror the bulletin; four figures in its order): Figure 1 operating revenues index by activity (three quarters side by side with values), Figure 2 annual change of the employee compensation index, Figure 3 e-commerce sales index, Figure 4 automobile sales index by quarter. Details: the quarterly series since 2023 with the comparison rule for Figures 1 to 3. Headline: general operating revenues index +4.0% on the year, +3.4% on the quarter (both asserted against the bulletin).
- Test: `tests/test_pdf.py` checks the headline, the arrow, every label of Figures 1 to 3 (23 figures). Figure 4 prints no values in the bulletin, so it is checked against the Excel by `verify.py` only.

## C3: Register-based Labour Market (built locally 2026-12-07, not pushed)
- Scope: `rbl` in CORE (group labour, quarterly; dataset prefix `register-labour-market`). Three editions (Q4 2025, Q1 and Q2 2026), xlsx only, 21 sheets each: 2-2 and 2-3 (registered workers by system and by sector), 3-1 (insured subscribers, quarterly since 2017-Q1) and snapshots by sector, age, region, occupation, activity and their cross tables (3-2 to 3-10), civil service (4-2 to 4-4), new subscribers (5-2 to 5-4), those who stopped (6-2), non-Saudi domestic workers (7-2).
- Engine changes: `period_publication` recipe key (a snapshot table takes the edition's own quarter, taken from the English title when the registry holds only the year; the sheet titles carry the year apart from the quarter and 3-1's is stale); a footnote star after a row-quarter label ("الربع الاول 2023**") no longer hides that quarter (Q1 2023 was lost before this fix); in `reportdata.load`, columns that differ only by a numeric code (age groups) keep it in their name, for this family only.
- 18 layout recipes reviewed; all three editions ingest 20 of 20 data tables (one decoration block held); `gastat/verify.py`: 356,149 values, 0 different.
- Card: headline = insured subscribers (13.99 million, +0.3% on the quarter, derived from table 3-1); chart 1 the 3-1 series with nine selectable lines (nationality by gender, comparison rule); chart 2 registered by system (2-2), chart 3 registered by sector (2-3), both with a nationality/gender picker; the details hold every other table as a picker chart. Values are exact persons (no rounding).
- Test: no bulletin PDF exists, so `tests/test_rbl.py` compares 155 figures with the workbook's own cells (headline and arrow, all nine columns of the latest quarter and every quarter count of 3-1, every cell of 2-2 and 2-3, and the sum of every breakdown against the sheet's total row). The glossary quotes come from the workbook's introduction sheet and are checked against it (`xlsx:` key).
- GASTAT's own caveat is on the card: administrative records are not used to measure unemployment, employment or participation (that is the Labour Force Survey card).

## C4: Umrah (built locally 2026-12-07, not pushed)
- Scope: `umrah` in CORE (group tourism, quarterly; dataset prefix `umrah-statistics`); the Phase 2 regex for it is gone, so the only Phase 2 family left is the annual Trade in Services. Four editions (Q3 2025, Q4 2025, Q1 and Q2 2026), xlsx and pdf; every edition holds ONE quarter, so history is the four editions side by side (the months of a quarter are in column or row labels, the period is the edition's quarter).
- Workbook: 28 to 31 data sheets per edition (1.x pilgrims from inside and outside, 2.x Madinah visitors; 0.0 key indicators from Q1 2026; 2.15 and 2.16 only in Q2 2026). The sheets change between editions: 2.12 and 2.13 hold counts in Q3 and Q4 2025 and shares in Q1 and Q2 2026, 1.12 in Q4 holds a count and a share column. Recipes can now scope `measure_overrides` and `col_overrides` to one edition with `publication_id`.
- 21 layout recipes reviewed; all four editions ingest every data table (1.9, 2.8, 2.9, 2.10 each carry a stray block of hidden zeros, skipped as decoration; coverage of numeric cells checked per sheet). `gastat/verify.py`: 362,488 values, 0 different.
- Card (levels 1 and 2 mirror the bulletin, Figures 1 to 4): donut of foreign pilgrims by gender with a quarter picker, ports bars, internal pilgrims by gender and nationality (quarters side by side), Madinah visitors by gender and type; details hold months, ages, regions, trip type, number of times, who pays, ports and accommodation of Madinah visitors, Rawdah and Salam corridor visitors, worshippers in the two mosques (the last two tables exist from Q2 2026 only).
- Known deviation: the bulletin's Figure 4 prints 1.3 and 0.7 (internal visitors) and 0.9 (foreign females), which contradict its own text (61.4% male of 1,432,406; 52.8% male of 2,069,443) and table 2.1; the card shows the workbook values and says so in a note. `tests/test_pdf.py` asserts the bulletin text counts and that the stale labels are still printed.
- Engine fixes: `bars` charts took the period label from the last series iterated, not the latest period (a series ending earlier mislabelled the chart); donut groups may omit the "rest" slice when the named items are the whole total.

## C5: International Trade in Services, annual (built locally 2026-12-07, not pushed)
- Scope: `tisa` in CORE (group trade, annual; dataset prefix `international-trade-in-services-annual`, separate from the quarterly `tis`); the Phase 2 list is now empty. One edition so far (2025, released 2026-10-29): three sheets (exports, imports, trade balance), 12 service categories with sub-rows, years 2023 to 2025 as columns, millions of SAR; the bulletin is one page with four figures.
- Engine fix: a year typed as text ('2024') beside a numeric 2025 in the same header row was not read as the column's year (two of three columns took the edition's year); it is now. A dry run of `reingest.py` before and after the change lists the same datasets (the pre-existing differences are superseded editions of other families), so no stored data changed.
- 1 layout recipe reviewed (unit SAR); `gastat/verify.py` run after ingest; all three tables pass.
- Card (levels 1 and 2 mirror the bulletin): headline exports 251.7 bn SAR, +6.9% on 2024 (both asserted against the bulletin); Figure 1 donuts of export and import shares by category with a year picker; Figure 2 exports and imports 2023 to 2025; Figures 3 and 4 exports and imports by category; details: trade balance, travel and transport breakdowns.
- Test: `tests/test_pdf.py` finds all 40 figures; the six Figure 1 donut labels are drawn as paths in the PDF, so they were read from the rendered page and listed as visual exceptions.
