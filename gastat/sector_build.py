"""Round 10, step 1: map every distinct row/column label of the stored tables to sectors (catalog/sector_map.json), write catalog/sectors.json and the two review workbooks.

    python3 -I gastat/sector_build.py

Reads data/*/*.parquet (the tidy tables), catalog/catalog.json (periods, titles) and gastat/sectors.py (taxonomy, matcher). Nothing here fetches anything.

A label resolves in this order: not a sector dimension at all (month, region, age, country...) > an aggregate (total, GDP, value added) > GASTAT's own code (ISIC letter or
division, CPC, service code) > a concordance for product classifications (HS sections, SITC, CPC, BEC) > the Arabic whole-word matcher > unresolved (goes to the review sheet).
"""
import collections, datetime as dt, json, pathlib, re, sys

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from gastat import sectors as S, classify as CL, sector_rules as R   # noqa: E402
from gastat.grid import norm, MONTHS_AR                    # noqa: E402

OUT_SECTORS = ROOT / "catalog" / "sectors.json"
OUT_MAP = ROOT / "catalog" / "sector_map.json"
SECTIONS = [("gdp", "الناتج المحلي (الحجم والنمو)"), ("production", "الإنتاج"), ("prices", "الأسعار"), ("trade", "التجارة"), ("employment", "التوظيف (العدد)"),
            ("saudi_share", "نسبة السعوديين من العاملين"), ("employment_region", "التوظيف حسب المنطقة"), ("confidence", "الثقة")]
OTHER = ("other", "مؤشرات أخرى مرتبطة بالقطاع")
RANK = {"exact": 0, "sub_activity": 1, "part_of_broader_group": 2}


def fam(ds):
    return re.sub(r"_[\d\-A-Za-z]+$", "", ds)


# ------------------------------------------------------------------ which section a table belongs to
def sections_of(ds, title, n_sector_labels):
    """Sections (of the eight, plus 'other') a table can feed. Decided by family and the table's title, never by a label."""
    f = fam(ds)
    t = norm(title or "")
    if f == "gdp-national-accounts" or f == "gdp-flash_sheet" or f.startswith("gdp-flash"):
        return ["gdp"]
    if f.startswith("industrial-production"):
        return ["production"]
    if f.startswith(("producer-price", "wholesale-price", "consumer-price", "average-service-prices", "real-estate-price")):
        return ["prices"]
    if f.startswith(("international-trade", "non-oil-trade")):
        return ["trade"]
    if f.startswith("register-labour-market"):
        out = ["employment"]
        if norm("الجنسية") in t:
            out.append("saudi_share")
        if norm("المنطقة") in t:
            out.append("employment_region")
        return out
    if f.startswith("labor-market-statistics"):
        out = ["employment"] if n_sector_labels else []
        if n_sector_labels and norm("الجنسية") in t:
            out.append("saudi_share")
        return out
    if f.startswith("business-confidence"):
        return ["confidence"]
    if f.startswith("wholesale-retail-trade"):
        return ["production"] if "الإيرادات التشغيلية" in (title or "") else ["other"]
    if f.startswith(("tourism-establishments", "umrah", "foreign-direct", "consumer-confidence")):
        return ["other"]
    return ["other"]


# ------------------------------------------------------------------ concordances (product classifications): explicit, read against GASTAT's labels
def _m(*pairs):
    return [tuple(p) for p in pairs]


E, SUB, PART = "exact", "sub_activity", "part_of_broader_group"
# CPC Ver. 2.1 divisions (used by the wholesale price index and trade table 7-3); key = first two digits of the code, or the one-digit section
CPC = {
    "0": _m(("A", PART)), "01": _m(("A", SUB)), "02": _m(("A", SUB)), "03": _m(("A", SUB)), "04": _m(("A", SUB)),
    "1": _m(("B", PART), ("B_oil", PART), ("B_other", PART), ("D", PART), ("E", PART)),
    "11": _m(("B", SUB), ("B_other", SUB)), "12": _m(("B", SUB), ("B_oil", E)), "13": _m(("B", SUB), ("B_other", SUB)), "14": _m(("B", SUB), ("B_other", SUB)),
    "15": _m(("B", SUB), ("B_other", SUB)), "16": _m(("B", SUB), ("B_other", SUB)), "17": _m(("D", SUB)), "18": _m(("E", SUB)),
    "2": _m(("C", SUB)), "3": _m(("C", SUB)), "4": _m(("C", SUB)),
    "33": _m(("C", SUB)),
}
for _d in list(range(21, 30)) + list(range(31, 40)) + list(range(41, 50)):
    CPC.setdefault(str(_d), _m(("C", SUB)))

# SITC Rev. 4 divisions (trade table 7-1)
SITC = {"0": _m(("A", PART), ("C", PART)), "00": _m(("A", SUB)), "01": _m(("C", SUB)), "02": _m(("C", SUB), ("A", SUB)), "03": _m(("A", SUB), ("C", SUB)),
        "04": _m(("C", SUB)), "05": _m(("A", SUB)), "06": _m(("C", SUB)), "07": _m(("C", SUB)), "08": _m(("C", SUB)), "09": _m(("C", SUB)),
        "1": _m(("C", SUB)), "11": _m(("C", SUB)), "12": _m(("C", SUB)),
        "2": _m(("A", PART), ("B", PART), ("B_other", PART)), "21": _m(("A", SUB)), "22": _m(("A", SUB)), "23": _m(("A", SUB)), "24": _m(("A", SUB)), "25": _m(("C", SUB)),
        "26": _m(("A", SUB)), "27": _m(("B", SUB), ("B_other", SUB)), "28": _m(("B", SUB), ("B_other", SUB)), "29": _m(("A", SUB)),
        "3": _m(("B", PART), ("B_oil", PART), ("B_other", PART), ("C", PART)), "32": _m(("B", SUB), ("B_other", SUB)),
        "33": _m(("B", PART), ("B_oil", PART), ("C", PART)), "34": _m(("B", SUB), ("B_oil", SUB), ("D", PART)),
        "4": _m(("C", SUB)), "41": _m(("C", SUB)), "42": _m(("C", SUB)), "43": _m(("C", SUB)),
        "5": _m(("C", SUB)), "6": _m(("C", SUB)), "7": _m(("C", SUB)), "8": _m(("C", SUB))}
