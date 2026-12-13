# -*- coding: utf-8 -*-
"""Zimska revizija 13.12.2026 — T5 / pitanje 1, drugi pokušaj (13.12.2026 19:17). Samo GET pozivi.

Raspored za prošle dane API ne vraća (0 zapisa), pa se gleda zapis meča u povijesti igrača
(Mannarino, ID 7806, Stockholm 10.11.2026) i ključevi sezonske statistike i perf-breakdowna.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)
from dotenv import load_dotenv  # noqa: E402
load_dotenv(os.path.join(ROOT, ".env"))
from agent import data_fetcher as df  # noqa: E402
N = 0


def get(path, params=None):
    global N
    N += 1
    return df._get(path, params=params)


def keys(x, pre="", out=None, depth=0):
    out = out if out is not None else set()
    if depth > 3:
        return out
    if isinstance(x, dict):
        for k, v in x.items():
            out.add(pre + k)
            keys(v, pre + k + ".", out, depth + 1)
    elif isinstance(x, list) and x:
        keys(x[0], pre + "[].", out, depth + 1)
    return out


pm = get("/atp/player/past-matches/7806", params={"pageSize": 30})
rows = (pm or {}).get("data") or []
print("past-matches Mannarino:", len(rows), "zapisa; ključevi:", sorted(keys(rows[0]))[:70] if rows else None)
for g in rows[:12]:
    s = json.dumps(g, ensure_ascii=False)
    if "Shevchenko" in s or "Stockholm" in s or "2026-11" in s:
        print("  ", s[:900])
for path in ("/atp/player/match-stats/7806", "/atp/player/perf-breakdown/7806"):
    d = get(path)
    print(f"\n{path}:", "NEMA" if not d else sorted(keys(d))[:90])
    if d:
        print("   primjer:", json.dumps(d, ensure_ascii=False)[:700])
print("\nUkupno poziva:", N)
