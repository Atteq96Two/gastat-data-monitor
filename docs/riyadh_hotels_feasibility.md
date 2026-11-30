# Licensed hotels in Riyadh over time (2023 onward): feasibility and cost

Nothing was changed for this study: GASTAT's listing and a few of its files were read, nothing was stored. (2026-11-30)

## What GASTAT publishes
- The quarterly tourism establishments release exists for every quarter from Q1 2023 (11 editions from 2023 to 2025 plus the 4 already in the register).
- **Number of licensed hospitality facilities by region and type** (our table 2.1, "عدد مرافق الضيافة السياحية المرخصة حسب المناطق الإدارية ونوع المرفق") appears **only from the Q2 2025 edition** (released 2025-10-30): Q2 2025, Q3 2025, Q4 2025, Q1 2026, Q2 2026. Editions from Q1 2023 to Q1 2025 do not contain it (checked: Q1 2023, Q1 2024, Q2 to Q4 2024, Q1 2025).
- Each edition carries the region table for **its own quarter only**, so a time series needs one edition per quarter.
- Earlier editions publish, by region: hotel and serviced-apartment **occupancy** (monthly), average daily rate, length of stay, and employees. So **Riyadh hotel occupancy** can go back to Q1 2023; **the count of licensed hotels in Riyadh cannot**.
- Nationally, the number of licensed facilities (hotels, serviced apartments, total) is already in the card from Q1 2024.

## Options
| | What you get | Needs | Size and effort |
|---|---|---|---|
| A. Five quarters of licensed hotels in Riyadh (Q2 2025 to Q2 2026) | the count and the room supply by region | register: 1 record (Q2 2025); ingest table 2.1 (and 2.2) from 5 editions | download 5 files (about 1.5 MB, once); tens of KB of Parquet; roughly 3 recipes to review. Small. |
| B. Riyadh hotel occupancy 2023 to 2026 | 14 quarters, monthly detail | register: 11 older editions (metadata about 15 KB); ingest the occupancy-by-region table of each | download about 3 MB once; 3 to 4 layouts (2023, 2024, 2025) so about 10 to 15 recipes to review, plus a small extension of the extractor for the older layouts. Under 1 MB of repository. Moderate: about as much work as one report of batch 3. |
| C. Licensed hotel count in Riyadh back to 2023 | not possible: GASTAT did not publish it by region before Q2 2025 | | |

## Caveats from GASTAT's own methodology
- Series changed over time: until 2022 annual, from 2023 quarterly; 2019 to 2020 relied on administrative records and models (methodology page, "إمكانية المقارنة").
- Preliminary results are revised later; "latest numbers win" applies, and revisions are logged.
- The word "licensed" appears in the table titles from 2025; earlier editions do not use it, so older and newer numbers may not mean the same thing.
- Hotels are not defined separately by GASTAT (they are what is left after serviced apartments and other facilities are separated out).

## Recommendation
Do A first (cheap, answers the question for the period it can be answered). Do B only if hotel occupancy in Riyadh is useful on its own. Do not promise C. Nothing is started; say which option, if any.


## Outcome (2026-11-30): option A done
Owner chose A. Registered the Q2 2025 edition (id 8251097) and ingested tables 2.1 (facilities) and 2.2 (available rooms) from the five editions Q2 2025 to Q2 2026 (older editions contribute only those two sheets). The 2025 files order the columns hotels, serviced apartments, total, the reverse of the 2026 files and with shorter names; the recipe `ffe0743ba65e` maps them to the 2026 names (checked against the Excel header). Riyadh licensed hotels: 219, 234, 247, 256, 261 (Q2 2025 to Q2 2026). Shown as two level-3 tabs on the tourism card. Option B is postponed by the owner.
