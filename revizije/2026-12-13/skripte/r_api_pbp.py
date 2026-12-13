# -*- coding: utf-8 -*-
"""Zimska revizija 13.12.2026 — T7: postoji li poen po poen (tijek tie-breaka) u RapidAPI-ju (13.12.2026 19:17).

Uzme Mannarinove mečeve (`past-matches`), nađe one s tie-breakom (7-6 / 6-7) i pozove `links.pointByPoint`
za najviše 2 meča. Ispisuje strukturu odgovora. Samo GET pozivi (korisnikov OK 13.12.2026).
"""
import json
import os
import sys

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)
from dotenv import load_dotenv  # noqa: E402
load_dotenv(os.path.join(ROOT, ".env"))
from agent import data_fetcher as df  # noqa: E402

N = 0
pm = df._get("/atp/player/past-matches/7806", params={"pageSize": 60})
N += 1
rows = (pm or {}).get("data") or []
print("primjer links:", json.dumps(rows[0].get("links"), ensure_ascii=False) if rows else None)
tb = [g for g in rows if "7-6" in str(g.get("result")) or "6-7" in str(g.get("result"))][:2]
host = "https://tennis-api-atp-wta-itf.p.rapidapi.com"
for g in tb:
    link = (g.get("links") or {}).get("pointByPoint")
    print(f"\nmeč {g.get('date')[:10]} {g['player1']['name']} – {g['player2']['name']} {g.get('result')} | link {link}")
    if not link:
        continue
    df._wait_turn()
    r = requests.get(host + link, headers=df.HEADERS, timeout=20)
    N += 1
    print("  status", r.status_code, "| bajtova", len(r.content))
    try:
        d = r.json()
    except ValueError:
        print("  nije JSON:", r.text[:300])
        continue
    s = json.dumps(d, ensure_ascii=False)
    print("  početak odgovora:", s[:1500])
    print("  ... kraj:", s[-600:])
print("\nUkupno poziva:", N)