for _d in list(range(51, 60)) + list(range(61, 70)) + list(range(71, 80)) + [81, 82, 83, 84, 85, 87, 88, 89]:
    SITC.setdefault(str(_d), _m(("C", SUB)))

# BEC rev. 5 main categories (trade table 7-2, three digits: main category + use): the main category names a group of activities
BEC = {"1": _m(("A", PART), ("C", PART)), "2": _m(("B", PART), ("B_oil", PART), ("B_other", PART), ("C", PART), ("D", PART), ("E", PART)),
       "3": _m(("C", PART), ("F", PART)), "4": _m(("C", SUB)), "5": _m(("C", PART), ("H", PART)), "6": _m(("J", PART), ("C", PART)), "7": _m(("Q", PART), ("P", PART), ("R", PART), ("C", PART)), "8": _m(("O", PART))}

# HS sections, by GASTAT's section names (two spellings in the two trade workbooks); matched on normalised substrings, first hit wins
HS_RULES = [
    ("حيوانات حية", _m(("A", SUB))), ("الحيوانات ومنتجاتها", _m(("A", SUB))), ("منتجات نباتية", _m(("A", SUB))),
    ("دهون", _m(("C", SUB))), ("مواد غذائية", _m(("C", SUB))), ("منتجات صناعة الاغذية", _m(("C", SUB))),
    ("منتجات معدنية", _m(("B", PART), ("B_oil", PART), ("B_other", PART), ("C", PART))), ("المنتجات المعدنية", _m(("B", PART), ("B_oil", PART), ("B_other", PART), ("C", PART))),
    ("الصناعات الكيماوية", _m(("C", SUB))), ("لدائن", _m(("C", SUB))), ("جلود", _m(("C", SUB))), ("صلال", _m(("C", SUB))), ("خشب", _m(("C", SUB))),
    ("ورق", _m(("C", SUB))), ("نسجي", _m(("C", SUB))), ("الانسجه", _m(("C", SUB))), ("احذيه", _m(("C", SUB))), ("حجر", _m(("C", SUB))),
    ("لؤلؤ", _m(("B", PART), ("B_other", PART), ("C", PART))), ("معادن ثمينه", _m(("B", PART), ("B_other", PART), ("C", PART))),
    ("معادن عاديه", _m(("C", SUB))), ("الات", _m(("C", SUB))), ("آلات", _m(("C", SUB))), ("معدات نقل", _m(("C", SUB))), ("معدات النقل", _m(("C", SUB))), ("المعادن العاديه", _m(("C", SUB))), ("اجهزه للبصريات", _m(("C", SUB))), ("عربات", _m(("C", SUB))),
    ("بصريه", _m(("C", SUB))), ("اسلحه", _m(("C", SUB))), ("سلع ومنتجات مختلفه", _m(("C", SUB))), ("مصنوعات متنوعه", _m(("C", SUB))),
]
HS_PHRASES = ("الاقسام الاخرى",)

# international trade in services, by the table's own service codes (balance of payments classification)
SERVICES = {"1": _m(("I", PART)), "1.1": _m(("I", PART)), "1.2": _m(("I", PART)), "2": _m(("H", E)), "2.1": _m(("H", SUB)), "2.1.1": _m(("H", SUB)), "2.1.2": _m(("H", SUB)),
            "2.1.3": _m(("H", SUB)), "2.2": _m(("H", SUB)), "2.3": _m(("H", SUB)), "2.4": _m(("H", SUB)), "3": _m(("F", E)),
            "4": _m(("M", PART), ("N", PART)), "4.1": _m(("M", PART), ("N", PART), ("G", PART)), "4.2": _m(("M", SUB)), "4.3": _m(("M", SUB)),
            "5": _m(("K", E)), "5.1": _m(("K", SUB)), "5.2": _m(("K", SUB)), "7": _m(("C", SUB)), "8": _m(("O", E)),
            "9": _m(("K", SUB)), "9.1": _m(("K", SUB)), "9.2": _m(("K", SUB)), "9.3": _m(("K", SUB)),
            "10": _m(("R", PART), ("P", PART), ("Q", PART)), "10.2.1": _m(("Q", SUB)), "10.2.2": _m(("P", SUB)), "10.1": _m(("R", SUB)), "10.1.1": _m(("R", SUB)), "10.1.2": _m(("J", SUB), ("R", SUB)),
            "11": _m(("J", E)), "11.1": _m(("J", SUB)), "11.2": _m(("J", SUB)), "11.3": _m(("J", SUB))}

