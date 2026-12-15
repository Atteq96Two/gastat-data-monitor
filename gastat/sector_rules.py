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
    # Round 12: the services table splits «خدمات السفر» by purpose of travel only (business / personal); it never says that accommodation or food is inside it. Containment is not stated by the
    # source, so the mapping is removed (the page would otherwise assert a fact GASTAT does not state).
    (lambda f, l, b: f.startswith("international-trade-in-services") and b in ("balance-of-payments services code 1", "balance-of-payments services code 1.1", "balance-of-payments services code 1.2"), set(),
     "جدول الهيئة يفصّل «خدمات السفر» حسب غرض السفر فقط (لغرض الأعمال، لغرض شخصي) ولا يذكر أن الإقامة أو الطعام ضمنها؛ المصدر لا ينص على الاحتواء فلا نعدّها لهذا النشاط"),
    # Owner decision (Round 12): the same class as travel. These services groups are named by kind of service (other business services, trade-related business services, personal / cultural /
    # recreational), and the table does not say which activities they contain, so the mapping is removed rather than asserted.
    (lambda f, l, b: f.startswith("international-trade-in-services") and b in ("balance-of-payments services code 4", "balance-of-payments services code 4.1", "balance-of-payments services code 10"), set(),
     "المصدر لا ينص على أن هذه المجموعة من الخدمات تحتوي نشاطاً بعينه (اسمها نوع خدمة لا اسم نشاط)؛ لا نعدّها لأي نشاط"),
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

# ------------------------------------------------------------------ 2b. the reasons a page gives for a missing figure (Round 12: every string in one place, each a plain fact about the stored tables)
# A reason says what the stored table does or does not contain; it never states the coverage of a GASTAT index from memory.
NOT_PUBLISHED = "لا تنشره الهيئة لهذا النشاط"
REASONS = dict(
    size=NOT_PUBLISHED + ": جدول الناتج المحلي لا يتضمن صفاً لهذا النشاط",
    production=NOT_PUBLISHED + ": جدول الرقم القياسي للإنتاج الصناعي لا يتضمن صفاً لهذا النشاط",
    prices=NOT_PUBLISHED + ": جداول الأرقام القياسية للأسعار (المنتجين والجملة والمستهلكين) لا تتضمن صفاً مطابقاً لهذا النشاط",
    trade="لا تنشر الهيئة بنداً لتجارة السلع أو الخدمات خاصاً بهذا النشاط",         # only the absence is stated: no group is described or defined on the page
    employment=NOT_PUBLISHED + ": جداول سوق العمل لا تذكر هذا النشاط باسمه",
    where=NOT_PUBLISHED + ": جدول التوظيف حسب المنطقة لا يذكر هذا النشاط باسمه",
    confidence=NOT_PUBLISHED + ": جدول مؤشر ثقة الأعمال لا يتضمن صفاً لهذا النشاط",
)
# a sub-activity whose parent has the figure: the table has the parent's row only
SUB_UNDER_PARENT = NOT_PUBLISHED + " منفصلاً: الرقم أعلاه لنشاط «%s» كله"
# the parent's published row stands for one sub-activity only (the source says so); the other sub-activity gets this reason (PARENT_OWNER text)
OWNER_REASON = NOT_PUBLISHED + ": %s"

# ------------------------------------------------------------------ 2c. a sentence that compares with a wider figure is a full sentence with its own verb
COMPARE_PREFIX = "وللمقارنة، "
COMPARE_TEMPLATES = [re.compile(r"^مقارنة بالاقتصاد كله، (?:ارتفع|انخفض|استقر) .+ بنسبة [\d.,]+% في الفترة نفسها\.$"),
                     re.compile(r"^وللمقارنة، (?:ارتفع|انخفض|استقر) .+ بنسبة [\d.,]+% في الفترة نفسها\.$"),
                     re.compile(r"^وللمقارنة، (?:ارتفع|انخفض|استقر) .+ في الفترة نفسها\.$"),
                     re.compile(r"^وللمقارنة، سجل .+ [\d.,]+ نقطة في الفترة نفسها\.$")]
FRAGMENT_RE = re.compile(r"^\s*مقارنة\s+ب(?![^،]*،\s*(?:ارتفع|انخفض|استقر|سجل)\b)")            # «مقارنة بـ…» with no main verb after the comma: never a sentence of its own

# ------------------------------------------------------------------ 2d. base year: read from the source table title, never written in a template
BASE_RE = re.compile(r"(?<!\d)(\d{4})\s*=\s*100|100\s*=\s*(\d{4})(?!\d)")
BASE_CLAIM_RE = re.compile(r"(?<!\d)(\d{4})\s*=\s*100|100\s*=\s*(\d{4})(?!\d)|سنة (?:ال)?أساس\w*\s*\(?\s*(\d{4})|سنة الأساس\s*(\d{4})")


def base_year_of(meta):
    """{year, field, title} when the table's own title (English or Arabic) states «100=YYYY» / «YYYY=100»; None when the source does not state a base year."""
    for k in ("title_en", "title_ar"):
        m = BASE_RE.search((meta or {}).get(k) or "")
        if m:
            return dict(year=int([g for g in m.groups() if g][0]), field=k, title=meta[k])
    return None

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


