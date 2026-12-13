# -*- coding: utf-8 -*-
"""Zimska revizija 13.12.2026 — što bi nos naučio danas (13.12.2026 19:25). SAMO ČITA bazu, NIŠTA NE PIŠE.

Isti kod kao dnevni run (`agent.nos_odluka.nauci`), ali rezultat se samo ispisuje (config/nos_tezine.json
se ne dira). Usporedba s težinama spremljenima 08.11.2026 u config/nos_tezine.json.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)
from dotenv import load_dotenv  # noqa: E402
load_dotenv(os.path.join(ROOT, ".env"))
from agent import nos_odluka as no  # noqa: E402
from database import supabase_client as db  # noqa: E402

rows = db.get_rows_for_nos_odluka("2026-07-26")
pr = no.primjeri_iz_redaka(rows)
sad = no.nauci(pr, danas="2026-11-23")
staro = json.load(open(os.path.join(ROOT, "config", "nos_tezine.json"), encoding="utf-8"))
print(f"primjera: {len(pr)} | prozor {sad['prozor']} | n_pickova {sad['n_pickova']} | slobodni član {sad.get('slobodni_clan_pp')}")
print(f"{'znak':18s} {'n':>4s} {'učinak (opis)':>14s} {'težina 23.11.':>14s} {'težina 08.11.':>14s}")
for sid, z in sad["znakovi"].items():
    o = (staro.get("znakovi") or {}).get(sid) or {}
    print(f"{sid:18s} {z['n']:4d} {str(z['ucinak_pp']):>14s} {z['tezina_pp']:>14.2f} {float(o.get('tezina_pp') or 0):>14.2f}")
