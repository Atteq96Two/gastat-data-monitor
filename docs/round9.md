# Round 9: GDP layout readiness, summaries, news, release strip, data access

Zero running cost: no language model anywhere in this round. The platform stays GASTAT-only. Every step is verified on the live URL; stop after step 2 for review.

## Usage estimate (given before starting)
| Step | Work | Estimate |
|---|---|---|
| 1 GDP 24 activities | scope fix, renamed-edition alert, ingest Q3 2026, recipes for 11 new sheets, notes | medium |
| 2 "نظرة سريعة" | PDF text reconstruction (Arabic ligature and number order), sentence trimming, number validator, build hook, card box, pilot on CPI and GDP | high (the heaviest step) |
| 3 "قراءة سريعة" | built from the card summaries, same validator | medium (after approval) |
| 4 GASTAT news | daily scraper, scope tagging, home block, news page | medium |
| 5 Release strip | calendar to home strip | low |
| 6 Data access | docs/DATA_ACCESS.md, classification tags, two examples | medium |

## Brief (as received)
Step 1 (urgent): GASTAT announced on 7 December 2026 that quarterly GDP tables expand from 16 to 24 economic activities starting Q3 2026: confirm the Q3 release date from the calendar; add a check that fails loudly on the new layout (keep the last good data, hold the table, alert); add recipes for the 24-activity layout; note on affected charts that the old 16 and new 24 activities are not like-for-like until GASTAT publishes a mapping.

Step 2: "نظرة سريعة" per card from GASTAT's own PDF text (key findings, verbatim, trimmed by fixed rules to at most 2 minutes of reading, 250 to 300 Arabic words); if the PDF text does not extract correctly, or has no such section, use the matching GASTAT news item; otherwise show nothing and list the card. Levels 1 and 2 only. Validator: every number in the text must match a value on the card within rounding, otherwise hide and alert. Display at the top of each card with edition date, "من نشرة الهيئة العامة للإحصاء" and the PDF link. Regenerate on every new edition; hide if the card has a held table. Pilot: build for all cards, publish only CPI and GDP and National Accounts, then stop.

Step 3 (after approval): "قراءة سريعة" on the home page from the card summaries (300 to 700 words, six theme headings, fixed linking phrases, same validator).

Step 4: GASTAT news scraped daily, tagged in scope when related to a card, latest 3 on the home page after "قراءة سريعة" (title, date, verbatim lead of 40 to 60 words, link); "المزيد" opens a news page with in-scope first and a filter for all.

Step 5: release strip: releases due in the next 15 days for the platform's cards, from the release calendar, each linked to its card.

Step 6: docs/DATA_ACCESS.md (list indicators, load a series, stable paths and ids, units and scale, period formats, last update and source per series, GASTAT versus derived values), classification tags on series (ISIC, COICOP, region, nationality), stable paths with versioning, Python and JavaScript examples, link with INTEGRATION.md.

## Findings
(see the report at the end of this file as the steps are completed)

## Step 1 report (2026-12-09)
- **Release date:** the calendar lists "الناتج المحلي الإجمالي والحسابات القومية للربع الثالث لعام 2026" on **2026-12-08**, and GASTAT published it that day (publication 28267931). The announcement of 7 December ("التوسع في تفاصيل الأنشطة الاقتصادية للناتج المحلي الإجمالي", from the Q3 2026 results, 16 to 24 activities) is on https://www.stats.gov.sa/ar/w/news/244.
- **What the new layout is:** GASTAT kept the 16-activity tables as they were (sheets 1.1 to 3.16, same shape as Q2) and ADDED 11 sheets at "الفئة الجدولية" level (24 activities, with the sub-activities of mining and manufacturing inside their parents): 1.9, 1.10, 2.21 to 2.25, 3.17 to 3.20, history from 2010. The bulletin's Figure 5 now draws the 24-category growth.
- **The urgent failure found:** the edition was renamed "Gross Domestic Product Q3 of 2026". The scope entry matched only "GDP and National Accounts", so the release was registered as new and then silently never ingested. Fixed (`gastat/scope.py`), and a guard added: `scope.renamed_edition()` flags any unmatched publication whose Arabic title words (period words aside) are all already used by an ingested edition of a core family of the same frequency; the collector raises an alert at the first sight and the health check repeats it. It flags nothing on the current registry and would have flagged this one (checked by switching the regex back).
- **Fail loudly, keep the last good data:** a layout that no recipe knows is quarantined by the collector (not published, earlier data untouched, alert). Here 10 of the 11 new sheets matched reviewed recipes (same header structure) and 1 (3.18) failed its totals check because the sub-activities are inside their parents (rows are not additive): reviewed, `totals_reconcile` skipped for that layout, and `verify.py` checks the values against the cells. The press-release assertion of the card (a stored figure per release) stopped the build when the Q3 figures arrived, as designed; it was updated to the bulletin's -3.2% and +2.3%.
- **Chart notes:** the card's level-2 activity chart now mirrors the bulletin's Figure 5 (the 24 categories, 21 drawn there), with the "old 16 and new 24 are not like-for-like until GASTAT publishes a mapping" note; the 16-activity chart is its first detail tab, and a tab lists all 24 including the three sub-activities the bulletin does not draw.


