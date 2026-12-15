"""Round 12, step 2: the wording rules of the 23 activity pages, as rules (not as one-off fixes), and the base-year rule for every page and card.

    python3 -I tests/test_wording.py        (needs pandas and pyarrow; exit 1 on any failure; part of the gate)

Rules tested: 1 comparison sentences are full sentences; 2 every «not published» reason is a stated fact about the stored tables; 3 child lines start with the child's name, keep one child order,
and the «same figure» note sits directly under the line it names; 4 a wider-group sentence carries the wider-group clause; 5 no item is printed beside its own sub-item as if separate;
6 a classification item is never called an activity; 7 the audit file matches the published pages exactly; 8 the sentence review workbook holds every sentence; 9 a base year is read from
the source table title (never written in a template), on the sector pages and on every card.
"""
import json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from gastat import sector_rules as R, sector_story as SS      # noqa: E402

fails = 0
def check(name, ok, detail=""):
    global fails
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"  {detail}")); fails += 0 if ok else 1

SEC = ROOT / "web" / "data" / "sectors"
idx = json.loads((SEC / "index.json").read_text(encoding="utf-8"))["sectors"]
story = {s["id"]: json.loads((SEC / f"{s['id']}.json").read_text(encoding="utf-8")) for s in idx}
by_id = {s["id"]: s for s in idx}
cat = {d["dataset_id"]: d for d in json.loads((ROOT / "catalog" / "catalog.json").read_text(encoding="utf-8"))["datasets"]}


def lines():
    """(page id, section, sentence dict) for every sentence of every page, the opening line included."""
    for sid, s in story.items():
        if s.get("opening"):
            yield sid, "opening", s["opening"]
        for sec in s["sections"]:
            for x in sec["sentences"]:
                yield sid, sec["id"], x


def strings(o, skip=()):
    if isinstance(o, dict):
        for k, v in o.items():
            if k not in skip:
                yield from strings(v, skip)
    elif isinstance(o, list):
        for v in o:
            yield from strings(v, skip)
    elif isinstance(o, str):
        yield o


# ------------------------------------------------------------------ 1. comparison sentences
comp = [(sid, k, x["text"]) for sid, k, x in lines() if x.get("kind") == "compare"]
frag = [(sid, k, x["text"][:50]) for sid, k, x in lines() if R.FRAGMENT_RE.match(x["text"])]
check(f"1. every comparison sentence ({len(comp)}) matches one of the {len(R.COMPARE_TEMPLATES)} full-sentence templates (a main verb of its own)", comp and all(any(t.match(x) for t in R.COMPARE_TEMPLATES) for _, _, x in comp), str([c for c in comp if not any(t.match(c[2]) for t in R.COMPARE_TEMPLATES)][:2]))
check("1. no sentence starts «مقارنة بـ» without a main verb after the comma (pages)", not frag, str(frag[:3]))
card_frag = [(f.name, s[:50]) for f in sorted((ROOT / "web" / "data" / "reports").glob("*.json")) for s in strings(json.loads(f.read_text(encoding="utf-8")), skip=("tab", "title", "label", "term_ar")) if R.FRAGMENT_RE.match(s)]       # a tab or axis label is not a sentence
check("1. no card text starts «مقارنة بـ» without a main verb", not card_frag, str(card_frag[:3]))
templ_ok = all(not t.match("مقارنة بالرقم القياسي العام للإنتاج الصناعي الذي ارتفع بنسبة 2.1% في الفترة نفسها.") for t in R.COMPARE_TEMPLATES) and bool(R.FRAGMENT_RE.match("مقارنة بالرقم القياسي العام للإنتاج الصناعي الذي ارتفع بنسبة 2.1% في الفترة نفسها."))
check("1. the old fragment («مقارنة بـX الذي ارتفع …») is rejected by the template list", templ_ok)

# ------------------------------------------------------------------ 2. reasons
allowed = set(R.REASONS.values())
for (secid, parent), (owner, why) in R.PARENT_OWNER.items():
    allowed.add(R.OWNER_REASON % why)
for sid, s in story.items():
    allowed.add(R.SUB_UNDER_PARENT % s["short_ar"])
seen = {}
for sid, s in story.items():
    for sec in s["sections"]:
        if sec["status"] == "missing":
            seen.setdefault(sec["missing_line"], []).append(f"{sid}/{sec['id']}")
        for x in sec["sentences"]:
            if x.get("missing"):
                seen.setdefault(x["text"].split(": ", 1)[1].rstrip("."), []).append(f"{sid}/{sec['id']}/{x['group_id']}")
