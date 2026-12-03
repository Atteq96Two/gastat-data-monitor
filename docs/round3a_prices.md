# Round 3A: Prices and Inflation, mirroring GASTAT's PDF bulletins

(Owner's brief, saved 2026-12-03. It replaces the price items of the earlier round 3 brief; GDP, trade and other sections wait. Give a usage estimate, then build. Stop with screenshots of the four cards.)

## Principles for the four price cards
1. Levels 1 and 2 follow GASTAT's PDF for that report: same charts, same measures, same order. Level 3 holds what is in the Excel but not in the PDF.
2. Do not show the words "Level 1/2/3" on the page. The page shows level 1 and 2 charts in order; under each chart, a "تفاصيل" control expands its level 3 content with selectors (month, region, product, property type) where relevant.
3. For price cards, change measures (year on year, month on month) are the main view, as in GASTAT's bulletins. This replaces the earlier "index levels, not change" rule for these four cards only.
4. Headline arrow = GASTAT's measure: month on month for monthly reports, year on year as published in the PDF headline.
5. Keep the "why this chart" captions and GASTAT-sourced explanations on every chart.
6. Rebasing rule for comparison charts (regions, property types, divisions, activities): rebase to 100 at the first visible period, recalculated when the user changes the period, labelled "معاد الأساس إلى 100 في بداية الفترة، ليس رقم الهيئة". Tooltip shows both the official and the rebased value. Headline and level 1 charts keep official values. If the visible period crosses a methodology break (CPI Aug 2025, REPI Q3 2024), show a warning on the chart.
7. Every figure shown at levels 1 and 2 must match the PDF of the same edition; add these checks to the release test.

## CPI (October 2026 PDF)
- Level 1: annual inflation of the general index over time (from 2014); monthly change of the general index over time.
- Level 2: divisions that rose and fell, latest month, year on year and month on month; contributions of each division to annual inflation in percentage points. Compute contributions from weights only within the current methodology (from Aug 2025), label "derived from GASTAT weights", and check against the PDF (housing 0.7, transport 0.3, food 0.2, personal care 0.1, others 0.4, total 1.7).
- Level 3 (under each chart): pick a month; pick a region (13 regions over time, rebased per rule 6); pick a division to see its groups and items, what rose and fell; index levels history; region by division snapshot.

## Average Prices of Goods and Services (October 2026 PDF)
- Remove: "how many items rose and fell" chart, "division trends during 2026" chart, and the year-on-year / month-on-month table.
- Main view: list of groups (food and beverages, housing, clothing, furniture, health, transport, recreation, restaurants, personal care, construction materials, and any other group in the file). Clicking a group opens its products; the user selects several products and sees their SAR prices as lines from January 2025 to the latest month, to compare (e.g. basmati rice vs Indian rice).
- History: build Jan to Oct 2025 from the "same month last year" column of the 2026 editions, November 2025 from the "previous month" column of the December 2025 edition, and December 2025 from that edition itself. Use the current values of each later edition where months overlap.
- If a product's unit or specification changes (GASTAT footnotes), break the line at that point; never join old and new units.
- Card face: no headline number (GASTAT publishes no overall index for this report). Show the latest month and the number of items, e.g. "أكتوبر 2026 · 675 سلعة وخدمة".

## PPI (September 2026 PDF)
- Level 1: year-on-year and month-on-month change of the general index over time.
- Level 2: the three main sections (manufacturing, electricity/gas/steam/AC, water/sewerage/waste) year on year and month on month, with weights (manufacturing 91.16%); manufacturing sub-activities, year-on-year change over time from the earliest period in the Excel, showing what rose and fell.
- Level 3: oil vs non-oil activities (Excel only, not in the PDF); index levels; Wholesale Price Index as its own sub-section.

## Real Estate Price Index (Q3 2026 PDF)
- Headline: year-on-year change of the general index (+1.2% in Q3 2026), with the quarter-on-quarter change (-1.2%) as a one-line note, as in the PDF.
- Level 1: general index and the three sectors over time (official 2023=100), with weights (residential 72.66%, commercial 25.4%, agricultural 1.94%).
- Level 2, as in the PDF: year-on-year change by sector; year-on-year change by residential type (residential land, apartments, floors, villas); year-on-year change by administrative region.
- Level 3: index levels by property type, including commercial types (commercial land, buildings, showrooms, shops) and agricultural land, with selectors for region and property type; regional trends rebased per rule 6.
