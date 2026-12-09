"""Scope of the monitor: an explicit allow-list of 13 core reports (owner decision, Nov 2026).

Every other publication is registered as metadata only (status out_of_scope, or phase2 for the reports planned next).
`ingest` says how much of a family is read: latest = the newest edition only (the file embeds its history),
all_2026 = every 2026 edition (the report has fewer than 8 periods in its latest file).
Wholesale prices and the non-oil trade editions are details of Prices and Trade, never cards of their own.
"""
import re

CORE = [
    # id, Arabic name, group, frequency, title regex (English title), exclude regex, ingest policy
    dict(id="cpi", prefix="consumer-price-index", name_ar="الرقم القياسي لأسعار المستهلك", group="prices", freq="monthly", rx=r"^Consumer Price Index", ingest="latest"),
    dict(id="ppi", prefix="producer-price-index-for", name_ar="الرقم القياسي لأسعار المنتجين", group="prices", freq="monthly", rx=r"^Producer Price Index", ingest="latest"),
    dict(id="avgprices", prefix="average-service-prices-for", name_ar="متوسطات أسعار السلع والخدمات", group="prices", freq="monthly", rx=r"^Average (service )?prices", ingest="all_2026"),
    dict(id="rei", prefix="real-estate-price-index", name_ar="الرقم القياسي لأسعار العقارات", group="prices", freq="quarterly", rx=r"^Real Estate Price Index", ingest="latest"),
    dict(id="gdp_flash", prefix="gdp-flash", name_ar="التقديرات السريعة للناتج المحلي", group="growth", freq="quarterly", rx=r"^GDP\s*-\s*Flash", ingest="latest"),
    dict(id="gdp_na", prefix="gdp-national-accounts", name_ar="الناتج المحلي والحسابات القومية", group="growth", freq="quarterly", rx=r"^(GDP and National Accounts|Gross Domestic Product)", ingest="latest"),
    dict(id="ipi", prefix="industrial-production-index-1", name_ar="الرقم القياسي للإنتاج الصناعي", group="growth", freq="monthly", rx=r"^Industrial Production Index", ingest="latest"),
    dict(id="trade", prefix="international-trade-in-goods", name_ar="التجارة الدولية للسلع", group="trade", freq="monthly", rx=r"^International Trade in Goods", ingest="latest"),
    dict(id="fdi", prefix="foreign-direct-investment", name_ar="الاستثمار الأجنبي المباشر", group="trade", freq="quarterly", rx=r"^Foreign Direct Investment", ingest="latest"),
    dict(id="labor", prefix="labor-market-statistics", name_ar="إحصاءات سوق العمل", group="labour", freq="quarterly", rx=r"^Labou?r Market Statistics", ingest="latest"),
    dict(id="bci", prefix="business-confidence-index-for", name_ar="مؤشر ثقة الأعمال", group="confidence", freq="monthly", rx=r"^Business Confidence Index", ingest="latest"),
    dict(id="cci", prefix="consumer-confidence-index", name_ar="مؤشر ثقة المستهلك", group="confidence", freq="quarterly", rx=r"^Consumer Confidence Index", ingest="latest"),
    dict(id="tis", prefix="international-trade-in-services", name_ar="التجارة الدولية في الخدمات", group="trade", freq="quarterly", rx=r"^International Trade in Services", ingest="latest"),
    dict(id="wrt", prefix="wholesale-retail-trade", name_ar="إحصاءات تجارة الجملة والتجزئة", group="trade", freq="quarterly", rx=r"^Wholesale and Retail Trade", ingest="latest"),
    dict(id="rbl", prefix="register-labour-market", name_ar="سوق العمل من السجلات الإدارية", group="labour", freq="quarterly", rx=r"^Register-based Labou?r", ingest="latest"),
    dict(id="umrah", prefix="umrah-statistics", name_ar="إحصاءات العمرة", group="tourism", freq="quarterly", rx=r"^Umrah Statistics", ingest="latest"),
    dict(id="tourism", prefix="tourism-establishments", name_ar="إحصاءات منشآت السياحة", group="tourism", freq="quarterly", rx=r"^Tourism Establishments Statistics", ingest="latest"),
]
DETAIL = [dict(id="nonoil", prefix="non-oil-trade", name_ar="التجارة غير النفطية", parent="trade", freq="monthly", rx=r"^Non oil International trade in goods", ingest="latest"),
          dict(id="wpi", prefix="wholesale-price-index", name_ar="الرقم القياسي لأسعار الجملة", parent="ppi", freq="monthly", rx=r"^Wholesale Price Index", ingest="latest"),
          dict(id="ccia", prefix="consumer-confidence-index", name_ar="مؤشر ثقة المستهلك (إصدار 2025 السنوي، السلسلة الزمنية)", parent="cci", freq="annual", rx=r"^Consumer Confidence Index", ingest="latest"),
          dict(id="tisa", prefix="international-trade-in-services-annual", name_ar="التجارة الدولية في الخدمات (سنوي)", parent="tis", freq="annual", rx=r"^International Trade in Services", ingest="latest")]
