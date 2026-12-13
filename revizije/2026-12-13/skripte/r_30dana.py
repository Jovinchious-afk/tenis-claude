# -*- coding: utf-8 -*-
"""Zimska revizija 13.12.2026 — rezultati: zadnjih 30 dana, nos-razdoblje i razdoblje od 05.10. (13.12.2026 19:05).

SAMO ČITA .cache/rev_2026-12-13/base.pkl (r_base.py) i tickets.json. Opis, bez presude (PRAGOVI T10:
alternativa je "bolja" samo uz log-gubitak bolji ≥ 0,005, interval iznad 0 i obje polovice).
    python revizije/2026-12-13/skripte/r_30dana.py
"""
import json
import math
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from r_base import DUMP, edge  # noqa: E402

d = pd.read_pickle(os.path.join(DUMP, "base.pkl"))
d = d[d.p_dev.notna()].copy()
d["fav"] = d.p_dev >= 0.5
d["day"] = d.date.dt.strftime("%Y-%m-%d")


def line(lbl, s):
    n, e, ci, roi = edge(s)
    if not n:
        return f"  {lbl:34s} n=0"
    w = int(s.win.sum())
    return (f"  {lbl:34s} n={n:4d}  {w:3d}–{n - w:<3d} ({100 * w / n:5.1f}%)  cijena {100 * s.p_dev.mean():5.1f}%  "
            f"edge {e:+5.1f} ±{ci:4.1f}  ROI {roi:+6.1f}%")


def block(title, s):
    print(f"\n=== {title} ===")
    print(line("SVE", s))
    print(line("pick = tržišni favorit", s[s.fav]))
    print(line("pick = tržišni autsajder", s[~s.fav]))
    for k, g in s.groupby("tournament"):
        print(line("turnir: " + str(k)[:26], g))
    for k, g in s.groupby("surface"):
        print(line("podloga: " + str(k), g))
    for k, g in s.groupby(s.indoor.map({True: "dvorana", False: "otvoreno"}).fillna("?")):
        print(line("uvjeti: " + k, g))
    order = ["R128", "R64", "R32", "R16", "QF", "SF", "F", "RR"]
    for k in order + sorted(set(s["round"]) - set(order)):
        g = s[s["round"] == k]
        if len(g):
            print(line("runda: " + str(k), g))
    bands = [(0, 1.20), (1.20, 1.35), (1.35, 1.45), (1.45, 1.65), (1.65, 1.90), (1.90, 99)]
    for a, b in bands:
        g = s[(s.odds >= a) & (s.odds < b)]
        if len(g):
            print(line(f"kvota {a:.2f}–{b:.2f}", g))
    cb = [(0, 60), (60, 63), (63, 65), (65, 68), (68, 72), (72, 101)]
    for a, b in cb:
        g = s[(s.conf >= a) & (s.conf < b)]
        if len(g):
            print(line(f"pouzdanost {a}–{b}", g))
    for k, g in s.groupby(s.nose_suit.fillna("bez Nosea")):
        print(line("Nose: " + str(k), g))
    nn = s[s.no_ok]
    if len(nn):
        for k, g in nn.groupby("no_odluka"):
            print(line("nos-odluka: " + str(k), g))
    t = s[s.on_ticket]
    print(line("noge pravog tiketa (model = tiket)", t))


now = d.date.max()
z30 = d[d.tjedan]
nos = d[d.nos_period]
od0510 = d[d.date >= "2026-10-05"]
block("ZADNJIH 30 DANA (13.11.–13.12.2026)", z30)
block("NOS-RAZDOBLJE (od 09.11.2026)", nos)
block("OD 05.10.2026 (era bccf4742)", od0510)

# ---------------- strategije i log-gubitak (od 05.10.)
print("\n=== STRATEGIJE OD 05.10.2026 (ista lista mečeva) ===")
s = od0510.copy()
s["p_fav"] = np.where(s.fav, s.p_dev, 1 - s.p_dev)
s["win_fav"] = np.where(s.fav, s.win, 1 - s.win)
s["odds_fav"] = np.where(s.fav, s.odds, s.odds_opp)
s["odds_dog"] = np.where(s.fav, s.odds_opp, s.odds)
n = len(s)


def strat(lbl, w, o, p):
    roi = 100 * np.mean(np.where(w == 1, o - 1, -1))
    e = 100 * (np.mean(w) - np.mean(p))
    print(f"  {lbl:30s} pogođeno {int(np.sum(w)):3d}/{n}  ({100 * np.mean(w):5.1f}%)  edge {e:+5.1f}pp  ROI {roi:+6.1f}%")


