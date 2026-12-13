# -*- coding: utf-8 -*-
"""Zimska revizija 13.12.2026 — tiketi od 09.11. noga po nogu i uloga nos-autsajdera (13.12.2026 19:07).

SAMO ČITA dump. Za svaki pravi tiket: noge, ishod, je li noga nos-autsajder, je li tiket izgubljen
SAMO zbog te noge, i što bi bilo da je u istom meču igran modelov pick (protivnik autsajdera).
    python revizije/2026-12-13/skripte/r_nos_tiketi.py
"""
import importlib.util
import io
import contextlib
import os

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("u", os.path.join(HERE, "r_uskladenost.py"))
with contextlib.redirect_stdout(io.StringIO()):
    u = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(u)

tk = {t["id"]: t for t in u.load("tickets")}
legs = {}
for l in u.tm:
    t = tk.get(l["ticket_id"]) or {}
    if t.get("status") in ("won", "lost", "pending") and str(t.get("ticket_date")) >= "2026-11-09":
        legs.setdefault(l["ticket_id"], []).append(l)
am_by = u.by_pair
tot_dog = []
for tid, ls in sorted(legs.items(), key=lambda kv: str(tk[kv[0]]["ticket_date"])):
    t = tk[tid]
    print(f"\n{t['ticket_date']}  {t['status'].upper():5s} kvota {float(t['total_odds']):.2f}")
    others_ok = True
    dog = None
    for l in ls:
        is_dog = "NOS-AUTSAJDER" in str(l.get("risk_notes") or "")
        mark = "  <- NOS-AUTSAJDER" if is_dog else ""
        print(f"   {l['pick'][:24]:24s} @{float(l['odds']):.2f} conf {l.get('confidence')}  {l.get('result')}{mark}")
        if is_dog:
            dog = l
        elif l.get("result") not in ("won", "void"):
            others_ok = False
    if dog:
        cand = [r for r in am_by.get(u.key(dog["player1"], dog["player2"]), [])
                if abs((u.d(r["match_date"]) - u.d(dog["match_date"])).days) <= 3]
        a = cand[0] if cand else {}
        mp = a.get("predicted_winner")
        mo = a.get("bookmaker_odds_p1") if mp == a.get("player1") else a.get("bookmaker_odds_p2")
        tot_dog.append((dog["pick"], float(dog["odds"]), dog.get("result"), mp, mo))
        if t["status"] == "lost" and dog.get("result") == "lost" and others_ok:
            print(f"   -> tiket izgubljen SAMO zbog nos-autsajdera; model je birao {mp} @{mo} (pobijedio)")
        elif t["status"] == "won" and dog.get("result") == "won":
            print(f"   -> nos-autsajder pogodio; modelov pick {mp} @{mo} bi izgubio")
        else:
            print(f"   -> ostale noge: {'sve dobivene' if others_ok else 'barem jedna izgubljena'}; modelov pick {mp} @{mo}")
print("\nNos-autsajder po meču (isti meč na dva tiketa = jednom):")
seen = set()
for p, o, r, mp, mo in tot_dog:
    if p in seen:
        continue
    seen.add(p)
    print(f"   {p:24s} @{o:.2f} {r:5s} | model: {mp} @{mo}")
