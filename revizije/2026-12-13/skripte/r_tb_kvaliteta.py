# -*- coding: utf-8 -*-
"""Zimska revizija 13.12.2026 — je li "preokret u tie-breaku" kvaliteta igrača? (OPIS) (13.12.2026 20:35)

Za igrače iz postojanosti (≥ 5 situacija sa zaostatkom ≥ 2 u 2025.): korelacija viška preokreta s
(a) medijanom ranga 2025. (TML glavni ždrijeb) i (b) udjelom osvojenih poena 2025. Ako je jaka,
postojanost r = +0,28 je kvaliteta igrača — a kvalitetu kvota već cijeni (T7: +0,2pp).
"""
import contextlib
import importlib.util
import io
import math
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("tb", os.path.join(HERE, "r_tb.py"))
with contextlib.redirect_stdout(io.StringIO()):
    tb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tb)

ROOT = os.path.dirname(os.path.dirname(HERE))
ROOT = os.path.dirname(ROOT)
tml = pd.read_pickle(os.path.join(ROOT, ".cache", "lab_2026-12-13", "tml.pkl"))
m = tml[(tml.src == "main") & (tml.tourney_date.dt.year == 2025) & tml.w_svpt.notna() & tml.l_svpt.notna()]
rows = []
for r in m.itertuples(index=False):
    for me, op, name, rk in (("w", "l", r.winner_name, r.winner_rank), ("l", "w", r.loser_name, r.loser_rank)):
        won = getattr(r, f"{me}_1stWon") + getattr(r, f"{me}_2ndWon") + getattr(r, f"{op}_svpt") - getattr(r, f"{op}_1stWon") - getattr(r, f"{op}_2ndWon")
        rows.append((tb.L.letters(name), rk, won, getattr(r, f"{me}_svpt") + getattr(r, f"{op}_svpt")))
Q = pd.DataFrame(rows, columns=["k", "rank", "won", "tot"]).groupby("k").agg(rank=("rank", "median"), won=("won", "sum"), tot=("tot", "sum"))
Q["tpw"] = Q.won / Q.tot
a25 = tb.agg[(tb.agg.year == 2025) & (tb.agg.n >= 5)].copy()
a25["k"] = a25.name.map(tb.L.letters)
J = a25.merge(Q, left_on="k", right_index=True)
J = J[J["rank"].notna()]


def rc(x, y):
    r = float(np.corrcoef(x, y)[0, 1])
    se = 1 / math.sqrt(len(x) - 3)
    return r, math.tanh(math.atanh(r) - 1.96 * se), math.tanh(math.atanh(r) + 1.96 * se)


r1 = rc(J.res, np.log(J["rank"]))
r2 = rc(J.res, J.tpw)
print(f"igrača: {len(J)}")
print(f"višak preokreta 2025 naspram log ranga 2025: r = {r1[0]:+.2f} [{r1[1]:+.2f}, {r1[2]:+.2f}]  (negativno = bolji rang, više preokreta)")
print(f"višak preokreta 2025 naspram udjela osvojenih poena 2025: r = {r2[0]:+.2f} [{r2[1]:+.2f}, {r2[2]:+.2f}]")