# ------------------------------------------------------------------ 4. Round 12, item 9: fixed template text that states a fact, and where each fact comes from
# One row per finding of the scan of every fixed text on the sector pages (gastat/sector_story.py, this file) and, by pattern, on the cards (report_specs/*.yaml, _glossary.yaml, web/app.js).
# status: fixed (the text now reads the fact from the source) | removed | sourced (the fact is quoted or read from a GASTAT cell / title) | open (listed for the owner's decision)
TEMPLATE_CLAIMS = [
    ("صفحات الأنشطة: عنوان الرسم", "«سنة الأساس 2023» مكتوبة في قالب الرسم لـ 22 نشاطاً (الإنتاج والأسعار)", "fixed",
     "جدول الإنتاج الصناعي عنوانه 100=2021، أما 2023 فلأسعار المنتجين والجملة: السنة تُقرأ الآن من عنوان جدول كل سلسلة، وتُحذف حين لا يذكرها العنوان (أسعار المستهلكين 5.1، ثقة الأعمال)"),
    ("صفحات الأنشطة: ملاحظة المنطقة", "«لا تذكر الهيئة في منهجيتها هل المقصود موقع تسجيل المنشأة أم موقع العمل» (ادعاء غياب عن منهجية لم تُقرأ كلها)", "removed",
     "بقي «المنطقة الإدارية كما تنشرها الهيئة في الجدول»"),
    ("صفحات الأنشطة: أسباب عدم النشر", "«الرقم القياسي للإنتاج الصناعي يغطي التعدين والصناعة التحويلية والكهرباء والمياه فقط» و«مؤشر ثقة الأعمال ينشر قطاعات الصناعة والخدمات والتشييد فقط» و«مؤشرات الأسعار تغطي…»", "fixed",
     "أسباب تغطية مكتوبة من الذاكرة، وبعضها يناقض الصفحة (التعدين الأخرى): صارت كل الأسباب وقائع عن صفوف الجدول المخزن (لا صف لهذا النشاط)، في sector_rules.REASONS"),
    ("صفحات الأنشطة: ملاحظة التعدين في الإنتاج", "«القسم 06 هو القسم الفرعي الوحيد الذي تنشره الهيئة ضمن التعدين»", "fixed",
     "صارت: صف التعدين في الجدول هو صف «استخراج النفط الخام والغاز الطبيعي» نفسه؛ والتطابق في الأشهر المشتركة يفحصه الاختبار (ROW_ALIAS)"),
    ("صفحات الأنشطة: خدمات السفر على نشاط الإقامة والطعام", "«ضمن مجموعة خدمات السفر التي تشمل هذا النشاط وغيره»", "removed",
     "جدول الهيئة يفصّل السفر حسب الغرض (أعمال/شخصي) ولا يذكر الإقامة أو الطعام؛ المصدر لا ينص على الاحتواء فأُزيل الربط (القرار: إزالة لا إبقاء)"),
    ("صفحات الأنشطة: عبارة «التي تشمل هذا النشاط وغيره»", "حكم الاحتواء مصدره قواعد sector_rules.RULES (تصنيفات الأمم المتحدة CPC/SITC/HS وCOICOP) لا خلية من الهيئة", "removed",
     "الحالات من صنف «خدمات السفر» أُزيلت بقرارك: «خدمات الأعمال الأخرى» (M وN) و«المتعلقة بالتجارة…» (G وM وN) و«خدمات الشخصية والثقافية والترفيهية» (P وQ وR) في خدمات ميزان المدفوعات. تبقى قواعد السلع والأسعار (تصنيفات الأمم المتحدة) وهي مسجلة بأسبابها في broader_audit.json"),
    ("صفحات الأنشطة: «يستند إليه تصنيف الهيئة» (ISIC4)", "تعريف النشاط بالتصنيف الدولي ISIC4", "sourced",
     "عنوان جدول أسعار المنتجين 2.2 يذكر ISIC، وcatalog/classification.json يسجل التصنيف لكل جدول"),
    ("بطاقات: أسماء سنة الأساس 2023 / 2021", "«2023 = 100» (أسعار المستهلكين والمنتجين والناتج والعقار والتجارة الخارجية والجملة والتجزئة) و«2021 = 100» (الإنتاج الصناعي)", "sourced",
     "كل سنة تطابق عنوان جدول من جداول البطاقة نفسها في الفهرس؛ يفحص tests/test_wording.py ذلك الآن"),
    ("بطاقات: نطاقات زمنية مكتوبة في النص", "السياحة «لا تنشر الهيئة … إلا في إصدارات الربع الثاني 2025 وما بعده»، التجارة «ينشر جدول الهيئة الأقسام من يناير 2025 فقط»، الإنتاج «تبدأ في يناير 2023»، أسعار المستهلكين «من أغسطس 2025/2026/2027» وغيرها (نحو 40 موضعاً في 13 ملفاً)", "fixed",
     "كل نطاق يُقرأ الآن من الجدول المخزن بعلامة {{from_m:…}} أو {{from_q:…}} أو {{from_y:…}} أو {{last_q:…}} (gastat/specvars.py)؛ وتواريخ المنهجية في أسعار المستهلكين تُحسب من شهر واحد مذكور مرة في params. بقيت أربع نوافذ عرض وتاريخ حدث تنص عليه النشرة، مسماة في tests/test_wording.py"),
    ("بطاقات: مسرد المصطلحات", "28 مدخلاً بلا اقتباس حرفي (تعريفات الناتج والتجارة والعمل والثقة…)", "sourced",
     "كل مدخل يذكر المستند الذي استُمد منه (تقرير المنهجية أو نشرة أو ورقة المقدمة) في source_ar"),
]
