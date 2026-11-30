# Round 2: fixes to batch 1, then batches 2 to 4

(Owner's brief, saved on 2026-11-30 so it survives a new session. Batch 1 is done and published; this brief adds fixes to it and defines batches 2 to 4. The original batch 1 brief, with sections A to H, is summarised in docs/redesign.md.)

## Fixes to batch 1 (do first, small)
1. Real Estate headline: the card shows "▲ 1.20%" while the chart shows the latest quarter falling (about 106 to 105.1). State the comparison basis next to every headline arrow (e.g. "عن الربع نفسه من العام السابق" or "عن الربع السابق"), on every card. Use the same basis for the arrow and the comparison the reader sees first.
2. CPI regions by division bars (latest month): bars start at zero, so 102.6 and 108.9 look the same. Use a dot plot, or bars measured from the base value 100, so differences are visible.
3. Real Estate quarter labels read "21 ر1". Fix RTL date formatting to "ر1 2021" style, consistently across all quarterly charts.
4. Storage: data/ still holds about 75 MB of CSV next to 5 MB of Parquet. Make Parquet the only stored format for series. Keep CSV only where a downstream consumer (INTEGRATION.md, News Tracker) needs it, and say which. Report repo size before and after.
5. Optional, only if sourced: on the CPI inflation chart, mark the VAT changes (January 2018 to 5%, July 2020 to 15%) as small event markers with a source link. They explain the 2019 dip and the 2020 jump. Skip if no official source is available.

## Global rules (unchanged from batch 1, apply to all cards below)
- Max 3 levels: level 1 one chart answering the first question anyone asks; level 2 max 3 charts; level 3 unlimited tabs on demand.
- Index levels, not change series. Exceptions: card headline keeps the standard reading; GDP is read as growth.
- Longest history available; never mix annual and monthly periods on one line.
- "Why this chart" caption under every chart, as a question and answer.
- Explain unclear terms, sourced from GASTAT only.
- Show weights wherever the report publishes them.
- Neutral colours, no recommendations. Cross-check every headline against GASTAT's press release and every value against its source cell.
- Sheet numbers below are my reading: confirm each by its title.

## Batch 2: Growth and Output
1. GDP Flash: keep as is, read as growth.
2. GDP and National Accounts (largest file, keep it simple):
   - Level 1: real GDP growth over time.
   - Level 2: GDP by institutional sector at current prices (sheet 2.2: oil, non-oil, government, private, net taxes on products), quarterly from 2010, combined simply with contribution to growth (sheet 2.4); GDP by expenditure (sheet 1.7: household consumption, government consumption, gross fixed capital formation government and non-government, change in inventories, exports, imports), quarterly. Sheet 1.7 is among the most important in the project.
   - Level 3: GDP by economic activity with sub-activities (sheet 1.3) from 2010; implicit deflator (sheet 2.5) with a plain explanation of what it means.
   - Skip sheet 2.1 (use 2.2), change sheets, and sheets 2.7 onward unless clearly valuable.
3. Industrial Production:
   - Level 1: general index over time.
   - Level 2: main activities (sheet 3: oil activities through electricity, gas, steam and air conditioning), monthly from 2023, with weights (e.g. crude oil and natural gas extraction about 61%).
   - Level 3: sub-activities with weights.
   - Skip sheet 2 (changes) and the 2021 to 2022 annual periods.

## Batch 3: Trade and Foreign Investment
4. FDI: inflows, outflows, and net flows between them (net = inflows minus outflows). Fix the current outflows chart, which confuses the three.
5. International Trade in Goods (same importance as GDP):
   - Level 1: exports, imports and trade balance over time (sheet 1.1).
   - Level 2: national exports split into oil and non-oil, plus re-exports, from 2017 (sheet 1.2), with a plain explanation of national exports and re-exports; top countries by net trade (sheet 4); ratio of non-oil exports to imports over time (sheet 8, the ratio only).
   - Level 3 tabs, each with exports, imports and net:
     - products by HS section, 2025 to 2026 (sheet 2);
     - country groups (sheet 3: GCC, EU, OPEC, etc.);
     - countries (sheet 4);
     - transport mode (air, sea, land), drill down to customs ports (sheet 5);
     - countries by product, non-oil exports and imports (sheets 6.1, 6.2);
     - products (sheet 7.1); nature of materials, raw vs intermediate vs final (sheet 7.4); one high-tech classification (7.5 or 7.6); food and ingredients;
     - quantities in thousand tonnes (sheet 10) and export quantity series (sheet 12). Explain that quantity separates volume from price, e.g. whether lower oil export value comes from selling less or from lower prices.
   - Skip: sheet 9, sheet 11, the CPC duplicate (7.3), creative economy, and other re-classifications of the same data.
   - Sheet 6.1 covers one month only: backfill earlier 2026 monthly editions if they hold the same table.

## Batch 4: Labour, Confidence, Tourism
6. Labour Market Statistics (economic view, not HR):
   - Level 1: Saudi unemployment rate over time.
   - Level 2: Saudi vs non-Saudi unemployment over time; unemployment by administrative region; unemployment by age category as labelled bars using GASTAT's category names (youth, prime working age, working age).
   - Level 3: unemployment duration over time, total only (sheet 2.8: under 12 months, 12 months or more, future starters; columns B to J, K to S, T to AB); unemployment by education level and field of study (sheet 2.3).
   - No gender breakdowns, no certificates, no sheet 2.7.
   - Explain the employment-to-population ratio: the rest of the working-age population is not all unemployed (students, retirees, people not seeking work).
7. Business Confidence: general index and the three sectors (industry, services, construction). Add a GASTAT-sourced explanation of how it is measured and what it signals.
8. Consumer Confidence: label the headline "مؤشر ثقة المستهلك", never "المؤشر العام". Add a GASTAT-sourced explanation.
9. Tourism Establishments:
   - Level 1: number of hospitality facilities over time (sheet 1.1).
   - Level 2: occupancy rate; total employees (sheet 1.5, total only).
   - Level 3: facilities by region as a line chart if multiple periods exist.
   - Skip average daily rate and RevPAR.
   - Licensed hotels in Riyadh over time (2023 onward): the register covers 2026 only. Report feasibility and cost of extending it before doing anything.

## Review stops
Stop after the batch 1 fixes, and after each of batches 2, 3 and 4, with screenshots: what was built, what was validated, mismatches found, repo and bundle size, next step.
