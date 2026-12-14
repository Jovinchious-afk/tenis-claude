# -*- coding: utf-8 -*-
"""K28, test A na NAŠIM mečevima (14.12.2026 15:05): ELO favorit ≠ favorit naše kvote → je li favorit kvote podcijenjen?

Prag i definicije zapisani PRIJE gledanja ishoda: revizije/2026-12-14/PRAGOVI_VISEFAKTORSKI_2026-12-14.md
(dodatak "K28 test A") i DECISION_INPUTS.md K28. Bazu samo ČITA.
    python revizije/2026-12-14/skripte/r_k28_test_a.py --broj    # samo brojevi uzorka, BEZ ishoda
    python revizije/2026-12-14/skripte/r_k28_test_a.py           # puni izračun
"""
import os
import sys

import numpy as np
import pandas as pd
import requests
from dotenv import load_dotenv

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
load_dotenv(os.path.join(ROOT, ".env"))
URL = os.environ["SUPABASE_URL"].rstrip("/") + "/rest/v1/analyzed_matches"
KEY = os.environ["SUPABASE_KEY"]
H = {"apikey": KEY, "Authorization": f"Bearer {KEY}"}
SEL = ("match_date,player1,player2,tournament,tournament_level,round,bookmaker_odds_p1,bookmaker_odds_p2,"
       "actual_winner,e1s:context_snapshot->>p1_elo_surface,e2s:context_snapshot->>p2_elo_surface,"
       "e1o:context_snapshot->>p1_elo_overall,e2o:context_snapshot->>p2_elo_overall,"
       "dc:context_snapshot->>is_davis_cup")
TEAM = ("davis cup", "united cup", "atp cup", "laver cup", "billie jean king")
SAMO_BROJ = "--broj" in sys.argv

rows, off = [], 0
while True:
    r = requests.get(URL, headers=H, params={"select": SEL, "order": "match_date.asc", "limit": 1000,
                                             "offset": off}, timeout=90)
    r.raise_for_status()
    b = r.json()
    rows += b
    if len(b) < 1000:
        break
    off += 1000
d = pd.DataFrame(rows)
n0 = len(d)
for c in ("bookmaker_odds_p1", "bookmaker_odds_p2", "e1s", "e2s", "e1o", "e2o"):
    d[c] = pd.to_numeric(d[c], errors="coerce")

# ── Isključenja (redom, svako se broji) ─────────────────────────────────────────────────────────
log = []


def drop(mask, why):
    global d
    log.append((why, int(mask.sum())))
    d = d[~mask].copy()


drop(d.match_date < "2026-05-27", "prije 27.05.2026")
drop(d.tournament.fillna("").str.lower().str.contains("|".join(TEAM)) | (d.dc == "true"), "ekipna natjecanja")
drop(d.actual_winner.isna() | (d.actual_winner == ""), "nema upisanog pobjednika")
drop(~((d.actual_winner == d.player1) | (d.actual_winner == d.player2)), "pobjednik nije ni jedan od dvojice")
drop(~((d.bookmaker_odds_p1 > 1) & (d.bookmaker_odds_p2 > 1)), "nema ispravne kvote za oba")
drop(d.bookmaker_odds_p1 == d.bookmaker_odds_p2, "jednake kvote (nema favorita)")
drop(d.e1s.isna() | d.e2s.isna(), "nema ELO-a na podlozi")
drop((d.e1s == 1500) | (d.e2s == 1500) | (d.e1o == 1500) | (d.e2o == 1500), "ELO 1500 = zadana vrijednost (tihi null)")
drop(d.e1s == d.e2s, "jednak ELO na podlozi")

for why, k in log:
    print(f"  isključeno — {why}: {k}")
