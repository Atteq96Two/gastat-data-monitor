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


ARTIFACT_FIXES = {"فت عد": "فتعد", "وقس م": "وقسم", "قس م": "قسم"}        # words the font's kerning splits in two; each repair was read against the page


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
    t = re.sub(r"[٠-٩]", lambda m: str(ord(m.group()) - 0x660), text)
    t = t.replace("٫", ".").replace("٬", ",")
    out = []
    for m in re.finditer(r"(?<![\w.])(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?![\w])", t):
        s = m.group(1)
        if YEAR.match(s):
            continue
        out.append(s)
    return out


def validate(paragraphs, rep):
    """(ok, unmatched numbers). A number matches a card value when they agree at the number's own decimals (the sign is not compared: the text says "انخفاض")."""
    vals = card_numbers(rep)
    bad = []
    for s in numbers_in(" ".join(paragraphs)):
        x = float(s.replace(",", ""))
        d = len(s.split(".")[1]) if "." in s else 0
        tol = 0.5 * 10 ** (-d) + 1e-9
        # amounts are shown in other units on a card (billions for millions, the text says "4.1 مليون"): compare at ratios of 1000 as well
        if not any(abs(abs(v) - x) <= tol or abs(abs(v) / 1e3 - x) <= tol or abs(abs(v) / 1e6 - x) <= tol or abs(abs(v) * 1e3 - x) <= tol for v in vals):
            bad.append(s)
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
    rec = dict(publication_id=str(pub["publication_id"]), title_en=pub.get("title_en", ""), release_date=pub["release_date"], pdf_url=pdf["url"],
               source="pdf", sentences=sents, words=words, extractor=f"pymupdf {pymupdf.version[0]}")
    (OUT / f"{pub['publication_id']}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    return rec


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] != "--all":
    s, w = build(sys.argv[1])
    print(w, "words")
    print("\n".join(s))


# ---------------------------------------------------------------- publishing on a card
PUBLISH = {"cpi", "gdp_na"}            # pilot: the summaries are built and validated for every card but shown on these two until they are approved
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
    # the title and the lead must validate (a headline figure that is not on the card is the alarm); any other sentence quoting a figure that is not on the
    # card (a detail below levels 1 and 2) is left out rather than published unchecked
    sents = rec["sentences"]
    flags = [validate([x], rep) for x in sents]
    head = flags[:2]
    if any(not ok for ok, _ in head):
        bad = [n for ok, b in head for n in b]
        st["state"] = f"hidden: the title or lead quotes numbers not found on the card: {', '.join(bad)}"
        SUMMARY_PROBLEMS.append(f"summary of '{card_id}' ({pub['release_date']}) hidden: its headline sentences quote numbers not on the card: {', '.join(bad)}")
        return
    keep = [x for x, (ok, _) in zip(sents, flags) if ok]
    st["left_out"] = len(sents) - len(keep)
    words = sum(len(x.split()) for x in keep)
    if words < 40:
        st["state"] = f"hidden: too little validated text ({words} words)"; return
    rec = dict(rec, sentences=keep, words=words)
    if card_id not in PUBLISH:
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