## Step 2 report: «نظرة سريعة» (2026-12-09)
**Method (no language model, GASTAT-only):** `gastat/summary.py` rebuilds the bulletin's Arabic text from the glyph positions of the PDF (pymupdf). pdftotext and plain extraction are unusable: the lam-alef ligature comes out reversed ("خلال" as "خالل", "لأسعار" as "ألسعار") and the percent signs and numbers move. The repair reads the ligature from the glyph geometry (a zero-width alef followed by lam), orders each line right to left, reads digit runs left to right, drops vowel marks and phantom kerning spaces, and joins letters that kerning cut off. The result reads correctly on the two pilot bulletins (CPI, GDP); a handful of known kerning artefacts are repaired by a short list (`ARTIFACT_FIXES`), each read against the page.
- **There is no section titled «أبرز النتائج» in these bulletins.** I used what they have: the banner sentence (the title bar), the lead paragraph under it, then the finding paragraphs of the page by column, right column first, in GASTAT's order. Whole sentences only, repeats dropped, captions and the methodology and definitions sections left out, stop before 280 words.
- **Sources tried in order:** the PDF (works); the news page https://www.stats.gov.sa/ar/news is clean HTML but lists general announcements (9 items, a few per release: Umrah, wholesale and retail trade, the GDP layout), not one item per bulletin, so it covers no pilot card. No card uses it.
- **Validator** (`summary.validate`): every number in the text must equal a value on the card at levels 1 and 2 (headline and top-level charts, not the details) at the number's own decimals (years and figure numbers aside; amounts also at ratios of 1,000). The banner and the lead must validate or the whole summary is hidden and the collector alerts; any other sentence quoting a figure that is not on the card (a detail) is left out. Fewer than 40 validated words, or a card with a table waiting for review (or a quarantine file), hides it.
- **Pipeline:** the collector extracts the text at ingest (`catalog/summaries/<publication_id>.json`, committed; the PDF is only fetched then) and the report build validates and attaches it, so it regenerates with every edition. `catalog/summaries/_status.json` records what happened per card.
- **Pilot:** built and validated for every card, shown on CPI and GDP and National Accounts only (`summary.PUBLISH`). Status of all cards:

| card | state | words |
|---|---|---|
| avgprices | hidden: too little validated text (2 words) |  |
| bci | validated, not shown yet (pilot) | 111 |
| cci | validated, not shown yet (pilot) | 59 |
| cpi | published | 210 |
| fdi | validated, not shown yet (pilot) | 51 |
| gdp_flash | validated, not shown yet (pilot) | 273 |
| gdp_na | published | 255 |
| ipi | validated, not shown yet (pilot) | 264 |
| labor | hidden: the title or lead quotes numbers not found on the card: 0.2 |  |
| ppi | validated, not shown yet (pilot) | 239 |
| rbl | hidden: no summary (the bulletin has no PDF or it could not be read) |  |
| rei | validated, not shown yet (pilot) | 141 |
| tis | validated, not shown yet (pilot) | 93 |
| tourism | validated, not shown yet (pilot) | 50 |
| trade | hidden: the title or lead quotes numbers not found on the card: 67.6 |  |
| umrah | hidden: the title or lead quotes numbers not found on the card: 4,094,293 |  |
| wrt | validated, not shown yet (pilot) | 115 |

Cards with no summary at the moment: **avgprices** (the PDF has no lead paragraph the method reads: 2 words), **rbl** (no PDF bulletin exists), **labor, trade, umrah** (the banner or lead quotes figures that are not on the card, so they are hidden and the collector would alert; a bulletin figure such as 4,094,293 pilgrims is on the card only in millions) — to be decided after your reading. The other cards validate and wait for your approval.


## Pilot approved; rollout and step 3 (2026-12-09)
Changes asked after the pilot: (1) the validator compares a number written at another scale or rounding with the card, using the verdict engine's scale logic (a scale word after the number, thousand, million, billion and their plurals; 4,094,293 = 4.1 million = 4.09 on a card in millions) and accepts a change in points that equals the difference of two values of the SAME series (3.0 against 3.2 is "0.2 point"; values of different series are never subtracted); (2) numbers are written as on the cards (1.7%); (3) fatha tanween restored on a fixed list of whole words (ارتفاعاً، انخفاضاً، نمواً، وفقاً، مدفوعاً، تراجعاً، مقارنةً، أيضاً ... and the same words after و), nothing else changed; also a space where a figure touches a word, and a sentence with a letter three times in a row (a broken extraction in some bulletins' fonts) is dropped.

