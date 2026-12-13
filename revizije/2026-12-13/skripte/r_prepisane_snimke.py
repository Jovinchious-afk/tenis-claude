# -*- coding: utf-8 -*-
"""Zimska revizija 13.12.2026 — koliko je snimki nos-odluke od 09.11. prebrisano ponovnom analizom (13.12.2026 19:47).

Provjera kritičara: `analyzed_matches.created_at` (prvi upis) naspram `nos_odluka.tezine` (sat runa koji je
zapisao snimku). Različit dan = snimku je prebrisao kasniji run, pa `na_tiketu` i `bez_nosa_na_tiketu`
opisuju samo ZADNJI dan. SAMO ČITA dump.
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
am = json.load(open(os.path.join(ROOT, ".cache", "rev_2026-12-13", "analyzed_matches.json"), encoding="utf-8"))
tm = json.load(open(os.path.join(ROOT, ".cache", "rev_2026-12-13", "ticket_matches.json"), encoding="utf-8"))
tk = {t["id"]: t for t in json.load(open(os.path.join(ROOT, ".cache", "rev_2026-12-13", "tickets.json"), encoding="utf-8"))}
legs = {}
for l in tm:
    t = tk.get(l["ticket_id"]) or {}
    if t.get("status") in ("won", "lost", "pending"):
        legs.setdefault(frozenset([l["player1"], l["player2"]]), []).append((t["ticket_date"], l["pick"]))
n = pre = izgubljeno = 0
for r in am:
    if str(r.get("match_date"))[:10] < "2026-11-09":
        continue
    cs = r.get("context_snapshot") or {}
    no = cs.get("nos_odluka") if isinstance(cs, dict) else None
    if not isinstance(no, dict) or not no.get("tezine"):
        continue
    n += 1
    d_created = str(r.get("created_at"))[:10]                     # GGGG-MM-DD
    t = str(no.get("tezine"))                                      # "DD.MM.GGGG HH:MM"
    d_snap = f"{t[6:10]}-{t[3:5]}-{t[0:2]}"
    if d_snap != d_created:
        pre += 1
        L = legs.get(frozenset([r["player1"], r["player2"]]), [])
        ranije = [x for x in L if str(x[0])[:10] < d_snap]
        if ranije and not no.get("na_tiketu"):
            izgubljeno += 1
            print(f"  izgubljena oznaka: {r['player1']} – {r['player2']} ({r['match_date']}): tiketi {ranije}; snimka od {t}")
print(f"analiza od 09.11. sa snimkom nos-odluke: {n} | prebrisano kasnijim runom: {pre} | od toga s izgubljenom oznakom tiketa: {izgubljeno}")