d["date"] = pd.to_datetime(d.match_date)
a, b = 1 / d.bookmaker_odds_p1, 1 / d.bookmaker_odds_p2
d["p1_fair"] = a / (a + b)
fav1 = d.p1_fair > 0.5                                   # favorit kvote = player1?
elo1 = d.e1s > d.e2s                                     # ELO favorit (podloga) = player1?
elo1_o = d.e1o > d.e2o                                   # ELO favorit (ukupni) — sporedno
d["dis"] = fav1 != elo1
d["dis_o"] = (fav1 != elo1_o) & (d.e1o != d.e2o)
d["won_fav"] = np.where(fav1, d.actual_winner == d.player1, d.actual_winner == d.player2).astype(float)
d["p_fav"] = np.where(fav1, d.p1_fair, 1 - d.p1_fair)
d["o_fav"] = np.where(fav1, d.bookmaker_odds_p1, d.bookmaker_odds_p2)
d["ss"] = d.match_date >= "2026-07-27"                   # od screenshot kapije: kvota = SuperSport

print(f"\nmečeva u bazi {n0}; uzorak nakon isključenja {len(d)} "
      f"({d.match_date.min()} – {d.match_date.max()})")
print(f"  neslaganje ELO (podloga) i kvote oko favorita: {int(d.dis.sum())} ({d.dis.mean():.1%}); "
      f"od toga od 27.07. (SuperSport): {int((d.dis & d.ss).sum())}")
print(f"  sporedno, ukupni ELO: {int(d.dis_o.sum())}")
if SAMO_BROJ:
    print("\n(--broj: ishod se NE računa)")
    sys.exit(0)


def boot(vals, groups, reps=2000, seed=2812):
    g = pd.Series(vals).groupby(np.asarray(groups))
    s, n = g.sum().to_numpy(), g.size().to_numpy()
    k = np.random.default_rng(seed).integers(0, len(s), (reps, len(s)))
    return s[k].sum(1) / n[k].sum(1)


def red(mask, lbl):
    S = d[mask].sort_values(["date", "player1"])
    if len(S) == 0:
        print(f"  {lbl}: n=0")
        return
    e = (S.won_fav - S.p_fav).to_numpy()
    bs = boot(e, S.tournament.to_numpy())
    h = len(S) // 2
    roi = (S.won_fav * S.o_fav - 1).mean() * 100
    print(f"  {lbl}: n={len(S)}, favorit kvote pobijedi {S.won_fav.mean():.1%}, kvota kaže {S.p_fav.mean():.1%} → "
          f"edge {e.mean() * 100:+.2f}pp [{np.quantile(bs, .025) * 100:+.2f}, {np.quantile(bs, .975) * 100:+.2f}] | "
          f"polovice {e[:h].mean() * 100:+.2f} / {e[h:].mean() * 100:+.2f}pp | ROI po našoj kvoti {roi:+.1f}%")


print("\n=== K28 test A (ODLUČUJE prvi redak: edge > 0 = PREDZNAK PONOVLJEN, ≤ 0 = PADA) ===")
red(d.dis, "NESLAGANJE, ELO podloga, sve od 27.05.")
print("--- sporedno (ne odlučuje) ---")
red(d.dis & d.ss, "neslaganje, samo od 27.07. (SuperSport)")
red(d.dis_o, "neslaganje, ukupni ELO")
red(~d.dis, "SLAGANJE (usporedba)")
# Unutar istog pojasa cijene favorita: neslaganje − slaganje
num = den = 0.0
for lo, hi in ((0.5, 0.55), (0.55, 0.6), (0.6, 0.7), (0.7, 1.01)):
    bnd = (d.p_fav >= lo) & (d.p_fav < hi)
    x, y = d[bnd & d.dis], d[bnd & ~d.dis]
    if len(x) and len(y):
        dx = (x.won_fav - x.p_fav).mean() - (y.won_fav - y.p_fav).mean()
        print(f"  pojas {lo:.2f}–{min(hi, 1):.2f}: neslaganje n={len(x)} {(x.won_fav - x.p_fav).mean() * 100:+.1f}pp | "
              f"slaganje n={len(y)} {(y.won_fav - y.p_fav).mean() * 100:+.1f}pp | razlika {dx * 100:+.1f}pp")
        num += len(x) * dx
        den += len(x)
if den:
    print(f"  razlika unutar pojasa (ponderirano): {num / den * 100:+.2f}pp")
