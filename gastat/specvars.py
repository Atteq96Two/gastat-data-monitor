"""Round 12: a date range written in a card's text is read from the stored table, never typed into the spec.

A spec string may hold `{{token}}`; `resolve(spec)` fills it before the card is built:
    {{from:DS}}  first period of the table, in words by its own kind (a month «يناير 2025», a quarter «الربع الثاني 2025», a year «2017»)
    {{from_m:DS}} {{from_q:DS}} {{from_y:DS}}   first month / quarter / year the table prints (the year is the first period's year of any kind for from_y)
    {{last_m:DS}} {{last_q:DS}}                 last month / quarter
    {{years_before_m:DS}} the years printed only as annual values before the first month
    {{n_q:DS}}   number of quarters the table prints
    {{param:KEY}} {{param:KEY+N}}  a month written once in the spec's own `params` (the date GASTAT states for a methodology change) and the same month N months later
An unknown token or a table with no such period raises: a card is never built with a made-up range."""
import glob, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent.parent
MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
QN = ["الأول", "الثاني", "الثالث", "الرابع"]
TOKEN = re.compile(r"\{\{\s*([a-z_]+)\s*:\s*([^}]+?)\s*\}\}")
_cache = {}


def periods(ds):
    if ds not in _cache:
        import pandas as pd
        p = glob.glob(str(ROOT / "data" / "*" / f"{ds}.parquet"))
        if not p:
            raise KeyError(f"specvars: no stored table {ds}")
        t = pd.read_parquet(p[0], columns=["period", "period_type"])
        _cache[ds] = {k: sorted(set(g["period"])) for k, g in t.groupby("period_type")}
    return _cache[ds]


def say(p):
    m = re.fullmatch(r"(\d{4})-(\d{2})", p)
    if m:
        return f"{MONTHS[int(m[2]) - 1]} {m[1]}"
    m = re.fullmatch(r"(\d{4})-Q(\d)", p)
    if m:
        return f"الربع {QN[int(m[2]) - 1]} {m[1]}"
    return p


def _plus(p, n):
    y, m = map(int, p.split("-"))
    k = y * 12 + m - 1 + n
    return f"{k // 12}-{k % 12 + 1:02d}"


def _one(kind, arg, params):
    if kind == "param":
        key, _, plus = arg.partition("+")
        p = params[key.strip()]
        return say(_plus(p, int(plus)) if plus else p)
    per = periods(arg)
    pick = {"from_m": ("month", 0), "from_q": ("quarter", 0), "last_m": ("month", -1), "last_q": ("quarter", -1)}
    if kind in pick:
        t, i = pick[kind]
        return say(per[t][i])
    if kind == "from_y":
        return min(p[:4] for v in per.values() for p in v)
    if kind == "years_before_m":                  # the annual-only years that come before the first month, joined «2021 و2022»
        y0 = per["month"][0][:4]
        return " و".join(y for y in per["year"] if y < y0)
    if kind == "n_q":
        return str(len(per["quarter"]))
    if kind == "from":
        for t in ("month", "quarter", "year"):
            if t in per:
                return say(per[t][0])
    raise KeyError(f"specvars: unknown token {kind}:{arg}")


def resolve(o, params=None):
    if isinstance(o, dict):
        params = o.get("params", params) if "params" in o else params
        return {k: resolve(v, params) for k, v in o.items()}
    if isinstance(o, list):
        return [resolve(v, params) for v in o]
    if isinstance(o, str) and "{{" in o:
        return TOKEN.sub(lambda m: _one(m[1], m[2], params or {}), o)
    return o