strat("agent (naš pick)", s.win.values, s.odds.values, s.p_dev.values)
strat("uvijek tržišni favorit", s.win_fav.values, s.odds_fav.values, s.p_fav.values)
strat("uvijek tržišni autsajder", 1 - s.win_fav.values, s.odds_dog.values, 1 - s.p_fav.values)
# Nose / Intuicija / ELO: strana s p >= 0,5
for lbl, col in (("Nose (vlastita procjena)", "nose_p_own"), ("Intuicija", "int_p"), ("samo ELO (Nose p_elo)", "nose_p_elo")):
    m = s[col].notna()
    ss = s[m]
    side_pick = ss[col] >= 0.5
    w = np.where(side_pick, ss.win, 1 - ss.win)
    o = np.where(side_pick, ss.odds, ss.odds_opp)
    p = np.where(side_pick, ss.p_dev, 1 - ss.p_dev)
    roi = 100 * np.mean(np.where(w == 1, o - 1, -1))
    print(f"  {lbl:30s} pogođeno {int(w.sum()):3d}/{len(ss)}  ({100 * w.mean():5.1f}%)  edge {100 * (w.mean() - p.mean()):+5.1f}pp  "
          f"ROI {roi:+6.1f}%  (drukčija strana od agenta: {int((~side_pick).sum())})")


def ll(p, w):
    p = np.clip(p, 0.02, 0.98)
    return -(w * np.log(p) + (1 - w) * np.log(1 - p))


print("\n  Vjerojatnosti strane picka — log-gubitak (manje = bolje) i Brier; razlika naspram CIJENE, bootstrap po danu:")
rng = np.random.default_rng(13122026)
days = s.day.unique()
base_ll = ll(s.p_dev.values, s.win.values)
for lbl, col in (("cijena (devig SuperSport)", "p_dev"), ("model: pouzdanost/100", "conf"),
                 ("Nose p_own", "nose_p_own"), ("Intuicija p", "int_p"), ("ELO p", "nose_p_elo")):
    m = s[col].notna().values
    p = s[col].values.astype(float)
    if col == "conf":
        p = p / 100
    l1 = ll(p[m], s.win.values[m])
    l0 = base_ll[m]
    br = np.mean((p[m] - s.win.values[m]) ** 2)
    diff = l0 - l1   # + = bolje od cijene
    dd = pd.DataFrame({"day": s.day.values[m], "d": diff})
    g = dd.groupby("day")["d"].agg(["sum", "count"])
    bs = []
    for _ in range(2000):
        idx = rng.choice(len(g), len(g), replace=True)
        gg = g.iloc[idx]
        bs.append(gg["sum"].sum() / gg["count"].sum())
    lo, hi = np.percentile(bs, [2.5, 97.5])
    half = len(dd) // 2
    h1, h2 = dd.d.values[:half].mean(), dd.d.values[half:].mean()
    print(f"  {lbl:28s} n={m.sum():3d}  log-gubitak {l1.mean():.4f}  Brier {br:.4f}  bolje od cijene {diff.mean():+.4f} "
          f"[{lo:+.4f}, {hi:+.4f}]  polovice {h1:+.4f} / {h2:+.4f}")

# kalibracija modela
print("\n  Kalibracija modela (od 05.10.): pouzdanost -> stvarno / cijena")
for a, b in [(0, 60), (60, 63), (63, 65), (65, 68), (68, 72), (72, 80), (80, 101)]:
    g = s[(s.conf >= a) & (s.conf < b)]
    if len(g):
        print(f"    {a:3d}–{b:<3d} n={len(g):3d}  model {g.conf.mean():5.1f}%  stvarno {100 * g.win.mean():5.1f}%  cijena {100 * g.p_dev.mean():5.1f}%")
r = np.corrcoef(s.conf - 100 * s.p_dev, s.win - s.p_dev)[0, 1]
print(f"  r(odmak modela od cijene, ostatak) = {r:+.3f} (n={n})")

# ---------------- tiketi
tk = pd.DataFrame(json.load(open(os.path.join(DUMP, "tickets.json"), encoding="utf-8")))
tk["ticket_date"] = pd.to_datetime(tk.ticket_date)
for od, lbl in (("2026-10-05", "od 05.10."), ("2026-11-09", "od 09.11. (nos)"), ("2026-11-13", "zadnjih 30 dana")):
    t = tk[(tk.ticket_date >= od) & tk.status.isin(["won", "lost"])]
    st = pd.to_numeric(t.stake, errors="coerce").fillna(0)
    aw = pd.to_numeric(t.actual_win, errors="coerce").fillna(0)
    nao = int(((tk.ticket_date >= od) & (tk.status == "analysis_only")).sum())
    print(f"\nTIKETI {lbl}: {len(t)} igranih, dobitnih {int((t.status == 'won').sum())}, ulog {st.sum():.0f}, isplata {aw.sum():.0f}, "
          f"ROI {100 * (aw.sum() - st.sum()) / st.sum() if st.sum() else float('nan'):+.1f}%; dana 'samo analiza' {nao}")
    for _, x in t.sort_values("ticket_date").iterrows():
        if od == "2026-11-09":
            print(f"   {x.ticket_date.date()} {x.status:5s} kvota {float(x.total_odds):6.2f}  nogu {x.matches_count}")
