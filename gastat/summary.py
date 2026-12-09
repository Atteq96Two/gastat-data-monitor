"""«نظرة سريعة»: a card summary taken verbatim from GASTAT's own PDF bulletin, with no language model and no outside source.

1. extract(pdf)  rebuilds the Arabic text of the bulletin from the glyph positions (pdftotext and plain extraction break the lam-alef ligature, "خلال" comes
                 out as "خالل", and move percent signs away from their numbers).
2. summarise()   keeps whole sentences in GASTAT's order (title, lead paragraph, then the findings paragraphs of the page, right column first), drops repeats
                 and the methodology and definitions sections, and stops before a sentence would take the text past MAX_WORDS.
3. validate()    every number in the text must match a value shown on the card (levels 1 and 2) within rounding; otherwise the summary is not published.

write_for_publication() is called by the collector at ingest (the PDF is only available then) and stores catalog/summaries/<publication_id>.json;
the report build (reportdata.py) validates it against the card and attaches it.
"""
import collections, datetime as dt, json, pathlib, re, sys, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
OUT = ROOT / "catalog" / "summaries"
MAX_WORDS = 280
MIN_WORDS = 20
MIN_BODY_WORDS = 14                   # shorter blocks are headings, figure titles, axis labels and footers
SKIP_HEAD = re.compile(r"المنهجي[ةه] والجود[ةه]|تعاريف|المنهجية")
FOOTER = re.compile(r"الهيئة العامة للإحصاء|ص\.ب|الموقع الإلكتروني|البريد الإلكتروني|stats\.gov\.sa")
LAM_ALEF = "اأإآ"
DIGITS = set("0123456789٠١٢٣٤٥٦٧٨٩")
NUM_PUNCT = set(".,%٪٫٬/-+")


def _is_ltr(ch):
    return ch in DIGITS or ch in NUM_PUNCT or ("a" <= ch.lower() <= "z")


def _line_text(chars):
    """Logical text of one line from its glyphs: right-to-left by position, lam-alef ligatures repaired, digit and Latin runs read left to right."""
    cs = [c for c in chars if c["c"] not in ("\u200f", "\u200e") and not ("\u064b" <= c["c"] <= "\u0652" or c["c"] == "\u0670")]     # vowel marks add nothing and drift into numbers
    letters = [c for c in cs if c["c"].strip()]

    def phantom(sp):             # a space glyph that a neighbouring letter overlaps is kerning, not a word break
        l, r = sp["bbox"][0], sp["bbox"][2]
        return any(min(r, c["bbox"][2]) - max(l, c["bbox"][0]) > 0.6 * (r - l) for c in letters)
    cs = [c for c in cs if c["c"].strip() or not phantom(c)]
    order = sorted(range(len(cs)), key=lambda i: (-round(cs[i]["bbox"][2], 1), i))
    seq = [cs[i] for i in order]
    out = []
    i = 0
    while i < len(seq):
        c = seq[i]
        w = c["bbox"][2] - c["bbox"][0]
        if c["c"] in LAM_ALEF and w < 0.4 and i + 1 < len(seq) and seq[i + 1]["c"] == "ل":
            out.append("ل"); out.append(c["c"]); i += 2          # the ligature glyph is stored as alef + lam; the word has lam + alef
            continue
        out.append(c["c"]); i += 1
    # digit and Latin runs (with their . , % - separators) are visual left-to-right: reverse each run back
    res, run = [], []
    for ch in out + [" "]:
        if _is_ltr(ch) and not (ch in "-" and not run):
            run.append(ch)
        else:
            if run:
                tail = []
                while run and run[-1] in "-/.,":      # a trailing dash, full stop or comma belongs to the text, not to the number
                    tail.append(run.pop())
                res.extend(reversed(run)); res.extend(reversed(tail)); run = []
            res.append(ch)
    t = "".join(res[:-1])
    t = t.replace("ـ", "").replace("‬", "").replace("‫", "").replace("‪", "")
    return re.sub(r"\s+", " ", t).strip()


