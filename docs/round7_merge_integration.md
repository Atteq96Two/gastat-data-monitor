# Round 7 (2026-12-08): annual services card merged, INTEGRATION.md updated, two checks

## 0. Annual Trade in Services card removed
- The card "التجارة الدولية في الخدمات (سنوي)" is gone (spec, JSON, tests, slug). `tisa` moved from CORE to DETAIL in `gastat/scope.py` (parent `tis`): the annual 2025 workbook is still ingested, only to feed two details of the quarterly card, on its first chart: the services trade balance (GASTAT's own published balance; `tests/test_web.py` asserts it equals exports minus imports in every quarter shown) and travel and transport in detail for exports and imports, titled "تفصيل سنوي من التقرير السنوي، آخر سنة: 2025" (the test fails when a newer annual edition arrives, so the label gets updated).
- Cards: 17, not 16 (the 13 original families plus Trade in Services, Wholesale and Retail Trade, Register-based Labour Market and Umrah, counted once each). INTEGRATION.md says 17.

## 1. INTEGRATION.md
Rewritten for the current state (17 cards, schema 3 layout, per-family coverage table with the 2026 backfills, computed and rebased values that must never be quoted as GASTAT figures, the stored-unit warning for millions, examples 1 to 4 re-run). Also corrected two stale texts in code: the catalog `coverage` string (still said "Pilot: releases from 2026-11-01") and the checker's "no indicator" reason. Examples run as documented; the checker's 17 checks pass.

## 2. Business Confidence Figures 1 to 3
Rendered the October 2026 bulletin page: GASTAT draws the three sector figures as COLUMN charts (13 months, y axis 50 to 70, value above each column). The card already matches (columns, axis from 50).

## 3. Consumer Confidence history before January 2025 (not done; report only)
- The GASTAT publications list holds one earlier edition: "Consumer Confidence Index 2025" (id 10330545, published 2025-12-31), an annual workbook (155,952 bytes, one PDF of 174,819 bytes). Its sheet "Time serise" carries the monthly general index and the economic situation index from January 2023 to December 2025 (36 months), plus a 2025 table; the Q1 and Q2 2026 workbooks we ingest start in January 2025.
- Effort: small. Register it as a seed edition (the family regex needs the annual frequency, or an `only_sheets`-style backfill of the time-series sheet), review one or two new layouts (years over month numbers), re-run `verify.py`, extend the card's longest-history detail to January 2023 and drop the "series starts January 2025" note. The 2025 values checked (January to April 2025: 111.6, 114.11, 114.57, 111.84) equal the stored series; where any month differs, the newest edition wins and the change is logged as a revision.
- Limit: the publications list returned nothing before December 2025 for any family in 2024-2025 (the API is sparse there), so nothing older than this workbook can be assumed to exist.