Design change forced by the first rollout run: only the banner sentence is the alarm (a headline figure not on the card hides the box and the collector alerts); every other sentence is validated on its own and left out when it quotes a figure that is not on the card, rather than hiding the whole summary. A summary needs two validated sentences and 20 words.

Rollout status (all cards): 
| card | state | words | sentences left out |
|---|---|---|---|
| avgprices | hidden: too little validated text (2 words) |  | 0 |
| bci | published | 159 | 0 |
| cci | published | 59 | 2 |
| cpi | published | 210 | 1 |
| fdi | published | 68 | 4 |
| gdp_flash | published | 275 | 0 |
| gdp_na | published | 256 | 0 |
| ipi | published | 264 | 0 |
| labor | published | 191 | 1 |
| ppi | hidden: no summary (the bulletin has no PDF or it could not be read) |  |  |
| rbl | hidden: no summary (the bulletin has no PDF or it could not be read) |  |  |
| rei | published | 194 | 0 |
| tis | published | 94 | 6 |
| tourism | published | 92 | 3 |
| trade | published | 158 | 3 |
| umrah | published | 27 | 10 |
| wrt | published | 115 | 2 |

Without a summary: **Average Prices** (the bulletin has no lead paragraph the method reads) and **Register-based Labour** (no PDF bulletin exists). **Producer Prices** has no file right now on purpose: its summary file was deleted so that the cloud collector has to extract it (see below).

**«قراءة سريعة»:** `summary.quick_read` takes, for each card with a published summary, the banner sentence and the first following sentence that has a figure and at most 60 words; if the text passes 700 words the longest second sentences are dropped first; groups follow the home page themes with the fixed linking phrases in `summary.LINKS`; each sentence is validated again against its own card; each item links to its card. 675 words now.

**Cloud check:** summary files now carry `extracted_in` ("github-actions" or "local"), and the collector extracts any missing summary of a card's newest edition on every poll (`summary.ensure_latest`). To prove the cloud path before a real edition arrives, the Producer Prices summary was removed from the repository so that the next cloud run has to make it.


## Step 3 («قراءة سريعة»), reviewed; step 4: GASTAT news (2026-12-09)
Scraper `gastat/news.py` reads https://www.stats.gov.sa/ar/news (plain HTML; the first run reads every page, later runs page one), keeps every item it has seen in `catalog/news.json` (100 today) and runs inside the daily job (`collect.py calendar`; a failure there never stops the calendar). An item is **in scope** when its TITLE names a card (keywords per card in `news.CARD_KEYWORDS`, Arabic normalised); an item named only by its lead is logged as `uncertain` and is not shown as in scope (8 today). 17 of 100 items are in scope. Lead = GASTAT's own first sentence(s), verbatim, 40 to 60 words (a first sentence over 60 words is cut at its last comma and marked with an ellipsis). Home: latest 3 in-scope items after «قراءة سريعة» (title, date, lead, link to the full item, chips of the cards it concerns); «المزيد» opens the news page, in-scope first with a filter for all news. Tests: `tests/test_news.py`, `tests/test_generated.py` (news.json), phone width (343 of 375, no overflow). Live: https://gastat-data-monitor-web.vercel.app/#news. Not yet exercised in the cloud: the first daily run of `collect.py calendar` after this push.

## Step 5: release strip (2026-12-09)
Home strip «إصدارات قادمة»: calendar entries due in the next 15 days that are the NEXT release of one of the 17 cards (same matching the freshness check uses, now shared as `webdata.upcoming_entries`), soonest first, each linking to its card. Today: IPI 10 Dec, CPI, PPI and Average Prices 15 Dec, Trade in Goods 24 Dec. The strip shows the calendar's own title on hover; the Trade entry reads "لشهر أكتوبر لعام 2025" in GASTAT's calendar (a year that looks like a typo there), shown as GASTAT wrote it. Test in `tests/test_web.py`.

## Step 6: data access (2026-12-09)
`docs/DATA_ACCESS.md` (list, load, stable paths and ids with the keep-the-old-path rule, units and scale, periods, last update and source, GASTAT versus derived values, Python and JavaScript examples; linked from INTEGRATION.md). New additive file `catalog/classification.json`: tags `isic4` (+ sub-activity), `coicop2018`, `region`, `nationality`, read only from GASTAT's own labels and codes (`gastat/classify.py`, `tests/test_classify.py`); `catalog.json` gains `classifications` per table. 220 ISIC, 136 COICOP, 6,828 region and 2,934 nationality tags. Series with no exact statement carry no tag.
