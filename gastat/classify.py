"""Classification tags for series (catalog/classification.json): ISIC activity, COICOP division, region, nationality.

A tag is added only when GASTAT's own text decides it, never by a fuzzy guess:
  isic4        the Arabic letter GASTAT puts in front of an activity in the national-accounts tables (أ / ب ـ 1 / ...), which follow ISIC Rev. 4 sections in order
               (A to S); `isic4_sub` keeps GASTAT's sub-activity number (ج ـ 2 is ISIC C, sub 2). The Arabic letter is checked against the activity's name.
  coicop2018   the division code of a CPI row (GASTAT's own row code 1 to 13) when the row has no parent and its name is the division's name.
  region       a label segment that is exactly the name of one of the 13 administrative regions (GASTAT's region codes 01 to 13).
  nationality  a label segment that is exactly «السعوديين» / «غير السعوديين» (and the singular forms).
A series with no tag has none of these dimensions (or its text does not state it exactly). The tags describe series; they carry no numbers.
"""
import re

ISIC4 = {   # Arabic letter used by GASTAT -> (ISIC Rev. 4 section, a word of the Arabic name that must appear in the activity's label, section name in English)
    "أ": ("A", "الزراعة", "Agriculture, forestry and fishing"), "ب": ("B", "التعدين", "Mining and quarrying"), "ج": ("C", "الصناعات التحويلية", "Manufacturing"),
    "د": ("D", "الكهرباء", "Electricity, gas, steam and air conditioning supply"), "هـ": ("E", "المياه", "Water supply; sewerage, waste management"),
    "و": ("F", "التشييد", "Construction"), "ز": ("G", "تجارة الجملة", "Wholesale and retail trade; repair of motor vehicles"),
    "ح": ("H", "النقل", "Transportation and storage"), "ط": ("I", "الاقامة", "Accommodation and food service activities"),
    "ي": ("J", "المعلومات", "Information and communication"), "ك": ("K", "المالية", "Financial and insurance activities"),
    "ل": ("L", "العقارية", "Real estate activities"), "م": ("M", "المهنية", "Professional, scientific and technical activities"),
    "ن": ("N", "الإدارية", "Administrative and support service activities"), "س": ("O", "الإدارة العامة", "Public administration and defence; compulsory social security"),
    "ع": ("P", "التعليم", "Education"), "ف": ("Q", "صحة", "Human health and social work activities"), "ص": ("R", "الفنون", "Arts, entertainment and recreation"),
    "ق": ("S", "الأنشطة الأخرى", "Other service activities"),
}
COICOP2018 = {"1": "الأغذية والمشروبات", "2": "التبغ", "3": "الملابس والأحذية", "4": "السكن والمياه والكهرباء والغاز وأنواع الوقود الأخرى",
              "5": "الأثاث والأجهزة المنزلية والصيانة الدورية للمنزل", "6": "الصحة", "7": "النقل", "8": "المعلومات والاتصالات", "9": "الترفيه والرياضة والثقافة",
              "10": "خدمات التعليم", "11": "المطاعم وخدمات الإقامة", "12": "التأمين والخدمات المالية", "13": "العناية الشخصية والحماية الاجتماعية والسلع والخدمات الأخرى"}
COICOP_EN = {"1": "Food and non-alcoholic beverages", "2": "Alcoholic beverages, tobacco and narcotics (tobacco)", "3": "Clothing and footwear", "4": "Housing, water, electricity, gas and other fuels",
             "5": "Furnishings, household equipment and routine household maintenance", "6": "Health", "7": "Transport", "8": "Information and communication",
             "9": "Recreation, sport and culture", "10": "Education services", "11": "Restaurants and accommodation services", "12": "Insurance and financial services",
             "13": "Personal care, social protection and miscellaneous goods and services"}
REGIONS = {"01": "الرياض", "02": "مكة المكرمة", "03": "المدينة المنورة", "04": "القصيم", "05": "المنطقة الشرقية", "06": "عسير", "07": "تبوك", "08": "حائل",
           "09": "الحدود الشمالية", "10": "جازان", "11": "نجران", "12": "الباحة", "13": "الجوف"}
REGION_ALIAS = {"الحدود الشماليه": "09", "الشرقية": "05"}
NATIONALITY = {"السعوديين": "saudi", "السعوديون": "saudi", "سعودي": "saudi", "غير السعوديين": "non_saudi", "غير سعودي": "non_saudi"}
_R2C = {v: k for k, v in REGIONS.items()} | REGION_ALIAS
_ISIC = re.compile(r"^\s*(هـ+|[أبجدوزحطيكلمنسعفصق])\s*(?:ـ\s*(\d+))?\s*/\s*(.+)$")


def system_definitions():
    return dict(
        isic4={k: dict(letter_ar=ar, name_en=v[2]) for ar, v in ISIC4.items() for k in [v[0]]},
        coicop2018={k.zfill(2): dict(name_ar=COICOP2018[k], name_en=COICOP_EN[k]) for k in COICOP2018},
        region={k: dict(name_ar=v) for k, v in REGIONS.items()},
        nationality=dict(saudi=dict(name_ar="سعودي", name_en="Saudi"), non_saudi=dict(name_ar="غير سعودي", name_en="Non-Saudi")))


def tags(label, row_code="", row_label="", row_parent=""):
    """The tags GASTAT's text states for one series (empty dict when none)."""
    out = {}
    label = re.sub(r"\s*\(R\d+C\d+\)", "", label or "")
    m = _ISIC.match(label)
    if m:
        letter = "هـ" if m.group(1).startswith("هـ") else m.group(1)
        sec, word, _ = ISIC4[letter]
        if m.group(2) or word in m.group(3):          # the letter must sit in front of the activity it stands for (a numbered sub-activity carries GASTAT's own code of its parent)
            out["isic4"] = sec
            if m.group(2):
                out["isic4_sub"] = m.group(2)
    code = str(row_code or "").strip()
    if code in COICOP2018 and not row_parent and (row_label or "").strip() == COICOP2018[code] and label.split("|")[0].strip() == COICOP2018[code]:
        out["coicop2018"] = code.zfill(2)
    segs = [s.strip() for s in re.split(r"\s*[|/]\s*", label)]
    for s in segs:
        if s in _R2C and "region" not in out:
            out["region"] = _R2C[s]
        if s in NATIONALITY and "nationality" not in out:
            out["nationality"] = NATIONALITY[s]
    return out