# consumer price index: GASTAT's divisions and the services inside them (goods items are consumer goods, not a sector's output)
CPI_NAMES = [
    ("المطاعم وخدمات الاقامه", _m(("I", E))), ("خدمات الاقامه", _m(("I", SUB))), ("المطاعم", _m(("I", SUB))), ("المقاهي", _m(("I", SUB))), ("الوجبات", _m(("I", SUB))),
    ("خدمات التعليم", _m(("P", E))), ("التعليم", _m(("P", SUB))),
    ("الصحه", _m(("Q", PART))), ("الادويه", _m(("Q", SUB))), ("خدمات المرضى", _m(("Q", SUB))), ("خدمات المستشفيات", _m(("Q", SUB))), ("خدمات طبيه", _m(("Q", SUB))),
    ("التامين والخدمات الماليه", _m(("K", E))), ("التامين", _m(("K", SUB))), ("الخدمات الماليه", _m(("K", SUB))),
    ("المعلومات والاتصالات", _m(("J", PART))), ("خدمات الاتصالات", _m(("J", SUB))), ("خدمات المعلومات", _m(("J", SUB))),
    ("الترفيه والرياضه والثقافه", _m(("R", PART))), ("الخدمات الترفيهيه والرياضيه", _m(("R", SUB))), ("الخدمات الرياضيه", _m(("R", SUB))), ("الخدمات الثقافيه", _m(("R", SUB))),
    ("خدمات نقل الركاب", _m(("H", SUB))), ("نقل الركاب", _m(("H", SUB))), ("خدمات النقل", _m(("H", SUB))), ("خدمات البريد", _m(("H", SUB))),
    ("النقل", _m(("H", PART), ("G", PART))),
    ("الايجارات الفعليه", _m(("L", SUB))), ("الايجارات", _m(("L", SUB))), ("الايجار", _m(("L", SUB))),
    ("الكهرباء والغاز وانواع الوقود الاخرى", _m(("D", PART))), ("الكهرباء", _m(("D", SUB))), ("الغاز", _m(("D", SUB))),
    ("امدادات المياه", _m(("E", SUB))), ("جمع النفايات", _m(("E", SUB))), ("تجميع مياه الصرف الصحي", _m(("E", SUB))),
    ("السكن والمياه والكهرباء والغاز وانواع الوقود الاخرى", _m(("L", PART), ("D", PART), ("E", PART), ("F", PART))),
    ("الصيانه والاصلاح", _m(("F", PART), ("S", PART))), ("تنظيف وإصلاح وخياطة وتأجير الملابس", _m(("S", SUB))), ("تنظيف واصلاح وخياطه وتاجير الملابس", _m(("S", SUB))),
    ("العنايه الشخصيه والحمايه الاجتماعيه والسلع والخدمات الاخرى", _m(("S", PART), ("K", PART), ("N", PART))),
    ("العنايه الشخصيه", _m(("S", SUB))), ("الحمايه الاجتماعيه", _m(("O", PART))),
]


def _n(s):
    return norm(s or "")


def _code(raw):
    raw = str(raw or "").strip()
    if "|" in raw:
        raw = raw.split("|")[-1]
    return raw.strip("'\" ")


# ------------------------------------------------------------------ noise detection (labels that are not a sector dimension)
_REG = {_n(v) for v in CL.REGIONS.values()} | {_n(k) for k in CL.REGION_ALIAS} | {_n("المدينة المنوره"), _n("المدينة المنورة"), _n("المنطقة الشرقية"), _n("الشرقية"), _n("جميع المناطق"), _n("الحدود الشماليه")}
_MEAS = ("الارقام القياسيه", "الاوزان", "الوزن", "معدل", "نسبه", "نسبة", "متوسط", "التوزيع النسبي", "القيمه", "الكميه", "المبيعات", "العدد", "الاجمالي", "الإجمالي",
         "ذكور", "اناث", "إناث", "سعودي", "السعوديين", "السعوديون", "غير السعوديين", "الجنسيه", "الجنس", "يناير", "فبراير", "الربع", "سنوي", "annual", "q1", "q2", "q3", "q4")
_MONTHS = {_n(m) for m in MONTHS_AR} | {_n(m) for m in ("يناير", "فبراير", "مارس", "أبريل", "ابريل", "مايو", "يونيو", "يوليو", "أغسطس", "اغسطس", "سبتمبر", "أكتوبر", "اكتوبر", "نوفمبر", "ديسمبر", "الربع الأول", "الربع الثاني", "الربع الثالث", "الربع الرابع", "سنوي")}


_MEASURE = re.compile(r"^(الوزن|الأوزان|المؤشر$|الرقم القياسي(?! العام)|الأرقام القياسية|معدل التغير|معدل التغيّر|نسبة التغ|نسبة الصادرات|معدل التبادل|الميزان التجاري|حجم التجارة|إجمالي الصادرات|إجمالي الواردات|الصادرات|الواردات|صادرات|واردات|إعادة|دول أخرى|Index Value|جوي|بحري|بري|الفئات العمرية|المؤشر)")


def noise_reason(label, family):
    lab = (label or "").replace("ـ", "").strip()
    if _MEASURE.match(lab):
        return "measure, period or flow label (not a sector)"
    n = _n(label)
    plain = re.sub(r"[^\w\s]", " ", n).strip()
    if not plain or not re.search(r"[؀-ۿ]", plain):
        return "number or Latin text only"
    if plain in _MONTHS or re.match(r"^\d{4}\b", plain):
        return "period"
    if plain in _REG or n in _REG:
        return "administrative region"
    if re.match(r"^(\d+\s*[-–]\s*\d+|\d+\s*\+|\+\s*\d+)$", plain) or "سن العمل" in plain or plain.startswith(("الشباب", "الافراد في سن")):
        return "age group"
    if any(k in plain for k in ("ذكور", "اناث")) and len(plain.split()) <= 2:
        return "gender (owner exclusion)"
    return None


AGGREGATE = {_n(x) for x in ("الإجمالي", "الاجمالي", "الرقم القياسي العام", "الناتج المحلي الإجمالي", "القيمة المضافة الإجمالية", "صافي الضرائب على المنتجات", "المتوسط السنوي",
                              "الأنشطة غير النفطية", "الأنشطة الاقتصادية الأخرى", "الطلب المحلي النهائي", "الرقم القياسي حسب الأنشطة النفطية والغير نفطية", "الرقم القياسي لأسعار الطاقة",
                              "المجموع دون الطاقة", "الرقم القياسي للطاقة", "الأقسام الأخرى", "الأنشطة الأخرى", "غير مبين", "غير محدد", "الإجمالي العام")}
_AGG_SUB = ("الناتج المحلي الإجمالي", "القيمة المضافة الإجمالية", "صافي الضرائب", "الرقم القياسي العام", "الإنفاق الاستهلاكي", "تكوين رأس المال", "التغير في المخزون", "صافي الصادرات",
            "صادرات السلع والخدمات", "واردات السلع والخدمات", "الاستهلاك", "الأنشطة غير النفطية", "القطاع غير النفطي", "القطاع النفطي", "القطاع الحكومي", "القطاع الخاص")


_DIMWORDS = {_n(x) for x in ("الجنسية", "الجنس", "الإجمالي", "الاجمالي", "السعوديين", "السعوديون", "غير السعوديين", "ذكور", "الذكور", "اناث", "الاناث", "إناث", "الإناث",
                              "الأرقام القياسية", "الارقام القياسية", "المنطقة الإدارية", "المنطقة الادارية", "الفئات العمرية", "المهن", "الأوزان", "الاوزان", "سعودي", "غير سعودي")}


