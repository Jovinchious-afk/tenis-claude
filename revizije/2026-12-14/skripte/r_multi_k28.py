# -*- coding: utf-8 -*-
"""K28: kad se statistika (M3, samo varijable) i cijena ne slažu oko favorita (14.12.2026 14:46).

Nađeno NAKON gledanja (istraživanje) na 2024.–2026.; provjera predznaka na 2023. ima prag zapisan
prije pokretanja: revizije/2026-12-14/PRAGOVI_VISEFAKTORSKI_2026-12-14.md, dodatak 14:45.
Ulaz: datoteka predikcija iz r_multi_modeli.py (stupci y, pA, B1, M3, tid, year, kvote).
    python revizije/2026-12-14/skripte/r_multi_k28.py .cache/lab_2026-12-14/multi_predikcije.pkl
    python revizije/2026-12-14/skripte/r_multi_k28.py .cache/lab_2026-12-14/multi_predikcije_istr_g2023.pkl
"""
import sys

import numpy as np
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
R = pd.read_pickle(sys.argv[1])
y = R.y.to_numpy(float)
p = R.pA.to_numpy(float)
b1 = R.B1.to_numpy(float)
m3 = R.M3.to_numpy(float)
favA = p > 0.5
dis = favA != (m3 > 0.5)
won = np.where(favA, y == 1, y == 0).astype(float)
exp = np.where(favA, p, 1 - p)
exp_b1 = np.where(favA, b1, 1 - b1)


def boot(vals, groups, reps=2000, seed=28):
    g = pd.Series(vals).groupby(np.asarray(groups))
    s, n = g.sum().to_numpy(), g.size().to_numpy()
    r = np.random.default_rng(seed)
    k = r.integers(0, len(s), (reps, len(s)))
    return s[k].sum(1) / n[k].sum(1)


e = (won - exp)[dis]
bs = boot(e, R.tid.to_numpy()[dis])
print(f"mečeva {len(R)}; statistika i cijena NE slažu se oko favorita: {dis.sum()} ({dis.mean():.1%})")
print(f"  favorit cijene pobjeđuje {won[dis].mean():.1%}, cijena mu daje {exp[dis].mean():.1%}")
print(f"  edge naspram devigirane cijene {e.mean() * 100:+.2f}pp  95% [{np.quantile(bs, 0.025) * 100:+.2f}, "
      f"{np.quantile(bs, 0.975) * 100:+.2f}]")
print(f"  edge naspram kalibrirane cijene (B1) {(won - exp_b1)[dis].mean() * 100:+.2f}pp")
agr = ~dis
print(f"  (kad se slažu, n={agr.sum()}: favorit pobjeđuje {won[agr].mean():.1%}, cijena {exp[agr].mean():.1%})")
for yr in sorted(R.year.unique()):
    m = dis & (R.year.to_numpy() == yr)
    print(f"  {yr}: n={m.sum()}, edge {(won - exp)[m].mean() * 100:+.2f}pp")
for lo, hi in ((0.5, 0.55), (0.55, 0.6), (0.6, 0.7), (0.7, 1.01)):
    m = dis & (exp >= lo) & (exp < hi)
    if m.any():
        print(f"  cijena favorita {lo:.2f}–{min(hi, 1):.2f}: n={m.sum()}, edge {(won - exp)[m].mean() * 100:+.2f}pp")
for col, lbl in (("ps", "Pinnacle"), ("avg", "prosjek kladionica"), ("max", "najbolja kvota")):
    o = np.where(favA, R[f"oA_{col}"].astype(float), R[f"oB_{col}"].astype(float))
    m = dis & np.isfinite(o) & (o > 1)
    if m.any():
        print(f"  ROI uz {lbl}: n={m.sum()}, {(won[m] * o[m] - 1).mean() * 100:+.2f}%")

# ── Permutacijska provjera (14.12.2026 14:49, prijedlog skeptika; prag u PRAGOVI_…, dodatak 14:49) ─────────
# Iz SVIH mečeva istog pojasa cijene favorita (širina 0,025) izvuci isti broj mečeva koliko ima neslaganja.
# Ako nasumičan izbor često daje edge ≥ opaženog, K28 je samo "bliski mečevi", a ne neslaganje.
edges = won - exp
band = np.minimum(((exp - 0.5) / 0.025).astype(int), 10)
obs = edges[dis].mean()
rng = np.random.default_rng(1449)
need = {b: int((dis & (band == b)).sum()) for b in np.unique(band)}
pool = {b: np.flatnonzero(band == b) for b in need}
null = np.empty(2000)
for i in range(2000):
    pick = np.concatenate([rng.choice(pool[b], need[b], replace=False) for b in need if need[b]])
    null[i] = edges[pick].mean()
print(f"  permutacija (isti pojasevi, 2.000×): nasumičan izbor prosječno {null.mean() * 100:+.2f}pp, "
      f"95% do {np.quantile(null, 0.95) * 100:+.2f}pp; opaženo {obs * 100:+.2f}pp; "
      f"udio izvlačenja ≥ opaženog {np.mean(null >= obs):.1%} (artefakt ako > 5%)")
