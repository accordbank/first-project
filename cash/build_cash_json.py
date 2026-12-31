#!/usr/bin/env python3
"""Збирає cash.json для дашборду готівкових курсів з виходів скриптів fx-cash.

Вхід (у папці raw): cash_latest.json (банки, каса), tg_latest.json (обмінники:
канали й сайти), minfin_latest.json (Мінфін), kurs_latest.json (kurs.com.ua).
Вихід: cash.json поруч зі сторінкою cash.html.

Запуск: python build_cash_json.py [папка_raw] [вихідний_файл]
"""
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "raw")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "cash.json")
ACCORD = "Акордбанк"


def load(name):
    p = os.path.join(RAW, name)
    if not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def pair(d):
    """{'buy':x,'sell':y} -> [x, y] або None."""
    if not d:
        return None
    b, s = d.get("buy"), d.get("sell")
    if b is None and s is None:
        return None
    return [b, s]


def med(vals):
    vals = [v for v in vals if v is not None]
    return round(statistics.median(vals), 3) if vals else None


cash = load("cash_latest.json")
tg = load("tg_latest.json")
mf = load("minfin_latest.json")
kurs = load("kurs_latest.json")

banks_meta = cash.get("banks", {})
accord_nat = (banks_meta.get(ACCORD) or {}).get("national") or {}

out = {
    "times": {
        "banks": cash.get("time"),
        "exchangers": tg.get("time"),
        "minfin": mf.get("time"),
        "kurs": kurs.get("time"),
    },
    "nbu": cash.get("nbu"),
    "banks_info": {
        n: {"url": b.get("url"), "label": b.get("label"), "note": b.get("note")}
        for n, b in banks_meta.items()
    },
    "ukraine": {},
    "cities": [],
}

# --- по Україні
avg = (cash.get("averages") or {}).get("ukraine") or {}
comp = avg.get("competitors") or {}
mn = mf.get("national") or {}
fu = mf.get("finance_ua") or {}
kn = kurs.get("national") or {}
ko = kurs.get("optimal") or {}
out["ukraine"] = {
    "accord": {c: pair(accord_nat.get(c)) for c in ("USD", "EUR")},
    "banks": {c: pair(comp.get(c)) for c in ("USD", "EUR")},
    "banks_n": (comp.get("USD") or {}).get("n"),
    "banks_how": avg.get("how") or {},
    "minfin": {"USD": pair(mn.get("usd")), "EUR": pair(mn.get("eur")),
               "n": (mn.get("usd") or {}).get("count_buy")},
    "finance_ua": {"USD": pair(fu.get("USD")), "EUR": pair(fu.get("EUR")),
                   "time": fu.get("time")},
    "kurs": {"USD": pair(ko.get("usd")), "USD_NEW": pair(ko.get("usdb")),
             "EUR": pair(ko.get("eur")),
             "MAIN": ({"p": [kurs["optimal_usd_main"].get("buy"), kurs["optimal_usd_main"].get("sell")], "basis": kurs["optimal_usd_main"].get("basis"), "note": kurs["optimal_usd_main"].get("note")} if kurs.get("optimal_usd_main") else None),
             "banks_USD": [kn.get("USD", {}).get("banks_buy"), kn.get("USD", {}).get("banks_sell")] if kn.get("USD") else None,
             "banks_EUR": [kn.get("EUR", {}).get("banks_buy"), kn.get("EUR", {}).get("banks_sell")] if kn.get("EUR") else None},
}

# --- міста
tg_c = tg.get("cities") or {}
mf_c = mf.get("cities") or {}
k_c = kurs.get("cities") or {}
avg_c = (cash.get("averages") or {}).get("cities") or {}