def core_label(label):
    """A compound label «category / nationality / gender» without its generic dimension pieces; '' when nothing but dimension words is left."""
    ps = [p.strip() for p in re.split(r"\s+/\s+|\s*\|\s*", label) if p.strip()]
    keep = []
    for p in ps:
        ar = re.sub(r"\s*[A-Za-z][A-Za-z ]*$", "", p).strip()
        if not ar or _n(ar) in _DIMWORDS or re.search(r"الأوزان|الارقام القياسيه|الأرقام القياسية", ar):
            continue
        keep.append(p)
    return " / ".join(keep)


# ------------------------------------------------------------------ the resolver
class Res(dict):
    pass


def _gdp_letter(label):
    m = re.match(r"^\s*(هـ+|[أبجدوزحطيكلمنسعفصق])\s*(?:ـ\s*(\d+))?\s*/\s*(.+)$", label or "")
    if not m:
        return None
    letter = "هـ" if m.group(1).startswith("هـ") else m.group(1)
    sec = S.GASTAT_LETTERS.get(letter)
    if not sec:
        return None
    out = []
    if m.group(2):
        out.append((sec, SUB, f"GASTAT code {letter} ـ {m.group(2)}"))
        if sec == "B":
            out.append(("B_oil" if m.group(2) == "1" else "B_other", E, f"GASTAT code {letter} ـ {m.group(2)}: oil and gas" if m.group(2) == "1" else f"GASTAT code {letter} ـ {m.group(2)}: other mining"))
    else:
        out.append((sec, E, f"GASTAT letter {letter}"))
    return out