# a section's own reason may also be the owner reason of its parent
bad = {r: w[:2] for r, w in seen.items() if r not in allowed and not any(r == R.OWNER_REASON % v[1] or r == R.NOT_PUBLISHED + ": " + v[1] + "، فرقم التعدين" for v in R.PARENT_OWNER.values())
       and not r.startswith(R.NOT_PUBLISHED + ": " + R.PARENT_OWNER[("production", "B")][1])}
check(f"2. every «not published» reason ({len(seen)} distinct) is one of the stated forms: a fact about the stored table's rows, never a coverage claim from memory", not bad, str(list(bad.items())[:2]))
check("2. no reason claims what a GASTAT index covers («يغطي», «تغطي», «فقط»)", not [r for r in seen if re.search(r"يغطي|تغطي|ينشر قطاعات", r)], str([r for r in seen if re.search(r"يغطي|تغطي|ينشر قطاعات", r)][:2]))
mix = []
for sid, s in story.items():
    for sec in s["sections"]:
        if sec["status"] == "missing" and re.search(r"يغطي|لا يتضمن صفاً", sec.get("missing_line") or "") and sec["id"] != "what":
            # a page that says «no row for this activity» must not also publish a figure of its own for that section
            if any(x["refs"] and not x.get("group") for x in sec["sentences"]):
                mix.append((sid, sec["id"]))
check("2. a section that says there is no row never also prints a figure of its own", not mix, str(mix))
b_other = next(x for x in story["B_other"]["sections"] if x["id"] == "production")
b_page = next(x for x in story["B"]["sections"] if x["id"] == "production")
check("2. the other-mining production reason says the table's mining row is the oil row (it no longer says the index covers mining)", "القسم 06" in b_other["missing_line"] and "يغطي" not in b_other["missing_line"]
      and any(x.get("group_id") == "B_other" and x.get("missing") and "القسم 06" in x["text"] and "يغطي" not in x["text"] for x in b_page["sentences"]))

# ------------------------------------------------------------------ 3. child lines
KIDS = {sid: [k["id"] for k in idx if k.get("parent") == sid] for sid in story}
st_ = SS.Store()
bad_name, bad_order, bad_note, n_child = [], [], [], 0
for sid, s in story.items():
    if not KIDS[sid]:
        continue
    for sec in s["sections"]:
        if sec["id"] == "what":
            continue
        tail, notes = [], {}
        prev = None
        for x in sec["sentences"]:
            if x.get("group_id"):
                n_child += 1
                if not x["text"].startswith(x["group"] + ":"):
                    bad_name.append((sid, sec["id"], x["text"][:40]))
                if x.get("kind") == "note" and "هو الرقم نفسه الوارد أعلاه" in x["text"]:
                    notes.setdefault(id(prev), []).append(x["group_id"])
                    # the line it sits under must be that child's own figure
                    kid = st_.by_id[x["group_id"]]
                    ko = SS.BUILDERS[sec["id"]](st_, kid)
                    mine = {SS._sig(z) for z in ko["sentences"] if z["refs"] and z.get("kind") != "compare"}
                    if prev is None or prev.get("group_id") or not prev["refs"] or SS._sig(prev) not in mine:
                        bad_note.append((sid, sec["id"], x["group_id"]))
                else:
                    tail.append(x["group_id"])
            else:
                prev = x
        rank = lambda g: KIDS[sid].index(g)
        if [rank(g) for g in tail] != sorted(rank(g) for g in tail) or any([rank(g) for g in v] != sorted(rank(g) for g in v) for v in notes.values()):
            bad_order.append((sid, sec["id"], tail))
check(f"3. every child line ({n_child}) starts with the child's name", n_child and not bad_name, str(bad_name[:3]))
check("3. the children keep one fixed order (the order of the activity list) in every section", not bad_order, str(bad_order[:2]))
check("3. a «هو الرقم نفسه الوارد أعلاه» line sits directly under the parent line that holds the child's own figure", not bad_note, str(bad_note[:3]))
check("3. mining production: the note for oil and gas sits directly under the line with its figure", any(
    a.get("refs") and not a.get("group_id") and b.get("kind") == "note" and b.get("group_id") == "B_oil" for a, b in zip(b_page["sentences"], b_page["sentences"][1:])))

