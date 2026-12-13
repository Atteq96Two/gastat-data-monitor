"""Round 11: the rules behind the sector pages that must not be broken, in one place so the build and the tests read the same thing.

1. BROADER-GROUP CONTAINMENT. A label that is wider than a sector (match type part_of_broader_group) may stand for the sector only when the group really contains the
   activity. `allowed()` answers that for every (source family, label, basis, sector); `reason` is the plain statement of why a mapping was kept or removed.
   The decisions are written to catalog/broader_audit.json on every build.
2. PARENT FIGURES THAT BELONG TO ONE CHILD. When the source states that a parent's figure is a single child's (the industrial production index of mining is division 06 only),
   the other child never shows it: PARENT_OWNER.
3. WORDING. CAUSAL_WORDS are never used in a template (the pages describe, they do not explain). AGREEMENT_ERRORS are known gender / number mistakes of the templates.
   ZERO_RE flags a printed zero that stands for a non-zero value.
"""
import re

# ------------------------------------------------------------------ 1. containment
OIL = {"B_oil"}
RULES = [
    # (test on (family, label, basis), sectors that the group really contains, why)
    (lambda f, l, b: b.startswith("oil activities"), {"B_oil"},
     "«الأنشطة النفطية» تضم استخراج النفط الخام والغاز الطبيعي مع تكرير النفط: تحتوي هذا النشاط الفرعي، ولا تحتوي التعدين كله ولا الصناعة التحويلية كلها"),
    (lambda f, l, b: b.startswith("government producers"), {"O"},
     "«الأنشطة الحكومية» تضم الإدارة العامة مع ما تقدمه الحكومة من تعليم وصحة: تحتوي نشاط الإدارة العامة، ولا تمثل التعليم ولا الصحة (فيهما نشاط خاص أيضاً)"),
    (lambda f, l, b: b.startswith("WPI division 1"), {"B_other"},
     "«الركازات والمعادن» في أسعار الجملة لا تشمل النفط الخام ولا الغاز: تحتوي التعدين الأخرى والمحاجر فقط"),
    (lambda f, l, b: b == "HS section by name (المنتجات المعدنية)", {"B", "B_oil", "B_other"},
     "قسم «المنتجات المعدنية» (خامات ووقود معدني وملح وحجارة) يحتوي منتجات التعدين"),
    (lambda f, l, b: b.startswith("HS section by name (معادن ثمين"), {"B", "B_other"},
     "قسم الأحجار والمعادن الثمينة يحتوي منتجات تعدين المعادن الثمينة (ويضم معها المجوهرات)"),
    (lambda f, l, b: b.startswith("HS section by name (لؤلؤ"), set(),
     "قسم اللؤلؤ والأحجار الكريمة والمجوهرات المقلدة سلع مصنوعة وليس ناتج تعدين"),
    (lambda f, l, b: b == "SITC Rev.4 3", {"B", "B_oil", "B_other"}, "الوقود المعدني يحتوي النفط الخام والغاز والفحم"),
    (lambda f, l, b: b == "SITC Rev.4 33", {"B_oil"}, "النفط ومنتجاته: يحتوي النفط الخام (وفيه منتجات التكرير التي هي من الصناعة التحويلية)"),
    (lambda f, l, b: b == "SITC Rev.4 34", {"D"}, "الغاز الطبيعي والمصنوع: يحتوي الغاز الموزع"),
    (lambda f, l, b: b == "SITC Rev.4 2", {"A", "B", "B_other"}, "المواد الخام غير الغذائية «باستثناء الوقود» تحتوي خامات المعادن والمواد الخام الزراعية ولا تحتوي النفط"),
    (lambda f, l, b: b == "SITC Rev.4 0", {"A"}, "الأغذية والحيوانات الحية تحتوي منتجات الزراعة"),
    (lambda f, l, b: b == "CPC 1", {"B", "B_oil", "B_other", "D", "E"}, "القسم 1 في التصنيف المركزي للمنتجات (ركازات ومعادن وكهرباء وغاز وماء) يحتوي هذه الأنشطة"),
    (lambda f, l, b: b == "CPC 0", {"A"}, "القسم 0 في التصنيف المركزي للمنتجات هو منتجات الزراعة وصيد الأسماك"),
    # consumer prices: a COICOP division is the consumer's spending on a kind of item; it contains an activity only when the item is that activity's own service
    (lambda f, l, b: f.startswith("consumer-price-index") and l == "النقل", {"H"}, "قسم «النقل» في أسعار المستهلكين يحتوي خدمات النقل؛ وفيه شراء المركبات (تجارة) أيضاً"),
    (lambda f, l, b: f.startswith("consumer-price-index") and l in ("تأمين النقل الشخصي", "تشغيل معدات النقل الشخصية", "قطع غيار وملحقات معدات النقل الشخصية"), set(),
     "بند إنفاق على مركبة شخصية: ليس خدمة النقل ولا تجارة المركبات"),
    (lambda f, l, b: f.startswith("consumer-price-index") and l == "المعلومات والاتصالات", {"J"}, "قسم «المعلومات والاتصالات» يحتوي خدمات هذا النشاط"),
    (lambda f, l, b: f.startswith("consumer-price-index") and (l.startswith("إصلاح وتأجير معدات") or l.startswith("خدمات توصيل السلع المعمرة") or l.startswith("معدات المعلومات")), set(),
     "بند سلع أو إصلاح أو توصيل: ليس خدمات المعلومات والاتصالات"),
    (lambda f, l, b: f.startswith("consumer-price-index") and l == "الصحة", {"Q"}, "قسم «الصحة» يحتوي خدمات الرعاية الصحية (وفيه أدوية وأجهزة)"),
    (lambda f, l, b: f.startswith("consumer-price-index") and l == "التأمين المتعلق بالصحة", set(), "قسط تأمين: من نشاط التأمين وليس الرعاية الصحية"),
    (lambda f, l, b: f.startswith("consumer-price-index") and l == "الحماية الاجتماعية", set(), "بند حماية اجتماعية (رعاية)؛ لا يحتوي الإدارة العامة"),
    (lambda f, l, b: f.startswith("consumer-price-index") and l == "الترفيه والرياضة والثقافة", {"R"}, "قسم «الترفيه والرياضة والثقافة» يحتوي خدمات هذا النشاط"),
    (lambda f, l, b: f.startswith("consumer-price-index") and l.startswith("العناية الشخصية والحماية الاجتماعية"), {"S", "K"},
     "قسم العناية الشخصية والسلع والخدمات الأخرى يحتوي الخدمات الشخصية وخدمات التأمين والمال"),
    (lambda f, l, b: f.startswith("consumer-price-index") and l == "خدمات الصيانة والإصلاح والأمن للمسكن", {"F"}, "صيانة المسكن وإصلاحه عمل يؤديه نشاط التشييد"),
    (lambda f, l, b: f.startswith("consumer-price-index") and l == "السكن والمياه والكهرباء والغاز وأنواع الوقود الأخرى", {"D", "E"}, "قسم يحتوي الكهرباء والغاز والمياه"),
    (lambda f, l, b: f.startswith("consumer-price-index") and l == "الكهرباء والغاز وأنواع الوقود الأخرى", {"D"}, "بند الكهرباء والغاز يحتوي ناتج هذا النشاط"),
]