def resolve(family, label, code="", group="", ctx=None):
    """-> dict(status, matches=[(sector, type, basis)], note). status: mapped | not_sector | aggregate | unresolved | classification_without_sector."""
    ctx = ctx or {}
    label_s = re.sub(r"\s+", " ", (label or "").strip())
    if not label_s:
        return Res(status="not_sector", matches=[], note="empty")
    if " / " in label_s and not _gdp_letter(label_s) and not family.startswith(("gdp", "wholesale-retail", "business")):
        c = core_label(label_s)
        if not c:
            return Res(status="not_sector", matches=[], note="nationality / gender / total only")
        label_s = c
    n = _n(label_s)
    if re.search(r"غير مصنف|لم تصنف|معاملات وسلع خاصه", n):
        return Res(status="aggregate", matches=[], note="residual / unclassified goods")
    if n.startswith(("الارقام القياسيه", "الارقم القياسيه")) or "القياس" in n.split("/")[0] and "سبتمبر" in n:
        return Res(status="not_sector", matches=[], note="measure, period or flow label (not a sector)")
    f = family
    code = _code(code)
    # 1. things that are not a sector dimension
    if f.startswith(("international-trade-in-goods", "non-oil-trade")) and label_s in ctx.get("trade_dims", {}):
        return Res(status="not_sector", matches=[], note=ctx["trade_dims"][label_s])
    r = noise_reason(label_s, f)
    if r:
        return Res(status="not_sector", matches=[], note=r)
    # 2. GASTAT's own codes
    g = _gdp_letter(label_s)
    if g and f.startswith(("gdp", "producer-price", "industrial")):
        return Res(status="mapped", matches=g, note="")
    if f.startswith(("industrial-production", "producer-price")):
        if re.fullmatch(r"[A-Z]\d{2}", code):
            sec = code[0]
            dv = int(code[1:])
            return Res(status="mapped", matches=[(m[0], m[1], f"GASTAT code {code}") for m in S.division_sectors(dv)], note="")
        if re.fullmatch(r"\d{1,2}", code) and code.lstrip("0") != "":
            dv = int(code)
            ms = S.division_sectors(dv)
            if ms:
                return Res(status="mapped", matches=[(m[0], m[1], f"ISIC division {code:0>2}") for m in ms], note="")
        if code in S.GASTAT_LETTERS:
            sec = S.GASTAT_LETTERS[code]
            return Res(status="mapped", matches=[(sec, E, f"GASTAT letter {code}")], note="")
    if f.startswith("wholesale-retail-trade"):
        m = re.match(r"^(\d{2})\s*/", label_s)
        if m:
            return Res(status="mapped", matches=[("G", SUB, f"ISIC division {m.group(1)}")], note="")
        if n.startswith(_n("الرقم القياسي العام")):
            return Res(status="mapped", matches=[("G", E, "family: the index of wholesale and retail trade activities")], note="")
        if "السيارات" in label_s:
            return Res(status="mapped", matches=[("G", SUB, "car sales")], note="")
    # 3. oil / government activities (GASTAT's oil / non-oil / government split of the economy)
    if re.search(r"الأنشطة النفطية|القطاع النفطي", label_s) and not re.search(r"غير|غير النفطية", label_s):
        return Res(status="mapped", matches=[("B_oil", PART, "oil activities: GASTAT groups crude oil and gas with oil refining"), ("B", PART, "oil activities"), ("C", PART, "oil activities include oil refining")], note="oil activities group")
    if re.search(r"الأنشطة الحكومية|القطاع الحكومي|الخدمات الحكومية", label_s) and f.startswith(("gdp",)):
        return Res(status="mapped", matches=[("O", PART, "government producers: public administration with the education and health that governments provide"), ("P", PART, "government producers"), ("Q", PART, "government producers")], note="government activities group")
    # 4. aggregates
    if n in AGGREGATE or any(_n(a) in n for a in _AGG_SUB) and not _gdp_letter(label_s):
        return Res(status="aggregate", matches=[], note="economy-wide or demand-side aggregate: never mapped to a sector")
    # 5. product classifications
    if f.startswith(("international-trade-in-goods", "non-oil-trade")):
        ds = ctx.get("dataset", "")
        if ds.endswith("_7-1") or ds.endswith("7-1"):
            ms = SITC.get(code)
            if ms:
                return Res(status="mapped", matches=[(a, b, f"SITC Rev.4 {code}") for a, b in ms], note="")
        if ds.endswith("7-3"):
            ms = CPC.get(code)
            if ms:
                return Res(status="mapped", matches=[(a, b, f"CPC {code}") for a, b in ms], note="")
        if ds.endswith("7-2"):
            if code and code[0] in BEC and len(code) <= 3:
                return Res(status="mapped", matches=[(a, b, f"BEC main category {code[0]}") for a, b in BEC[code[0]]], note="")
        if re.search(r"7-[4-8]$", ds):
            return Res(status="classification_without_sector", matches=[], note="product-use / technology / food-category classification: no ISIC link in GASTAT's table")
        if re.search(r"(12|13|14)-[12]$", ds) or "الأقسام الرئيسية" in label_s or ds.endswith(("_2", "_6-1", "_6-2")):
            for key, ms in HS_RULES:
                if _n(key) in n:
                    return Res(status="mapped", matches=[(a, b, f"HS section by name ({key})") for a, b in ms], note="")
            if n in {_n(x) for x in HS_PHRASES} or "غير مصنف" in label_s or "لم تصنف" in label_s or n.endswith(_n("الأقسام الأخرى")):
                return Res(status="aggregate", matches=[], note="residual / unclassified goods")
            if "تحف فنيه" in n:
                return Res(status="unresolved", matches=[("R", PART, "HS section XXI works of art and antiques: closest ISIC activity is arts (R), but the table counts goods")], note="goods classification with no clear activity")
            return Res(status="unresolved", matches=[], note="HS section name not in the concordance")
    if f.startswith("wholesale-price-index"):
        c = code.lstrip("'")
        if c == "1":            # «الركازات والمعادن» (ores and minerals): the mining division of a goods price index; electricity and water are not in it
            return Res(status="mapped", matches=[("B", PART, "WPI division 1 (ores and minerals)"), ("B_oil", PART, "WPI division 1 (ores and minerals)"), ("B_other", PART, "WPI division 1 (ores and minerals)")], note="")
        if c in ("-1", ""):
            pass
        elif c.isdigit():
            key = c[:2] if len(c) >= 2 else c
            ms = CPC.get(key) or CPC.get(c[:1])
            if ms:
                return Res(status="mapped", matches=[(a, (SUB if len(c) > 2 else b), f"CPC {c}") for a, b in ms], note="")
    if f.startswith("international-trade-in-services"):
        guess = {"الشخصيه": ("R", "personal, cultural and recreational services"), "ترفيهيه": ("R", "personal, cultural and recreational services"), "السمعيه": ("J", "audiovisual products licences"),
                 "امتيازات": ("M", "franchise and trademark licence fees"), "الملكيه الفكريه": ("M", "charges for the use of intellectual property"), "الصيانه والاصلاح": ("S", "maintenance and repair services")}
        for k, (sec, why) in guess.items():
            if k in n and code not in SERVICES:
                return Res(status="unresolved", matches=[(sec, PART, "BoP services item: " + why)], note="services item whose ISIC home is not stated")
        ms = SERVICES.get(code)
        if ms:
            return Res(status="mapped", matches=[(a, b, f"balance-of-payments services code {code}") for a, b in ms], note="")
        if n in {_n("الإجمالي")}:
            return Res(status="aggregate", matches=[], note="total")
    if f.startswith("consumer-price-index") or f.startswith("average-service-prices"):
        for key, ms in CPI_NAMES:
            if _n(key) == n or (len(key.split()) >= 2 and _n(key) in n):
                return Res(status="mapped", matches=[(a, b, f"CPI/COICOP service or division ({key})") for a, b in ms], note="")
        for key, ms in CPI_NAMES:
            if len(key.split()) == 1 and S.contains_phrase(S.words(label_s), key):
                return Res(status="mapped", matches=[(a, b, f"CPI/COICOP service word ({key})") for a, b in ms], note="")
        return Res(status="consumer_good", matches=[], note="consumer goods and other items: not a sector's output")
    if f.startswith("real-estate-price"):
        if n == _n("الرقم القياسي العام"):
            return Res(status="mapped", matches=[("L", E, "family: real estate price index")], note="")
        return Res(status="mapped", matches=[("L", SUB, "real estate type")], note="")
    if f.startswith("business-confidence"):
        if "التشييد" in label_s:
            return Res(status="mapped", matches=[("F", E, "BCI construction sector")], note="")
        if "الصناعة" in label_s:
            return Res(status="unresolved", matches=[("C", PART, "BCI industry sector (scope not defined in the tables)")], note="GASTAT does not say which ISIC sections its «industry sector» covers")
        if "الخدمات" in label_s:
            return Res(status="unresolved", matches=[], note="GASTAT does not say which ISIC sections its «services sector» covers")
    if f.startswith("business-confidence") and "العام" in label_s:
        return Res(status="aggregate", matches=[], note="economy-wide index")
    if f.startswith(("foreign-direct", "tourism-establishments", "umrah", "consumer-confidence")):
        return Res(status="not_sector", matches=[], note="no sector dimension in this table")
    # 6. Arabic whole-word matcher
    ms = S.match_text(label_s)
    if ms:
        return Res(status="mapped", matches=ms, note="")
    # a label in the text families that is a category label with no sector reading
    return Res(status="unresolved", matches=[], note="")


# ------------------------------------------------------------------ build
GATE_FAMILIES = ("labor-market-statistics", "register-labour-market")        # a label there is a sector only inside a table whose dimension IS the activity
GROUP_FAMILIES = ("average-service-prices-for",)


def read_tables():
    cat = {d["dataset_id"]: d for d in json.loads((ROOT / "catalog" / "catalog.json").read_text(encoding="utf-8"))["datasets"]}
    tabs = {}
    for f in sorted((ROOT / "data").glob("*/*.parquet")):
        if f.stem in cat:
            tabs[f.stem] = pd.read_parquet(f, columns=["row_code", "row_label_ar", "col_label_ar", "row_group", "col_code"])
    return cat, tabs


