# Round 3B: finish Prices and Inflation

(Owner's brief, saved 2026-12-03. Build, then verify each item on the live page and stop with screenshots of the four price cards.)

## Site-wide
1. Period buttons on every time-series chart: 1 year, 2 years, 5 years, All. Default: 2 years for month-on-month change charts, 5 years for all others. Quarterly charts: 1 year = 4 quarters, 2 years = 8, 5 years = 20. Rebased charts recalculate from the first visible period when the period changes.
2. Smooth lines on all line charts using monotone interpolation (curveMonotoneX or equivalent), so the curve never overshoots the real data points. Tooltips keep exact values.

## Average Prices
3. Export to Excel: a button that downloads a real .xlsx (not CSV) of what is on screen: the selected products, their monthly SAR prices, and the rebased values when two or more are selected. Arabic headers, product names and units included.
4. Comparison: one product selected = SAR price line. Two or more = all lines rebased to 100 at the first visible month (default January 2025), with a clear label "مقارنة: 100 = يناير 2025" (it updates with the period). Tooltip shows the rebased value and the SAR price. Keep it visually simple.

## CPI
5. "Division, groups and items" (under the annual chart): group items by division as collapsible sections instead of one long list; show year-on-year change only here.
6. Under the monthly change chart's details, mirror the annual section: pick a month; division, groups and items (collapsible by division) with month-on-month change; region by division with month-on-month change.
7. Region by division: move it from the annual section to the monthly section as month-on-month change; remove the year-on-year version.
8. Contributions: in the details, show the latest month next to the same month last year (both within the current methodology from Aug 2025).

## PPI
9. Levels 1 and 2 exactly as in GASTAT's PDF. Move "التغير السنوي لأنشطة الصناعة التحويلية عبر الزمن" from the visible charts into the details of the manufacturing activities chart. Oil vs non-oil stays in the details (it is not in the PDF).

## Real Estate
10. General index chart: general index in a strong colour; residential, commercial and agricultural in muted colours.
11. In the details of the first chart: a rebased view (100 at the first visible quarter) for sectors, property types and regions, with the period buttons, showing what rose and what fell over that period. Show the methodology-break warning when the period crosses Q3 2024.
