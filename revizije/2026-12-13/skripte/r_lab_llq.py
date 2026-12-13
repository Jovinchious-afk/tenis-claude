# -*- coding: utf-8 -*-
"""Zimska revizija 13.12.2026 — T1–T4: lucky loser (LL) i kvalifikant (Q) naspram cijene (13.12.2026 19:10).

Pragovi: revizije/2026-12-13/PRAGOVI_REVIZIJA_2026-12-13.md (13.12.2026 19:00, prije podataka).
Podaci: .cache/lab_2026-12-13 (r_lab_data.py) — tennis-data 2022–2026 (Pinnacle, inače prosjek kladionica)
spojen s TML (oznaka ulaska `winner_entry`/`loser_entry`). Interval: bootstrap po turnirima (2.000).
    python revizije/2026-12-13/skripte/r_lab_llq.py
"""
import math
import os

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
LAB = os.path.join(ROOT, ".cache", "lab_2026-12-13")
rng = np.random.default_rng(13122026)

td = pd.read_pickle(os.path.join(LAB, "td_joined.pkl"))
tml = pd.read_pickle(os.path.join(LAB, "tml.pkl"))
td = td[td.tml_idx.notna()].copy()
td["tml_idx"] = td.tml_idx.astype(int)
T = tml.loc[td.tml_idx]
for c in ["winner_entry", "loser_entry", "winner_id", "loser_id", "round", "tourney_level", "surface",
          "indoor", "winner_seed", "loser_seed", "winner_rank", "loser_rank", "tourney_id", "tourney_date"]:
    td["t_" + c] = T[c].values

# dvije strane po meču
rows = []
for r in td.itertuples(index=False):
    for side in ("w", "l"):
        me, op = ("winner", "loser") if side == "w" else ("loser", "winner")
        rows.append({
            "date": r.Date, "tid": r.t_tourney_id, "tname": r.Tournament, "round": r.t_round,
            "level": r.t_tourney_level, "surface": r.t_surface, "indoor": r.t_indoor,
            "entry": str(getattr(r, f"t_{me}_entry") or "").strip().upper() if pd.notna(getattr(r, f"t_{me}_entry")) else "",
            "opp_entry": str(getattr(r, f"t_{op}_entry") or "").strip().upper() if pd.notna(getattr(r, f"t_{op}_entry")) else "",
            "pid": getattr(r, f"t_{me}_id"), "opp_seed": getattr(r, f"t_{op}_seed"),
            "opp_rank": getattr(r, f"t_{op}_rank"), "rank": getattr(r, f"t_{me}_rank"),
            "p": r.p_fair if side == "w" else 1 - r.p_fair, "win": 1.0 if side == "w" else 0.0,
            "t_date": r.t_tourney_date,
        })
S = pd.DataFrame(rows)
S = S[S.level.isin(["G", "M", "A", "250", "500"])]          # glavni ždrijeb, bez Finala i DC
S["res"] = S.win - S.p
S["band"] = pd.cut(S.p, [0, .2, .3, .4, .5, .6, .7, .8, 1.0], labels=False)
med = S.date.median()


def boot_ci(g, col="res", n=2000):
    by = g.groupby("tid")[col].agg(["sum", "count"])
    if len(by) < 3:
        return np.nan, np.nan
    s, c = by["sum"].values, by["count"].values
    bs = []
    for _ in range(n):
        i = rng.integers(0, len(by), len(by))
        bs.append(s[i].sum() / c[i].sum())
    return 100 * np.percentile(bs, 2.5), 100 * np.percentile(bs, 97.5)


def pval(g):
    se = math.sqrt(max((g.p * (1 - g.p)).sum(), 1e-9)) / len(g)
    z = g.res.mean() / se
    return math.erfc(abs(z) / math.sqrt(2))