def units_of(d, with_groups=False):
    """Distinct label occurrences of a table: {(label, axis): code}."""
    out = {}
    for r in d[["row_label_ar", "row_code"]].drop_duplicates().itertuples(index=False):
        out.setdefault((str(r.row_label_ar or "").strip(), "row"), r.row_code)
    for r in d[["col_label_ar", "col_code"]].drop_duplicates().itertuples(index=False):
        out.setdefault((str(r.col_label_ar or "").strip(), "col"), r.col_code)
    if with_groups:
        for g in d["row_group"].dropna().unique():
            g = re.sub(r"\s*[A-Za-z].*$", "", str(g)).strip()
            if g:
                out.setdefault((g, "group"), "")
    return out


def pieces(label):
    ps = [p.strip() for p in re.split(r"\s+/\s+|\s*\|\s*", label) if p.strip()]
    return ps if len(ps) > 1 else []


HIGH_BASIS = ("GASTAT code", "GASTAT letter", "ISIC division", "name", "family:", "CPC", "SITC", "balance-of-payments", "child of", "car sales", "real estate type", "BCI construction")


def confidence_of(basis, n_sectors_in_label):
    if any(basis.startswith(b) for b in HIGH_BASIS) and "several sectors" not in basis:
        return "high"
    return "medium"


AUDIT = []


def clean_label(s_):
    return re.sub(r"\s*\(R\d+C\d+\)\s*$", "", str(s_ or "")).replace("ـ", "").strip()


def build():
    AUDIT.clear()
    cat, tabs = read_tables()
    trade_dims = {}
    for ds in tabs:
        m = re.search(r"(international-trade-in-goods|non-oil-trade)_(3|4|5|6-1|6-2)$", ds)
        if not m:
            continue
        kind = {"3": "country group", "4": "country", "5": "transport mode or customs port", "6-1": "country", "6-2": "country"}[m.group(2)]
        d = tabs[ds]
        labs = set(d["row_label_ar"].astype(str)) if m.group(2).startswith("6") else set(d["row_label_ar"].astype(str)) | set(d["col_label_ar"].astype(str))
        for l in labs:
            l = l.strip()
            if l and not re.search(r"صادرات|واردات|Export|Import|الإجمالي|الاجمالي|القيمه|القيمة", l):
                trade_dims.setdefault(l, kind)
    labels = {}
    for ds, d in tabs.items():
        f = fam(ds)
        for (lab, axis), code in units_of(d, with_groups=f in GROUP_FAMILIES).items():
            rec = labels.setdefault((f, lab), dict(family=f, label=lab, datasets=collections.OrderedDict(), codes={}))
            rec["datasets"][ds] = axis
            if _code(code):
                rec["codes"][ds] = _code(code)
    ctx0 = dict(trade_dims=trade_dims)
    per_label = {}
    for key, rec in labels.items():
        f, lab = key
        per = []
        for ds, axis in rec["datasets"].items():
            code = rec["codes"].get(ds, "")
            ctx = dict(ctx0, dataset=ds)
            r = resolve(f, lab, code, "", ctx)
            if axis == "group" and f in GROUP_FAMILIES and r["status"] in ("consumer_good", "unresolved"):
                if "الانشائيه" in _n(lab) or "إنشائية" in lab:
                    r = Res(status="mapped", matches=[("F", SUB, "construction materials group in the average-prices tables")], note="")
            per.append((ds, r))
        per_label[key] = per
    # a text-matched label counts as a sector only inside a table whose dimension is the activity (>= 5 distinct sectors named by their name or a code)
    gate = collections.defaultdict(set)
    for key, per in per_label.items():
        for ds, r in per:
            if r["status"] == "mapped":
                for sec, mt, basis in r["matches"]:
                    if mt == "exact" and not SECTOR_CHILD(sec):
                        gate[ds].add(sec)
    bearing = {ds for ds, secs in gate.items() if len(secs) >= 5}
    results = {}
    for key, per in per_label.items():
        f, lab = key
        keep = []
        for ds, r in per:
            if f in GATE_FAMILIES and ds not in bearing:
                r = Res(status="not_sector", matches=[], note="this table's dimension is not the economic activity (education, occupation, age, region, sector type...)")
            elif r["status"] == "mapped":                  # Round 11: a wider group stands for a sector only when it contains the activity (gastat/sector_rules.py)
                ok = []
                for sec, mt, basis in r["matches"]:
                    if mt == PART:
                        kept, why = R.allowed(f, clean_label(lab), basis, sec)
                        AUDIT.append(dict(sector=sec, family=f, label=lab, basis=basis, kept=kept, why=why))
                        if not kept:
                            continue
                    ok.append((sec, mt, basis))
                if len(ok) != len(r["matches"]):
                    r = Res(status="mapped" if ok else "classification_without_sector", matches=ok,
                            note=r["note"] if ok else "the wider group does not contain any activity of the sector map (gastat/sector_rules.py)")
            keep.append((ds, r))
        statuses = [r["status"] for _, r in keep]
        matches = {}
        guesses = {}
        for ds, r in keep:
            if r["status"] == "unresolved":
                for sec, mt, basis in r["matches"]:
                    guesses.setdefault(sec, (mt, basis, ds))
                continue
            for sec, mt, basis in r["matches"]:
                cur = matches.get(sec)
                if cur is None or RANK[mt] < RANK[cur[0]]:
                    matches[sec] = (mt, basis, ds)
        if matches:
            status = "mapped"
        elif "unresolved" in statuses:
            status = "unresolved"
        else:
            status = next((s_ for s_ in ("aggregate", "consumer_good", "classification_without_sector", "not_sector") if s_ in statuses), "not_sector")
        results[key] = dict(status=status, matches=matches, guesses=guesses, notes=sorted({r["note"] for _, r in keep if r["note"]}), per=keep)
    return cat, tabs, labels, results, bearing


def SECTOR_CHILD(sec):
    return bool(S.SECTOR_BY_ID[sec].get("parent"))


def pkey(p):
    p = str(p)
    m = re.match(r"^(\d{4})(?:-Q(\d)|-(\d{2}))?$", p)
    if not m:
        return (0, 0)
    return (int(m.group(1)), int(m.group(2) or m.group(3) or 0))


