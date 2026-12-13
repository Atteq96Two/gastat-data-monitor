"""Sector taxonomy and the label matcher behind catalog/sectors.json and catalog/sector_map.json (Round 10).

A sector is an ISIC Rev. 4 section (A to U). Mining (B) also has two children where the sources separate them: B_oil (crude petroleum and natural gas, ISIC 06, with the
oil support services of 09.1) and B_other (coal 05, metal ores 07, other mining and quarrying 08, other mining support 09.9).

A label maps to a sector with a match type:
  exact                   the label IS the sector (GASTAT's name for it, in any of its spellings) or carries GASTAT's own ISIC code for it
  sub_activity            the label is a part of the sector (a division, a class, a named product, a named activity)
  part_of_broader_group   the label is wider than the sector and names it together with others (restaurants, hotels and trade; government activities)
Every match records its `basis` (the rule that produced it), so a reviewer sees why.

Arabic text is matched on whole words and clitic-aware: a word may carry the prefixes و ف ب ل لل ال (and combinations) in front of it, and nothing else, so «حلي» (jewellery)
matches «الحلي» and «وحلي» but never «المحلي» (domestic), whose stem is «محلي».
"""
import re

from gastat.grid import norm

SOURCE_UN = "UN Statistics Division, ISIC Rev. 4, section explanatory note (https://unstats.un.org/unsd/classifications/Econ/Structure/Detail/EN/27/%s)"