for name, c in (cash.get("cities") or {}).items():
    banks = []
    accord = None
    for bn, b in (c.get("banks") or {}).items():
        r = b.get("rates") or {}
        row = {"name": bn, "level": b.get("level"),
               "USD": pair(r.get("USD")), "EUR": pair(r.get("EUR"))}
        if bn == ACCORD:
            accord = row
        else:
            banks.append(row)
    if accord is None:
        accord = {"name": ACCORD, "level": "сайт",
                  "USD": pair(accord_nat.get("USD")), "EUR": pair(accord_nat.get("EUR"))}
    ac = avg_c.get(name) or {}
    comp_c = ac.get("competitors") or {}

    # обмінники: канали й сайти
    t = tg_c.get(name) or {}
    td = t.get("dashboard") or {}
    sources = []
    for s in t.get("sources") or []:
        q = (s.get("quotes") or [{}])[0]
        rr = q.get("rates") or {}
        sources.append({
            "name": s.get("name"), "url": s.get("url"), "time": q.get("time"),
            "kind": q.get("kind"),
            "USD": rr.get("USD"), "USD_OLD": rr.get("USD_WHITE"), "EUR": rr.get("EUR"),
            "counted": s.get("counted", True),
            "why": s.get("needs_check_skipped") or s.get("skip_reason"),
        })
    exch = None
    if td:
        exch = {
            "split": bool(td.get("split")),
            "USD": pair(td.get("usd_new") or td.get("usd")),
            "USD_OLD": pair(td.get("usd_old")),
            "EUR": pair(td.get("eur")),
            "n": (td.get("usd_new") or td.get("usd") or {}).get("n"),
            "sources": sources,
        }

    m = mf_c.get(name) or {}
    md = m.get("dashboard") or {}
    minfin = None
    if md:
        minfin = {
            "url": m.get("url"),
            "own_offers": md.get("own_offers"),
            "USD": pair(md.get("minfin_usd")),
            "EUR": pair(md.get("minfin_eur")),
            "n": (md.get("minfin_usd") or {}).get("count_buy"),
            "USD_NEW": pair(md.get("usd_new")),
        }
        # пастка Мінфіну: без заявок у місті сторінка міста показує середнє по Україні
        # (та сама кількість заявок, що й по Україні) — тоді своїх заявок у місті немає
        nu = (mn.get("usd") or {}).get("count_buy")
        if minfin["own_offers"] and nu and minfin["n"] is not None and minfin["n"] >= nu:
            minfin["own_offers"] = False
            minfin["USD_NEW"] = None
        # заявок у місті немає: інформаційно показуємо середнє Мінфіну по Україні
        if not minfin["own_offers"]:
            minfin["USD"] = minfin["USD"] or pair(mn.get("usd"))
            minfin["EUR"] = minfin["EUR"] or pair(mn.get("eur"))

    k = k_c.get(name) or {}
    kd = k.get("dashboard") or {}
    kursd = None
    if kd:
        def rng(cur):
            return ((k.get(cur) or {}).get("range"))
        kursd = {
            "url": k.get("url"),
            "USD": pair(kd.get("usd_old") or kd.get("usd")),
            "USD_NEW": pair(kd.get("usd_new")),
            "EUR": pair(kd.get("eur")),
            "n": (kd.get("usd") or kd.get("usd_old") or {}).get("n"),
            "range_USD": rng("usd"), "range_EUR": rng("eur"),
            "time": (k.get("usd") or {}).get("last_update"),
        }
        if not any([kursd["USD"], kursd["USD_NEW"], kursd["EUR"], kursd["range_USD"]]):
            kursd = None

    fu_c = (mf.get("finance_ua_cities") or {}).get(name)
    fud = None
    if fu_c and fu_c.get("points"):
        pts = {}
        for pnt in fu_c["points"]:
            key = (pnt.get("name"), pnt.get("address"))
            e = pts.setdefault(key, {"name": pnt.get("name"), "address": pnt.get("address"), "time": pnt.get("time")})
            e[pnt.get("currency")] = [pnt.get("buy"), pnt.get("sell")]
        fud = {"url": fu_c.get("url"), "n": fu_c.get("n"),
               "USD": pair(fu_c.get("usd")), "EUR": pair(fu_c.get("eur")),
               "range_USD": fu_c.get("range_usd"), "range_EUR": fu_c.get("range_eur"),
               "points": list(pts.values())}

    def um(d):
        u = (d or {}).get("usd_main")
        if not u or u.get("buy") is None and u.get("sell") is None:
            return None
        return {"p": [u.get("buy"), u.get("sell")], "basis": u.get("basis"), "note": u.get("note")}
    if exch:
        exch["MAIN"] = um(td)
        if (td.get("usd_main") or {}).get("n"):
            exch["n"] = td["usd_main"]["n"]
    if kursd:
        kursd["MAIN"] = um(kd)
    if minfin:
        minfin["MAIN"] = um(md)
        if (md.get("usd_main") or {}).get("own_offers") is False:
            minfin["own_offers"] = False

    out["cities"].append({
        "name": name,
        "oblast": c.get("oblast"),
        "accord": accord,
        "banks": banks,
        "banks_avg": {cur: pair(comp_c.get(cur)) for cur in ("USD", "EUR")},
        "banks_n": (comp_c.get("USD") or {}).get("n") or len(banks),
        "exchangers": exch,
        "minfin": minfin,
        "kurs": kursd,
        "finance_ua": fud,
    })

out["cities"].sort(key=lambda x: x["name"])

try:
    _a = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "raw", "accord_app_latest.json"), encoding="utf-8"))["rates"]
    out["accord_app"] = {"USD": [_a.get("usd_buy"), _a.get("usd")], "EUR": [_a.get("eur_buy"), _a.get("eur")], "at": _a.get("src_time")}
except Exception:
    out["accord_app"] = None
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
print("cash.json:", len(out["cities"]), "міст,", os.path.getsize(OUT), "байт")
