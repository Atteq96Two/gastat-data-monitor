# Round 4: Growth and Output, mirroring GASTAT's PDF bulletins

(Owner's brief, saved 2026-12-04. Same principles as the price cards: levels 1 and 2 follow the PDF of each report exactly (same charts, measures, order); everything else goes in "تفاصيل" under the relevant chart; no "Level" words on the page; period buttons; monotone curves; GASTAT-sourced term explanations; every level 1-2 figure checked against the PDF in the release test. Give a usage estimate, build, verify on the LIVE URL (not only locally), and stop with screenshots of the three cards.)

## Shared styling rule for growth charts
When a chart shows GDP with its components (oil, non-oil, government activities, net taxes), draw GDP as the main line or bar in a strong neutral colour and the components in muted colours, so GDP stays the focus.

## GDP Flash Estimates (Q3 2026 PDF)
1. Year-on-year real growth by activity: GDP (strong) with oil, non-oil, government (muted).
2. Seasonally adjusted quarter-on-quarter growth, same styling.
3. Contributions to growth (year on year and quarter on quarter): components muted, plus a GDP total bar/point at the end. The components must sum to GDP growth within rounding; check against the PDF (oil -4.7 pp, non-oil +1.1, government -0.4, taxes +0.1 = -3.8).
4. Term explanations from the PDF's methodology section, opened by clicking the term: oil activities, non-oil activities, government activities, net taxes on products, seasonal adjustment.

## GDP and National Accounts (Q2 2026 PDF)
Visible, as in the PDF:
5. Real GDP growth year on year and quarter on quarter (seasonally adjusted).
6. Contributions to real GDP growth, with a GDP total at the end (same styling and sum check).
7. Real growth by type of economic activity (all ~13 activities in the PDF: community/social services, finance and insurance, agriculture, real estate, mining, transport and storage, government, manufacturing, construction, electricity/gas/water, trade/restaurants/hotels, oil refining, crude oil and natural gas), year on year and quarter on quarter.
8. Real growth by expenditure component (private consumption, government consumption, gross fixed capital formation, exports, imports), year on year and quarter on quarter.
In details:
9. Under chart 5: real growth since 2011 for GDP, oil, non-oil and government activities (GDP strong, others muted).
10. Under chart 7: activity comparison rebased to 100 at the first visible quarter, with period buttons. Default on REAL (chain-linked, constant price) levels, because they measure actual output growth; a toggle switches to current prices. Explain both in one line each: current prices include price changes (oil prices move oil activity), real prices measure volume only. Include sub-activities at current prices.
11. Under chart 8: detailed expenditure (government and non-government gross fixed capital formation, change in inventories, exports, imports) at current and real prices.
12. Implicit deflators with a plain explanation: current divided by real; the share of change that comes from prices.
13. Excel export on the comparison charts: official values (current or real, as selected) and the rebased values.

## Industrial Production Index (September 2026 PDF)
Visible, as in the PDF:
14. General index with its year-on-year growth: two stacked panels on one time axis (index line on top, year-on-year bars below), not a dual-axis chart.
15. Table of the four ISIC sections (mining and quarrying; manufacturing; electricity, gas, steam and AC; water, sewerage and waste) for the latest three months, with weights, year-on-year and month-on-month change.
16. Year-on-year growth of the four sections, latest month, as its own chart.
17. Oil vs non-oil activities index, as in the PDF.
18. Table of manufacturing sub-activities for the latest three months with year-on-year and month-on-month change.
In details:
19. Under chart 15: the four sections rebased to 100 at the first visible month, with a toggle back to the official index. Each edition holds only three months, so backfill all 2026 editions plus the November and December 2025 editions to build a monthly series (target month, previous month, same month last year). Show only the period buttons the data supports (likely 1 year and All); hide the others.
20. Under chart 17: oil vs non-oil monthly from the first monthly period (January 2023). Show 2021 and 2022 annual values separately; never on the same line as months.