# id, ISIC letter, GASTAT's Arabic letter (as printed in its tables), Arabic name, English name,
# names_ar: the section's own names in GASTAT's tables (spellings differ between releases)
# subs_ar : narrower activities and products that sit inside the section (a hit makes the label a sub_activity)
# synonyms_ar: what a reader may type to find the sector (search aid, not used for tagging unless also in names/subs)
SECTORS = [
    dict(id="A", isic="A", letter_ar="أ", name_ar="الزراعة والحراجة وصيد الأسماك", name_en="Agriculture, forestry and fishing",
         names_ar=["الزراعة والحراجة وصيد الأسماك", "الزراعة والغابات وصيد الأسماك", "الزراعة والغابات والأسماك", "الزراعة والحراجة والأسماك", "الزراعة"],
         subs_ar=["زراعة", "محاصيل", "ثروة حيوانية", "صيد الأسماك", "حراجة", "غابات", "تربية الحيوانات", "منتجات الزراعة"],
         synonyms_ar=["زراعة", "مزارع", "فلاحة", "محاصيل", "ثروة حيوانية", "صيد", "أسماك", "غابات", "حراجة", "نخيل", "تمور"]),
    dict(id="B", isic="B", letter_ar="ب", name_ar="التعدين واستغلال المحاجر", name_en="Mining and quarrying",
         names_ar=["التعدين واستغلال المحاجر", "التعدين والتحجير", "التعدين واستغلال المحاجر", "التعدين", "الركازات والمعادن"],
         subs_ar=["تعدين", "مناجم", "محاجر", "خامات", "ركازات", "فحم", "ذهب", "نحاس", "فوسفات", "بوكسايت"],
         synonyms_ar=["تعدين", "مناجم", "منجم", "معادن", "محاجر", "خامات", "ركازات", "ذهب", "فوسفات", "بوكسايت", "نحاس", "معادن ثمينة", "استخراج"]),
    dict(id="B_oil", isic="B", parent="B", name_ar="النفط الخام والغاز الطبيعي", name_en="Crude petroleum and natural gas (ISIC 06)",
         names_ar=["الزيت الخام والغاز الطبيعي", "استخراج النفط الخام والغاز الطبيعي", "النفط الخام والغاز الطبيعي", "الأنشطة النفطية الاستخراجية"],
         subs_ar=["نفط خام", "زيت خام", "غاز طبيعي"],
         synonyms_ar=["نفط", "بترول", "زيت خام", "غاز طبيعي", "غاز", "خام", "نفطي", "آبار", "استخراج النفط"]),
    dict(id="B_other", isic="B", parent="B", name_ar="أنشطة التعدين الأخرى واستغلال المحاجر", name_en="Other mining and quarrying (ISIC 05, 07, 08)",
         names_ar=["أنشطة تعدينية وتحجيرية أخرى", "التعدين والتحجير الأخرى", "التعدين الأخرى والمحاجر", "أنشطة التعدين الأخرى واستغلال المحاجر"],
         subs_ar=["فحم", "ركازات", "خامات", "ذهب"],
         synonyms_ar=["تعدين", "مناجم", "معادن", "محاجر", "خامات", "ذهب", "فوسفات", "بوكسايت", "نحاس", "معادن ثمينة", "رمل", "حجر"]),
    dict(id="C", isic="C", letter_ar="ج", name_ar="الصناعة التحويلية", name_en="Manufacturing",
         names_ar=["الصناعة التحويلية", "الصناعات التحويلية", "الصناعة التحويلية الأخرى", "الصناعات التحويلية الأخرى"],
         subs_ar=["صنع", "صناعة", "تكرير الزيت", "تكرير", "البتروكيماويات"],
         synonyms_ar=["صناعة", "مصانع", "تصنيع", "إنتاج صناعي", "بتروكيماويات", "تكرير", "مصفاة", "أغذية", "كيماويات", "حديد", "ألمنيوم", "إسمنت", "بلاستيك"]),
    dict(id="D", isic="D", letter_ar="د", name_ar="إمدادات الكهرباء والغاز والبخار وتكييف الهواء", name_en="Electricity, gas, steam and air conditioning supply",
         names_ar=["إمدادات الكهرباء والغاز والبخار وتكييف الهواء", "الكهرباء والغاز والبخار وتكييف الهواء", "إمدادات الكهرباء"],
         subs_ar=["الكهرباء", "كهرباء", "توليد الكهرباء"],
         synonyms_ar=["كهرباء", "طاقة", "غاز", "توليد", "شبكة كهرباء", "تكييف"]),
    dict(id="E", isic="E", letter_ar="هـ", name_ar="إمدادات المياه وأنشطة الصرف الصحي وإدارة النفايات", name_en="Water supply; sewerage, waste management and remediation",
         names_ar=["إمدادات المياه وأنشطة الصرف الصحي وإدارة النفايات ومعالجتها", "إمدادات المياه وأنشطة الصرف الصحي وإدارة النفايات", "إمدادات المياه وأنشطة المجاري وإدارة الفضلات ومعالجتها", "إمدادات المياه وأنشطة المجاري وإدارة الفضلات", "إمدادات المياه", "إمدادات المياه وأنشطة الصرف وإدارة النفايات ومعالجتها"],
         subs_ar=["إمدادات المياه", "جمع النفايات", "تجميع مياه الصرف الصحي", "الصرف الصحي", "النفايات", "المياه", "الماء"],
         synonyms_ar=["مياه", "ماء", "صرف صحي", "نفايات", "تحلية", "معالجة المياه", "مجاري"]),
    dict(id="F", isic="F", letter_ar="و", name_ar="التشييد", name_en="Construction",
         names_ar=["التشييد", "التشييد والبناء", "البناء والتشييد"],
         subs_ar=["مقاولات", "بناء", "تشييد", "المباني"],
         synonyms_ar=["بناء", "تشييد", "مقاولات", "إنشاءات", "عمران", "إنشائي", "مقاول"]),
    dict(id="G", isic="G", letter_ar="ز", name_ar="تجارة الجملة والتجزئة وإصلاح المركبات", name_en="Wholesale and retail trade; repair of motor vehicles and motorcycles",
         names_ar=["تجارة الجملة والتجزئة وإصلاح المركبات ذات المحركات والدراجات النارية", "تجارة الجملة والتجزئة، وإصلاح المركبات ذات المحركات والدراجات النارية", "تجارة الجملة والتجزئة", "تجارة الجملة والتجزئة وإصلاح المركبات"],
         subs_ar=["تجارة الجملة", "تجارة التجزئة", "بيع وإصلاح المركبات", "مبيعات السيارات"],
         synonyms_ar=["تجارة", "تجزئة", "جملة", "بيع", "متاجر", "أسواق", "سيارات", "مبيعات", "تجارة إلكترونية"]),
    dict(id="H", isic="H", letter_ar="ح", name_ar="النقل والتخزين", name_en="Transportation and storage",
         names_ar=["النقل والتخزين"],
         subs_ar=["النقل", "نقل الركاب", "شحن", "خدمات النقل", "النقل الجوي", "النقل البحري", "النقل البري", "تخزين"],
         synonyms_ar=["نقل", "شحن", "مواصلات", "طيران", "موانئ", "سكك حديدية", "لوجستيات", "تخزين", "بريد"]),
    dict(id="I", isic="I", letter_ar="ط", name_ar="أنشطة خدمات الإقامة والطعام", name_en="Accommodation and food service activities",
         names_ar=["أنشطة خدمات الإقامة والطعام", "أنشطة الإقامة والخدمات الغذائية", "خدمات الإقامة والطعام", "المطاعم وخدمات الإقامة", "المطاعم والفنادق", "الفنادق والمطاعم"],
         subs_ar=["مطاعم", "فنادق", "خدمات الإقامة", "مرافق الضيافة", "شقق مخدومة", "مقاهي"],
         synonyms_ar=["مطاعم", "فنادق", "إقامة", "ضيافة", "سياحة", "مقاهي", "طعام", "شقق مخدومة", "سكن سياحي", "إيواء"]),
    dict(id="J", isic="J", letter_ar="ي", name_ar="المعلومات والاتصالات", name_en="Information and communication",
         names_ar=["المعلومات والاتصالات", "المعلومات والإتصالات", "المعلومات والاتصالات"],
         subs_ar=["الاتصالات", "الحاسب الالي", "خدمات الاتصالات والحاسوب والمعلومات", "برمجة", "خدمات المعلومات"],
         synonyms_ar=["اتصالات", "تقنية", "حاسب", "برمجة", "إنترنت", "هاتف", "إعلام", "نشر", "بث"]),
    dict(id="K", isic="K", letter_ar="ك", name_ar="الأنشطة المالية وأنشطة التأمين", name_en="Financial and insurance activities",
         names_ar=["الأنشطة المالية وأنشطة التأمين", "الانشطة المالية وأنشطة التأمين", "التأمين والخدمات المالية", "خدمات المال والتأمين"],
         subs_ar=["التأمين", "تأمين", "الخدمات المالية", "خدمات مالية", "إعادة التأمين", "بنوك", "مصارف", "الوساطة المالية", "معاشات التقاعد"],
         synonyms_ar=["بنوك", "مصارف", "تأمين", "تمويل", "مالية", "استثمار", "صناديق"]),
    dict(id="L", isic="L", letter_ar="ل", name_ar="الأنشطة العقارية", name_en="Real estate activities",
         names_ar=["الأنشطة العقارية"],
         subs_ar=["العقارات", "عقارات", "عقار", "الإيجارات الفعلية"],
         synonyms_ar=["عقار", "عقارات", "إسكان", "إيجار", "أراضي", "مساكن", "سكن", "تطوير عقاري"]),
    dict(id="M", isic="M", letter_ar="م", name_ar="الأنشطة المهنية والعلمية والتقنية", name_en="Professional, scientific and technical activities",
         names_ar=["الأنشطة المهنية والعلمية والتقنية"],
         subs_ar=["الاستشارات المهنية والإدارية", "البحث والتطوير"],
         synonyms_ar=["استشارات", "هندسة", "محاماة", "محاسبة", "بحث وتطوير", "تصميم", "إعلان"]),
    dict(id="N", isic="N", letter_ar="ن", name_ar="أنشطة الخدمات الإدارية وخدمات الدعم", name_en="Administrative and support service activities",
         names_ar=["أنشطة الخدمات الإدارية وخدمات الدعم", "الخدمات الإدارية وخدمات الدعم"],
         subs_ar=["توظيف", "وكالات السفر"],
         synonyms_ar=["خدمات إدارية", "دعم", "توظيف", "استقدام", "حراسة", "نظافة", "وكالات سفر"]),
    dict(id="O", isic="O", letter_ar="س", name_ar="الإدارة العامة والدفاع والضمان الاجتماعي الإلزامي", name_en="Public administration and defence; compulsory social security",
         names_ar=["الإدارة العامة والدفاع والضمان الاجتماعي الإلزامي", "الإدارة العامة والدفاع ، الضمان الاجتماعي الإلزامي", "الإدارة العامة والدفاع , الضمان الاجتماعي الالزامي", "الإدارة العامة والدفاع", "الخدمات الحكومية", "خدمات الحكومية"],
         subs_ar=["الضمان الاجتماعي"],
         synonyms_ar=["حكومة", "حكومي", "إدارة عامة", "دفاع", "ضمان اجتماعي", "خدمة مدنية", "موظفو الدولة"]),
    dict(id="P", isic="P", letter_ar="ع", name_ar="التعليم", name_en="Education",
         names_ar=["التعليم", "خدمات التعليم"],
         subs_ar=["مدارس", "جامعات"],
         synonyms_ar=["تعليم", "مدارس", "جامعات", "تدريب", "معاهد", "دراسة"]),
    dict(id="Q", isic="Q", letter_ar="ف", name_ar="أنشطة صحة الإنسان والعمل الاجتماعي", name_en="Human health and social work activities",
         names_ar=["أنشطة صحة الإنسان والعمل الاجتماعي", "الأنشطة في مجال صحة الإنسان والعمل الاجتماعي", "أنشطة الصحة البشرية والخدمة الاجتماعية", "الصحة", "الصحة والرفاه"],
         subs_ar=["مستشفيات", "خدمات المرضى", "الرعاية الصحية", "عيادات"],
         synonyms_ar=["صحة", "مستشفيات", "طب", "عيادات", "أدوية", "رعاية صحية", "تمريض"]),
    dict(id="R", isic="R", letter_ar="ص", name_ar="الفنون والترفيه والتسلية", name_en="Arts, entertainment and recreation",
         names_ar=["الفنون والترفيه والتسلية", "الترفيه والرياضة والثقافة"],
         subs_ar=["الترفيه", "الرياضة", "خدمات ترفيهية", "الخدمات الترفيهية والرياضية"],
         synonyms_ar=["ترفيه", "رياضة", "ثقافة", "فنون", "ألعاب", "سينما", "تسلية"]),
    dict(id="S", isic="S", letter_ar="ق", name_ar="أنشطة الخدمات الأخرى", name_en="Other service activities",
         names_ar=["أنشطة الخدمات الأخرى", "الأنشطة الأخرى", "خدمات جماعية واجتماعية وشخصية"],
         subs_ar=["العناية الشخصية", "خدمات شخصية"],
         synonyms_ar=["خدمات شخصية", "إصلاح", "عناية شخصية", "جمعيات"]),
    dict(id="T", isic="T", letter_ar="", name_ar="أنشطة الأسر المعيشية كأرباب عمل", name_en="Activities of households as employers",
         names_ar=["أنشطة الأسر المعيشية", "أنشطة الأسر المعيشية التي تستخدم أفرادا أو إنتاج سلع وخدمات غير مميزة خاصة", "العمالة المنزلية"],
         subs_ar=["العمالة المنزلية", "الأسر المعيشية"],
         synonyms_ar=["عمالة منزلية", "أسر", "خدم", "سائق خاص"]),
    dict(id="U", isic="U", letter_ar="", name_ar="أنشطة المنظمات والهيئات غير الخاضعة للولاية القضائية الوطنية", name_en="Activities of extraterritorial organizations and bodies",
         names_ar=["أنشطة المنظمات والهيئات غير الخاضعة للولاية القضائية الوطنية", "أنشطة المنظمات والهيئات الأجنبية"],
         subs_ar=["البعثات الدبلوماسية", "منظمات دولية"],
         synonyms_ar=["منظمات دولية", "سفارات", "بعثات", "هيئات أجنبية"]),
]