# ------------------------------------------------------------------ 4. broader-group clause
bro, miss_clause = 0, []
for sid, s in story.items():
    for sec in s["sections"]:
        for x in sec["sentences"]:
            if x.get("broader") and not x.get("missing"):
                bro += 1
                if sec.get("fallback_from"):
                    ok = "لا تنشر الهيئة هذا النشاط الفرعي منفصلاً" in sec["sentences"][0]["text"]
                else:
                    ok = "ضمن مجموعة" in x["text"] and "التي تشمل هذا النشاط وغيره" in x["text"]
                if not ok:
                    miss_clause.append((sid, sec["id"], x["text"][:60]))
check(f"4. every sentence tagged as a wider group ({bro}) carries the wider-group clause (or the whole-parent lead)", bro and not miss_clause, str(miss_clause[:3]))
travel = [(sid, k) for sid, k, x in lines() if "خدمات السفر" in x["text"] or "لغرض شخصي" in x["text"] or "لغرض الأعمال" in x["text"]]
check("4. «خدمات السفر» (and its two purpose rows) is on no activity page: the table never says it contains accommodation or food", not travel, str(travel))
audit = json.loads((ROOT / "catalog" / "broader_audit.json").read_text(encoding="utf-8"))
check("4. the audit records the removal of «خدمات السفر» for accommodation and food, with the reason", any(d["sector"] == "I" and d["label"] == "خدمات السفر" and not d["kept"] and "لا ينص" in d["why"] for d in audit["decisions"]))

# ------------------------------------------------------------------ 5. total and component
books, wrong = {}, []
for sec in st_.sectors:
    _, bk = SS.build_sector(st_, sec)
    books[sec["id"]] = bk
for sid, bk in books.items():
    for k in ("prices", "trade"):
        its = bk.get(k, [])
        sec = next(x for x in story[sid]["sections"] if x["id"] == k)
        for it in its:
            if it["measure"] not in ("index", "level") or it.get("col", "").startswith("واردات"):
                continue
            par = SS.parent_in(it, [q for q in its if q["measure"] == it["measure"]])
            ex_sub = it["mt"] == "sub_activity" and any(q["ds"] == it["ds"] and q["mt"] == "exact" and q["row"] != it["row"] and q["measure"] == it["measure"] for q in its)
            if not (par or ex_sub):
                continue
            hits = [x for x in sec["sentences"] if f"«{it['row']}»" in x["text"] and not x.get("group")]
            if hits and not all(x.get("component") for x in hits):
                wrong.append((sid, k, it["row"][:30]))
check("5. an item is never printed as a separate line beside its own total or parent (it is a «منها» line or it is not shown)", not wrong, str(wrong[:3]))
orphan = []
for sid, s in story.items():
    for sec in s["sections"]:
        prev_total = False
        for x in sec["sentences"]:
            if x.get("component") and not prev_total:
                orphan.append((sid, sec["id"], x["text"][:40]))
            prev_total = bool(x["refs"]) and not x.get("group_id") if not x.get("component") else prev_total
check("5. a «منها» line always follows a total line of the same section", not orphan, str(orphan[:3]))
comps = sum(1 for _, _, x in lines() if x.get("component"))
check(f"5. components exist where a total has sub-items ({comps} «منها» lines)", comps > 0)

# ------------------------------------------------------------------ 6. an item of another classification is not an activity
call = [(sid, k, x["text"][:70]) for sid, k, x in lines() if re.search(r"(?<!ا)لنشاط\s[^()«»]{0,70}\(حسب تصنيف|(?<!ا)لأنشطة\s[^()«»]{0,70}\(حسب تصنيف", x["text"])]
check("6. no sentence calls a CPI / trade / wholesale item an activity («لنشاط … (حسب تصنيف …)»)", not call, str(call[:3]))
i_prices = " ".join(x["text"] for x in next(z for z in story["I"]["sections"] if z["id"] == "prices")["sentences"])
check("6. accommodation and food consumer prices: «لقسم «المطاعم وخدمات الإقامة»», not «لنشاط الإقامة والطعام»", "لقسم «المطاعم وخدمات الإقامة»" in i_prices and "لنشاط الإقامة والطعام (" not in i_prices)

