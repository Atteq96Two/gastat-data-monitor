# Round 6: Labour, Confidence and Tourism mirror their PDFs; FDI note

Same principles as rounds 3 to 5: levels 1 and 2 match the PDF exactly (same charts, types, windows, data labels, order); everything else in "تفاصيل"; smooth lines; period buttons (hide duplicates of "الكل"); comparison rule for multi-series level charts; Excel export on every chart and table; GASTAT-sourced explanations. These four cards still use the old level1/level2/level3 layout: move them to the new "charts" layout used by the other cards. Verify on the LIVE URL and stop with screenshots of the four cards.

## FDI
1. Add GASTAT's note that Q1 2026 data was updated, on the three charts.

## Labour Market Statistics (Q2 2026 PDF)
Visible, as in the PDF:
2. Table 1: key indicators of the labour market by quarter (unemployment rate, employment-to-population rate, labour force participation rate; Saudi, non-Saudi, total) for Q2 2025, Q1 2026, Q2 2026.
3. Figure 1: key indicators for Saudis by age group (15-24, 25-54, 55+): participation, employment-to-population, unemployment; Q1 2026 vs Q2 2026.
Details: everything the card shows today (Saudi unemployment since 2021, Saudi vs non-Saudi, regions, age bars, duration, education, field of study, employment-to-population and participation history).

## Business Confidence Index (October 2026 PDF)
Visible, as in the PDF:
4. Table 1: general index and monthly change (%), 13 months (Oct 2025 to Oct 2026), newest first.
5. Figures 1 to 3: industry, services and construction, each as its own line chart over the same 13 months, with values.
Details: longest history of the general index and the three sectors together, the 50 neutral line, and the methodology (0 to 100 scale, 50 neutral).

## Consumer Confidence Index (Q2 2026 PDF)
Visible, as in the PDF:
6. Figure 1: general consumer confidence index from January 2023 to the latest month, with the 100 neutral line. If the Excel starts in 2025, backfill earlier editions to reach January 2023.
7. Table: general index and economic situation index for the months of 2026.
8. Figure 2: economic situation index, latest three months, columns with values.
Details: longest history of both indices and the methodology (0 to 200 scale, 100 neutral, monthly phone survey).

## Tourism Establishments (Q2 2026 PDF)
Visible, as in the PDF, each over the PDF's five quarters (Q2 2025 to Q2 2026) with values:
9. Figure 1: room occupancy rate by facility type (hotels; serviced apartments and other).
10. Figure 2: number of licensed hospitality facilities by type, stacked with totals.
11. Figure 5: number of tourism establishments (thousands).
12. Figure 6: workers in tourism activities by nationality (Saudi, non-Saudi), stacked with totals.
13. Table 1: key indicators, Q2 2025 vs Q2 2026.
Details: longest history of each; licensed hotels and rooms by region.

## Owner's standing exclusions (keep unless I say otherwise)
No gender breakdowns in Labour (show totals only in Table 1 and Figure 1). No average daily room rate (PDF Figure 3) and no average length of stay (PDF Figure 4) in Tourism.

## Built 2026-12-08 (local, not pushed)
- New chart capabilities (front end, builder and Excel export): `table_series` (a bulletin table, series as rows and periods as columns, or the reverse with `transpose`; `group` heads blocks of rows), stacked columns with totals (`stack`), a fixed axis start (`ymin`, used only while every value stays at or above it), a neutral reference line on line charts (`ref_line`), and `gcat_q` (categories on the x axis, one series per quarter).
- FDI: GASTAT's note that Q1 2026 data was updated was already on all three charts; nothing to change (checked in the spec).
- Labour: Table 1 (three indicators by total, Saudi and non-Saudi, Q2 2025, Q1 2026, Q2 2026) and Figure 1 as three charts (15-24, 25-54, 55+; Q1 and Q2 2026). The Q1 2026 edition was ingested (seed) because the age sheets hold one quarter each; its 3 held tables are the earlier held ones. All earlier tables moved into details.
- Business confidence: Table 1 (13 months, newest first, index and monthly change) and Figures 1 to 3 over the same 13 months. The bulletin draws them as COLUMNS, so the card does too (the brief said line charts); the axis starts at 50 as in the bulletin. Details: longest history with the 50 neutral line.
- Consumer confidence: the bulletin's Figure 1 shows only April to June 2026 (not January 2023), so the card shows three columns; the table has the six months of 2026; Figure 2 is the economic situation index. The longest history is in details with the 100 line; the workbook series starts January 2025, and no older edition is in the registry to backfill from.
- Tourism: Figures 1, 2, 5, 6 and Table 1 over the five quarters Q2 2025 to Q2 2026; Figure 2 and 6 are stacked with totals; Figures 3 and 4 left out as instructed. Details: longest history per figure and hotels and rooms by region.
- Release test: `tests/test_pdf.py` now covers labour (47 figures), business confidence (67), consumer confidence (19) and tourism (56), with thousands separators read as one number; the three headline arrows computed by the card from two workbook periods (consumer confidence, tourism, Umrah) are not in the bulletins and are not compared.
