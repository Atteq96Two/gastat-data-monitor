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