def definition_line(sec_id):
    d = json.loads((ROOT / "registry" / "isic4_definitions_un.json").read_text(encoding="utf-8"))
    letter = S.SECTOR_BY_ID[sec_id]["isic"]
    txt = d.get(letter, {}).get("definition_en", "")
    if sec_id in ("B_oil", "B_other"):
        txt = {"B_oil": "Extraction of crude petroleum and natural gas (ISIC division 06), with the support activities for petroleum and gas extraction (09.1).",
               "B_other": "Mining of coal and lignite (05), metal ores (07) and other mining and quarrying (08), with their support activities (09.9)."}[sec_id]
        return txt, "ISIC Rev. 4 divisions 05-09 (UN Statistics Division); the oil / other split follows the divisions"
    if not txt or txt.startswith("See class"):
        txt = {"T": "No section-level note in ISIC Rev. 4: the section covers divisions 97 (households as employers of domestic personnel) and 98 (undifferentiated goods- and services-producing activities of households for own use).",
               "U": "Activities of extraterritorial organizations and bodies such as the United Nations and its specialized agencies, regional bodies, the European Community, OECD and OPEC (ISIC class 9900)."}.get(sec_id, txt)
    first = re.split(r"(?<=[a-z\)])\.\s+(?=[A-Z])", txt)[0]
    return first, SOURCE_UN_FMT % letter


SOURCE_UN_FMT = S.SOURCE_UN


# ------------------------------------------------------------------ outputs
def latest_periods(tabs_ids):
    """{(dataset, label): last period with a value}, for the given datasets."""
    out = {}
    for ds in tabs_ids:
        f = next((ROOT / "data").glob(f"*/{ds}.parquet"))
        d = pd.read_parquet(f, columns=["row_label_ar", "col_label_ar", "period", "value"])
        d = d[d["value"].notna()]
        for col in ("row_label_ar", "col_label_ar"):
            g = d.groupby(col)["period"].agg(lambda x: max(x, key=pkey))
            for lab, per in g.items():
                k = (ds, str(lab).strip())
                if k not in out or pkey(per) > pkey(out[k]):
                    out[k] = per
    return out


def sections_for(ds, cat):
    title = cat[ds].get("title_ar", "")
    f = fam(ds)
    return sections_of(ds, title, 1)


def reason_empty(sec, section):
    """Why a sector has nothing in a section, from what the source publishes (not from our code)."""
    iid = sec["id"]
    isic = sec["isic"]
    if section == "gdp":
        return "GASTAT's GDP tables do not publish this activity separately (they show the oil / non-oil / government totals and the activities they list)"
    if section == "production":
        return "GASTAT's industrial production index covers mining, manufacturing, electricity and water only; this activity is outside its scope"
    if section == "prices":
        return "GASTAT's producer and wholesale price indices cover goods-producing activities only; the CPI services items map to no division of this sector"
    if section == "trade":
        return "no product group or services category in GASTAT's trade tables maps to this activity"
    if section == "employment":
        return "no activity breakdown of employment in the stored tables names this activity"
    if section == "saudi_share":
        return "the stored nationality-by-activity tables do not name this activity"
    if section == "employment_region":
        return "the stored region-by-activity table does not name this activity"
    if section == "confidence":
        return "GASTAT's business confidence index covers industry, services and construction only"
    return ""