def _fragments(page):
    """Every text fragment of the page with its geometry, baseline, colour and size (PyMuPDF splits a visual line into many fragments)."""
    out = []
    for b in page.get_text("rawdict")["blocks"]:
        if b.get("type") != 0:
            continue
        for ln in b["lines"]:
            chars = [c for sp in ln["spans"] for c in sp["chars"]]
            if not chars or not ln["spans"]:
                continue
            sp = ln["spans"][0]
            base = sorted(c["origin"][1] for c in chars)[len(chars) // 2]
            out.append(dict(y0=base, x0=ln["bbox"][0], x1=ln["bbox"][2], chars=chars, color=sp["color"], size=round(sp["size"], 1)))
    return out


def _visual_lines(frags, key=lambda f: 0, tol=2.5):
    """Join the fragments that sit on one baseline (and one column, given by `key`) into lines of logical text."""
    frags = sorted(frags, key=lambda f: (key(f), f["y0"]))
    lines, cur = [], None
    for f in frags:
        if cur and key(f) == cur["key"] and abs(f["y0"] - cur["y0"]) <= tol:
            cur["chars"] += f["chars"]; cur["x0"] = min(cur["x0"], f["x0"]); cur["x1"] = max(cur["x1"], f["x1"])
        else:
            cur = dict(key=key(f), y0=f["y0"], x0=f["x0"], x1=f["x1"], chars=list(f["chars"]), color=f["color"], size=f["size"]); lines.append(cur)
    for ln in lines:
        ln["text"] = _line_text(ln["chars"])
    return [ln for ln in lines if ln["text"]]


WHITE, BODY = 0xFFFFFF, 0x262626


def extract(pdf_path):
    """The bulletin as {title, lead, sections: [(heading, text)]}: the banner (the white line at the top), the lead paragraph (body text above the first section
    heading), then the section bodies by column, right column first, each under its white heading bar."""
    import pymupdf
    page = pymupdf.open(str(pdf_path))[0]
    W = page.rect.width
    frags = _fragments(page)
    white = [l for l in _visual_lines([f for f in frags if f["color"] == WHITE]) if re.search("[\u0600-\u06FF]", l["text"]) and len(l["text"].split()) >= 2]
    white.sort(key=lambda l: l["y0"])
    title = white[0]["text"] if white else ""
    sec_heads = white[1:]
    dark = [f for f in frags if f["color"] in (0x0, BODY) and f["y0"] > (white[0]["y0"] if white else 0)]
    sizes = collections.Counter(f["size"] for f in dark if len(f["chars"]) >= 12)         # the body size of this bulletin: the commonest among longer fragments
    typical = sizes.most_common(1)[0][0] if sizes else 8.0
    body = [f for f in dark if f["size"] >= typical - 0.1]
    first_head = min((h["y0"] for h in sec_heads), default=1e9)
    lead = " ".join(l["text"] for l in sorted(_visual_lines([f for f in body if f["y0"] < first_head]), key=lambda l: l["y0"]))
    sections = []
    for cond in (lambda f: (f["x0"] + f["x1"]) / 2 >= W / 2, lambda f: (f["x0"] + f["x1"]) / 2 < W / 2):
        hl = sorted([h for h in sec_heads if cond(h)], key=lambda l: l["y0"])
        bl = sorted(_visual_lines([f for f in body if cond(f) and f["y0"] >= first_head]), key=lambda l: l["y0"])
        for k, h in enumerate(hl):
            end = hl[k + 1]["y0"] if k + 1 < len(hl) else 1e9
            sections.append((h["text"], " ".join(l["text"] for l in bl if h["y0"] < l["y0"] < end)))
    return dict(title=title, lead=lead, sections=sections)


STRAY = set("الهرمنيتةىك")


ARTIFACT_FIXES = {"نتاقج": "نتائج", "فت عد": "فتعد", "وقس م": "وقسم", "قس م": "قسم"}        # words the font's kerning splits in two; each repair was read against the page


def _join_strays(t):
    """A letter set apart by kerning ("سج ل", "ارتفاع ا") goes back to the word before it."""
    for bad, good in ARTIFACT_FIXES.items():
        t = t.replace(bad, good)
    out = []
    for w in t.split():
        if out and len(w) == 1 and w in STRAY and re.search("[\u0621-\u064A]$", out[-1]):
            out[-1] += w
        else:
            out.append(w)
    return " ".join(out)


TANWEEN = {"ارتفاعا": "ارتفاعاً", "انخفاضا": "انخفاضاً", "نموا": "نمواً", "وفقا": "وفقاً", "مدفوعا": "مدفوعاً", "تراجعا": "تراجعاً", "مقارنة": "مقارنةً", "أيضا": "أيضاً",
           "ايضا": "أيضاً", "مرتفعا": "مرتفعاً", "منخفضا": "منخفضاً", "متراجعا": "متراجعاً", "متأثرا": "متأثراً", "موسميا": "موسمياً", "سنويا": "سنوياً", "شهريا": "شهرياً",
           "ربعيا": "ربعياً", "تقريبا": "تقريباً", "نسبيا": "نسبياً", "تحديدا": "تحديداً", "إجمالا": "إجمالاً"}       # the vowel marks the extraction drops, restored on these whole words only
TANWEEN.update({"مسجلا": "مسجلاً", "محققا": "محققاً", "ممثلا": "ممثلاً"})
TANWEEN.update({"و" + k: "و" + v for k, v in list(TANWEEN.items())})        # the same words after the conjunction و (وارتفاعا, وانخفاضا ...)
_AR = "\u0621-\u064A"


def restore_tanween(t):
    """Fatha tanween on a fixed list of common words (exact whole-word matches); nothing else is touched."""
    return re.sub(r"(?<![%s])(%s)(?![%s])" % (_AR, "|".join(map(re.escape, sorted(TANWEEN, key=len, reverse=True))), _AR), lambda m: TANWEEN[m.group(1)], t)


def space_numbers(t):
    """A figure set against a word with no space between them ("عام2025") gets its space back."""
    t = re.sub(r"([\u0621-\u064A])(\d)", r"\1 \2", t)
    return re.sub(r"(\d)([\u0621-\u064A])", r"\1 \2", t)


def numbers_as_on_cards(t):
    """«%1.7» as the bulletin prints it becomes «1.7%», the way the cards write it."""
    return re.sub(r"%\s?(\d[\d.,]*\d|\d)", r"\1%", t)


def _fix_parens(t):
    t = _join_strays(t)
    # a figure title ("شكل 1. معدل نمو ... (%).") is a caption, not a finding
    t = re.sub(r"ش\s?كل\s?\(?\s*\d+\s*\)?\s*[.:]\s*[^.]*?\.(?=\s|$)", " ", t)
    # a figure reference "(شكل 3)" comes out mirrored; the summary drops them either way
    t = re.sub(r"[()]\s*(?:ش\s?كل|الشكل)[^()]*[()]", "", t)
    t = re.sub(r"\(\s*شكل[^)]*\)", "", t)
    t = re.sub(r"\s*\(\s*\d\s*\)\s*", " ", t) if re.search(r"شكل\s*\(\s*\d", t) else t
    t = re.sub(r"\(\s*(?=\d{4})", "(", t)
    return re.sub(r"\s+([،.])", r"\1", re.sub(r"\s+", " ", t)).strip()


def sentences(text):
    parts = re.split(r"(?<=[\.؟!])\s+", text.strip())
    return [p.strip() for p in parts if len(p.split()) >= 3]


def _norm_words(s):
    return set(re.sub(r"[^\w\s]", " ", s).split())


def select(doc):
    """The sentences of the summary, in GASTAT's order, whole, without repeats, within MAX_WORDS."""
    ordered = [(doc["title"], True), (doc["lead"], False)]
    for head, txt in doc["sections"]:
        if SKIP_HEAD.search(head):
            continue
        ordered.append((txt, False))
    out, words, seen, nums_seen = [], 0, [], set()
    for text, is_title in ordered:
        text = _fix_parens(text)
        for s in ([text.rstrip(".")] if is_title else sentences(text)):
            if not s.strip():
                continue
            core = re.sub(r"\([^)]*\)", "", s)
            if re.search(r"([\u0621-\u064A])\1\1", s):
                continue                                      # a letter three times in a row is a broken extraction (the font of some bulletins), never published
            if not is_title and len(core.split()) <= 12 and not re.search(r"\d", core) and "،" not in core and ":" not in core:
                continue                                      # a figure caption (a short noun phrase with no figure in it), not a finding
            w = len(s.split()); ws = _norm_words(s)
            if ws and any(len(ws & x) >= 0.9 * len(ws) for x in seen if x):
                continue                                      # a repeat: nothing in it that an earlier sentence did not say
            nums = set(re.findall(r"\d+(?:\.\d+)?", s))
            if nums and nums <= nums_seen and any(len(ws & x) >= 0.6 * len(ws) for x in seen):
                continue                                      # the same figures said again
            if words + w > MAX_WORDS:
                return out, words                             # whole sentences only: stop before the one that does not fit
            s = restore_tanween(numbers_as_on_cards(space_numbers(s)))
            out.append(s if s.endswith((".", "؟", "!")) else s + "."); words += w; seen.append(ws); nums_seen |= nums
    return out, words


# ---------------------------------------------------------------- validation against the card
def card_numbers(rep):
    """Every number the card shows at levels 1 and 2 (headline and top-level charts, not their details)."""
    vals = set()

    def walk(o):
        if isinstance(o, bool):
            return
        if isinstance(o, (int, float)):
            vals.add(float(o))
        elif isinstance(o, dict):
            for k, v in o.items():
                if k in ("details", "history", "source", "explain"):
                    continue
                walk(v)
        elif isinstance(o, (list, tuple)):
            for v in o:
                walk(v)
    walk(rep.get("headline") or {})
    for c in rep.get("charts", []):
        walk({k: v for k, v in c.items() if k != "details"})
    return vals


YEAR = re.compile(r"^(19|20)\d\d$")


def numbers_in(text):
    """[(number as written, scale of the word after it)]: "4.1 ملايين" is (4.1, 1e6), "59.5 مليار" (59.5, 1e9), a bare 3.5 (3.5, 1)."""
    from gastat.verdict import scale_of
    t = re.sub(r"[٠-٩]", lambda m: str(ord(m.group()) - 0x660), text)
    t = t.replace("٫", ".").replace("٬", ",")
    out = []
    for m in re.finditer(r"(?<![\w.])(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?![\w])(\s+\S+)?", t):
        s = m.group(1)
        if YEAR.match(s):
            continue
        out.append((s, scale_of(m.group(2) or "")))
    return out


FACTORS = (1.0, 1e3, 1e6, 1e9, 1e-3, 1e-6, 1e-9)


def chart_differences(rep):
    """|a - b| for every pair of values of ONE series (the points of a line, the cells of a table row, the two measures of a bar): the bulletins state changes in
    points (3.0 against 3.2 is "0.2 point"). Values of different series are never subtracted, so the set stays small and cannot match a figure by luck."""
    out = set()

    def group(vs):
        vs = sorted({round(abs(float(x)), 6) for x in vs if isinstance(x, (int, float)) and not isinstance(x, bool) and abs(x) < 1e5})
        if 1 < len(vs) <= 80:
            for i, a in enumerate(vs):
                for b in vs[i + 1:]:
                    out.add(round(b - a, 6))

    def walk(o):
        if isinstance(o, dict):
            if isinstance(o.get("points"), list):
                group([p[1] for p in o["points"] if isinstance(p, (list, tuple)) and len(p) > 1][-8:])
            if isinstance(o.get("vals"), list):
                group(o["vals"])
            if "value" in o and "value2" in o:
                group([o["value"], o["value2"]])
            for k, v in o.items():
                if k not in ("details", "history", "source", "explain"):
                    walk(v)
        elif isinstance(o, (list, tuple)):
            for v in o:
                walk(v)
    walk({"h": rep.get("headline") or {}, "c": [{k: v for k, v in c.items() if k != "details"} for c in rep.get("charts", [])]})
    return out


def validate(paragraphs, rep, diffs=None):
    """(ok, unmatched numbers). A number matches a card value when they are the same quantity at the number's own rounding, whatever the scale it is written
    in (4,094,293 = 4.1 million = 4.09 on a card in millions; 59,531 million = 59.5 billion), the same scale logic as the verdict engine. The sign is not
    compared: the text says "انخفاض"."""
    vals = [abs(v) for v in card_numbers(rep)]
    diffs = chart_differences(rep) if diffs is None else diffs
    bad = []
    for s, sc in numbers_in(" ".join(paragraphs)):
        x = float(s.replace(",", "")) * sc
        d = len(s.split(".")[1]) if "." in s else 0
        tol = 0.5 * 10 ** (-d) * sc + 1e-9 * max(1.0, x)
        if not any(abs(v * f - x) <= tol for v in vals for f in FACTORS) and not any(abs(v - x) <= tol for v in diffs):
            bad.append(s + (" (x%g)" % sc if sc != 1 else ""))
    return (not bad), bad


# ---------------------------------------------------------------- store
def build(pdf_path):
    return select(extract(pdf_path))


def write_for_publication(pub, pdf_path=None):
    pdf = next((f for f in pub["files"] if f["type"] == "pdf"), None)
    if not pdf:
        return None
    if pdf_path is None:
        pdf_path = ROOT / "cache" / "pdf" / f"{pub['publication_id']}.pdf"
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        if not pdf_path.exists():
            req = urllib.request.Request(pdf["url"].replace(" ", "%20"), headers={"User-Agent": "gastat-data-monitor"})
            pdf_path.write_bytes(urllib.request.urlopen(req, timeout=90).read())
    import pymupdf
    sents, words = build(pdf_path)
    OUT.mkdir(parents=True, exist_ok=True)
    import os
    rec = dict(publication_id=str(pub["publication_id"]), title_en=pub.get("title_en", ""), release_date=pub["release_date"], pdf_url=pdf["url"],
               source="pdf", sentences=sents, words=words, extractor=f"pymupdf {pymupdf.version[0]}",
               extracted_in="github-actions" if os.environ.get("GITHUB_ACTIONS") else "local")
    (OUT / f"{pub['publication_id']}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    return rec


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] != "--all":
    s, w = build(sys.argv[1])
    print(w, "words")
    print("\n".join(s))


# ---------------------------------------------------------------- publishing on a card
PUBLISH = None                         # None: every card whose summary validates (the pilot on CPI and GDP was approved 2026-12-09)
SUMMARY_PROBLEMS = []                  # filled by attach(): hidden summaries that need a look (the collector turns them into an alert)
STATUS = {}                            # card id -> what happened (published, held back for the pilot, hidden and why)


def latest_edition(card_id, registry):
    from gastat import scope
    best = None
    for p in registry:
        f = scope.family(p)
        if f and f["id"] == card_id and str(p.get("status", "")).startswith("processed") and (best is None or p["release_date"] > best["release_date"]):
            best = p
    return best


def attach(rep, card_id, registry, quarantine_dir=None):
    """Validate the stored summary of the card's newest edition against the card and attach it (or record why not)."""
    pub = latest_edition(card_id, registry)
    st = dict(card=card_id, edition=pub["release_date"] if pub else None)
    STATUS[card_id] = st
    if not pub:
        st["state"] = "no edition"; return
    f = OUT / f"{pub['publication_id']}.json"
    if not f.exists():
        st["state"] = "hidden: no summary (the bulletin has no PDF or it could not be read)"; return
    rec = json.loads(f.read_text(encoding="utf-8"))
    q = (quarantine_dir or ROOT / "quarantine") / f"{pub['publication_id']}.json"
    tables = pub.get("tables") or {}
    if q.exists() or any(tables.get(k) for k in ("review", "fail", "quarantined_new_layout")):
        st["state"] = "hidden: the card has a table waiting for review"; return
    # the banner (the headline) must validate: a headline figure that is not on the card is the alarm. Every other sentence is checked on its own and left
    # out when it quotes a figure that is not on the card (a detail below levels 1 and 2), rather than published unchecked
    sents = rec["sentences"]
    diffs = chart_differences(rep)
    flags = [validate([x], rep, diffs) for x in sents]
    if sents and not flags[0][0]:
        bad = flags[0][1]
        st["state"] = f"hidden: the headline sentence quotes numbers not found on the card: {', '.join(bad)}"
        SUMMARY_PROBLEMS.append(f"summary of '{card_id}' ({pub['release_date']}) hidden: its headline sentence quotes numbers not on the card: {', '.join(bad)}")
        return
    keep = [x for x, (ok, _) in zip(sents, flags) if ok]
    st["left_out"] = len(sents) - len(keep)
    words = sum(len(x.split()) for x in keep)
    if words < MIN_WORDS or len(keep) < 2:
        st["state"] = f"hidden: too little validated text ({words} words)"; return
    rec = dict(rec, sentences=keep, words=words)
    if PUBLISH is not None and card_id not in PUBLISH:
        st["state"] = "validated, not shown yet (pilot)"; st["words"] = rec["words"]; return
    rep["summary"] = dict(title="نظرة سريعة", sentences=rec["sentences"], edition_date=pub["release_date"], source="من نشرة الهيئة العامة للإحصاء", pdf_url=rec["pdf_url"])
    st["state"] = "published"; st["words"] = rec["words"]


def write_all(registry):
    """Extract the summary of every card's newest edition from its PDF (downloads it when it is not cached)."""
    from gastat import scope
    out = {}
    for c in scope.CORE:
        pub = latest_edition(c["id"], registry)
        if not pub:
            continue
        try:
            rec = write_for_publication(pub)
            out[c["id"]] = None if rec is None else rec["words"]
        except Exception as e:  # noqa: BLE001
            out[c["id"]] = f"failed: {e}"
    return out


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "--all":
    reg = json.loads((ROOT / "registry" / "publications.json").read_text(encoding="utf-8"))["publications"]
    for k, v in write_all(reg if isinstance(reg, list) else list(reg.values())).items():
        print(k, v)


def ensure_latest(registry):
    """Extract the summary of every card's newest edition that has none yet (the collector runs this on every poll, so a summary is made inside the cloud run even
    when the edition was ingested before summaries existed). Returns the publication ids written."""
    from gastat import scope
    done = []
    for c in scope.CORE:
        pub = latest_edition(c["id"], registry)
        if pub and any(f["type"] == "pdf" for f in pub["files"]) and not (OUT / f"{pub['publication_id']}.json").exists():
            try:
                if write_for_publication(pub):
                    done.append(pub["publication_id"])
            except Exception as e:  # noqa: BLE001
                print("summary not extracted for", pub.get("title_en"), e)
    return done


# ---------------------------------------------------------------- «قراءة سريعة» (the home page)
QR_MIN_WORDS, QR_MAX_WORDS, QR_SECOND_MAX = 150, 700, 60
LINKS = {"prices": "", "growth": "وننتقل إلى النمو والإنتاج.", "trade": "ثم إلى التجارة والاستثمار الأجنبي.", "labour": "وفي سوق العمل:",
         "confidence": "وعن الثقة والتوقعات:", "tourism": "ونختم بالسياحة."}          # fixed linking phrases between the theme groups (no statement of ours)


def quick_read(reps, groups):
    """The home page reading: for each card with a published summary its banner sentence and the first following sentence of at most QR_SECOND_MAX words, grouped
    under the theme headings in the home page order, with the fixed linking phrases between groups. When the text passes QR_MAX_WORDS the longest second
    sentences are dropped first. Every sentence is validated again against its own card (the same validator)."""
    picks = []                              # (group index, card id, [sentences])
    for gi, g in enumerate(groups):
        for c in g["cards"]:
            rep = reps.get(c["id"])
            sm = rep and rep.get("summary")
            if not sm:
                continue
            ss = [s for s in sm["sentences"] if validate([s], rep)[0]]
            if not ss:
                continue
            second = next((s for s in ss[1:] if len(s.split()) <= QR_SECOND_MAX and re.search(r"\d", s)), None)      # a finding with a figure, not a definition
            picks.append(dict(group=gi, card=c["id"], name=c["name_ar"], first=ss[0], second=second))
    def total():
        return sum(len(p["first"].split()) + (len(p["second"].split()) if p["second"] else 0) for p in picks)
    while total() > QR_MAX_WORDS:
        cand = [p for p in picks if p["second"]]
        if not cand:
            break
        max(cand, key=lambda p: len(p["second"].split()))["second"] = None
    words = total()
    if words < QR_MIN_WORDS:
        return None
    out = []
    for gi, g in enumerate(groups):
        items = [dict(card=p["card"], name=p["name"], sentences=[p["first"]] + ([p["second"]] if p["second"] else [])) for p in picks if p["group"] == gi]
        if items:
            out.append(dict(id=g["id"], name_ar=g["name_ar"], link=LINKS.get(g["id"], ""), items=items))
    return dict(title="قراءة سريعة", groups=out, words=words,
                note="مختارة من «نظرة سريعة» في كل بطاقة، وهي من نص نشرات الهيئة العامة للإحصاء كما وردت، وتتجدد مع كل نشرة جديدة.")
