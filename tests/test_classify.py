"""Classification tags: only what GASTAT's own text states exactly (gastat/classify.py), and the generated file agrees with the labels."""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from gastat import classify as C  # noqa: E402

fails = 0
def check(name, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + name); fails += 0 if ok else 1

check("isic: letter and sub-activity", C.tags("ج ـ 2 / صناعة البتروكيماويات (R9C3)") == {"isic4": "C", "isic4_sub": "2"})
check("isic: the letter must fit the activity's name", "isic4" not in C.tags("ب / الصناعات التحويلية"))
check("isic: numbered old-layout rows are not tagged", C.tags("3- / الصناعات التحويلية") == {})
check("isic: هـ is section E", C.tags("هــ / إمدادات المياه وأنشطة الصرف الصحي وإدارة النفايات ومعالجتها")["isic4"] == "E")
check("coicop: division by GASTAT's own row code and name", C.tags("التبغ | الأرقام القياسية", "2", "التبغ", "") == {"coicop2018": "02"})
check("coicop: a group row (has a parent) is not a division", C.tags("التبغ | الأرقام القياسية", "2", "التبغ", "1") == {})
check("coicop: a name that is not the code's division is not tagged", C.tags("الصحة | x", "2", "الصحة", "") == {})
check("region: exact name only", C.tags("الرياض | الإجمالي") == {"region": "01"} and C.tags("الرياض (الميناء الجاف)") == {} and C.tags("إجمالي زوار المدينة المنورة") == {})
check("region: spelling variant of the northern borders", C.tags("الحدود الشماليه / x") == {"region": "09"})
check("nationality: exact segments", C.tags("الجنسية / غير السعوديين / ذكور")["nationality"] == "non_saudi" and C.tags("ألمنيوم (حلق جنب سعودي)") == {})
cl = json.loads((ROOT / "catalog" / "classification.json").read_text(encoding="utf-8"))
cat = {d["dataset_id"]: d for d in json.loads((ROOT / "catalog" / "catalog.json").read_text(encoding="utf-8"))["datasets"]}
check("every tagged dataset is in the catalog and lists its systems", all(ds in cat and {k for t in m.values() for k in t if k != "isic4_sub"} == set(cat[ds]["classifications"]) for ds, m in cl["series"].items()))
check("every tag value is defined in `systems`", all(v in cl["systems"][k] for m in cl["series"].values() for t in m.values() for k, v in t.items() if k in cl["systems"]))
sys.exit(1 if fails else 0)