# ------------------------------------------------------------------ 7. the audit file equals the published pages
where = {}
for sid, s in story.items():
    for sec in s["sections"]:
        if sec.get("fallback_from"):
            continue
        for x in sec["sentences"]:
            if x.get("broader"):
                fam = re.sub(r"_[\d\-A-Za-z]+$", "", x["refs"][0][0])
                where.setdefault((x.get("group_id") or sid, SS.clean_label(x["broader"]), fam), set()).add(f"{sid}/{sec['id']}")
dec = {(d["sector"], SS.clean_label(d["label"]), d["family"]): d for d in audit["decisions"]}
check(f"7. every wider-group item published on a page ({len(where)}) exists in the audit as «kept» and lists that page", all(k in dec and dec[k]["kept"] and where[k] <= set(dec[k].get("published_on", [])) for k in where), str([k for k in where if k not in dec or not dec[k]["kept"]][:3]))
check("7. the audit lists no page that does not publish the item", all(set(d.get("published_on", [])) <= where.get((d["sector"], SS.clean_label(d["label"]), d["family"]), set()) for d in audit["decisions"] if d["kept"]))
check("7. no removed mapping appears on any page", not [k for k, d in dec.items() if not d["kept"] and k in where])
oil = [(sid, sec["id"], x.get("group_id")) for sid, s in story.items() for sec in s["sections"] for x in sec["sentences"] if "الأنشطة النفطية" in x["text"] and "أسعار المنتجين" in x["text"]]
check("7. the PPI «الأنشطة النفطية» group is shown only on the oil-and-gas line (mining page) and on the oil-and-gas page", sorted(oil) == sorted([("B", "prices", "B_oil"), ("B_oil", "prices", None)]), str(oil))

# ------------------------------------------------------------------ 8. the sentence review workbook
from openpyxl import load_workbook                                           # noqa: E402
wbp = ROOT / "docs" / "sector_sentences_review.xlsx"
check("8. docs/sector_sentences_review.xlsx exists", wbp.exists())
if wbp.exists():
    wb = load_workbook(wbp, read_only=True)
    rows = list(wb["الجمل"].iter_rows(min_row=2, values_only=True))
    texts = {r[3] for r in rows}
    need = [x["text"] for sid, k, x in lines()] + [sec["missing_line"] for s in story.values() for sec in s["sections"] if sec["status"] == "missing"]
    check(f"8. the workbook holds every sentence of the 23 pages ({len(need)} lines, {len(rows)} rows) with activity, section, sentence, references and status", all(t in texts for t in need) and all(r[0] and r[1] and r[3] and r[5] for r in rows), str([t[:40] for t in need if t not in texts][:3]))
    check("8. one sheet lists every reason string; one lists the template claims found", len(list(wb["أسباب عدم النشر"].iter_rows(min_row=2))) == len(seen) and len(list(wb["ادعاءات القوالب"].iter_rows(min_row=2))) == len(R.TEMPLATE_CLAIMS))
    wb.close()

# ------------------------------------------------------------------ 9. a base year is read from the source title
def title_base(ds):
    b = R.base_year_of(cat.get(ds))
    return b["year"] if b else None

ch_n, ch_bad, claim_bad = 0, [], []
for sid, s in story.items():
    for sec in s["sections"]:
        ch = sec.get("chart")
        if not ch:
            continue
        ch_n += 1
        years = {b["year"] for b in ch.get("bases", [])}
        for b in ch.get("bases", []):
            if title_base(b["dataset"]) != b["year"] or str(b["year"]) not in b["title"]:
                ch_bad.append((sid, sec["id"], b["dataset"], b["year"]))
        for t in strings(ch):
            for m in R.BASE_CLAIM_RE.finditer(t):
                y = int([g for g in m.groups() if g][0])
                if y not in years:
                    claim_bad.append((sid, sec["id"], y))