# Round 11: the short activity name used as the page title (the full official name stays in the definition line) and, for the children of mining, their ISIC divisions
SHORT_AR = {"A": "الزراعة", "B": "التعدين", "B_oil": "النفط الخام والغاز الطبيعي", "B_other": "أنشطة التعدين الأخرى", "C": "الصناعة التحويلية", "D": "الكهرباء والغاز",
            "E": "المياه والصرف والنفايات", "F": "التشييد", "G": "تجارة الجملة والتجزئة", "H": "النقل والتخزين", "I": "الإقامة والطعام", "J": "المعلومات والاتصالات",
            "K": "المال والتأمين", "L": "العقارات", "M": "الأنشطة المهنية والعلمية", "N": "خدمات الدعم الإدارية", "O": "الإدارة العامة والدفاع", "P": "التعليم",
            "Q": "الصحة والعمل الاجتماعي", "R": "الفنون والترفيه", "S": "الخدمات الأخرى", "T": "الأسر كأرباب عمل", "U": "المنظمات الدولية"}
DIVISIONS_AR = {"B_oil": "القسم 06", "B_other": "الأقسام 05 و07 و08"}
for _s in SECTORS:
    _s["short_ar"] = SHORT_AR[_s["id"]]
SECTOR_BY_ID = {s["id"]: s for s in SECTORS}

