# -*- coding: utf-8 -*-
"""Zimska revizija 13.12.2026 — T7 berba: tijek tie-breakova poen po poen (13.12.2026 19:19).

Samo GET pozivi na RapidAPI (korisnikov OK 13.12.2026: "smiješ da, možeš trošiti i api").
1) ID-ovi igrača: ATP ljestvica (top 300) + igrači iz naše baze.
2) Za svakog: `past-matches` (stranice dok mečevi ne odu prije 2025-01-01).
3) Za svaki meč s tie-brekom (7-6 / 6-7) od 2025-01-01 do 2026-11-30: `links.pointByPoint`.
Keš: .cache/rev_2026-12-13/pbp/ (ponovno pokretanje ne ponavlja pozive). Broji pozive.
    python revizije/2026-12-13/skripte/r_tb_berba.py
"""
import json
import os
import sys
import time

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)
from dotenv import load_dotenv  # noqa: E402
load_dotenv(os.path.join(ROOT, ".env"))
from agent import data_fetcher as df  # noqa: E402

OUT = os.path.join(ROOT, ".cache", "rev_2026-12-13", "pbp")
os.makedirs(OUT, exist_ok=True)
HOST = "https://tennis-api-atp-wta-itf.p.rapidapi.com"
OD, DO = "2025-01-01", "2026-11-30"
N = {"poziva": 0}


def get(path, params=None):
    N["poziva"] += 1
    return df._get(path, params=params)


def get_link(link):
    for attempt in range(3):
        df._wait_turn()
        N["poziva"] += 1
        try:
            r = requests.get(HOST + link, headers=df.HEADERS, timeout=25)
        except requests.RequestException:
            time.sleep(3)
            continue
        if r.status_code == 429:
            time.sleep(60)
            continue
        if r.status_code >= 500:
            time.sleep(3)
            continue
        try:
            return r.status_code, r.json()
        except ValueError:
            return r.status_code, None
    return None, None


# 1) igrači
ids = {}
for page in (1, 2, 3):
    d = get("/atp/ranking/singles", params={"pageSize": 100, "pageNo": page})
    for e in (d or {}).get("data") or []:
        p = e.get("player") or {}
        if p.get("id"):
            ids[str(p["id"])] = p.get("name")
am = json.load(open(os.path.join(ROOT, ".cache", "rev_2026-12-13", "analyzed_matches.json"), encoding="utf-8"))
for r in am:
    for k, n in (("player1_id", "player1"), ("player2_id", "player2")):
        if r.get(k) and str(r[k]).isdigit():
            ids.setdefault(str(r[k]), r[n])
print("igrača:", len(ids))

# 2) mečevi
mpath = os.path.join(OUT, "_matches.json")
matches = json.load(open(mpath, encoding="utf-8")) if os.path.exists(mpath) else {}
done_players = set(matches.get("_players_done", []))
for i, pid in enumerate(sorted(ids)):
    if pid in done_players:
        continue
    page = 1
    while page <= 4:
        d = get(f"/atp/player/past-matches/{pid}", params=({"pageNo": page} if page > 1 else None))
        rows = (d or {}).get("data") or []
        if not rows:
            break
        oldest = "9999"
        for g in rows:
            dt = str(g.get("date") or "")[:10]
            oldest = min(oldest, dt)
            res = str(g.get("result") or "")
            if OD <= dt <= DO and ("7-6" in res or "6-7" in res):
                link = (g.get("links") or {}).get("pointByPoint")
                if link:
                    matches[str(g.get("matchKey") or g.get("id"))] = {
                        "date": dt, "p1": (g.get("player1") or {}).get("name"), "p2": (g.get("player2") or {}).get("name"),
                        "p1id": g.get("player1Id"), "p2id": g.get("player2Id"), "winner": g.get("match_winner"),
                        "result": res, "odd1": g.get("odd1"), "odd2": g.get("odd2"), "tid": g.get("tournamentId"),
                        "tname": (g.get("tournament") or {}).get("name"), "rankId": (g.get("tournament") or {}).get("rankId"),
                        "roundId": g.get("roundId"), "link": link}
        if oldest < OD or not d.get("hasNextPage"):
            break
        page += 1
    done_players.add(pid)
    if i % 25 == 0:
        matches["_players_done"] = sorted(done_players)
        json.dump(matches, open(mpath, "w", encoding="utf-8"), ensure_ascii=False)
        print(f"  igrači {i + 1}/{len(ids)} | TB mečeva {len(matches) - 1} | poziva {N['poziva']}", flush=True)
matches["_players_done"] = sorted(done_players)
json.dump(matches, open(mpath, "w", encoding="utf-8"), ensure_ascii=False)
# 13.12.2026 (isti dan, nakon prvog pokretanja): poen po poen samo za Challenger i ATP tour
# (rankId 2, 3, 4, 7 = ATP 250/500, Masters, Grand Slam, Finals) — bez Futuresa (0), Challengera (1, ~2.800 poziva
# više), Davis Cupa (5) i Olimpijskih (9); kvalifikacije tih turnira ostaju.
RANKS = {2, 3, 4, 7}
keys = [k for k in matches if not k.startswith("_") and matches[k].get("rankId") in RANKS]
print("TB mečeva za berbu:", len(keys), "| poziva do sada:", N["poziva"], flush=True)

# 3) poen po poen
ok = bad = 0
for j, k in enumerate(keys):
    f = os.path.join(OUT, k.replace("/", "_") + ".json")
    if os.path.exists(f):
        ok += 1
        continue
    st, d = get_link(matches[k]["link"])
    if st == 200 and d and d.get("success"):
        json.dump(d, open(f, "w", encoding="utf-8"), ensure_ascii=False)
        ok += 1
    else:
        bad += 1
    if j % 200 == 0:
        print(f"  pbp {j + 1}/{len(keys)} | ok {ok} | bez podataka {bad} | poziva {N['poziva']}", flush=True)
print(f"GOTOVO: pbp ok {ok}, bez podataka {bad}, ukupno poziva {N['poziva']}")
