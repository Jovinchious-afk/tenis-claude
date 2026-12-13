# -*- coding: utf-8 -*-
"""Zimska revizija 13.12.2026 — T5 i pitanje 1: što RapidAPI daje (13.12.2026 19:16). Samo GET pozivi (korisnikov OK 13.12.).

Ispisuje: (1) polja rasporeda za Stockholm 09.–10.11.2026 (ima li oznake LL/Q u `seed1`/`seed2`);
(2) ključeve `/atp/player/match-stats/{id}` (sezonska statistika igrača); (3) ključeve
`/atp/player/perf-breakdown/{id}`. Broji pozive.
    python revizije/2026-12-13/skripte/r_api_probe.py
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


def walk_keys(x, pre="", out=None, depth=0):
    out = out if out is not None else set()
    if depth > 3:
        return out
    if isinstance(x, dict):
        for k, v in x.items():
            out.add(pre + k)
            walk_keys(v, pre + k + ".", out, depth + 1)
    elif isinstance(x, list) and x:
        walk_keys(x[0], pre + "[].", out, depth + 1)
    return out


for day in ("2026-11-09", "2026-11-10"):
    data = get(f"/atp/fixtures/{day}")
    items = (data or {}).get("data") or []
    print(f"\n/atp/fixtures/{day}: {len(items)} zapisa (1. stranica)")
    shown = 0
    for g in items:
        s = json.dumps(g, ensure_ascii=False)
        if any(n in s for n in ("Mannarino", "Shevchenko", "Assche")):
            p1 = (g.get("player1") or {}).get("name")
            p2 = (g.get("player2") or {}).get("name")
            print(f"   {p1} – {p2} | seed1={g.get('seed1')!r} seed2={g.get('seed2')!r}")
            shown += 1
    seeds = sorted({str(g.get('seed1')) for g in items} | {str(g.get('seed2')) for g in items})
    print("   sve vrijednosti seed1/seed2 tog dana:", seeds[:40])
    if items:
        print("   ključevi zapisa:", sorted(walk_keys(items[0]))[:60])

# Mannarino: ID iz naše baze
am = json.load(open(os.path.join(ROOT, ".cache", "rev_2026-12-13", "analyzed_matches.json"), encoding="utf-8"))
pid = next((r["player1_id"] if "Mannarino" in r["player1"] else r["player2_id"]) for r in am
           if "Mannarino" in (r["player1"] + r["player2"]))
for path in (f"/atp/player/match-stats/{pid}", f"/atp/player/perf-breakdown/{pid}"):
    d = get(path)
    ks = sorted(walk_keys(d)) if d else []
    print(f"\n{path}: {'NEMA ODGOVORA' if not d else str(len(ks)) + ' ključeva'}")
    print("   ", ks[:80])
print(f"\nUkupno poziva: {N}")