# ISIC division (two digits) -> section, for labels that carry GASTAT's own division code (IPI "C10", PPI "10", "06")
_DIV = [(1, 3, "A"), (5, 9, "B"), (10, 33, "C"), (35, 35, "D"), (36, 39, "E"), (41, 43, "F"), (45, 47, "G"), (49, 53, "H"), (55, 56, "I"), (58, 63, "J"), (64, 66, "K"),
        (68, 68, "L"), (69, 75, "M"), (77, 82, "N"), (84, 84, "O"), (85, 85, "P"), (86, 88, "Q"), (90, 93, "R"), (94, 96, "S"), (97, 98, "T"), (99, 99, "U")]
GASTAT_LETTERS = {"أ": "A", "ب": "B", "ج": "C", "د": "D", "هـ": "E", "ه": "E", "و": "F", "ز": "G", "ح": "H", "ط": "I", "ي": "J", "ك": "K", "ل": "L", "م": "M", "ن": "N",
                  "س": "O", "ع": "P", "ف": "Q", "ص": "R", "ق": "S"}


def section_of_division(n):
    for a, b, s in _DIV:
        if a <= n <= b:
            return s
    return None


def division_sectors(n):
    """Sectors a two-digit ISIC division belongs to: its section, and for mining the oil child (06) or the other child (05, 07, 08)."""
    s = section_of_division(n)
    out = [(s, "sub_activity")] if s else []
    if s == "B":
        out.append(("B_oil" if n == 6 else "B_other", "exact" if n in (6, 5, 7, 8) else "sub_activity"))
    return out


