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
