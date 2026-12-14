# -*- coding: utf-8 -*-
"""Supabase SAMO ČITANJE u datoteku — za skeptika i /mjerenje (14.12.2026 15:25).

Nastalo uz "Skeptik v2": skeptik prvo SAM izvuče podatke i izračuna, a tek onda čita pozivateljev opis.
Postoji samo GET (nikad upis ni brisanje). Ključ se čita iz .env i nikad se ne ispisuje. Izlaz smije
biti samo u `.cache/` (izvan gita).

    python baza_citaj.py --tablica analyzed_matches \
        --stupci "match_date,player1,player2,actual_winner,bookmaker_odds_p1,bookmaker_odds_p2,tournament" \
        --snimka "e1s=p1_elo_surface,e2s=p2_elo_surface" \
        --filtar "match_date=gte.2026-08-08;actual_winner=not.is.null" --red match_date.asc \
        --izlaz .cache/skeptik/am.pkl

  --snimka  polja iz JSON stupca context_snapshot (ime=ključ), vraćaju se kao tekst
  --filtar  PostgREST uvjeti odvojeni s ';' (npr. "status=eq.won;ticket_date=gte.2026-10-01")
Tablice: tickets, ticket_matches, analyzed_matches, market_lines, elo_cache, player_scouting,
player_match_history, tournament_history, model_weights, performance_log, screenshot_odds, tickets_povijest.
"""
import argparse
import os
import sys

import pandas as pd
import requests
from dotenv import load_dotenv

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tablica", required=True)
    ap.add_argument("--stupci", default="*")
    ap.add_argument("--snimka", default="")
    ap.add_argument("--json-stupac", default="context_snapshot")
    ap.add_argument("--filtar", default="")
    ap.add_argument("--red", default="")
    ap.add_argument("--najvise", type=int, default=0)
    ap.add_argument("--izlaz", required=True)
    a = ap.parse_args()

    izlaz = os.path.abspath(a.izlaz)
    if not os.path.normcase(izlaz).startswith(os.path.normcase(os.path.join(ROOT, ".cache") + os.sep)):
        raise SystemExit("Izlaz smije biti samo u .cache/ (npr. .cache/skeptik/x.pkl)")
    load_dotenv(os.path.join(ROOT, ".env"))
    url = os.environ["SUPABASE_URL"].rstrip("/") + "/rest/v1/" + a.tablica
    key = os.environ["SUPABASE_KEY"]
    h = {"apikey": key, "Authorization": f"Bearer {key}"}
    sel = a.stupci
    if a.snimka:
        sel += "," + ",".join(f"{k.strip()}:{a.json_stupac}->>{v.strip()}"
                              for k, v in (x.split("=", 1) for x in a.snimka.split(",") if x.strip()))
    params = {"select": sel}
    for uv in [x for x in a.filtar.split(";") if x.strip()]:
        k, v = uv.split("=", 1)
        params[k.strip()] = v.strip()
    if a.red:
        params["order"] = a.red
    rows, off = [], 0
    while True:
        p = dict(params, limit=1000, offset=off)
        r = requests.get(url, headers=h, params=p, timeout=90)       # SAMO GET
        if r.status_code >= 400:
            raise SystemExit(f"Greška {r.status_code}: {r.text[:300]}")
        b = r.json()
        rows += b
        if len(b) < 1000 or (a.najvise and len(rows) >= a.najvise):
            break
        off += 1000
    if a.najvise:
        rows = rows[:a.najvise]
    d = pd.DataFrame(rows)
    os.makedirs(os.path.dirname(izlaz), exist_ok=True)
    if izlaz.endswith(".csv"):
        d.to_csv(izlaz, index=False)
    else:
        d.to_pickle(izlaz)
    print(f"{a.tablica}: {len(d)} redaka → {os.path.relpath(izlaz, ROOT)}")
    for c in d.columns:
        print(f"  {c}: prazno {d[c].isna().mean():.1%}")


if __name__ == "__main__":
    main()