# ------------------------------------------------------------------ Arabic whole-word, clitic-aware matching
_PREFIXES = ("ولل", "وال", "بال", "فال", "كال", "لل", "ال", "و", "ب", "ف", "ل")
_STOP = {"و", "في", "من", "عن", "على", "او", "أو", "الى", "إلى", "مع", "ذات", "ما", "غير"}


def _clean(t):
    t = norm(t or "")
    t = re.sub(r"[^\w\s]", " ", t)           # punctuation out; words only
    return t


def stems(word):
    """The word itself and the word with its clitic prefixes removed: «والحلي» gives {والحلي, الحلي, حلي}; «المحلي» gives {المحلي, محلي} (م is not a clitic)."""
    out = {word}
    for p in _PREFIXES:
        if word.startswith(p) and len(word) - len(p) >= 2:
            out.add(word[len(p):])
            rest = word[len(p):]
            for q in _PREFIXES:
                if rest.startswith(q) and len(rest) - len(q) >= 2:
                    out.add(rest[len(q):])
    return out


def words(text):
    return [w for w in _clean(text).split() if w]


def contains_phrase(label_words, phrase):
    """True when `phrase` (several words) occurs in the label as consecutive whole words, each possibly clitic-prefixed in the label."""
    pw = words(phrase)
    if not pw:
        return False
    n = len(pw)
    for i in range(len(label_words) - n + 1):
        if all(pw[k] in stems(label_words[i + k]) or pw[k] == label_words[i + k] for k in range(n)):
            return True
    return False


def same_name(label, name):
    """Exact name match: the same words after clitic stripping, ignoring connectors and punctuation."""
    a = [next(iter(sorted(stems(w), key=len))) for w in words(label) if w not in _STOP]
    b = [next(iter(sorted(stems(w), key=len))) for w in words(name) if w not in _STOP]
    return bool(a) and a == b


def match_text(label):
    """[(sector id, match_type, basis)] for an Arabic label by names and sub-activity words (no codes, no concordance tables)."""
    lw = words(label)
    hits = {}
    for s in SECTORS:
        if any(same_name(label, n) for n in s["names_ar"]):
            hits[s["id"]] = ("exact", "name")
    for s in SECTORS:
        if s["id"] in hits:
            continue
        if any(contains_phrase(lw, n) for n in s["names_ar"] if len(words(n)) >= 2):
            hits[s["id"]] = ("part_of_broader_group", "name inside a longer label")
        elif any(contains_phrase(lw, k) for k in s["subs_ar"]):
            hits[s["id"]] = ("sub_activity", "sub-activity word")
    for k in [k for k, v in hits.items() if v[0] == "exact" and SECTOR_BY_ID[k].get("parent")]:
        par = SECTOR_BY_ID[k]["parent"]
        if par not in hits or hits[par][0] != "exact":
            hits[par] = ("sub_activity", "child of " + par)
    # a label that names several sectors is wider than each of them
    top = [k for k, v in hits.items() if v[0] in ("exact", "part_of_broader_group")]
    if len({SECTOR_BY_ID[k].get("parent", k) for k in hits}) > 1:
        for k, (mt, b) in list(hits.items()):
            hits[k] = ("part_of_broader_group", b + "; label names several sectors")
    return [(k, v[0], v[1]) for k, v in hits.items()]


def search(query, limit=10):
    """Sector ids whose name, names or synonyms match a typed query (whole words, clitic-aware): the autocomplete of the sector page."""
    qw = words(query)
    out = []
    for s in SECTORS:
        score = 0
        if same_name(query, s["name_ar"]) or any(same_name(query, n) for n in s["names_ar"]):
            score = 3
        elif any(contains_phrase(qw, k) or contains_phrase(words(k), query) for k in s["synonyms_ar"]):
            score = 2
        elif any(contains_phrase(words(n), query) for n in [s["name_ar"]] + s["names_ar"]):
            score = 1
        if score:
            out.append((score, s["id"]))
    out.sort(key=lambda x: (-x[0], x[1]))
    return [i for _, i in out][:limit]
