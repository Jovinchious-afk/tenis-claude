# -*- coding: utf-8 -*-
"""Zimska revizija 13.12.2026 — kome odgovara brzi, a kome spori tvrdi teren (OPIS, bez testa) (13.12.2026 19:40).

Samo tvrdi teren (da podloga ne glumi brzinu). Tercile brzine iz istog indeksa kao r_lab_brzina.py
(prethodne 3 godine, prilagodba za igrače). Za svakog igrača: udio osvojenih poena (servis + povrat)
na BRZIM naspram SPORIH tvrdih turnira, mečevi 2024-01-01 – 2026-11-30, ≥ 10 mečeva u svakoj skupini.
Opis igrača, NE prediktor (T6b: ne tuče kvotu).
"""
import os

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
LAB = os.path.join(ROOT, ".cache", "lab_2026-12-13")
tml = pd.read_pickle(os.path.join(LAB, "tml.pkl"))
M = tml[(tml.src == "main") & tml.tourney_level.isin(["G", "M", "A", "250", "500"])].copy()
M = M[M.w_svpt.notna() & M.l_svpt.notna() & (M.w_svpt > 20) & (M.l_svpt > 20) & (M.w_SvGms > 0) & (M.l_SvGms > 0)]
M["year"] = M.tourney_date.dt.year
M["code"] = M.tourney_id.astype(str).str.split("-").str[1]
# višak osvojenih poena na servisu po strani, uz sezonsku prilagodbu (isto kao r_lab_brzina)
rows = []
for r in M.itertuples(index=False):
    for s, o, srv, ret in (("w", "l", r.winner_id, r.loser_id), ("l", "w", r.loser_id, r.winner_id)):
        sv = getattr(r, f"{s}_svpt")
        rows.append((r.year, r.code, r.tourney_name, r.surface, srv, ret, (getattr(r, f"{s}_1stWon") + getattr(r, f"{s}_2ndWon")) / sv))
S = pd.DataFrame(rows, columns=["year", "code", "tname", "surf", "srv", "ret", "spw"])
g1, g2 = S.groupby(["year", "srv"]).spw, S.groupby(["year", "ret"]).spw
S["x"] = S.spw - ((g1.transform("sum") - S.spw) / (g1.transform("count") - 1) + (g2.transform("sum") - S.spw) / (g2.transform("count") - 1)
                  - S.groupby("year").spw.transform("mean"))
TY = S.groupby(["code", "year"]).agg(n=("x", "count"), sx=("x", "sum"), surf=("surf", "first")).reset_index()
idx = []
for code, g in TY.groupby("code"):
    g = g.set_index("year")
    for y in range(2024, 2027):
        prev = g.loc[[yy for yy in (y - 3, y - 2, y - 1) if yy in g.index]]
        if prev.n.sum() >= 60:
            idx.append((code, y, prev.sx.sum() / prev.n.sum(), g.surf.iloc[-1]))
I = pd.DataFrame(idx, columns=["code", "year", "speed", "surf"])
I = I[I.surf == "Hard"].copy()
I["terc"] = pd.qcut(I.speed, 3, labels=["spor", "srednji", "brz"])
H = M[M.tourney_date >= "2024-01-01"].merge(I[["code", "year", "terc"]], on=["code", "year"])
H = H[H.terc.isin(["brz", "spor"])]
rec = []
for r in H.itertuples(index=False):
    for me, op, pid, name in (("w", "l", r.winner_id, r.winner_name), ("l", "w", r.loser_id, r.loser_name)):
        won = getattr(r, f"{me}_1stWon") + getattr(r, f"{me}_2ndWon") + getattr(r, f"{op}_svpt") - getattr(r, f"{op}_1stWon") - getattr(r, f"{op}_2ndWon")
        tot = getattr(r, f"{me}_svpt") + getattr(r, f"{op}_svpt")
        rec.append((pid, name, r.terc, won, tot, 1 if me == "w" else 0))
R = pd.DataFrame(rec, columns=["pid", "name", "terc", "won", "tot", "win"])
A = R.groupby(["pid", "terc"], observed=True).agg(name=("name", "last"), won=("won", "sum"), tot=("tot", "sum"), n=("win", "size"), w=("win", "sum")).reset_index()
P = A.pivot_table(index=["pid"], columns="terc", values=["won", "tot", "n", "w"], observed=True)
P = P.dropna()
P = P[(P[("n", "brz")] >= 10) & (P[("n", "spor")] >= 10)]
names = A.groupby("pid").name.last()
out = pd.DataFrame({
    "igrac": names.loc[P.index],
    "n_brz": P[("n", "brz")].astype(int), "n_spor": P[("n", "spor")].astype(int),
    "tpw_brz": 100 * P[("won", "brz")] / P[("tot", "brz")], "tpw_spor": 100 * P[("won", "spor")] / P[("tot", "spor")],
    "wl_brz": 100 * P[("w", "brz")] / P[("n", "brz")], "wl_spor": 100 * P[("w", "spor")] / P[("n", "spor")],
})
out["razlika"] = out.tpw_brz - out.tpw_spor
print(f"Igrača s ≥ 10 mečeva na brzim I na sporim tvrdim turnirima (2024–2026): {len(out)}")
print("\nBRZI TVRDI TEREN ODGOVARA (osvojeni poeni: brzi − spori):")
for r in out.sort_values("razlika", ascending=False).head(10).itertuples(index=False):
    print(f"  {r.igrac[:24]:24s} {r.razlika:+4.1f}pp  (brzi {r.tpw_brz:4.1f}% / {r.n_brz} meč., {r.wl_brz:3.0f}% pobjeda | spori {r.tpw_spor:4.1f}% / {r.n_spor}, {r.wl_spor:3.0f}%)")
print("\nSPORI TVRDI TEREN ODGOVARA:")
for r in out.sort_values("razlika").head(10).itertuples(index=False):
    print(f"  {r.igrac[:24]:24s} {r.razlika:+4.1f}pp  (brzi {r.tpw_brz:4.1f}% / {r.n_brz} meč., {r.wl_brz:3.0f}% pobjeda | spori {r.tpw_spor:4.1f}% / {r.n_spor}, {r.wl_spor:3.0f}%)")
print(f"\nRaspršenost razlike među igračima: sd {out.razlika.std():.1f}pp; očekivani šum uz ~20 mečeva po skupini ≈ ±1,5pp")