def show(lbl, g, verdict=False):
    if len(g) < 5:
        print(f"  {lbl:46s} n={len(g)}")
        return None
    lo, hi = boot_ci(g)
    h1, h2 = g[g.date < med], g[g.date >= med]
    e = 100 * g.res.mean()
    print(f"  {lbl:46s} n={len(g):5d}  pobjede {100 * g.win.mean():5.1f}%  cijena {100 * g.p.mean():5.1f}%  edge {e:+5.1f}pp "
          f"[{lo:+5.1f}, {hi:+5.1f}]  polovice {100 * h1.res.mean() if len(h1) else float('nan'):+5.1f} / "
          f"{100 * h2.res.mean() if len(h2) else float('nan'):+5.1f}  (n {len(h1)}/{len(h2)})")
    return {"e": e, "lo": lo, "hi": hi, "h1": 100 * h1.res.mean() if len(h1) else np.nan,
            "h2": 100 * h2.res.mean() if len(h2) else np.nan, "p": pval(g), "n": len(g)}


both_ll = (S.entry == "LL") & (S.opp_entry == "LL")
LL = S[(S.entry == "LL") & ~both_ll]
Q = S[(S.entry == "Q") & (S.opp_entry != "Q")]
print(f"Strana meča (glavni ždrijeb 2022–2026, s cijenom): {len(S)} | LL {len(LL)} | Q {len(Q)} | WC {int((S.entry == 'WC').sum())} | PR {int((S.entry == 'PR').sum())}")
print("\n=== T1 / T2 (presuda po pragu) ===")
r1 = show("T1 LL, sve runde", LL)
r2 = show("T2 Q, sve runde", Q)

# T3: LL - Q unutar istog pojasa cijene (ponder = broj LL po pojasu)
def band_diff(a, b):
    ds, ws = [], []
    for k, ga in a.groupby("band"):
        gb = b[b.band == k]
        if len(ga) and len(gb):
            ds.append(ga.res.mean() - gb.res.mean())
            ws.append(len(ga))
    return 100 * np.average(ds, weights=ws) if ds else np.nan


d3 = band_diff(LL, Q)
# bootstrap po turnirima za razliku
tids = pd.Index(sorted(set(LL.tid) | set(Q.tid)))
LLg, Qg = dict(tuple(LL.groupby("tid"))), dict(tuple(Q.groupby("tid")))
bs = []
for _ in range(1000):
    pick = rng.choice(tids, len(tids), replace=True)
    a = pd.concat([LLg[t] for t in pick if t in LLg]) if any(t in LLg for t in pick) else LL.iloc[:0]
    b = pd.concat([Qg[t] for t in pick if t in Qg]) if any(t in Qg for t in pick) else Q.iloc[:0]
    bs.append(band_diff(a, b))
lo3, hi3 = np.nanpercentile(bs, [2.5, 97.5])
h1 = band_diff(LL[LL.date < med], Q[Q.date < med])
h2 = band_diff(LL[LL.date >= med], Q[Q.date >= med])
print(f"  T3 LL − Q u istom pojasu cijene                  razlika {d3:+5.1f}pp [{lo3:+5.1f}, {hi3:+5.1f}]  polovice {h1:+5.1f} / {h2:+5.1f}")
se3 = (hi3 - lo3) / 3.92
p3 = math.erfc(abs(d3 / se3) / math.sqrt(2)) if se3 > 0 else 1.0


def verdict(r, smjer=-1):
    if r is None:
        return "premalo"
    if smjer < 0 and r["e"] <= -3 and r["hi"] < 0 and r["h1"] < 0 and r["h2"] < 0:
        return "KANDIDAT (prije Holma)"
    if r["lo"] >= -4 and r["hi"] <= 4:
        return "ODBAČENO"
    return "nije potvrđeno"


