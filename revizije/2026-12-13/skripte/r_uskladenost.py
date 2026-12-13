# -*- coding: utf-8 -*-
"""Zimska revizija 13.12.2026 — T9 usklađenost zapisa: noga tiketa naspram analyzed_matches (13.12.2026 19:03).

SAMO ČITA dump .cache/rev_2026-12-13 (r_dump.py). Za svaku nogu tiketa traži analizu istog para
(±3 dana, najbliži datum) i uspoređuje `ticket_matches.pick` s `analyzed_matches.predicted_winner`.
Razlozi razlike: NOS-AUTSAJDER (risk_notes / key_factors), ponovna analiza (drugi created_at), ostalo.
    python revizije/2026-12-13/skripte/r_uskladenost.py
"""
import datetime as dt
import json
import os
import unicodedata
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
DUMP = os.path.join(ROOT, ".cache", "rev_2026-12-13")


def load(n):
    return json.load(open(os.path.join(DUMP, f"{n}.json"), encoding="utf-8"))


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(s.replace("-", " ").replace(".", " ").split())


def key(a, b):
    return frozenset([norm(a), norm(b)])


def d(x):
    return dt.date.fromisoformat(str(x)[:10])


am = load("analyzed_matches")
tm = load("ticket_matches")
tk = {t["id"]: t for t in load("tickets")}
by_pair = {}
for r in am:
    by_pair.setdefault(key(r["player1"], r["player2"]), []).append(r)

rows = []
for l in tm:
    t = tk.get(l["ticket_id"]) or {}
    cand = by_pair.get(key(l["player1"], l["player2"]), [])
    cand = [r for r in cand if abs((d(r["match_date"]) - d(l["match_date"])).days) <= 3]
    a = min(cand, key=lambda r: abs((d(r["match_date"]) - d(l["match_date"])).days)) if cand else None
    nos_aut = "NOS-AUTSAJDER" in str(l.get("risk_notes") or "") or any(
        "NOS-AUTSAJDER" in str(x) for x in (l.get("key_factors") or []))
    cs = (a or {}).get("context_snapshot") or {}
    if isinstance(cs, str):
        try:
            cs = json.loads(cs)
        except ValueError:
            cs = {}
    no = cs.get("nos_odluka") if isinstance(cs, dict) else None
    rows.append({
        "ticket_date": t.get("ticket_date"), "status": t.get("status"), "match_date": l["match_date"],
        "p1": l["player1"], "p2": l["player2"], "leg_pick": l["pick"], "leg_conf": l.get("confidence"),
        "leg_odds": l.get("odds"), "leg_result": l.get("result"),
        "am_pick": (a or {}).get("predicted_winner"), "am_conf": (a or {}).get("predicted_confidence"),
        "am_correct": (a or {}).get("prediction_correct"), "am_n": len(cand),
        "nos_aut": nos_aut, "na_tiketu": (no or {}).get("na_tiketu") if isinstance(no, dict) else None,
        "tournament": l.get("tournament"),
    })

real = [r for r in rows if r["status"] in ("won", "lost", "pending")]
ao = [r for r in rows if r["status"] == "analysis_only"]
print(f"noge ukupno {len(rows)}: pravi tiketi {len(real)}, 'samo analiza' {len(ao)}")
for name, grp in (("PRAVI TIKETI", real), ("SAMO ANALIZA", ao)):
    nomatch = [r for r in grp if r["am_pick"] is None]
    same = [r for r in grp if r["am_pick"] is not None and norm(r["am_pick"]) == norm(r["leg_pick"])]
    diff = [r for r in grp if r["am_pick"] is not None and norm(r["am_pick"]) != norm(r["leg_pick"])]
    print(f"\n== {name}: {len(grp)} nogu | isti pick {len(same)} | RAZLIČIT {len(diff)} | bez analize {len(nomatch)}")
    c = Counter("nos-autsajder" if r["nos_aut"] else "ostalo" for r in diff)
    print("   razlozi razlike:", dict(c))
    for r in sorted(diff, key=lambda r: r["match_date"]):
        print(f"   {r['match_date']} {r['tournament'][:28]:28s} tiket={r['leg_pick'][:22]:22s} ({r['leg_conf']}, @{r['leg_odds']}, {r['leg_result']})"
              f" | baza={str(r['am_pick'])[:22]:22s} ({r['am_conf']}, točno={r['am_correct']}) | nos_aut={r['nos_aut']} na_tiketu={r['na_tiketu']}")
    ns = [r for r in grp if r["leg_conf"] is not None and float(r["leg_conf"]) < 50]
    print(f"   noge s pouzdanošću < 50 (prikaz 'model's lean, NO SELECTION'): {len(ns)}"
          + (f"; od toga nos-autsajder {sum(r['nos_aut'] for r in ns)}" if ns else ""))

print("\n== TRAŽENI SLUČAJEVI")
for r in rows:
    names = norm(r["p1"]) + " " + norm(r["p2"])
    if ("kecmanovic" in names and "rinderknech" in names) or ("shelton" in names and "jodar" in names) \
            or ("mannarino" in names and "shevchenko" in names) or ("van assche" in names and "shevchenko" in names):
        print(f"   {r['ticket_date']} [{r['status']}] {r['p1']} – {r['p2']} ({r['match_date']}): tiket={r['leg_pick']} conf={r['leg_conf']} "
              f"@{r['leg_odds']} ishod={r['leg_result']} | baza={r['am_pick']} conf={r['am_conf']} točno={r['am_correct']} | nos_aut={r['nos_aut']}")