def write_outputs():
    cat, tabs, labels, results, bearing = build()
    secs = {s["id"]: s for s in S.SECTORS}
    order = [s["id"] for s in S.SECTORS]
    # datasets that carry a mapped label of the sector
    by_sec = collections.defaultdict(lambda: collections.defaultdict(list))        # sector -> dataset -> [(label, match_type, basis)]
    for (f, lab), r in results.items():
        if r["status"] != "mapped":
            continue
        for sec, (mt, basis, via) in r["matches"].items():
            for ds, rr in r["per"]:
                if any(m[0] == sec for m in rr["matches"]):
                    by_sec[sec][ds].append((lab, next(m[1] for m in rr["matches"] if m[0] == sec), next(m[2] for m in rr["matches"] if m[0] == sec)))
    used = sorted({ds for sec in by_sec.values() for ds in sec})
    lp = latest_periods(used)
    section_ids = [s[0] for s in SECTIONS] + [OTHER[0]]
    section_ar = dict(SECTIONS + [OTHER])
    rows = []
    for sid in order:
        sec = secs[sid]
        for section in section_ids:
            tabs_hit = {}
            for ds, items in by_sec[sid].items():
                if section in sections_for(ds, cat):
                    tabs_hit[ds] = items
            if tabs_hit:
                best = min((RANK[mt] for items in tabs_hit.values() for _, mt, _ in items))
                mt = [k for k, v in RANK.items() if v == best][0]
                last = max((lp.get((ds, lab), "") for ds, items in tabs_hit.items() for lab, _, _ in items), key=pkey)
                n_series = len({(ds, lab) for ds, items in tabs_hit.items() for lab, _, _ in items})
                note = ""
                if any("3-5" in ds and fam(ds).startswith("labor") for ds in tabs_hit):
                    note = "includes a percentage distribution (labour force survey table 3-5), not counts"
                rows.append(dict(sector=sid, section=section, covered="yes" if mt != "part_of_broader_group" else "inside a broader group", tables=sorted(tabs_hit), labels=n_series,
                                 latest=last, match_type=mt, reason=note))
            else:
                if section == "other":
                    continue
                # a sector with a sub-activity label only (e.g. a hit in another section's table)
                rows.append(dict(sector=sid, section=section, covered="no", tables=[], labels=0, latest="", match_type="", reason=reason_empty(sec, section)))
    # sector JSON
    defs = json.loads((ROOT / "registry" / "isic4_definitions_un.json").read_text(encoding="utf-8"))
    sectors_out = []
    for sid in order:
        sec = secs[sid]
        d_en, src = definition_line(sid)
        sectors_out.append(dict(id=sid, short_ar=sec["short_ar"], isic=sec["isic"], parent=sec.get("parent"), letter_ar=sec.get("letter_ar"), name_ar=sec["name_ar"], name_en=sec["name_en"],
                                synonyms_ar=sec["synonyms_ar"], names_in_gastat_tables=sec["names_ar"],
                                definition_en=d_en, definition_ar=None, definition_source=src,
                                definition_note="GASTAT's own ISIC4 guide text could not be fetched (dynamic site). The English line is the UN ISIC Rev. 4 section note; the Arabic line is pending."))
    seen_ = {}
    for a_ in AUDIT:
        seen_[(a_["sector"], a_["family"], a_["label"], a_["basis"])] = a_
    (ROOT / "catalog" / "broader_audit.json").write_text(json.dumps(dict(
        note="Every mapping of a label that is wider than a sector (part_of_broader_group) with the containment decision of gastat/sector_rules.py: kept=false means the mapping was removed.",
        kept=sum(1 for a_ in seen_.values() if a_["kept"]), removed=sum(1 for a_ in seen_.values() if not a_["kept"]),
        decisions=[seen_[k] for k in sorted(seen_)]), ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    OUT_SECTORS.write_text(json.dumps(dict(generated=dt.date.today().isoformat(), classification="ISIC Rev. 4 (GASTAT ISIC4)", sectors=sectors_out), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    # map JSON
    labs_out = []
    for (f, lab), r in sorted(results.items()):
        ent = dict(family=f, label=lab, status=r["status"], datasets=sorted(labels[(f, lab)]["datasets"])[:6], n_datasets=len(labels[(f, lab)]["datasets"]))
        if r["matches"]:
            ent["matches"] = [dict(sector=s_, match_type=mt, basis=b, dataset=ds, confidence=confidence_of(b, len(r["matches"]))) for s_, (mt, b, ds) in sorted(r["matches"].items())]
        if r.get("guesses"):
            ent["best_guess"] = [dict(sector=s_, match_type=mt, basis=b) for s_, (mt, b, ds) in sorted(r["guesses"].items())]
        if r["notes"]:
            ent["note"] = "; ".join(r["notes"])
        labs_out.append(ent)
    st = collections.Counter(r["status"] for r in results.values())
    mt_counts = collections.Counter()
    for r in results.values():
        for s_, (mt, b, ds) in r["matches"].items():
            mt_counts[mt] += 1
    OUT_MAP.write_text(json.dumps(dict(generated=dt.date.today().isoformat(), statuses=dict(st), match_types=dict(mt_counts), labels=labs_out), ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    write_xlsx(rows, secs, order, section_ar, results, labels, st, mt_counts, sectors_out)
    return rows, st, mt_counts, results, labels


def write_xlsx(rows, secs, order, section_ar, results, labels, st, mt_counts, sectors_out):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
    hdr = PatternFill("solid", fgColor="1F3A5F")
    def sheet(ws, head, data, widths):
        ws.append(head)
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = hdr
            c.alignment = Alignment(wrap_text=True, vertical="top")
        for r_ in data:
            ws.append(r_)
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = w
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.sheet_view.rightToLeft = False
    wb = Workbook()
    ws = wb.active
    ws.title = "sector x section"
    data = []
    for r_ in rows:
        sec = secs[r_["sector"]]
        data.append([r_["sector"], sec["name_ar"], sec["name_en"], section_ar[r_["section"]], r_["covered"], r_["match_type"], r_["labels"], r_["latest"], ", ".join(r_["tables"]), r_["reason"]])
    sheet(ws, ["sector id", "sector (AR)", "sector (EN)", "section", "found", "match type", "series labels", "latest period", "tables found", "reason empty / note"], data, [9, 34, 38, 28, 20, 22, 10, 12, 60, 70])
    # matrix
    ws2 = wb.create_sheet("matrix")
    secs_ids = [s[0] for s in SECTIONS]
    idx = {(r_["sector"], r_["section"]): r_ for r_ in rows}
    mat = []
    for sid in order:
        line = [sid, secs[sid]["name_ar"]]
        for sc in secs_ids + ["other"]:
            r_ = idx.get((sid, sc))
            line.append("" if not r_ else ({"yes": "yes", "inside a broader group": "broader", "no": "-"}[r_["covered"]] + ((" " + r_["latest"]) if r_["latest"] else "")))
        mat.append(line)
    sheet(ws2, ["id", "sector"] + [section_ar[s] for s in secs_ids] + [section_ar["other"]], mat, [8, 34] + [20] * 9)
    ws3 = wb.create_sheet("counts")
    cnt = [["labels examined", sum(st.values())]] + [[f"status: {k}", v] for k, v in sorted(st.items())] + [[f"sector matches: {k}", v] for k, v in sorted(mt_counts.items())]
    sheet(ws3, ["item", "count"], cnt, [40, 12])
    wb.save(ROOT / "docs" / "sector_coverage.xlsx")
    # review workbook
    wb2 = Workbook()
    w = wb2.active
    w.title = "not resolved"
    rev = []
    for (f, lab), r in sorted(results.items()):
        if r["status"] == "unresolved":
            g = r.get("guesses") or {}
            rev.append(["unresolved", f, lab, ", ".join(sorted(labels[(f, lab)]["datasets"])[:4]), ", ".join(f"{s_} ({mt})" for s_, (mt, b, d) in sorted(g.items())) or "none", "; ".join(b for _, (mt, b, d) in sorted(g.items())), "; ".join(r["notes"])])
        elif r["status"] == "mapped":
            weak = [(s_, mt, b) for s_, (mt, b, d) in r["matches"].items() if confidence_of(b, len(r["matches"])) != "high"]
            if weak:
                rev.append(["low confidence", f, lab, ", ".join(sorted(labels[(f, lab)]["datasets"])[:4]), ", ".join(f"{s_} ({mt})" for s_, mt, b in weak), "; ".join(b for _, _, b in weak), ""])
    sheet(w, ["kind", "family", "label (as GASTAT prints it)", "tables", "best guess (sector, match type)", "basis", "why not resolved"], rev, [14, 30, 70, 50, 34, 60, 50])
    wb2.save(ROOT / "docs" / "sector_review.xlsx")
    return len(rev)


if __name__ == "__main__":
    rows, st, mt_counts, results, labels = write_outputs()
    print(len(labels), "labels", dict(st), dict(mt_counts))