print(f"\n  presude: T1 {verdict(r1)} | T2 {verdict(r2)} | T3 "
      + ("KANDIDAT (prije Holma)" if (d3 <= -3 and hi3 < 0 and h1 < 0 and h2 < 0)
         else ("ODBAČENO" if (lo3 >= -4 and hi3 <= 4) else "nije potvrđeno")))
print(f"  p (nekorigirano): T1 {r1['p']:.3f} | T2 {r2['p']:.3f} | T3 {p3:.3f}")

print("\n=== T4 OPIS (bez presude) ===")
LL1 = LL.sort_values("date").groupby(["tid", "pid"]).head(1)
show("LL — prvi meč na turniru", LL1)
show("LL — kasnije runde", LL.drop(LL1.index))
Q1 = Q.sort_values("date").groupby(["tid", "pid"]).head(1)
show("Q — prvi meč (= N1b 27.09.)", Q1)
show("Q — kasnije runde", Q.drop(Q1.index))
for k in ["Hard", "Clay", "Grass"]:
    show(f"LL — {k}", LL[LL.surface == k])
for k, lab in (("I", "dvorana"), ("O", "otvoreno")):
    show(f"LL — {lab}", LL[LL.indoor == k])
show("LL — protiv nositelja", LL[LL.opp_seed.notna()])
show("LL — protiv nenositelja", LL[LL.opp_seed.isna()])
show("LL — Grand Slam", LL[LL.level == "G"])
show("LL — Masters", LL[LL.level == "M"])
show("LL — 250/500", LL[LL.level.isin(["A", "250", "500"])])
show("LL — LL je tržišni favorit", LL[LL.p >= 0.5])
show("LL — LL je autsajder", LL[LL.p < 0.5])
show("Q — protiv LL-a (Mannarino–Ševčenko tip)", S[(S.entry == "Q") & (S.opp_entry == "LL")])
show("WC (pozivnica), sve runde", S[(S.entry == "WC") & (S.opp_entry != "WC")])

# kvalifikacijski mečevi LL-a i Q-a u tjednu turnira (TML quali, isti tjedan, isti igrač)
q = tml[tml.src == "q"][["winner_id", "loser_id", "tourney_date", "tname"]]
qcount = {}
for r in q.itertuples(index=False):
    for pid in (r.winner_id, r.loser_id):
        k = (pid, r.tourney_date)
        qcount[k] = qcount.get(k, 0) + 1


def qn(row):
    for dd in (0, -7, 7, -1, 1):
        k = (row.pid, row.t_date + pd.Timedelta(days=dd))
        if k in qcount:
            return qcount[k]
    return np.nan


LL1 = LL1.copy()
LL1["qn"] = LL1.apply(qn, axis=1)
for k in (1, 2, 3):
    show(f"LL prvi meč — {k} kval. meča taj tjedan", LL1[LL1.qn == k])
show("LL prvi meč — kval. mečeva nepoznato", LL1[LL1.qn.isna()])


# ---------------- DODATAK (13.12.2026, provjera kritičara): oznake ulaska u TML-u su u 2025.–2026.
# nepotpune (45 od 117 turnira bez ijednog "Q"), a cijena 2026. je prosjek kladionica, ne Pinnacle.
# Isti T1/T2 samo na 2022–2024 (puna pokrivenost, Pinnacle) i na turnirima 2025+ s barem jednim Q.
print()
print("=== DODATAK: T1/T2 po razdobljima (provjera kritičara) ===")
S["yr"] = S.date.dt.year
for lbl, mask in (("2022–2024", S.yr <= 2024), ("2025+ turniri s ≥ 1 Q", (S.yr >= 2025) & S.tid.isin(set(S[(S.yr >= 2025) & (S.entry == "Q")].tid)))):
    sub = S[mask]
    ll = sub[(sub.entry == "LL") & (sub.opp_entry != "LL")]
    qq = sub[(sub.entry == "Q") & (sub.opp_entry != "Q")]
    show(f"LL {lbl}", ll)
    show(f"Q  {lbl}", qq)
