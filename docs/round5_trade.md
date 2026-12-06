# Round 5: Trade and Foreign Investment, mirroring GASTAT's PDF bulletins (brief, 2026-12-06)

Same principles as before: levels 1 and 2 match the PDF exactly (same charts, chart types, windows, data labels); everything else in "تفاصيل"; smooth lines; period buttons (hide any identical to "الكل"); comparison rule for multi-series level charts; Excel export on every chart; GASTAT-sourced explanations. Verify on the LIVE URL and stop with screenshots of the three cards.

## International Trade in Goods (September 2026 PDF)
1. Exports and imports, last 12 months (Sep 2025 to Sep 2026), columns with values. Details: longest history, smooth line, period buttons.
2. Combo: non-oil exports, imports and re-exports as columns + ratio non-oil exports / imports as a smooth line on its own axis, PDF window and labels. Details: same series over the longest history; the ratio as its own chart below.
3. Top non-oil export goods (latest month), donut: 5 main sections + "rest of sections". Details: same shares for other periods (year picker, 2022 to 2026 or every year available).
4. Top import goods (latest month), donut as in the PDF. Details: same year picker.
In details (from the PDF text, not charted): main trading partners (exports, imports, net), main customs ports for imports and non-oil exports. Keep the existing product-section and country-group views.

## Foreign Direct Investment (Q2 2026 PDF)
5. Net FDI flows. 6. Inflows. 7. Outflows: each a column chart over the PDF window (2025-Q1 to 2026-Q2) with values. Details: inflows, outflows, net over the longest history (from 2023-Q1) + GASTAT definitions (10% voting rights; outflows include dividends, loan repayments and exits) + the Q1 2026 revision note.

## International Trade in Services (Q2 2026 PDF)
8. Distribution of exports and imports by service category: two donuts side by side in one box. 9. Value of exports and imports (columns, PDF window, values). 10. Exports by category. 11. Imports by category. Details: longest history from the Excel for each, and any category/breakdown in the Excel the PDF does not show.

## What was built (2026-12-06) and where the bulletins differ from the brief
- New chart kinds: `donuts` (one or two donuts per box, period picker in the details), grouped columns with a value on every column (`labels`, fixed PDF `window`), columns plus a smooth line with labelled markers on the same axis (`line_series`), `top_shares` (the partners and ports the bulletin names in its text). All export to Excel (every period of every donut).
- Trade in Goods: Figures 1 to 4 in the bulletin's order. The PDF window is 13 months (Sep 2025 to Sep 2026), not 12. Figure 2 draws the ratio on the SAME 0-100 axis as the columns (the PDF has one axis), so it is drawn that way. Donut shares are computed from GASTAT's rows: the five named sections over non-oil exports (incl. re-exports) or over total imports; the rest is the remainder. The sections table starts in January 2025 in the workbook, so the picker holds 2025, 7 quarters and 21 months (no 2022 to 2024).
- Details of the Trade card: longest history lines (comparison rule), the ratio as its own chart, net trade with partners, the first three partners' shares and the customs ports from the bulletin text (checked against it), plus all the earlier tabs (sections, country groups, countries, ports, countries by section, SITC, nature, high tech, food, quantities, price indices).
- FDI: three column charts over the bulletin's six quarters with values; details: inflows, outflows and net from 2023-Q1 (comparison rule), definitions quoted from the bulletin, and its note that Q1 2026 data were updated.
- Trade in Services: the bulletin's donut categories are exports: travel, transport, communication/computer/information, other; imports: transport, travel, other business services, other (not "government services" as in the brief). Columns, then exports and imports by category (horizontal bars) as in Figures 3 and 4; the donuts also hold every quarter in the details. The 2025 quarters differ by up to about 0.5 billion from the bulletin chart (the workbook was updated after it; stated on the card).
- Tests: `tests/test_pdf.py` now checks the trade card (108 figures: every label of Figures 1 and 2, both donuts, the partners and ports named in the text), the FDI card (20) and the Trade in Services donuts; one vertically printed label (re-exports Sep 2025 = 13) is not extractable from the PDF text and was read from the rendered page.