def allowed(family, label, basis, sid):
    """(kept?, why) for a part_of_broader_group mapping. A mapping that no rule mentions is kept (the group names the activity inside its own label)."""
    for test, secs, why in RULES:
        if test(family, label, basis):
            return sid in secs, why
    return True, "اسم المجموعة يذكر النشاط في عنوانها نفسه"


# ------------------------------------------------------------------ 2. figures that belong to one child
# (section, parent) -> (child that owns the figure, what the source says)
PARENT_OWNER = {
    ("production", "B"): ("B_oil", "الرقم القياسي للإنتاج الصناعي لا ينشر من التعدين إلا القسم 06 (استخراج النفط الخام والغاز الطبيعي)"),
}

# ------------------------------------------------------------------ 3. wording
CAUSAL_WORDS = ["لذلك", "بسبب", "مما أدى", "أدى إلى", "أدت إلى", "نتيجة", "بفضل", "جراء", "ناجم", "ناجمة", "يعزى", "تعزى", "يرجع", "ترجع", "بالتالي", "وبذلك", "لأن", "إثر", "نظراً", "حيث إن"]
AGREEMENT_ERRORS = [
    r"بلغ\s+(?:ال)?(?:صادرات|واردات|قيمة|نسبة|مساهمة)", r"بلغت\s+(?:ال)?(?:ناتج|رقم|عدد|مؤشر|مستوى|حجم)",
    r"(?:ارتفع|انخفض|استقر)\s+(?:ال)?(?:صادرات|واردات|قيمة|نسبة|أسعار|مساهمة)", r"(?:ارتفعت|انخفضت|استقرت)\s+(?:ال)?(?:ناتج|رقم|عدد|مؤشر|مستوى|حجم)",
    r"(?:ال)?(?:صادرات|واردات|أسعار)\s+(?:ارتفع|انخفض|استقر)\b", r"(?:ال)?(?:ناتج|رقم|عدد|مؤشر|حجم)\s+(?:ارتفعت|انخفضت|استقرت)\b",
    r"كان\s+(?:ال)?(?:صادرات|واردات)", r"كانت\s+(?:ال)?(?:ناتج|رقم|عدد|مؤشر)",
    r"منطقة\s+المنطقة", r"\bلقطاع\b", r"\bقطاع\s+(?:ال)",
]
# a printed zero ("0 مليون ريال", "0.0%") that stands for a non-zero value; a true zero is written «صفر»
ZERO_RE = re.compile(r"(?<![\d.,٫])0(?:\.0+)?\s*(?:مليون|ألف|مشترك|نقطة|%|ريال)")

# the classification a figure comes from, when it is not GASTAT's ISIC4 activity classification (the sentence says so itself)
SYSTEM = {
    "international-trade-in-goods": "حسب تصنيف السلع في التجارة الخارجية وليس تصنيف الأنشطة الاقتصادية ISIC4",
    "non-oil-trade": "حسب تصنيف السلع في التجارة الخارجية وليس تصنيف الأنشطة الاقتصادية ISIC4",
    "international-trade-in-services": "حسب تصنيف ميزان المدفوعات للخدمات وليس تصنيف الأنشطة الاقتصادية ISIC4",
    "consumer-price-index": "حسب تصنيف بنود الإنفاق الاستهلاكي COICOP وليس تصنيف الأنشطة الاقتصادية ISIC4",
    "wholesale-price-index": "حسب تصنيف السلع في أسعار الجملة وليس تصنيف الأنشطة الاقتصادية ISIC4",
}


def system_of(family):
    for k, v in SYSTEM.items():
        if family.startswith(k):
            return v
    return None