PHASE2 = []    # Phase C, one family per batch: tis (C1), wrt (C2) and rbl (C3) are already in CORE


def dataset_prefix(p):
    """Stable dataset-id prefix of a publication's family, so every edition lands in the same datasets."""
    f = family(p)
    return f["prefix"] if f else None


def family(p):
    """Return the CORE or DETAIL entry a publication belongs to, or None."""
    t = p.get("title_en", "")
    for f in CORE + DETAIL:
        if re.search(f["rx"], t, re.I) and p.get("frequency") == f["freq"]:
            return f
    return None


def in_scope(p):
    return family(p) is not None


def classify(p):
    """Scope status for the register: core/detail -> None (normal flow); phase2 or out_of_scope otherwise."""
    if family(p):
        return None
    t = p.get("title_en", "")
    return "phase2" if any(re.search(x, t, re.I) for x in PHASE2) else "out_of_scope"


_STOPW = {"لعام", "لشهر", "شهر", "للربع", "ربع", "الربع", "عام", "لسنه", "في", "من", "و", "حسب"}
_PERIOD = {"الاول", "الاولى", "الثاني", "الثانيه", "الثالث", "الثالثه", "الرابع", "الرابعه", "يناير", "فبراير", "مارس", "ابريل", "مايو", "يونيو", "يوليو", "اغسطس", "سبتمبر",
           "اكتوبر", "نوفمبر", "ديسمبر", "الاولي", "الثانى"}


def _title_tokens(t):
    from gastat.grid import norm
    return {w for w in norm(t).replace("/", " ").replace("-", " ").split() if w not in _STOPW and not w.isdigit() and len(w) > 2}


def renamed_edition(p, registered):
    """The core family a NOT-matched publication probably belongs to, or None: same frequency, and every word of its Arabic title (period words aside) already
    occurs in the titles of the family's ingested editions, with at least two words shared. GASTAT renamed the quarterly GDP edition from 'GDP and National
    Accounts' to 'Gross Domestic Product' in Q3 2026; the scope regex then matched nothing and the release would have waited for ever without a word. The
    collector raises an alert for every such publication."""
    if family(p):
        return None
    tp = _title_tokens(p.get("title_ar", "")) - _PERIOD
    if len(tp) < 2:
        return None
    for f in CORE + DETAIL:
        if f["freq"] != p.get("frequency"):
            continue
        known = set()
        for q in registered:
            if str(q.get("status", "")).startswith("processed") and (family(q) or {}).get("id") == f["id"]:
                known |= _title_tokens(q.get("title_ar", ""))
        if known and len(tp & known) >= 2 and tp <= known:
            return f
    return None


def domain_of(p, root=None):
    """The data folder of a publication: GASTAT's own domain when its listing carries one; otherwise the folder where its family's datasets already live (a listing
    entry may come without a domain category, as the November 2026 Business Confidence edition did: its data landed in data/None/ and the card never saw it);
    otherwise 'economic'."""
    import pathlib
    if p.get("domain_id"):
        return p["domain_id"]
    root = pathlib.Path(root) if root else pathlib.Path(__file__).resolve().parent.parent
    f = family(p)
    if f:
        for d in sorted((root / "data").glob(f"*/{f['prefix']}_*.parquet")):
            if d.parent.name != "None":
                return d.parent.name
    return "economic"
