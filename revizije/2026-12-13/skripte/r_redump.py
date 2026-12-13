# -*- coding: utf-8 -*-
"""Zimska revizija 13.12.2026 — ponovni dump dviju tablica koje je prekinuo SSL (13.12.2026 19:02). SAMO CITA."""
import json, os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)
from dotenv import load_dotenv; load_dotenv(os.path.join(ROOT, ".env"))
from database import supabase_client as db
OUT = os.path.join(ROOT, ".cache", "rev_2026-12-13")
def pull(table):
    rows, off = [], 0
    while True:
        ch = []
        for attempt in range(6):
            ch = db._rest("GET", table, params={"select": "*", "offset": str(off), "limit": "1000"})
            if isinstance(ch, list) and ch:
                break
            time.sleep(3)
        rows += ch or []
        if len(ch or []) < 1000:
            break
        off += 1000
    return rows
for t in sys.argv[1:] or ["screenshot_odds", "market_lines"]:
    r = pull(t)
    json.dump(r, open(os.path.join(OUT, f"{t}.json"), "w", encoding="utf-8"), ensure_ascii=False, default=str)
    print(t, len(r))