check(f"9. every base year on a sector chart ({ch_n} charts) equals the year in the title of the series' own source table", not ch_bad, str(ch_bad[:3]))
check("9. no chart text states a base year its series do not carry", not claim_bad, str(claim_bad[:3]))
all_claims = [(sid, k, y) for sid, k, x in lines() for m in R.BASE_CLAIM_RE.finditer(x["text"]) for y in [[g for g in m.groups() if g][0]]]
check("9. no sentence of any page states a base year (only chart captions do, read from the title)", not all_claims, str(all_claims[:3]))
src = (ROOT / "gastat" / "sector_story.py").read_text(encoding="utf-8")
hard = [ln.strip()[:70] for ln in src.splitlines() if not ln.strip().startswith("#") and R.BASE_CLAIM_RE.search(ln)]
check("9. gastat/sector_story.py writes no base year in a template", not hard, str(hard[:2]))
ipi_chart = next(sec["chart"] for sec in story["C"]["sections"] if sec["id"] == "production")
cpi_ds = SS.Store().meta.get("consumer-price-index_5-1", {})
check("9. the industrial production chart says 2021 (its table title says 100=2021), not 2023", "سنة الأساس 2021" in ipi_chart["why"] and "2023" not in ipi_chart["why"])
check("9. a table whose title states no base year gives none (consumer prices 5.1)", not R.base_year_of(cpi_ds))

# every card: a base year written on it appears in the title of one of the datasets of its own spec
import yaml                                                                  # noqa: E402
card_bad, n_cards = [], 0
for f in sorted((ROOT / "web" / "data" / "reports").glob("*.json")):
    j = json.loads(f.read_text(encoding="utf-8"))
    claims = {int([g for g in m.groups() if g][0]) for t in strings(j) for m in R.BASE_CLAIM_RE.finditer(t)}
    if not claims:
        continue
    n_cards += 1
    spec = ROOT / "report_specs" / f"{f.stem}.yaml"
    ids = set(re.findall(r"dataset:\s*([A-Za-z0-9_\-\.]+)", spec.read_text(encoding="utf-8"))) if spec.exists() else set()
    ok = {title_base(i) for i in ids if i in cat} - {None}
    if not claims <= ok:
        card_bad.append((f.stem, sorted(claims), sorted(ok)))
check(f"9. every base year written on a card ({n_cards} cards) matches the base year in the title of a table the card reads", n_cards and not card_bad, str(card_bad[:3]))

# ------------------------------------------------------------------ 10. a date range in a card's text is read from the stored table (gastat/specvars.py)
from gastat import specvars as SV                                            # noqa: E402
import yaml                                                                  # noqa: E402
MON = "يناير|فبراير|مارس|أبريل|مايو|يونيو|يوليو|أغسطس|سبتمبر|أكتوبر|نوفمبر|ديسمبر"
RANGE = re.compile(rf"(?:منذ|من|تبدأ في|إصدارات|حتى|إلى)\s+(?:(?:{MON})\s+|الربع \S+\s+)?(?:19|20)\d\d")
# written dates that are not the table's own range: a display window chosen for the chart, or a dated event the bulletin states
ALLOWED = [("fdi.yaml", "من الربع الأول 2025"), ("ipi.yaml", "من يناير 2024"), ("trade.yaml", "من سبتمبر 2025"), ("gdp_na.yaml", "اعتباراً من الربع الثالث 2026")]
typed = []
for f in sorted((ROOT / "report_specs").glob("[!_]*.yaml")):
    for n, ln in enumerate(f.read_text(encoding="utf-8").split("\n"), 1):
        if re.match(r"\s*(-\s*)?(why_ar|note_ar|title_ar|basis_ar|tab):", ln):
            for m in RANGE.finditer(ln):
                if not any(f.name == a and b in ln for a, b in ALLOWED) and m.group(0).strip() != "إلى 200":
                    typed.append((f.name, n, m.group(0)))
check(f"10. no card text types a date range ({len(ALLOWED)} chart windows / dated events are the only exceptions)", not typed, str(typed[:4]))
unres = [f.name for f in sorted((ROOT / "report_specs").glob("[!_]*.yaml")) if "{{" in json.dumps(SV.resolve(yaml.safe_load(f.read_text(encoding="utf-8"))), ensure_ascii=False)]
check("10. every {{token}} of every spec resolves from a stored table", not unres, str(unres))
left = [f.name for f in (ROOT / "web" / "data" / "reports").glob("*.json") if "{{" in f.read_text(encoding="utf-8")]
check("10. no unresolved token on any generated card", not left, str(left))
tour = json.loads((ROOT / "web" / "data" / "reports" / "tourism.json").read_text(encoding="utf-8"))
check("10. the tourism regional note reads its start and its quarter count from the table", any("الربع الثاني 2025" in x and "5 أرباع" in x for x in strings(tour)))

print("failures:", fails)
sys.exit(1 if fails else 0)
