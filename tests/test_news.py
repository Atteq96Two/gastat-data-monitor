"""News scraper: parsing, lead trimming and card tagging (offline; the live page is only read by the daily job)."""
import pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from gastat import news  # noqa: E402

fails = 0
def check(name, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + name); fails += 0 if ok else 1

PAGE = ('<p class="card-title x">  الهيئة: التوسع في الناتج المحلي الإجمالي </p><p class="card-date">٠٧-١٢-٢٠٢٦</p>'
        '<div class="card-text">جملة أولى. جملة ثانية.</div><a href="https://www.stats.gov.sa/ar/w/news/244">x</a>') * 2
it = news.parse_page(PAGE)
check("parse: one item for a duplicated card", len(it) == 1)
check("parse: id, ISO date, title", it and it[0]["id"] == 244 and it[0]["date"] == "2026-12-07" and it[0]["title"].startswith("الهيئة"))
words = " ".join(["كلمة"] * 30)
lead = news.lead_of(f"{words}. {words}. {words}.")
check("lead: whole sentences, 40 to 60 words", 40 <= len(lead.split()) <= 60 and lead.endswith("."))
long = " ".join(["كلمة"] * 90) + "."
check("lead: overlong first sentence is cut with an ellipsis", news.lead_of(long).endswith("…") and len(news.lead_of(long).split()) <= 61)
named, weak = news.tag(dict(title="ارتفاع الرقم القياسي لأسعار المستهلك", lead=""))
check("tag: title names the CPI card", named == ["cpi"])
named, weak = news.tag(dict(title="إعلان", lead="يتناول سوق العمل"))
check("tag: lead-only match is uncertain, not in scope", named == [] and weak == ["labor"])
sys.exit(1 if fails else 0)
